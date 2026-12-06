"""Execute README code blocks marked with ``<!-- ci-example -->`` (DOC-005).

Bash blocks run with ``bash -euo pipefail``; Python blocks run with the current interpreter.
All examples use the deterministic fixture backend, so no live network is involved.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERN = re.compile(r"<!-- ci-example -->\n```(bash|python)\n(.*?)```", re.S)


def main() -> int:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    blocks = PATTERN.findall(text)
    if not blocks:
        print("no ci-example blocks found", file=sys.stderr)
        return 1
    env = {**os.environ, "DRE_CACHE_ENABLED": "0"}
    failures = 0
    for i, (lang, code) in enumerate(blocks, 1):
        cmd = ["bash", "-euo", "pipefail", "-c", code] if lang == "bash" else [sys.executable, "-c", code]
        try:
            r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=180)
        except subprocess.TimeoutExpired:
            print(f"[{i}] {lang}: TIMEOUT", file=sys.stderr)
            failures += 1
            continue
        ok = r.returncode == 0
        print(f"[{i}] {lang}: {'OK' if ok else f'FAILED ({r.returncode})'}")
        print("    " + (r.stdout.strip()[:400] or "(no stdout)").replace("\n", "\n    "))
        if not ok:
            print(r.stderr[-2000:], file=sys.stderr)
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
