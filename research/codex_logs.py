"""Turn Codex Desktop session logs into readable transcripts and a metadata table.

  python research/codex_logs.py ROLLOUT.jsonl [ROLLOUT.jsonl ...]

The Codex app keeps one log per session under ~/.codex/sessions/YYYY/MM/DD/. Each log
names its workspace folder (aod-harness-study-N), which identifies the study. For every
log this writes, in runs/study-N/: session.md (the prompt, every assistant message and
every command, with long outputs shortened), prompt.txt (the exact prompt, from prompts/),
reply.txt (Codex's final message) and call.json (model, reasoning effort, start and end
time, tool calls and reported token usage), and adds the same row to
research/codex_sessions.json.
Account identifiers, system instructions and environment details are left out.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CALL_CHARS, OUTPUT_CHARS = 2000, 1500


def when(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def text_of(content) -> str:
    return "".join(c.get("text", "") for c in content if isinstance(c, dict))


def fence(s: str) -> str:
    s = s.replace("```", "'''")
    return f"```\n{s}\n```\n"


def convert(path: Path) -> dict:
    events = [json.loads(line) for line in path.open(encoding="utf-8")]
    meta = next(e["payload"] for e in events if e["type"] == "session_meta")
    study = int(re.search(r"aod-harness-study-(\d+)", meta["cwd"]).group(1))
    ctx = next((e["payload"] for e in events if e["type"] == "turn_context"), {})
    start = next(e["timestamp"] for e in events if e.get("payload", {}).get("type") == "task_started")
    end = next(e["timestamp"] for e in events if e.get("payload", {}).get("type") == "task_complete")
    counts = [e["payload"] for e in events if e.get("payload", {}).get("type") == "token_count"]
    usage = ((counts[-1].get("info") or {}).get("total_token_usage") if counts else None) or {}
    row = {"study": study, "model": ctx.get("model"), "effort": ctx.get("effort"),
           "app": meta.get("originator"), "cli_version": meta.get("cli_version"), "start_utc": start,
           "end_utc": end, "minutes": round((when(end) - when(start)).total_seconds() / 60, 2), "tool_calls": 0,
           "input_tokens": usage.get("input_tokens"), "cached_input_tokens": usage.get("cached_input_tokens"),
           "output_tokens": usage.get("output_tokens"),
           "reasoning_output_tokens": usage.get("reasoning_output_tokens")}

    out = []
    for e in events:
        p = e.get("payload", {})
        kind = p.get("type")
        if e["type"] != "response_item":
            continue
        stamp = e["timestamp"][11:19]
        if kind == "message" and p.get("role") == "user":
            body = text_of(p.get("content", []))
            if body.lstrip().startswith("<environment_context>"):
                continue
            out.append(f"\n## Prompt ({stamp} UTC)\n\n{fence(body)}")
        elif kind == "message" and p.get("role") == "assistant":
            out.append(f"\n## Codex ({stamp} UTC)\n\n{text_of(p.get('content', []))}\n")
        elif kind in ("custom_tool_call", "function_call"):
            row["tool_calls"] += 1
            arg = str(p.get("input") or p.get("arguments") or "")
            cut = f"\n[... {len(arg) - CALL_CHARS} more characters]" if len(arg) > CALL_CHARS else ""
            out.append(f"\n### Tool call: {p.get('name')} ({stamp} UTC)\n\n{fence(arg[:CALL_CHARS] + cut)}")
        elif kind in ("custom_tool_call_output", "function_call_output"):
            res = p.get("output")
            if isinstance(res, list):
                res = text_of(res)
            elif isinstance(res, dict):
                res = res.get("content") or json.dumps(res)
            res = str(res)
            cut = f"\n[... {len(res) - OUTPUT_CHARS} more characters]" if len(res) > OUTPUT_CHARS else ""
            out.append(f"\nOutput:\n\n{fence(res[:OUTPUT_CHARS] + cut)}")

    head = (f"# Study {study}: Codex session log\n\n"
            f"Model {row['model']}, reasoning effort {row['effort']}, Codex desktop app. Started {start} (UTC), "
            f"finished after {row['minutes']} minutes with {row['tool_calls']} tool calls. Reported usage: "
            f"{row['input_tokens']:,} input tokens ({row['cached_input_tokens']:,} cached) and "
            f"{row['output_tokens']:,} output tokens ({row['reasoning_output_tokens']:,} reasoning).\n\n"
            "Converted from the app's own session log by research/codex_logs.py. Tool calls longer than "
            f"{CALL_CHARS:,} characters and outputs longer than {OUTPUT_CHARS:,} characters are shortened.\n")
    run = ROOT / "runs" / f"study-{study}"
    (run / "session.md").write_text(head + "".join(out), encoding="utf-8")
    replies = [text_of(e["payload"].get("content", [])) for e in events if e["type"] == "response_item"
               and e["payload"].get("type") == "message" and e["payload"].get("role") == "assistant"]
    (run / "reply.txt").write_text((replies[-1] if replies else "").strip() + "\n", encoding="utf-8")
    (run / "call.json").write_text(json.dumps(row, indent=1) + "\n", encoding="utf-8")
    record = ROOT / "research" / "sessions.json"
    if record.exists():
        arm = json.loads(record.read_text(encoding="utf-8"))["studies"][str(study)]["prompt"]
        (run / "prompt.txt").write_text((ROOT / "prompts" / f"{arm}.md").read_text(encoding="utf-8"), encoding="utf-8")
    return row


def main(paths: list[str]) -> int:
    if not paths:
        print(__doc__)
        return 2
    table = ROOT / "research" / "codex_sessions.json"
    rows = {r["study"]: r for r in (json.loads(table.read_text(encoding="utf-8")) if table.exists() else [])}
    for p in paths:
        r = convert(Path(p))
        rows[r["study"]] = r
        print(f"study {r['study']}: {r['minutes']} min, {r['tool_calls']} tool calls -> runs/study-{r['study']}/session.md")
    table.write_text(json.dumps([rows[k] for k in sorted(rows)], indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
