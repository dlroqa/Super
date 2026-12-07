"""Release mechanics without publishing (REQ-GOV-008): scripts/release_check.py."""

from __future__ import annotations

import importlib.util
import io
import tarfile
import zipfile
from pathlib import Path
from types import ModuleType

import pytest

from tests.conftest import REPO


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("release_check", REPO / "scripts" / "release_check.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rc = _load()

PYPROJECT = """
[project]
name = "dre-mcp"
version = "1.2.3"
requires-python = ">=3.11"
dependencies = ["anyio>=4.9,<5"]
[project.optional-dependencies]
pdf = ["pypdf>=6.21,<7"]
"""
META = """Metadata-Version: 2.4
Name: dre-mcp
Version: 1.2.3
Requires-Python: >=3.11
Requires-Dist: anyio<5,>=4.9
Requires-Dist: pypdf<7,>=6.21; extra == "pdf"
"""
WHEEL_FILES = [*rc.REQUIRED_WHEEL]


def _dist(d: Path, *, meta: str = META, extra: tuple[str, ...] = (), salt: str = "") -> Path:
    d.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(d / "dre_mcp-1.2.3-py3-none-any.whl", "w") as z:
        for n in [*WHEEL_FILES, *extra]:
            z.writestr(zipfile.ZipInfo(n, (1980, 1, 1, 0, 0, 0)), "x" + salt)
        z.writestr(zipfile.ZipInfo("dre_mcp-1.2.3.dist-info/METADATA", (1980, 1, 1, 0, 0, 0)), meta)
    with tarfile.open(d / "dre_mcp-1.2.3.tar.gz", "w:gz", compresslevel=9) as t:
        for name, data in (("dre_mcp-1.2.3/PKG-INFO", meta), ("dre_mcp-1.2.3/src/dre/__init__.py", "")):
            info = tarfile.TarInfo(name)
            raw = data.encode()
            info.size, info.mtime = len(raw), 0
            t.addfile(info, io.BytesIO(raw))
    return d


def _pyproject(tmp: Path) -> Path:
    p = tmp / "pyproject.toml"
    p.write_text(PYPROJECT)
    return p


def test_identical_builds_pass_and_checksums_are_written(tmp_path: Path) -> None:
    a, b = _dist(tmp_path / "a"), _dist(tmp_path / "b")
    assert rc.verify(a, b, _pyproject(tmp_path)) == []
    sums = (a / "SHA256SUMS").read_text().splitlines()
    assert len(sums) == 2 and all(len(line.split()[0]) == 64 for line in sums)


def test_non_reproducible_build_fails(tmp_path: Path) -> None:
    a, b = _dist(tmp_path / "a"), _dist(tmp_path / "b", salt="!")
    errors = rc.verify(a, b, _pyproject(tmp_path))
    assert any("not reproducible" in e for e in errors)


@pytest.mark.parametrize(
    ("meta", "expect"),
    [
        (META.replace("1.2.3", "1.2.4"), "name/version"),
        (META.replace("Requires-Python: >=3.11", "Requires-Python: >=3.10"), "Requires-Python"),
        (META.replace("Requires-Dist: anyio<5,>=4.9\n", ""), "Requires-Dist"),
        (META + "License-Expression: MIT\n", "declares a license"),
    ],
)
def test_metadata_mismatch_fails(tmp_path: Path, meta: str, expect: str) -> None:
    a, b = _dist(tmp_path / "a", meta=meta), _dist(tmp_path / "b", meta=meta)
    errors = rc.verify(a, b, _pyproject(tmp_path))
    assert any(expect in e for e in errors), errors


@pytest.mark.parametrize(
    "bad", [".env", "dre/.env.local", "dre/__pycache__/x.pyc", "certs/server.key", "clients.yaml"]
)
def test_forbidden_files_fail(tmp_path: Path, bad: str) -> None:
    a, b = _dist(tmp_path / "a", extra=(bad,)), _dist(tmp_path / "b", extra=(bad,))
    assert any("forbidden paths" in e for e in rc.verify(a, b, _pyproject(tmp_path)))


def test_missing_bundled_config_fails(tmp_path: Path) -> None:
    global WHEEL_FILES
    saved, WHEEL_FILES = WHEEL_FILES, [f for f in WHEEL_FILES if "defaults" not in f]
    try:
        a, b = _dist(tmp_path / "a"), _dist(tmp_path / "b")
    finally:
        WHEEL_FILES = saved
    assert any("missing" in e and "defaults.yaml" in e for e in rc.verify(a, b, _pyproject(tmp_path)))


LOCK = {
    "package": [
        {
            "name": "app",
            "version": "1",
            "dependencies": [{"name": "a"}, {"name": "jwt", "extra": ["crypto"]}],
            "optional-dependencies": {"pdf": [{"name": "pdf"}]},
            "dev-dependencies": {"dev": [{"name": "pytest"}]},
        },
        {"name": "a", "version": "2", "dependencies": [{"name": "b"}], "sdist": {"hash": "sha256:aa"}},
        {"name": "b", "version": "3", "wheels": [{"hash": "sha256:bb"}]},
        {"name": "jwt", "version": "4", "optional-dependencies": {"crypto": [{"name": "crypto"}]}},
        {"name": "crypto", "version": "5", "dependencies": [{"name": "b"}]},
        {"name": "pdf", "version": "6", "dependencies": [{"name": "a"}]},
        {"name": "pytest", "version": "7"},
    ]
}


def test_closure_follows_extras_marks_optional_and_excludes_dev() -> None:
    got = rc.closure(LOCK, "app")
    assert got == {
        ("a", "2"): "required",
        ("b", "3"): "required",
        ("jwt", "4"): "required",
        ("crypto", "5"): "required",
        ("pdf", "6"): "optional",
    }


def test_closure_rejects_unlocked_dependency() -> None:
    lock = {"package": [{"name": "app", "version": "1", "dependencies": [{"name": "ghost"}]}]}
    with pytest.raises(SystemExit, match="ghost"):
        rc.closure(lock, "app")


def test_repository_sbom_is_deterministic_and_complete() -> None:
    one = rc.sbom(REPO / "uv.lock", REPO / "pyproject.toml")
    two = rc.sbom(REPO / "uv.lock", REPO / "pyproject.toml")
    assert one == two and one["bomFormat"] == "CycloneDX" and one["specVersion"] == "1.5"
    assert "timestamp" not in one["metadata"]
    names = {c["name"]: c for c in one["components"]}
    for runtime in ("anyio", "httpx", "mcp", "pydantic", "pyjwt", "cryptography", "trafilatura"):
        assert names[runtime]["scope"] == "required" and names[runtime]["hashes"]
    assert names["pypdf"]["scope"] == "optional"
    for dev in ("pytest", "ruff", "mypy", "bandit", "pip-audit", "tiktoken"):
        assert dev not in names


def test_check_against_uv_export() -> None:
    bom = {"components": [{"name": "Foo_Bar", "version": "1.0"}, {"name": "baz", "version": "2"}]}
    export = "foo-bar==1.0 \\\n    --hash=sha256:00\nbaz==2 ; sys_platform == 'win32'\n"
    assert rc.check_against(bom, export) == ""
    assert "only in export" in rc.check_against(bom, export + "qux==3\n")
