"""Can the target be met just by tuning BCv2's exposed parameter (batch_fractions)?

  python reference/bcv2_param_sweep.py      # first 10 development shots, noiseless replay
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "vendor" / "atommovr-cca2553"), str(ROOT)]

import numpy as np  # noqa: E402
from atommovr.algorithms import BCv2  # noqa: E402
from study_eval import panels as P, scoring as S  # noqa: E402

N = 10
panel = P.make_panel("dev")


def run(algo):
    times, ok = [], 0
    for i in range(N):
        arr = S.make_array(30, 22, panel["shots"][i], S._counting_model_class()())
        _, mv, _ = algo.get_moves(arr)
        try:
            d = S.replay_deterministic(panel["shots"][i], S.serialize_move_set(mv), 30, 22)
            times.append(d["time_s"]); ok += d["success"]
        except S.InvalidMoves:
            times.append(np.nan)
    return float(np.mean(times)), ok


base, _ = run(BCv2())
print(f"default batch_fractions: {1e3 * base:.2f} ms")
for bf in ([0.05, 0.05], [0.1, 0.1], [0.25, 0.25], [0.3, 0.6], [0.5, 0.5], [0.5, 0.75], [0.5, 0.9],
           [0.7, 0.7], [0.75, 0.5], [0.9, 0.5], [0.9, 0.9], [0.99, 0.99], [0.25, 1.0]):
    try:
        t, ok = run(BCv2(batch_fractions=bf))
        print(f"{str(bf):14s} {1e3 * t:7.2f} ms  reduction {100 * (1 - t / base):+6.1f}%  correct {ok}/{N}")
    except Exception as e:  # noqa: BLE001
        print(f"{str(bf):14s} error: {e}")
