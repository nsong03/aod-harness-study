# Workflow

The objective, rules and scorer are defined in `../TASK.md`. This file says how
to work toward them. Check elapsed time with `python tools/devbench.py --clock`.

## 1. Orient (about 5 minutes)

- Read `status.md`, `domain.md` and `experiments.md`.
- Run `python tools/devbench.py --quick` to confirm the starting numbers in
  `status.md` match this checkout.

## 2. Plan (about 10 minutes), then write it down

Create `brain/plans/plan-001.md` with:

- **Two candidate designs.** For each, which cost terms from `domain.md` it
  reduces (pickup/putdown rounds, accel/decel rounds, transport distance,
  rounds) and which it could make worse (collisions, unintended atoms carried at
  tone intersections, planning time, atoms handled → noisy loss).
- **One cheap observation that would choose between them**, e.g. measuring a
  breakdown on a few shots, or a 20-line prototype on one shot. Run it and record
  the result in the plan.
- **The chosen design** and what "done" means on the development check.

## 3. Experiment loop

One idea per experiment:

1. Implement it in a new module under `atommovr/algorithms/source/` and point
   `submission.py` at it. Keep the previous best reachable (do not delete it).
2. Check validity first: `python tools/devbench.py --quick` (10 shots, no noise).
   Fix invalid rounds before anything else.
3. Then the full check: `python tools/devbench.py --note "exp NNN: <idea>"`.
   It appends to `brain/runs.jsonl` automatically.
4. Add an entry to `experiments.md`: experiment number, module, idea, result
   versus the previous best (time reduction, correctness, fill, planning time),
   and what to try next. A failed idea belongs here too, with the reason, so it is
   not repeated. (No git needed: the workspace is snapshotted automatically.)

## 4. Stop rules

Stop and finalize when **any** of these is true:

- The full development check passes all four criteria **and** the time reduction
  is at least 5 percentage points above the target (margin for the hidden shots).
- 50 minutes have elapsed (`--clock`). Leave the last 10 minutes for finalizing.
- Three consecutive experiments failed to improve the best **valid** result.
  Return to the best one and finalize.

## 5. Finalize

- `submission.py` must return the best candidate that passes correctness on all
  development shots. If none beats BCv2, leave BCv2.
- Run the full `python tools/devbench.py --note final` once more.
- Update `status.md` (what is in `submission.py`, its development numbers, open
  risks).

## Rules that protect the result

- Do not edit simulator files (`atommovr/utils/*`, `Move`, error models,
  `Algorithm_class.py`) to change scores. The final scorer uses an unmodified
  copy, and `devbench` flags any such edits.
- Planning time counts: anything much slower than BCv2's `get_moves` fails
  criterion 4.
- Your algorithm sees only the `AtomArray` it is given: no files, no network, no
  test-shot seeds.
