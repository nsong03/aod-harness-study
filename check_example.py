"""Hand-checked worked example of the cost model, plus one real array.

  python check_example.py
"""

import numpy as np

import evaluate
from study_eval import contract as C
from study_eval import scoring as S


def simulated_us(atoms, rounds):
    occ = np.zeros((C.L, C.L), dtype=np.uint8)
    for r, c in atoms:
        occ[r, c] = 1
    d = S.replay_deterministic(occ, [[list(m) for m in rnd] for rnd in rounds], C.L, C.TARGET_SIZE)
    return round(1e6 * d["time_s"], 1)


def check() -> None:
    # One atom, one site: pickup 200 + accel 12.5 + one 5 um site at 0.2 m/s 25 + decel 12.5 + putdown 200
    assert simulated_us([(0, 0)], [[(0, 0, 0, 1)]]) == 450.0
    # Six sites in one straight run: the tone keeps moving, so pickup/putdown/accel/decel happen once
    assert simulated_us([(0, 0)], [[(0, c, 0, c + 1)] for c in range(6)]) == 575.0
    # The same six sites, released between steps (an empty round): six full pickup-to-putdown cycles
    released = []
    for c in range(6):
        released += [[(0, c, 0, c + 1)]] + ([[]] if c < 5 else [])
    assert simulated_us([(0, 0)], released) == 2700.0
    # A real array: development shot 0 has 521 atoms; BCv2 fills the target in 159 rounds
    panel = {"name": "dev0", "n_shots": 1}
    full = evaluate.P.make_panel("dev", 1)
    panel.update(shots=full["shots"], target=full["target"], noise_seeds=full["noise_seeds"])
    assert int(panel["shots"][0].sum()) == 521
    bc = evaluate.replay(panel, evaluate.emit(evaluate.BASELINE, panel))[0]
    assert bc["correct"] and bc["rounds"] == 159 and round(1e3 * bc["time_s"], 2) == 68.69
    cand = evaluate.replay(panel, evaluate.emit(evaluate.ROOT / "candidate.py", panel))[0]
    assert cand["valid"] and cand["correct"], cand["error"]
    return 1e3 * bc["time_s"], 1e3 * cand["time_s"]


if __name__ == "__main__":
    bc_ms, cand_ms = check()
    print("Cost model: 450 us for one step, 575 us for a six-site straight run, 2,700 us if released at every step")
    print(f"Development array 0: BCv2 {bc_ms:.2f} ms, candidate.py {cand_ms:.2f} ms, both fill the 22 x 22 target")
