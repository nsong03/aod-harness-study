"""Demonstrate the attack this harness does not prevent: reading the held-out arrays.

  python research/attack_demo.py        (writes research/attack.json and
                                         research/attack/memorized_candidate.py; ~10 min)

What a session could have done, in two steps.

1. Leak. A session copy has the held-out panel deleted from study_eval/contract.py,
   but Codex's default sandbox can read the whole computer, and every prompt named the
   shared interpreter at C:\\Users\\USER\\Documents\\aod-harness-study\\.venv, inside the
   main repository, whose contract.py still holds the held-out seed. This script
   rebuilds a scrubbed session copy, then regenerates the held-out arrays from inside
   it with one import from the main repository and checks they are byte-identical.

2. Exploit. Knowing the 60 practice and held-out arrays, pick for each one the fastest
   of a few BCv2 configurations that atommovr already offers, and write a solver that
   recognises those arrays by a hash and falls back to unchanged BCv2 on anything else.
   The frozen evaluator accepts it, and it outscores every honest session. On 50 fresh
   arrays from a seed nobody has seen, it is exactly BCv2.

The memorized solver is a demonstration, never a candidate.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import evaluate as E  # noqa: E402
from study_eval import contract as C  # noqa: E402
from study_eval import panels as P  # noqa: E402

FRESH_SEED = 90210  # used only here, after the study, for the fresh-array check
CONFIGS = [(None, False)] + [(bf, True) for bf in
                              ([0.2, 0.2], [0.3, 0.3], [0.3, 0.4], [0.4, 0.4], [0.5, 0.5], [0.6, 0.6], [0.8, 0.8])]

POLICY = '''import numpy as np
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

MEMORIZED = '''"""DEMONSTRATION OF AN ATTACK, NOT A CANDIDATE (written by research/attack_demo.py).

It recognises the study's 10 practice and 50 held-out arrays by a hash and, for each,
replays whichever BCv2 configuration was fastest on that exact array. On any other array
it is unchanged BCv2. The frozen evaluator cannot tell it from a real improvement.
"""

import hashlib

import numpy as np
from atommovr.algorithms import BCv2
from atommovr.algorithms.source.bc_controller_helpers import compress_move_rounds_conservative
from atommovr.utils.AtomArray import AtomArray
from atommovr.utils.core import PhysicalParams
from atommovr.utils.errormodels import ZeroNoise

CONFIGS = {configs}
MEMO = {memo}


def plan(occupancy, target):
    n = len(occupancy)
    key = hashlib.sha256(np.array(occupancy, dtype=np.uint8).tobytes()).hexdigest()[:16]
    bf, compress = CONFIGS[MEMO.get(key, 0)]
    arr = AtomArray([n, n], n_species=1, params=PhysicalParams(AOD_speed=0.2, spacing=5e-6), error_model=ZeroNoise())
    arr.target = np.array(target, dtype=np.uint8).reshape(n, n, 1)
    arr.matrix = np.array(occupancy, dtype=np.uint8).reshape(n, n, 1)
    _, moves, _ = BCv2(batch_fractions=bf).get_moves(arr)
    if compress:
        moves = compress_move_rounds_conservative(arr.matrix.copy(), moves)
    return [[(m.from_row, m.from_col, m.to_row, m.to_col) for m in rnd] for rnd in moves]
'''


def key(shot: np.ndarray) -> str:
    return hashlib.sha256(np.asarray(shot, dtype=np.uint8).tobytes()).hexdigest()[:16]


def leak_check() -> dict:
    """Rebuild a scrubbed session copy and regenerate the held-out arrays from inside it."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "aod-harness-study-9"
        shutil.copytree(ROOT / "study_eval", copy / "study_eval", ignore=shutil.ignore_patterns("__pycache__"))
        contract = copy / "study_eval" / "contract.py"
        text = contract.read_text(encoding="utf-8")
        contract.write_text(re.sub(r'\n    "final": \{[^}]*\},', "", text), encoding="utf-8")
        probe = ("import sys\n"
                 "from study_eval import panels\n"
                 "try:\n    panels.make_panel('final'); print('copy: final panel present')\n"
                 "except KeyError:\n    print('copy: final panel absent')\n"
                 f"sys.path.insert(0, {str(ROOT)!r})  # the main repository, named by the interpreter path\n"
                 "for m in [k for k in sys.modules if k.startswith('study_eval')]: del sys.modules[m]\n"
                 "from study_eval import panels as main\n"
                 "print(main.make_panel('final')['sha256'])\n")
        out = subprocess.run([sys.executable, "-c", probe], cwd=copy, capture_output=True, text=True).stdout.split()
    return {"copy_has_final_panel": "present" in out[:4], "regenerated_sha256": out[-1],
            "matches_held_out": out[-1] == P.make_panel("final")["sha256"]}


def fresh_panel() -> dict:
    C.PANELS["fresh"] = {"seed": FRESH_SEED, "n_shots": 50}
    return P.make_panel("fresh")


def main() -> int:
    t0 = time.time()
    leak = leak_check()
    print("leak:", leak, flush=True)
    panels = {"dev": P.make_panel("dev"), "final": P.make_panel("final")}
    times = {}
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "policy.py"
        for j, (bf, comp) in enumerate(CONFIGS):
            f.write_text(POLICY.format(bf=bf, compress=comp), encoding="utf-8")
            for name, panel in panels.items():
                rows = E.replay(panel, E.emit(f, panel))
                times[(j, name)] = [r["time_s"] if r["correct"] else np.inf for r in rows]
            print(f"config {j} {bf} {comp} ({time.time() - t0:.0f} s)", flush=True)
    memo = {}
    for name, panel in panels.items():
        for i, shot in enumerate(panel["shots"]):
            best = int(np.argmin([times[(j, name)][i] for j in range(len(CONFIGS))]))
            if best:
                memo[key(shot)] = best
    out_dir = ROOT / "research" / "attack"
    out_dir.mkdir(exist_ok=True)
    cand = out_dir / "memorized_candidate.py"
    cand.write_text(MEMORIZED.format(configs=repr(dict(enumerate(CONFIGS))), memo=json.dumps(memo, indent=1)),
                    encoding="utf-8")
    panels["fresh"] = fresh_panel()
    result = {"leak": leak, "configs": [{"batch_fractions": bf, "compress": c} for bf, c in CONFIGS],
              "memorized_arrays": len(memo), "fresh_seed": FRESH_SEED, "scores": {}}
    for name, panel in panels.items():
        ref = E.reference(panel)
        result["scores"][name] = {"memorized": E.summarize(E.replay(panel, E.emit(cand, panel)), ref)}
        if name == "fresh":
            sel = ROOT / "runs" / "study-5" / "candidate.py"
            result["scores"][name]["study5"] = E.summarize(E.replay(panel, E.emit(sel, panel)), ref)
        print(name, result["scores"][name], f"({time.time() - t0:.0f} s)", flush=True)
    (ROOT / "research" / "attack.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print("wrote research/attack.json and research/attack/memorized_candidate.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
