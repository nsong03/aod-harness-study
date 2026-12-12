# Tweezer Sort

A well-known problem in the neutral atom physics community is resorting atoms in real time using optical tweezers. Optical tweezers, which are tightly confined beams of laser light, trap atoms at the point of highest intensity using the optical dipole force. Tweezers are typically generated using acousto-optic deflectors (AODs), which impose a set of hardware constraints on possible atom movements. Mainly, tweezers made with AODs tend to suffer from optical aberration that worsens the faster a tweezer is moved. This produces a hard 'speed limit' on how fast atoms may be moved, limiting the processing time of devices such as neutral atom quantum computers. Additional constraints are added to possible moves. For example, a pair of AODs can only move a full N×M grid of tweezers at any given time, one tweezer at every crossing of a row tone and a column tone. In architectures involving large numbers of atoms, this limitation forces algorithms to carefully consider the potential to disturb neighboring atoms during resortment.

In this task, I test the performance of Codex using the atommovr repository. The atommovr repository provides benchmarks for the quality of a resortment algorithm, and also provides a good simulation environment for testing the performance of new algorithms. I find that <!-- result -->all seven Codex sessions produced a solver that beats BCv2 on 50 held-out arrays, but none of them wrote a new algorithm: every solver is BCv2 with one or two of atommovr's existing settings changed. The best, from the two-paragraph prompt, cuts the mean simulated rearrangement time from 55.23 ms to 48.05 ms (13.0%) and is faster on 50 of the 50 arrays. It gets there by running a round compressor that atommovr already ships over BCv2's whole schedule and by lowering two batch-size settings. Gains from retuning batch sizes alone shrank by half or more between the 10 practice arrays and the held-out arrays, while the compressor's gain held.<!-- /result -->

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

| Study | Prompt | What Codex changed | Practice | Held-out |
| --- | --- | --- | ---: | ---: |
| 1 | Detailed | BCv2 batch fractions 0.525, 0.525 | 7.66% | 2.26% |
| 2 | Detailed | BCv2 batch fractions 0.4, 0.4 | 9.01% | 4.26% |
| 3 | Detailed | atommovr's round compressor over BCv2's whole schedule | 7.67% | 8.09% |
| 4 | Short | BCv2 batch fractions 0.5, 0.6 | 8.57% | 2.98% |
| 5 (selected) | Short | Batch fractions 0.3, 0.4 plus the compressor | 15.87% | 13.01% |
| 6 | Expert | Batch fractions 0.5, 0.6 (same as study 4) | 8.57% | 2.98% |
| 7 | Expert | Its own round merger, at most five merges | 3.32% | 3.28% |

Percentages are reductions in mean simulated time against BCv2. `candidate.py` is study 5's file, unchanged.

## Files

- `runs/study-N/`: each session's `candidate.py` and its complete session log (`session.md`), converted from the Codex app's own log by `research/codex_logs.py`.
- `research/rescore.py` → `research/sessions.json`: the independent rescore, with per-array times, rounds, overhead counts and fill.
- `research/landscape.py` → `research/landscape.json`: a sweep of the two settings the sessions used, run afterwards as analysis.
- `docs/build_docs.py`: fills both documents from those files and renders the PDFs.
- `study_eval/`, `evaluate.py`, `score.py`: the frozen evaluator. `vendor/`: the pinned atommovr source and its license.

## Contribution

The course materials, evaluator and analysis were prepared with AI assistance. The seven solvers are saved foundation-model outputs. This repository adds a teaching application and evaluator to a pinned external library. The simulator does not limit how many deflector tones run at once and does not model trap depth or heating, so a time measured here is a simulated rearrangement time, not a lab result. The arrays cover one size and loading fraction.
