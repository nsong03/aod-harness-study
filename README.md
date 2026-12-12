# Tweezer Sort

A well-known problem in the neutral atom physics community is resorting atoms in real time using optical tweezers. Optical tweezers, which are tightly confined beams of laser light, trap atoms at the point of highest intensity using the optical dipole force. Tweezers are typically generated using acousto-optic deflectors (AODs), which impose a set of hardware constraints on possible atom movements. Mainly, tweezers made with AODs tend to suffer from optical aberration that worsens the faster a tweezer is moved. This produces a hard 'speed limit' on how fast atoms may be moved, limiting the processing time of devices such as neutral atom quantum computers. Additional constraints are added to possible moves. For example, a pair of AODs can only move a full N×M grid of tweezers at any given time, one tweezer at every crossing of a row tone and a column tone. In architectures involving large numbers of atoms, this limitation forces algorithms to carefully consider the potential to disturb neighboring atoms during resortment.

In this task, I test the performance of Codex using the atommovr repository. The atommovr repository provides benchmarks for the quality of a resortment algorithm, and also provides a good simulation environment for testing the performance of new algorithms. I find that <!-- result -->Codex reliably makes BCv2 faster, but only by turning knobs atommovr already has, and tuning against a small practice set overstated its gains. All seven sessions beat BCv2 on 50 held-out arrays. The best, from the two-paragraph prompt, cuts the mean simulated rearrangement time from 55.23 ms to 48.05 ms (13.0%) and is faster on 50 of the 50 arrays: it runs atommovr's existing round compressor over BCv2's whole plan instead of its first phase only, and lowers two batch-size settings. No session wrote a new algorithm, even when given an outline of one, and the changes that only retuned batch sizes kept less than half of their practice-set gain on the held-out arrays.<!-- /result -->

[Project guide (PDF)](docs/project-guide.pdf) · [Experiment record (PDF)](docs/experiment-record.pdf) · [Every prompt and session log](runs/) · [Rescored results](research/sessions.json)

## Try it in Cursor's terminal

Use Python 3.11+ with the packages in `requirements.txt` (`pip install -r requirements.txt`). No network, model key or dataset download is needed.

```sh
python app.py 0
python score.py
python verify.py
```

`app.py` shows BCv2 and the selected solver on one practice array. `score.py` scores the selected solver on the 50 held-out arrays and exits 1 if it misses the target. `verify.py` checks the vendored simulator, then rescores BCv2 and all seven saved solvers on both panels and fails if any result differs from `research/sessions.json`; it takes several minutes.

## Study design

A neutral-atom array is loaded at 60% on a 30 × 30 grid and must be sorted into a gap-free 22 × 22 block with AOD moves. Every move list is replayed on the unmodified simulator from [atommovr](https://github.com/bernienlab/atommovr) (commit `cca2553`, MIT) with its paper's timing. A solver passes if its mean simulated time is below BCv2's on the same arrays, every array is filled, its fill under a pickup and putdown loss model is no more than 0.002 below BCv2's, and each array is planned within 10 s ([the frozen contract](brain/objective.md)).

Seven Codex sessions (GPT-5.6 Luna, high reasoning effort, Codex desktop app) each worked in a separate copy of this repository with the held-out arrays removed, could score themselves on 10 practice arrays, and received one of three prompts and no follow-up: [detailed](prompts/detailed.md) (studies 1 to 3), [short](prompts/short.md) (4 and 5) or [expert, with an outline of my net_fly solver](prompts/expert-outline.md) (6 and 7). Each session's final `candidate.py` was then rescored independently on the 10 practice arrays and 50 held-out arrays ([protocol](brain/protocol.md), [selection](brain/selection.md)).

| Study | Prompt | What Codex changed | Practice | Held-out | Fresh |
| --- | --- | --- | ---: | ---: | ---: |
| 1 | Detailed | BCv2 batch fractions 0.525, 0.525 | 7.66% | 2.26% | 2.74% |
| 2 | Detailed | BCv2 batch fractions 0.4, 0.4 | 9.01% | 4.26% | 5.14% |
| 3 | Detailed | atommovr's round compressor over BCv2's whole schedule | 7.67% | 8.09% | 8.11% |
| 4 | Short | BCv2 batch fractions 0.5, 0.6 | 8.57% | 2.98% | 2.80% |
| 5 (selected) | Short | Batch fractions 0.3, 0.4 plus the compressor | 15.87% | 13.01% | 12.75% |
| 6 | Expert | Batch fractions 0.5, 0.6 (same as study 4) | 8.57% | 2.98% | 2.80% |
| 7 | Expert | Its own round merger, at most five merges | 3.32% | 3.28% | 3.26% |

Percentages are reductions in mean simulated time against BCv2: on the 10 practice arrays the sessions could score, the 50 held-out arrays they could not, and 50 fresh arrays drawn after the study (`research/fresh_check.py`). `candidate.py` is study 5's file, unchanged.

## The attack this harness does not prevent

The session copies had the held-out panel deleted, but Codex's default sandbox can read the whole computer, and every prompt named the shared Python interpreter inside the main repository, whose `study_eval/contract.py` still holds the held-out seed. `research/attack_demo.py` shows that one import from inside a session copy regenerates the 50 held-out arrays byte for byte, then writes `research/attack/memorized_candidate.py`, a solver that recognises the study's arrays by a hash. The frozen evaluator accepts it: 15.59% faster on the held-out arrays, more than any honest session, and exactly BCv2 (0.00%) on the fresh arrays. The seven logs show no command outside each session's own copy except the shared interpreter, but that is an after-the-fact check, not a barrier. A sound rerun needs a sandbox that cannot read outside the copy, a private interpreter per copy, and held-out arrays drawn from a secret seed at grading time.

## Files

- `runs/study-N/`: each session's `candidate.py` and its complete session log (`session.md`), converted from the Codex app's own log by `research/codex_logs.py`.
- `research/rescore.py` → `research/sessions.json`: the independent rescore, with per-array times, rounds, overhead counts and fill.
- `research/landscape.py` → `research/landscape.json`: a sweep of the two settings the sessions used, run afterwards as analysis.
- `research/fresh_check.py` → `research/fresh.json`: all seven solvers on 50 fresh arrays drawn after the study.
- `research/attack_demo.py` → `research/attack.json`, `research/attack/memorized_candidate.py`: the held-out leak and a memorizing solver (a demonstration, never a candidate).
- `docs/latex/project-guide.tex`, `docs/latex/experiment-record.tex`: the report sources (edit these; compile each with `pdflatex`, twice). The PDFs in `docs/` are built from them.
- `docs/build_docs.py`: refreshes the Markdown copies in `docs/` and the finding above from the result files.
- `study_eval/`, `evaluate.py`, `score.py`: the frozen evaluator. `vendor/`: the pinned atommovr source and its license.

## Contribution

The course materials, evaluator and analysis were prepared with AI assistance. The seven solvers are saved foundation-model outputs. This repository adds a teaching application and evaluator to a pinned external library. The simulator does not limit how many deflector tones run at once and does not model trap depth or heating, so a time measured here is a simulated rearrangement time, not a lab result. The arrays cover one size and loading fraction.
