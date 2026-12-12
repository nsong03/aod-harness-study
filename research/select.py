"""Score every session's candidate on the development panel and apply the frozen rule.

  python research/select.py

Rule (brain/protocol.md): the earliest assisted candidate that passes development,
otherwise the earliest plain one, otherwise keep the starting policy. Copies the
selected source to candidate.py unchanged and writes brain/selection.md. Commit the
result before running research/final.py.
"""

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluate import score  # noqa: E402
from research.trials import SESSIONS  # noqa: E402


def main() -> int:
    dev = {}
    for name in SESSIONS:
        cand = ROOT / "runs" / name / "candidate.py"
        dev[name] = score(cand, dev=True) if cand.exists() else None
        print(name, json.dumps(dev[name], sort_keys=True))
    (ROOT / "research" / "dev_scores.json").write_text(json.dumps(dev, indent=1, sort_keys=True) + "\n",
                                                       encoding="utf-8")
    passing = [n for n in SESSIONS if dev[n] and dev[n]["passed"]]
    pick = next((n for n in passing if n.endswith("assisted")), None) or next(iter(passing), None)
    if pick:
        shutil.copyfile(ROOT / "runs" / pick / "candidate.py", ROOT / "candidate.py")
        text = (f"Frozen before running the final panel. Selected {pick} by the development-only rule in "
                f"protocol.md. The harness copied its returned candidate.py unchanged.\n")
    else:
        shutil.copyfile(ROOT / "baseline.py", ROOT / "candidate.py")
        pick = "baseline"
        text = ("Frozen before running the final panel. No session passed development, so by the rule in "
                "protocol.md candidate.py keeps the starting policy (BCv2).\n")
    (ROOT / "brain" / "selection.md").write_text(text, encoding="utf-8")
    print(f"\nSelected: {pick}. Now commit everything, e.g.\n"
          '  git add -A && git commit -m "Freeze model outputs and select implementation on development data"\n'
          "then run: python research/final.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
