"""Freeze the pre-registration before the main campaigns.

  python campaigns/freeze_prereg.py --x 0.30 --status "default; pilot reached 12% on calibration"

Sets the time-reduction target, marks prereg.json frozen, and checks that the
evaluator files match evaluator/MANIFEST.json and that a sealed-seed commitment
exists. Commit the result with git and cite that commit in the report.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys

from common import PREREG, ROOT, load_json, save_json, sha256_file

sys.path.insert(0, str(ROOT))
from evaluator import manifest  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--x", type=float, required=True, help="required time reduction, e.g. 0.30")
    ap.add_argument("--status", required=True, help="one line: how X was chosen (pilot result, rule applied)")
    a = ap.parse_args()
    pre = load_json(PREREG)
    if pre.get("frozen"):
        print(f"already frozen at {pre['frozen_at']}")
        return 1
    if not pre.get("sealed_seed_commitment_sha256"):
        print("no sealed-seed commitment yet: run campaigns/make_sealed_seed.py first")
        return 1
    probs = manifest.check()
    if probs:
        print("evaluator files differ from MANIFEST.json; fix or re-run `python evaluator/manifest.py --write` before freezing:")
        print("  " + "\n  ".join(probs))
        return 1
    if not 0 < a.x < 1:
        print("--x must be between 0 and 1")
        return 1
    pre["time_reduction_target"] = a.x
    pre["time_reduction_target_status"] = a.status
    pre["frozen"] = True
    pre["frozen_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    pre["evaluator_manifest_sha256"] = sha256_file(ROOT / "evaluator" / "MANIFEST.json")
    save_json(PREREG, pre)
    print(f"prereg.json frozen: X = {a.x:.0%}, sha256 {sha256_file(PREREG)}")
    print('Now: git add -A && git commit -m "freeze pre-registration"  (cite this commit in the report)')
    return 0


if __name__ == "__main__":
    sys.exit(main())
