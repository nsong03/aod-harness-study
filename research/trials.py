"""Collect one planning call and three time-boxed Codex sessions.

  python research/trials.py --model MODEL --effort EFFORT          # the study (4 calls)
  python research/trials.py --smoke [--model MODEL]                # 2-minute setup check, records nothing

Sessions run in fresh workspaces outside this repository and are stopped at the time
limit. Records go to runs/NN-condition/: prompt.txt, reply.txt (the agent's last
message), call.json (time, status, usage), events.jsonl (every Codex event),
workspace.diff, audit.json and candidate.py. Never overwrites a run. Score afterwards
with research/select.py and research/final.py, after reviewing the returned code.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
SESSIONS = ("01-plain", "01-assisted", "02-plain")
PLAN_LIMIT_S = 100
DISABLED = ("apps", "multi_agent", "plugins", "browser_use", "browser_use_external",
            "computer_use", "image_generation")
PLAN_INSTRUCTION = ("\nPlan only. In at most 130 words identify the user constraint, one design hypothesis, "
                    "an edge case and a stopping check. No code. No tools. No questions.")


def find_codex() -> str:
    exe = shutil.which("codex")
    if exe is None and os.name == "nt":
        cand = Path(os.environ.get("APPDATA", "")) / "npm" / "codex.cmd"
        exe = str(cand) if cand.exists() else None
    if exe is None:
        raise SystemExit("codex not found: install it with npm install -g @openai/codex")
    return exe


def agent_env() -> dict:
    """The study's Python first on PATH (numpy, scipy), UTF-8 mode on every OS and locale."""
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    if sys.prefix != getattr(sys, "base_prefix", sys.prefix):
        env["VIRTUAL_ENV"] = sys.prefix
    return env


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


