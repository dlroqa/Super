"""Fail-closed browser admission gate (REQ-SEC-005, ADR-0029, V05-RC §9).

DRE implements no browser. These tests check that nothing can activate one without the required
protections: configuration, budgets, environment, request fields, unvalidated settings objects
and adapters that lack isolation or subrequest validation are all refused, and static extraction
is unaffected.
"""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from dre.cache.store import Cache
from dre.config.settings import BrowserConfig, Settings, load_settings
from dre.orchestration.factory import create_engine
from dre.security import browser as gate
from dre.security.browser import (
    SUBREQUEST_PROBES,
    BrowserAdmissionError,
    BrowserIsolation,
    admit,
    ssrf_subrequest_validator,
)

REPO = Path(__file__).resolve().parents[2]
CORPUS = REPO / "tests" / "fixtures" / "corpus"
pytestmark = pytest.mark.anyio


def _nocache() -> Cache:
    return Cache(sqlite_path=None, l1_max_entries=0, enabled=False)


FULL = BrowserIsolation(process_isolated=True, syscall_sandbox=True, network_via_subrequest_validator=True)


def _settings(rendering: str = "enabled", adapter: str | None = "test", mode: str = "strict") -> Settings:
    return load_settings(
        REPO / "config",
        security__browser={"rendering": rendering, "adapter": adapter},
        defaults__isolation={"mode": mode},
    )


def _unvalidated(settings: Settings, **browser: Any) -> Settings:
    """Settings changed without validation (model_copy skips validators): a bypass attempt."""
    sec = settings.security.model_copy(update={"browser": BrowserConfig.model_construct(**browser)})
    return settings.model_copy(update={"security": sec})


class _Adapter:
    name = "test"

    def __init__(self, iso: Any = FULL, validator: Any = None) -> None:
        self._iso = iso
        self._validator = validator

    def isolation(self) -> Any:
        return self._iso

    def validate_subrequest(self, url: str) -> None:
        if self._validator is not None:
            self._validator(url)


@pytest.fixture
def registry() -> Iterator[None]:
    saved = dict(gate._ADAPTERS)
    gate._ADAPTERS.clear()
    yield
    gate._ADAPTERS.clear()
    gate._ADAPTERS.update(saved)


# --- baseline ---------------------------------------------------------------------------------


def test_baseline_has_no_browser_and_rendering_is_disabled() -> None:
    s = load_settings(REPO / "config")
    assert s.security.browser.rendering == "disabled"
    assert all(p.browser_calls == 0 for p in s.budgets.profiles.values())
    assert gate.available_adapters() == ()
    assert admit(s) is None


async def test_static_extraction_is_unaffected_with_rendering_disabled(tmp_path: Path) -> None:
    e = create_engine(load_settings(REPO / "config"), backend="fixture", fixture_dir=CORPUS, cache=_nocache())
    try:
        assert e.browser is None
        p = await e.research({"objective": "When was Quillon 4.2 released?", "mode": "quick"})
        assert p.status.value in {"COMPLETE", "PARTIAL"}
        assert p.metrics.pages_fetched >= 1
        assert any(not ev.snippet_only for ev in p.evidence)  # extracted page text, no browser
    finally:
        await e.aclose()


# --- unavailable browser ----------------------------------------------------------------------


def test_enabling_an_unavailable_browser_is_refused(registry: None) -> None:
    with pytest.raises(BrowserAdmissionError, match=r"not available in this build"):
        admit(_settings(adapter="chromium"))


def test_enabling_without_an_adapter_name_is_refused(registry: None) -> None:
    with pytest.raises(BrowserAdmissionError, match="adapter is not set"):
        admit(_settings(adapter=None))


def test_engine_construction_fails_closed_on_every_platform(registry: None) -> None:
    """The engine checks before the strict worker pool starts, so no platform can slip past."""
    with pytest.raises(BrowserAdmissionError):
        create_engine(_settings(adapter="chromium"), backend="fixture", fixture_dir=CORPUS, cache=_nocache())


# --- missing isolation ------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["off", "process"])
def test_rendering_without_strict_isolation_is_refused_by_configuration(mode: str) -> None:
    with pytest.raises(ValidationError, match=r"requires defaults\.isolation\.mode strict"):
        _settings(mode=mode)


@pytest.mark.parametrize("mode", ["off", "process"])
def test_rendering_without_strict_isolation_is_refused_by_the_engine(registry: None, mode: str) -> None:
    gate.register_adapter("test", lambda: _Adapter(validator=ssrf_subrequest_validator(_settings())))
    s = _unvalidated(
        load_settings(REPO / "config", defaults__isolation={"mode": mode}),
        rendering="enabled",
        adapter="test",
    )
    with pytest.raises(BrowserAdmissionError, match=r"requires defaults\.isolation\.mode strict"):
        create_engine(s, backend="fixture", fixture_dir=CORPUS, cache=_nocache())


@pytest.mark.parametrize(
    "iso",
    [
        BrowserIsolation(False, True, True),
        BrowserIsolation(True, False, True),
        BrowserIsolation(True, True, False),
        BrowserIsolation("yes", True, True),  # type: ignore[arg-type]  # truthy is not True
        {"process_isolated": True, "syscall_sandbox": True, "network_via_subrequest_validator": True},
        None,
    ],
)
def test_adapter_without_declared_isolation_is_refused(registry: None, iso: Any) -> None:
    gate.register_adapter("test", lambda: _Adapter(iso=iso, validator=ssrf_subrequest_validator(_settings())))
    with pytest.raises(BrowserAdmissionError, match="isolation"):
        admit(_settings())


