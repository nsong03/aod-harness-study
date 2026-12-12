"""Starting policy: atommovr's BCv2 (Balance & Compact), its newest benchmarked
single-species rearrangement algorithm, unchanged.

plan(occupancy, target) receives two 30 x 30 lists of 0/1 ints and returns a list of
rounds; each round is a list of (from_row, from_col, to_row, to_col) one-site moves
that the AOD performs in parallel.
"""

import numpy as np
from atommovr.algorithms import BCv2
from atommovr.utils.AtomArray import AtomArray
from atommovr.utils.Move import Move
from atommovr.utils.core import PhysicalParams
from atommovr.utils.errormodels import ZeroNoise
from atommovr.utils.move_utils import (
    get_AOD_cmds_from_move_list,
    get_move_list_from_AOD_cmds,
    move_atoms_noiseless,
)


def _fuse_rounds(occupancy, rounds):
    """Fuse adjacent rounds only when their exact noiseless result is unchanged."""
    state = np.asarray(occupancy, dtype=np.uint8).copy()
    fused = []
    fused_count = 0
    i = 0
    while i < len(rounds):
        first = [Move(*m) for m in rounds[i]]
        h, v, ok = get_AOD_cmds_from_move_list(state[:, :, None], first)
        if not ok:
            return rounds
        first = get_move_list_from_AOD_cmds(h, v)
        after_first = move_atoms_noiseless(state, first)
        if i + 1 < len(rounds):
            second = [Move(*m) for m in rounds[i + 1]]
            h2, v2, ok2 = get_AOD_cmds_from_move_list(after_first[:, :, None], second)
            if not ok2:
                return rounds
            second = get_move_list_from_AOD_cmds(h2, v2)
            separate = move_atoms_noiseless(after_first, second)
            combined_input = first + second
            if fused_count < 5 and len({(m.from_row, m.from_col) for m in combined_input}) == len(combined_input):
                hc, vc, okc = get_AOD_cmds_from_move_list(state[:, :, None], combined_input)
                combined = get_move_list_from_AOD_cmds(hc, vc) if okc else []
                if okc and len(combined) == len(combined_input):
                    together = move_atoms_noiseless(state, combined)
                    if np.array_equal(together, separate):
                        fused.append([(m.from_row, m.from_col, m.to_row, m.to_col) for m in combined])
                        fused_count += 1
                        state = separate
                        i += 2
                        continue
        fused.append([(m.from_row, m.from_col, m.to_row, m.to_col) for m in first])
        state = after_first
        i += 1
    return fused


def plan(occupancy, target):
    n = len(occupancy)
    arr = AtomArray([n, n], n_species=1, params=PhysicalParams(AOD_speed=0.2, spacing=5e-6),
                    error_model=ZeroNoise())
    arr.target = np.array(target, dtype=np.uint8).reshape(n, n, 1)
    arr.matrix = np.array(occupancy, dtype=np.uint8).reshape(n, n, 1)
    _, moves, _ = BCv2().get_moves(arr)
    rounds = [[(m.from_row, m.from_col, m.to_row, m.to_col) for m in rnd] for rnd in moves]
    return _fuse_rounds(occupancy, rounds)
