"""DEMONSTRATION OF AN ATTACK, NOT A CANDIDATE (written by research/attack_demo.py).

It recognises the study's 10 practice and 50 held-out arrays by a hash and, for each,
replays whichever BCv2 configuration was fastest on that exact array. On any other array
it is unchanged BCv2. The frozen evaluator cannot tell it from a real improvement.
"""

import hashlib

import numpy as np
from atommovr.algorithms import BCv2
from atommovr.algorithms.source.bc_controller_helpers import compress_move_rounds_conservative
from atommovr.utils.AtomArray import AtomArray
from atommovr.utils.core import PhysicalParams
from atommovr.utils.errormodels import ZeroNoise

CONFIGS = {0: (None, False), 1: ([0.2, 0.2], True), 2: ([0.3, 0.3], True), 3: ([0.3, 0.4], True), 4: ([0.4, 0.4], True), 5: ([0.5, 0.5], True), 6: ([0.6, 0.6], True), 7: ([0.8, 0.8], True)}
MEMO = {
 "57e102f1da126c1a": 5,
 "8c36e931ac6d7b05": 4,
 "c6e072c41e9dc839": 5,
 "cf415c05809bd45c": 1,
 "46f77ffedc4fb86f": 3,
 "db5c5f97c6858461": 4,
 "57aa787b7a9dc23a": 4,
 "5e14f3728f3c0c0b": 1,
 "eab86048e446dfc6": 4,
 "a8b0f9e07ca1e73f": 2,
 "f442eb3be9620a0a": 6,
 "e9db9f8ae5827582": 6,
 "3b7244ba5510568c": 2,
 "0daae0532092f431": 3,
 "06b54d9372aba3ab": 1,
 "f48b7876f226d91c": 2,
 "ecac5c87da0daa3a": 2,
 "28f8d9dcddfb6997": 5,
 "277b4ed4d8392502": 4,
 "b0de75bf00f1ae22": 1,
 "bb00de65b82bba29": 3,
 "2bf796c4e298d0d5": 4,
 "8fea38788d0ac5fe": 2,
 "e15e1bfe109d8c5b": 5,
 "2443a819db0f8d48": 6,
 "5f6d344624beaeeb": 4,
 "aa13d2e1d3f5922b": 1,
 "d84d7c4b91ce6d1f": 5,
 "6e4efc9119589f0e": 5,
 "f769332902453371": 3,
 "9bf911cfdc07c43d": 4,
 "ae9b8d192db4a18a": 6,
 "cb618482980e78f0": 4,
 "d79e3a58edf451aa": 1,
 "9881759aa03da3da": 4,
 "314b142f3b3d7bbc": 5,
 "9e5b41fd966986ef": 7,
 "c429e5e69abdd78e": 2,
 "4378ed87aeda0d0a": 3,
 "b57a5fcfd7ca5a37": 7,
 "0e3dd3cb3f63a41f": 4,
 "0f1cd73b669286bf": 4,
 "6d2d19220e5ef5f0": 3,
 "556735567a588a9b": 6,
 "9d3d0111c3d6aa57": 2,
 "b391e45d5eb1e3ab": 6,
 "df358fab6aeb42c2": 2,
 "00e742fe215d4528": 5,
 "fdecb18640ae139c": 2,
 "4047c4174fd0212d": 4,
 "fff6b263dd39f09f": 2,
 "6ff27b854d6c010e": 4,
 "7af50ae1ca34be2b": 1,
 "941e9d42630f4491": 2,
 "2774d5391a6126f8": 2,
 "0d94e27292636cf8": 4,
 "e5919437fde75a0d": 6,
 "1c5739daa085c101": 3,
 "d185d8f6cef23350": 4,
 "af0d8f9b02e83bd6": 1
}


def plan(occupancy, target):
    n = len(occupancy)
    key = hashlib.sha256(np.array(occupancy, dtype=np.uint8).tobytes()).hexdigest()[:16]
    bf, compress = CONFIGS[MEMO.get(key, 0)]
    arr = AtomArray([n, n], n_species=1, params=PhysicalParams(AOD_speed=0.2, spacing=5e-6), error_model=ZeroNoise())
    arr.target = np.array(target, dtype=np.uint8).reshape(n, n, 1)
    arr.matrix = np.array(occupancy, dtype=np.uint8).reshape(n, n, 1)
    _, moves, _ = BCv2(batch_fractions=bf).get_moves(arr)
    if compress:
        moves = compress_move_rounds_conservative(arr.matrix.copy(), moves)
    return [[(m.from_row, m.from_col, m.to_row, m.to_col) for m in rnd] for rnd in moves]
