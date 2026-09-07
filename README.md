# korsett

Every API call carries every source and markdown file in the working directory, read from disk right before the call. Nothing else is ever the model's source for the code.

```sh
uv run korsett.py [--model gpt-5.6-luna] [--effort high] [--api-key K] [--base-url U] [--max-output N]
```

Needs `tree` 2.x (brew, apt, dnf). OpenAI Responses API, `OPENAI_API_KEY` and `OPENAI_BASE_URL` from the environment. Start it in a directory and it resumes there; state is `.korsett/` under that directory (or `$KORSETT_STATE`), nothing is written anywhere else. Piped stdin is one task: `printf 'task' | uv run korsett.py` runs it to completion and exits. Unattended: no prompts, it works until done or until it has a question only you can answer. Type a line and Enter to stop after the current step; Ctrl+C kills the step. History compacts itself when the context window overflows. Commands: `/new`, `/compact`, `/quit`.

The dump is what `tree --gitignore` lists minus `JUNK`, filtered by `SOURCE`; both are one-line constants at the top. Request order: instructions and tools, history (cached), this call's input with the cache breakpoint on its last block, then the dump (uncached, never stored). Benchmarks: `bench/`.
