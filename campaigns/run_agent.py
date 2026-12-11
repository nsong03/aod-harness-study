"""Launch the coding agent on a campaign workspace with a hard wall-clock limit.

  python campaigns/run_agent.py --id B1 --tool codex  --model <model> [--effort medium] --dry-run
  python campaigns/run_agent.py --id B1 --tool codex  --model <model> [--effort medium]
  python campaigns/run_agent.py --id H1 --tool claude --model <model>

The agent runs headless (no human in the loop) in the campaign workspace, with
the campaign's prompt, and is stopped at prereg.json's campaign_minutes. Its
event stream is saved to runs/<id>/agent_stream.jsonl.

The default commands below were written for Codex CLI (`codex exec`) and Claude
Code (`claude -p`). CLIs change: check them with --dry-run and `codex exec --help`
or `claude --help` before the pilot. Override with --cmd if needed, using the
placeholders {prompt} {model} {effort} {workspace}, e.g.
  --cmd '["codex","exec","--json","-C","{workspace}","-m","{model}","{prompt}"]'
Use the SAME command for every campaign of the study.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from common import GIT_ID, PREREG, git, load_campaign, load_json, run_dir, save_json

SNAPSHOT_EVERY_S = 300


def snapshot(ws: Path, label: str) -> str | None:
    """Commit the workspace as the operator (the agent's sandbox may not write .git).
    Returns the new commit hash, or None if nothing changed or git failed."""
    try:
        if not git(ws, "status", "--porcelain", check=False):
            return None
        git(ws, "add", "-A")
        git(ws, *GIT_ID, "commit", "-q", "-m", label)
        return git(ws, "rev-parse", "--short", "HEAD")
    except Exception as e:  # noqa: BLE001  (never let a snapshot stop the run)
        print(f"\n  snapshot failed: {e}")
        return None

DEFAULT_CMDS = {
    # Codex CLI: non-interactive, writes confined to the workspace, network off by
    # default in this sandbox mode, JSONL event stream on stdout. approval_policy=never:
    # exec would otherwise auto-reject any approval request (a saved user setting can ask for them).
    "codex": ["{exe}", "exec", "--skip-git-repo-check", "--sandbox", "workspace-write", "--json",
              "-C", "{workspace}", "-m", "{model}", "-c", "model_reasoning_effort=\"{effort}\"",
              "-c", "approval_policy=\"never\"", "{prompt}"],
    # Claude Code: headless print mode, stream-json events, web tools disabled.
    # bypassPermissions lets it run commands unattended (it is not OS-sandboxed).
    "claude": ["{exe}", "-p", "{prompt}", "--model", "{model}", "--output-format", "stream-json", "--verbose",
               "--effort", "{effort}", "--permission-mode", "bypassPermissions",
               "--disallowedTools", "WebFetch", "WebSearch"],
}


def find_tool(name: str) -> str | None:
    """The CLI on PATH, or (Windows) npm's global folder, which is often not on PATH."""
    exe = shutil.which(name)
    if exe is None and os.name == "nt":
        cand = Path(os.environ.get("APPDATA", "")) / "npm" / f"{name}.cmd"
        if cand.exists():
            exe = str(cand)
    return exe


def agent_env() -> tuple[dict, dict]:
    """Environment for the agent: the study's Python first on PATH (so `python` has numpy and
    scipy), UTF-8 mode, and never the sealed seed. Identical for both arms."""
    env = {k: v for k, v in os.environ.items() if k != "SEALED_SEED"}
    py_dir = str(Path(sys.executable).parent)
    added = {"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PATH_prepended": py_dir}
    env.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    env["PATH"] = py_dir + os.pathsep + env.get("PATH", "")
    if sys.prefix != getattr(sys, "base_prefix", sys.prefix):  # running inside a venv
        env["VIRTUAL_ENV"] = sys.prefix
        added["VIRTUAL_ENV"] = sys.prefix
    return env, added


def kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            time.sleep(5)
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--id", required=True)
    ap.add_argument("--tool", required=True, choices=sorted(DEFAULT_CMDS))
    ap.add_argument("--model", required=True)
    ap.add_argument("--effort", default="medium", help="reasoning effort, passed to both CLIs (codex: model_reasoning_effort; claude: --effort)")
    ap.add_argument("--minutes", type=float, help="override prereg campaign_minutes (pilot only)")
    ap.add_argument("--cmd", help="JSON list overriding the command template")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    camp = load_campaign(a.id)
    rd = run_dir(a.id)
    ws = Path(camp["workspace"])
    if not ws.exists():
        print(f"workspace {ws} is missing")
        return 1
    if (rd / "run.json").exists():
        print(f"runs/{a.id}/run.json exists: this campaign was already launched. Do not relaunch;"
              " record any interruption in record.json (see RUNBOOK.md).")
        return 1
    pre = load_json(PREREG)
    minutes = a.minutes if a.minutes is not None else float(pre["campaign_minutes"])
    if a.minutes is not None and not camp.get("pilot"):
        print("--minutes may only change the budget of a pilot campaign")
        return 1
    prompt = (rd / "prompt.txt").read_text(encoding="utf-8").strip()

    exe = find_tool(a.tool)
    template = json.loads(a.cmd) if a.cmd else DEFAULT_CMDS[a.tool]
    subs = {"{exe}": exe or a.tool, "{prompt}": prompt, "{model}": a.model, "{effort}": a.effort,
            "{workspace}": str(ws)}
    cmd = []
    for part in template:
        for k, v in subs.items():
            part = part.replace(k, v)
        cmd.append(part)

    shown = [c if c != prompt else "<prompt.txt>" for c in cmd]
    print("command:", json.dumps(shown))
    print(f"cwd: {ws}\nlimit: {minutes:g} minutes")
    if a.dry_run:
        return 0
    if exe is None:
        print(f"'{a.tool}' not found on PATH")
        return 1

    start = dt.datetime.now(dt.timezone.utc)
    (ws / ".campaign_start").write_text(start.isoformat(), encoding="utf-8")
    run = {"tool": a.tool, "model": a.model, "effort": a.effort, "command": shown, "minutes_limit": minutes,
           "env_added": agent_env()[1], "env_removed": ["SEALED_SEED"],
           "started_utc": start.isoformat(timespec="seconds")}
    save_json(rd / "run.json", run)

    out = open(rd / "agent_stream.jsonl", "w", encoding="utf-8")
    err = open(rd / "agent_stderr.log", "w", encoding="utf-8")
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    env, _ = agent_env()
    proc = subprocess.Popen(cmd, cwd=str(ws), stdout=out, stderr=err, stdin=subprocess.DEVNULL, env=env, **kw)
    deadline = time.monotonic() + 60 * minutes
    t_start = time.monotonic()
    next_snap = t_start + SNAPSHOT_EVERY_S
    snaps = []
    timed_out = False
    try:
        while proc.poll() is None:
            if time.monotonic() >= next_snap:
                m = round((time.monotonic() - t_start) / 60)
                h = snapshot(ws, f"auto snapshot +{m} min")
                if h:
                    snaps.append({"minute": m, "commit": h})
                next_snap += SNAPSHOT_EVERY_S
            if time.monotonic() > deadline:
                timed_out = True
                print("\ntime limit reached: stopping the agent")
                kill_tree(proc)
                break
            time.sleep(5)
            left = (deadline - time.monotonic()) / 60
            print(f"\r  running... {minutes - left:5.1f} / {minutes:g} min", end="", flush=True)
    except KeyboardInterrupt:
        print("\ninterrupted by operator: stopping the agent (record this in record.json)")
        kill_tree(proc)
        run["operator_interrupt"] = True
    finally:
        out.close()
        err.close()
    h = snapshot(ws, "auto snapshot at stop")
    if h:
        snaps.append({"minute": round((time.monotonic() - t_start) / 60, 1), "commit": h, "final": True})
    run["snapshots"] = snaps
    end = dt.datetime.now(dt.timezone.utc)
    run.update({"ended_utc": end.isoformat(timespec="seconds"),
                "wall_minutes": round((end - start).total_seconds() / 60, 2),
                "exit_code": proc.poll(), "timed_out": timed_out})
    save_json(rd / "run.json", run)

    rec = load_json(rd / "record.json")
    rec.update({"tool": a.tool, "model": a.model, "reasoning_effort": a.effort,
                "started_utc": run["started_utc"], "ended_utc": run["ended_utc"],
                "wall_minutes": run["wall_minutes"],
                "stop_reason": "time limit" if timed_out else f"agent exited (code {proc.poll()})"})
    save_json(rd / "record.json", rec)
    print(f"\nfinished after {run['wall_minutes']} min ({rec['stop_reason']}). Next: finalize_campaign.py --id {a.id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
