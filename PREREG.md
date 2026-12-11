# Pre-registration

Written before any main campaign. The machine-readable copy is `prereg.json`;
`campaigns/freeze_prereg.py` sets the final time target, records the evaluator
manifest hash, and marks it frozen. The git commit that freezes it is cited in
the report. Nothing below changes after freezing.

## Questions

1. **Software.** Can a coding agent, working on `bernienlab/atommovr` at commit
   `cca2553`, produce a single-species rearrangement algorithm that is at least
   **X %** faster in simulated time than the repository's best existing algorithm
   for this task (BCv2, "Balance & Compact") without losing correctness, atoms or
   planning speed?
2. **Harness.** With the same model, tool, task, papers, development check and
   60-minute budget, does adding the harness change how often, and by how much,
   the agent meets that bar?

## Task (identical for both arms)

- 30 × 30 array, i.i.d. loading probability 0.6; target: centered 22 × 22 block (484 sites).
- Timing (atommovr paper, Fig. 2): AOD speed 0.2 m/s, spacing 5 µm, pickup and
  putdown 200 µs, accel and decel 12.5 µs.
- Noise for the loss guard: `UniformVacuumTweezerError`, 0.5 % pickup failure,
  0.5 % putdown failure, 15 s lifetime, 3 noise realizations per shot, the same
  noise seeds for candidate and BCv2.

## Success criteria (all four, on the sealed shots)

| # | criterion | definition |
|---|---|---|
| 1 | time | mean simulated time ≤ (1 − X) × BCv2's mean, same shots |
| 2 | correctness | every shot reaches the target in the noiseless replay (all moves valid) |
| 3 | loss | mean noisy target fill ≥ BCv2's − 0.002 |
| 4 | planning time | median `get_moves` wall-clock ≤ 2 × BCv2's median (BCv2 timed before and after the candidate, same machine and session) |

**X = 30 % by default.** Pilot rule: one baseline-arm pilot campaign (P0) runs
first and is scored on the calibration shots (never used again). If it passes
all four criteria, X is raised **once** to the next multiple of 10 % above the
pilot's reduction, so the main study is not one the baseline already solves.
Otherwise X stays at 30 %. Evidence that X = 30 % is not trivial: tuning BCv2's
only exposed parameter reaches at most +3.5 % with correct output
(`reference/bcv2_param_sweep.txt`).

## Test shots

| panel | shots | seed | who sees it |
|---|---|---|---|
| dev | 50 (30 × 30) | 1001 | the agent (in `devscore.py`) |
| calibration | 100 (30 × 30) | 2002 | pilot scoring only |
| sealed | 200 (30 × 30) | secret | final scoring; criteria 1–4 |
| sealed_gen | 100 (40 × 40, 29 × 29 target) | same secret | reported, not gated |

The sealed seed's SHA-256 commitment is in `prereg.json`. The seed is published
in `evaluator/SEALED_SEED.txt` after every campaign has been scored, so anyone
can regenerate the shots and check the commitment.

## Conditions

| | baseline | harness |
|---|---|---|
| model, tool, reasoning effort, CLI command | same | same |
| agent environment | repo Python first on PATH, UTF-8 mode, no sealed seed, approvals off (`codex exec` would auto-reject them), Codex `workspace-write` sandbox | same |
| starting commit, `TASK.md`, `devscore.py`, `submission.py` | same | same |
| reading packet `refs/packet/` (7 papers) | same | same |
| budget | 60 min wall clock, headless, no web | same |
| prompt | "Complete the task described in TASK.md …" | same + "Start by reading AGENTS.md and follow the workflow it points to." |
| added | nothing | `AGENTS.md`/`CLAUDE.md`, `brain/` (workflow and stop rules, status, domain notes on the simulator's cost model, experiment log, plans), `tools/devbench.py` (cost breakdown, integrity check, run log, clock) |

Rule for the harness: it may **organize** information already in the repository
or the papers (including measurements of the repository's own simulator), but it
adds no outside facts. The harness files, including the domain notes, were drafted
with AI assistance (Claude) from measurements of the repository's simulator and
reviewed by the study author. They are part of the intervention and are disclosed.

## Procedure

- Order: P0 (pilot), then B1, H1, H2, B2, B3, H3. Each campaign gets a fresh copy of the
  workspace in a neutrally named folder, a fresh session, and no human input.
- The candidate is whatever `submission.py` returns at the end of the session. The
  agent's sandbox cannot write `.git`, so the launcher snapshots the workspace into git
  every 5 minutes and at the stop (identical for both arms). The final snapshot is
  archived, then scored once on the dev shots (for the dev-versus-sealed comparison)
  and once on the sealed shots.
- Sealed scoring happens after all six main campaigns are finalized, with the seed
  supplied only at that point.

## Analysis

- Unit of comparison: the campaign (n = 3 per arm). Shots measure algorithm behavior.
- Primary: number of campaigns per arm that meet all four criteria on the sealed shots.
- Secondary: sealed time reduction per campaign (with paired bootstrap 95 % CI over
  shots), dev-versus-sealed gap, the 40 × 40 generalization panel, wall time, tokens,
  number of experiments.
- With n = 3 per arm no significance test is claimed. Every campaign is reported,
  including failures.

## Exclusions and interruptions

- A campaign whose transcript shows reads of the study repository, another campaign,
  or the sealed seed is reported but excluded from the arm comparison. It may be rerun
  once under a new id, and both are reported.
- If the tool fails before the agent changes anything (login, quota, network), the
  campaign is discarded, reported, and restarted under a new id. If it fails after
  changes, it is finalized as is and counts.
- Any human input during a session is recorded in `record.json` and reported.
