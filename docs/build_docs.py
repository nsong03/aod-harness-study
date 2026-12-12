"""Fill the Project Guide and Experiment Record from the saved records and render PDFs.

  python docs/build_docs.py          (needs: pip install reportlab)

Reads brain/objective.md, runs/*/call.json and reply.txt, research/results.json and,
if present, docs/notes/selected-change.md (a short description of the selected code,
written after reading it). Writes docs/project-guide.{md,pdf} and
docs/experiment-record.{md,pdf}. Before the runs exist it renders a draft with
[pending] markers.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
REPO_URL = "https://github.com/nsong03/aod-harness-study"
TITLE = "Tweezer Sort"
SESSIONS = ("01-plain", "01-assisted", "02-plain")
PENDING = "[pending]"


def read(p: Path, default=None):
    return p.read_text(encoding="utf-8") if p.exists() else default


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout.strip()


def pct_change(s) -> str:
    if s is None:
        return "no file"
    if s["reduction_pct"] is None:
        return "invalid"
    change = -s["reduction_pct"]
    return "0.00%" if round(change, 2) == 0 else f"{change:+.2f}%"


def gather() -> dict:
    res = json.loads(read(ROOT / "research" / "results.json", "null"))
    plan_call = json.loads(read(ROOT / "runs" / "00-plan" / "call.json", "null") or "null")
    plan_note = read(ROOT / "runs" / "00-plan" / "reply.txt", "").strip()
    calls = {n: json.loads(read(ROOT / "runs" / n / "call.json", "null") or "null") for n in SESSIONS}
    protocol = read(ROOT / "brain" / "protocol.md", "")
    model = next((ln.split(":", 1)[1].strip() for ln in protocol.splitlines() if ln.startswith("Model:")), PENDING)
    effort = next((ln.split(":", 1)[1].strip() for ln in protocol.splitlines()
                   if ln.startswith("Reasoning effort:")), PENDING)
    any_call = plan_call or next((c for c in calls.values() if c), None)
    v = {
        "finding": finding(res),
        "repo_url": REPO_URL,
        "objective": read(ROOT / "brain" / "objective.md", "").strip(),
        "model": (any_call or {}).get("model") or model,
        "effort": (any_call or {}).get("effort") or effort,
        "codex_version": ((any_call or {}).get("codex_version") or "Codex CLI").replace("codex-cli", "Codex CLI"),
        "start12": (res or {}).get("start", "")[:12] if res and res.get("start") else
                   (git("rev-list", "-n", "1", "study-start")[:12] or PENDING),
        "frozen12": (res or {}).get("frozen_commit", "")[:12] or PENDING,
        "plan_note": " ".join(plan_note.split()) or PENDING,
        "plan_seconds": f"{plan_call['seconds']:.1f}" if plan_call else PENDING,
        "usage_note": PENDING,
        "selected_change": (read(DOCS / "notes" / "selected-change.md", "") or "").strip()
                           or "[Describe the selected change in docs/notes/selected-change.md after reading candidate.py.]",
    }
    if plan_call and plan_call.get("usage"):
        u = plan_call["usage"][-1]
        v["usage_note"] = (f"Codex reported {u.get('input_tokens', 0):,} input and {u.get('output_tokens', 0):,} output "
                           "tokens for it; provider billing per call was unavailable.")
    elif plan_call:
        v["usage_note"] = "Codex reported no token usage for it; provider billing per call was unavailable."

    if res:
        r = res["result"]
        trials = {t["run"]: t for t in res["trials"]}
        passes = {c: sum(1 for n in SESSIONS if c in n and trials.get(n, {}).get("final")
                         and trials[n]["final"]["passed"]) for c in ("plain", "assisted")}
        if res["selected"] == "baseline":
            ev = (f"No Codex session beat BCv2 on the development arrays, so BCv2 itself was kept; on {r['shots']} "
                  f"reserved arrays it averaged {r['bcv2_mean_ms']:.2f} ms.")
        elif r["mean_ms"] is None:
            ev = f"On {r['shots']} reserved arrays the selected implementation produced invalid moves."
        else:
            faster = (f"{r['reduction_pct']:.2f}% faster" if r["reduction_pct"] > 0
                      else "no faster" if r["reduction_pct"] == 0 else f"{-r['reduction_pct']:.2f}% slower")
            ev = (f"On {r['shots']} reserved arrays BCv2 averaged {r['bcv2_mean_ms']:.2f} ms. The selected "
                  f"implementation averaged {r['mean_ms']:.2f} ms ({faster}), filled {r['correct']} of {r['shots']} "
                  f"arrays and kept noisy fill at {r['fill']:.4f} against BCv2's {r['bcv2_fill']:.4f}.")
        ev += (" It met the frozen target of any reduction with every array filled." if r["passed"] else
               " The frozen target was any reduction with every array filled and no extra loss. Retain the result "
               "as a measured attempt that missed its target.")
        sel = res["selected"]
        rows = []
        for n in SESSIONS:
            t = trials.get(n, {})
            c = calls.get(n) or {}
            mins = f"{c['seconds'] / 60:.1f}" if c.get("seconds") is not None else "-"
            fin = t.get("final")
            filled = f"{fin['correct']} of {fin['shots']}" if fin else "-"
            verdict = "PASS" if fin and fin["passed"] else "MISS"
            rows.append(f"| {n} | {mins} | {pct_change(t.get('development'))} | {pct_change(fin)} | {filled} | {verdict} |")
        v.update(
            bcv2_ms=f"{r['bcv2_mean_ms']:.2f}", selected_ms=f"{r['mean_ms']:.2f}" if r["mean_ms"] else "invalid",
            evidence=ev, plain_passes=str(passes["plain"]), assisted_passes=str(passes["assisted"]),
            trial_rows="\n".join(rows),
            selection_sentence=f"The selected run was {sel}." if sel != "baseline" else "",
        )
        v["try_it_result"] = try_it(sel)
    else:
        v.update(bcv2_ms=PENDING, selected_ms=PENDING,
                 evidence="[pending: the reserved-panel result from research/results.json.]",
                 plain_passes="?", assisted_passes="?",
                 trial_rows="\n".join(f"| {n} | - | {PENDING} | {PENDING} | - | - |" for n in SESSIONS),
                 selection_sentence=PENDING,
                 try_it_result="Development array 0 holds 521 atoms. BCv2 fills the 22 × 22 target in 159 rounds "
                               "and 68.69 ms of simulated time; the next line shows the selected policy on the same "
                               "array [pending].")
    return v


SESSION_NAMES = {"01-plain": "the first plain Codex session", "01-assisted": "the plan-assisted Codex session",
                 "02-plain": "the second plain Codex session"}


def finding(res: dict | None) -> str:
    """The sentence after "I find that" in the guide's introduction and the README."""
    if not res:
        return "(TBD)."
    r, sel = res["result"], res["selected"]
    n, bcv2 = r["shots"], r["bcv2_mean_ms"]
    if sel == "baseline":
        return ("none of the three Codex sessions produced a solver that beat BCv2 on the 10 practice arrays, so BCv2 "
                f"remains the best available algorithm; it averaged {bcv2:.2f} ms of simulated rearrangement time on "
                f"the {n} held-out arrays.")
    who = SESSION_NAMES.get(sel, sel)
    if r["mean_ms"] is None:
        return f"the solver from {who}, selected on the practice arrays, produced invalid moves on the {n} held-out arrays."
    if r["passed"]:
        return (f"the solver written in {who} fills the array in {r['mean_ms']:.2f} ms of simulated time on average "
                f"over {n} held-out arrays, {r['reduction_pct']:.1f}% less than BCv2's {bcv2:.2f} ms, with every array "
                "filled and no added atom loss.")
    head = f"the solver written in {who} beat BCv2 on the practice arrays but not on the {n} held-out arrays: "
    if r["correct"] < n:
        why = f"it filled only {r['correct']} of {n} arrays."
    elif r["slow_shots"]:
        why = f"it exceeded the 10 s planning limit on {r['slow_shots']} arrays."
    elif r["mean_ms"] < bcv2:
        why = (f"it was faster ({r['mean_ms']:.2f} against {bcv2:.2f} ms) but lost more atoms under noise "
               f"(mean fill {r['fill']:.4f} against {r['bcv2_fill']:.4f}).")
    else:
        why = f"it averaged {r['mean_ms']:.2f} ms against BCv2's {bcv2:.2f} ms."
    return head + why


