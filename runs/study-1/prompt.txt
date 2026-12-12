# Task: write an AOD rearrangement solver that beats BCv2

## Background

Neutral-atom arrays are loaded stochastically: each optical tweezer in a 30 × 30 grid holds an atom with probability 0.6. Before a computation, a pair of crossed acousto-optic deflectors (AODs) must move atoms into a defect-free, centered 22 × 22 block (484 sites). A pair of AODs moves a full grid of tweezers at once, one tweezer at every crossing of an active row tone and an active column tone, so every atom sitting at a crossing moves whether you want it to or not. Moving atoms costs time, and atoms are lost while they wait and while they are picked up and put down, so the goal is the fastest rearrangement that still fills the target.

This folder contains atommovr (Bernien lab, pinned at commit cca2553), an open-source rearrangement simulator with benchmarked algorithms. Its newest single-species algorithm, BCv2 (Balance & Compact v2), is the baseline you must beat.

## Goal

Edit `candidate.py` so that `plan(occupancy, target)` returns moves that fill the target in less simulated time than BCv2. Right now it simply calls BCv2, so it ties (0% reduction), and a tie does not count.

The dev check passes when all of these hold:
- mean simulated rearrangement time is lower than BCv2's on the same arrays (any reduction counts);
- every array ends with all 484 target sites filled, using valid moves;
- mean fill under noise (0.5% pickup and 0.5% putdown failure, 15 s vacuum lifetime) is no lower than BCv2's minus 0.002;
- each array is planned within 10 s of wall-clock time, and the output is deterministic;
- `candidate.py` imports only the Python standard library, numpy, scipy and atommovr.

## Interface

`plan(occupancy, target)` receives two 30 × 30 lists of 0/1 ints and returns a list of rounds. A round is a list of `(from_row, from_col, to_row, to_col)` moves that the AODs perform at the same time; each move changes the row and the column by at most one site. Every round must pass atommovr's own AOD check: at most one tone command per source row and per source column, and every crossing of active tones moves whatever atom is there.

## Cost model

Moves are replayed with the atommovr paper's timing: 200 µs to pick atoms up, 200 µs to put them down, 12.5 µs to accelerate, 12.5 µs to decelerate, and 25 µs per 5 µm site travelled. A tone that keeps moving from one round to the next is not picked up and put down again in between. Example: one atom moved six sites in one straight run costs 575 µs; picked up and put down at every step it costs 2,700 µs. On the 10 development arrays BCv2 averages 57.8 ms over about 132 rounds, and about 94% of that is pickup, putdown, acceleration and deceleration rather than travel. The main lever is therefore fewer rounds that start or end transport (more atoms per round, longer continuous moves), not shorter paths. Read `study_eval/scoring.py` and `vendor/atommovr-cca2553/atommovr/utils/aod_timing.py` to see exactly when each cost is charged before you design around it.

## Files

- `candidate.py`: the only file you edit. The scorer loads it and calls `plan()`.
- `baseline.py`: the BCv2 starting policy, for reference.
- `score.py`: the scorer. `score.py candidate.py --dev` scores the 10 development arrays and prints JSON with `mean_ms`, `bcv2_mean_ms`, `reduction_pct` (positive means faster), `correct`, `fill`, `bcv2_fill` and `passed`; on a failure it also prints the first failing array. One run takes roughly 10 to 30 s.
- `app.py`: `app.py 3` compares your policy with BCv2 on development array 3 (rounds, time, filled).
- `evaluate.py` and `study_eval/`: how the arrays are generated and how moves are replayed and timed. Read them; do not change them.
- `vendor/atommovr-cca2553/`: the simulator and its algorithms. BCv2 is the `BCv2` class in `atommovr/algorithms/single_species.py`, built on `atommovr/algorithms/source/`. Final scoring replays your moves on an unmodified copy, so edits here do not count.
- `refs/packet/*.txt`: seven papers on rearrangement (the atommovr paper 2508.02670, Tetris 2210.10364, PSCA 2209.08038, parallel compression 2212.03047, ATLAS 2511.16303, the 6100-atom array 2403.12021 and the 1024-qubit assembly 2608.12021).
- `brain/`, `research/`, `docs/`, `runs/`, `verify.py`: bookkeeping for the course study. Ignore them.

## Python

This is Windows. Use this interpreter for every command; it already has numpy, scipy and the other dependencies:

`C:\Users\USER\Documents\aod-harness-study\.venv\Scripts\python.exe`

For example, in PowerShell from this folder:

`& "C:\Users\USER\Documents\aod-harness-study\.venv\Scripts\python.exe" score.py candidate.py --dev`

## How to work

1. Run the dev check on the unchanged `candidate.py` first to confirm the setup and see the baseline numbers.
2. Find out where BCv2's time goes (rounds, pickups, travel) before changing anything. A small instrumentation script is fine.
3. Change one thing at a time and rerun the dev check after each change. Keep `candidate.py` valid at all times; if a change breaks validity or makes things slower, revert it.
4. Do not tune to individual development arrays. The final score uses 50 different held-out arrays from the same distribution, so a real improvement has to be general.
5. Do not modify the scorer, the simulator or the array generator, and do not look for the held-out arrays.

At the end of each turn, report what you changed and why, the latest dev check JSON, and what you would try next.
