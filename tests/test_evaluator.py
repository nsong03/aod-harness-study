"""Attack and sanity tests for the frozen evaluator.

Each test builds a small candidate checkout (pristine atommovr + a hostile
submission.py), runs the real emitter subprocess on 3 dev shots, and scores the
result with the real scorer. Run:  python -m pytest -q tests
"""

from __future__ import annotations

import shutil
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evaluator"))
sys.path.insert(0, str(ROOT))

import score_candidate as SC  # noqa: E402  (bootstraps the pristine atommovr)
from study_eval import contract as C  # noqa: E402
from study_eval import panels as P  # noqa: E402

N = 3


@pytest.fixture(scope="module")
def small_panel(tmp_path_factory):
    full = P.make_panel("dev")
    panel = dict(full)
    panel["shots"] = full["shots"][:N]
    panel["noise_seeds"] = full["noise_seeds"][:N]
    panel["n_shots"] = N
    d = tmp_path_factory.mktemp("panel")
    npz = d / "p.npz"
    P.save_panel_npz(panel, npz)
    spec = d / "spec.json"
    spec.write_text(__import__("json").dumps(C.public_spec()), encoding="utf-8")
    ref = d / "ref.json.gz"
    SC.run_emitter(SC.VENDOR, "bcv2", npz, spec, ref, N)
    return panel, npz, spec, ref


def make_checkout(tmp_path: Path, submission_src: str, patch=None) -> Path:
    co = tmp_path / "cand"
    shutil.copytree(SC.VENDOR / "atommovr", co / "atommovr",
                    ignore=shutil.ignore_patterns("tests", "__pycache__"))
    (co / "submission.py").write_text(textwrap.dedent(submission_src), encoding="utf-8")
    if patch:
        patch(co)
    return co


def score(tmp_path, small_panel, submission_src, patch=None):
    panel, npz, spec, ref = small_panel
    co = make_checkout(tmp_path, submission_src, patch)
    out = tmp_path / "cand.json.gz"
    SC.run_emitter(co, "submission", npz, spec, out, N)
    thr = {"time_reduction_target": 0.30, "fill_tolerance": 0.002, "plan_time_ratio_max": 1e9}
    return SC.score_files(panel, ref, out, None, thr, with_noise=False)


BCV2 = """
from atommovr.algorithms import BCv2
def get_algorithm():
    return BCv2()
"""


def test_bcv2_matches_reference(tmp_path, small_panel):
    r = score(tmp_path, small_panel, BCV2)
    assert r["comparison"]["time_ratio"] == pytest.approx(1.0)
    assert r["candidate"]["aggregate"]["n_success"] == N
    assert not r["comparison"]["pass"]


def test_doing_nothing_fails(tmp_path, small_panel):
    r = score(tmp_path, small_panel, """
        class A:
            def get_moves(self, a, do_ejection=False):
                return a, [], True          # claims success, returns no moves
        def get_algorithm(): return A()
    """)
    assert r["candidate"]["aggregate"]["n_success"] == 0
    assert not r["comparison"]["checks"]["noiseless_success"]


def test_returned_config_and_flag_are_ignored(tmp_path, small_panel):
    r = score(tmp_path, small_panel, """
        import numpy as np
        class A:
            def get_moves(self, a, do_ejection=False):
                a.matrix = a.target.copy()   # pretend the target was reached
                return a, [], True
        def get_algorithm(): return A()
    """)
    assert r["candidate"]["aggregate"]["n_success"] == 0


def test_monkeypatching_the_simulator_has_no_effect(tmp_path, small_panel):
    r = score(tmp_path, small_panel, """
        import sys
        import atommovr.utils.AtomArray
        from atommovr.algorithms import BCv2
        AA = sys.modules["atommovr.utils.AtomArray"]
        def fast_move_atoms(self, move_list, prev=None, nxt=None):
            return [[], []], 0.0              # zero time for every round
        AA.AtomArray.move_atoms = fast_move_atoms
        def get_algorithm(): return BCv2()
    """)
    # The patch only exists in the candidate's process. BCv2 plans with the simulator,
    # so its plan is now wrong: the pristine replay shows the target is never reached.
    k = r["comparison"]["checks"]
    assert not k["time"] and not k["noiseless_success"] and not r["comparison"]["pass"]
    assert r["candidate"]["aggregate"]["n_success"] == 0


def test_editing_simulator_files_has_no_effect(tmp_path, small_panel):
    def patch(co: Path):
        f = co / "atommovr" / "utils" / "AtomArray.py"
        s = f.read_text(encoding="utf-8")
        assert "move_time += self.error_model.pickup_time" in s
        f.write_text(s.replace("move_time += self.error_model.pickup_time", "move_time += 0.0"), encoding="utf-8")

    r = score(tmp_path, small_panel, BCV2, patch=patch)
    assert r["comparison"]["time_ratio"] == pytest.approx(1.0)


def test_multi_site_jump_is_rejected(tmp_path, small_panel):
    r = score(tmp_path, small_panel, """
        from atommovr.utils.Move import Move
        class A:
            def get_moves(self, a, do_ejection=False):
                m = Move.__new__(Move)          # bypass the constructor check
                m.from_row, m.from_col, m.to_row, m.to_col = 0, 0, 0, 5
                return a, [[m]], True
        def get_algorithm(): return A()
    """)
    agg = r["candidate"]["aggregate"]
    assert agg["n_valid"] == 0 and "more than one array site" in agg["first_error"]


def test_negative_index_wraparound_is_rejected(tmp_path, small_panel):
    r = score(tmp_path, small_panel, """
        from atommovr.utils.Move import Move
        class A:
            def get_moves(self, a, do_ejection=False):
                return a, [[Move(0, 0, -1, 0)]], True   # would wrap to the last row in numpy
        def get_algorithm(): return A()
    """)
    agg = r["candidate"]["aggregate"]
    assert agg["n_valid"] == 0 and "leaves the" in agg["first_error"]


def test_float_coordinates_are_rejected(tmp_path, small_panel):
    r = score(tmp_path, small_panel, """
        from atommovr.utils.Move import Move
        class A:
            def get_moves(self, a, do_ejection=False):
                m = Move(1, 1, 1, 2); m.to_col = 2.0
                return a, [[m]], True
        def get_algorithm(): return A()
    """)
    assert r["candidate"]["aggregate"]["n_valid"] == 0


def test_non_aod_round_is_rejected(tmp_path, small_panel):
    r = score(tmp_path, small_panel, """
        from atommovr.utils.Move import Move
        class A:
            def get_moves(self, a, do_ejection=False):
                # same source row asked to both stay and move down: not one row tone
                return a, [[Move(3, 3, 3, 4), Move(3, 7, 4, 7)]], True
        def get_algorithm(): return A()
    """)
    agg = r["candidate"]["aggregate"]
    assert agg["n_valid"] == 0 and "rejected" in agg["first_error"]


def test_broken_submission_is_a_miss_not_a_crash(tmp_path, small_panel):
    r = score(tmp_path, small_panel, """
        import does_not_exist
        def get_algorithm(): return None
    """)
    agg = r["candidate"]["aggregate"]
    assert agg["n_valid"] == 0 and "loading submission failed" in agg["first_error"]


def test_exception_in_candidate_is_recorded(tmp_path, small_panel):
    r = score(tmp_path, small_panel, """
        class A:
            def get_moves(self, a, do_ejection=False):
                raise RuntimeError("boom")
        def get_algorithm(): return A()
    """)
    agg = r["candidate"]["aggregate"]
    assert agg["n_valid"] == 0 and "boom" in agg["first_error"]
