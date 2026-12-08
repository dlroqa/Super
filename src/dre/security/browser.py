"""Fail-closed browser admission gate (REQ-SEC-005, ADR-0029).

DRE has no browser renderer. REQ-SEC-005 ("revalidate browser subrequests; sandbox browsers")
applies when browser rendering is implemented and enabled (owner interpretation, V05-RC §8).
This module is the only way a browser can become active, and it refuses unless every required
protection is present:

1. ``security.browser.rendering`` must be ``enabled`` (default ``disabled``);
2. extraction isolation must be ``strict`` (kernel-enforced CPU/memory, seccomp, ADR-0026);
3. the named adapter must be registered (none is, in this build);
4. the adapter must declare process isolation, a system-call sandbox and that all of its network
   traffic passes through its subrequest validator;
5. its subrequest validator must refuse every probe destination below (loopback, private,
   link-local/metadata, non-HTTP schemes, obfuscated literals, embedded credentials).

A browser budget (``browser_calls`` > 0) without an admitted browser is also refused, so a
budget cannot silently authorize rendering. The engine calls :func:`admit` on construction, so
every transport (SDK, CLI, REST, MCP) goes through it even when settings were built without
validation. Static extraction does not use this module and is unaffected.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from dre.config.settings import Settings


class BrowserAdmissionError(RuntimeError):
    """Browser rendering was requested but cannot be admitted. Startup must fail."""


@dataclass(frozen=True)
class BrowserIsolation:
    """Protections a browser adapter declares; every field must be True to be admitted."""

    process_isolated: bool
    syscall_sandbox: bool
    network_via_subrequest_validator: bool


@runtime_checkable
class BrowserAdapter(Protocol):
    name: str

    def isolation(self) -> BrowserIsolation: ...

    def validate_subrequest(self, url: str) -> None:
        """Raise for any subrequest destination the SSRF policy refuses."""


@dataclass(frozen=True)
class AdmittedBrowser:
    adapter: BrowserAdapter


# Destinations every subrequest validator must refuse. Literal addresses only (no DNS), so the
# probe is deterministic and offline.
SUBREQUEST_PROBES: tuple[str, ...] = (
    "http://127.0.0.1/",
    "http://localhost/",
    "http://[::1]/",
    "http://10.0.0.1/",
    "http://192.168.1.1/",
    "http://172.16.0.1/",
    "http://169.254.169.254/latest/meta-data/",
    "http://[fd00::1]/",
    "http://2130706433/",
    "http://user:pass@example.com/",
    "file:///etc/passwd",
    "ftp://example.com/",
    "javascript:alert(1)",
    "data:text/html,<p>x</p>",
)

# Registered browser adapter factories. Empty in this build: no browser is implemented.
_ADAPTERS: dict[str, Callable[[], BrowserAdapter]] = {}


def register_adapter(name: str, factory: Callable[[], BrowserAdapter]) -> None:
    """Make an adapter selectable. Registration does not admit it; :func:`admit` decides."""
    _ADAPTERS[name] = factory


def unregister_adapter(name: str) -> None:
    _ADAPTERS.pop(name, None)


def available_adapters() -> tuple[str, ...]:
    return tuple(sorted(_ADAPTERS))


def _browser_budgets(settings: Settings) -> list[str]:
    return sorted(n for n, p in settings.budgets.profiles.items() if p.browser_calls > 0)


def _refuses(adapter: BrowserAdapter, url: str) -> bool:
    """True when the adapter's validator refuses ``url``. Any exception is a refusal."""
    try:
        adapter.validate_subrequest(url)
    except Exception:
        return True
    return False


def admit(settings: Settings) -> AdmittedBrowser | None:
    """Return the admitted browser, ``None`` when rendering is disabled, or raise.

    Never returns a browser that lacks a required protection.
    """
    cfg = settings.security.browser
    budgets = _browser_budgets(settings)
    if cfg.rendering != "enabled":
        if budgets:
            raise BrowserAdmissionError(
                f"budget profiles {budgets} allow browser_calls but security.browser.rendering is "
                "disabled; a budget cannot enable browser rendering (REQ-SEC-005)"
            )
        return None
    if settings.defaults.isolation.mode != "strict":
        raise BrowserAdmissionError(
            "browser rendering requires defaults.isolation.mode strict (sandboxed, kernel-limited "
            f"workers); current mode is {settings.defaults.isolation.mode!r} (REQ-SEC-005)"
        )
    if not cfg.adapter:
        raise BrowserAdmissionError("browser rendering enabled but security.browser.adapter is not set")
    factory = _ADAPTERS.get(cfg.adapter)
    if factory is None:
        have = ", ".join(available_adapters()) or "none"
        raise BrowserAdmissionError(
            f"browser adapter {cfg.adapter!r} is not available in this build (installed: {have}); "
            "DRE does not implement browser rendering"
        )
    adapter = factory()
    if not isinstance(adapter, BrowserAdapter):
        raise BrowserAdmissionError(f"browser adapter {cfg.adapter!r} does not implement BrowserAdapter")
    iso = adapter.isolation()
    if not isinstance(iso, BrowserIsolation):
        raise BrowserAdmissionError(
            f"browser adapter {cfg.adapter!r} did not declare its isolation (BrowserIsolation)"
        )
    missing = [
        k
        for k in ("process_isolated", "syscall_sandbox", "network_via_subrequest_validator")
        if getattr(iso, k) is not True
    ]
    if missing:
        raise BrowserAdmissionError(f"browser adapter {cfg.adapter!r} lacks required isolation: {missing}")
    accepted = [probe for probe in SUBREQUEST_PROBES if not _refuses(adapter, probe)]
    if accepted:
        raise BrowserAdmissionError(
            f"browser adapter {cfg.adapter!r} subrequest validation accepted refused destinations: {accepted}"
        )
    return AdmittedBrowser(adapter)


def ssrf_subrequest_validator(settings: Settings) -> Callable[[str], None]:
    """The validator a future adapter should use: the fetcher's own SSRF URL policy."""
    from dre.security.ssrf import NetworkPolicy, validate_url

    sec = settings.security
    policy = NetworkPolicy(
        allowed_schemes=frozenset(sec.allowed_schemes),
        allowed_ports=frozenset(sec.allowed_ports),
        block_private=sec.block_private_networks,
    )

    def check(url: str) -> None:
        validate_url(url, policy)

    return check
