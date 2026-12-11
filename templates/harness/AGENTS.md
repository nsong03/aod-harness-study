# Start here

The task is in `TASK.md`. Before editing anything, read in this order:

1. `brain/README.md`: the workflow and stop rules for this project.
2. `brain/status.md`: the last known state (what is in `submission.py`, best result so far).
3. `brain/domain.md`: how the simulator charges time and loses atoms, measured on this checkout.
4. `brain/experiments.md`: every experiment tried so far and what it showed.

Use `python tools/devbench.py` (not just `devscore.py`) for development checks.
It runs the same scoring as `devscore.py`, adds a cost breakdown, checks for
simulator edits that the final scorer would ignore, and logs each run to
`brain/runs.jsonl`.
