# Tweezer Sort experiment record
> The chain from a prompt to a patch to an independent decision.
## What was fixed before the runs
Study start $start12. The same objective, starting function, development check, requested model and 20-minute session limit applied to all three sessions. One extra planning call supplied the same note to the assisted session. Sessions ran in the order 01-plain, 01-assisted, 02-plain, each in a fresh workspace and a fresh Codex session. The author specified the policy interface, scorer and budget and supplied no mid-run coaching.
## What the model saw
Each session's prompt held the objective, the starting implementation and the instructions. Its workspace held the starting files, the development check on 10 arrays and the reading packet. The assisted session also received the saved plan. The final panel and every other session's work stayed outside each workspace. Our authenticated $codex_version supplied $model at $effort reasoning effort, with the workspace-write sandbox and its shell, no web search, apps or plugins, and the user's own settings ignored. The recorded sessions did not run in Cursor. The same prompts can be used in Cursor.
## Read every prompt and response
[Open the prompt archive]($repo_url/tree/main/runs). Start at 00-plan. Open prompt.txt for the exact request, reply.txt for the agent's last message, call.json for elapsed time, status and reported usage, events.jsonl for every command the agent ran, workspace.diff for what it changed, and audit.json for paths it referenced outside its workspace. Each session directory also preserves the candidate.py that was scored. No follow-up prompts were issued. All sessions started from the same function. No final scores were fed back.
## What planning added
> $plan_note
The planning call took $plan_seconds seconds, shared by the assisted session. Its cost is separate from the session figures. $usage_note No student credentials are needed to rescore.
---
# What actually changed
## Starting policy
> def plan(occupancy, target): return the moves atommovr's BCv2 makes for this array
## Selected change
$selected_change Read the complete [selected source]($repo_url/blob/main/candidate.py) and compare it to [the original policy]($repo_url/blob/main/baseline.py). The harness copied the selected session's candidate.py unchanged. The application, evaluator, array generation and simulator stayed fixed through candidate selection.
## Why this particular candidate
The frozen rule took the earliest assisted candidate that passed development, then the earliest plain pass, then the starting policy. All three candidates were frozen at $frozen12 before the final panel ran. $selection_sentence $evidence
## Every implementation trial
| Run | Minutes | Dev change in time | Final change in time | Final arrays filled | Verdict |
| --- | ---: | ---: | ---: | ---: | --- |
$trial_rows
## What the repetitions establish
The plain agent met the final target $plain_passes times in two attempts. The assisted agent met it $assisted_passes times in one attempt. Arrays measure behavior; the three sessions are the units for comparing agents. With one assisted session and a fixed order, this says nothing general about planning. See [all scores and usage]($repo_url/blob/main/research/results.json).
---
# Reproduce or extend the study
## Score a saved result
From the repo root, run `python verify.py`. This checks the vendored simulator against its pinned hash, exercises a hand-checked example, and replays the starting policy and every session's development and final scores. To inspect one candidate independently run `python score.py runs/01-plain/candidate.py`. A failed target returns exit status 1 even when all checks ran as designed.
## Repeat one session
Make a new folder outside the published repository. Copy baseline.py as candidate.py, together with evaluate.py, score.py, app.py, study_eval/ and vendor/, and the chosen run's prompt.txt. Start a fresh Codex or Cursor Agent session, record the model, mode, date and a 20-minute limit, and paste the full prompt. Copy the resulting candidate.py back under a new name and score it from the original repo. For a matched repeat use identical settings. For a different model or tool, label the result as a new condition.
## Use Plan and Goal for a larger project
In Plan mode ask for two designs and one cheap observation that would choose between them. Edit and save the plan. In Agent, or /goal where available, supply the measurable outcome, constraints, time and stop rule. Ask for a diff, development evidence and what remains unverified. Keep final evaluation under your control.
## Reproduce the original runner
The optional `python research/trials.py --model MODEL --effort EFFORT` uses the authenticated Codex CLI and four new calls: one planning call and three 20-minute sessions. A ChatGPT plan with Codex access is required. All saved scoring works offline.
## A credible next claim
Add tone-count and trap-depth limits from real deflector hardware, and compare against a waveform recorded on an AOD driver. Before a new study, freeze fresh arrays and keep the evaluator outside the editable workspace. The public evidence here is available for inspection by anyone. Prior exposure removes its value as a blind test.
