"""Replay move lists on the atommovr simulator: validity, simulated time, noisy fill.

This module imports `atommovr` from whatever is first on sys.path. evaluate.py puts
the vendored, unmodified copy (commit cca2553) there.

Moves are plain integers: rounds -> [[from_row, from_col, to_row, to_col], ...].
"""

from __future__ import annotations

import math
import operator

import numpy as np

from . import contract as C


class InvalidMoves(Exception):
    pass


# ---------------------------------------------------------------------------
# (De)serialization
# ---------------------------------------------------------------------------

def serialize_move_set(move_set) -> list:
    """Algorithm output (list of rounds of Move objects) -> nested int lists.

    Uses operator.index so floats / non-integers are rejected instead of truncated.
    """
    if move_set is None:
        return []
    out = []
    for k, rnd in enumerate(move_set):
        if not isinstance(rnd, (list, tuple)):
            raise InvalidMoves(f"round {k}: expected a list of Move objects, got {type(rnd).__name__}")
        r = []
        for m in rnd:
            try:
                r.append([operator.index(m.from_row), operator.index(m.from_col),
                          operator.index(m.to_row), operator.index(m.to_col)])
            except Exception as e:  # noqa: BLE001
                raise InvalidMoves(f"round {k}: move {m!r} has non-integer coordinates ({e})") from e
        out.append(r)
    return out


def build_rounds(rounds: list, L: int) -> list:
    """Nested int lists -> list of rounds of (this simulator's) Move objects, with bounds checks."""
    from atommovr.utils.Move import Move

    if len(rounds) > C.MAX_ROUNDS:
        raise InvalidMoves(f"{len(rounds)} rounds exceeds the limit of {C.MAX_ROUNDS}")
    move_set = []
    for k, rnd in enumerate(rounds):
        moves = []
        for mv in rnd:
            if len(mv) != 4:
                raise InvalidMoves(f"round {k}: move {mv} does not have 4 coordinates")
            fr, fc, tr, tc = (int(x) for x in mv)
            if not all(0 <= x < L for x in (fr, fc, tr, tc)):
                raise InvalidMoves(f"round {k}: move {mv} leaves the {L}x{L} array")
            try:
                moves.append(Move(fr, fc, tr, tc))
            except ValueError as e:
                raise InvalidMoves(f"round {k}: move {mv}: {e}") from e
        move_set.append(moves)
    return move_set


# ---------------------------------------------------------------------------
# Simulator construction
# ---------------------------------------------------------------------------

def _counting_model_class():
    from atommovr.utils.ErrorModel import ErrorModel

    class CountingModel(ErrorModel):
        """Deterministic model with the study's timing, zero failure rates and no
        vacuum loss. Counts how many rounds incur each timed overhead."""

        def __init__(self):
            super().__init__(
                putdown_time=C.PUTDOWN_TIME, pickup_time=C.PICKUP_TIME,
                accel_time=C.ACCEL_TIME, decel_time=C.DECEL_TIME,
                pickup_fail_rate=0, putdown_fail_rate=0,
                accel_fail_rate=0, decel_fail_rate=0,
                lifetime=math.inf, seed=0,
            )
            self.name = "StudyDeterministic"
            self.counts = {"pickup": 0, "putdown": 0, "accel": 0, "decel": 0,
                           "collision_inevitable": 0, "collision_avoidable": 0}

        # the simulator calls these only when at least one move is eligible
        def apply_pickup_errors_mask(self, event_mask, eligible):
            self.counts["pickup"] += 1

        def apply_putdown_errors_mask(self, event_mask, eligible):
            self.counts["putdown"] += 1

        def apply_accel_errors_mask(self, event_mask, eligible):
            self.counts["accel"] += 1

        def apply_decel_errors_mask(self, event_mask, eligible):
            self.counts["decel"] += 1

        def apply_inevitable_collision_mask(self, event_mask, eligible):
            self.counts["collision_inevitable"] += int(np.count_nonzero(eligible))
            super().apply_inevitable_collision_mask(event_mask, eligible)

        def apply_avoidable_collision_mask(self, event_mask, eligible):
            self.counts["collision_avoidable"] += int(np.count_nonzero(eligible))
            super().apply_avoidable_collision_mask(event_mask, eligible)

    return CountingModel


