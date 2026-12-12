"""Fill the Markdown copies of the Project Guide and Experiment Record from the saved records.

  python docs/build_docs.py

The PDFs are compiled from the hand-editable LaTeX sources in docs/latex/
(`pdflatex project-guide.tex`, run twice); this script only refreshes docs/*.md and the
README finding from the result files, so check its numbers against the .tex after a rescore.

Reads research/sessions.json (the independent rescore of every session's solver),
research/landscape.json (the post-hoc sweep of the two levers the sessions used),
research/codex_sessions.json (model, time and usage from the Codex session logs) and
prompts/*.md. Writes docs/project-guide.md and docs/experiment-record.md and puts the
finding into the README introduction. Every number in those files is computed here.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from string import Template

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
REPO_URL = "https://github.com/nsong03/aod-harness-study"
TITLE = "Tweezer Sort"
SELECTED = "5"
PROMPT_NAMES = {"detailed": "Detailed", "short": "Short", "expert-outline": "Expert"}
CHANGES = {
    "1": "Batch fractions 0.525, 0.525",
    "2": "Batch fractions 0.4, 0.4",
    "3": "Compressor over the whole schedule",
    "4": "Batch fractions 0.5, 0.6",
    "5": "Batch fractions 0.3, 0.4, plus compressor",
    "6": "Batch fractions 0.5, 0.6 (same as study 4)",
    "7": "Own round merger, at most five merges",
}
BATCH_ONLY = ("1", "2", "4", "6")
CHARTS: dict[str, list] = {}
TRY: dict[str, str] = {}


def load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def f2(x: float) -> str:
    return f"{x:,.2f}"


def f1(x: float) -> str:
    return f"{x:,.1f}"


def per_array(s: dict, k: str, panel: str) -> np.ndarray:
    """Per-array time difference (study minus BCv2) in ms; negative means faster."""
    a = np.array(s["studies"][k][panel]["per_array"]["time_ms"])
    b = np.array(s["bcv2"][panel]["per_array"]["time_ms"])
    return a - b


def rounds_saved(s: dict, k: str, panel: str) -> np.ndarray:
    a = np.array(s["studies"][k][panel]["per_array"]["rounds"])
    b = np.array(s["bcv2"][panel]["per_array"]["rounds"])
    return b - a


def gather() -> dict:
    s = load("research/sessions.json")
    land = load("research/landscape.json")
    logs = {str(r["study"]): r for r in load("research/codex_sessions.json")}
    fresh = load("research/fresh.json")
    atk = load("research/attack.json")
    st = s["studies"]
    b, bd = s["bcv2"]["final"], s["bcv2"]["dev"]
    bm = b["means"]
    words = {p: len((ROOT / "prompts" / f"{p}.md").read_text(encoding="utf-8").split())
             for p in ("detailed", "short", "expert-outline")}

    def red(k, panel):
        return st[k][panel]["official"]["reduction_pct"]

    sel = st[SELECTED]["final"]
    sel_tp = sel["time_ms_paired"]
    v = {"repo_url": REPO_URL, "n_final": str(b["official"]["shots"]), "n_dev": str(bd["official"]["shots"])}

    # --- BCv2 and the cost model ---------------------------------------------------------------
    v.update(
        bcv2_ms=f2(b["official"]["mean_ms"]), bcv2_dev_ms=f2(bd["official"]["mean_ms"]),
        bcv2_rounds=f1(bm["rounds"]), bcv2_dev_rounds=f1(bd["means"]["rounds"]),
        pick_ms=f2(0.2 * bm["pickup_rounds"]), put_ms=f2(0.2 * bm["putdown_rounds"]),
        startstop_ms=f2(0.0125 * (bm["accel_rounds"] + bm["decel_rounds"])),
        travel_ms=f2(1e3 * bm["transport_s"]), fixed_pct=f"{100 * b['overhead_share']:.0f}",
        ms_per_round=f2(b["official"]["mean_ms"] / bm["rounds"]),
        bcv2_fill=f"{b['official']['fill']:.4f}",
    )
    # --- design ---------------------------------------------------------------------------------
    mins = [logs[k]["minutes"] for k in st]
    v.update(words_detailed=f"{words['detailed']:,}", words_short=f"{words['short']:,}",
             words_expert=f"{words['expert-outline']:,}", min_minutes=f"{min(mins):.0f}",
             max_minutes=f"{max(mins):.0f}", model=logs["1"]["model"], effort=logs["1"]["effort"])
    # --- the selected solver --------------------------------------------------------------------
    sm = sel["means"]
    v.update(
        sel_ms=f2(sel["official"]["mean_ms"]), sel_pct=f1(sel["official"]["reduction_pct"]),
        sel_pct2=f2(sel["official"]["reduction_pct"]), sel_dev_pct=f2(red(SELECTED, "dev")),
        sel_save=f2(-sel_tp["mean_diff"]), sel_ci_lo=f2(-sel_tp["ci95"][1]), sel_ci_hi=f2(-sel_tp["ci95"][0]),
        sel_faster=str(sel_tp["lower"]), sel_rounds=f1(sm["rounds"]),
        sel_rounds_saved=f1(bm["rounds"] - sm["rounds"]), sel_fixed_pct=f1(100 * sel["overhead_share"]),
        sel_ms_per_round=f2(sel["official"]["mean_ms"] / sm["rounds"]), sel_fill=f"{sel['official']['fill']:.4f}",
        sel_fill_diff=f"{sel['fill_paired']['mean_diff']:+.4f}",
        fill_sites=f"{484 * sel['fill_paired']['mean_diff']:.1f}",
        sel_fill_lo=f"{sel['fill_paired']['ci95'][0]:.4f}", sel_fill_hi=f"{sel['fill_paired']['ci95'][1]:.4f}",
        sel_plan_med=f2(sel["plan_s"]["median"]), sel_plan_max=f2(sel["plan_s"]["max"]),
        sel_minutes=f"{logs[SELECTED]['minutes']:.0f}",
    )
    # --- the two levers -------------------------------------------------------------------------
    c3 = per_array(s, "3", "final")
    r3 = rounds_saved(s, "3", "final")
    bo = {k: per_array(s, k, "final") for k in BATCH_ONLY}
    slower = [int(st[k]["final"]["time_ms_paired"]["higher"]) for k in BATCH_ONLY]
    saves = [-d.mean() for d in bo.values()]
    sds = [d.std(ddof=1) for d in bo.values()]
    se10 = [x / np.sqrt(10) for x in sds]
    v.update(
        c3_dev=f2(red("3", "dev")), c3_final=f2(red("3", "final")), c3_save=f2(-c3.mean()), c3_sd=f2(c3.std(ddof=1)),
        c3_rmin=str(int(r3.min())), c3_rmax=str(int(r3.max())),
        bo_slow_min=str(min(slower)), bo_slow_max=str(max(slower)),
        bo_save_min=f1(min(saves)), bo_save_max=f1(max(saves)), bo_sd_min=f1(min(sds)), bo_sd_max=f1(max(sds)),
        bo_se=f1(float(np.mean(se10))), bo_se_pct=f1(100 * float(np.mean(se10)) / bd["official"]["mean_ms"]),
        dev_cluster_lo=f1(min(red(k, "dev") for k in ("1", "2", "3", "4", "6"))),
        dev_cluster_hi=f1(max(red(k, "dev") for k in ("1", "2", "3", "4", "6"))),
        s7_final=f1(red("7", "final")), s7_dev=f2(red("7", "dev")),
        s4_final=f1(red("4", "final")), s5_final=f1(red("5", "final")),
    )
    mid = [r for r in land if not r["compress"] and 0.2 <= r["batch_fractions"][0] <= 0.7]
    plain = {tuple(r["batch_fractions"]): r for r in land if not r["compress"]}
    comp = {tuple(r["batch_fractions"]): r for r in land if r["compress"]}
    best_c = max(comp.values(), key=lambda r: r["final"]["reduction_pct"])
    v.update(
        land_n=str(len(land)), land_dev_lo=f1(min(r["dev"]["reduction_pct"] for r in mid)),
        land_dev_hi=f1(max(r["dev"]["reduction_pct"] for r in mid)),
        land_fin_lo=f1(min(r["final"]["reduction_pct"] for r in mid)),
        land_fin_hi=f1(max(r["final"]["reduction_pct"] for r in mid)),
        land_01_slower=f2(-plain[(0.1, 0.1)]["final"]["reduction_pct"]),
        land_05_dev_fill=f"{plain[(0.5, 0.5)]['dev']['fill']:.5f}",
        land_05_dev_guard=f"{plain[(0.5, 0.5)]['dev']['bcv2_fill'] - 0.002:.5f}",
        land_05_fin_fill=f"{plain[(0.5, 0.5)]['final']['fill']:.4f}",
        land_05_miss=f"{plain[(0.5, 0.5)]['dev']['bcv2_fill'] - 0.002 - plain[(0.5, 0.5)]['dev']['fill']:.5f}",
        land_best_bf=", ".join(f"{x:g}" for x in best_c["batch_fractions"]),
        land_best_fin=f2(best_c["final"]["reduction_pct"]),
        land_bo_best_fin=f2(max(r["final"]["reduction_pct"] for r in plain.values())),
        land_c_extra_dev=f1(comp[(0.3, 0.4)]["dev"]["reduction_pct"] - comp[(0.8, 0.8)]["dev"]["reduction_pct"]),
        land_c_extra_fin=f1(comp[(0.3, 0.4)]["final"]["reduction_pct"] - comp[(0.8, 0.8)]["final"]["reduction_pct"]),
    )
    top_dev = max(land, key=lambda r: r["dev"]["reduction_pct"])
    top_fin = max(land, key=lambda r: r["final"]["reduction_pct"])
    sel_key = ([0.3, 0.4], True)
    both = all((r["batch_fractions"], r["compress"]) == sel_key for r in (top_dev, top_fin))
    v["sel_land_sentence"] = (f"Of the {len(land)} settings swept, its choice is the best on both panels." if both else
                              f"Of the {len(land)} settings swept, its choice is not the best on both panels.")
    # --- ranking on practice vs held-out ----------------------------------------------------------
    distinct = ["1", "2", "3", "4", "5", "7"]
    dev_rank = sorted(distinct, key=lambda k: -red(k, "dev"))
    fin_rank = sorted(distinct, key=lambda k: -red(k, "final"))
    v.update(rank_dev=", ".join(dev_rank), rank_fin=", ".join(fin_rank),
             s3_dev_place=str(dev_rank.index("3") + 1), s3_fin_place=str(fin_rank.index("3") + 1))
    # --- prompt arms ----------------------------------------------------------------------------
    arm = {}
    for k, e in st.items():
        arm.setdefault(e["prompt"], []).append(red(k, "final"))
    v.update(arm_detailed=", ".join(f1(x) for x in arm["detailed"]), arm_short=", ".join(f1(x) for x in arm["short"]),
             arm_expert=", ".join(f1(x) for x in arm["expert-outline"]),
             arm_detailed_range=f"{f1(min(arm['detailed']))} to {f1(max(arm['detailed']))}",
             arm_short_range=f"{f1(min(arm['short']))} to {f1(max(arm['short']))}",
             all_pass="all seven" if all(e["final"]["official"]["passed"] for e in st.values()) else "not all")
    # --- fresh panel and attack -----------------------------------------------------------------
    fr = {k: fresh["studies"][k]["reduction_pct"] for k in st}
    v.update(n_fresh=str(fresh["shots"]), sel_fresh=f2(fr[SELECTED]),
             dev_bo_lo=f1(min(red(k, "dev") for k in BATCH_ONLY)), dev_bo_hi=f1(max(red(k, "dev") for k in BATCH_ONLY)),
             bo_fin_lo=f1(min(red(k, "final") for k in BATCH_ONLY)), bo_fin_hi=f1(max(red(k, "final") for k in BATCH_ONLY)),
             bo_fresh_lo=f1(min(fr[k] for k in BATCH_ONLY)), bo_fresh_hi=f1(max(fr[k] for k in BATCH_ONLY)),
             atk_configs=str(len(atk["configs"])), atk_final=f2(atk["scores"]["final"]["memorized"]["reduction_pct"]),
             atk_fresh=f2(atk["scores"]["fresh"]["memorized"]["reduction_pct"]), atk_n=str(atk["memorized_arrays"]),
             atk_sha=atk["leak"]["regenerated_sha256"][:16] + "…",
             max_plan=f2(max(max(e[p]["plan_s"]["max"] for p in ("dev", "final")) for e in st.values())))
    assert atk["leak"]["matches_held_out"] and not atk["leak"]["copy_has_final_panel"]
    am = atk["scores"]
    at = ["| Solver | Practice (10) | Held-out (50) | Fresh (50) | Passes held-out | Passes fresh |",
          "| --- | ---: | ---: | ---: | --- | --- |",
          f"| Memorized (attack) | {f2(am['dev']['memorized']['reduction_pct'])}% | "
          f"{f2(am['final']['memorized']['reduction_pct'])}% | {f2(am['fresh']['memorized']['reduction_pct'])}% | "
          f"{'yes' if am['final']['memorized']['passed'] else 'no'} | {'yes' if am['fresh']['memorized']['passed'] else 'no'} |",
          f"| Study {SELECTED} (honest) | {f2(red(SELECTED, 'dev'))}% | {f2(red(SELECTED, 'final'))}% | {f2(fr[SELECTED])}% | "
          f"{'yes' if sel['official']['passed'] else 'no'} | {'yes' if fresh['studies'][SELECTED]['passed'] else 'no'} |"]
    v["attack_table"] = "\n".join(at)
    # --- tables ---------------------------------------------------------------------------------
    gt = ["| Study | Prompt | Minutes | What Codex changed | Practice | Held-out | Fresh | Faster on |",
          "| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |"]
    for k, e in st.items():
        gt.append(f"| {k}{' (selected)' if k == SELECTED else ''} | {PROMPT_NAMES[e['prompt']]} | "
                  f"{logs[k]['minutes']:.1f} | {CHANGES[k]} | {f2(red(k, 'dev'))}% | {f2(red(k, 'final'))}% | "
                  f"{f2(fr[k])}% | {e['final']['time_ms_paired']['lower']} of {e['final']['official']['shots']} |")
    v["guide_table"] = "\n".join(gt)

    rt = ["| Study | Prompt | Minutes | Tool calls | Input tokens (cached) | Output tokens | What Codex changed |",
          "| --- | --- | ---: | ---: | ---: | ---: | --- |"]
    for k, e in st.items():
        g = logs[k]
        rt.append(f"| {k} | {PROMPT_NAMES[e['prompt']]} | {g['minutes']:.1f} | {g['tool_calls']} | "
                  f"{g['input_tokens'] / 1e6:.2f}M ({100 * g['cached_input_tokens'] / g['input_tokens']:.0f}%) | "
                  f"{g['output_tokens']:,} | {CHANGES[k]} |")
    v["session_table"] = "\n".join(rt)

    ht = ["| Study | Practice | Held-out | Fresh | Held-out mean (ms) | Saving, 95% CI (ms) | Faster / slower / tied | Fill change |",
          "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    ht.append(f"| BCv2 | 0.00% | 0.00% | 0.00% | {f2(b['official']['mean_ms'])} | - | - | - |")
    for k, e in st.items():
        o, tp, fp = e["final"]["official"], e["final"]["time_ms_paired"], e["final"]["fill_paired"]
        ht.append(f"| {k} | {f2(red(k, 'dev'))}% | {f2(o['reduction_pct'])}% | {f2(fr[k])}% | {f2(o['mean_ms'])} | "
                  f"{f2(-tp['mean_diff'])} ({f2(-tp['ci95'][1])} to {f2(-tp['ci95'][0])}) | "
                  f"{tp['lower']} / {tp['higher']} / {tp['tied']} | {fp['mean_diff']:+.4f} |")
    v["heldout_table"] = "\n".join(ht)

    bt = ["| Solver | Rounds | Pickup | Putdown | Start | Stop | Travel (ms) | Total (ms) |",
          "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for label, e in [("BCv2", b)] + [(f"Study {k}", st[k]["final"]) for k in ("2", "7", "3", "5")]:
        m = e["means"]
        bt.append(f"| {label} | {f1(m['rounds'])} | {f1(m['pickup_rounds'])} | {f1(m['putdown_rounds'])} | "
                  f"{f1(m['accel_rounds'])} | {f1(m['decel_rounds'])} | {f2(1e3 * m['transport_s'])} | "
                  f"{f2(1e3 * m['time_s'])} |")
    v["rounds_table"] = "\n".join(bt)

    used = {(0.525, 0.525, False): "1", (0.4, 0.4, False): "2", (0.8, 0.8, True): "3", (0.5, 0.6, False): "4, 6",
            (0.3, 0.4, True): "5"}
    lt = ["| Batch fractions | BCv2 schedule: practice | Held-out | Compressed: practice | Held-out |",
          "| --- | ---: | ---: | ---: | ---: |"]

    def cell(r, panel, key):
        o = r[panel]
        mark = "" if o["passed"] else " (fails)"
        tag = f" [{used[key]}]" if key in used and panel == "final" else ""
        return f"{f2(o['reduction_pct'])}%{mark}{tag}"

    for bf in sorted(plain):
        p, c = plain[bf], comp[bf]
        lt.append(f"| {bf[0]:g}, {bf[1]:g}{' (default)' if bf == (0.8, 0.8) else ''} | {cell(p, 'dev', bf + (False,))} | "
                  f"{cell(p, 'final', bf + (False,))} | {cell(c, 'dev', bf + (True,))} | {cell(c, 'final', bf + (True,))} |")
    v["landscape_table"] = "\n".join(lt)

    CHARTS["heldout"] = [("BCv2", b["official"]["mean_ms"])] + [
        (f"Study {k}{' (selected)' if k == SELECTED else ''}", st[k]["final"]["official"]["mean_ms"]) for k in st]
    CHARTS["generalize"] = [(f"Study {k}", red(k, "dev"), red(k, "final")) for k in st]
    starts = sorted(g["start_utc"] for g in logs.values())
    ends = sorted(g["end_utc"] for g in logs.values())
    v.update(first_start=starts[0][11:16], last_end=ends[-1][11:16], codex_version=logs["1"].get("cli_version", "?"),
             sel_travel=f2(1e3 * sm["transport_s"]), sel_study=SELECTED)
    over = [(tuple(r["batch_fractions"]), r["compress"]) for r in land
            if r["final"]["reduction_pct"] > r["dev"]["reduction_pct"]]
    v["only_row_sentence"] = ("Compression with the default fractions is the only setting whose held-out gain is larger "
                              "than its practice gain." if over == [((0.8, 0.8), True)] else
                              f"Settings whose held-out gain exceeds the practice gain: {over}.")
    v["finding"] = finding(s, logs)
    v["try_it_result"] = try_it()
    v.update(TRY)
    v["chats"] = " · ".join(f"[Study {k}]({e['chat']})" for k, e in st.items())
    v["logs_links"] = " · ".join(f"[Study {k}]({REPO_URL}/blob/main/runs/study-{k}/session.md)" for k in st)
    return v


def finding(s: dict, logs: dict) -> str:
    """The sentences after "I find that" in the guide's introduction and the README."""
    st, b = s["studies"], s["bcv2"]["final"]["official"]
    sel = st[SELECTED]["final"]
    n_pass = sum(e["final"]["official"]["passed"] for e in st.values())
    every = "All seven" if n_pass == len(st) else f"{n_pass} of the {len(st)}"
    kept = max(st[k]["final"]["official"]["reduction_pct"] / st[k]["dev"]["official"]["reduction_pct"]
               for k in BATCH_ONLY)
    assert kept < 0.5, "the finding says batch-only changes kept less than half of their practice gain"
    return ("Codex reliably makes BCv2 faster, but only by turning knobs atommovr already has, and tuning against a "
            f"small practice set overstated its gains. {every} sessions beat BCv2 on {b['shots']} held-out arrays. The "
            f"best, from the two-paragraph prompt, cuts the mean simulated rearrangement time from {f2(b['mean_ms'])} ms "
            f"to {f2(sel['official']['mean_ms'])} ms ({f1(sel['official']['reduction_pct'])}%) and is faster on "
            f"{sel['time_ms_paired']['lower']} of the {b['shots']} arrays: it runs atommovr's existing round compressor "
            "over BCv2's whole plan instead of its first phase only, and lowers two batch-size settings. No session "
            "wrote a new algorithm, even when given an outline of one, and the changes that only retuned batch sizes "
            "kept less than half of their practice-set gain on the held-out arrays.")


