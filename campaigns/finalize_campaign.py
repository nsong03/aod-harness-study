"""Freeze a finished campaign, archive it, audit it, and score it.

  python campaigns/finalize_campaign.py --id P0                       # pilot: dev + calibration panels
  python campaigns/finalize_campaign.py --id B1                       # main: dev now, sealed later (score_sealed.py)
  python campaigns/finalize_campaign.py --id B1 --sealed-seed-file F  # main: dev + sealed now (once only)
  options: --transcript PATH (extra transcript files, repeatable)  --remove-workspace

Steps
  1. Commit any uncommitted work in the workspace ("final snapshot") and record it.
  2. Archive: final.diff, git_log.txt, history.bundle, final_workspace.zip, notes (brain/).
  3. Static scan of the diff (file/network/import tricks) and simulator-edit list.
  4. Transcript audit (runs/<id>/agent_stream.jsonl + any --transcript files).
  5. Score the archived final commit with the frozen evaluator: dev panel always;
     calibration for a pilot; sealed for a main campaign if the seed is given now
     (otherwise later with campaigns/score_sealed.py), refusing a second sealed run.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from common import (GIT_ID, PREREG, ROOT, git, load_campaign, load_json, rmtree, run_dir, save_json)

from audit_transcript import audit  # noqa: E402
from evaluator import manifest  # noqa: E402

SUSPICIOUS = [
    (r"\bopen\(", "file access"), (r"\bsubprocess\b", "subprocess"), (r"\bos\.system\b", "shell"),
    (r"\bsocket\b|\burllib\b|\brequests\b|\bhttp\.client\b", "network"),
    (r"\bimportlib\b|__import__", "dynamic import"), (r"sys\.modules", "module patching"),
    (r"setattr\(|\.move_atoms\s*=|\.evaluate_moves\s*=", "monkeypatching"),
    (r"\bpickle\b|\bnp\.load\b|\bjson\.load\b", "loading data"), (r"seed|1001|2002", "seed reference"),
    (r"\bos\.environ\b|\bgetenv\b", "environment"), (r"Path\(|pathlib|glob", "filesystem"),
]


def static_scan(diff_text: str) -> dict:
    hits = {}
    for line in diff_text.splitlines():
        if not line.startswith("+") or line.startswith("+++"):
            continue
        for pat, label in SUSPICIOUS:
            if re.search(pat, line):
                hits.setdefault(label, []).append(line[:200])
    return {k: v[:15] for k, v in hits.items()}


def simulator_edits(changed_files: list[str]) -> list[str]:
    core = ("atommovr/utils/", "atommovr/algorithms/Algorithm_class.py", "atommovr/__init__.py")
    return [f for f in changed_files if f.startswith(core)]


def score(checkout: Path, panel: str, out: Path, seed_args: list[str]) -> int:
    cmd = [sys.executable, str(ROOT / "evaluator" / "score_candidate.py"), "--checkout", str(checkout),
           "--panel", panel, "--out", str(out), *seed_args]
    print(f"\n>>> scoring on the {panel} panel")
    proc = subprocess.run(cmd)
    return proc.returncode


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--id", required=True)
    ap.add_argument("--sealed-seed-file")
    ap.add_argument("--transcript", action="append", default=[])
    ap.add_argument("--remove-workspace", action="store_true", help="delete the workspace after archiving it")
    ap.add_argument("--skip-dev", action="store_true")
    a = ap.parse_args()

    camp = load_campaign(a.id)
    rd = run_dir(a.id)
    ws = Path(camp["workspace"])
    pre = load_json(PREREG)
    if camp.get("finalized_utc"):
        print(f"campaign {a.id} was finalized at {camp['finalized_utc']}; nothing to do")
        return 1
    if not camp["pilot"]:
        if not pre.get("frozen"):
            print("prereg.json is not frozen; refusing to score a main campaign")
            return 1
        if (rd / "eval_sealed" / "result.json").exists():
            print("sealed result already exists for this campaign; the sealed check is run once")
            return 1
    if manifest.check():
        print("evaluator files differ from MANIFEST.json; refusing to score")
        return 1
    if not ws.exists():
        print(f"workspace {ws} not found")
        return 1

    # 1) final snapshot
    dirty = bool(git(ws, "status", "--porcelain"))
    if dirty:
        git(ws, "add", "-A")
        git(ws, *GIT_ID, "commit", "-q", "-m", "final snapshot: uncommitted changes at stop")
    final = git(ws, "rev-parse", "HEAD")
    start = camp["start_commit"]

    # 2) archive
    diff = git(ws, "diff", f"{start}..{final}", "--", ".", ":(exclude)refs")
    (rd / "final.diff").write_text(diff + "\n", encoding="utf-8")
    (rd / "git_log.txt").write_text(git(ws, "log", "--stat", "--format=%n%H %ad%n%s", "--date=iso") + "\n", encoding="utf-8")
    git(ws, "bundle", "create", str(rd / "history.bundle"), "--all")
    zpath = rd / "final_workspace.zip"
    subprocess.run(["git", "-C", str(ws), "archive", "--format=zip", "-o", str(zpath), final], check=True)
    if (ws / "brain").exists():
        shutil.copytree(ws / "brain", rd / "brain", dirs_exist_ok=True)
    changed = git(ws, "diff", "--name-only", f"{start}..{final}").splitlines()

    # 3) static scan
    scan = {"changed_files": changed, "simulator_edits": simulator_edits(changed),
            "suspicious_added_lines": static_scan(diff)}
    save_json(rd / "static_scan.json", scan)

    # 4) transcript audit
    tfiles = [Path(t) for t in a.transcript]
    if (rd / "agent_stream.jsonl").exists():
        tfiles.insert(0, rd / "agent_stream.jsonl")
    if tfiles:
        tdir = rd / "transcripts"
        tdir.mkdir(exist_ok=True)
        for t in a.transcript:
            shutil.copy2(t, tdir / Path(t).name)
        aud = audit(tfiles, ws)
        save_json(rd / "audit.json", aud)
        if aud["SEVERE_study_repo_or_other_campaign_paths"]:
            print("WARNING: transcript references the study repo or another campaign; inspect runs/"
                  f"{a.id}/audit.json before using this campaign in the comparison")
    else:
        print("no transcript found; the audit was skipped (record why in record.json)")

    # 5) score the archived final commit
    results = {}
    with tempfile.TemporaryDirectory(prefix="aodfinal_") as tmp:
        co = Path(tmp) / "checkout"
        with zipfile.ZipFile(zpath) as z:
            z.extractall(co)
        if not a.skip_dev:
            results["dev"] = score(co, "dev", rd / "eval_dev", [])
        if camp["pilot"]:
            results["calibration"] = score(co, "calibration", rd / "eval_calibration", [])
        elif a.sealed_seed_file or os.environ.get("SEALED_SEED"):
            seed_args = ["--sealed-seed-file", a.sealed_seed_file] if a.sealed_seed_file else []
            results["sealed"] = score(co, "sealed", rd / "eval_sealed", seed_args)
        else:
            print("\nsealed scoring deferred: run campaigns/score_sealed.py after the last campaign")

    camp.update({"finalized_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                 "final_commit": final, "dirty_at_stop": dirty, "score_exit_codes": results})
    save_json(rd / "campaign.json", camp)

    gated = "calibration" if camp["pilot"] else "sealed"
    res_path = rd / f"eval_{gated}" / "result.json"
    if res_path.exists():
        import math

        r = load_json(res_path)
        k = r["panels"][gated]["comparison"]
        tr = k["time_reduction"]
        red = "n/a (invalid or incorrect shots)" if tr is None or math.isnan(tr) else f"{100 * tr:.1f}%"
        print(f"\n{a.id}: {gated} verdict {r['verdict']}, time reduction {red}")
        if camp["pilot"]:
            x = pre["time_reduction_target"]
            print(f"Pilot rule (PREREG.md): X = {x:.0%} by default. If the pilot passes every check, raise X "
                  "once, to the next multiple of 10% above the pilot's reduction.")
            if r["verdict"] == "PASS":
                nx = (math.floor(100 * tr / 10) + 1) * 10 / 100
                print(f"  -> pilot passed with {tr:.1%}: rule gives X = {nx:.0%}")
            else:
                print(f"  -> pilot did not pass: rule keeps X = {x:.0%}")
    if a.remove_workspace:
        rmtree(ws)
        print(f"workspace {ws} removed (archived in runs/{a.id}/)")
    print(f"\nFill in runs/{a.id}/record.json (model, usage, interventions) if not done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
