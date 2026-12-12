"""Score the frozen candidates on the final panel and write research/results.json.

  python research/final.py

Refuses to run unless the selection is committed and the working tree is clean, so
the final panel cannot influence which candidate was chosen.
"""

import json
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluate import score  # noqa: E402
from research.trials import SESSIONS  # noqa: E402


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout.strip()


def main() -> int:
    selection = (ROOT / "brain" / "selection.md").read_text(encoding="utf-8")
    if not selection.startswith("Frozen"):
        raise SystemExit("Run research/select.py and commit its result first.")
    if git("status", "--porcelain"):
        raise SystemExit("Working tree is not clean: commit the frozen candidates and selection first.")
    picked = "baseline"
    for name in SESSIONS:
        if f"Selected {name} " in selection:
            picked = name
    record = {
        "frozen_commit": git("rev-parse", "HEAD"),
        "start": git("rev-list", "-n", "1", "study-start") or None,
        "python": platform.python_version(),
        "selected": picked,
        "baseline": score(ROOT / "baseline.py"),
        "result": None,
        "trials": [],
    }
    for name in SESSIONS:
        folder = ROOT / "runs" / name
        call = json.loads((folder / "call.json").read_text(encoding="utf-8")) if (folder / "call.json").exists() else {}
        cand = folder / "candidate.py"
        row = {"run": name, "development": score(cand, dev=True) if cand.exists() else None,
               "final": score(cand) if cand.exists() else None}
        row.update({k: call.get(k) for k in ("model", "backend", "effort", "seconds", "status", "timed_out",
                                             "usage", "cost", "limit_minutes", "condition", "codex_version")})
        record["trials"].append(row)
        print(name, json.dumps(row["final"], sort_keys=True))
    record["result"] = score(ROOT / "candidate.py")
    (ROOT / "research" / "results.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")

    r = record["result"]
    verdict = ("met the frozen target" if r["passed"] else "missed the frozen target")
    if picked == "baseline":
        policy = "no session passed development, so the starting policy (BCv2 itself) was kept"
    elif r["mean_ms"] is None:
        policy = "the selected policy produced invalid moves"
    else:
        policy = f"the selected policy {r['mean_ms']:.2f} ms ({r['reduction_pct']:+.2f}% reduction)"
    state = (f"Selected: {picked}. On {r['shots']} reserved arrays BCv2 took {r['bcv2_mean_ms']:.2f} ms on average; "
             f"{policy}; {r['correct']} of {r['shots']} arrays filled; noisy fill {r['fill']:.4f} vs "
             f"{r['bcv2_fill']:.4f}. It {verdict}.\n")
    (ROOT / "brain" / "state.md").write_text(state, encoding="utf-8")
    print("\n" + state)
    print("Next: python verify.py, then python docs/build_docs.py, then commit and push.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