def git(cwd: Path, *args) -> str:
    out = subprocess.run(["git", "-C", str(cwd), "-c", "user.name=study", "-c", "user.email=study@localhost",
                          "-c", "commit.gpgsign=false", *args],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    return out.stdout


def codex_cmd(exe: str, model: str | None, effort: str, workdir: Path, reply: Path, sandbox: str,
              shell: bool) -> list[str]:
    cmd = [exe, "exec", "--ignore-user-config", "--ignore-rules", "--ephemeral", "--skip-git-repo-check",
           "-C", str(workdir), "-s", sandbox, "--json"]
    if model:
        cmd += ["-m", model]
    for feat in DISABLED + (() if shell else ("shell_tool",)):
        cmd += ["--disable", feat]
    cmd += ["-c", 'web_search="disabled"', "-c", 'approval_policy="never"',
            "-c", f'model_reasoning_effort="{effort}"', "-o", str(reply), "-"]
    return cmd


def run_codex(cmd: list[str], prompt: str, cwd: Path, events: Path, limit_s: float) -> dict:
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    started = time.monotonic()
    with open(events, "w", encoding="utf-8") as out, open(events.with_name("stderr.log"), "w", encoding="utf-8") as err:
        proc = subprocess.Popen(cmd, cwd=str(cwd), stdin=subprocess.PIPE, stdout=out, stderr=err,
                                env=agent_env(), **kw)
        proc.stdin.write(prompt.encode("utf-8"))
        proc.stdin.close()
        deadline = started + limit_s
        while proc.poll() is None and time.monotonic() < deadline:
            time.sleep(2)
        timed_out = proc.poll() is None
        kill_tree(proc)
    usage = []
    for line in events.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(ev, dict) and isinstance(ev.get("usage"), dict):
            usage.append(ev["usage"])
    return {"seconds": round(time.monotonic() - started, 2), "exit_code": proc.poll(), "timed_out": timed_out,
            "usage": usage}


def audit(events: Path, workspace: Path) -> dict:
    """Heuristic: absolute paths in the event stream that point at this repository or another session."""
    text = events.read_text(encoding="utf-8", errors="replace").replace("\\\\", "\\")
    norm = lambda p: p.replace("\\", "/").lower()  # noqa: E731
    ws, repo, parent = norm(str(workspace)), norm(str(ROOT)), norm(str(workspace.parent))
    hits = set()
    for m in re.findall(r"(?:[A-Za-z]:[\\/]|/)(?:[\w .@+~-]+[\\/])+[\w .@+~-]*", text):
        m = m.rstrip(" .")
        n = norm(m)
        if n.startswith(ws):
            continue
        if n.startswith(repo) or n.startswith(parent):
            hits.add(m[:200])
    return {"flagged_paths": sorted(hits),
            "note": "Paths that appear in the event stream and lie in this repository or a sibling session "
                    "folder. Inspect events.jsonl around any hit; an empty list is not proof of isolation."}


def build_workspace(dest: Path, plan_note: str | None) -> None:
    ign = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(ROOT / "vendor" / "atommovr-cca2553", dest / "vendor" / "atommovr-cca2553", ignore=ign)
    shutil.copytree(ROOT / "study_eval", dest / "study_eval", ignore=ign)
    contract = (dest / "study_eval" / "contract.py").read_text(encoding="utf-8")
    final_line = next(line for line in contract.splitlines() if line.strip().startswith('"final"'))
    (dest / "study_eval" / "contract.py").write_text(contract.replace(final_line + "\n", ""), encoding="utf-8")
    for f in ("evaluate.py", "score.py", "app.py", "baseline.py"):
        shutil.copy2(ROOT / f, dest / f)
    shutil.copy2(ROOT / "baseline.py", dest / "candidate.py")
    packet = ROOT / "refs" / "packet"
    texts = sorted(packet.glob("*.txt"))
    if texts:
        (dest / "refs").mkdir()
        for t in texts + [packet / "README.md"]:
            if t.exists():
                shutil.copy2(t, dest / "refs" / t.name)
    task = (ROOT / "brain" / "objective.md").read_text(encoding="utf-8").strip()
    (dest / "TASK.md").write_text(
        "# Task\n\n" + task + "\n\n## Files\n\n"
        "- `candidate.py`: edit this. The scorer loads only this file and calls `plan(occupancy, target)`.\n"
        "- `baseline.py`: the starting policy (BCv2), for reference.\n"
        "- `python score.py candidate.py --dev`: development check on 10 shots (the final shots are held out).\n"
        "- `python app.py SHOT`: one development array, your policy next to BCv2.\n"
        "- `evaluate.py`, `study_eval/`: how scoring works. `vendor/atommovr-cca2553/`: the simulator. "
        "The final score replays your moves on an unmodified copy, so edits to the simulator do not count.\n"
        + ("- `refs/`: papers on atom rearrangement (plain text).\n" if texts else "")
        + ("- `PLAN.md`: a saved planning note for this task.\n" if plan_note else ""),
        encoding="utf-8")
    if plan_note:
        (dest / "PLAN.md").write_text(plan_note.strip() + "\n", encoding="utf-8")
    (dest / ".gitignore").write_text("__pycache__/\n*.pyc\n", encoding="utf-8")
    git(dest, "init", "-q")
    git(dest, "add", "-A")
    git(dest, "commit", "-q", "-m", "session start")


def session_prompt(minutes: int, plan_note: str | None) -> str:
    task = (ROOT / "brain" / "objective.md").read_text(encoding="utf-8").strip()
    source = (ROOT / "baseline.py").read_text(encoding="utf-8")
    prompt = task + "\n\nStarting implementation (candidate.py, identical to baseline.py)\n" + source
    if plan_note:
        prompt += "\nSaved planning note (also in PLAN.md)\n" + plan_note.strip() + "\n"
    prompt += (f"\nYou are in a workspace with this project; TASK.md lists its files. Edit candidate.py so that "
               f"plan() meets the objective. Check it with: python score.py candidate.py --dev  "
               f"(10 development shots; the final shots are held out). Keep everything in candidate.py: the "
               f"scorer loads only that file, which may import the standard library, numpy, scipy and atommovr. "
               f"You have {minutes} minutes of wall-clock time; the session is stopped at the limit and whatever "
               f"candidate.py contains then is scored. No one will answer questions.")
    return prompt


def record_call(folder: Path, model, effort, info: dict, status: str, extra: dict) -> None:
    rec = dict(model=model, backend="Codex CLI", effort=effort, seconds=info["seconds"], status=status,
               exit_code=info["exit_code"], timed_out=info["timed_out"], usage=info["usage"], cost=None,
               prompt_file="prompt.txt", **extra)
    (folder / "call.json").write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")


def protocol_value(label: str) -> str:
    for line in (ROOT / "brain" / "protocol.md").read_text(encoding="utf-8").splitlines():
        if line.startswith(label + ":"):
            return line.split(":", 1)[1].strip()
    return ""


def plain_dir(parent: Path, prefix: str) -> Path:
    """A new folder with ordinary permissions. tempfile.mkdtemp on Windows/Python 3.13 restricts the folder to the
    current user, which hides it from the account Codex's Windows sandbox runs commands under."""
    parent.mkdir(parents=True, exist_ok=True)
    while True:
        d = parent / f"{prefix}{secrets.token_hex(3)}"
        try:
            d.mkdir()
            return d
        except FileExistsError:
            continue


def smoke(exe: str, model: str | None, effort: str, ws_root: Path) -> int:
    ws = plain_dir(ws_root, "smoke-")
    reply = ws.parent / f"{ws.name}-reply.txt"
    prompt = ("This is a setup test. Do exactly two things and nothing else. First, create a file named hello.txt "
              "containing the single word ok. Second, run a one-line python command that imports numpy and prints "
              "numpy.__version__ and sys.executable, and save its output to a file named numpy.txt. Then stop.")
    info = run_codex(codex_cmd(exe, model, effort, ws, reply, "workspace-write", True), prompt, ws,
                     ws.parent / f"{ws.name}-events.jsonl", 180)

    def read(p: Path):
        try:
            b = p.read_bytes()
        except OSError as e:
            return f"UNREADABLE: {e}" if p.exists() else None
        return b.decode("utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="replace").strip()

    hello, numpy_txt = read(ws / "hello.txt"), read(ws / "numpy.txt")
    ok_write = bool(hello) and hello.lower().startswith("ok")
    ok_py = bool(numpy_txt) and str(Path(sys.executable).parent).lower() in numpy_txt.lower()
    print(json.dumps({"files_written_and_readable": ok_write, "agent_python_is_study_env": ok_py,
                      "hello.txt": hello, "numpy.txt": numpy_txt, **info}, indent=1))
    shutil.rmtree(ws, ignore_errors=True)
    print("SMOKE TEST", "PASS" if ok_write and ok_py else "FAIL")
    return 0 if ok_write and ok_py else 1


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--model")
    cli.add_argument("--effort", default="medium")
    cli.add_argument("--minutes", type=int, default=20)
    cli.add_argument("--workspaces", type=Path, default=Path.home() / "tweezer-sort-sessions",
                     help="parent folder for session workspaces (outside this repository)")
    cli.add_argument("--smoke", action="store_true")
    a = cli.parse_args()
    exe = find_codex()
    if a.smoke:
        return smoke(exe, a.model, a.effort, a.workspaces.resolve())

    if not a.model:
        raise SystemExit("--model is required")
    if protocol_value("Model") != a.model or protocol_value("Reasoning effort") != a.effort:
        raise SystemExit("brain/protocol.md must name the same Model and Reasoning effort before the first call "
                         f"(found {protocol_value('Model')!r}, {protocol_value('Reasoning effort')!r}).")
    if a.minutes != 20:
        raise SystemExit("The frozen protocol fixes a 20-minute limit.")
    ws_root = a.workspaces.resolve()
    if ws_root == ROOT or ROOT in ws_root.parents:
        raise SystemExit("--workspaces must be outside this repository")
    ws_root.mkdir(parents=True, exist_ok=True)
    version = subprocess.run([exe, "--version"], capture_output=True, text=True, encoding="utf-8",
                             errors="replace").stdout.strip()

    # 1) planning call: objective + starting implementation, no tools, 100 s
    plan_dir = RUNS / "00-plan"
    if plan_dir.exists():
        plan_note = (plan_dir / "reply.txt").read_text(encoding="utf-8")
        print("00-plan exists; reusing its saved note")
    else:
        plan_dir.mkdir(parents=True)
        context = ((ROOT / "brain" / "objective.md").read_text(encoding="utf-8").strip()
                   + "\n\nStarting implementation\n" + (ROOT / "baseline.py").read_text(encoding="utf-8"))
        prompt = context + PLAN_INSTRUCTION
        (plan_dir / "prompt.txt").write_text(prompt, encoding="utf-8")
        tmp = plain_dir(ws_root, "plan-")
        reply = tmp / "reply"
        info = run_codex(codex_cmd(exe, a.model, a.effort, tmp, reply, "read-only", False), prompt,
                         tmp, plan_dir / "events.jsonl", PLAN_LIMIT_S)
        plan_note = reply.read_text(encoding="utf-8") if reply.exists() else ""
        shutil.rmtree(tmp, ignore_errors=True)
        (plan_dir / "reply.txt").write_text(plan_note, encoding="utf-8")
        status = "ok" if plan_note.strip() else ("timeout" if info["timed_out"] else "unavailable")
        record_call(plan_dir, a.model, a.effort, info, status, {"codex_version": version, "limit_seconds": PLAN_LIMIT_S})
        print("00-plan", status, info["seconds"], flush=True)
        if not plan_note.strip():
            raise SystemExit("Planning call returned nothing; stopped before the sessions (see runs/00-plan).")

    # 2) sessions, in the frozen order
    for name in SESSIONS:
        folder = RUNS / name
        if folder.exists():
            print(f"{name} exists; skipping (runs are never overwritten)")
            continue
        assisted = name.endswith("assisted")
        note = plan_note if assisted else None
        ws = ws_root / f"session-{secrets.token_hex(3)}"
        build_workspace(ws, note)
        folder.mkdir(parents=True)
        prompt = session_prompt(a.minutes, note)
        (folder / "prompt.txt").write_text(prompt, encoding="utf-8")
        reply = ws_root / f"{ws.name}-reply.txt"
        print(f"{name}: workspace {ws}, limit {a.minutes} min", flush=True)
        info = run_codex(codex_cmd(exe, a.model, a.effort, ws, reply, "workspace-write", True), prompt, ws,
                         folder / "events.jsonl", 60 * a.minutes)
        (folder / "reply.txt").write_text(reply.read_text(encoding="utf-8") if reply.exists() else "", encoding="utf-8")
        git(ws, "add", "-A")
        (folder / "workspace.diff").write_text(git(ws, "diff", "--cached", "HEAD"), encoding="utf-8")
        if (ws / "candidate.py").exists():
            shutil.copy2(ws / "candidate.py", folder / "candidate.py")
        (folder / "audit.json").write_text(json.dumps(audit(folder / "events.jsonl", ws), indent=1) + "\n",
                                           encoding="utf-8")
        status = "timeout" if info["timed_out"] else ("ok" if info["exit_code"] == 0 else "error")
        record_call(folder, a.model, a.effort, info, status,
                    {"codex_version": version, "limit_minutes": a.minutes, "condition": "assisted" if assisted else "plain",
                     "workspace": str(ws)})
        print(f"{name} {status} after {info['seconds'] / 60:.1f} min", flush=True)
    print("Done. Review runs/*/candidate.py, then: python research/select.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
