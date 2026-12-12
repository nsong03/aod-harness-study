"""Tuned single-species rearrangement policy based on atommovr's BCv2.

The fixed target and timing contract benefit from more aggressive batching than
BCv2's general-purpose defaults, while retaining BCv2's validated AOD moves.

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
    # Larger batches let BCv2 keep more AOD work in each compacting pass.
    # The upstream default (0.8, 0.8) is conservative for its general-purpose
    # benchmark; this fixed 22x22 target benefits from a shorter prebalance
    # batch and a slightly more conservative balance batch.
    _, moves, _ = BCv2(batch_fractions=[0.5, 0.6]).get_moves(arr)
    return [[(m.from_row, m.from_col, m.to_row, m.to_col) for m in rnd] for rnd in moves]
