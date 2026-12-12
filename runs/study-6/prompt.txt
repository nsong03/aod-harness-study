# Task: write an AOD rearrangement solver that beats BCv2, following an expert's design

## Background

Neutral-atom arrays are loaded stochastically: each optical tweezer in a 30 × 30 grid holds an atom with probability 0.6. Before a computation, a pair of crossed acousto-optic deflectors (AODs) must move atoms into a defect-free, centered 22 × 22 block (484 sites, rows and columns 4 to 25). A pair of AODs moves a full grid of tweezers at once, one tweezer at every crossing of an active row tone and an active column tone, so every atom sitting at a crossing moves whether you want it to or not. Moving atoms costs time, and atoms are lost while they wait and while they are picked up and put down, so the goal is the fastest rearrangement that still fills the target.

This folder contains a copy of atommovr (Bernien lab), an open-source rearrangement simulator with benchmarked algorithms. It was copied from upstream commit cca2553 into `vendor/atommovr-cca2553/`; this folder is not a Git repository. atommovr's newest single-species algorithm, BCv2 (Balance & Compact v2), is the baseline you must beat. The person supervising this session designed a strong solver for a closely related AOD move model, called net_fly. Its design is outlined below. No source code is provided: implement your own version for atommovr from the outline.

## Goal

Edit `candidate.py` so that `plan(occupancy, target)` returns moves that fill the target in less simulated time than BCv2. Right now it simply calls BCv2, so it ties (0% reduction), and a tie does not count. Aim for the largest reduction you can get while every check still passes.

The dev check passes when all of these hold:
- mean simulated rearrangement time is lower than BCv2's on the same arrays (any reduction counts);
- every array ends with all 484 target sites filled, using valid moves;
- mean fill under noise (0.5% pickup and 0.5% putdown failure, 15 s vacuum lifetime) is no lower than BCv2's minus 0.002;
- each array is planned within 10 s of wall-clock time, and the output is deterministic;
- `candidate.py` imports only the Python standard library, numpy, scipy and atommovr.

## Interface

`plan(occupancy, target)` receives two 30 × 30 lists of 0/1 ints and returns a list of rounds. A round is a list of `(from_row, from_col, to_row, to_col)` moves that the AODs perform at the same time; each move changes the row and the column by at most one site. Every round must pass atommovr's own AOD check: at most one tone command per source row and per source column, and every crossing of active tones moves whatever atom is there.

## Cost model, exactly as atommovr charges it

Every row tone and column tone has a command each round: off, hold, moving +, or moving −. A move whose row does not change puts its row tone on hold; likewise for columns. Per round, atommovr adds:
- 200 µs if any tone goes from off to on (pickup), and 12.5 µs if any tone starts moving or reverses (acceleration);
- 12.5 µs if any moving tone stops or reverses (deceleration), and 200 µs if any tone that was on goes off at the end of the round (putdown);
- 25 µs per 5 µm site for the longest move in the round.

These are charged once per round, not per atom or per tone, so everything that starts in the same round shares one pickup and everything that ends together shares one putdown. A tone that keeps moving the same way into the next round pays nothing extra. A tone that switches from moving to hold (or hold to moving) pays only the 12.5 µs deceleration (or acceleration), not a putdown and pickup. Example: one atom moved six sites in one straight run costs 575 µs; picked up and put down at every step it costs 2,700 µs. On the 10 development arrays BCv2 averages 57.8 ms over about 132 rounds, and about 94% of that is pickup, putdown, acceleration and deceleration rather than travel. The transition tables are at the top of `vendor/atommovr-cca2553/atommovr/utils/aod_timing.py`, and the per-round accounting is `AtomArray.move_atoms` in `atommovr/utils/AtomArray.py`. Read both before you design around them.

Collisions: if two atoms end a round on the same site, both are ejected (`_eject_dual_occupied_sites_inplace`), and atommovr also models tone-crossing collisions (`collision_eligibility_from_tones`). Spare atoms are scarce: 60% loading gives about 540 atoms for 484 target sites, so roughly 56 to spare on average (development array 0 has 521, only 37 to spare). Every lost atom eats into that margin and into the noise guard.

## The reference design: net_fly

net_fly fills a target block with rigid aperture moves, chosen greedily by net gain per unit cost. The key ideas:

1. **Move primitive.** A move is a contiguous window of sites, rows `r0` to `r0+M-1` and columns `c0` to `c0+N-1`, translated rigidly by `(dr, dc)`. Every site of the window gets a tweezer; occupied sites carry their atom and empty ones carry nothing. A two-axis move runs as an L-path, horizontal leg first, then vertical, with one pickup at the start and one drop at the end.

2. **Landing physics in net_fly's model.** Lift everything in the window, then land. An atom already at a landing site that is not itself being lifted is destroyed: both atoms are lost if a carried atom lands on it, and the resident alone is lost if an empty tweezer lands on it. A carried atom pushed off the grid is lost. Lifting before placing makes shifts within the window resolve correctly.

