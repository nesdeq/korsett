# bench

Terminal-Bench 2.1 (89 tasks, via Harbor) is the benchmark korsett is compared on: it scores the harness, not just the model, and its tasks live in small `/app` trees.

SWE-bench Verified and Pro are out. korsett sends the whole codebase on every call and gpt-5.6's window is 1.05M tokens; measured with `measure.py` on 2026-09-07, every Pro repo and every Verified repo except requests, seaborn and flask (11 of 500 instances) exceeds it, django at 4.5M and sympy at 8.9M. A rejected request costs nothing, but a benchmark that can be attempted on 2% of its instances is not a comparison.

- `harbor_agent.py`: Harbor installed-agent adapter. Installs tree and uv in the task container, uploads `korsett.py`, warms uv, pipes the instruction into korsett in the task's working directory, and reports tokens and cost per trial from korsett's usage line.
- `usage.py`: parses those usage lines, dollars included (korsett prices the gpt-5.6 family itself).
- `measure.py`: `uv run bench/measure.py <dir|owner/repo|owner/repo@sha>...` prints files, bytes and o200k tokens of korsett's dump, to check a task fits before paying for it.
- `selftest.py`: offline checks of the adapter and the usage parser; `uv run bench/selftest.py` after `uv sync`.

## Running it

Needs Docker with the compose plugin (`docker compose version` must work; on Arch that is the `docker-compose` package), uv and an OpenAI key. `uv sync` builds `.venv` in the checkout with harbor and the adapter installed, so `uv run harbor` (or `.venv/bin/harbor`) can import `bench.harbor_agent`; `pip install -r requirements.txt` does the same in any other venv.

```sh
cd /path/to/korsett
uv sync
export OPENAI_API_KEY=...
```

1. Prove the install, no API spend. Harbor builds one task container, installs tree and uv, uploads korsett, warms it, exits.

```sh
uv run harbor run -d terminal-bench/terminal-bench-2-1 -a bench.harbor_agent:Korsett -m openai/gpt-5.6-luna --install-only -l 1 -o bench/out/tb
```

2. One task, about 20 cents on luna.

```sh
uv run harbor run -d terminal-bench/terminal-bench-2-1 -a bench.harbor_agent:Korsett -m openai/gpt-5.6-luna -l 1 -n 1 -o bench/out/tb
```

3. Leaderboard shape: 89 tasks, 5 attempts each, 4 containers in parallel. About $100 on luna, $1,000 on terra, $2,000 on sol, assuming 30 calls per task.

```sh
uv run harbor run -d terminal-bench/terminal-bench-2-1 -a bench.harbor_agent:Korsett -m openai/gpt-5.6-luna -k 5 -n 4 -o bench/out/tb
```

4. Results. `uv run harbor view jobs` shows resolution rate, tokens and cost per trial; korsett's usage lines feed those columns. `uv run harbor upload bench/out/tb/<job>` puts the run on Harbor Hub, private by default, and that upload is the leaderboard submission.

Knobs: `--ak effort=xhigh` and `--ak max_output=N` pass through to korsett; `-i <glob>` picks tasks by name, `-x` excludes; `-e modal` or `-e daytona` runs the containers in the cloud with those providers' keys.

Each trial directory under `bench/out/tb` holds `korsett.txt` (the full transcript, ending in the usage line: calls, tokens, dollars) and `korsett-state/history.json`, the raw data behind any published number.

## Cost model

Cost per call is the dump uncached, the history from cache, the last delta as a cache write, and the output. With D dump tokens, N calls per task, H_avg cached history, Δ written per call, on luna ($0.20 / $0.02 / $0.25 / $1.20 per 1M uncached / cached / write / output):

    cost ≈ N × (D × 0.20 + H_avg × 0.02 + Δ × 0.25 + out × 1.20) / 1e6

At D = 20K, N = 30, Δ = 3K, out = 1.5K, H_avg = 40K that is $0.22 per task, $20 for the set at k=1, $100 at k=5; terra is 10x, sol 20x. N is the unknown; the usage line from a one-task run replaces the assumption with data.
