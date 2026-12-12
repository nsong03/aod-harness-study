"""Reproduce every saved score without network access or a model account.

  python verify.py
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from check_example import check

ROOT = Path(__file__).resolve().parent


def score(path, dev=False):
    cmd = [sys.executable, "score.py", str(path)] + (["--dev"] if dev else [])
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=1800)
    data = json.loads(proc.stdout)
    assert proc.returncode == (0 if data["passed"] else 1)
    return data


def vendored_hash():
    root = ROOT / "vendor" / "atommovr-cca2553" / "atommovr"
    h = hashlib.sha256()
    for p in sorted(root.rglob("*.py")):
        rel = p.relative_to(root).as_posix()
        if "__pycache__" in rel:
            continue
        h.update(rel.encode())
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


if __name__ == "__main__":
    upstream = json.loads((ROOT / "vendor" / "upstream.json").read_text(encoding="utf-8"))
    assert vendored_hash() == upstream["package_sha256"], "vendored atommovr differs from vendor/upstream.json"
    check()
    results = ROOT / "research" / "results.json"
    if not results.exists():
        base = score("baseline.py", dev=True)
        assert base["reduction_pct"] == 0.0 and not base["passed"]
        print("Vendored atommovr matches its pinned hash; worked example and BCv2 self-check reproduce.")
        print("No recorded runs yet (research/results.json is written by research/final.py).")
        raise SystemExit(0)
    record = json.loads(results.read_text(encoding="utf-8"))
    assert score("baseline.py") == record["baseline"]
    for row in record["trials"]:
        file = ROOT / "runs" / row["run"] / "candidate.py"
        if not file.exists():
            assert row["development"] is None and row["final"] is None, row["run"]
            continue
        assert score(file, True) == row["development"], row["run"]
        assert score(file) == row["final"], row["run"]
    if record["selected"] != "baseline":
        assert (ROOT / "candidate.py").read_bytes() == (ROOT / "runs" / record["selected"] / "candidate.py").read_bytes()
    assert score("candidate.py") == record["result"]
    print(f"Reproduced the starting policy, {len(record['trials'])} session entries and the selected result.")
    print("Selected candidate meets the frozen target:", record["result"]["passed"])
