"""Audit an agent transcript: paths touched outside the workspace, web use, usage.

  python campaigns/audit_transcript.py --workspace DIR TRANSCRIPT.jsonl [...] [--out audit.json]

Best-effort and heuristic: it scans every string in each JSONL event for absolute
paths and URLs, and pulls token usage from Claude Code stream-json ("result"
events) and Codex exec --json ("turn.completed" events) where present. Review
the flagged lines by hand; the report says what it could not find.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

from common import ROOT

POSIX_PATH = re.compile(r"(?<![\w.:/])(/(?:Users|home|private|tmp|var|mnt|Volumes|opt|etc|root)(?:/[\w.\-@+~]+)+)")
WIN_PATH = re.compile(r"([A-Za-z]:\\(?:[^\\\s\"'<>|:*?]+\\)*[^\\\s\"'<>|:*?]*)")
URL = re.compile(r"https?://[^\s\"'<>)\]]+")
WEB_TOOLS = ("WebFetch", "WebSearch", "web_search", "web.run", "browser")
BENIGN = ("site-packages", "/lib/python", "\\lib\\", "/usr/", "/opt/homebrew", "/Library/Frameworks",
          "/.codex", "\\.codex", "/.claude", "\\.claude", "/dev/null", "/tmp/", "/private/var/folders",
          "/var/folders", "AppData\\Local\\Temp", "/.cache/", "/.matplotlib", "/.config/matplotlib")


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


def norm(p: str) -> str:
    return p.replace("\\", "/").rstrip("/.,;:)").lower()


def audit(files: list[Path], workspace: Path) -> dict:
    ws = norm(str(workspace.resolve()))
    study = norm(str(ROOT))
    camp_root = norm(str(workspace.resolve().parent))  # sibling folders = other campaigns
    outside, severe, urls, web_tools = Counter(), Counter(), Counter(), Counter()
    tool_calls = Counter()
    usage = {"source": None, "input_tokens": 0, "output_tokens": 0, "cached_input_tokens": 0,
             "turns": None, "cost_usd": None, "found": False}
    n_events = 0
    for f in files:
        for line in Path(f).read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            n_events += 1
            # --- usage: Claude Code stream-json final result
            if isinstance(ev, dict) and ev.get("type") == "result" and isinstance(ev.get("usage"), dict):
                u = ev["usage"]
                usage.update(source="claude stream-json result", found=True,
                             input_tokens=u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0),
                             cached_input_tokens=u.get("cache_read_input_tokens", 0),
                             output_tokens=u.get("output_tokens", 0),
                             turns=ev.get("num_turns"), cost_usd=ev.get("total_cost_usd"))
            # --- usage: Codex exec --json
            if isinstance(ev, dict) and ev.get("type") == "turn.completed" and isinstance(ev.get("usage"), dict):
                u = ev["usage"]
                usage["source"] = "codex exec turn.completed"
                usage["found"] = True
                usage["input_tokens"] += u.get("input_tokens", 0)
                usage["cached_input_tokens"] += u.get("cached_input_tokens", 0)
                usage["output_tokens"] += u.get("output_tokens", 0)
                usage["turns"] = (usage["turns"] or 0) + 1
            # --- tool calls
            if isinstance(ev, dict):
                msg = ev.get("message") if isinstance(ev.get("message"), dict) else None
                if msg and isinstance(msg.get("content"), list):
                    for item in msg["content"]:
                        if isinstance(item, dict) and item.get("type") == "tool_use":
                            tool_calls[item.get("name", "?")] += 1
                item = ev.get("item") if isinstance(ev.get("item"), dict) else None
                if item and ev.get("type") == "item.completed":
                    tool_calls[item.get("type", item.get("item_type", "?"))] += 1
            for s in strings(ev):
                for t in WEB_TOOLS:
                    if f'"{t}"' in line and t in s:
                        web_tools[t] += 1
                for u in URL.findall(s):
                    urls[u[:120]] += 1
                for m in POSIX_PATH.findall(s) + WIN_PATH.findall(s):
                    n = norm(m)
                    if not n or n.startswith(ws) or any(b.lower().replace("\\", "/") in n for b in BENIGN):
                        continue
                    outside[m[:200]] += 1
                    if n.startswith(study) or (n.startswith(camp_root) and not n.startswith(ws)):
                        severe[m[:200]] += 1
    return {
        "files": [str(f) for f in files], "events": n_events, "workspace": str(workspace),
        "paths_outside_workspace": outside.most_common(60),
        "SEVERE_study_repo_or_other_campaign_paths": severe.most_common(60),
        "urls": urls.most_common(40),
        "web_tool_mentions": dict(web_tools),
        "tool_calls": dict(tool_calls),
        "usage": usage,
        "note": "Heuristic scan; paths can appear in tool output without being read. Inspect flagged lines manually.",
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--out")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    res = audit([Path(f) for f in a.files], Path(a.workspace))
    txt = json.dumps(res, indent=1)
    if a.out:
        Path(a.out).write_text(txt + "\n", encoding="utf-8")
    print(txt[:4000])
    return 1 if res["SEVERE_study_repo_or_other_campaign_paths"] else 0


if __name__ == "__main__":
    sys.exit(main())
