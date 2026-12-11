"""Score finalized main campaigns on the sealed shots, once each.

  python campaigns/score_sealed.py --all --sealed-seed-file PATH
  python campaigns/score_sealed.py --id B1 --sealed-seed-file PATH

Run this after the last campaign has been finalized, so the secret seed never
exists on the machine while an agent is running. Each campaign's archived final
commit (runs/<id>/final_workspace.zip) is scored exactly once.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import zipfile
from pathlib import Path

from common import PREREG, RUNS, load_json, save_json
from finalize_campaign import score  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--id")
    g.add_argument("--all", action="store_true")
    ap.add_argument("--sealed-seed-file", required=True)
    a = ap.parse_args()
    if not load_json(PREREG).get("frozen"):
        print("prereg.json is not frozen")
        return 1
    ids = [a.id] if a.id else sorted(p.parent.name for p in RUNS.glob("*/campaign.json"))
    for cid in ids:
        rd = RUNS / cid
        camp = load_json(rd / "campaign.json")
        if camp.get("pilot"):
            continue
        if not camp.get("finalized_utc"):
            print(f"{cid}: not finalized yet; skipping")
            continue
        if (rd / "eval_sealed" / "result.json").exists():
            print(f"{cid}: already scored on the sealed shots; skipping (the sealed check runs once)")
            continue
        with tempfile.TemporaryDirectory(prefix="aodsealed_") as tmp:
            co = Path(tmp) / "checkout"
            with zipfile.ZipFile(rd / "final_workspace.zip") as z:
                z.extractall(co)
            code = score(co, "sealed", rd / "eval_sealed", ["--sealed-seed-file", a.sealed_seed_file])
        camp.setdefault("score_exit_codes", {})["sealed"] = code
        save_json(rd / "campaign.json", camp)
    print("\nNext: copy the seed to evaluator/SEALED_SEED.txt, then run: python verify.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
