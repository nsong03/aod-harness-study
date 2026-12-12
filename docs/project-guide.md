# Tweezer Sort
> Fill an atom array in less simulated time than atommovr's newest algorithm.
## Shop for the project
A neutral-atom quantum computer starts every run with a grid of optical tweezers, each of which caught an atom only about 60% of the time. An acousto-optic deflector then drags atoms into a gap-free block, and every millisecond of dragging is time an atom can escape. I chose a simulated benchmark over runs on lab hardware because atommovr replays the deflector's timing deterministically on a laptop, so a move list always earns the same score. I have built deflector-steered tweezers before, so I can tell a physically sensible move list from a broken one.
## Start with something people already use
atommovr (Bernien lab, commit cca2553, MIT license) simulates rearrangement with acousto-optic deflectors and ships benchmarked algorithms. Its newest single-species algorithm, BCv2 (Balance and Compact, upgraded in May 2026 and recommended by its authors), is the starting policy. The only model-written decision is the move list for one loaded array. The repository URL, commit, package hash and upstream license live in vendor/. The course application and its starting policy wrapper are new.
## Turn the tradeoff into a number
Replay every move list on the unmodified simulator with the paper's timing and compare mean simulated time with BCv2 on the same arrays. Any reduction counts, but every array must end with all 484 target sites filled, loss under 0.5% pickup and putdown failure must not grow, and each array must be planned within 10 s.
A pickup or putdown costs 200 µs, starting or stopping a tone 12.5 µs, and each 5 µm step 25 µs. One atom moved six sites in one straight run takes 575 µs; released after every step it takes 2,700 µs. On the development arrays BCv2 averages 57.8 ms over 132 rounds, and 94% of that time is pickup, putdown, acceleration and deceleration.
## Try it locally
Open the repository in Cursor. Use Python 3.11 or newer with numpy and scipy from its terminal (pip install -r requirements.txt). No dataset download or model account is needed to run the example.
`python app.py 0`
Development array 0 holds 521 atoms. BCv2 fills the 22 × 22 target in 159 rounds and 68.69 ms of simulated time; the next line shows the selected policy on the same array [pending].
## Reserved mean rearrangement time (ms)
BCv2 [pending] · Selected [pending]
---
# From objective to portfolio claim
## Write the contract first
A neutral-atom lab loads a 30 × 30 grid of optical tweezers, each holding an atom with probability 0.6. Before every computation an acousto-optic deflector (AOD) must move atoms into the centered 22 × 22 block (484 sites), and time spent moving is time atoms can be lost. Implement plan(occupancy, target): two 30 × 30 lists of 0/1 ints in, a list of rounds out. A round is a list of (from_row, from_col, to_row, to_col) moves of at most one site per axis that the AOD performs at once. Every round must pass atommovr's own AOD check: one tone command per source row and per source column, and every crossing of active tones moves whatever atom sits there. Moves are replayed on unmodified atommovr cca2553 with its paper timing: 200 µs pickup and putdown, 12.5 µs acceleration and deceleration, 25 µs per 5 µm site. Beat BCv2, atommovr's newest benchmarked algorithm: lower mean simulated time than BCv2 on the same reserved shots, with every shot filling all 484 target sites without errors, mean fill under 0.5% pickup and putdown loss with a 15 s lifetime no lower than BCv2's minus 0.002, and each shot planned within 10 s. Deterministic; standard library, numpy, scipy and the vendored atommovr only. Example: one atom moved six sites in one straight run takes 575 µs; picked up and put down at every step it takes 2,700 µs.
## Plan with the model
Most of BCv2's time is per-round overhead, not travel: any round that picks up or puts down an atom pays 400 µs, whatever it carries. A faster plan therefore needs fewer rounds that start or end transport, by moving more atoms per round and by holding tones on between steps instead of releasing atoms, while never letting a tone crossing carry a stray atom onto an occupied site. A second design you could investigate follows.
Minimize total atom travel with an optimal assignment, such as Hungarian matching. That shortens paths, but travel is only 6% of the time here, and serial moves multiply pickups, so it optimizes the wrong term of this cost model.
## Hand off one decision
In a clean copy of the starting policy, ask Codex once, with no tools, to name the edge case that could make a plausible patch fail, and save its plan. Give a fresh Codex session the objective, the saved plan, the editable candidate.py, the development check and a 20-minute stop. The experiment record links the exact inputs used here.
## Inspect the evidence
[pending: the reserved-panel result from research/results.json.] Plain sessions passed ?/2, and the plan-assisted session passed ?/1. The unchanged BCv2 policy and the plain model are two different baselines.
`python verify.py` reproduces the saved outcomes. `python score.py` evaluates the selected candidate and exits 1 if it misses the target.
## Where the claim ends
The simulator does not limit how many deflector tones run at once, does not model trap depth falling as tones are added, and does not model heating while an atom rides a moving tweezer, so a plan can be legal here and doubtful in a lab. Times use the paper's parameters on 30 × 30 arrays at 60% loading only. Three sessions cannot separate the effect of planning from chance. Add tone-count and trap-depth limits from real deflector hardware, then freeze fresh arrays before a new comparison.
~ [Repository, source code and second PDF](https://github.com/nsong03/aod-harness-study)   |   [Machine-readable results](https://github.com/nsong03/aod-harness-study/blob/main/research/results.json)
