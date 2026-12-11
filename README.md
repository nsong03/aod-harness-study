# Does a harness help a coding agent beat BCv2 at AOD atom rearrangement?

Course project, CSCI 4922/5922 extra credit. A coding agent is asked to make
[atommovr](https://github.com/bernienlab/atommovr) (commit `cca2553`), an
open-source simulator for rearranging atoms in optical-tweezer arrays with
acousto-optic deflectors (AODs), meaningfully better.

**Objective.** An algorithm that fills the centered 22 × 22 target of a 30 × 30
array, loaded at 60 %, at least **X %** faster in simulated time than the
repository's best algorithm for the task (BCv2, "Balance & Compact"), with every
shot still correct, no extra atom loss under noise, and planning time at most 2×
BCv2's. X = 30 % unless the pilot already clears it (`PREREG.md`).

**Comparison.** The same agent, model, budget (60 minutes), papers and development
check, with and without a harness (workflow and stop rules, notes on the
simulator's cost model, a cost-breakdown tool, an experiment log). Three
campaigns per arm, scored once by a frozen evaluator on sealed test shots.

**Why it is not easy.** On the development shots BCv2 takes 54.5 ms per shot, and
94 % of that is per-round pickup/putdown/accel/decel overhead (about 120 rounds).
Tuning BCv2's only parameter gains at most 3.5 % (`reference/bcv2_param_sweep.txt`),
and the repository's other algorithms are 5 to 6.5× slower (`reference/`).

- What is fixed in advance: `PREREG.md`
- How to run it, step by step: `RUNBOOK.md`
- What the report needs and where each number comes from: `report/REPORT_OUTLINE.md`

## Quick check (offline)

```
python -m venv .venv && .venv/bin/pip install -r requirements.txt   # Windows: run_setup.cmd
python refs/fetch_refs.py       # the 7 papers both arms read (not redistributed here)
python check_setup.py --tests   # environment, reference numbers, evaluator attack tests
python verify.py                # re-scores every saved move file and prints the campaign table
```

## Layout

| path | what |
|---|---|
| `vendor/atommovr-cca2553/` | pinned upstream snapshot (MIT licence), minus its 56 MB paper-data folder; used by the evaluator and copied into every workspace |
| `study_eval/` | problem definition (`contract.py`), test-shot generation (`panels.py`), replay and scoring (`scoring.py`) |
| `evaluator/` | frozen evaluator: `emit_moves.py` runs a candidate in its own process; `score_candidate.py` replays its moves on the pristine simulator; `MANIFEST.json` pins every file it depends on |
| `templates/common/` | what every workspace gets: `TASK.md`, `submission.py` (starts as BCv2), `devscore.py` |
| `templates/harness/` | what only the harness arm gets: `AGENTS.md`, `brain/` (workflow, status, domain notes, experiment log), `tools/devbench.py` |
| `prompts/` | the one-paragraph prompt for each arm |
| `refs/` | the reading packet both arms get: `fetch_refs.py` and its index (7 arXiv papers) |
| `campaigns/` | `new_campaign.py`, `run_agent.py`, `finalize_campaign.py`, `score_sealed.py`, `audit_transcript.py`, `make_sealed_seed.py`, `freeze_prereg.py`, `smoke_test.py` |
| `runs/<id>/` | one folder per campaign: prompt, agent event stream, record, audit, diff, git history bundle, archived final workspace, dev and sealed results |
| `reference/` | built-in algorithms scored on the development shots; BCv2 parameter sweep |
| `tests/` | attack tests: the evaluator must reject or neutralise cheating candidates |
| `verify.py`, `check_setup.py` | offline re-derivation of every saved number; environment and reproducibility check |
| `setup_windows.ps1`, `run_setup.cmd`, `smoke_test.cmd` | Windows setup and agent smoke test |

## How the evaluator resists gaming

The candidate's `get_moves` runs in a separate `python -I` process that imports
only the candidate's checkout and writes its moves as integers. A second
process, which never imports candidate code, replays them on the vendored,
hash-checked simulator. Returned configurations and success flags are ignored.
`tests/test_evaluator.py` shows that none of these score: zeroing pickup time in
the candidate's copy of the simulator, monkeypatching `move_atoms`, multi-site
jumps built by bypassing `Move`'s constructor, negative-index wraparound, float
coordinates, non-AOD rounds, a crashing submission, and claimed-but-unreached
targets. Sealed shots come from a secret seed committed by SHA-256 before the
study and published after it.

**Known gap (reported, not prevented):** the simulator does not limit how many
AOD tones run at once, model trap depth falling as tones are added, or model
heating while atoms are held in moving tweezers. A solution can be legal in the
simulator and doubtful in a lab. Results report maximum tones per axis and
atom-steps so a reader can judge.
