"""Paths and small helpers shared by the campaign scripts."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor" / "atommovr-cca2553"
RUNS = ROOT / "runs"
TEMPLATES = ROOT / "templates"
PROMPTS = ROOT / "prompts"
PACKET = ROOT / "refs" / "packet"
DEFAULT_CAMPAIGN_ROOT = ROOT.parent / "aod-campaigns"
PREREG = ROOT / "prereg.json"

sys.path.insert(0, str(ROOT))


def load_json(p: Path) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def save_json(p: Path, d: dict) -> None:
    Path(p).write_text(json.dumps(d, indent=1, default=str) + "\n", encoding="utf-8")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_hash(root: Path, exclude_top: tuple[str, ...] = ()) -> str:
    """Stable hash of a directory's files (relative path + normalised content)."""
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if not p.is_file() or "__pycache__" in rel or rel.split("/")[0] in exclude_top or rel.startswith(".git/"):
            continue
        h.update(rel.encode())
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def git(cwd: Path, *args, check=True) -> str:
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and out.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {out.stderr.strip()}")
    return out.stdout.strip()


GIT_ID = ["-c", "user.name=study", "-c", "user.email=study@localhost", "-c", "commit.gpgsign=false"]


def rmtree(p: Path) -> None:
    def onerror(func, path, _exc):
        os.chmod(path, stat.S_IWRITE)
        func(path)

    shutil.rmtree(p, onerror=onerror)


def run_dir(cid: str) -> Path:
    return RUNS / cid


def load_campaign(cid: str) -> dict:
    p = run_dir(cid) / "campaign.json"
    if not p.exists():
        raise SystemExit(f"no campaign '{cid}' (missing {p})")
    return load_json(p)
