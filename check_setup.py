"""Check that this machine can run the study and reproduces the reference numbers.

  python check_setup.py            # environment, manifest, packet, reproducibility, agent CLIs
  python check_setup.py --tests    # also run the evaluator attack tests (~20 s)
"""

from __future__ import annotations

import argparse
import importlib
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Values computed on the reference machine (Linux, Python 3.13, numpy 2.x).
EXPECTED_DEV_SHA = "99fd9a493cc983fb7513b755d88770a715d2ffde4dedb7be6332d42832b04f28"
EXPECTED_CAL_SHA = "e845116654d659dae8dfc66a2213b4227c03179e6cd6d779a3137eda45dcbf30"
EXPECTED_BCV2 = [  # (time_s, rounds, noisy fill with the shot's first noise seed) for dev shots 0..2
    (0.05208994949366112, 118, 0.9586776859504132),
    (0.05624172618895775, 128, 0.96900826446281),
    (0.06201813491861035, 140, 0.9338842975206612),
]

ok = True


def report(cond: bool, msg: str, hint: str = "") -> None:
    global ok
    ok &= cond
    print(f"[{'ok' if cond else 'FAIL'}] {msg}" + ("" if cond or not hint else f"\n       -> {hint}"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", action="store_true")
    a = ap.parse_args()

    report(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]} (need 3.11+)")
    for mod in ("numpy", "scipy", "xarray", "matplotlib", "imageio"):
        try:
            m = importlib.import_module(mod)
            report(True, f"{mod} {getattr(m, '__version__', '')}")
        except ImportError:
            report(False, f"{mod} missing", "pip install -r requirements.txt")
    report(shutil.which("git") is not None, "git on PATH")

    sys.path.insert(0, str(ROOT / "evaluator"))
    import score_candidate as SC  # noqa: F401  (bootstraps the pristine simulator)
    from evaluator import manifest
    from study_eval import panels as P
    from study_eval import scoring as S

    probs = manifest.check()
    report(not probs, "evaluator + vendored simulator match MANIFEST.json", "; ".join(probs[:3]))

    pdfs = list((ROOT / "refs" / "packet").glob("*.pdf"))
    txts = list((ROOT / "refs" / "packet").glob("*.txt"))
    report(len(pdfs) == 7, f"reading packet: {len(pdfs)}/7 PDFs, {len(txts)} text files",
           "python refs/fetch_refs.py (pip install pypdf for text)")

    dev = P.make_panel("dev")
    report(dev["sha256"] == EXPECTED_DEV_SHA, "development shots identical to the reference machine",
           "numpy RNG differs; results will not be comparable across machines")
    cal = P.make_panel("calibration")
    report(cal["sha256"] == EXPECTED_CAL_SHA, "calibration shots identical to the reference machine")

    from atommovr.algorithms import BCv2

    for i, (t_exp, r_exp, f_exp) in enumerate(EXPECTED_BCV2):
        arr = S.make_array(30, 22, dev["shots"][i], S._counting_model_class()())
        _, mv, _ = BCv2().get_moves(arr)
        rounds = S.serialize_move_set(mv)
        d = S.replay_deterministic(dev["shots"][i], rounds, 30, 22)
        f = S.replay_noisy_fill(dev["shots"][i], rounds, 30, 22, dev["noise_seeds"][i][0])
        same = math.isclose(d["time_s"], t_exp, rel_tol=1e-9) and d["rounds"] == r_exp and math.isclose(f, f_exp)
        report(same, f"BCv2 on dev shot {i}: {1e3 * d['time_s']:.4f} ms, {d['rounds']} rounds, noisy fill {f:.4f}",
               f"expected {1e3 * t_exp:.4f} ms, {r_exp} rounds, fill {f_exp:.4f}")

    for tool in ("codex", "claude"):
        exe = shutil.which(tool)
        if exe is None and os.name == "nt" and (Path(os.environ.get("APPDATA", "")) / "npm" / f"{tool}.cmd").exists():
            exe = str(Path(os.environ["APPDATA"]) / "npm" / f"{tool}.cmd")
        if exe:
            try:
                v = subprocess.run([exe, "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30).stdout.strip()
            except Exception as e:  # noqa: BLE001
                v = f"(version check failed: {e})"
            print(f"[info] {tool}: {exe} {v}")
        else:
            print(f"[info] {tool}: not on PATH")
    for f in (Path.home() / ".codex" / "AGENTS.md", Path.home() / ".claude" / "CLAUDE.md"):
        if f.exists():
            print(f"[warn] global instruction file {f} exists: it would apply to BOTH arms. "
                  "Move it aside for the study or record its contents in every record.json.")

    if a.tests:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(ROOT / "tests")])
        report(r.returncode == 0, "evaluator attack tests")

    print("\nAll checks passed." if ok else "\nSome checks failed (see above).")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
