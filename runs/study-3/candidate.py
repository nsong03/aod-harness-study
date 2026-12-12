"""Starting policy: atommovr's BCv2 (Balance & Compact), its newest benchmarked
single-species rearrangement algorithm, unchanged.

plan(occupancy, target) receives two 30 x 30 lists of 0/1 ints and returns a list of
rounds; each round is a list of (from_row, from_col, to_row, to_col) one-site moves
that the AOD performs in parallel.
"""

import numpy as np
from atommovr.algorithms import BCv2
from atommovr.utils.AtomArray import AtomArray
from atommovr.utils.core import PhysicalParams
from atommovr.utils.errormodels import ZeroNoise
from atommovr.algorithms.source.bc_controller_helpers import compress_move_rounds_conservative


def plan(occupancy, target):
    n = len(occupancy)
    arr = AtomArray([n, n], n_species=1, params=PhysicalParams(AOD_speed=0.2, spacing=5e-6),
                    error_model=ZeroNoise())
    arr.target = np.array(target, dtype=np.uint8).reshape(n, n, 1)
    arr.matrix = np.array(occupancy, dtype=np.uint8).reshape(n, n, 1)
    _, moves, _ = BCv2().get_moves(arr)
    moves = compress_move_rounds_conservative(arr.matrix, moves)
    return [[(m.from_row, m.from_col, m.to_row, m.to_col) for m in rnd] for rnd in moves]
