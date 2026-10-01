# korsett

a coding agent for the terminal that puts your whole codebase in front of the
model on every single call. one python file, three dependencies, the openai
responses api, default `gpt-6-luna` at $0.10 per million input tokens.

cheap models fail at agentic coding for two reasons: they act on partial
context (the wrong file, last week's version, a guessed signature) and they
wander through long tool loops narrating every step of it. korsett removes
both. every request ends with every source and markdown file in the working
directory, read off disk right before the call, so there is nothing to retrieve
and nothing to guess. the model plans before it touches anything, takes one
action per response, and reports in plain prose or not at all.

## install

```sh
curl -fsSL https://raw.githubusercontent.com/nesdeq/korsett/main/install.sh | sh
```

clones to `~/.local/share/korsett`, puts `korsett` in `~/.local/bin`, run it
again to update. needs `uv`, `tree` 2.x (brew, apt, dnf) and, for the curl
install, `git`; the three python dependencies are declared in the script's own
header and uv resolves them on first run. from a checkout it is `./install.sh`,
or just `./korsett.py`.

## use

```sh
export OPENAI_API_KEY=...
korsett [--model gpt-6-luna] [--effort high] [--max-output N] [--reasoning] [--api-key K] [--base-url U]
```

start it in a directory and it resumes there: state is `.korsett/` under that
directory (or `$KORSETT_STATE`), and nothing is written anywhere else. enter
sends, alt+enter adds a line, a pasted task keeps its line breaks. type
anything while it works to stop it after the current step, ctrl+c to kill it.
piped stdin is one task, run to completion. commands are `/new`, `/compact`,
`/quit`.

on screen: a dim line per action (tool, outcome, seconds) and per web search,
every write as a colored diff, the reply as rendered markdown that scrolls like
plain text, and one footer per turn with calls, exact tokens, dollars, session
total and seconds. when output is not a terminal the footer comes after every
call, so a log cut short still counts every call.

## how it works

the request is instructions and tools first (constant bytes), then history,
append only, behind an explicit prompt cache breakpoint, then the codebase dump
last, uncached and never stored. the dump is what `tree --gitignore` lists
minus dependency, build, cache and lock files, filtered to code, config and
markdown, regular files only; both lists are one-line constants at the top of
`korsett.py`. the tools are `write` (one whole file, inside the working
directory, null deletes it), `shell` (one command, run to completion or to a
timeout the model sets), `read` (anything outside the directory, read-only) and
openai's hosted `web_search`. `write` refuses a path outside the working
directory; `shell` could go anywhere and is told not to.

the model runs self-discover ([arXiv 2402.03620](https://arxiv.org/abs/2402.03620))
before its first write, one action per response so each sees the result of the
one before it, and looks up every library, api, version and flag on the live
web in the session rather than recalling it, citing the url. it works
unattended: nothing to approve, it carries a task through tests included, and
stops only when it is done or when a choice is genuinely yours. history
compacts itself when the context window overflows. any openai-compatible
responses endpoint works through `--base-url`.

prompt caching is what pays for the dump: history reads back at a tenth of the
price, so the budget goes to the one part that changes. a 50k token codebase
runs about half a cent a call on luna. the measurements, and a terminal-bench 2.1
adapter to produce more of them, are in [bench/README.md](bench/README.md).

520 lines of python. read the whole thing in ten minutes.
