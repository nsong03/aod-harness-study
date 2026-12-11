"""File hashes that pin the evaluator, the shared scoring code and the vendored simulator.

python evaluator/manifest.py --write   # record current hashes (done once, before the study)
python evaluator/manifest.py           # check; exit 1 on mismatch
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor" / "atommovr-cca2553"
MANIFEST = ROOT / "evaluator" / "MANIFEST.json"


def file_hash(p: Path) -> str:
    # normalise line endings so a Windows checkout (CRLF) hashes the same
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def package_files(pkg_root: Path) -> list[Path]:
    """atommovr package source files, excluding its own test-suite and caches."""
    out = []
    for p in sorted(pkg_root.rglob("*.py")):
        rel = p.relative_to(pkg_root).as_posix()
        if "__pycache__" in rel or rel.startswith("tests/"):
            continue
        out.append(p)
    return out


def tracked_files() -> dict[str, Path]:
    files = {}
    for sub in ("study_eval", "evaluator"):
        for p in sorted((ROOT / sub).glob("*.py")):
            files[p.relative_to(ROOT).as_posix()] = p
    for p in package_files(VENDOR / "atommovr"):
        files[p.relative_to(ROOT).as_posix()] = p
    return files


def compute() -> dict[str, str]:
    return {k: file_hash(p) for k, p in tracked_files().items()}


def pristine_package_hashes() -> dict[str, str]:
    """Hashes of atommovr/ package files keyed by path relative to the repo root
    (used inside workspaces to report simulator edits)."""
    base = VENDOR
    return {p.relative_to(base).as_posix(): file_hash(p) for p in package_files(VENDOR / "atommovr")}


def check() -> list[str]:
    if not MANIFEST.exists():
        return ["evaluator/MANIFEST.json missing (run: python evaluator/manifest.py --write)"]
    want = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
    have = compute()
    problems = []
    for k in sorted(set(want) | set(have)):
        if k not in have:
            problems.append(f"missing: {k}")
        elif k not in want:
            problems.append(f"untracked new file: {k}")
        elif want[k] != have[k]:
            problems.append(f"modified: {k}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    if a.write:
        MANIFEST.write_text(json.dumps({"files": compute()}, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {MANIFEST}")
        return 0
    probs = check()
    if probs:
        print("Evaluator manifest MISMATCH:\n  " + "\n  ".join(probs))
        return 1
    print("Evaluator manifest OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