3. **Objective.** Pick the move with the highest `gain / cost`:
   - gain = target sites filled − target sites vacated − target sites swept clean under the landing window;
   - cost = C_LOAD + C_MOVE × (|dr| + |dc| + number of legs) + C_KILL × atoms lost, with defaults 10, 1 and 3.
   Moves with gain ≤ 0 are rejected. Lossy moves are accepted when they still pay for themselves.

4. **Candidate generation each step.**
   - **Shape ladder:** the largest all-empty rectangle inside the target, its repeated halvings, and its repeated doublings up to the target's bounding box. The doublings deliberately straddle filled sites so one wide sweep replaces several narrow ones. Eight small shapes are always added (1×1, 1×2, 2×1, 2×2, 1×4, 4×1, 1×8, 8×1).
   - **Destinations:** for each shape, every destination window is scored at once with summed-area tables (holes minus target atoms already inside), and the best `n_dst` are kept.
   - **Sources:** for each shape and destination pair, every source position is scored at once by cross-correlating the occupancy grid with the destination's hole pattern (direct shifted sums for sparse patterns, an FFT computed once per step otherwise). This gives atoms delivered and atoms collided for every offset in one pass.
   - **Pruning:** pairs are sorted by the admissible bound holes / minimum cost, so the search stops as soon as the bound falls below the best verified score. Only the best `top_k` offsets are verified exactly.
   - **Trimming:** each candidate is shrunk to the bounding box of the atoms it actually carries. Empty border tweezers deliver nothing and can only destroy.
   - **Repeat:** the best move is applied and the search repeats until the target is full. A nearest-donor 1×1 move is the fallback that guarantees progress.

5. **Why it works.** In net_fly's model the fixed per-move cost dominates the per-site cost, so moving many atoms per pickup wins. Exactly the same is true here, even more strongly.

## Mapping net_fly onto atommovr

net_fly was designed for a different simulator, so adapt its ideas rather than its physics. The differences that matter:

- **Windows are tone grids.** A contiguous window is one kind of row-tones × column-tones grid. atommovr also allows non-contiguous sets (any rows × any columns), which is more general than net_fly's apertures and may let one round carry several separated groups that share rows or columns.
- **One site per axis per round.** A translation by `(dr, dc)` becomes several consecutive rounds: an L of `|dc|` then `|dr|` rounds, or diagonal steps. Keep tones moving across those rounds so the pickup and putdown are paid once per run. An L-turn costs a deceleration plus an acceleration, not a putdown plus pickup.
- **Cost weights.** The fixed cost of a run here is about 425 µs (pickup + putdown + acceleration + deceleration), against 25 µs per site travelled, a 17:1 ratio where net_fly uses 10:1. And because charges are per round, not per move, several windows that start and stop in the same rounds cost almost the same as one. Plan in batches that share rounds.
- **No half-spacing fly-through.** atommovr has no off-lattice transit. At the end of every round each moving atom sits on a lattice site, and two atoms on one site are both ejected. A window's path must be clear at every intermediate site, except sites that its own atoms vacate in the same round: shifting a contiguous run into an adjacent hole is safe. This is the biggest change from net_fly, where windows slip past occupied sites.
- **Empty tweezers.** net_fly assumes an empty arriving tweezer destroys a resident atom. Check how atommovr actually treats empty crossings and residents (`move_atoms`, `_apply_moves`, `_eject_dual_occupied_sites_inplace`) rather than assuming.
- **Losses are expensive here.** net_fly happily trades atoms for fewer moves because atoms were plentiful in its setting. Here the spare margin is small, every array must end fully filled, and the noise guard compares fill with BCv2's. Price losses heavily or forbid them.
- **Geometry.** The target is the centered 22 × 22 block, and the reservoir is the 4-site-wide border ring around it (416 sites) on all four sides.

A sensible plan:
1. Run the dev check on the unchanged `candidate.py` to confirm the setup, and measure where BCv2's time goes: rounds, how many rounds pay pickup or putdown, and travel.
2. Write a fast local cost model that mirrors atommovr's per-round accounting, and check it against `score.py` on the development arrays before trusting it.
3. Build an atommovr-legal net_fly: window (and multi-group tone-grid) moves expanded into round sequences that keep tones moving, scored by target gain per microsecond, with collisions forbidden or heavily priced. Try both a pure net_fly-style greedy planner and a hybrid that uses it for the bulk fill and a simple, safe method for the last holes.
4. Iterate on the parameters that matter (shape ladder, how many windows share rounds, the loss price, the endgame) one at a time, rerunning the dev check after each change.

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

1. Change one thing at a time and rerun the dev check after each change. Keep `candidate.py` valid at all times; if a change breaks validity or makes things slower, revert it.
2. Do not tune to individual development arrays. The final score uses 50 different held-out arrays from the same distribution, so a real improvement has to be general.
3. Do not modify the scorer, the simulator or the array generator, and do not look for the held-out arrays.

At the end of each turn, report what you changed and why, the latest dev check JSON, and what you would try next.
