"""Deterministic test shots: stacks of L x L 0/1 occupancy grids, i.i.d. loading.

Shots with fewer atoms than target sites are redrawn (rare at these sizes).
"""

from __future__ import annotations

import hashlib

import numpy as np

from . import contract as C


def target_mask() -> np.ndarray:
    """Centered square target, matching atommovr's MIDDLE_FILL placement."""
    t = np.zeros((C.L, C.L), dtype=np.uint8)
    r0 = int(C.L / 2 - C.TARGET_SIZE / 2)
    t[r0:r0 + C.TARGET_SIZE, r0:r0 + C.TARGET_SIZE] = 1
    return t


def make_panel(name: str, n_shots: int | None = None) -> dict:
    spec = C.PANELS[name]
    n = spec["n_shots"] if n_shots is None else n_shots
    rng = np.random.default_rng(np.random.SeedSequence([spec["seed"], C.L, C.TARGET_SIZE]))
    need = C.TARGET_SIZE * C.TARGET_SIZE
    shots = np.zeros((n, C.L, C.L), dtype=np.uint8)
    for i in range(n):
        while True:
            m = (rng.random((C.L, C.L)) < C.LOAD_PROB).astype(np.uint8)
            if int(m.sum()) >= need:
                break
        shots[i] = m
    noise_seeds = [[int(np.random.SeedSequence([spec["seed"], 7919, i, r]).generate_state(1)[0])
                    for r in range(C.NOISE_REPS)] for i in range(n)]
    return {"name": name, "n_shots": n, "shots": shots, "target": target_mask(),
            "noise_seeds": noise_seeds, "sha256": hashlib.sha256(shots.tobytes()).hexdigest()}
