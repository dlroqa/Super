import json
import os
import subprocess
import sys

import pytest

from tests.conftest import CORPUS, REPO

pytestmark = pytest.mark.slow


def run(*args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "DRE_CACHE_ENABLED": "0"}
    return subprocess.run(
        [sys.executable, "-m", "dre", *args], capture_output=True, text=True, env=env, cwd=REPO, timeout=60
    )


def test_cli_research_json() -> None:
    r = run(
        "research",
        "When was Quillon 4.2 released?",
        "--fact",
        "Quillon 4.2 release date",
        "--backend",
        "fixture",
        "--fixture-dir",
        str(CORPUS),
    )
    assert r.returncode == 0, r.stderr
    packet = json.loads(r.stdout)
    assert packet["status"] == "COMPLETE" and packet["evidence"]


def test_cli_text_format_and_invalid_input() -> None:
    r = run(
        "research",
        "Quillon 4.2 memory",
        "--format",
        "text",
        "--backend",
        "fixture",
        "--fixture-dir",
        str(CORPUS),
    )
    assert r.returncode == 0 and r.stdout.startswith("status: ")
    bad = run(
        "research", "x", "--max-evidence-tokens", "5", "--backend", "fixture", "--fixture-dir", str(CORPUS)
    )
    assert bad.returncode == 2 and "invalid request" in bad.stderr


def test_cli_schema_and_version() -> None:
    r = run("schema")
    assert r.returncode == 0 and json.loads(r.stdout)["input"]["additionalProperties"] is False
    v = run("--version")
    assert v.returncode == 0 and v.stdout.startswith("dre ")


def test_cli_missing_fixture_dir_is_config_error() -> None:
    r = run("research", "x", "--backend", "fixture")
    assert r.returncode == 2 and "corpus directory" in r.stderr
