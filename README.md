<h1 align="center">korsett</h1>

<p align="center">
  <b>minimal ai coding agent for the terminal that puts your whole codebase in front of the model on every call.</b><br>
  one python file · openai responses api · prompt caching · built for cheap models
</p>

<p align="center">
  <a href="LICENSE"><img alt="license: MIT" src="https://img.shields.io/badge/license-MIT-ffb000?labelColor=0d0b07"></a>
  <img alt="python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-ffb000?labelColor=0d0b07">
  <img alt="openai responses api" src="https://img.shields.io/badge/openai-responses_api-ffb000?labelColor=0d0b07">
</p>

<p align="center">
  <img src=".github/demo.gif" alt="korsett, a terminal ai coding agent, fixing two failing tests: web search, file diff, test run, token and cost footer" width="820">
</p>

cheap models fail at agentic coding for two reasons: they act on partial context, and they wander through long tool loops. korsett removes both. nothing to retrieve, nothing to guess, a plan before the first write, one action per response.

## install

```sh
curl -fsSL https://raw.githubusercontent.com/nesdeq/korsett/main/install.sh | sh
```

needs [uv](https://docs.astral.sh/uv/), `tree` 2.x and, for the curl install, `git`. puts `korsett` in `~/.local/bin`; run it again to update. from a checkout: `./install.sh`, or just `./korsett.py`.

## use

```sh
export OPENAI_API_KEY=...
cd your-project
korsett                                # interactive, resumes the session of this directory
echo "fix the failing test" | korsett  # one task, run to completion
```

| flag | default | |
|---|---|---|
| `--model` | `gpt-6-luna` | dollars are shown for the gpt-6 and gpt-5.6 families |
| `--effort` | `high` | `none` `low` `medium` `high` `xhigh` `max` |
| `--max-output N` | none | cap on output tokens per response, reasoning included |
| `--reasoning` | off | show reasoning summaries |
| `--api-key` | `$OPENAI_API_KEY` | |
| `--base-url` | `$OPENAI_BASE_URL` | any openai-compatible responses endpoint |

| key or command | |
|---|---|
| `enter` | send |
| `alt+enter` | new line |
| type while it works | stop after the current step, then run what you typed |
| `ctrl+c` | abort the running turn |
| `/new` | archive the history, start a fresh session |
| `/compact` | compact the history now |
| `/quit` | exit |

state is `.korsett/` in the working directory (or `$KORSETT_STATE`). nothing is written anywhere else.

## how it works

- **the whole codebase, every call.** each request ends with every source, config and markdown file in the directory, read off disk right before the call: what `tree --gitignore` lists, minus dependency, build, cache and lock files.
- **shaped for the prompt cache.** instructions and tools first, then append-only history behind an explicit cache breakpoint, then the codebase, uncached and never stored. history reads back at a tenth of the price, so a 50k token codebase costs about half a cent a call on `gpt-6-luna`.
- **four tools.** `write` (one whole file, null deletes it), `shell` (one command, with a timeout the model sets), `read` (files outside the directory) and openai's hosted `web_search`.
- **a plan before the first write.** the model runs self-discover ([arXiv 2402.03620](https://arxiv.org/abs/2402.03620)), then takes one action per response, each seeing the result of the one before.
- **looked up, not recalled.** libraries, apis, versions and flags come from the live web in the session, cited by url.
- **unattended.** nothing to approve. it carries a task through, tests included, and compacts its own history when the context window overflows.

`shell` runs as you, with no sandbox. `write` refuses any path outside the working directory; `shell` is only told to stay inside it.

## benchmark

terminal-bench 2.1 adapter, cost model and measurements: [bench/README.md](bench/README.md).

## license

[MIT](LICENSE)
