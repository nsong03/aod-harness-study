Model: gpt-5.6-luna (Codex desktop app)
Reasoning effort: high

Fixed before the first session (commit 7566c4f): the objective and pass rule (brain/objective.md, study_eval/contract.py), the starting implementation (baseline.py, which calls BCv2), the evaluator, the 10 practice arrays (seed 1001) and the 50 held-out arrays.

Eight identical copies of the repository were made; copies 1 to 7 hosted studies 1 to 7. In each copy the held-out panel was deleted from study_eval/contract.py, so score.py there scores only the practice arrays, and this note no longer named the held-out seed. All copies used one shared Python environment.

Each session was a fresh Codex desktop session in its copy, with the app's default sandbox (read the computer, write only to the copy and temporary folders). It received one prompt from prompts/ and no follow-up: detailed for studies 1 to 3, short for 4 and 5, expert outline for 6 and 7. No time limit was set; each session stopped on its own. Sessions ran in pairs (1 and 2, 4 and 5, 6 and 7) with study 3 in between, on 12 December 2026 between 02:58 and 03:38 UTC.

After the sessions, each copy's final candidate.py was copied unchanged to runs/study-N/ and rescored with this repository's own evaluator on both panels (research/rescore.py). The sweep in research/landscape.py was run afterwards as analysis only. The selection rule (brain/selection.md) was set after the held-out scores were known.

After the study, two more checks were added as analysis (neither changed any session's solver or the selection): research/fresh_check.py scores all seven solvers on 50 fresh arrays from seed 90210, chosen after both study panels were scored, and research/attack_demo.py shows that a session could have regenerated the held-out arrays from the main repository (its sandbox could read the whole computer) and that a solver memorizing them passes the evaluator.

Anyone reproducing this published study can see the held-out arrays and needs fresh ones for a new study.
