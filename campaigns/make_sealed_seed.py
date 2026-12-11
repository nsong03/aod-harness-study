"""Create the secret seed for the sealed test shots and commit to it.

  python campaigns/make_sealed_seed.py [--save-to PATH]

Writes only the SHA-256 commitment into prereg.json. The seed is printed once.
Keep it off this computer until every campaign has been scored (a password
manager or a phone note is fine), then publish it in evaluator/SEALED_SEED.txt
so anyone can regenerate the sealed shots and check the commitment.
"""

from __future__ import annotations

import argparse
import secrets
import sys

from common import PREREG, load_json, save_json

from study_eval.panels import seed_commitment


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save-to", help="also write the seed to this file (keep it outside the campaign folders)")
    ap.add_argument("--force", action="store_true", help="replace an existing commitment (only before any sealed scoring)")
    a = ap.parse_args()
    pre = load_json(PREREG)
    if pre.get("sealed_seed_commitment_sha256") and not a.force:
        print("prereg.json already has a sealed-seed commitment; use --force to replace it (only before any sealed scoring)")
        return 1
    if pre.get("frozen") and a.force:
        print("prereg.json is frozen; refusing to change the commitment")
        return 1
    seed = secrets.token_hex(16)
    pre["sealed_seed_commitment_sha256"] = seed_commitment(seed)
    save_json(PREREG, pre)
    if a.save_to:
        with open(a.save_to, "w", encoding="utf-8") as f:
            f.write(seed + "\n")
    print("Sealed seed (store it now; it is not saved in the repo):\n")
    print(f"    {seed}\n")
    print(f"Commitment written to prereg.json: {pre['sealed_seed_commitment_sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
