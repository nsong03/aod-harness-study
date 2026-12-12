"""Independently rescore the seven supervised Codex sessions.

  python research/rescore.py            (writes research/sessions.json)

Each session's final candidate.py (copied unchanged into runs/study-N/) is run through
the frozen evaluator on the 10 development arrays and the 50 reserved arrays, next to
unchanged BCv2. Besides the official pass rule this records, per array: simulated time,
rounds, how many rounds paid pickup/putdown/acceleration/deceleration, travel time,
noisy fill and planning time, so the time savings can be attributed. It also replans
the development arrays a second time to check determinism.
"""

from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import evaluate as E  # noqa: E402
from study_eval import contract as C  # noqa: E402
from study_eval import panels as P  # noqa: E402
from study_eval import scoring as S  # noqa: E402

STUDIES = {
    1: {"prompt": "detailed", "chat": "https://chatgpt.com/s/cx_6b1cbcf01c948191a9c50d859265ae93"},
    2: {"prompt": "detailed", "chat": "https://chatgpt.com/s/cx_6b1cbd0425f88191b78bda3620fcf098"},
    3: {"prompt": "detailed", "chat": "https://chatgpt.com/s/cx_6b1cbd0f829881919e383cfa91441a43"},
    4: {"prompt": "short", "chat": "https://chatgpt.com/s/cx_6b1cbd19bfd081919f7e2ebd2ba6b3bd"},
    5: {"prompt": "short", "chat": "https://chatgpt.com/s/cx_6b1cbd252f6481919b01da3ae2ee2602"},
    6: {"prompt": "expert-outline", "chat": "https://chatgpt.com/s/cx_6b1cbe769f948191b9382192adf8ba0f"},
    7: {"prompt": "expert-outline", "chat": "https://chatgpt.com/s/cx_6b1cbe8005408191a10adc4944898c34"},
}
FIELDS = ("time_s", "transport_s", "rounds", "pickup_rounds", "putdown_rounds", "accel_rounds",
          "decel_rounds", "atom_moves", "collision_losses")


def run(policy: Path, panel: dict) -> tuple[list[dict], dict]:
    em = E.emit(policy, panel)
    rows = []
    for i in range(panel["n_shots"]):
        e = em["shots"][i]
        row = {"plan_s": e.get("plan_s"), "error": e.get("error"), "valid": False, "correct": False,
               "time_s": None, "rounds": None, "fill": 0.0}
        if row["error"] is None:
            try:
                d = S.replay_deterministic(panel["shots"][i], e["rounds"], C.L, C.TARGET_SIZE)
                fills = [S.replay_noisy_fill(panel["shots"][i], e["rounds"], C.L, C.TARGET_SIZE, s)
                         for s in panel["noise_seeds"][i]]
                row.update({k: d[k] for k in FIELDS}, valid=True, correct=d["success"],
                           fill=float(np.mean(fills)))
            except S.InvalidMoves as ex:
                row["error"] = str(ex)
        rows.append(row)
    return rows, em


def paired(rows: list[dict], ref: list[dict], key: str) -> dict:
    a = np.array([r[key] for r in rows], dtype=float)
    b = np.array([r[key] for r in ref], dtype=float)
    d = a - b
    n = len(d)
    se = float(d.std(ddof=1) / math.sqrt(n)) if n > 1 else float("nan")
    t95 = {10: 2.262, 50: 2.010}.get(n, 1.96)
    return {"mean_diff": float(d.mean()), "se": se, "ci95": [float(d.mean() - t95 * se), float(d.mean() + t95 * se)],
            "lower": int(np.sum(d < 0)), "higher": int(np.sum(d > 0)), "tied": int(np.sum(d == 0))}


def describe(rows: list[dict], ref: list[dict]) -> dict:
    out = {"official": E.summarize(rows, ref)}
    if all(r["valid"] for r in rows):
        m = {k: float(np.mean([r[k] for r in rows])) for k in FIELDS}
        out["means"] = m
        out["overhead_share"] = 1 - m["transport_s"] / m["time_s"]
        out["time_ms_paired"] = {k: (v * 1e3 if k not in ("lower", "higher", "tied") else v)
                                 for k, v in paired(rows, ref, "time_s").items() if k != "ci95"}
        out["time_ms_paired"]["ci95"] = [x * 1e3 for x in paired(rows, ref, "time_s")["ci95"]]
        out["fill_paired"] = paired(rows, ref, "fill")
        out["per_array"] = {"time_ms": [round(1e3 * r["time_s"], 4) for r in rows],
                            "rounds": [r["rounds"] for r in rows], "fill": [round(r["fill"], 6) for r in rows]}
    plans = [r["plan_s"] for r in rows if r["plan_s"] is not None]
    out["plan_s"] = {"median": float(np.median(plans)), "max": float(np.max(plans))} if plans else None
    return out


def main() -> int:
    t0 = time.time()
    panels = {"dev": P.make_panel("dev"), "final": P.make_panel("final")}
    ref = {name: run(E.BASELINE, panel)[0] for name, panel in panels.items()}
    result = {"panels": {n: {"seed": C.PANELS[n]["seed"], "shots": p["n_shots"]} for n, p in panels.items()},
              "bcv2": {n: describe(ref[n], ref[n]) for n in panels}, "studies": {}}
    print(f"BCv2 scored ({time.time() - t0:.0f} s)", flush=True)
    for k, meta in STUDIES.items():
        policy = ROOT / "runs" / f"study-{k}" / "candidate.py"
        entry = dict(meta, source_lines=len(policy.read_text(encoding="utf-8").splitlines()))
        for name, panel in panels.items():
            rows, em = run(policy, panel)
            entry[name] = describe(rows, ref[name])
            if name == "dev":
                again = E.emit(policy, panel)
                entry["deterministic"] = all(a["rounds"] == b["rounds"]
                                             for a, b in zip(em["shots"], again["shots"]))
        result["studies"][str(k)] = entry
        o = entry["final"]["official"]
        print(f"study {k}: dev {entry['dev']['official']['reduction_pct']}% final {o['reduction_pct']}% "
              f"passed={o['passed']} ({time.time() - t0:.0f} s)", flush=True)
    (ROOT / "research" / "sessions.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print("wrote research/sessions.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
