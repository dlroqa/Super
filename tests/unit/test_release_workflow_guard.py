"""The release workflow stays validation-only (REQ-GOV-001/GOV-008, V05-RC §23-§24)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("check_docs", REPO / "scripts" / "check_docs.py")
assert _spec and _spec.loader
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
WF = (REPO / ".github/workflows/release.yml").read_text(encoding="utf-8")


def test_repository_release_workflow_is_validation_only() -> None:
    assert C.release_workflow_errors() == []
    assert "workflow_dispatch" in WF and "Clean install" in WF


@pytest.mark.parametrize(
    "addition",
    [
        "      - uses: actions/upload-artifact@x\n",
        "      - uses: pypa/gh-action-pypi-publish@x\n",
        "      - run: uv publish\n",
        "      - run: gh release create v1\n",
        "      - run: docker push ghcr.io/x/y\n",
        "      - run: git push origin v1\n",
        "        env: { TOKEN: ${{ secrets.PYPI }} }\n",
    ],
)
def test_publishing_constructs_are_rejected(addition: str) -> None:
    assert C.release_workflow_errors(WF + addition)


def test_write_permissions_are_rejected() -> None:
    assert C.release_workflow_errors(WF.replace("contents: read", "contents: write"))
    assert C.release_workflow_errors(WF + "    permissions:\n      id-token: write\n")


def test_comments_do_not_count() -> None:
    assert C.release_workflow_errors(WF + "# no upload-artifact, no twine, no secrets.\n") == []
