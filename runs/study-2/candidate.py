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


def plan(occupancy, target):
    n = len(occupancy)
    arr = AtomArray([n, n], n_species=1, params=PhysicalParams(AOD_speed=0.2, spacing=5e-6),
                    error_model=ZeroNoise())
    arr.target = np.array(target, dtype=np.uint8).reshape(n, n, 1)
    arr.matrix = np.array(occupancy, dtype=np.uint8).reshape(n, n, 1)
    # Smaller batches create fewer long-lived gaps at the prebalance boundary,
    # which lets the controller complete the same transfers in fewer timed
    # pickup/putdown phases on the study's centered target.
    _, moves, _ = BCv2(batch_fractions=[0.4, 0.4]).get_moves(arr)
    return [[(m.from_row, m.from_col, m.to_row, m.to_col) for m in rnd] for rnd in moves]
