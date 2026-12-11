"""Run one algorithm over a panel and write its moves as plain integers.

Runs in its own process (launched with `python -I`) so that candidate code never
shares an interpreter with the scorer. It imports `atommovr` and `submission`
ONLY from --checkout, and deliberately imports nothing from the study repo.

Usage:
  python -I emit_moves.py --checkout DIR --panel panel.npz --spec spec.json \
         --algo submission|bcv2|<BuiltinClassName> --out moves.json.gz
"""

from __future__ import annotations

import argparse
import gzip
import json
import operator
import os
import platform
import sys
import time
import traceback


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkout", required=True)
    ap.add_argument("--panel", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--algo", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    checkout = os.path.realpath(args.checkout)
    sys.path.insert(0, checkout)
    os.chdir(os.path.dirname(os.path.realpath(args.out)))

    import numpy as np

    import atommovr

    am_file = os.path.realpath(atommovr.__file__)
    if not am_file.startswith(checkout + os.sep):
        print(f"[emit] atommovr resolved to {am_file}, outside {checkout}; refusing", file=sys.stderr)
        return 3

    from atommovr.utils.AtomArray import AtomArray
    from atommovr.utils.core import Configurations, PhysicalParams
    from atommovr.utils.errormodels import ZeroNoise

    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    data = np.load(args.panel)
    shots = data["shots"]
    L = int(data["L"])
    ts = int(data["target_size"])

    load_error = None
    algo = None
    if args.algo == "submission":
        try:
            import submission  # noqa: E402  (from the checkout root)

            sub_file = os.path.realpath(submission.__file__)
            if not sub_file.startswith(checkout + os.sep):
                print(f"[emit] submission resolved to {sub_file}, outside {checkout}; refusing", file=sys.stderr)
                return 3
            algo = submission.get_algorithm()
        except Exception as e:  # noqa: BLE001  -> every shot is recorded as failed
            load_error = f"loading submission failed: {type(e).__name__}: {str(e)[:300]}"
    else:
        import atommovr.algorithms as A

        name = {"bcv2": "BCv2"}.get(args.algo, args.algo)
        algo = getattr(A, name)()

    out = {
        "algo": args.algo,
        "algo_repr": None,
        "atommovr_file": am_file,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "machine": platform.platform(),
        "processor": platform.processor(),
        "shots": [],
    }
    try:
        out["algo_repr"] = repr(algo)[:200]
    except Exception:  # noqa: BLE001
        out["algo_repr"] = "<repr failed>"

    for i in range(shots.shape[0]):
        arr = AtomArray(
            [L, L], n_species=1,
            params=PhysicalParams(AOD_speed=spec["aod_speed"], spacing=spec["spacing"],
                                  loading_prob=spec["load_prob"]),
            error_model=ZeroNoise(),
        )
        arr.generate_target(Configurations.MIDDLE_FILL, middle_size=[ts, ts])
        arr.matrix = shots[i].astype(np.uint8).reshape(L, L, 1).copy()
        rec = {"index": i, "rounds": [], "plan_s": None, "error": None}
        if load_error is not None:
            rec["error"] = load_error
            out["shots"].append(rec)
            continue
        try:
            t0 = time.perf_counter()
            result = algo.get_moves(arr)
            rec["plan_s"] = time.perf_counter() - t0
            move_set = result[1]
            rounds = []
            for k, rnd in enumerate(move_set or []):
                if not isinstance(rnd, (list, tuple)):
                    raise TypeError(f"round {k} is {type(rnd).__name__}, expected list of Move")
                rounds.append([[operator.index(m.from_row), operator.index(m.from_col),
                                operator.index(m.to_row), operator.index(m.to_col)] for m in rnd])
            rec["rounds"] = rounds
        except Exception as e:  # noqa: BLE001
            rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"
            rec["traceback"] = traceback.format_exc()[-1500:]
            rec["rounds"] = []
        out["shots"].append(rec)

    tmp = args.out + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(out, f)
    os.replace(tmp, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