def try_it(selected: str) -> str:
    sys.path.insert(0, str(ROOT))
    import evaluate  # noqa: E402
    from app import one_shot_panel  # noqa: E402

    panel = one_shot_panel(0)
    c = evaluate.replay(panel, evaluate.emit(ROOT / "candidate.py", panel))[0]
    head = "Development array 0 holds 521 atoms. BCv2 fills the 22 × 22 target in 159 rounds and 68.69 ms of simulated time."
    if selected == "baseline":
        return head + " The selected policy is BCv2 itself, so both lines match."
    if not c["valid"]:
        return head + f" The selected policy's moves are invalid on this array: {c['error']}."
    return (head + f" The selected policy takes {c['rounds']} rounds and {1e3 * c['time_s']:.2f} ms and "
            f"{'fills' if c['correct'] else 'does not fill'} the target.")


# ---------------------------------------------------------------------------
# PDF rendering (ReportLab), matching the course examples' layout
# ---------------------------------------------------------------------------

FONT_CANDIDATES = {
    # Helvetica / Times / Courier look-alikes, embedded so every viewer shows every glyph (e.g. the micro sign)
    "sans": ["/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "C:/Windows/Fonts/arial.ttf",
             "/Library/Fonts/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf"],
    "sans-bold": ["/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
                  "/Library/Fonts/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"],
    "serif-bold": ["/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf", "C:/Windows/Fonts/timesbd.ttf",
                   "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf"],
    "serif-italic": ["/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf", "C:/Windows/Fonts/timesi.ttf",
                     "/System/Library/Fonts/Supplemental/Times New Roman Italic.ttf"],
    "mono": ["/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf", "C:/Windows/Fonts/cour.ttf",
             "/System/Library/Fonts/Supplemental/Courier New.ttf"],
}
STANDARD = {"sans": "Helvetica", "sans-bold": "Helvetica-Bold", "serif-bold": "Times-Bold",
            "serif-italic": "Times-Italic", "mono": "Courier"}


