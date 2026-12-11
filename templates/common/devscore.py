"""Development check: score submission.py against BCv2 on the development shots.

  python devscore.py                  # all 50 development shots, all four criteria
  python devscore.py --shots 10       # first 10 shots only
  python devscore.py --no-noise       # skip the noisy-fill criterion (faster)

Runs on THIS checkout's simulator. The final score uses hidden shots and an
unmodified copy of atommovr (see TASK.md).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from study_eval import contract as C  # noqa: E402
from study_eval import panels as P  # noqa: E402
from study_eval import scoring as S  # noqa: E402


def emit(algo, panel) -> dict:
    shots = []
    for i in range(panel["n_shots"]):
        arr = S.make_array(panel["L"], panel["target_size"], panel["shots"][i], S._counting_model_class()())
        rec = {"index": i, "rounds": [], "plan_s": None, "error": None}
        try:
            t0 = time.perf_counter()
            result = algo.get_moves(arr)
            rec["plan_s"] = time.perf_counter() - t0
            rec["rounds"] = S.serialize_move_set(result[1])
        except Exception as e:  # noqa: BLE001
            rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"
        shots.append(rec)
    return {"shots": shots}


def evaluate(n_shots: int | None = None, with_noise: bool = True) -> dict:
    from atommovr.algorithms import BCv2

    panel = P.make_panel("dev")
    if n_shots is not None and n_shots < panel["n_shots"]:
        panel["shots"] = panel["shots"][:n_shots]
        panel["noise_seeds"] = panel["noise_seeds"][:n_shots]
        panel["n_shots"] = n_shots
    thr = C.thresholds()

    t0 = time.perf_counter()
    ref_emit = emit(BCv2(), panel)
    try:
        import importlib

        if "submission" in sys.modules:
            importlib.reload(sys.modules["submission"])
        import submission

        algo = submission.get_algorithm()
        cand_emit = emit(algo, panel)
    except Exception as e:  # noqa: BLE001
        err = f"loading submission failed: {type(e).__name__}: {str(e)[:300]}"
        cand_emit = {"shots": [{"index": i, "rounds": [], "plan_s": None, "error": err}
                               for i in range(panel["n_shots"])]}
    t_emit = time.perf_counter() - t0
    ref = S.score_panel(panel, ref_emit, with_noise)
    cand = S.score_panel(panel, cand_emit, with_noise)
    cmp_ = S.compare(cand, ref, thr, with_noise=with_noise)
    return {"panel_shots": panel["n_shots"], "thresholds": thr, "reference": ref, "candidate": cand,
            "comparison": cmp_, "seconds": {"emit": t_emit, "total": time.perf_counter() - t0},
            "with_noise": with_noise}


def ms(x):
    return "nan" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{1e3 * x:.2f} ms"


def print_report(res: dict) -> None:
    r, c, k = res["reference"]["aggregate"], res["candidate"]["aggregate"], res["comparison"]
    thr = res["thresholds"]
    print(f"Development check: {res['panel_shots']} shots"
          + ("" if res["with_noise"] else " (noise criterion skipped)"))
    print(f"{'':26s}{'BCv2':>13s}{'submission':>13s}")
    print(f"{'mean simulated time':26s}{ms(r['mean_time_s']):>13s}{ms(c['mean_time_s']):>13s}")
    print(f"{'noiseless success':26s}{r['n_success']:>9d}/{r['n_shots']:<3d}{c['n_success']:>9d}/{c['n_shots']:<3d}")
    if res["with_noise"]:
        print(f"{'mean fill (noisy)':26s}{r['mean_fill_noisy']:>13.4f}{c['mean_fill_noisy']:>13.4f}")
    print(f"{'median planning time':26s}{ms(r['median_plan_s']):>13s}{ms(c['median_plan_s']):>13s}")
    tr = k["time_reduction"]
    print(f"time reduction vs BCv2: {'nan' if math.isnan(tr) else f'{100 * tr:.1f}%'}"
          f"  (target: at least {100 * thr['time_reduction_target']:.0f}%)")
    if c.get("first_error"):
        print(f"first failed shot: {c['first_error']}")
    names = {"time": "time", "noiseless_success": "correctness", "fill": "loss (noisy fill)",
             "planning_time": "planning time"}
    for key, ok in k["checks"].items():
        print(f"  [{'PASS' if ok else 'MISS'}] {names.get(key, key)}")
    print(f"DEV VERDICT: {'PASS' if k['pass'] else 'MISS'}"
          + ("" if res["with_noise"] else " (without noise criterion)"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--shots", type=int, default=None)
    ap.add_argument("--no-noise", action="store_true")
    ap.add_argument("--json", help="also write the full result to this file")
    a = ap.parse_args()
    res = evaluate(a.shots, with_noise=not a.no_noise)
    print_report(res)
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    return 0 if res["comparison"]["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
