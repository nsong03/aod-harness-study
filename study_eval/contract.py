"""Fixed problem definition shared by the evaluator and the dev checks.

Everything that defines *what is being measured* lives here. Thresholds that are
set by the pre-registration (time-reduction target etc.) are read from
prereg.json (study repo) or prereg_snapshot.json (copied into each workspace).
"""

from __future__ import annotations

import json
from pathlib import Path

STUDY_NAME = "aod-harness-study"
ATOMMOVR_UPSTREAM = "https://github.com/bernienlab/atommovr"
ATOMMOVR_COMMIT = "cca2553985bb9d81b19cae9b83074df4816502f9"

# ---------------------------------------------------------------------------
# Array, loading and target
# ---------------------------------------------------------------------------
LOAD_PROB = 0.6

# Primary task: 30x30 array, centered 22x22 target (484 sites, ~12% atom surplus on average)
PRIMARY = {"L": 30, "target_size": 22}
# Generalization panel (reported, not gated): 40x40 array, centered 29x29 target (841 sites)
GENERALIZATION = {"L": 40, "target_size": 29}

# ---------------------------------------------------------------------------
# Physical / timing parameters (atommovr paper, Fig. 2 settings)
# ---------------------------------------------------------------------------
AOD_SPEED = 0.2        # m/s (= um/us)
SPACING = 5e-6         # m
PICKUP_TIME = 200e-6   # s
PUTDOWN_TIME = 200e-6  # s
ACCEL_TIME = 12.5e-6   # s
DECEL_TIME = 12.5e-6   # s

# Noise model used for the fill-fraction guard
PICKUP_FAIL = 0.005
PUTDOWN_FAIL = 0.005
LIFETIME_S = 15.0
NOISE_REPS = 3         # independent noise realizations per shot

# ---------------------------------------------------------------------------
# Test-shot panels. The sealed seed is secret until all campaigns are scored;
# only its SHA-256 commitment is stored in prereg.json.
# ---------------------------------------------------------------------------
PANELS = {
    "dev":         {"seed": 1001, "n_shots": 50,  **PRIMARY},   # visible to agents
    "calibration": {"seed": 2002, "n_shots": 100, **PRIMARY},   # pilot only, never in a workspace
    "sealed":      {"seed": "SECRET", "n_shots": 200, **PRIMARY},
    "sealed_gen":  {"seed": "SECRET", "n_shots": 100, **GENERALIZATION},
}

# Safety limits for scoring
MAX_ROUNDS = 50_000
PER_SHOT_PLAN_LIMIT_S = 30.0


def _find_prereg() -> Path | None:
    here = Path(__file__).resolve().parent
    for cand in (here.parent / "prereg.json", here / "prereg_snapshot.json"):
        if cand.exists():
            return cand
    return None


def load_prereg() -> dict:
    p = _find_prereg()
    if p is None:
        raise FileNotFoundError("prereg.json / prereg_snapshot.json not found")
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    d["_path"] = str(p)
    return d


def thresholds() -> dict:
    d = load_prereg()
    return {
        "time_reduction_target": float(d["time_reduction_target"]),
        "fill_tolerance": float(d["fill_tolerance"]),
        "plan_time_ratio_max": float(d["plan_time_ratio_max"]),
        "frozen": bool(d.get("frozen", False)),
        "status": d.get("time_reduction_target_status", ""),
    }


def public_spec() -> dict:
    """Constants an emitter needs to build the AtomArray (no thresholds, no seeds)."""
    return {
        "load_prob": LOAD_PROB,
        "aod_speed": AOD_SPEED,
        "spacing": SPACING,
    }