# --- missing subrequest validation ------------------------------------------------------------


def test_adapter_without_subrequest_validation_is_refused(registry: None) -> None:
    gate.register_adapter("test", lambda: _Adapter(validator=None))  # accepts everything
    with pytest.raises(BrowserAdmissionError, match="accepted refused destinations"):
        admit(_settings())


def test_adapter_with_partial_subrequest_validation_is_refused(registry: None) -> None:
    def scheme_only(url: str) -> None:  # blocks non-HTTP schemes but not private addresses
        if not url.startswith(("http://", "https://")):
            raise ValueError("scheme")

    gate.register_adapter("test", lambda: _Adapter(validator=scheme_only))
    with pytest.raises(BrowserAdmissionError, match=r"169\.254\.169\.254"):
        admit(_settings())


def test_adapter_missing_the_validator_method_is_refused(registry: None) -> None:
    class NoValidator:
        name = "test"

        def isolation(self) -> BrowserIsolation:
            return FULL

    gate.register_adapter("test", NoValidator)  # type: ignore[arg-type]
    with pytest.raises(BrowserAdmissionError, match="does not implement BrowserAdapter"):
        admit(_settings())


def test_the_ssrf_validator_refuses_every_probe() -> None:
    check = ssrf_subrequest_validator(_settings())
    for probe in SUBREQUEST_PROBES:
        with pytest.raises(Exception):  # noqa: B017 - any refusal
            check(probe)


def test_a_compliant_future_adapter_is_admitted(registry: None) -> None:
    """The gate is passable: full isolation, the SSRF validator and strict mode."""
    gate.register_adapter("test", lambda: _Adapter(validator=ssrf_subrequest_validator(_settings())))
    admitted = admit(_settings())
    assert admitted is not None and admitted.adapter.name == "test"


# --- bypass attempts --------------------------------------------------------------------------


def test_registering_an_adapter_does_not_enable_rendering(registry: None) -> None:
    gate.register_adapter("test", lambda: _Adapter(validator=ssrf_subrequest_validator(_settings())))
    assert admit(load_settings(REPO / "config")) is None


def test_a_browser_budget_cannot_enable_rendering() -> None:
    s = load_settings(REPO / "config")
    prof = {n: p.model_dump() for n, p in s.budgets.profiles.items()}
    prof["standard"]["browser_calls"] = 2
    with pytest.raises(ValidationError, match="browser_calls"):
        load_settings(REPO / "config", budgets__profiles=prof)
    # unvalidated settings with a browser budget are refused by the engine
    budgets = s.budgets.model_copy(
        update={
            "profiles": {
                **s.budgets.profiles,
                "standard": s.budgets.profiles["standard"].model_copy(update={"browser_calls": 2}),
            }
        }
    )
    with pytest.raises(BrowserAdmissionError, match="browser_calls"):
        create_engine(
            s.model_copy(update={"budgets": budgets}), backend="fixture", fixture_dir=CORPUS, cache=_nocache()
        )


def test_unvalidated_settings_cannot_activate_a_browser(registry: None) -> None:
    s = _unvalidated(load_settings(REPO / "config"), rendering="enabled", adapter="chromium")
    with pytest.raises(BrowserAdmissionError):
        create_engine(s, backend="fixture", fixture_dir=CORPUS, cache=_nocache())


def test_unknown_rendering_values_and_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        load_settings(REPO / "config", security__browser={"rendering": "auto"})
    with pytest.raises(ValidationError):
        load_settings(REPO / "config", security__browser={"rendering": "disabled", "skip_checks": True})


def test_environment_variables_cannot_enable_rendering(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("DRE_BROWSER", "DRE_BROWSER_RENDERING", "DRE_RENDERING", "DRE_CRAWL4AI"):
        monkeypatch.setenv(name, "enabled")
    assert load_settings(REPO / "config").security.browser.rendering == "disabled"


async def test_a_request_cannot_ask_for_a_browser() -> None:
    e = create_engine(load_settings(REPO / "config"), backend="fixture", fixture_dir=CORPUS, cache=_nocache())
    try:
        for extra in ({"browser": True}, {"render": "browser"}, {"browser_calls": 3}):
            with pytest.raises(ValidationError):
                await e.research({"objective": "When was Quillon 4.2 released?", **extra})
    finally:
        await e.aclose()


def test_cli_refuses_an_enabled_browser_without_traceback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from dre.cli import main as cli

    cfg = tmp_path / "config"
    shutil.copytree(REPO / "config", cfg)
    sec = yaml.safe_load((cfg / "security.yaml").read_text())
    sec["browser"] = {"rendering": "enabled", "adapter": "chromium"}
    (cfg / "security.yaml").write_text(yaml.safe_dump(sec))
    monkeypatch.setenv("DRE_CONFIG_DIR", str(cfg))
    with pytest.raises(SystemExit) as ei:
        cli.main(
            [
                "research",
                "When was Quillon 4.2 released?",
                "--backend",
                "fixture",
                "--no-cache",
                "--fixture-dir",
                str(CORPUS),
            ]
        )
    err = capsys.readouterr().err
    assert ei.value.code == 2
    assert err.startswith("error: ") and "Traceback" not in err
    assert "requires defaults.isolation.mode strict" in err
