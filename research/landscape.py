"""Post-hoc map of the two levers every session used: BCv2's batch fractions and
atommovr's conservative round compressor. Scored on both panels after the sessions
ended (analysis only, never used to choose a session's solver).

  python research/landscape.py          (writes research/landscape.json)
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import evaluate as E  # noqa: E402
from study_eval import panels as P  # noqa: E402

TEMPLATE = '''import numpy as np
from atommovr.algorithms import BCv2
from atommovr.algorithms.source.bc_controller_helpers import compress_move_rounds_conservative
from atommovr.utils.AtomArray import AtomArray
from atommovr.utils.core import PhysicalParams
from atommovr.utils.errormodels import ZeroNoise


def plan(occupancy, target):
    n = len(occupancy)
    arr = AtomArray([n, n], n_species=1, params=PhysicalParams(AOD_speed=0.2, spacing=5e-6), error_model=ZeroNoise())
    arr.target = np.array(target, dtype=np.uint8).reshape(n, n, 1)
    arr.matrix = np.array(occupancy, dtype=np.uint8).reshape(n, n, 1)
    _, moves, _ = BCv2(batch_fractions={bf}).get_moves(arr)
    if {compress}:
        moves = compress_move_rounds_conservative(arr.matrix.copy(), moves)
    return [[(m.from_row, m.from_col, m.to_row, m.to_col) for m in rnd] for rnd in moves]
'''

GRID = [[0.1, 0.1], [0.2, 0.2], [0.2, 0.3], [0.3, 0.3], [0.3, 0.4], [0.4, 0.4], [0.5, 0.5], [0.5, 0.6],
        [0.525, 0.525], [0.6, 0.6], [0.7, 0.7], [0.8, 0.8]]


def main() -> int:
    t0 = time.time()
    panels = {"dev": P.make_panel("dev"), "final": P.make_panel("final")}
    refs = {n: E.reference(p) for n, p in panels.items()}
    saved = ROOT / "research" / "landscape.json"
    done = {(tuple(r["batch_fractions"]), r["compress"]): r for r in json.loads(saved.read_text())} if saved.exists() else {}
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        for compress in (False, True):
            for bf in GRID:
                if (tuple(bf), compress) in done:
                    out.append(done[(tuple(bf), compress)])
                    continue
                f = Path(tmp) / "policy.py"
                f.write_text(TEMPLATE.format(bf=bf, compress=compress), encoding="utf-8")
                row = {"batch_fractions": bf, "compress": compress}
                for name, panel in panels.items():
                    rows = E.replay(panel, E.emit(f, panel))
                    row[name] = E.summarize(rows, refs[name])
                out.append(row)
                print(bf, compress, row["dev"]["reduction_pct"], row["final"]["reduction_pct"],
                      row["dev"]["passed"], row["final"]["passed"], f"{time.time() - t0:.0f}s", flush=True)
    (ROOT / "research" / "landscape.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
