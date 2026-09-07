# Running Terminal-Bench 2.1 with korsett

Needs Docker, an OpenAI key, and the korsett checkout on `PYTHONPATH` so Harbor can import the adapter.

```sh
uv tool install harbor
export OPENAI_API_KEY=...
export PYTHONPATH=/path/to/korsett
cd /path/to/korsett
```

1. Prove the install, no API spend. Harbor builds one task container, installs tree and uv, uploads korsett, warms it, exits.

```sh
harbor run -d terminal-bench/terminal-bench-2-1 -a bench.harbor_agent:Korsett -m openai/gpt-5.6-luna --install-only -l 1
```

2. One task, about 20 cents on luna.

```sh
harbor run -d terminal-bench/terminal-bench-2-1 -a bench.harbor_agent:Korsett -m openai/gpt-5.6-luna -l 1 -n 1 -o bench/out/tb
```

3. Leaderboard shape: 89 tasks, 5 attempts each, 4 containers in parallel. About $100 on luna, $1,000 on terra, $2,000 on sol, assuming 30 calls per task.

```sh
harbor run -d terminal-bench/terminal-bench-2-1 -a bench.harbor_agent:Korsett -m openai/gpt-5.6-luna -k 5 -n 4 -o bench/out/tb
```

4. Results. `harbor view jobs` shows resolution rate, tokens and cost per trial; korsett's usage lines feed those columns. `harbor upload bench/out/tb/<job>` puts the run on Harbor Hub, private by default, and that upload is the leaderboard submission.

Knobs: `--ak effort=xhigh` and `--ak max_output=N` pass through to korsett; `-i <glob>` picks tasks by name, `-x` excludes; `-e modal` or `-e daytona` runs the containers in the cloud with those providers' keys.

Each trial directory under `bench/out/tb` holds `korsett.txt` (the full transcript with a usage line per call) and `korsett-state/history.json`, the raw data behind any published number.
