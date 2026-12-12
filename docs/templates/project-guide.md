# Tweezer Sort
> Fill an atom array in less simulated time than atommovr's newest algorithm.
A well-known problem in the neutral atom physics community is resorting atoms in real time using optical tweezers. Optical tweezers, which are tightly confined beams of laser light, trap atoms at the point of highest intensity using the optical dipole force. Tweezers are typically generated using acousto-optic deflectors (AODs), which impose a set of hardware constraints on possible atom movements. Mainly, tweezers made with AODs tend to suffer from optical aberration that worsens the faster a tweezer is moved. This produces a hard 'speed limit' on how fast atoms may be moved, limiting the processing time of devices such as neutral atom quantum computers. Additional constraints are added to possible moves. For example, a pair of AODs can only move a full N×M grid of tweezers at any given time, one tweezer at every crossing of a row tone and a column tone. In architectures involving large numbers of atoms, this limitation forces algorithms to carefully consider the potential to disturb neighboring atoms during resortment.
I have worked on this problem from both the hardware and the algorithm side. At Berkeley, in Dan Stamper-Kurn's group, I co-invented a four-AOD tweezer design (the 3D-AODL, patent pending) that corrects the astigmatism a chirped AOD imposes on a moving tweezer. Since then I have written my own compaction solvers, in which every switch between a row move and a column move costs a newly programmed waveform.
In this task, I test the performance of Codex using the atommovr repository. The atommovr repository provides benchmarks for the quality of a resortment algorithm, and also provides a good simulation environment for testing the performance of new algorithms. I find that $finding
## Start with something people already use
atommovr (Bernien lab, commit cca2553, MIT license) simulates rearrangement with acousto-optic deflectors and ships benchmarked algorithms. Its newest single-species algorithm, BCv2 (Balance and Compact, upgraded in May 2026 and recommended by its authors), is the starting policy. The only model-written decision is the move list for one loaded array. The repository URL, commit, package hash and upstream license live in vendor/. The course application and its starting policy wrapper are new.
## Turn the tradeoff into a number
Replay every move list on the unmodified simulator with the paper's timing and compare mean simulated time with BCv2 on the same arrays. Any reduction counts, but every array must end with all 484 target sites filled, loss under 0.5% pickup and putdown failure must not grow, and each array must be planned within 10 s.
A pickup or putdown costs 200 µs, starting or stopping a tone 12.5 µs, and each 5 µm step 25 µs. One atom moved six sites in one straight run takes 575 µs; released after every step it takes 2,700 µs. On the development arrays BCv2 averages 57.8 ms over 132 rounds, and 94% of that time is pickup, putdown, acceleration and deceleration.
## Try it locally
Open the repository in Cursor. Use Python 3.11 or newer with numpy and scipy from its terminal (pip install -r requirements.txt). No dataset download or model account is needed to run the example.
`python app.py 0`
$try_it_result
## Reserved mean rearrangement time (ms)
BCv2 $bcv2_ms · Selected $selected_ms
---
# From objective to portfolio claim
## Write the contract first
$objective
## Plan with the model
Most of BCv2's time is per-round overhead, not travel: any round that picks up or puts down an atom pays 400 µs, whatever it carries. A faster plan therefore needs fewer rounds that start or end transport, by moving more atoms per round and by holding tones on between steps instead of releasing atoms, while never letting a tone crossing carry a stray atom onto an occupied site. A second design you could investigate follows.
Minimize total atom travel with an optimal assignment, such as Hungarian matching. That shortens paths, but travel is only 6% of the time here, and serial moves multiply pickups, so it optimizes the wrong term of this cost model.
## Hand off one decision
In a clean copy of the starting policy, ask Codex once, with no tools, to name the edge case that could make a plausible patch fail, and save its plan. Give a fresh Codex session the objective, the saved plan, the editable candidate.py, the development check and a 20-minute stop. The experiment record links the exact inputs used here.
## Inspect the evidence
$evidence Plain sessions passed $plain_passes/2, and the plan-assisted session passed $assisted_passes/1. The unchanged BCv2 policy and the plain model are two different baselines.
`python verify.py` reproduces the saved outcomes. `python score.py` evaluates the selected candidate and exits 1 if it misses the target.
## Where the claim ends
The simulator does not limit how many deflector tones run at once, does not model trap depth falling as tones are added, and does not model heating while an atom rides a moving tweezer, so a plan can be legal here and doubtful in a lab. Times use the paper's parameters on 30 × 30 arrays at 60% loading only. Three sessions cannot separate the effect of planning from chance. Add tone-count and trap-depth limits from real deflector hardware, then freeze fresh arrays before a new comparison.
~ [Repository, source code and second PDF]($repo_url)   |   [Machine-readable results]($repo_url/blob/main/research/results.json)
