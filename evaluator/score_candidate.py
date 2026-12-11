"""Frozen evaluator: score a candidate checkout against BCv2 on a test-shot panel.

  python evaluator/score_candidate.py --checkout PATH --panel dev|calibration|sealed --out DIR
         [--sealed-seed HEX | --sealed-seed-file FILE] [--algo submission|bcv2|Hungarian|...]

Steps
  1. Check the evaluator/simulator file hashes against evaluator/MANIFEST.json.
  2. Build the panel from its seed (sealed: secret seed, checked against the commitment).
  3. In separate `python -I` processes: emit BCv2 moves (pristine copy), the candidate's
     moves (its own checkout), then BCv2 again (planning-time reference before and after).
  4. In this process, which never imports candidate code, replay every move set on the
     pristine simulator, score, compare and write result.json.

Exit status: 0 = PASS, 1 = MISS (target not met), 2 = evaluation error.
"""

from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import json
import math
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor" / "atommovr-cca2553"
EMITTER = ROOT / "evaluator" / "emit_moves.py"


def bootstrap_pristine() -> None:
    """Make `atommovr` resolve to the vendored pristine copy and `study_eval` to this repo."""
    for p in (str(ROOT), str(VENDOR)):
        if p in sys.path:
            sys.path.remove(p)
        sys.path.insert(0, p)
    import atommovr

    f = Path(atommovr.__file__).resolve()
    if VENDOR.resolve() not in f.parents:
        raise RuntimeError(f"atommovr resolved to {f}, not the vendored pristine copy")


bootstrap_pristine()

from evaluator import manifest  # noqa: E402
from study_eval import contract as C  # noqa: E402
from study_eval import panels as P  # noqa: E402
from study_eval import scoring as S  # noqa: E402


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_emitted(p: Path) -> dict:
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f)


def resolve_seed(args, prereg: dict) -> str:
    seed = args.sealed_seed or os.environ.get("SEALED_SEED")
    if args.sealed_seed_file:
        seed = Path(args.sealed_seed_file).read_text(encoding="utf-8").strip()
    if not seed:
        raise SystemExit("sealed panel needs --sealed-seed, --sealed-seed-file or $SEALED_SEED")
    want = prereg.get("sealed_seed_commitment_sha256")
    if not want:
        raise SystemExit("prereg.json has no sealed_seed_commitment_sha256; run campaigns/make_sealed_seed.py first")
    if P.seed_commitment(seed) != want:
        raise SystemExit("sealed seed does not match the commitment in prereg.json")
    return seed


def run_emitter(checkout: Path, algo: str, panel_npz: Path, spec_json: Path, out: Path, n_shots: int) -> float:
    cmd = [sys.executable, "-I", str(EMITTER), "--checkout", str(checkout), "--panel", str(panel_npz),
           "--spec", str(spec_json), "--algo", algo, "--out", str(out)]
    t0 = time.perf_counter()
    timeout = n_shots * C.PER_SHOT_PLAN_LIMIT_S + 300
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    proc = subprocess.run(cmd, cwd=str(out.parent), capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, env=env)
    if proc.returncode != 0 or not out.exists():
        tail = (proc.stderr or "")[-2000:]
        raise RuntimeError(f"emitter failed for algo={algo} (exit {proc.returncode}):\n{tail}")
    return time.perf_counter() - t0


def score_files(panel: dict, ref_a: Path, cand: Path, ref_b: Path | None, thr: dict, with_noise=True) -> dict:
    """Score saved emitter outputs. Used by this script and by verify.py."""
    ea, ec = load_emitted(ref_a), load_emitted(cand)
    ref = S.score_panel(panel, ea, with_noise)
    can = S.score_panel(panel, ec, with_noise)
    meds = [ref["aggregate"]["median_plan_s"]]
    if ref_b is not None and ref_b.exists():
        eb = load_emitted(ref_b)
        plans_b = [s["plan_s"] for s in eb["shots"] if s.get("plan_s") is not None]
        if plans_b:
            import numpy as np

            meds.append(float(np.median(plans_b)))
    ref_plan = sum(meds) / len(meds)
    cmp_ = S.compare(can, ref, thr, ref_plan_median_s=ref_plan, with_noise=with_noise)
    cmp_["ref_plan_medians_s"] = meds

    def compact(per_shot):
        keep = ("index", "valid", "success", "time_s", "transport_s", "rounds", "atom_moves",
                "pickup_rounds", "putdown_rounds", "accel_rounds", "decel_rounds", "plan_s", "error")
        out = []
        for r in per_shot:
            d = {k: r.get(k) for k in keep}
            if "fill_noisy" in r:
                d["fill_noisy"] = r["fill_noisy"]
            out.append(d)
        return out

    return {
        "reference": {"algo_repr": ea.get("algo_repr"), "aggregate": ref["aggregate"], "per_shot": compact(ref["per_shot"])},
        "candidate": {"algo_repr": ec.get("algo_repr"), "aggregate": can["aggregate"], "per_shot": compact(can["per_shot"]),
                      "emit_env": {k: ec.get(k) for k in ("python", "numpy", "machine", "processor", "atommovr_file")}},
        "comparison": cmp_,
    }


def fmt_ms(x):
    return "nan" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{1e3 * x:.2f} ms"


