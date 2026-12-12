# Tweezer Sort

A well-known problem in the neutral atom physics community is resorting atoms in real time using optical tweezers. Optical tweezers, which are tightly confined beams of laser light, trap atoms at the point of highest intensity using the optical dipole force. Tweezers are typically generated using acousto-optic deflectors (AODs), which impose a set of hardware constraints on possible atom movements. Mainly, tweezers made with AODs tend to suffer from optical aberration that worsens the faster a tweezer is moved. This produces a hard 'speed limit' on how fast atoms may be moved, limiting the processing time of devices such as neutral atom quantum computers. Additional constraints are added to possible moves. For example, a pair of AODs can only move a full N×M grid of tweezers at any given time, one tweezer at every crossing of a row tone and a column tone. In architectures involving large numbers of atoms, this limitation forces algorithms to carefully consider the potential to disturb neighboring atoms during resortment.

I have worked on this problem from both the hardware and the algorithm side. At Berkeley, in Dan Stamper-Kurn's group, I co-invented a four-AOD tweezer design (the 3D-AODL, patent pending) that corrects the astigmatism a chirped AOD imposes on a moving tweezer. Since then I have written my own compaction solvers, in which every switch between a row move and a column move costs a newly programmed waveform.

In this task, I test the performance of Codex using the atommovr repository. The atommovr repository provides benchmarks for the quality of a resortment algorithm, and also provides a good simulation environment for testing the performance of new algorithms. I find that <!-- result -->(TBD).<!-- /result -->

[Project guide (PDF)](docs/project-guide.pdf) · [Experiment record (PDF)](docs/experiment-record.pdf) · [Every actual prompt and reply](runs/) · [Complete scores](research/results.json)

## Try it in Cursor's terminal

Use Python 3.11+ with the packages in `requirements.txt` (`pip install -r requirements.txt`). No network, model key or dataset download is needed.

```sh
python check_example.py
python verify.py
python score.py
```

The last command exits 1 if the selected implementation misses the frozen target. The verification command succeeds when the recorded measurements reproduce, including a recorded miss; it rescores every saved candidate on the 50 reserved arrays and takes a few minutes. `python app.py 0` shows BCv2 and the selected policy on one development array.

## Study design

A neutral-atom array is loaded at 60% on a 30 × 30 grid and must be sorted into a gap-free 22 × 22 block with acousto-optic deflector moves. Every move list is replayed on the unmodified simulator from [atommovr](https://github.com/bernienlab/atommovr) (commit `cca2553`, MIT) with the paper's timing, and the target is any reduction in mean simulated time against BCv2, the repository's newest benchmarked algorithm, with every array filled and no extra loss under noise. One planning call, then three fresh 20-minute Codex sessions: two plain and one with the saved planning note. See [the frozen contract](brain/objective.md), [selection protocol](brain/protocol.md), [upstream source and license](vendor/) and [recorded model runner](research/trials.py). The `study-start` tag fixes the starting code and evaluator. Selection uses the 10 development arrays only; the 50 reserved arrays are scored once, after the candidates and the selection are committed.

## Running the study

The runner needs Windows or macOS/Linux with Codex CLI signed in (`codex login`). On Windows, `run_setup.cmd` creates `.venv`, installs the packages, fetches the reading packet, runs the checks and reports whether Codex is signed in. Use the `.venv` Python for every command below.

1. Check the agent setup: `python research/trials.py --smoke` (one short Codex request; it must print `SMOKE TEST PASS`).
2. Write the model and reasoning effort on the first two lines of `brain/protocol.md`, then commit, tag and push: `git commit -am "Freeze model and reasoning effort"`, `git tag study-start`, `git push --follow-tags`.
3. Run the trials: `python research/trials.py --model MODEL --effort EFFORT`. It takes a little over an hour and must not be interrupted; keep the computer awake. Session workspaces go to `~/tweezer-sort-sessions`, outside this repository.
4. Read `runs/*/reply.txt` and `runs/*/audit.json`, then `python research/select.py`, and commit everything it lists as "Freeze three model outputs and select implementation on development data".
5. `python research/final.py`, then `python verify.py`.
6. Write two or three sentences on what the selected `candidate.py` changes in `docs/notes/selected-change.md`, run `python docs/build_docs.py`, read both guides, and commit and push as "Publish verified run records, student guides and offline replay".

## Contribution

The course materials, evaluator and runner were prepared with AI assistance. The selected implementation, if any session passes, is a saved foundation-model response. This repository adds a teaching application and evaluator to a pinned external library. The simulator does not limit how many deflector tones run at once and does not model trap depth or heating, so a time measured here is a simulated rearrangement time, not a lab result. The arrays cover one size and loading fraction.
