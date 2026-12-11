"""Create a fresh, isolated workspace for one campaign.

  python campaigns/new_campaign.py --id B1 --arm baseline
  python campaigns/new_campaign.py --id H1 --arm harness
  python campaigns/new_campaign.py --id P0 --arm baseline --pilot   # before freezing

The workspace is a copy of atommovr@cca2553 plus the task files, in its own git
repository, under a neutral folder name (camp-xxxxxx) outside this study repo, so
the agent cannot tell its arm from the path and has no reason to look elsewhere.
Records go to runs/<id>/.
"""

from __future__ import annotations

import argparse
import datetime as dt
import secrets
import shutil
import sys
from pathlib import Path

from common import (DEFAULT_CAMPAIGN_ROOT, GIT_ID, PACKET, PREREG, PROMPTS, TEMPLATES, VENDOR,
                    git, load_json, run_dir, save_json, sha256_bytes, tree_hash)

from evaluator import manifest  # noqa: E402  (common puts the repo root on sys.path)

IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")

GITIGNORE = """__pycache__/
*.pyc
.campaign_start
refs/
"""

RECORD_TEMPLATE = {
    "_help": "Fill in after the run. Leave a field null if the tool does not report it, and say why in notes.",
    "tool": None, "tool_version": None, "model": None, "reasoning_effort": None,
    "plan_or_subscription": None,
    "started_utc": None, "ended_utc": None, "wall_minutes": None, "stop_reason": None,
    "turns_or_requests": None, "tokens_input": None, "tokens_output": None, "tokens_cached": None,
    "cost_note": None, "quota_note": None,
    "human_interventions": [],
    "global_instruction_files_checked": None,
    "notes": "",
}


def render(text: str, pre: dict) -> str:
    x = float(pre["time_reduction_target"])
    return (text.replace("{X_PCT}", f"{100 * x:.0f}")
                .replace("{TIME_FACTOR_PCT}", f"{100 * (1 - x):.0f}")
                .replace("{FILL_TOL}", f"{pre['fill_tolerance']}")
                .replace("{PLAN_RATIO}", f"{pre['plan_time_ratio_max']:g}")
                .replace("{MINUTES}", f"{pre['campaign_minutes']}"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--id", required=True, help="campaign id, e.g. B1, H2, P0")
    ap.add_argument("--arm", required=True, choices=["baseline", "harness"])
    ap.add_argument("--pilot", action="store_true", help="pilot run: allowed before freezing, scored on the calibration panel")
    ap.add_argument("--root", default=str(DEFAULT_CAMPAIGN_ROOT), help="parent folder for workspaces (outside this repo)")
    a = ap.parse_args()

    rd = run_dir(a.id)
    if rd.exists():
        print(f"runs/{a.id} already exists; pick a new id")
        return 1
    pre = load_json(PREREG)
    if not a.pilot and not pre.get("frozen"):
        print("prereg.json is not frozen. Run the pilot with --pilot, then campaigns/freeze_prereg.py.")
        return 1
    pdfs = sorted(PACKET.glob("*.pdf"))
    if len(pdfs) < 7:
        print(f"reading packet incomplete ({len(pdfs)} PDFs in {PACKET}); run: python refs/fetch_refs.py")
        return 1
    if manifest.check():
        print("evaluator files differ from evaluator/MANIFEST.json; refusing to start a campaign")
        return 1

    root = Path(a.root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    dest = root / f"camp-{secrets.token_hex(3)}"

    # 1) the real codebase
    shutil.copytree(VENDOR, dest, ignore=IGNORE)
    # 2) shared scoring package (dev panel only) + thresholds snapshot + pristine hashes
    se = dest / "study_eval"
    shutil.copytree(Path(__file__).resolve().parent.parent / "study_eval", se, ignore=IGNORE)
    contract = (se / "contract.py").read_text(encoding="utf-8")
    line = '    "calibration": {"seed": 2002, "n_shots": 100, **PRIMARY},   # pilot only, never in a workspace\n'
    assert line in contract, "contract.py changed; update new_campaign.py sanitising step"
    (se / "contract.py").write_text(contract.replace(line, ""), encoding="utf-8")
    snap = {k: pre[k] for k in ("time_reduction_target", "fill_tolerance", "plan_time_ratio_max", "campaign_minutes")}
    save_json(se / "prereg_snapshot.json", snap)
    save_json(se / "pristine_hashes.json", manifest.pristine_package_hashes())
    # 3) task files for every arm
    for p in (TEMPLATES / "common").iterdir():
        txt = p.read_text(encoding="utf-8")
        (dest / p.name).write_text(render(txt, pre) if p.suffix == ".md" else txt, encoding="utf-8")
    # 4) reading packet (identical for both arms)
    shutil.copytree(PACKET, dest / "refs" / "packet")
    # 5) harness extras
    if a.arm == "harness":
        shutil.copytree(TEMPLATES / "harness", dest, dirs_exist_ok=True, ignore=IGNORE)
        shutil.copyfile(dest / "AGENTS.md", dest / "CLAUDE.md")
    (dest / ".gitignore").write_text(GITIGNORE, encoding="utf-8")

    git(dest, "init", "-q")
    git(dest, "add", "-A")
    git(dest, *GIT_ID, "commit", "-q", "-m", "study start: atommovr cca2553 + task files")
    start = git(dest, "rev-parse", "HEAD")

    prompt = render((PROMPTS / f"{a.arm}.txt").read_text(encoding="utf-8"), pre).strip()
    rd.mkdir(parents=True)
    (rd / "prompt.txt").write_text(prompt + "\n", encoding="utf-8")
    save_json(rd / "record.json", RECORD_TEMPLATE)
    camp = {
        "id": a.id, "arm": a.arm, "pilot": a.pilot,
        "workspace": str(dest),
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "start_commit": start,
        "workspace_tree_sha256": tree_hash(dest, exclude_top=("refs",)),
        "prompt_sha256": sha256_bytes(prompt.encode()),
        "prereg_snapshot": {k: v for k, v in pre.items() if not k.startswith("_")},
        "finalized_utc": None,
    }
    save_json(rd / "campaign.json", camp)

    print(f"Campaign {a.id} ({a.arm}{', pilot' if a.pilot else ''}) ready")
    print(f"  workspace : {dest}")
    print(f"  records   : {rd}")
    print(f"  prompt    : {prompt[:90]}...")
    print("\nNext:")
    print(f"  python campaigns/run_agent.py --id {a.id} --tool codex --model <MODEL> --dry-run   # check the command")
    print(f"  python campaigns/run_agent.py --id {a.id} --tool codex --model <MODEL>")
    print(f"  python campaigns/finalize_campaign.py --id {a.id} ...                               # after the run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