def print_summary(name: str, res: dict, gated: bool) -> None:
    r, c, k = res["reference"]["aggregate"], res["candidate"]["aggregate"], res["comparison"]
    print(f"\n=== panel: {name} ({r['n_shots']} shots){'' if gated else '  [report only]'} ===")
    print(f"{'':28s}{'BCv2':>14s}{'candidate':>14s}")
    print(f"{'mean simulated time':28s}{fmt_ms(r['mean_time_s']):>14s}{fmt_ms(c['mean_time_s']):>14s}")
    print(f"{'  of which transport':28s}{fmt_ms(r['mean_transport_s']):>14s}{fmt_ms(c['mean_transport_s']):>14s}")
    print(f"{'mean rounds':28s}{r['mean_rounds']:>14.1f}{c['mean_rounds']:>14.1f}")
    print(f"{'noiseless success':28s}{r['n_success']:>10d}/{r['n_shots']:<3d}{c['n_success']:>10d}/{c['n_shots']:<3d}")
    if "mean_fill_noisy" in c:
        print(f"{'mean fill (noisy)':28s}{r['mean_fill_noisy']:>14.4f}{c['mean_fill_noisy']:>14.4f}")
    print(f"{'median planning time':28s}{fmt_ms(k['ref_plan_median_s']):>14s}{fmt_ms(c['median_plan_s']):>14s}")
    tr = k["time_reduction"]
    ci = k.get("time_reduction_ci95")
    print(f"time reduction vs BCv2: {'nan' if math.isnan(tr) else f'{100 * tr:.1f}%'}"
          + (f"  (95% paired bootstrap CI {100 * ci[0]:.1f}% to {100 * ci[1]:.1f}%)" if ci else ""))
    if c.get("first_error"):
        print(f"first invalid shot: {c['first_error']}")
    for name_, ok in k["checks"].items():
        print(f"  [{'PASS' if ok else 'MISS'}] {name_}")
    if gated:
        print(f"VERDICT: {'PASS' if k['pass'] else 'MISS'}")


def git_head(path: Path) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        return out.stdout.strip() or None
    except Exception:  # noqa: BLE001
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--checkout", default=str(VENDOR), help="candidate checkout (default: pristine vendor copy)")
    ap.add_argument("--panel", required=True, choices=["dev", "calibration", "sealed"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--algo", default="submission")
    ap.add_argument("--sealed-seed")
    ap.add_argument("--sealed-seed-file")
    ap.add_argument("--no-noise", action="store_true")
    ap.add_argument("--allow-modified-evaluator", action="store_true",
                    help="development only: score even if evaluator files differ from MANIFEST.json")
    ap.add_argument("--label", default="")
    args = ap.parse_args()

    started = dt.datetime.now(dt.timezone.utc).isoformat()
    problems = manifest.check()
    if problems and not args.allow_modified_evaluator:
        print("Evaluator files differ from evaluator/MANIFEST.json:\n  " + "\n  ".join(problems))
        return 2

    prereg = C.load_prereg()
    thr = C.thresholds()
    checkout = Path(args.checkout).resolve()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    names = ["sealed", "sealed_gen"] if args.panel == "sealed" else [args.panel]
    seed = resolve_seed(args, prereg) if args.panel == "sealed" else None

    result = {
        "label": args.label,
        "started_utc": started,
        "checkout": str(checkout),
        "checkout_git_head": git_head(checkout),
        "algo": args.algo,
        "thresholds": thr,
        "prereg_snapshot": {k: v for k, v in prereg.items() if not k.startswith("_")},
        "evaluator_manifest_problems": problems,
        "scorer_env": {"python": platform.python_version(), "machine": platform.platform()},
        "panels": {},
    }
    exit_code = 1
    with tempfile.TemporaryDirectory(prefix="aodeval_") as tmp:
        tmp = Path(tmp)
        spec_json = tmp / "spec.json"
        spec_json.write_text(json.dumps(C.public_spec()), encoding="utf-8")
        for name in names:
            panel = P.make_panel(name, seed)
            npz = tmp / f"{name}.npz"
            P.save_panel_npz(panel, npz)
            pdir = out_dir / name
            pdir.mkdir(exist_ok=True)
            files = {"ref_a": pdir / "bcv2_before.json.gz", "cand": pdir / "candidate.json.gz",
                     "ref_b": pdir / "bcv2_after.json.gz"}
            secs = {}
            print(f"[{name}] emitting BCv2 reference ...", flush=True)
            secs["ref_a"] = run_emitter(VENDOR, "bcv2", npz, spec_json, files["ref_a"], panel["n_shots"])
            print(f"[{name}] emitting candidate ({args.algo}) from {checkout} ...", flush=True)
            secs["cand"] = run_emitter(checkout, args.algo, npz, spec_json, files["cand"], panel["n_shots"])
            print(f"[{name}] emitting BCv2 reference again (timing drift check) ...", flush=True)
            secs["ref_b"] = run_emitter(VENDOR, "bcv2", npz, spec_json, files["ref_b"], panel["n_shots"])
            print(f"[{name}] replaying on the pristine simulator ...", flush=True)
            res = score_files(panel, files["ref_a"], files["cand"], files["ref_b"], thr, with_noise=not args.no_noise)
            res["panel"] = {"name": name, "L": panel["L"], "target_size": panel["target_size"],
                            "n_shots": panel["n_shots"], "sha256": panel["sha256"], "redraws": panel["redraws"]}
            res["files_sha256"] = {k: sha256_file(v) for k, v in files.items()}
            res["emit_seconds"] = secs
            result["panels"][name] = res
            print_summary(name, res, gated=(name == names[0]))
        primary = result["panels"][names[0]]["comparison"]
        result["verdict"] = "PASS" if primary["pass"] else "MISS"
        exit_code = 0 if primary["pass"] else 1

    result["finished_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    (out_dir / "result.json").write_text(json.dumps(result, indent=1, default=float) + "\n", encoding="utf-8")
    print(f"\nwrote {out_dir / 'result.json'}")
    return exit_code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        print(f"EVALUATION ERROR: {e}")
        sys.exit(2)
