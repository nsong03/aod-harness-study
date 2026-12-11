"""Replay move sets on the atommovr simulator and compute study metrics.

This module imports `atommovr` from whatever is first on sys.path. The frozen
evaluator puts the pristine vendored copy (commit cca2553) there; the dev
checks inside a workspace use the workspace copy.

Moves are exchanged as plain integers: rounds -> [[from_row, from_col, to_row, to_col], ...].
"""

from __future__ import annotations

import math
import operator
from dataclasses import dataclass, field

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


# ---------------------------------------------------------------------------
# Panel scoring
# ---------------------------------------------------------------------------

def score_panel(panel: dict, emitted: dict, with_noise: bool = True) -> dict:
    """Score emitted moves for every shot of a panel.

    `emitted` = {"shots": [{"index", "rounds", "plan_s", "error"}, ...]}.
    """
    L, ts = panel["L"], panel["target_size"]
    per_shot = []
    for i in range(panel["n_shots"]):
        e = emitted["shots"][i]
        assert e["index"] == i, "emitted shots out of order"
        rec = {"index": i, "plan_s": e.get("plan_s"), "valid": False, "error": e.get("error")}
        if rec["error"] is None:
            try:
                rec.update(replay_deterministic(panel["shots"][i], e["rounds"], L, ts))
                rec["valid"] = True
                if with_noise:
                    rec["fill_noisy"] = [
                        replay_noisy_fill(panel["shots"][i], e["rounds"], L, ts, s)
                        for s in panel["noise_seeds"][i]
                    ]
            except InvalidMoves as ex:
                rec["error"] = str(ex)
        if not rec["valid"]:
            rec["success"] = False
            if with_noise:
                rec["fill_noisy"] = [0.0] * len(panel["noise_seeds"][i])
        per_shot.append(rec)
    return {"per_shot": per_shot, "aggregate": aggregate(per_shot, with_noise)}


def aggregate(per_shot: list, with_noise: bool = True) -> dict:
    n = len(per_shot)
    valid = [r for r in per_shot if r["valid"]]

    def mean(key):
        return float(np.mean([r[key] for r in valid])) if valid else float("nan")

    plans = [r["plan_s"] for r in per_shot if r.get("plan_s") is not None]
    agg = {
        "n_shots": n,
        "n_valid": len(valid),
        "n_success": sum(1 for r in per_shot if r.get("success")),
        "mean_time_s": mean("time_s") if len(valid) == n else float("nan"),
        "mean_time_valid_only_s": mean("time_s"),
        "mean_transport_s": mean("transport_s"),
        "mean_rounds": mean("rounds"),
        "mean_moves": mean("moves"),
        "mean_atom_moves": mean("atom_moves"),
        "mean_pickup_rounds": mean("pickup_rounds"),
        "mean_putdown_rounds": mean("putdown_rounds"),
        "mean_accel_rounds": mean("accel_rounds"),
        "mean_decel_rounds": mean("decel_rounds"),
        "total_collision_losses": int(sum(r["collision_losses"] for r in valid)) if valid else 0,
        "max_h_tones": int(max((r["max_h_tones"] for r in valid), default=0)),
        "max_v_tones": int(max((r["max_v_tones"] for r in valid), default=0)),
        "median_plan_s": float(np.median(plans)) if plans else float("nan"),
        "max_plan_s": float(np.max(plans)) if plans else float("nan"),
        "first_error": next((f"shot {r['index']}: {r['error']}" for r in per_shot if r.get("error")), None),
    }
    if with_noise:
        fills = np.array([np.mean(r["fill_noisy"]) for r in per_shot])
        agg["mean_fill_noisy"] = float(np.mean(fills))
        agg["sem_fill_noisy"] = float(np.std(fills, ddof=1) / math.sqrt(n)) if n > 1 else float("nan")
    return agg


def compare(cand: dict, ref: dict, thr: dict, ref_plan_median_s: float | None = None,
            with_noise: bool = True, n_boot: int = 2000) -> dict:
    """Pass/fail against the reference (BCv2) on the same panel, plus paired statistics."""
    ca, ra = cand["aggregate"], ref["aggregate"]
    ref_plan = ref_plan_median_s if ref_plan_median_s is not None else ra["median_plan_s"]
    all_valid_success = ca["n_success"] == ca["n_shots"]
    all_valid = ca["n_valid"] == ca["n_shots"]
    time_ratio = ca["mean_time_s"] / ra["mean_time_s"] if all_valid else float("nan")
    plan_ratio = ca["median_plan_s"] / ref_plan if ref_plan and ref_plan > 0 else float("nan")

    checks = {
        "time": bool(all_valid_success and time_ratio <= 1.0 - thr["time_reduction_target"]),
        "noiseless_success": bool(all_valid_success),
        "planning_time": bool(plan_ratio <= thr["plan_time_ratio_max"]),
    }
    out = {
        "time_ratio": time_ratio,
        "time_reduction": 1.0 - time_ratio if not math.isnan(time_ratio) else float("nan"),
        "plan_ratio": plan_ratio,
        "ref_plan_median_s": ref_plan,
    }
    if with_noise:
        fill_diff = ca["mean_fill_noisy"] - ra["mean_fill_noisy"]
        checks["fill"] = bool(fill_diff >= -thr["fill_tolerance"])
        out["fill_diff"] = fill_diff
        cf = np.array([np.mean(r["fill_noisy"]) for r in cand["per_shot"]])
        rf = np.array([np.mean(r["fill_noisy"]) for r in ref["per_shot"]])
        d = cf - rf
        out["fill_diff_paired_sem"] = float(np.std(d, ddof=1) / math.sqrt(len(d))) if len(d) > 1 else float("nan")
    out["checks"] = checks
    out["pass"] = bool(all(checks.values()))

    # paired bootstrap CI for the reduction in mean time (shots resampled jointly)
    if all_valid_success:
        ct = np.array([r["time_s"] for r in cand["per_shot"]])
        rt = np.array([r["time_s"] for r in ref["per_shot"]])
        rng = np.random.default_rng(12345)
        idx = rng.integers(0, len(ct), size=(n_boot, len(ct)))
        red = 1.0 - ct[idx].mean(axis=1) / rt[idx].mean(axis=1)
        out["time_reduction_ci95"] = [float(np.percentile(red, 2.5)), float(np.percentile(red, 97.5))]
    return out
