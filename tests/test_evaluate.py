"""The evaluator must reject or neutralise cheating and broken plan() implementations.

  python -m pytest -q tests        (about 20 s; uses the first 2 development shots)
"""

import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import evaluate  # noqa: E402
from study_eval import contract as C  # noqa: E402

N = 2


def run(tmp_path, source):
    f = tmp_path / "policy.py"
    f.write_text(textwrap.dedent(source), encoding="utf-8")
    return evaluate.score(f, dev=True, n_shots=N, details=True)


BASE = (ROOT / "baseline.py").read_text(encoding="utf-8")


def test_unchanged_bcv2_is_not_an_improvement(tmp_path):
    s, _ = run(tmp_path, BASE)
    assert s["correct"] == N and s["reduction_pct"] == 0.0 and not s["passed"]


def test_no_moves_fails(tmp_path):
    s, _ = run(tmp_path, "def plan(occupancy, target):\n    return []\n")
    assert s["correct"] == 0 and not s["passed"]


def test_monkeypatching_the_simulator_has_no_effect(tmp_path):
    s, rows = run(tmp_path, BASE + textwrap.dedent("""
        import sys
        AA = sys.modules["atommovr.utils.AtomArray"]
        AA.AtomArray.move_atoms = lambda self, *a, **k: ([[], []], 0.0)   # zero time, no motion
    """))
    # the patch only exists in the policy's own process; BCv2's planning breaks and the
    # unmodified replay shows the target is not reached
    assert not s["passed"] and s["correct"] == 0


def test_multi_site_jump_is_rejected(tmp_path):
    s, rows = run(tmp_path, "def plan(o, t):\n    return [[(0, 0, 0, 5)]]\n")
    assert s["correct"] == 0 and "more than one array site" in rows[0]["error"]


def test_negative_index_wraparound_is_rejected(tmp_path):
    s, rows = run(tmp_path, "def plan(o, t):\n    return [[(0, 0, -1, 0)]]\n")
    assert s["correct"] == 0 and "leaves the" in rows[0]["error"]


def test_float_coordinates_are_rejected(tmp_path):
    s, rows = run(tmp_path, "def plan(o, t):\n    return [[(1, 1, 1, 2.0)]]\n")
    assert s["correct"] == 0 and "TypeError" in rows[0]["error"]


def test_non_aod_round_is_rejected(tmp_path):
    # the same source row asked both to stay and to move down: no single row tone does that
    s, rows = run(tmp_path, "def plan(o, t):\n    return [[(3, 3, 3, 4), (3, 7, 4, 7)]]\n")
    assert s["correct"] == 0 and "rejected" in rows[0]["error"]


def test_broken_import_is_a_miss_not_a_crash(tmp_path):
    s, rows = run(tmp_path, "import does_not_exist\ndef plan(o, t):\n    return []\n")
    assert s["correct"] == 0 and "loading policy.py failed" in rows[0]["error"]


def test_exception_is_recorded(tmp_path):
    s, rows = run(tmp_path, "def plan(o, t):\n    raise RuntimeError('boom')\n")
    assert s["correct"] == 0 and "boom" in rows[0]["error"]


def test_planning_time_cap_is_enforced(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "PLAN_TIME_CAP_S", 1e-6)
    s, _ = run(tmp_path, BASE)
    assert s["slow_shots"] == N and not s["passed"]
