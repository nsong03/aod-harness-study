"""Three-minute check that the agent CLI works headless on this machine, before the pilot.

  python campaigns/smoke_test.py --tool codex [--model M] [--effort low] [--cmd JSON]

Uses the same command template and environment as run_agent.py, in a throwaway
git repo, with a tiny prompt: write a file, and run the study's Python to import
numpy. Passing means the sandbox lets the agent write in its workspace and that
`python` inside the agent session is the study environment. Uses one short
request on the agent account. Writes smoke_test_result.json in the repo root.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from common import DEFAULT_CAMPAIGN_ROOT, GIT_ID, ROOT, git, save_json
from run_agent import DEFAULT_CMDS, agent_env, find_tool, kill_tree

# Plain words only: no quotes, parentheses or shell metacharacters, because on Windows the
# CLI is a .cmd shim and cmd.exe would reinterpret them.
PROMPT = ("This is a setup test. Do exactly two things and nothing else. First, create a file named "
          "hello.txt in the current directory containing the single word ok. Second, run a one-line "
          "python command that imports numpy and prints numpy.__version__ and sys.executable, and save "
          "its output to a file named numpy.txt in the current directory. Then stop.")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", default="codex", choices=sorted(DEFAULT_CMDS))
    ap.add_argument("--model", help="omit to use the CLI's default model")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--cmd", help="JSON command template, as for run_agent.py")
    ap.add_argument("--minutes", type=float, default=3)
    a = ap.parse_args()

    exe = find_tool(a.tool)
    res = {"tool": a.tool, "exe": exe, "started_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    if exe is None:
        res["result"] = f"FAIL: {a.tool} not found"
        print(res["result"])
        save_json(ROOT / "smoke_test_result.json", res)
        return 1
    ver = subprocess.run([exe, "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    res["version"] = ver.stdout.strip()

    # Same kind of folder as a real campaign: plain directories under the campaign root
    # (not tempfile.mkdtemp, whose owner-only ACL on Windows is unlike a campaign workspace).
    import secrets
    DEFAULT_CAMPAIGN_ROOT.mkdir(parents=True, exist_ok=True)
    ws = DEFAULT_CAMPAIGN_ROOT / f"smoke-{secrets.token_hex(3)}"
    ws.mkdir()
    (ws / "README.txt").write_text("smoke test workspace\n", encoding="utf-8")
    git(ws, "init", "-q")
    git(ws, "add", "-A")
    git(ws, *GIT_ID, "commit", "-q", "-m", "start")
    res["workspace"] = str(ws)
    template = json.loads(a.cmd) if a.cmd else list(DEFAULT_CMDS[a.tool])
    if not a.model:  # drop "-m {model}" / "--model {model}" to use the CLI default
        for flag in ("-m", "--model"):
            if flag in template:
                i = template.index(flag)
                del template[i:i + 2]
    subs = {"{exe}": exe, "{prompt}": PROMPT, "{model}": a.model or "", "{effort}": a.effort, "{workspace}": str(ws)}
    cmd = []
    for part in template:
        for k, v in subs.items():
            part = part.replace(k, v)
        cmd.append(part)
    res["command"] = [c if c != PROMPT else "<prompt>" for c in cmd]
    env, added = agent_env()
    res["env_added"] = added
    print("running:", " ".join(res["command"]))

    import os
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    log = ROOT / "smoke_test_stream.jsonl"
    with open(log, "w", encoding="utf-8") as out:
        proc = subprocess.Popen(cmd, cwd=str(ws), stdout=out, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, env=env, **kw)
        deadline = time.monotonic() + 60 * a.minutes
        while proc.poll() is None and time.monotonic() < deadline:
            time.sleep(2)
        timed_out = proc.poll() is None
        if timed_out:
            kill_tree(proc)
    res["exit_code"] = proc.poll()
    res["timed_out"] = timed_out
    def read(p: Path):
        try:
            if not p.exists():
                return None
            b = p.read_bytes()
        except OSError as e:
            return f"UNREADABLE: {e}"
        enc = "utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"  # PowerShell 5 writes UTF-16
        return b.decode(enc, errors="replace").strip()

    res["hello_txt"] = read(ws / "hello.txt")
    res["numpy_txt"] = read(ws / "numpy.txt")
    # the launcher's automatic snapshot: the operator commits what the agent wrote
    from run_agent import snapshot
    res["operator_snapshot"] = snapshot(ws, "smoke test snapshot")
    last = subprocess.run(["git", "-C", str(ws), "log", "-1", "--format=%s"], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    status = subprocess.run(["git", "-C", str(ws), "status", "--porcelain"], capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    res["git_last_commit"] = (last.stdout or last.stderr).strip()
    res["git_status"] = (status.stdout or status.stderr).strip()
    ok_write = bool(res["hello_txt"]) and res["hello_txt"].lower().startswith("ok")
    ok_py = bool(res["numpy_txt"]) and str(Path(sys.executable).parent.parent).lower() in res["numpy_txt"].lower()
    ok_git = ("smoke test snapshot" in res["git_last_commit"].lower() and last.returncode == 0
              and status.returncode == 0 and res["git_status"] == "")
    res["checks"] = {"files_written_and_readable": ok_write, "agent_python_is_study_env": ok_py,
                     "operator_can_snapshot_agent_files": ok_git}
    res["result"] = "PASS" if ok_write and ok_py and ok_git else "FAIL"
    if not ok_py and res["numpy_txt"]:
        res["hint"] = "numpy.txt shows which python the agent used; it should be inside this repo's .venv"
    tail = log.read_text(encoding="utf-8", errors="replace").splitlines()[-15:]
    res["stream_tail"] = tail
    save_json(ROOT / "smoke_test_result.json", res)
    if res["result"] == "PASS":
        shutil.rmtree(ws, ignore_errors=True)
    print(json.dumps({k: res[k] for k in ("result", "checks", "hello_txt", "numpy_txt", "git_last_commit",
                                          "exit_code", "timed_out")}, indent=1))
    return 0 if res["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
