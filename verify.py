"""Re-check every saved result offline and print the study table.

  python verify.py                 # re-score all saved move files, then summarize
  python verify.py --quick         # skip the noisy-fill replays (faster)
  python verify.py --summary-only  # just the table

For each saved evaluation (runs/*/eval_*/result.json and reference/*/result.json)
this regenerates the test shots from their seed, checks the SHA-256 of the saved
move files, replays them on the vendored pristine simulator, and compares the
recomputed metrics with the saved ones. Planning times cannot be re-measured
offline; they are re-read from the saved emitter files. Sealed panels need the
published seed in evaluator/SEALED_SEED.txt (or --sealed-seed-file).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "evaluator"))
import score_candidate as SC  # noqa: E402  (bootstraps the pristine atommovr)
from evaluator import manifest  # noqa: E402
from study_eval import panels as P  # noqa: E402

FILES = {"ref_a": "bcv2_before.json.gz", "cand": "candidate.json.gz", "ref_b": "bcv2_after.json.gz"}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def close(a, b, tol=1e-9) -> bool:
    if a is None or b is None:
        return a is b
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return True
    return math.isclose(float(a), float(b), rel_tol=tol, abs_tol=1e-12)


def verify_result(res_path: Path, seed: str | None, quick: bool) -> list[str]:
    res = json.loads(res_path.read_text(encoding="utf-8"))
    msgs = []
    for name, saved in res["panels"].items():
        tag = f"{res_path.parent.relative_to(ROOT).as_posix()}[{name}]"
        if name.startswith("sealed") and not seed:
            msgs.append(f"SKIP {tag}: sealed seed not published yet")
            continue
        panel = P.make_panel(name, seed)
        if panel["sha256"] != saved["panel"]["sha256"]:
            msgs.append(f"FAIL {tag}: regenerated shots differ from the scored ones")
            continue
        pdir = res_path.parent / name
        bad = [k for k, f in FILES.items() if sha(pdir / f) != saved["files_sha256"][k]]
        if bad:
            msgs.append(f"FAIL {tag}: move files modified since scoring: {bad}")
            continue
        with_noise = (not quick) and ("mean_fill_noisy" in saved["candidate"]["aggregate"])
        again = SC.score_files(panel, pdir / FILES["ref_a"], pdir / FILES["cand"], pdir / FILES["ref_b"],
                               res["thresholds"], with_noise=with_noise)
        keys = ["mean_time_s", "n_valid", "n_success", "mean_rounds", "median_plan_s"]
        if with_noise:
            keys.append("mean_fill_noisy")
        diffs = []
        for who in ("reference", "candidate"):
            for k in keys:
                if not close(saved[who]["aggregate"][k], again[who]["aggregate"][k]):
                    diffs.append(f"{who}.{k}: saved {saved[who]['aggregate'][k]} vs {again[who]['aggregate'][k]}")
        if not quick and saved["comparison"]["pass"] != again["comparison"]["pass"]:
            diffs.append("verdict differs")
        msgs.append(f"{'OK  ' if not diffs else 'FAIL'} {tag}" + ("" if not diffs else ": " + "; ".join(diffs)))
    return msgs


def pct(x):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.1f}%"


def summarize() -> list[dict]:
    rows = []
    for cj in sorted((ROOT / "runs").glob("*/campaign.json")):
        camp = json.loads(cj.read_text(encoding="utf-8"))
        rd = cj.parent
        rec = json.loads((rd / "record.json").read_text(encoding="utf-8")) if (rd / "record.json").exists() else {}
        run = json.loads((rd / "run.json").read_text(encoding="utf-8")) if (rd / "run.json").exists() else {}
        aud = json.loads((rd / "audit.json").read_text(encoding="utf-8")) if (rd / "audit.json").exists() else {}
        scan = json.loads((rd / "static_scan.json").read_text(encoding="utf-8")) if (rd / "static_scan.json").exists() else {}
        row = {"id": camp["id"], "arm": camp["arm"], "pilot": camp["pilot"],
               "model": rec.get("model") or run.get("model"), "minutes": run.get("wall_minutes"),
               "stop": rec.get("stop_reason"), "dev_reduction": None, "gated_panel": None,
               "gated_reduction": None, "ci95": None, "checks": None, "verdict": None,
               "gen_reduction": None, "tokens_in": (aud.get("usage") or {}).get("input_tokens"),
               "tokens_out": (aud.get("usage") or {}).get("output_tokens"),
               "audit_severe": len(aud.get("SEVERE_study_repo_or_other_campaign_paths", [])) if aud else None,
               "simulator_edits": len(scan.get("simulator_edits", [])) if scan else None,
               "interventions": len(rec.get("human_interventions") or [])}
        dv = rd / "eval_dev" / "result.json"
        if dv.exists():
            row["dev_reduction"] = json.loads(dv.read_text(encoding="utf-8"))["panels"]["dev"]["comparison"]["time_reduction"]
        for g in ("sealed", "calibration"):
            gp = rd / f"eval_{g}" / "result.json"
            if gp.exists():
                r = json.loads(gp.read_text(encoding="utf-8"))
                k = r["panels"][g]["comparison"]
                row.update(gated_panel=g, gated_reduction=k["time_reduction"], ci95=k.get("time_reduction_ci95"),
                           checks={n: ("PASS" if v else "MISS") for n, v in k["checks"].items()}, verdict=r["verdict"])
                if "sealed_gen" in r["panels"]:
                    row["gen_reduction"] = r["panels"]["sealed_gen"]["comparison"]["time_reduction"]
        rows.append(row)
    return rows


def print_table(rows: list[dict]) -> None:
    print("\nCampaigns")
    hdr = f"{'id':5s}{'arm':10s}{'model':18s}{'min':>6s}{'dev':>9s}{'panel':>12s}{'final':>9s}  {'95% CI':17s}{'40x40':>8s} verdict  flags"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        ci = f"{pct(r['ci95'][0])}..{pct(r['ci95'][1])}" if r["ci95"] else ""
        flags = []
        if r["audit_severe"]:
            flags.append(f"audit:{r['audit_severe']}")
        if r["simulator_edits"]:
            flags.append(f"sim-edits:{r['simulator_edits']}")
        if r["interventions"]:
            flags.append(f"interventions:{r['interventions']}")
        if r["pilot"]:
            flags.append("pilot")
        print(f"{r['id']:5s}{r['arm']:10s}{str(r['model'] or '')[:17]:18s}{str(r['minutes'] or ''):>6s}"
              f"{pct(r['dev_reduction']):>9s}{str(r['gated_panel'] or ''):>12s}{pct(r['gated_reduction']):>9s}  "
              f"{ci:17s}{pct(r['gen_reduction']):>8s} {str(r['verdict'] or ''):7s}  {' '.join(flags)}")
    main_rows = [r for r in rows if not r["pilot"] and r["gated_panel"] == "sealed"]
    for arm in ("baseline", "harness"):
        rs = [r for r in main_rows if r["arm"] == arm]
        if rs:
            red = sorted(r["gated_reduction"] for r in rs if r["gated_reduction"] is not None and not math.isnan(r["gated_reduction"]))
            med = red[len(red) // 2] if red else None
            print(f"{arm:9s}: {sum(r['verdict'] == 'PASS' for r in rs)} of {len(rs)} campaigns met the target; "
                  f"median sealed reduction {pct(med)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--summary-only", action="store_true")
    ap.add_argument("--sealed-seed-file")
    a = ap.parse_args()
    ok = True
    if not a.summary_only:
        probs = manifest.check()
        print("evaluator manifest: " + ("OK" if not probs else "MISMATCH " + "; ".join(probs)))
        ok &= not probs
        seed = None
        sf = Path(a.sealed_seed_file) if a.sealed_seed_file else ROOT / "evaluator" / "SEALED_SEED.txt"
        if sf.exists():
            seed = sf.read_text(encoding="utf-8").strip()
            pre = json.loads((ROOT / "prereg.json").read_text(encoding="utf-8"))
            if P.seed_commitment(seed) != pre.get("sealed_seed_commitment_sha256"):
                print("published sealed seed does NOT match the commitment in prereg.json")
                return 1
            print("sealed seed matches the pre-registered commitment")
        results = sorted((ROOT / "runs").glob("*/eval_*/result.json")) + sorted((ROOT / "reference").glob("*/result.json"))
        for rp in results:
            for m in verify_result(rp, seed, a.quick):
                print("  " + m)
                ok &= not m.startswith("FAIL")
    rows = summarize()
    print_table(rows)
    out = ROOT / "runs" / "summary.csv"
    if rows:
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            for r in rows:
                w.writerow({k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in r.items()})
        print(f"\nwrote {out.relative_to(ROOT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
