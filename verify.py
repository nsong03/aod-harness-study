"""Reproduce every saved score without network access or a model account.

  python verify.py              (several minutes)
  python verify.py --fresh      (also rescores all seven on the 50 fresh arrays, ~4 more minutes)
  python verify.py --landscape  (also re-runs the 24-setting sweep, about 10 more minutes)

Checks the vendored atommovr against its pinned hash, runs the worked example, then
rescores BCv2 and each session's saved solver (runs/study-N/candidate.py) on the 10
practice arrays and the 50 held-out arrays with score.py, and fails if any official
result differs from research/sessions.json. Also checks that candidate.py is the
selected session's file, unchanged.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from check_example import check

ROOT = Path(__file__).resolve().parent
SELECTED = "5"


def score(path, dev=False):
    cmd = [sys.executable, "score.py", str(path)] + (["--dev"] if dev else [])
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=1800)
    data = json.loads(proc.stdout.splitlines()[0])
    assert proc.returncode == (0 if data["passed"] else 1), path
    return data


def vendored_hash():
    root = ROOT / "vendor" / "atommovr-cca2553" / "atommovr"
    h = hashlib.sha256()
    for p in sorted(root.rglob("*.py")):
        rel = p.relative_to(root).as_posix()
        if "__pycache__" in rel:
            continue
        h.update(rel.encode())
        h.update(p.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


if __name__ == "__main__":
    upstream = json.loads((ROOT / "vendor" / "upstream.json").read_text(encoding="utf-8"))
    assert vendored_hash() == upstream["package_sha256"], "vendored atommovr differs from vendor/upstream.json"
    check()
    record = json.loads((ROOT / "research" / "sessions.json").read_text(encoding="utf-8"))
    for panel, dev in (("dev", True), ("final", False)):
        assert score("baseline.py", dev) == record["bcv2"][panel]["official"], f"BCv2 {panel}"
    print("BCv2 reproduces on both panels.")
    for k, entry in record["studies"].items():
        file = ROOT / "runs" / f"study-{k}" / "candidate.py"
        for panel, dev in (("dev", True), ("final", False)):
            assert score(file, dev) == entry[panel]["official"], f"study {k} {panel}"
        o = entry["final"]["official"]
        print(f"study {k}: practice {entry['dev']['official']['reduction_pct']}%, held-out {o['reduction_pct']}%, "
              f"passed={o['passed']} (reproduced)")
    assert (ROOT / "candidate.py").read_bytes() == (ROOT / "runs" / f"study-{SELECTED}" / "candidate.py").read_bytes()
    assert score("candidate.py") == record["studies"][SELECTED]["final"]["official"]
    print(f"candidate.py is study {SELECTED}'s solver, unchanged, and reproduces.")
    if "--fresh" in sys.argv:
        sys.path.insert(0, str(ROOT))
        import evaluate as E
        from research.attack_demo import fresh_panel

        saved = json.loads((ROOT / "research" / "fresh.json").read_text(encoding="utf-8"))
        panel = fresh_panel()
        assert panel["sha256"] == saved["sha256"], "fresh panel differs"
        ref = E.reference(panel)
        for k, row in saved["studies"].items():
            got = E.summarize(E.replay(panel, E.emit(ROOT / "runs" / f"study-{k}" / "candidate.py", panel)), ref)
            assert got == row, f"study {k} fresh"
        print("All seven fresh-panel results reproduce.")
    if "--landscape" in sys.argv:
        saved = json.loads((ROOT / "research" / "landscape.json").read_text(encoding="utf-8"))
        sys.path.insert(0, str(ROOT))
        import tempfile

        import evaluate as E
        from research.landscape import TEMPLATE
        from study_eval import panels as P

        panels = {"dev": P.make_panel("dev"), "final": P.make_panel("final")}
        refs = {n: E.reference(p) for n, p in panels.items()}
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "policy.py"
            for row in saved:
                f.write_text(TEMPLATE.format(bf=row["batch_fractions"], compress=row["compress"]), encoding="utf-8")
                for n, p in panels.items():
                    assert E.summarize(E.replay(p, E.emit(f, p)), refs[n]) == row[n], (row["batch_fractions"], n)
        print(f"All {len(saved)} sweep settings reproduce.")
    print("Every saved result reproduces.")
