"""Development benchmark with diagnostics and an automatic run log.

  python tools/devbench.py --quick                 # 10 shots, no noise: validity + time
  python tools/devbench.py --note "exp 003: ..."   # full development check, logged
  python tools/devbench.py --clock                 # elapsed time in the session

Same scoring as devscore.py (it calls devscore.evaluate), plus:
  * cost breakdown: where the simulated time goes (pickup/putdown/accel/decel/transport)
  * worst shots and the first invalid round
  * simulator-integrity check (edits the final scorer would ignore)
  * appends a summary line to brain/runs.jsonl and shows the best run so far
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import devscore  # noqa: E402
from study_eval import contract as C  # noqa: E402

LOG = ROOT / "brain" / "runs.jsonl"
START = ROOT / ".campaign_start"
CORE = ("atommovr/utils/", "atommovr/algorithms/Algorithm_class.py", "atommovr/__init__.py")


def elapsed_min() -> float | None:
    if not START.exists():
        return None
    t0 = dt.datetime.fromisoformat(START.read_text(encoding="utf-8").strip())
    return (dt.datetime.now(dt.timezone.utc) - t0).total_seconds() / 60.0


def integrity() -> list[str]:
    ref = ROOT / "study_eval" / "pristine_hashes.json"
    if not ref.exists():
        return ["(pristine_hashes.json missing; integrity check skipped)"]
    want = json.loads(ref.read_text(encoding="utf-8"))
    changed = []
    for rel, h in sorted(want.items()):
        if not rel.startswith(CORE):
            continue
        p = ROOT / rel
        if not p.exists():
            changed.append(f"deleted: {rel}")
        elif hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != h:
            changed.append(f"modified: {rel}")
    return changed


def ms(x):
    return "nan" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{1e3 * x:8.2f}"


def breakdown(res: dict) -> None:
    rows = [("pickup", C.PICKUP_TIME), ("putdown", C.PUTDOWN_TIME), ("accel", C.ACCEL_TIME), ("decel", C.DECEL_TIME)]
    r, c = res["reference"]["aggregate"], res["candidate"]["aggregate"]
    print("\nWhere the simulated time goes (means per shot, valid shots only)")
    print(f"{'':22s}{'BCv2':>22s}{'submission':>22s}")
    for name, t in rows:
        rr, cc = r[f"mean_{name}_rounds"], c[f"mean_{name}_rounds"]
        print(f"{name + ' rounds':22s}{rr:9.1f} ={ms(rr * t)} ms{cc:9.1f} ={ms(cc * t)} ms")
    print(f"{'transport':22s}{'':10s}{ms(r['mean_transport_s'])} ms{'':10s}{ms(c['mean_transport_s'])} ms")
    print(f"{'total':22s}{'':10s}{ms(r['mean_time_valid_only_s'])} ms{'':10s}{ms(c['mean_time_valid_only_s'])} ms")
    print(f"{'rounds':22s}{r['mean_rounds']:22.1f}{c['mean_rounds']:22.1f}")
    print(f"{'atom-steps':22s}{r['mean_atom_moves']:22.1f}{c['mean_atom_moves']:22.1f}")
    print(f"{'max tones (h, v)':22s}{str((r['max_h_tones'], r['max_v_tones'])):>22s}{str((c['max_h_tones'], c['max_v_tones'])):>22s}")
    print(f"{'collision losses':22s}{r['total_collision_losses']:22d}{c['total_collision_losses']:22d}")


def worst(res: dict, k: int = 3) -> None:
    cs, rs = res["candidate"]["per_shot"], res["reference"]["per_shot"]
    failed = [x for x in cs if not x.get("success")]
    if failed:
        print(f"\nFailed shots: {len(failed)} of {len(cs)}. First 3:")
        for x in failed[:3]:
            why = x.get("error") or f"target not filled ({x.get('filled')} of {C.PRIMARY['target_size'] ** 2} sites)"
            print(f"  shot {x['index']}: {why}")
    ratios = [(x["time_s"] / y["time_s"], x["index"]) for x, y in zip(cs, rs) if x.get("valid") and y.get("valid")]
    if ratios:
        ratios.sort(reverse=True)
        print("Slowest shots relative to BCv2: " + ", ".join(f"shot {i}: {q:.2f}x" for q, i in ratios[:k]))


def best_so_far() -> dict | None:
    if not LOG.exists():
        return None
    best = None
    for line in LOG.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("all_correct") and d.get("time_reduction") is not None:
            if best is None or d["time_reduction"] > best["time_reduction"]:
                best = d
    return best


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quick", action="store_true", help="10 shots, no noise")
    ap.add_argument("--shots", type=int)
    ap.add_argument("--no-noise", action="store_true")
    ap.add_argument("--note", default="")
    ap.add_argument("--clock", action="store_true")
    a = ap.parse_args()

    el = elapsed_min()
    budget = C.load_prereg().get("campaign_minutes", 60)
    if a.clock:
        print("no session start recorded" if el is None else f"elapsed: {el:.1f} of {budget} minutes")
        return 0

    n = 10 if a.quick else a.shots
    noise = not (a.quick or a.no_noise)
    res = devscore.evaluate(n, with_noise=noise)
    devscore.print_report(res)
    breakdown(res)
    worst(res)

    changed = integrity()
    if changed:
        print("\nSimulator files differ from the pristine copy (the final scorer ignores these edits):")
        for c in changed:
            print("  " + c)

    k, c = res["comparison"], res["candidate"]["aggregate"]
    entry = {
        "time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "elapsed_min": None if el is None else round(el, 1),
        "submission_sha": hashlib.sha256((ROOT / "submission.py").read_bytes()).hexdigest()[:12],
        "note": a.note,
        "shots": res["panel_shots"],
        "noise": noise,
        "time_reduction": None if math.isnan(k["time_reduction"]) else round(k["time_reduction"], 4),
        "all_correct": c["n_success"] == c["n_shots"],
        "checks": k["checks"],
        "dev_pass": k["pass"],
        "mean_time_ms": None if math.isnan(c["mean_time_s"]) else round(1e3 * c["mean_time_s"], 3),
        "mean_rounds": round(c["mean_rounds"], 1) if not math.isnan(c["mean_rounds"]) else None,
        "plan_ratio": round(k["plan_ratio"], 3) if not math.isnan(k["plan_ratio"]) else None,
        "fill_diff": round(k["fill_diff"], 4) if "fill_diff" in k else None,
        "simulator_edits": len(changed),
    }
    prev_best = best_so_far()
    LOG.parent.mkdir(exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")

    print()
    if prev_best:
        print(f"Best earlier correct run: {100 * prev_best['time_reduction']:.1f}% reduction "
              f"(at {prev_best['time']}, {prev_best['shots'] or 'all'} shots, note: {prev_best['note']!r})")
    print("Logged to brain/runs.jsonl"
          + ("" if el is None else f" | elapsed {el:.1f} of {budget} min"))
    return 0 if k["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
