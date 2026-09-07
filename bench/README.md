# bench

Terminal-Bench 2.1 (89 tasks, via Harbor) is the benchmark korsett is compared on: it scores the harness, not just the model, and its tasks live in small `/app` trees. How to run it: [howto.md](howto.md).

SWE-bench Verified and Pro are out. korsett sends the whole codebase on every call and gpt-5.6's window is 1.05M tokens; measured with `measure.py` on 2026-09-07, every Pro repo and every Verified repo except requests, seaborn and flask (11 of 500 instances) exceeds it, django at 4.5M and sympy at 8.9M. A rejected request costs nothing, but a benchmark that can be attempted on 2% of its instances is not a comparison.

- `harbor_agent.py`: Harbor installed-agent adapter. Installs tree and uv in the task container, uploads `korsett.py`, warms uv, pipes the instruction into korsett in the task's working directory, and reports tokens and cost per trial from korsett's usage lines.
- `usage.py`: parses those usage lines, dollars included (korsett prices the gpt-5.6 family itself).
- `measure.py`: `uv run bench/measure.py <dir|owner/repo|owner/repo@sha>...` prints files, bytes and o200k tokens of korsett's dump, to check a task fits before paying for it.
- `selftest.py`: offline checks of the adapter and the usage parser; `python bench/selftest.py` in an environment with harbor installed.

Cost per call is the dump uncached, the history from cache, the last delta as a cache write, and the output. With D dump tokens, N calls per task, H_avg cached history, Δ written per call, on luna ($0.20 / $0.02 / $0.25 / $1.20 per 1M uncached / cached / write / output):

    cost ≈ N × (D × 0.20 + H_avg × 0.02 + Δ × 0.25 + out × 1.20) / 1e6

At D = 20K, N = 30, Δ = 3K, out = 1.5K, H_avg = 40K that is $0.22 per task, $20 for the set at k=1, $100 at k=5; terra is 10x, sol 20x. N is the unknown; the per-call usage lines from a one-task run replace the assumption with data.
