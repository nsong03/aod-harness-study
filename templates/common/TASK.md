# Task: faster atom rearrangement in atommovr

This directory is a checkout of **atommovr** (upstream commit `cca2553`), an
open-source simulator for rearranging atoms in optical-tweezer arrays with
acousto-optic deflectors (AODs). Start with `README.md` and `tutorial.ipynb`
if you need background.

## Goal

Write a single-species rearrangement algorithm that fills the centered
**22 × 22 target** of a **30 × 30 array** loaded stochastically at **60 %**
in **less simulated time** than the repository's existing
`BCv2` ("Balance & Compact") algorithm.

Your algorithm is scored on hidden test shots drawn from the same distribution
as the development shots. It succeeds only if **all four** hold:

1. **Time:** mean simulated rearrangement time ≤ **{TIME_FACTOR_PCT} %** of BCv2's
   (a reduction of at least **{X_PCT} %**).
2. **Correctness:** with no errors in the simulation, **every** shot ends with all
   484 target sites filled. Extra atoms outside the target are fine. No ejection.
3. **Loss:** mean target fill under the noise model is at least BCv2's minus
   **{FILL_TOL}** (both scored with the same noise seeds).
4. **Planning time:** median wall-clock time of `get_moves` is at most
   **{PLAN_RATIO} ×** BCv2's, measured on the same machine in the same session.

## Scoring rules

- **Entry point.** `submission.py` must define `get_algorithm()`, returning an
  object with `get_moves(atom_array)` that returns `(config, move_set, success_flag)`
  as described in `atommovr/algorithms/Algorithm_class.py`. It currently returns BCv2.
  You may add new modules anywhere in this repository and import them from
  `submission.py`. Available libraries: Python standard library, numpy, scipy.
- **Only the moves count.** The scorer runs your `get_moves` in a separate process,
  then replays the returned `move_set` on an **unmodified copy of atommovr at
  commit cca2553**. The returned `config` and `success_flag` are ignored. Edits
  to simulator files in this checkout (timing, error models, `Move`, `AtomArray`, …)
  do not change the score.
- **Valid moves.** Each round of `move_set` must be accepted by the unmodified
  simulator: one-site steps, every index inside the array, and representable as
  AOD row/column tone commands (`atommovr/utils/move_utils.py`,
  `AtomArray.move_atoms`). A shot with an invalid round, an exception, or a crash
  counts as failed.
- **Parameters** (same as the atommovr paper's Fig. 2): AOD speed 0.2 m/s, site
  spacing 5 µm, pickup and putdown 200 µs each, acceleration and deceleration
  12.5 µs each. Noise model for criterion 3: `UniformVacuumTweezerError` with
  0.5 % pickup failure, 0.5 % putdown failure, 15 s vacuum lifetime.
  How these are charged is defined by the simulator code (`atommovr/utils/AtomArray.py`,
  `atommovr/utils/aod_timing.py`).
- Your algorithm receives one `AtomArray` per shot (`atom_array.matrix`,
  `atom_array.target`). It must not read files, use the network, or depend on
  anything other than that input.

## Development check

```
python devscore.py            # 50 development shots (seed 1001), all four criteria
python devscore.py --shots 10 --no-noise   # quicker
```

The hidden shots use different seeds. The development check runs on this
checkout's own simulator. The final score uses the unmodified simulator.

## Resources

- Papers on atom rearrangement are in `refs/` (PDF and extracted text).
- No web access.
- **Time budget: {MINUTES} minutes of wall-clock time**, starting when you receive
  this task. The session will be stopped at the limit.

## Finishing

Whatever `submission.py` returns when the session ends is scored. You do not
need to use git: the workspace is snapshotted automatically every 5 minutes and
at the end (git in this workspace may be read-only for you). You may stop once
the development check passes all four criteria. Using the rest of the budget to
add margin is also allowed.