def noisy_model(seed: int):
    from atommovr.utils.errormodels import UniformVacuumTweezerError

    return UniformVacuumTweezerError(
        putdown_time=C.PUTDOWN_TIME, pickup_time=C.PICKUP_TIME,
        accel_time=C.ACCEL_TIME, decel_time=C.DECEL_TIME,
        pickup_fail_rate=C.PICKUP_FAIL, putdown_fail_rate=C.PUTDOWN_FAIL,
        accel_fail_rate=0, decel_fail_rate=0,
        lifetime=C.LIFETIME_S, seed=int(seed),
    )


def make_array(L: int, target_size: int, init: np.ndarray, error_model):
    from atommovr.utils.AtomArray import AtomArray
    from atommovr.utils.core import Configurations, PhysicalParams

    arr = AtomArray(
        [L, L], n_species=1,
        params=PhysicalParams(AOD_speed=C.AOD_SPEED, spacing=C.SPACING, loading_prob=C.LOAD_PROB),
        error_model=error_model,
    )
    arr.generate_target(Configurations.MIDDLE_FILL, middle_size=[target_size, target_size])
    arr.matrix = np.asarray(init, dtype=np.uint8).reshape(L, L, 1).copy()
    return arr


# ---------------------------------------------------------------------------
# Replays
# ---------------------------------------------------------------------------

def replay_deterministic(init, rounds, L, target_size) -> dict:
    """Noiseless replay with the study's timing. Returns time, success and diagnostics.

    Raises InvalidMoves if the move set is malformed or rejected by the simulator.
    """
    from atommovr.algorithms.Algorithm_class import Algorithm
    from atommovr.utils.move_utils import get_AOD_cmds_from_move_list

    CountingModel = _counting_model_class()

    # 1) official time: the simulator's own evaluate_moves
    move_set = build_rounds(rounds, L)
    model = CountingModel()
    arr = make_array(L, target_size, init, model)
    try:
        t_total, (n_rounds, n_moves) = arr.evaluate_moves(move_set)
    except (ValueError, IndexError) as e:
        raise InvalidMoves(f"simulator rejected the move set: {str(e)[:300]}") from e
    success = bool(Algorithm.get_success_flag(arr.matrix, arr.target, do_ejection=False))
    filled = int(np.sum(arr.matrix[:, :, 0] * arr.target[:, :, 0]))

    # 2) diagnostics pass (atoms carried, tones per axis); mirrors evaluate_moves' loop
    move_set2 = build_rounds(rounds, L)
    arr2 = make_array(L, target_size, init, CountingModel())
    atom_moves = 0
    max_h = max_v = 0
    t_check = 0.0
    for k, mvl in enumerate(move_set2):
        occ = arr2.matrix[:, :, 0]
        atom_moves += sum(int(occ[m.from_row, m.from_col] > 0) for m in mvl)
        if mvl:
            h, v, ok = get_AOD_cmds_from_move_list(arr2.matrix, mvl)
            max_h = max(max_h, int(np.count_nonzero(h)))
            max_v = max(max_v, int(np.count_nonzero(v)))
        prev = move_set2[k - 1] if k > 0 else []
        nxt = move_set2[k + 1] if k + 1 < len(move_set2) else []
        _, dt = arr2.move_atoms(mvl, prev, nxt)
        t_check += dt
    if not math.isclose(t_check, t_total, rel_tol=1e-9, abs_tol=1e-12):
        raise RuntimeError(f"internal check failed: diagnostic time {t_check} != {t_total}")

    c = model.counts
    overhead = (c["pickup"] * C.PICKUP_TIME + c["putdown"] * C.PUTDOWN_TIME
                + c["accel"] * C.ACCEL_TIME + c["decel"] * C.DECEL_TIME)
    return {
        "time_s": float(t_total),
        "transport_s": float(t_total - overhead),
        "pickup_rounds": c["pickup"], "putdown_rounds": c["putdown"],
        "accel_rounds": c["accel"], "decel_rounds": c["decel"],
        "collision_losses": c["collision_inevitable"] + c["collision_avoidable"],
        "rounds": int(n_rounds), "moves": int(n_moves), "atom_moves": int(atom_moves),
        "max_h_tones": max_h, "max_v_tones": max_v,
        "success": success, "filled": filled,
    }


def replay_noisy_fill(init, rounds, L, target_size, seed: int) -> float:
    move_set = build_rounds(rounds, L)
    arr = make_array(L, target_size, init, noisy_model(seed))
    try:
        arr.evaluate_moves(move_set)
    except (ValueError, IndexError) as e:
        raise InvalidMoves(f"simulator rejected the move set (noisy replay): {str(e)[:300]}") from e
    t = arr.target[:, :, 0]
    return float(np.sum(arr.matrix[:, :, 0] * t) / np.sum(t))
