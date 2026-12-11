# How this simulator charges time and loses atoms

Everything below is read from, or measured on, this checkout's simulator with
the task's parameters. It describes the cost model, not a solution. Code:
`atommovr/utils/AtomArray.py` (`move_atoms`, `evaluate_moves`),
`atommovr/utils/aod_timing.py` (transition tables at the top of the file),
`atommovr/utils/move_utils.py` (`get_AOD_cmds_from_move_list`).

## Representation

- A move set is a list of **rounds**. A round is a list of `Move(from_row, from_col, to_row, to_col)`,
  each a step of at most one site per axis (diagonals allowed).
- A round must be expressible as AOD tone commands: one command per **source
  row** (vertical: off / hold / +1 / −1) and one per **source column**
  (horizontal: off / hold / +1 / −1). Conflicting commands for the same source
  row or column make the round invalid.
- **Every intersection** of an active row tone and an active column tone is a
  tweezer. If your list leaves some intersections out, the simulator adds them,
  and any atom sitting there is moved too (measured below).
- `Move(r, c, r, c)` is a **hold**: the tweezer stays on and stationary.

## Time per round (charged once per round, not per atom)

| charge | amount | triggered when (per `aod_timing.py`) |
|---|---|---|
| pickup | 200 µs | any tone turns on this round (off → hold or off → move) |
| accel | 12.5 µs | any tone starts moving or changes direction (off/hold → move, +1 ↔ −1) |
| transport | 25 µs per site (35.4 µs diagonal) | the longest step in the round |
| decel | 12.5 µs | any moving tone stops or changes direction next round (move → hold/off, +1 ↔ −1) |
| putdown | 200 µs | any tone turns off after this round (hold → off, move → off) |

"Next round" means the next element of the move set. An **empty round** counts as
all tones off. The triggers are per axis. `_detect_pickup_and_accel_masks` and
`_detect_decel_and_putdown_masks` in `aod_timing.py` combine the two axes.

## Measured examples (this simulator, task parameters)

| pattern | time | pickup / putdown / accel / decel rounds |
|---|---|---|
| 1 atom, 1 step | 450.0 µs | 1 / 1 / 1 / 1 |
| 1 atom, 6 steps straight, same tone keeps moving | 575.0 µs | 1 / 1 / 1 / 1 |
| 1 atom, 6 steps alternating right/down | 700.0 µs | 1 / 1 / 6 / 6 |
| 1 atom, 3 right then 3 down | 600.0 µs | 1 / 1 / 2 / 2 |
| 2 atoms in different rows, one round each | 900.0 µs | 2 / 2 / 2 / 2 |
| the same 2 atoms in one round | 450.0 µs | 1 / 1 / 1 / 1 |
| 1 atom: step, **hold** one round, step | 500.0 µs | 1 / 1 / 2 / 2 |
| 1 atom: step, **empty round**, step | 900.0 µs | 2 / 2 / 2 / 2 |
| same row, A needs 1 step and B needs 3; A's column tone **off** after its step | 712.5 µs | 1 / 2 / 1 / 2 |
| same row, A needs 1 step and B needs 3; A's column tone **held** after its step | 512.5 µs | 1 / 1 / 1 / 2 |

## Losses

- Deterministic (also with no noise): two tones converging on or crossing the same
  line, and an atom arriving at an occupied site. **Both atoms are lost** in each case.
  Measured: (0,0)→(0,1) with an atom already at (0,1) leaves the array empty; tones
  (0,0)→(0,1) and (0,1)→(0,0) crossing lose both atoms.
- Unintended carries: moves (0,0)→(1,0) and (2,1)→(3,1) also carry atoms at
  (0,1) and (2,0) to (1,1) and (3,0).
- Noise model (criterion 3): each atom picked up fails with 0.5 % (stays behind),
  each atom put down is lost with 0.5 %, and every atom has a 15 s vacuum lifetime
  over the total move time. So noisy fill depends on how many atoms are handled
  as well as on total time.

## BCv2 on the development shots (starting point)

Mean 54.5 ms per shot, 124 rounds, about 120 rounds with pickup and 121 with
putdown, 2,185 atom-steps. Only 3.4 ms of the 54.5 ms is transport. The rest is
per-round overhead. Median planning time is about 0.13 s on the reference machine
(measure your own with devbench). Mean noisy fill 0.944.

## Where the papers in `refs/packet/` fit

- `2508.02670` atommovr itself: the simulator, BCv2, lower bounds and noise.
- `2210.10364` Tetris: row-by-row parallel sorting, then column compression, many AOD tones at once.
- `2209.08038` PSCA: independent sort and compress per row/column with multiple tweezers.
- `2212.03047` Parallel compression algorithm.
- `2511.16303` ATLAS: batches of parallel moves planned on a lossless virtual array, replayed under loss.
- `2403.12021` 6100-atom array (Supplementary: Tetris rearrangement per quadrant).
- `2608.12021` 1024-qubit register: parallel moves along rows and columns, repeated sequences.

None of these papers uses this simulator's cost model, so their step counts are
not this task's time.
