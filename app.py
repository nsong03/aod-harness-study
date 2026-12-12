"""Rearrange one loaded 30 x 30 tweezer array and report the simulated time.

  python app.py [SHOT] [--policy candidate.py]

SHOT picks one of the 10 development arrays (default 0). The policy's moves are
replayed on unmodified atommovr next to BCv2's moves for the same array.
"""

import argparse

import evaluate
from study_eval import contract as C
from study_eval import panels as P


def one_shot_panel(shot: int) -> dict:
    full = P.make_panel("dev", shot + 1)
    return {"name": f"dev-shot-{shot}", "n_shots": 1, "shots": full["shots"][shot:shot + 1],
            "target": full["target"], "noise_seeds": full["noise_seeds"][shot:shot + 1]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("shot", type=int, nargs="?", default=0)
    ap.add_argument("--policy", default="candidate.py")
    a = ap.parse_args()
    panel = one_shot_panel(a.shot)
    atoms = int(panel["shots"][0].sum())
    print(f"Development array {a.shot}: {atoms} atoms in {C.L * C.L} tweezers, "
          f"{C.TARGET_SIZE ** 2} target sites")
    for label, path in (("BCv2 (starting policy)", evaluate.BASELINE), (a.policy, a.policy)):
        r = evaluate.replay(panel, evaluate.emit(path, panel))[0]
        if r["valid"]:
            print(f"  {label:24s} {1e3 * r['time_s']:7.2f} ms  {r['rounds']:4d} rounds  "
                  f"target {'filled' if r['correct'] else 'NOT filled'}")
        else:
            print(f"  {label:24s} invalid: {r['error']}")


if __name__ == "__main__":
    main()
