# Tweezer Sort experiment record
> Seven prompts, seven patches and one independent rescore.
## What was fixed before the runs
The evaluator, the simulator, the array generator and both panels of arrays were committed in 7566c4f at 01:58 UTC on 12 December 2026, an hour before the first session started. The pass rule and the timing are written out in brain/objective.md and fixed in study_eval/contract.py: 10 practice arrays from seed 1001, and 50 held-out arrays from a second seed. Eight identical copies of the repository were made, and copies 1 to 7 hosted studies 1 to 7 (copy 8 was not used). In every copy the held-out panel was deleted from contract.py, so score.py there answers "The final panel is not available in this workspace", and the protocol note no longer named the held-out seed. The sessions ran between 02:58 and 03:38 UTC, in pairs (studies 1 and 2, 4 and 5, 6 and 7) with study 3 in between.
## What the model saw
Every session used gpt-5.6-luna at high reasoning effort in the Codex desktop app (agent version 0.174.0-alpha.17) with the app's default sandbox, which can read the whole computer but write only to the session's own copy and temporary folders. A session received one prompt, its copy of the repository with the vendored atommovr source, and the practice scorer `python score.py candidate.py --dev`. All copies used one shared Python environment. Studies 3, 6 and 7 received their prompt as an attached text file, the form the app gives a long paste, and opened it first. In all seven logs the prompt text matches its file in prompts/ apart from whitespace and the backslashes that pasting added. Nobody wrote to a session after its prompt. I checked every command in the seven logs: apart from the shared Python interpreter, none touched a path outside the session's own copy, none referred to the held-out panel, and none fetched anything from the web.
## Read every prompt and response
The three prompts are in [prompts/](https://github.com/nsong03/aod-harness-study/tree/main/prompts). Each session's shared chat: [Study 1](https://chatgpt.com/s/cx_6b1cbcf01c948191a9c50d859265ae93) · [Study 2](https://chatgpt.com/s/cx_6b1cbd0425f88191b78bda3620fcf098) · [Study 3](https://chatgpt.com/s/cx_6b1cbd0f829881919e383cfa91441a43) · [Study 4](https://chatgpt.com/s/cx_6b1cbd19bfd081919f7e2ebd2ba6b3bd) · [Study 5](https://chatgpt.com/s/cx_6b1cbd252f6481919b01da3ae2ee2602) · [Study 6](https://chatgpt.com/s/cx_6b1cbe769f948191b9382192adf8ba0f) · [Study 7](https://chatgpt.com/s/cx_6b1cbe8005408191a10adc4944898c34). The shared pages of studies 5 to 7 were captured while those sessions were still running and stop after the first lines, so the complete record is the Codex app's own session log, converted to text by research/codex_logs.py: [Study 1](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-1/session.md) · [Study 2](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-2/session.md) · [Study 3](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-3/session.md) · [Study 4](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-4/session.md) · [Study 5](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-5/session.md) · [Study 6](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-6/session.md) · [Study 7](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-7/session.md). Each runs/study-N/ folder also keeps the candidate.py the session left behind, which is the file that was scored.
## How the results were checked
research/rescore.py runs every saved candidate.py and unchanged BCv2 through the frozen evaluator on both panels, replays each move list on the vendored atommovr, and records the official pass rule along with per-array time, rounds, the four overhead counts, travel, noisy fill and planning time. It uses this repository's own evaluator and vendored atommovr, which matches its pinned hash, rather than anything in the session copies. Its practice results match the score each session reported at the end of its log to the last digit, and every solver gives identical moves when it plans the same array twice. In the copies themselves, the evaluator files kept the size and timestamp they had before the first session started. research/landscape.py then swept the two settings the sessions used, 24 combinations in all, as analysis after the fact; it was never used to choose a session's solver.
---
# Every session
| Study | Prompt | Minutes | Tool calls | Output tokens | What Codex changed |
| --- | --- | ---: | ---: | ---: | --- |
| 1 | Detailed | 6.5 | 20 | 6,916 | Batch fractions 0.525, 0.525 |
| 2 | Detailed | 8.5 | 25 | 7,052 | Batch fractions 0.4, 0.4 |
| 3 | Detailed | 3.0 | 15 | 3,955 | Compressor over the whole schedule |
| 4 | Short | 5.3 | 22 | 4,604 | Batch fractions 0.5, 0.6 |
| 5 | Short | 17.2 | 44 | 10,764 | Batch fractions 0.3, 0.4, plus compressor |
| 6 | Expert | 13.0 | 34 | 10,967 | Batch fractions 0.5, 0.6 (same as study 4) |
| 7 | Expert | 14.8 | 53 | 15,440 | Own round merger, at most five merges |
- **Study 1 (detailed).** Traced how atommovr charges each round, then swept both batch fractions together. C = 0.5 missed the practice fill check by 0.00014, so it settled on 0.525.
- **Study 2 (detailed).** Found that the first fraction did most of the work and chose 0.4 for both. A wider sweep slowed down at very small batches, so it stopped there.
- **Study 3 (detailed).** After reading the timing code it applied atommovr's conservative compressor, which BCv2 uses only on its first phase, to the whole schedule, and stopped after three minutes without tuning anything else.
- **Study 4 (short).** Lowered both fractions to 0.5, missed the practice fill check by 0.00014, and raised the second fraction to 0.6.
- **Study 5 (short).** Swept the fractions (9.01% at 0.4), then compressed BCv2's whole schedule (15.18% at 0.4), then tuned the two fractions separately with compression on and kept 0.3 and 0.4 (15.87%). At 17 minutes it was the longest session.
- **Study 6 (expert).** Read the net_fly outline, measured BCv2's rounds and reached study 4's setting by the same route. It ended by naming a net_fly-style solver as the next step instead of writing one.
- **Study 7 (expert).** Tried atommovr's ParallelHungarian, which was too slow to finish the scorer, then wrote a pass that merges two adjacent BCv2 rounds when one AOD frame gives the same occupancy. Merging every eligible pair missed the practice fill check, so it raised a cap one merge at a time and kept five, the last cap that passed (3.32%).
## Held-out results
| Study | Practice | Held-out | Mean (ms) | Saving, 95% CI (ms) | Faster / slower / tied | Fill change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BCv2 | 0.00% | 0.00% | 55.23 | - | - | 0.9399 |
| 1 | 7.66% | 2.26% | 53.98 | 1.25 (0.31 to 2.19) | 31 / 19 / 0 | +0.0023 |
| 2 | 9.01% | 4.26% | 52.88 | 2.35 (1.36 to 3.35) | 33 / 17 / 0 | +0.0027 |
| 3 | 7.67% | 8.09% | 50.76 | 4.47 (4.08 to 4.85) | 50 / 0 / 0 | +0.0019 |
| 4 | 8.57% | 2.98% | 53.59 | 1.64 (0.81 to 2.48) | 38 / 12 / 0 | +0.0031 |
| 5 | 15.87% | 13.01% | 48.05 | 7.18 (6.30 to 8.07) | 50 / 0 / 0 | +0.0034 |
| 6 | 8.57% | 2.98% | 53.59 | 1.64 (0.81 to 2.48) | 38 / 12 / 0 | +0.0031 |
| 7 | 3.32% | 3.28% | 53.42 | 1.81 (1.63 to 1.99) | 48 / 0 / 2 | +0.0013 |
Practice and held-out are reductions in mean simulated time against BCv2 on the same arrays. The saving is BCv2's time minus the solver's, averaged over the 50 held-out arrays, with a 95% interval from the paired differences. Fill change is the mean difference in noisy fill against BCv2's 0.9399. All seven pass the frozen rule on the held-out arrays: every array filled, mean time below BCv2, fill no lower than BCv2's minus 0.002, and planning well inside 10 s (at most 0.24 s per array for the selected solver).
## Practice against held-out
| | 10 practice arrays | 50 held-out arrays |
| --- | ---: | ---: |
| Study 1 | 7.66% | 2.26% |
| Study 2 | 9.01% | 4.26% |
| Study 3 | 7.67% | 8.09% |
| Study 4 | 8.57% | 2.98% |
| Study 5 | 15.87% | 13.01% |
| Study 6 | 8.57% | 2.98% |
| Study 7 | 3.32% | 3.28% |
# Where the time went
| Solver | Rounds | Pickup | Putdown | Start | Stop | Travel (ms) | Total (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BCv2 | 126.2 | 122.4 | 121.8 | 124.5 | 108.0 | 3.49 | 55.23 |
| Study 1 | 124.3 | 119.4 | 119.1 | 121.2 | 105.8 | 3.43 | 53.98 |
| Study 2 | 122.1 | 116.6 | 117.2 | 118.5 | 101.9 | 3.36 | 52.88 |
| Study 4 | 123.6 | 118.4 | 118.5 | 120.3 | 104.2 | 3.41 | 53.59 |
| Study 7 | 122.3 | 118.3 | 117.8 | 120.5 | 103.2 | 3.39 | 53.42 |
| Study 3 | 116.6 | 112.6 | 111.6 | 114.8 | 99.4 | 3.25 | 50.76 |
| Study 5 | 111.7 | 105.4 | 106.8 | 107.8 | 92.7 | 3.10 | 48.05 |
Each column after Rounds counts the rounds in which atommovr charged that cost, averaged over the held-out arrays: pickup and putdown at 200 µs, start and stop at 12.5 µs. Travel is 25 µs per site of the longest move in each round. The total is exactly 0.2 ms × (pickups + putdowns) + 0.0125 ms × (starts + stops) + travel. Every solver saves time the same way: it cuts pickup and putdown rounds. Travel barely changes, from 3.49 ms for BCv2 to 3.10 ms for study 5, and the fixed share stays near 94%. No solver changes what a round can do; each reaches the filled target in fewer of them.
---
## How far each lever goes
| Batch fractions | BCv2 schedule: practice | Held-out | Compressed: practice | Held-out |
| --- | ---: | ---: | ---: | ---: |
| 0.1, 0.1 | 2.66% | -0.71% (fails) | 10.68% | 8.47% |
| 0.2, 0.2 | 7.50% | 2.95% | 13.63% | 12.12% |
| 0.2, 0.3 | 6.97% | 3.25% | 13.53% | 12.02% |
| 0.3, 0.3 | 6.90% | 4.44% | 14.70% | 12.82% |
| 0.3, 0.4 | 9.18% | 5.04% | 15.87% | 13.01% [5] |
| 0.4, 0.4 | 9.01% | 4.26% [2] | 15.18% | 11.83% |
| 0.5, 0.5 | 8.56% (fails) | 3.77% | 14.98% | 10.85% |
| 0.5, 0.6 | 8.57% | 2.98% [4, 6] | 15.50% | 9.94% |
| 0.525, 0.525 | 7.66% | 2.26% [1] | 14.11% | 9.50% |
| 0.6, 0.6 | 6.22% | 2.20% | 12.72% | 9.52% |
| 0.7, 0.7 | 5.80% | 2.14% | 11.94% | 9.79% |
| 0.8, 0.8 (default) | 0.00% (fails) | 0.00% (fails) | 7.67% | 8.09% [3] |
Reductions against BCv2 for each pair of batch fractions (first phase, second phase), with BCv2's own schedule and with the compressor run over the whole schedule. "Fails" marks a setting that misses the pass rule on that panel; numbers in brackets are the studies that chose that setting. The left half shows why batch tuning looked better than it was: every setting from 0.2 to 0.7 scored 5.8–9.2% on the practice arrays and 2.1–5.0% on the held-out arrays, including settings no session chose. The right half shows the compressor adding a steady gain on top. Compression with the default fractions is the only setting whose held-out gain is larger than its practice gain. On top of compression, lowering the fractions to 0.3 and 0.4 adds 8.2 points on practice but only 4.9 on held-out arrays, so the batch part of study 5's gain shrank like every other batch change.
## What the practice arrays got right and wrong
Ranked by practice score, the six distinct solvers come out as studies 5, 2, 4, 3, 1, 7. Ranked on the held-out arrays they come out as 5, 3, 2, 7, 4, 1. The practice panel picked the right winner, but it put study 3 in place 4 of 6 when it is in place 2 on held-out arrays, because a structural change with a small, steady effect looks no better on 10 arrays than a noisy parameter change that happened to suit them. Two lessons follow for anyone running this kind of study: report the spread of a change across arrays, not just its mean, and keep enough held-out arrays to tell a steady 4 ms saving from a lucky one.
---
# Selection and reproduction
## The selected solver
candidate.py is study 5's file, copied unchanged. The rule is the largest practice reduction among solvers that pass on the practice arrays. I set that rule after the held-out arrays had been scored, so the choice is not blind; it happens to pick the solver that is also best on held-out arrays, and a practice-only rule set beforehand would have picked the same one. On the 50 held-out arrays it averages 48.05 ms against BCv2's 55.23 ms, a 13.01% reduction. The paired saving is 7.18 ms (95% interval 6.30 to 8.07 ms), and it is faster on 50 of 50 arrays. It uses 111.7 rounds on average instead of 126.2. Its noisy fill is 0.9433 against 0.9399 (paired difference +0.0034, interval 0.0010 to 0.0059), slightly better, as expected when atoms are picked up and put down fewer times. Planning takes a median of 0.16 s per array.
## What the repetitions establish
All seven sessions met the target, so on this task Codex reliably finds a few percent by tuning, and three times out of seven it found the compressor or wrote something like it. None of them produced a new algorithm, including both sessions that were given a detailed outline of one. Arrays are the units for measuring a solver; sessions are the units for comparing prompts, and there are only two or three per prompt. Held-out gains by prompt were 2.3, 4.3, 8.1% (detailed), 3.0, 13.0% (short) and 3.0, 3.3% (expert). The spread inside an arm is wide, from 2.3 to 8.1 points for the detailed prompt and from 3.0 to 13.0 for the short one, so these data cannot say that a longer or more expert prompt helps. The two expert sessions used the most output tokens and, after study 5, the most time, and both landed among the four smallest gains.
## Reproduce or extend the study
From the repository root, `python verify.py` checks the vendored simulator against its pinned hash, runs the worked example, rescores BCv2 and all seven saved solvers on both panels, and fails if any official result differs from research/sessions.json; it takes several minutes. `python research/rescore.py` and `python research/landscape.py` rebuild the two result files from scratch, and `python docs/build_docs.py` rebuilds both documents from them. To repeat a session, copy the repository, delete the final panel from study_eval/contract.py, paste one of the prompts into a fresh Codex or Cursor Agent session, and score the resulting candidate.py from the original repository with `python score.py path/to/candidate.py`. Record the model, mode and date, and label a different model or tool as a new condition.
## A credible next claim
The interesting question this study leaves open is whether an agent can write the block-moving planner the expert prompt described, not whether it can tune BCv2. A fair test would give it a longer budget, ask for that planner by name, and require that the practice score come from a structural change rather than from batch settings, which these results show are easy to overfit. Before that, add tone-count and trap-depth limits from real deflector hardware, and draw fresh held-out arrays, since the ones used here are now published.
~ [Repository](https://github.com/nsong03/aod-harness-study)   |   [Rescore](https://github.com/nsong03/aod-harness-study/blob/main/research/sessions.json)   |   [Sweep](https://github.com/nsong03/aod-harness-study/blob/main/research/landscape.json)   |   [Session metadata](https://github.com/nsong03/aod-harness-study/blob/main/research/codex_sessions.json)
