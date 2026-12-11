# Report outline (≤ 8 pages)

Each section lists the rubric item it serves and the files that supply its numbers.

## 1. Before and after, in one picture (½ page)

One shot from the sealed panel: BCv2's move count and time versus the best
candidate's, with the time split into pickup/putdown/accel/decel/transport.
Source: `runs/<best>/eval_sealed/result.json` (per-shot records) and the archived moves.

## 2. Objective and baseline (rubric: 15)

- The problem: AOD rearrangement, tone-grid constraint, why per-round overhead dominates
  (BCv2: 94 % of 54.5 ms is overhead on the dev shots).
- Objective and the four criteria with X (PREREG.md, `prereg.json`, freeze commit hash).
- Why it is non-trivial: `reference/bcv2_param_sweep.txt`; built-ins in `reference/`.
- Baseline evidence: pilot P0 (`runs/P0/`) and the three baseline campaigns.
- Model-capability context: the model and effort level used, and its public coding
  benchmarks (cite them), plus what the pilot showed it could do.

## 3. The harness (contribution)

What it adds and why: workflow with stop rules, domain notes, cost-breakdown tool,
experiment log. State the "organize, don't add facts" rule. Say who wrote the harness
files: drafted with AI assistance from measurements of the simulator, reviewed by you.
Show the exact prompt difference (`prompts/`).

## 4. Evaluation design (rubric: 30)

- Two comparisons: candidate versus BCv2 (software), harness versus baseline (method).
- Fairness: same model, effort, CLI command, starting commit, task text, papers,
  development check, 60-minute limit, no web, headless, neutral folder names, one
  campaign at a time, workspace removed after archiving.
- Independent check: separate-process emission, pristine replay, manifest hashes,
  sealed seed commitment, single sealed scoring per campaign, deferred until all runs end.
- Attack tests (`tests/test_evaluator.py`) and what each prevents.
- Repetition: 3 campaigns per arm, run order, unit of analysis, exclusion rules.

## 5. Execution and evidence (rubric: 25)

- Table from `python verify.py` (`runs/summary.csv`): per campaign: dev and sealed
  reduction with CI, the four checks, 40 × 40 result, wall minutes, tokens, flags.
- Failures and timeouts, with their causes (`runs/<id>/git_log.txt`, `brain/` logs,
  `agent_stream.jsonl`).
- Human assistance: none during sessions (or as recorded in `record.json`); all
  assistance in building the study (including AI assistance) listed here.
- Resource use: wall time, tokens or requests, quota notes; state what the tool did not report.

## 6. Results and interpretation (rubric: 15)

- Software: did any candidate meet the bar? By how much, with what CI, and does it
  hold at 40 × 40?
- Harness: pass counts per arm, sealed reductions, dev-versus-sealed gap. With
  n = 3 per arm, say what the evidence supports and what it does not.
- One decision of yours that affected the outcome (e.g., X, the guards, the domain notes).
- Model capability: how results compare with what the model's benchmarks suggest.

## 7. Limitations, and one failure the harness does not prevent

- Simulator-legal but lab-doubtful solutions: no limit on simultaneous tones, no
  trap-depth dilution with tone count, no heating during long AOD holds. Report max
  tones per axis and atom-steps for each candidate.
- Transcript audit is heuristic: it finds paths and URLs in logs, not every possible read.
- Proxy metric: simulated time with the paper's parameters, not lab time.
- Small n; single model; single task size; the domain notes could be read as leading
  the harness arm.
- Agents could not commit (Codex's Windows sandbox makes `.git` read-only), so history
  comes from the launcher's 5-minute snapshots, not from the agent's own commits.

## 8. Reproducing (rubric: 15)

`check_setup.py`, `verify.py`, rescoring one archived candidate with
`evaluator/score_candidate.py`, and rerunning one campaign with the runbook.
