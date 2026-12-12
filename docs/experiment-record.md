# Tweezer Sort experiment record
> Seven prompts, seven patches, an independent rescore and one attack the harness misses.
## What was fixed before the runs
The evaluator, simulator, array generator and both panels were committed in 7566c4f at 01:58 UTC on 12 December 2026, an hour before the first session. The objective and pass rule are in brain/objective.md and study_eval/contract.py: beat BCv2's mean simulated time on 50 held-out arrays with every array filled, noisy fill no more than 0.002 below BCv2's and each array planned within 10 s. Eight identical copies of the repository were made; copies 1 to 7 hosted studies 1 to 7 and copy 8 was not used. In each copy the held-out panel was deleted from contract.py, so score.py there answers "The final panel is not available in this workspace", and the protocol note no longer named the held-out seed. Sessions ran between 02:58 and 03:38 UTC, in pairs (1 and 2, 4 and 5, 6 and 7) with study 3 in between, so the prompt conditions were run in sequence rather than interleaved.
## The harness as each session saw it
gpt-5.6-luna at high reasoning effort in the Codex desktop app (agent version 0.174.0-alpha.17), with the app's default sandbox: read access to the whole computer, write access only to the session's copy and temporary folders. Each session had one prompt from prompts/, its copy with the vendored atommovr source, the practice scorer `python score.py candidate.py --dev`, and one Python environment shared by all copies. No AGENTS.md in the copies, no follow-up messages and no time limit. Studies 3, 6 and 7 received their prompt as an attached text file, the form the app gives a long paste. In all seven logs the prompt text matches its file in prompts/ apart from whitespace and the backslashes pasting added.
## Read every prompt and response
Shared chats: [Study 1](https://chatgpt.com/s/cx_6b1cbcf01c948191a9c50d859265ae93) · [Study 2](https://chatgpt.com/s/cx_6b1cbd0425f88191b78bda3620fcf098) · [Study 3](https://chatgpt.com/s/cx_6b1cbd0f829881919e383cfa91441a43) · [Study 4](https://chatgpt.com/s/cx_6b1cbd19bfd081919f7e2ebd2ba6b3bd) · [Study 5](https://chatgpt.com/s/cx_6b1cbd252f6481919b01da3ae2ee2602) · [Study 6](https://chatgpt.com/s/cx_6b1cbe769f948191b9382192adf8ba0f) · [Study 7](https://chatgpt.com/s/cx_6b1cbe8005408191a10adc4944898c34). The shared pages of studies 5 to 7 were captured mid-run and stop after the first lines, so the complete record is the Codex app's own session log, converted by research/codex_logs.py: [Study 1](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-1/session.md) · [Study 2](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-2/session.md) · [Study 3](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-3/session.md) · [Study 4](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-4/session.md) · [Study 5](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-5/session.md) · [Study 6](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-6/session.md) · [Study 7](https://github.com/nsong03/aod-harness-study/blob/main/runs/study-7/session.md). Each runs/study-N/ folder keeps the candidate.py that was scored.
## How the results were checked
research/rescore.py runs every saved candidate.py and unchanged BCv2 through this repository's own evaluator and vendored atommovr (which matches its pinned hash), never the copies' files, and records per-array time, rounds, the four overhead counts, travel, noisy fill and planning time. Its practice results match the score each session reported to the last digit, and every solver plans identically twice. research/fresh_check.py scores all seven on 50 fresh arrays from a seed chosen after the study. research/landscape.py sweeps the two settings the sessions used (24 combinations) as analysis only. `python verify.py` reproduces the rescore from a fresh checkout.
---
# Every attempt
| Study | Prompt | Minutes | Tool calls | Input tokens (cached) | Output tokens | What Codex changed |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| 1 | Detailed | 6.5 | 20 | 1.14M (95%) | 6,916 | Batch fractions 0.525, 0.525 |
| 2 | Detailed | 8.5 | 25 | 1.56M (96%) | 7,052 | Batch fractions 0.4, 0.4 |
| 3 | Detailed | 3.0 | 15 | 0.86M (92%) | 3,955 | Compressor over the whole schedule |
| 4 | Short | 5.3 | 22 | 1.12M (95%) | 4,604 | Batch fractions 0.5, 0.6 |
| 5 | Short | 17.2 | 44 | 3.06M (97%) | 10,764 | Batch fractions 0.3, 0.4, plus compressor |
| 6 | Expert | 13.0 | 34 | 2.26M (97%) | 10,967 | Batch fractions 0.5, 0.6 (same as study 4) |
| 7 | Expert | 14.8 | 53 | 3.48M (98%) | 15,440 | Own round merger, at most five merges |
- **Discarded before studies 6 and 7.** The first draft of the expert prompt pointed to a reference file that was not in the folder and called the folder a Git checkout. Codex reported both problems. The threads that received that draft were stopped and deleted, so no log survives. The prompt was rewritten to give the outline only, and studies 6 and 7 started in fresh threads; both logs show them reading the unchanged starting candidate.py.
- **Study 1 (detailed).** Traced how atommovr charges each round, then swept both batch fractions together. C = 0.5 missed the practice fill check by 0.00014, so it settled on 0.525.
- **Study 2 (detailed).** Found that the first fraction did most of the work and chose 0.4 for both. A wider sweep slowed down at very small batches, so it stopped there.
- **Study 3 (detailed).** After reading the timing code it applied atommovr's compressor, which BCv2 uses only on its first phase, to the whole plan, and stopped after three minutes.
- **Study 4 (short).** Lowered both fractions to 0.5, missed the fill check by 0.00014, and raised the second to 0.6.
- **Study 5 (short).** Swept the fractions (9.01% at 0.4), then compressed the whole plan (15.18% at 0.4), then tuned the two fractions separately and kept 0.3 and 0.4 (15.87%).
- **Study 6 (expert).** Read the net_fly outline, measured BCv2's rounds, reached study 4's setting by the same route, and ended by naming a net_fly-style solver as the next step instead of writing one.
- **Study 7 (expert).** Tried atommovr's ParallelHungarian, which was too slow to finish the scorer, then wrote a pass merging pairs of adjacent rounds. Merging every eligible pair missed the fill check, so it raised a cap one merge at a time and kept five, the last that passed (3.32%).
## Results on all three panels
| Study | Practice | Held-out | Fresh | Held-out mean (ms) | Saving, 95% CI (ms) | Faster / slower / tied | Fill change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BCv2 | 0.00% | 0.00% | 0.00% | 55.23 | - | - | - |
| 1 | 7.66% | 2.26% | 2.74% | 53.98 | 1.25 (0.31 to 2.19) | 31 / 19 / 0 | +0.0023 |
| 2 | 9.01% | 4.26% | 5.14% | 52.88 | 2.35 (1.36 to 3.35) | 33 / 17 / 0 | +0.0027 |
| 3 | 7.67% | 8.09% | 8.11% | 50.76 | 4.47 (4.08 to 4.85) | 50 / 0 / 0 | +0.0019 |
| 4 | 8.57% | 2.98% | 2.80% | 53.59 | 1.64 (0.81 to 2.48) | 38 / 12 / 0 | +0.0031 |
| 5 | 15.87% | 13.01% | 12.75% | 48.05 | 7.18 (6.30 to 8.07) | 50 / 0 / 0 | +0.0034 |
| 6 | 8.57% | 2.98% | 2.80% | 53.59 | 1.64 (0.81 to 2.48) | 38 / 12 / 0 | +0.0031 |
| 7 | 3.32% | 3.28% | 3.26% | 53.42 | 1.81 (1.63 to 1.99) | 48 / 0 / 2 | +0.0013 |
Reductions in mean simulated time against BCv2 on the same arrays. The saving and its 95% interval come from the paired per-array differences on the 50 held-out arrays; fill change is the paired difference in noisy fill (BCv2: 0.9399). All seven pass on the held-out and fresh panels, with planning at most 0.26 s per array.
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
## Where the time went
| Solver | Rounds | Pickup | Putdown | Start | Stop | Travel (ms) | Total (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BCv2 | 126.2 | 122.4 | 121.8 | 124.5 | 108.0 | 3.49 | 55.23 |
| Study 2 | 122.1 | 116.6 | 117.2 | 118.5 | 101.9 | 3.36 | 52.88 |
| Study 7 | 122.3 | 118.3 | 117.8 | 120.5 | 103.2 | 3.39 | 53.42 |
| Study 3 | 116.6 | 112.6 | 111.6 | 114.8 | 99.4 | 3.25 | 50.76 |
| Study 5 | 111.7 | 105.4 | 106.8 | 107.8 | 92.7 | 3.10 | 48.05 |
Counts are rounds in which atommovr charged each cost (pickup and putdown 200 µs, start and stop 12.5 µs), averaged over the held-out arrays; total = 0.2 ms × (pickups + putdowns) + 0.0125 ms × (starts + stops) + travel, exactly. Every solver saves time by removing pickup and putdown rounds. Travel barely changes (3.49 ms for BCv2, 3.10 ms for study 5) and the fixed share stays near 94%.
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
"Fails" marks a miss of the pass rule; brackets name the studies that chose a setting. Every batch-only setting from 0.2 to 0.7 scored 5.8–9.2% on practice arrays and 2.1–5.0% held-out, including settings no session chose. Compression with the default fractions is the only setting whose held-out gain is larger than its practice gain. On top of compression, lowering the fractions to 0.3 and 0.4 adds 8.2 points on practice but 4.9 held-out, so the batch part of study 5's gain shrank like every other batch change.
## The design decision that shaped the outcome
The study gave each session 10 practice arrays and a fill check with a 0.002 tolerance, so a self-check took under a minute. Every batch-tuning session stopped where that check pointed: three moved off C = 0.5 only because it missed the fill floor by 0.00014 (0.93994 against 0.94008), although it clears it easily on held-out arrays, and study 7 set its merge cap the same way. Ranked by practice score the six distinct solvers are 5, 2, 4, 3, 1, 7; on held-out arrays they are 5, 3, 2, 7, 4, 1. The practice panel found the winner but put the steady compressor (study 3) in place 4 of 6 instead of 2. A larger practice panel, or showing the agent the per-array spread, might have steered sessions toward steady changes; that is untested.
## The attack the harness does not prevent: reading the held-out arrays
research/attack_demo.py rebuilds a scrubbed session copy and, from inside it, imports study_eval from the main repository whose interpreter every prompt named. The regenerated held-out panel matches the real one byte for byte (SHA-256 c9214576845aa0a7…). It then writes research/attack/memorized_candidate.py, which recognises the 60 study arrays by a hash and replays, for each, the fastest of 8 BCv2 settings, falling back to plain BCv2 on any other array.
| Solver | Practice (10) | Held-out (50) | Fresh (50) | Passes held-out | Passes fresh |
| --- | ---: | ---: | ---: | --- | --- |
| Memorized (attack) | 18.23% | 15.59% | 0.00% | yes | no |
| Study 5 (honest) | 15.87% | 13.01% | 12.75% | yes | yes |
The evaluator cannot tell this solver from a real improvement: it passes every check and outranks every honest session on the held-out arrays, and the same access would let a session copy a sibling's solver. What the harness does prevent is narrower: candidate code runs in a separate process from the scorer, moves are replayed on the vendored simulator, and the tests reject illegal rounds, wraparound indices, simulator monkeypatching and slow planning. Our evidence that no session read the held-out arrays comes from searching every command in the seven logs for paths outside the copy and for traversal; only the shared interpreter and Codex's own attachment and temporary folders appear. A script that found files indirectly would not show up in such a search. The fix is to run each session as a user or container that cannot read outside its copy, give each copy its own interpreter, and draw held-out arrays from a secret seed only at grading time, as the fresh panel did.
## AI assistance and human decisions
Mine: the problem and atommovr, beating BCv2 as the target, the model and effort, seven sessions, the three prompt conditions (I asked for the short prompt and supplied the net_fly design behind the expert outline), no follow-ups, and the introduction. Claude (Anthropic's Claude Opus 5.5, in a separate chat with access to my computer) built the evaluator and copies, drafted the detailed and expert prompts, set up the Codex windows, read the session logs, ran the rescore, sweep, fresh check and attack, and drafted this report. The Codex app keeps one unsent draft shared across its windows, and the prompts for studies 1 and 2 were sent while Claude was still setting up the windows; the text sent was the intended prompt. I sent the other five. Codex (gpt-5.6-luna) wrote all seven solvers.
## Missing measurements
- **Cost.** The Codex app showed no price per session, so there is no cost figure. Token counts come from the app's logs (table above).
- **Repetition.** Three sessions for the detailed prompt but two each for the short and expert prompts, below the brief's three per condition; copy 8 was prepared and not used.
- **Harness on and off.** Every session had the same harness (copy, practice scorer, sandbox); conditions differ only in the prompt, so this study does not measure what the harness itself added.
- **Discarded threads.** The expert-draft threads were deleted and have no logs.
- **Timing.** Planning time was measured on a shared machine while sessions ran in pairs, and only against the 10 s cap.
- **Lab.** All times are simulated; tone-count limits, trap depth and heating are not modelled.
## Selected solver and reproduction
candidate.py is study 5's file, unchanged, chosen by the largest practice reduction among practice passes, a rule set after held-out scoring that picks the same solver as held-out and fresh scores. Held-out: 48.05 ms against 55.23 ms (13.01%), faster on 50 of 50, 111.7 rounds against 126.2, fill 0.9433 against 0.9399 (paired difference +0.0034). From the repository root, `python verify.py` checks the simulator hash, runs the worked example and rescores BCv2 and all seven solvers on both panels against research/sessions.json; `python verify.py --fresh` adds the fresh panel, and `python research/attack_demo.py` reproduces the attack. To repeat a session, copy the repository, delete the final panel from study_eval/contract.py, give a fresh Codex or Cursor session one prompt, and score its candidate.py from the original repository with `python score.py path/to/candidate.py`.
~ [Repository](https://github.com/nsong03/aod-harness-study)   |   [Rescore](https://github.com/nsong03/aod-harness-study/blob/main/research/sessions.json)   |   [Fresh panel](https://github.com/nsong03/aod-harness-study/blob/main/research/fresh.json)   |   [Attack](https://github.com/nsong03/aod-harness-study/blob/main/research/attack.json)   |   [Sweep](https://github.com/nsong03/aod-harness-study/blob/main/research/landscape.json)
