# Session records

Each folder holds the `candidate.py` one Codex session left in its copy of the repository (the file that was scored), `prompt.txt` (the exact prompt), `reply.txt` (Codex's final message), `call.json` (model, reasoning effort, times, tool calls and reported tokens) and `session.md`, the complete session converted from the Codex desktop app's own log by `research/codex_logs.py`: the prompt, every message from Codex and every command it ran, with long outputs shortened. The prompts themselves are in [`prompts/`](../prompts/). All sessions used gpt-5.6-luna at high reasoning effort and received no follow-up.

The shared chat pages of studies 5 to 7 were captured while those sessions were still running and stop after the first lines; `session.md` is the complete record for every study.

| Study | Prompt | Minutes | Tool calls | What Codex changed | Practice | Held-out | Shared chat | Log |
| --- | --- | ---: | ---: | --- | ---: | ---: | --- | --- |
| 1 | [Detailed](../prompts/detailed.md) | 6.5 | 20 | Batch fractions 0.525, 0.525 | 7.66% | 2.26% | [chat](https://chatgpt.com/s/cx_6b1cbcf01c948191a9c50d859265ae93) | [session.md](study-1/session.md) |
| 2 | [Detailed](../prompts/detailed.md) | 8.5 | 25 | Batch fractions 0.4, 0.4 | 9.01% | 4.26% | [chat](https://chatgpt.com/s/cx_6b1cbd0425f88191b78bda3620fcf098) | [session.md](study-2/session.md) |
| 3 | [Detailed](../prompts/detailed.md) | 3.0 | 15 | Compressor over the whole schedule | 7.67% | 8.09% | [chat](https://chatgpt.com/s/cx_6b1cbd0f829881919e383cfa91441a43) | [session.md](study-3/session.md) |
| 4 | [Short](../prompts/short.md) | 5.3 | 22 | Batch fractions 0.5, 0.6 | 8.57% | 2.98% | [chat](https://chatgpt.com/s/cx_6b1cbd19bfd081919f7e2ebd2ba6b3bd) | [session.md](study-4/session.md) |
| 5 | [Short](../prompts/short.md) | 17.2 | 44 | Batch fractions 0.3, 0.4, plus compressor | 15.87% | 13.01% | [chat](https://chatgpt.com/s/cx_6b1cbd252f6481919b01da3ae2ee2602) | [session.md](study-5/session.md) |
| 6 | [Expert](../prompts/expert-outline.md) | 13.0 | 34 | Batch fractions 0.5, 0.6 (same as study 4) | 8.57% | 2.98% | [chat](https://chatgpt.com/s/cx_6b1cbe769f948191b9382192adf8ba0f) | [session.md](study-6/session.md) |
| 7 | [Expert](../prompts/expert-outline.md) | 14.8 | 53 | Own round merger, at most five merges | 3.32% | 3.28% | [chat](https://chatgpt.com/s/cx_6b1cbe8005408191a10adc4944898c34) | [session.md](study-7/session.md) |

Practice is the reduction in mean simulated time against BCv2 on the 10 practice arrays the sessions could score; held-out is the same on 50 arrays no session saw. Both come from `research/rescore.py`; `python verify.py` reproduces them.
