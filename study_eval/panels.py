"""Deterministic generation of test-shot panels (initial occupancy matrices).

A panel is a stack of L x L uint8 occupancy matrices drawn i.i.d. with
probability LOAD_PROB per site. Shots with fewer atoms than target sites are
redrawn (this is rare at the chosen sizes; the number of redraws is recorded).
"""

from __future__ import annotations

import hashlib

import numpy as np

from . import contract as C


def seed_to_int(seed) -> int:
    if isinstance(seed, (int, np.integer)):
        return int(seed)
    s = str(seed).strip().lower()
    if s.startswith("0x"):
        s = s[2:]
    return int(s, 16)


def seed_commitment(seed_hex: str) -> str:
    """SHA-256 commitment to the secret sealed seed."""
    return hashlib.sha256(f"{C.STUDY_NAME}|{seed_hex.strip().lower()}".encode()).hexdigest()


def target_mask(L: int, target_size: int) -> np.ndarray:
    """Centered square target, matching atommovr's MIDDLE_FILL placement."""
    t = np.zeros((L, L), dtype=np.uint8)
    r0 = int(L / 2 - target_size / 2)
    t[r0 : r0 + target_size, r0 : r0 + target_size] = 1
    return t


def make_panel(name: str, seed=None) -> dict:
    spec = dict(C.PANELS[name])
    if spec["seed"] == "SECRET":
        if seed is None:
            raise ValueError(f"panel '{name}' needs the secret sealed seed")
        base = seed_to_int(seed)
    else:
        base = seed_to_int(spec["seed"])
    L, ts, n = spec["L"], spec["target_size"], spec["n_shots"]
    # Different panels drawn from one secret seed get independent streams.
    ss = np.random.SeedSequence([base, L, ts, n, sum(map(ord, name))])
    rng = np.random.default_rng(ss)
    n_target = ts * ts
    shots = np.zeros((n, L, L), dtype=np.uint8)
    redraws = 0
    for i in range(n):
        while True:
            m = (rng.random((L, L)) < C.LOAD_PROB).astype(np.uint8)
            if int(m.sum()) >= n_target:
                break
            redraws += 1
        shots[i] = m
    noise_seeds = [
        [int(np.random.SeedSequence([base, 7919, i, r]).generate_state(1)[0]) for r in range(C.NOISE_REPS)]
        for i in range(n)
    ]
    digest = hashlib.sha256(shots.tobytes()).hexdigest()
    return {
        "name": name,
        "L": L,
        "target_size": ts,
        "n_shots": n,
        "shots": shots,
        "target": target_mask(L, ts),
        "noise_seeds": noise_seeds,
        "redraws": redraws,
        "sha256": digest,
    }


def save_panel_npz(panel: dict, path) -> None:
    """Only what an emitter needs: shots + geometry. No noise seeds."""
    np.savez_compressed(
        path,
        shots=panel["shots"],
        L=panel["L"],
        target_size=panel["target_size"],
    )