def embed_fonts() -> dict:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    names = {}
    for role, paths in FONT_CANDIDATES.items():
        found = next((p for p in paths if Path(p).exists()), None)
        if found is None:
            names[role] = STANDARD[role]
            continue
        name = f"TS-{role}"
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, found))
        names[role] = name
    return names


def render_pdf(md: str, out: Path, doc_label: str) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfgen import canvas as rl_canvas
    from reportlab.platypus import (BaseDocTemplate, Flowable, Frame, PageBreak, PageTemplate, Paragraph,
                                    Spacer, Table, TableStyle)

    F = embed_fonts()
    TEAL = colors.HexColor("#086863")
    INK = colors.HexColor("#1f2933")
    GREY = colors.HexColor("#6b7280")
    TRACK = colors.HexColor("#dce8e6")
    date = dt.date.today().strftime("%d %b %Y").upper()

    st = {
        "title": ParagraphStyle("title", fontName=F["serif-bold"], fontSize=26, leading=30, textColor=INK, spaceBefore=6, spaceAfter=10),
        "tag": ParagraphStyle("tag", fontName=F["serif-italic"], fontSize=11, leading=14, textColor=INK, leftIndent=14, spaceAfter=8),
        "h2": ParagraphStyle("h2", fontName=F["sans-bold"], fontSize=11, leading=14, textColor=TEAL, spaceBefore=9, spaceAfter=3),
        "body": ParagraphStyle("body", fontName=F["sans"], fontSize=9, leading=12.6, textColor=INK, spaceAfter=5),
        "quote": ParagraphStyle("quote", fontName=F["serif-italic"], fontSize=10, leading=13, textColor=INK, leftIndent=14, spaceAfter=5),
        "code": ParagraphStyle("code", fontName=F["mono"], fontSize=7.5, leading=10, textColor=GREY, spaceBefore=2, spaceAfter=6),
        "links": ParagraphStyle("links", fontName=F["sans"], fontSize=8.5, leading=12, textColor=TEAL, spaceBefore=6),
        "cell": ParagraphStyle("cell", fontName=F["sans"], fontSize=8, leading=10, textColor=INK),
        "head": ParagraphStyle("head", fontName=F["sans"], fontSize=8, leading=10, textColor=GREY),
    }

    def clean(s: str) -> str:
        for a, b in {"≤": "<=", "≥": ">=", "−": "-", "→": "->", "≈": "~"}.items():
            s = s.replace(a, b)
        return s

    def inline(s: str) -> str:
        s = clean(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" color="#086863"><u>\1</u></a>', s)
        s = re.sub(r"`([^`]+)`", r'<font name="' + F["mono"] + r'" size="8">\1</font>', s)
        return s

    class Bars(Flowable):
        def __init__(self, items):
            super().__init__()
            self.items = items
            self.height = 15 * len(items) + 4

        def wrap(self, w, h):
            self.width = w
            return w, self.height

        def draw(self):
            c = self.canv
            vmax = max(v for _, v in self.items) or 1
            for i, (label, val) in enumerate(self.items):
                y = self.height - 13 - 15 * i
                c.setFont(F["sans"], 8)
                c.setFillColor(INK)
                c.drawString(2, y + 2, label)
                c.setFillColor(TRACK)
                c.rect(160, y, 230, 9, stroke=0, fill=1)
                c.setFillColor(TEAL)
                c.rect(160, y, 230 * val / vmax, 9, stroke=0, fill=1)
                c.setFont(F["sans-bold"], 8)
                c.drawString(420, y + 2, f"{val:,.2f}")

    story, lines, i, after_title = [], md.splitlines(), 0, False
    while i < len(lines):
        ln = lines[i].rstrip()
        if not ln:
            i += 1
            continue
        if ln == "---":
            story.append(PageBreak())
        elif ln.startswith("# "):
            story.append(Paragraph(inline(ln[2:]), st["title"]))
            after_title = True
            i += 1
            continue
        elif ln.startswith("## "):
            story.append(Paragraph(inline(ln[3:]), st["h2"]))
            if lines[i + 1].startswith("BCv2 ") and " · " in lines[i + 1]:
                i += 1
                items = []
                for part in lines[i].split(" · "):
                    label, _, val = part.rpartition(" ")
                    try:
                        items.append((label, float(val)))
                    except ValueError:
                        items = None
                        break
                story.append(Bars(items) if items else Paragraph(inline(lines[i]), st["body"]))
        elif ln.startswith("> "):
            story.append(Paragraph(inline(ln[2:]), st["tag"] if after_title else st["quote"]))
        elif ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not set("".join(cells)) <= set("-: "):
                    rows.append(cells)
                i += 1
            data = [[Paragraph(inline(c), st["head"] if r == 0 else st["cell"]) for c in row] for r, row in enumerate(rows)]
            t = Table(data, colWidths=[70, 55, 95, 95, 95, 60], hAlign="LEFT")
            t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, TRACK), ("TOPPADDING", (0, 0), (-1, -1), 4),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LEFTPADDING", (0, 0), (-1, -1), 2)]))
            story.append(t)
            story.append(Spacer(1, 6))
            after_title = False
            continue
        elif ln.startswith("~ "):
            story.append(Paragraph(inline(ln[2:]), st["links"]))
        elif ln.startswith("`") and ln.endswith("`") and ln.count("`") == 2:
            story.append(Paragraph(inline(ln[1:-1]).replace("&amp;", "&amp;"), st["code"]))
        else:
            story.append(Paragraph(inline(ln), st["body"]))
        after_title = False
        i += 1

    class NumberedCanvas(rl_canvas.Canvas):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._pages = []

        def showPage(self):
            self._pages.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            n = len(self._pages)
            for state in self._pages:
                self.__dict__.update(state)
                self.setFont(F["sans-bold"], 7.5)
                self.setFillColor(TEAL)
                self.drawString(50, 752, "CSCI 4922 / 5922   /   EXTRA CREDIT PROJECT")
                self.setFont(F["sans"], 7.5)
                self.drawRightString(562, 752, date)
                self.setStrokeColor(TRACK)
                self.setLineWidth(0.6)
                self.line(50, 46, 562, 46)
                self.setFillColor(GREY)
                self.drawString(50, 34, f"{TITLE}   /   {doc_label}")
                self.drawRightString(562, 34, f"{self._pageNumber} / {n}")
                super().showPage()
            super().save()

    doc = BaseDocTemplate(str(out), pagesize=letter, leftMargin=50, rightMargin=50, topMargin=70, bottomMargin=60,
                          title=f"{TITLE} {doc_label.lower()}", author="Nathan Song")
    doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(50, 60, 512, 662, id="f", leftPadding=0,
                                                              rightPadding=0, topPadding=0, bottomPadding=0)])])
    doc.build(story, canvasmaker=NumberedCanvas)


def update_readme(v: dict) -> None:
    """Put the finding sentence into the README introduction (between the result markers)."""
    readme = ROOT / "README.md"
    text = read(readme, "")
    if "<!-- result -->" not in text or v["finding"] == "(TBD).":
        return
    sentence = v["finding"]
    new = re.sub(r"<!-- result -->.*?<!-- /result -->", lambda _: f"<!-- result -->{sentence}<!-- /result -->",
                 text, count=1, flags=re.S)
    readme.write_text(new, encoding="utf-8")
    print("updated the result paragraph in README.md")


def main() -> int:
    v = gather()
    update_readme(v)
    for name, label in (("project-guide", "Project guide"), ("experiment-record", "Experiment record")):
        md = Template(read(DOCS / "templates" / f"{name}.md")).substitute(v).replace(".  ", ". ")
        (DOCS / f"{name}.md").write_text(md, encoding="utf-8")
        render_pdf(md, DOCS / f"{name}.pdf", label)
        print(f"wrote docs/{name}.md and docs/{name}.pdf")
    if PENDING in "".join(map(str, v.values())) or "[Describe" in v["selected_change"]:
        print("Draft: some values are still [pending] (they fill in from runs/ and research/results.json).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
