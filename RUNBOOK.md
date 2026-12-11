# Runbook

Do these in order. Commands are for **PowerShell on Windows**; on macOS/Linux use
`source .venv/bin/activate` and forward slashes. Each step says how long it takes
and what "done" looks like.

---

## 0. Get the repository and its environment (15 minutes, once)

**Fresh machine:**

```powershell
cd $HOME\Documents
git clone https://github.com/nsong03/aod-harness-study.git
cd aod-harness-study
powershell -ExecutionPolicy Bypass -File .\setup_windows.ps1     # or double-click run_setup.cmd
```

**If you already have `Documents\aod-harness-study` from the earlier setup**, keep
its `.venv` and papers, and point it at GitHub instead (this replaces the tracked
files with the repository's and keeps everything git ignores):

```powershell
cd $HOME\Documents\aod-harness-study
Remove-Item aod-harness-study.zip -ErrorAction SilentlyContinue   # leftover from the first setup
git remote add origin https://github.com/nsong03/aod-harness-study.git
git fetch origin
git reset --hard origin/main
git branch -M main
git branch -u origin/main
```

You can also delete `Documents\aod-campaigns\smoke-0627d7`, left over from an early test.

`setup_windows.ps1` creates `.venv` (Python 3.11+), installs `requirements.txt`,
downloads the seven papers if missing (`refs/fetch_refs.py`), runs
`check_setup.py --tests`, and installs Codex CLI with npm if it is missing. It
writes everything to `setup_log.txt`.

**Done when** `setup_log.txt` contains `11 passed` and `All checks passed.`

---

## 1. Connect Codex (15 minutes, once)

Open PowerShell in the repo and activate the environment. Do this in every new
PowerShell window you use for the study:

```powershell
cd $HOME\Documents\aod-harness-study
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
```

**1a. The CLI.**

```powershell
codex --version
```

It should print `codex-cli 0.177.1` or newer. If PowerShell says it is not
recognized, install it with your Node's `npm.cmd`. On this PC Node lives on `Z:`,
and `Z:\npm.ps1` does not work, so call the `.cmd` directly:

```powershell
Z:\npm.cmd install -g @openai/codex
```

**1b. The account.** `codex login status` only says "Logged in using ChatGPT",
not which account. To be sure it is the one you want (for example your CU
account), sign in again:

```powershell
codex logout
codex login        # opens a browser: choose "Sign in with ChatGPT" and use that account
codex login status
```

**1c. Pick one model and one reasoning effort for the whole study.** Start Codex
interactively, type `/model` to see what your plan offers, choose one, then quit
with `/quit`:

```powershell
codex
```

Write down the exact model name (for example the string `/model` shows) and an
effort level (`low`, `medium`, `high`). You pass both on every `run_agent.py` call.
`medium` is a reasonable default.

**1d. Check your Codex settings file.** Anything in it applies to both arms:

```powershell
notepad $HOME\.codex\config.toml
```

- If it lists **MCP servers** (`[mcp_servers...]`), comment them out for the study.
  They would give the agent extra tools, such as web access.
- An approvals or reviewer setting is fine: `run_agent.py` overrides it with
  `approval_policy="never"`, because unattended `codex exec` rejects approval requests.
- Copy the file's non-secret contents into your report appendix. Do not edit it
  again until the study ends.
- Make sure `$HOME\.codex\AGENTS.md` does **not** exist. The earlier setup found none.

**1e. Smoke test (1 minute, one short request).**

```powershell
python campaigns\smoke_test.py --tool codex --model <MODEL> --effort <EFFORT>
```

**Done when** it prints `"result": "PASS"` with all three checks true:

| check | what it shows | if false |
|---|---|---|
| `files_written_and_readable` | the agent can write in a campaign folder and you can read it | rerun; if it persists, send me `smoke_test_result.json` |
| `agent_python_is_study_env` | the agent's `python` is this repo's `.venv` | you launched from a window without the activated `.venv` |
| `operator_can_snapshot_agent_files` | the launcher can git-snapshot what the agent wrote | check that `git` works in PowerShell |

What the earlier smoke test showed on this PC: Codex's Windows sandbox runs the
agent's commands under a separate sandbox account and makes `.git` read-only for
it. So agents cannot commit. `run_agent.py` snapshots each workspace into git
every 5 minutes and at the stop, the same way for both arms.

---

## 2. Pilot: one baseline campaign (about 75 minutes)

```powershell
python campaigns\new_campaign.py --id P0 --arm baseline --pilot
python campaigns\run_agent.py --id P0 --tool codex --model <MODEL> --effort <EFFORT> --dry-run
python campaigns\run_agent.py --id P0 --tool codex --model <MODEL> --effort <EFFORT>
```

- Read the dry-run command once. The same command is used for every campaign.
- In a second PowerShell window, watch the first few minutes:
  `Get-Content runs\P0\agent_stream.jsonl -Wait -Tail 20`. You should see
  `command_execution` items. If it is stuck on a login or error, stop it with
  Ctrl-C, delete `runs\P0` and its workspace folder in `Documents\aod-campaigns`,
  fix the problem, and start again as P0.
- The launcher stops the agent at 60 minutes. Do not type anything into the session.

Then:

```powershell
python campaigns\finalize_campaign.py --id P0
```

It archives the workspace, audits the transcript, scores the result on the dev
and calibration shots, and prints the pilot rule's value for X. Fill in
`runs\P0\record.json`: plan/subscription, quota notes, and any intervention.

---

## 3. Freeze the pre-registration (5 minutes)

```powershell
python campaigns\make_sealed_seed.py
```

It prints the secret seed **once**. Save it off this computer (password manager
or phone note). Then, using the X the pilot rule printed:

```powershell
python campaigns\freeze_prereg.py --x 0.30 --status "pilot P0: <its reduction>; rule kept X at 30%"
git add -A
git commit -m "freeze pre-registration"
git push
```

---

## 4. Main campaigns (6 × about 70 minutes)

In this order: **B1, H1, H2, B2, B3, H3** (`B` = baseline, `H` = harness). For each:

```powershell
python campaigns\new_campaign.py --id B1 --arm baseline        # H-ids: --arm harness
python campaigns\run_agent.py --id B1 --tool codex --model <MODEL> --effort <EFFORT>
python campaigns\finalize_campaign.py --id B1 --remove-workspace
# fill in runs\B1\record.json, then:
git add -A
git commit -m "campaign B1"
git push
```

- One campaign at a time. `--remove-workspace` deletes the workspace after
  archiving it in `runs\<id>\`, so later agents have nothing nearby to read.
- The seed must not be on disk, or in an environment variable, while an agent runs.
- If finalize prints an audit WARNING, read `runs\<id>\audit.json` and apply the
  exclusion rule in PREREG.md.
- Quota or tool failure mid-run: see "Exclusions and interruptions" in PREREG.md.

---

## 5. Sealed scoring (about 10 minutes per campaign), after the last campaign

Save the seed from step 3 as `evaluator\SEALED_SEED.txt` (this also publishes it), then:

```powershell
python campaigns\score_sealed.py --all --sealed-seed-file evaluator\SEALED_SEED.txt
python verify.py
git add -A
git commit -m "sealed results"
git push
```

`verify.py` checks the seed against the commitment, re-derives every saved number
from the saved moves, prints the campaign table, and writes `runs\summary.csv`.

---

## 6. Report and submission

`report/REPORT_OUTLINE.md` maps each rubric item to the files that supply its
numbers. Submit the repository link and the PDF report. A grader can check
everything offline:

```
python check_setup.py --tests
python verify.py
python evaluator/score_candidate.py --checkout <unzipped runs/B1/final_workspace.zip> --panel sealed --sealed-seed-file evaluator/SEALED_SEED.txt --out recheck
```

---

## Notes

- **Using Claude Code instead of Codex:** pass `--tool claude --model <MODEL>` to
  `smoke_test.py` and `run_agent.py`. Use one tool for the whole study.
- **What every agent gets, identical across arms:** this repo's Python first on
  PATH, UTF-8 mode (`PYTHONUTF8=1`), no sealed seed, no web tools, and a hard
  60-minute stop. `runs\<id>\run.json` records the exact command, environment
  additions and snapshot commits.
