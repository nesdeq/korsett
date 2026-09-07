# korsett

Every API call carries every source and markdown file in the working directory, read from disk right before the call. Nothing else is ever the model's source for the code.

```sh
curl -fsSL https://raw.githubusercontent.com/nesdeq/korsett/main/install.sh | sh
korsett [--model gpt-5.6-luna] [--effort high] [--api-key K] [--base-url U] [--max-output N] [--reasoning]
```

That clones to `~/.local/share/korsett` and puts `korsett` in `~/.local/bin`; running it again pulls the latest. From a checkout, `./install.sh` does the same in place, and `./korsett.py` or `uv run korsett.py` run it uninstalled. Needs `uv` and `tree` 2.x (brew, apt, dnf); uv resolves the Python dependency on first run. OpenAI Responses API, `OPENAI_API_KEY` and `OPENAI_BASE_URL` from the environment. Start it in a directory and it resumes there; state is `.korsett/` under that directory (or `$KORSETT_STATE`), nothing is written anywhere else. Piped stdin is one task: `printf 'task' | uv run korsett.py` runs it to completion and exits. Unattended: no prompts, it works until done or until it has a question only you can answer. On screen, only two things persist: every write as a colored diff, and the reply as rendered markdown. Everything in between is one transient spinner naming the activity (thinking, searching the web, running a command, writing a file); `--reasoning` also shows the reasoning summaries. One dim footer per turn gives calls, exact tokens, dollars, and the session total. Enter sends, Alt+Enter adds a line, a pasted task keeps its lines. Type a line and Enter to stop after the current step; Ctrl+C kills the step. History compacts itself when the context window overflows. Commands: `/new`, `/compact`, `/quit`.

The dump is what `tree --gitignore` lists minus `JUNK`, filtered by `SOURCE`; both are one-line constants at the top. Request order: instructions and tools, history (cached), this call's input with the cache breakpoint on its last block, then the dump (uncached, never stored). Benchmarks: `bench/`.
