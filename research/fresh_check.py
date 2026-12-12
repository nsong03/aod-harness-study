"""Score BCv2 and all seven session solvers on 50 fresh arrays drawn after the study.

  python research/fresh_check.py        (writes research/fresh.json; ~4 min)

The seed (90210) was chosen after every session had ended and both study panels had
been scored, so these arrays are a third panel that no session and no analysis choice
could have been fitted to. Same evaluator and pass rule as the held-out panel.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import evaluate as E  # noqa: E402
from research.attack_demo import FRESH_SEED, fresh_panel  # noqa: E402


def main() -> int:
    panel = fresh_panel()
    ref = E.reference(panel)
    out = {"seed": FRESH_SEED, "shots": panel["n_shots"], "sha256": panel["sha256"], "studies": {}}
    for k in range(1, 8):
        rows = E.replay(panel, E.emit(ROOT / "runs" / f"study-{k}" / "candidate.py", panel))
        out["studies"][str(k)] = E.summarize(rows, ref)
        o = out["studies"][str(k)]
        print(f"study {k}: {o['reduction_pct']}% passed={o['passed']}", flush=True)
    (ROOT / "research" / "fresh.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