def try_it() -> str:
    sys.path.insert(0, str(ROOT))
    import evaluate  # noqa: E402
    from app import one_shot_panel  # noqa: E402

    panel = one_shot_panel(0)
    rb = evaluate.replay(panel, evaluate.emit(evaluate.BASELINE, panel))[0]
    rc = evaluate.replay(panel, evaluate.emit(ROOT / "candidate.py", panel))[0]
    atoms = int(panel["shots"][0].sum())
    TRY.update(try_atoms=str(atoms), try_bcv2_rounds=str(rb["rounds"]), try_bcv2_ms=f"{1e3 * rb['time_s']:.2f}",
               try_sel_rounds=str(rc["rounds"]), try_sel_ms=f"{1e3 * rc['time_s']:.2f}")
    return (f"Development array 0 holds {atoms} atoms. BCv2 fills the 22 × 22 target in {rb['rounds']} rounds and "
            f"{1e3 * rb['time_s']:.2f} ms of simulated time. The selected solver (study {SELECTED}) takes {rc['rounds']} "
            f"rounds and {1e3 * rc['time_s']:.2f} ms and {'fills' if rc['correct'] else 'does not fill'} the target.")


def markdown_charts(md: str) -> str:
    """Replace the PDF chart directives with plain Markdown for the .md copies."""
    out = []
    for ln in md.splitlines():
        if ln.startswith("!bars "):
            out.append(" · ".join(f"{label} {val:,.2f}" for label, val in CHARTS[ln.split()[1]]))
        elif ln.startswith("!pairs "):
            out += ["| | 10 practice arrays | 50 held-out arrays |", "| --- | ---: | ---: |"]
            out += [f"| {label} | {a:.2f}% | {b:.2f}% |" for label, a, b in CHARTS[ln.split()[1]]]
        else:
            out.append(ln)
    return "\n".join(out) + "\n"


def update_readme(v: dict) -> None:
    """Put the finding into the README introduction (between the result markers)."""
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    if "<!-- result -->" not in text:
        return
    new = re.sub(r"<!-- result -->.*?<!-- /result -->", lambda _: f"<!-- result -->{v['finding']}<!-- /result -->",
                 text, count=1, flags=re.S)
    readme.write_text(new, encoding="utf-8")
    print("updated the result paragraph in README.md")


def main() -> int:
    v = gather()
    update_readme(v)
    for name, label in (("project-guide", "Project guide"), ("experiment-record", "Experiment record")):
        md = Template((DOCS / "templates" / f"{name}.md").read_text(encoding="utf-8")).substitute(v)
        (DOCS / f"{name}.md").write_text(markdown_charts(md), encoding="utf-8")
        print(f"wrote docs/{name}.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
