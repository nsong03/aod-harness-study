"""Run one plan() implementation over a panel in its own process and save its moves.

Launched by evaluate.py as `python -I emit.py --policy FILE --vendor DIR --shots NPZ --out JSON`.
It imports `atommovr` only from --vendor and the policy only from FILE, and imports
nothing from this repository, so candidate code never shares an interpreter with the
scorer. Errors are recorded per shot instead of stopping the run.
"""

import argparse
import importlib.util
import json
import operator
import os
import sys
import time
import traceback


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--policy", required=True)
    ap.add_argument("--vendor", required=True)
    ap.add_argument("--shots", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    sys.path.insert(0, os.path.realpath(a.vendor))
    import numpy as np

    data = np.load(a.shots)
    shots, target = data["shots"], data["target"]
    target_list = target.astype(int).tolist()

    load_error, plan = None, None
    try:
        spec = importlib.util.spec_from_file_location("policy_under_test", os.path.realpath(a.policy))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        plan = mod.plan
    except Exception as e:  # noqa: BLE001
        load_error = f"loading {os.path.basename(a.policy)} failed: {type(e).__name__}: {str(e)[:300]}"

    out = {"python": sys.version.split()[0], "numpy": np.__version__, "shots": []}
    for i in range(shots.shape[0]):
        rec = {"index": i, "rounds": [], "plan_s": None, "error": load_error}
        if load_error is None:
            try:
                occ = shots[i].astype(int).tolist()
                t0 = time.perf_counter()
                rounds = plan(occ, [row[:] for row in target_list])
                rec["plan_s"] = time.perf_counter() - t0
                clean = []
                for k, rnd in enumerate(rounds or []):
                    if not isinstance(rnd, (list, tuple)):
                        raise TypeError(f"round {k} is a {type(rnd).__name__}, expected a list of moves")
                    clean.append([[operator.index(x) for x in mv] for mv in rnd])
                rec["rounds"] = clean
            except Exception as e:  # noqa: BLE001
                rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"
                rec["traceback"] = traceback.format_exc()[-1200:]
                rec["rounds"] = []
        out["shots"].append(rec)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f)
    return 0


if __name__ == "__main__":
    sys.exit(main())
