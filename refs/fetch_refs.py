"""Download the shared reading packet (arXiv PDFs) and extract plain text.

  python refs/fetch_refs.py

Run once on the machine that will host the campaigns. Both arms receive exactly
these files (copied into each workspace's refs/ by campaigns/new_campaign.py).
Text extraction uses pypdf (pip install pypdf); without it only PDFs are saved.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "packet"

PAPERS = [
    ("2508.02670", "atommovr: An open-source simulation framework for rearrangement in atomic arrays (Harle, Chen, Bao, Bernien; Quantum 10, 2177, 2026)"),
    ("2210.10364", "Accelerating the assembly of defect-free atomic arrays with maximum parallelisms (Wang et al.; Tetris algorithm; Phys. Rev. Applied 19, 054032, 2023)"),
    ("2209.08038", "Parallel assembly of arbitrary defect-free atom arrays with a multi-tweezer algorithm (Tian et al.; PSCA)"),
    ("2212.03047", "Parallel compression algorithm for fast preparation of defect-free atom arrays (Zhu, Long, Pu, Luo)"),
    ("2511.16303", "ATLAS: Efficient atom rearrangement for defect-free neutral-atom quantum arrays under transport loss (Savola, Paler)"),
    ("2403.12021", "A tweezer array with 6100 highly coherent atomic qubits (Manetsch et al.)"),
    ("2608.12021", "Efficient assembly of a defect-free quantum register of 1024 neutral-atom qubits (Sturm et al.)"),
]


def fetch(arxiv_id: str, dest: Path) -> None:
    url = f"https://arxiv.org/pdf/{arxiv_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "aod-harness-study/1.0 (course project)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    if not data.startswith(b"%PDF"):
        raise RuntimeError(f"{url} did not return a PDF")
    dest.write_bytes(data)


def extract_text(pdf: Path, txt: Path) -> bool:
    try:
        from pypdf import PdfReader
    except ImportError:
        return False
    reader = PdfReader(str(pdf))
    parts = []
    for i, page in enumerate(reader.pages):
        parts.append(f"\n\n===== page {i + 1} =====\n")
        parts.append(page.extract_text() or "")
    txt.write_text("".join(parts), encoding="utf-8")
    return True


def main() -> int:
    OUT.mkdir(exist_ok=True)
    index = []
    ok = True
    for aid, title in PAPERS:
        pdf = OUT / f"{aid}.pdf"
        txt = OUT / f"{aid}.txt"
        if not pdf.exists():
            try:
                print(f"downloading {aid} ...", flush=True)
                fetch(aid, pdf)
                time.sleep(3)  # be polite to arXiv
            except Exception as e:  # noqa: BLE001
                ok = False
                print(f"  FAILED: {e}. Download https://arxiv.org/pdf/{aid} manually to {pdf}")
                continue
        if not txt.exists() and not extract_text(pdf, txt):
            print("  (pip install pypdf to also extract text)")
        index.append({"arxiv": aid, "title": title, "pdf": pdf.name,
                      "txt": txt.name if txt.exists() else None,
                      "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest()})
    (OUT / "INDEX.json").write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8")
    lines = ["# Reading packet (identical for every campaign)\n"]
    for e in index:
        lines.append(f"- `{e['pdf']}`" + (f" / `{e['txt']}`" if e["txt"] else "") + f": {e['title']}. arXiv:{e['arxiv']}")
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(index)}/{len(PAPERS)} papers in {OUT}")
    return 0 if ok and len(index) == len(PAPERS) else 1


if __name__ == "__main__":
    sys.exit(main())
