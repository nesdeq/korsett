# korsett

**A minimal AI coding agent for the terminal that puts your whole codebase in front of the model on every call.** One Python file, three dependencies, OpenAI Responses API, built to get one-shot results out of cheap models: the default is gpt-5.6-luna at $0.20 per million input tokens.

## Principles

1. **Whole codebase, every call.** Every request ends with every source and markdown file in the working directory, read from disk right before the call. No file search, no partial reads, no stale view: the model never guesses what a function looks like.
2. **Plan before the first edit.** SELF-DISCOVER ([arXiv 2402.03620](https://arxiv.org/abs/2402.03620)): the model selects, adapts and implements a reasoning structure from the paper's 39 modules before its first write or command.
3. **One action per response.** Each write or command sees the result of the one before it.
4. **Live facts, never recall.** Every technical decision (library, API, version, flag, error) comes from a web search in the session, cited by URL.
5. **Unattended.** No approval prompts. It works until done or until it has a question only you can answer; type a line to stop it after the current step.
6. **Writes stay in the working directory.** `write` refuses any path outside it; `shell` is unrestricted and instructed to do the same.
7. **Cache discipline.** Append-only history behind an explicit prompt-cache breakpoint; the codebase dump is the only uncached input.
8. **Minimal.** About 400 lines. Read it in ten minutes.

## Why this one-shots on a cheap model

Cheap models fail agentic coding for two reasons: they act on partial context (the wrong file, an old version, a guessed signature) and they wander through long tool loops. korsett removes both. The model always holds the current codebase, so there is nothing to retrieve and nothing to guess; the plan comes before the first action; every action is checked against fresh state. Prompt caching pays for it: history reads back at a tenth of the price, so the budget goes to the dump. Measured on gpt-5.6-luna: the second call of a turn served 5,949 tokens from cache and wrote 101; a 50K-token codebase costs about a cent per call. Benchmark numbers come from `bench/`, a Terminal-Bench 2.1 adapter with a cost model: [bench/README.md](bench/README.md).

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/nesdeq/korsett/main/install.sh | sh
```

Clones to `~/.local/share/korsett`, puts `korsett` in `~/.local/bin`; run again to update. Needs `uv` and `tree` 2.x (brew, apt, dnf); uv resolves the Python dependencies on first run. From a checkout, `./install.sh` or `./korsett.py`.

## Use

```sh
export OPENAI_API_KEY=...
korsett [--model gpt-5.6-luna] [--effort high] [--max-output N] [--reasoning] [--api-key K] [--base-url U]
```

Start it in a directory and it resumes there: state is `.korsett/` under that directory (or `$KORSETT_STATE`), nothing is written anywhere else. Piped stdin is one task, run to completion. Enter sends, Alt+Enter adds a line, a pasted task keeps its lines. History compacts itself when the context window overflows. Commands: `/new`, `/compact`, `/quit`.

On screen, two things persist: every write as a colored diff, and the reply as rendered markdown. Everything in between is one transient line naming the activity (thinking, searching the web, running a command, writing a file). One dim footer per turn: calls, exact tokens, dollars, session total.

## How it works

Request order: instructions and tools (constant bytes), history (append-only, served from cache), this call's input with the cache breakpoint on its last block, then the dump (uncached, never stored). The dump is what `tree --gitignore` lists minus `JUNK` (dependency, build, cache and lock files), filtered by `SOURCE` (code and markdown); both are one-line constants at the top of `korsett.py`. Tools: `write` (whole file, inside the directory), `shell`, `read` (anywhere, read-only), and OpenAI's hosted `web_search`. Any OpenAI-compatible Responses endpoint works through `OPENAI_BASE_URL`.
