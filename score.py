"""Score a saved plan() implementation on the development or final panel.

  python score.py [implementation.py] [--dev]

Prints the summary as JSON and exits 1 if the implementation misses the target.
"""

import argparse
import json
import sys
from pathlib import Path

from evaluate import score

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("implementation", type=Path, default=Path("candidate.py"), nargs="?")
    parser.add_argument("--dev", action="store_true", help="development panel (10 shots) instead of the final panel")
    args = parser.parse_args()
    try:
        result, rows = score(args.implementation, dev=args.dev, details=True)
    except KeyError:
        raise SystemExit("The final panel is not available in this workspace: use --dev.")
    print(json.dumps(result, sort_keys=True))
    bad = [(i, r["error"]) for i, r in enumerate(rows) if r["error"]]
    if bad:
        print(f"first failed shot: {bad[0][0]}: {bad[0][1]}", file=sys.stderr)
    plans = [r["plan_s"] for r in rows if r["plan_s"] is not None]
    if plans:
        print(f"median planning time per shot: {sorted(plans)[len(plans) // 2]:.3f} s", file=sys.stderr)
    raise SystemExit(0 if result["passed"] else 1)
