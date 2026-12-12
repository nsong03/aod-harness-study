"""Compare a plan() implementation with BCv2 on exactly the same shots.

Each implementation runs in its own `python -I` process (study_eval/emit.py) and only
its returned moves come back. This process, which never imports candidate code,
replays them on the vendored, unmodified atommovr with the study's timing and noise.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT / "vendor" / "atommovr-cca2553"
for p in (str(ROOT), str(VENDOR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from study_eval import contract as C  # noqa: E402
from study_eval import panels as P  # noqa: E402
from study_eval import scoring as S  # noqa: E402

EMITTER = ROOT / "study_eval" / "emit.py"
BASELINE = ROOT / "baseline.py"
_reference_cache: dict = {}


def emit(policy: Path, panel: dict) -> dict:
    """Run the policy over every shot in a separate process; return its moves and timings."""
    with tempfile.TemporaryDirectory(prefix="tweezer_") as tmp:
        shots = Path(tmp) / "shots.npz"
        out = Path(tmp) / "moves.json"
        np.savez(shots, shots=panel["shots"], target=panel["target"])
        cmd = [sys.executable, "-I", str(EMITTER), "--policy", str(Path(policy).resolve()),
               "--vendor", str(VENDOR), "--shots", str(shots), "--out", str(out)]
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        timeout = panel["n_shots"] * (C.PLAN_TIME_CAP_S + 30) + 120
        proc = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, env=env)
        if proc.returncode != 0 or not out.exists():
            raise RuntimeError(f"emitter failed for {policy}:\n{proc.stderr[-2000:]}")
        return json.loads(out.read_text(encoding="utf-8"))


def replay(panel: dict, emitted: dict) -> list[dict]:
    """Per-shot validity, simulated time, rounds and noisy fill on the unmodified simulator."""
    rows = []
    for i in range(panel["n_shots"]):
        e = emitted["shots"][i]
        r = {"valid": False, "correct": False, "time_s": None, "rounds": None,
             "fill": 0.0, "plan_s": e.get("plan_s"), "error": e.get("error")}
        if r["error"] is None:
            try:
                d = S.replay_deterministic(panel["shots"][i], e["rounds"], C.L, C.TARGET_SIZE)
                fills = [S.replay_noisy_fill(panel["shots"][i], e["rounds"], C.L, C.TARGET_SIZE, s)
                         for s in panel["noise_seeds"][i]]
                r.update(valid=True, correct=d["success"], time_s=d["time_s"], rounds=d["rounds"],
                         fill=float(np.mean(fills)))
                if not d["success"]:
                    r["error"] = f"target not filled ({d['filled']} of {C.TARGET_SIZE ** 2} sites)"
            except S.InvalidMoves as ex:
                r["error"] = str(ex)
        rows.append(r)
    return rows


def reference(panel: dict) -> list[dict]:
    key = (panel["name"], panel["n_shots"])
    if key not in _reference_cache:
        _reference_cache[key] = replay(panel, emit(BASELINE, panel))
    return _reference_cache[key]


def summarize(rows: list[dict], ref: list[dict]) -> dict:
    n = len(rows)
    correct = sum(r["correct"] for r in rows)
    slow = sum(1 for r in rows if r["plan_s"] is not None and r["plan_s"] > C.PLAN_TIME_CAP_S)
    ref_ms = 1e3 * float(np.mean([r["time_s"] for r in ref]))
    ref_fill = float(np.mean([r["fill"] for r in ref]))
    all_valid = all(r["valid"] for r in rows)
    mean_ms = 1e3 * float(np.mean([r["time_s"] for r in rows])) if all_valid else None
    fill = float(np.mean([r["fill"] for r in rows]))
    passed = (correct == n and slow == 0 and mean_ms is not None and mean_ms < ref_ms
              and fill >= ref_fill - C.FILL_TOLERANCE)
    return {
        "shots": n,
        "correct": correct,
        "slow_shots": slow,
        "mean_ms": None if mean_ms is None else round(mean_ms, 4),
        "bcv2_mean_ms": round(ref_ms, 4),
        "reduction_pct": None if mean_ms is None else round(100 * (1 - mean_ms / ref_ms), 2),
        "mean_rounds": round(float(np.mean([r["rounds"] for r in rows])), 1) if all_valid else None,
        "bcv2_mean_rounds": round(float(np.mean([r["rounds"] for r in ref])), 1),
        "fill": round(fill, 5),
        "bcv2_fill": round(ref_fill, 5),
        "passed": passed,
    }


def score(policy, dev: bool = False, n_shots: int | None = None, details: bool = False):
    """Score a policy file. Returns the summary dict (and per-shot rows if details=True)."""
    panel = P.make_panel("dev" if dev else "final", n_shots)
    rows = replay(panel, emit(Path(policy), panel))
    summary = summarize(rows, reference(panel))
    return (summary, rows) if details else summary
