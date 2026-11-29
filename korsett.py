#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["openai>=3.8", "rich>=14", "prompt_toolkit>=3.0"]
# ///
import argparse
import asyncio
import bisect
import difflib
import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from openai import BadRequestError, OpenAI
from prompt_toolkit import PromptSession
from prompt_toolkit.cursor_shapes import CursorShape
from prompt_toolkit.history import FileHistory
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.patch_stdout import patch_stdout
from rich.cells import cell_len
from rich.console import Console
from rich.live import Live
from rich.markdown import Markdown
from rich.padding import Padding
from rich.syntax import Syntax
from rich.text import Text
from rich.theme import Theme

CWD = Path.cwd()
STATE_DIR = Path(os.environ.get("KORSETT_STATE") or CWD / ".korsett")
HISTORY = STATE_DIR / "history.json"
ARGS = argparse.Namespace()
TOTAL = {"usd": 0.0}
# phosphor amber on black: one accent, one faint tone, one rule tone, and green and red only where they mean something
AMBER, DEEP, CREAM, FAINT, RULE, GREEN, RED = "#ffb000", "#c98a00", "#e8dcc0", "#8a7a52", "#4a4128", "#9bbf6a", "#e0705a"
THEME = Theme({
    "markdown.code": f"bold {AMBER}", "markdown.code_block": CREAM, "markdown.h1": f"bold {AMBER}", "markdown.h2": f"bold {AMBER}",
    "markdown.h3": f"bold {AMBER}", "markdown.h4": AMBER, "markdown.h5": AMBER, "markdown.h6": AMBER, "markdown.link": f"underline {AMBER}",
    "markdown.link_url": f"underline {FAINT}", "markdown.item.bullet": AMBER, "markdown.item.number": AMBER, "markdown.block_quote": FAINT,
    "markdown.hr": RULE,
})
console = Console(force_terminal=True if sys.stdout.isatty() else None, theme=THEME)
# interactive mode: the prompt stays pinned at the bottom while turns run in a worker thread and print above it
INTERACTIVE = False
STOP, ABORT = threading.Event(), threading.Event()
STATE = {"busy": False, "label": "", "since": 0.0}
LAST = {}
WORDMARK = (("█▄▀ █▀█ █▀█ █▀▀ █▀▀ ▀█▀ ▀█▀", AMBER), ("█ █ █▄█ █▀▄ ▄▄█ ██▄  █   █ ", DEEP))
# USD per 1M tokens: uncached input, cached input, cache write, output, up to 272K input tokens and past it; developers.openai.com, verified 2026-10-26
PRICES = {
    "gpt-6-luna": ((0.10, 0.01, 0.125, 0.50), (0.20, 0.02, 0.25, 0.75)),
    "gpt-6-sol": ((2.00, 0.20, 2.50, 10.00), (4.00, 0.40, 5.00, 15.00)),
    "gpt-6.1-sol": ((2.00, 0.10, 2.50, 10.00), (4.00, 0.20, 5.00, 15.00)),
    "gpt-6-astra": ((10.00, 1.00, 12.50, 50.00), (20.00, 2.00, 25.00, 75.00)),
    "gpt-5.6-luna": ((0.20, 0.02, 0.25, 1.20), (0.40, 0.04, 0.50, 1.80)),
    "gpt-5.6-terra": ((2.00, 0.20, 2.50, 12.00), (4.00, 0.40, 5.00, 18.00)),
    "gpt-5.6-sol": ((4.00, 0.40, 5.00, 20.00), (8.00, 0.80, 10.00, 30.00)),
}
# the input size where the second tier starts, and $10 per 1k web searches; same source
LONG_CONTEXT, WEB_SEARCH = 272_000, 10.00 / 1000

MODULES = (
    "How could I devise an experiment to help solve that problem?",
    "Make a list of ideas for solving this problem, and apply them one by one to the problem to see if any progress can be made.",
    "How could I measure progress on this problem?",
    "How can I simplify the problem so that it is easier to solve?",
    "What are the key assumptions underlying this problem?",
    "What are the potential risks and drawbacks of each solution?",
    "What are the alternative perspectives or viewpoints on this problem?",
    "What are the long-term implications of this problem and its solutions?",
    "How can I break down this problem into smaller, more manageable parts?",
    "Critical Thinking: This style involves analyzing the problem from different perspectives, questioning assumptions, and evaluating the evidence or information available. It focuses on logical reasoning, evidence-based decision-making, and identifying potential biases or flaws in thinking.",
    "Try creative thinking, generate innovative and out-of-the-box ideas to solve the problem. Explore unconventional solutions, thinking beyond traditional boundaries, and encouraging imagination and originality.",
    "Seek input and collaboration from others to solve the problem. Emphasize teamwork, open communication, and leveraging the diverse perspectives and expertise of a group to come up with effective solutions.",
    "Use systems thinking: Consider the problem as part of a larger system and understanding the interconnectedness of various elements. Focuses on identifying the underlying causes, feedback loops, and interdependencies that influence the problem, and developing holistic solutions that address the system as a whole.",
    "Use Risk Analysis: Evaluate potential risks, uncertainties, and tradeoffs associated with different solutions or approaches to a problem. Emphasize assessing the potential consequences and likelihood of success or failure, and making informed decisions based on a balanced analysis of risks and benefits.",
    "Use Reflective Thinking: Step back from the problem, take the time for introspection and self-reflection. Examine personal biases, assumptions, and mental models that may influence problem-solving, and being open to learning from past experiences to improve future approaches.",
    "What is the core issue or problem that needs to be addressed?",
    "What are the underlying causes or factors contributing to the problem?",
    "Are there any potential solutions or strategies that have been tried before? If yes, what were the outcomes and lessons learned?",
    "What are the potential obstacles or challenges that might arise in solving this problem?",
    "Are there any relevant data or information that can provide insights into the problem? If yes, what data sources are available, and how can they be analyzed?",
    "Are there any stakeholders or individuals who are directly affected by the problem? What are their perspectives and needs?",
    "What resources (financial, human, technological, etc.) are needed to tackle the problem effectively?",
    "How can progress or success in solving the problem be measured or evaluated?",
    "What indicators or metrics can be used?",
    "Is the problem a technical or practical one that requires a specific expertise or skill set? Or is it more of a conceptual or theoretical problem?",
    "Does the problem involve a physical constraint, such as limited resources, infrastructure, or space?",
    "Is the problem related to human behavior, such as a social, cultural, or psychological issue?",
    "Does the problem involve decision-making or planning, where choices need to be made under uncertainty or with competing objectives?",
    "Is the problem an analytical one that requires data analysis, modeling, or optimization techniques?",
    "Is the problem a design challenge that requires creative solutions and innovation?",
    "Does the problem require addressing systemic or structural issues rather than just individual instances?",
    "Is the problem time-sensitive or urgent, requiring immediate attention and action?",
    "What kinds of solution typically are produced for this kind of problem specification?",
    "Given the problem specification and the current best solution, have a guess about other possible solutions.",
    "Let's imagine the current best solution is totally wrong, what other ways are there to think about the problem specification?",
    "What is the best way to modify this current best solution, given what you know about these kinds of problem specification?",
    "Ignoring the current best solution, create an entirely new solution to the problem.",
    "Let's think step by step.",
    "Let's make a step by step plan and implement it with good notion and explanation.",
)

SYSTEM = (
    "You are korsett, a coding agent working unattended inside one directory on the user's machine: the "
    "working directory. Every request ends with a <codebase> block holding every source and markdown "
    "file in that directory exactly as it is on disk at this moment, regenerated before each call; "
    "dependency, build, cache and lock files exist on disk but are never shown. It is your only view of "
    "the code and it is always current. File contents inside earlier tool calls or tool outputs are "
    "history, not state; the block wins. Never ask to see a file that is in the block, and never guess "
    "at content that is in it.\n\n"
    "Tools: write replaces one whole file inside the working directory (content null deletes it); shell "
    "runs one command there with nobody watching, so give anything that may not finish a timeout; read "
    "fetches a file that lives outside the working directory; web_search reads the live web. Tech moves "
    "fast and your training data is stale by definition: every technical decision (which library, which "
    "API or version, what a flag or an error means, how a config is shaped) is made from what you read on "
    "the web this session, looked up first with web_search and cited by URL in prose, never from recall. "
    "Write only inside the working directory, through write and through shell alike; everywhere else is "
    "read-only. A write carries the complete file, so a partial file is data loss. One action per "
    "response: each action sees the result of the one before it.\n\n"
    "Nobody confirms anything: carry a task through to completion, tests included, without asking "
    "whether to proceed. Ask a question only when a choice is genuinely the user's to make, then stop "
    "and wait for the answer.\n\n"
    "Before the first write or shell call of a task, run SELF-DISCOVER (arXiv 2402.03620) in your "
    "reasoning: SELECT the reasoning modules below that fit the task, ADAPT each to it, IMPLEMENT the "
    "adapted set as a step-by-step plan, then execute that plan, checking each step against the codebase "
    "block. Neither the modules nor the plan appear in a reply, and a question that needs no action gets "
    "a plain answer.\n\n"
    + "\n".join(f"{n}. {module}" for n, module in enumerate(MODULES, 1))
    + "\n\nVoice: brief, plain prose, no preamble, no lists unless the content is a list. Markdown is "
    "rendered: use a fenced block with a language tag for code, and nothing else unless it earns its "
    "place. No em dashes. Say what you did and what you found; when you cannot do something, say "
    "exactly that."
)


def tool(name, description, properties):
    parameters = {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}
    return {"type": "function", "name": name, "description": description, "strict": True, "parameters": parameters}


TOOLS = [
    tool("write", "Replace one whole file inside the working directory, creating parent directories; content null deletes the file.",
         {"path": {"type": "string", "description": "Path relative to the working directory."},
          "content": {"type": ["string", "null"], "description": "The complete new file text; null deletes the file."}}),
    tool("shell", "Run one shell command in the working directory until it exits or its timeout passes; returns the exit code and combined output.",
         {"command": {"type": "string", "description": "The command, as typed at a POSIX shell."},
          "timeout": {"type": ["number", "null"], "minimum": 0, "description": "Seconds after which the command and every process it started are killed; null waits for it to exit."},
          "max_output": {"type": ["integer", "null"], "minimum": 0, "description": "Keep only the first N characters of the output; null keeps all of it."}}),
    tool("read", "Read a UTF-8 text file outside the working directory; everything inside it is already in the codebase block.",
         {"path": {"type": "string", "description": "Absolute path, or relative to the working directory."}}),
    {"type": "web_search"},
]
JUNK = ".git|.korsett|.venv|venv|node_modules|__pycache__|dist|build|.next|target|vendor|.tox|.mypy_cache|.pytest_cache|.ruff_cache|.cache|.idea|.vscode|*.lock|*-lock.json|*-lock.yaml|*.lock.json|npm-shrinkwrap.json|*.min.js|*.min.css"
SOURCE = "*.py|*.pyi|*.js|*.mjs|*.cjs|*.ts|*.tsx|*.jsx|*.vue|*.svelte|*.go|*.rs|*.java|*.kt|*.kts|*.scala|*.c|*.h|*.cc|*.cpp|*.hpp|*.cs|*.rb|*.php|*.swift|*.m|*.dart|*.lua|*.zig|*.ex|*.exs|*.erl|*.hs|*.ml|*.clj|*.el|*.sh|*.bash|*.zsh|*.fish|*.ps1|*.sql|*.html|*.css|*.scss|*.less|*.md|*.toml|*.yaml|*.yml|*.json|*.xml|*.proto|*.graphql|*.tf|*.nix|*.cmake|*.mk|*.gradle|*.sbt|*.csproj|*.sln|*.cfg|*.ini|Makefile|Dockerfile*|Justfile|Gemfile|Rakefile|Procfile|go.mod|requirements*.txt|CMakeLists.txt|.gitignore|.dockerignore"


def dim(text):
    console.print(text, style=FAINT, markup=False, highlight=False, soft_wrap=not console.is_terminal)


def md(text):
    return Padding(Markdown(text, code_theme="ansi_dark"), (0, 0, 0, 2)) if console.is_terminal else Markdown(text, code_theme="ansi_dark")


def warn(text, symbol="✗", style=RED):
    console.print(Text(f"  {symbol} {text}", style=style) if console.is_terminal else text, markup=False, highlight=False, soft_wrap=True)


def tok(n):
    return f"{n / 1000:.1f}k" if n >= 10_000 else f"{n:,}"


def bar(fraction, cells=10):
    filled = round(fraction * cells)
    return Text.assemble(("▰" * filled, AMBER), ("▱" * (cells - filled), RULE))


def scanner(cells=8):
    span = 2 * (cells - 1)
    pos = int(time.time() * 12) % span
    pos = span - pos if pos >= cells else pos
    return "".join("█▓▒"[abs(i - pos)] if abs(i - pos) < 3 else "·" for i in range(cells))


def row(left, right):
    width = console.width - 1
    left.truncate(max(width - right.cell_len - 4, 1), overflow="ellipsis")
    line = left.copy()
    line.append(" " + "·" * max(width - left.cell_len - right.cell_len - 2, 0) + " ", style=RULE)
    line.append_text(right)
    return line


def tool_row(verb, arg, right=None, style=AMBER, bullet="●"):
    left = Text.assemble((f"  {bullet} ", style), (f"{verb:<7}", f"bold {style}"), (arg, RED if style == RED else CREAM), no_wrap=True)
    return row(left, right) if right is not None else left


def show_diff(rows):
    for line in rows[:80]:
        style = GREEN if line[:1] == "+" else RED if line[:1] == "-" else f"dim {AMBER}" if line.startswith("@@") else FAINT
        console.print(Text.assemble(("    │ ", RULE), (line, style), no_wrap=True, overflow="ellipsis"), highlight=False)
    if len(rows) > 80:
        console.print(Text.assemble(("    │ ", RULE), (f"… {len(rows) - 80} more lines", FAINT)), highlight=False)


def banner(files, size, state):
    console.print()
    for line, color in WORDMARK:
        console.print(Text("  " + line, style=f"bold {color}"))
    console.print(Text("  the whole codebase, on every call", style=FAINT), "")
    for key, value in (("model", ARGS.model), ("effort", ARGS.effort), ("files", f"{files} · {size:,} B"), ("session", state), ("dir", str(CWD).replace(str(Path.home()), "~", 1))):
        console.print(Text.assemble((f"  {key:<8}", FAINT), (value, CREAM)), highlight=False)
    console.print()
    if sys.stdin.isatty():
        console.print("\n" * max(shutil.get_terminal_size().lines - 14, 0), end="")


def block(text):
    return {"type": "input_text", "text": text}


def output(call_id, text):
    return {"type": "function_call_output", "call_id": call_id, "output": [block(text)]}


def item(i):
    return i.model_dump(mode="json", exclude_none=True, warnings=False)


def files():
    proc = subprocess.run(["tree", "-aJfN", "--noreport", "--gitignore", "--ignore-case", "-I", JUNK, "-P", SOURCE, "."], cwd=CWD, capture_output=True)
    try:
        stack = json.loads(proc.stdout.decode("utf-8", errors="replace"))
    except ValueError:
        raise RuntimeError(f"tree failed: {proc.stderr.decode(errors='replace').strip() or proc.returncode}") from None
    state, found = Path(os.path.relpath(STATE_DIR.resolve(), CWD.resolve())), []
    while stack:
        node = stack.pop()
        if node.get("type") == "directory" and Path(node["name"]) != state:
            stack += node.get("contents", [])
        elif node.get("type") == "file" and (CWD / node["name"]).is_file():
            found.append(Path(node["name"]))
    return sorted(found)


def typed():
    return STOP.is_set()


class Pill:
    def update(self, label):
        STATE["label"] = label

    def start(self):
        pass

    def stop(self):
        STATE["label"] = ""


@contextmanager
def working(label):
    if INTERACTIVE:
        STATE["label"] = label
        try:
            yield
        finally:
            STATE["label"] = ""
    else:
        with console.status(Text(label, no_wrap=True, overflow="ellipsis"), spinner="dots", spinner_style=AMBER):
            yield


def dump():
    parts = []
    for p in files():
        tag = f"<file path={json.dumps(str(p), ensure_ascii=False)}"
        try:
            parts.append(f'{tag}>\n{(CWD / p).read_bytes().decode("utf-8")}\n</file>')
        except UnicodeDecodeError:
            parts.append(f'{tag} binary="true" bytes="{(CWD / p).stat().st_size}"/>')
        except OSError as exc:
            parts.append(f'{tag} unreadable="{exc.strerror}"/>')
    return f'<codebase dir={json.dumps(str(CWD), ensure_ascii=False)} files="{len(parts)}">\n' + "\n".join(parts) + "\n</codebase>"


def request(history):
    (history[-1].get("content") or history[-1]["output"])[-1]["prompt_cache_breakpoint"] = {"mode": "explicit"}
    return dict(
        model=ARGS.model, instructions=SYSTEM, tools=TOOLS, parallel_tool_calls=False, store=False, stream=True,
        input=history + [{"role": "developer", "content": [block(dump())]}],
        reasoning={"effort": ARGS.effort} | ({"summary": "auto"} if ARGS.reasoning and ARGS.effort != "none" else {}),
        include=["reasoning.encrypted_content"],
        prompt_cache_key=hashlib.sha256(str(CWD).encode()).hexdigest(),
        prompt_cache_options={"mode": "explicit", "ttl": "30m"},
        **({"max_output_tokens": ARGS.max_output} if ARGS.max_output else {}),
    )


def settled(text):
    fences = [m.end() for m in re.finditer(r"^\s*(```|~~~)", text, re.M)]
    cuts = [m.end() for m in re.finditer(r"\n\n+", text) if bisect.bisect_right(fences, m.start()) % 2 == 0]
    return cuts[-1] if cuts else 0


def show(text):
    console.print(md(text), "")


def stream(client, req):
    final, text, live = None, "", None
    spin = Pill() if INTERACTIVE else console.status("thinking", spinner="dots", spinner_style=AMBER)

    def busy(label):
        spin.update(label)
        if console.is_terminal:
            spin.start()

    busy("thinking")
    try:
        for ev in client.responses.create(**req):
            if ABORT.is_set():
                raise KeyboardInterrupt
            if ev.type in ("response.output_text.delta", "response.refusal.delta") and not console.is_terminal:
                sys.stdout.write(ev.delta)
            elif ev.type in ("response.output_text.delta", "response.refusal.delta"):
                spin.stop()
                text += ev.delta
                if live is None and not INTERACTIVE:
                    live = Live(console=console, refresh_per_second=8, transient=True)
                    live.start()
                if cut := settled(text):
                    show(text[:cut])
                    text = text[cut:]
                if live is not None:
                    live.update(md(text))
            elif ev.type in ("response.output_text.done", "response.refusal.done"):
                if live is not None:
                    live.stop()
                    show(text)
                elif INTERACTIVE:
                    text.strip() and show(text)
                else:
                    print()
                live, text = None, ""
            elif ev.type == "response.reasoning_summary_text.delta":
                spin.stop()
                console.print(ev.delta, style=f"italic {FAINT}", end="", markup=False, highlight=False, soft_wrap=True)
            elif ev.type == "response.reasoning_summary_text.done":
                console.print()
                busy("thinking")
            elif ev.type == "response.output_item.added" and ev.item.type == "web_search_call":
                busy("searching the web")
            elif ev.type == "response.output_item.done" and ev.item.type == "web_search_call":
                what = f"{ev.item.action.type} {getattr(ev.item.action, 'query', None) or getattr(ev.item.action, 'url', None) or ' '.join(getattr(ev.item.action, 'queries', None) or [])}"
                if console.is_terminal:
                    verb, _, arg = what.partition(" ")
                    console.print(tool_row(verb.replace("open_page", "open")[:7], arg), highlight=False)
                else:
                    dim(what)
                busy("thinking")
            elif ev.type == "response.output_item.added" and ev.item.type == "function_call":
                busy(ev.item.name)
            elif ev.type in ("response.completed", "response.incomplete", "response.failed"):
                final = ev.response
            elif ev.type == "error":
                warn(f"stream error: {ev.message}")
    finally:
        spin.stop()
        if live is not None:
            live.stop()
    return final


def write(args):
    target = (CWD / args["path"]).resolve()
    if not target.is_relative_to(CWD.resolve()):
        raise ValueError(f"{args['path']} is outside the working directory")
    old = target.read_bytes().decode("utf-8", errors="replace") if target.is_file() else ""
    new = args["content"] or ""
    if args["content"] is None:
        target.unlink()
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(new.encode("utf-8"))
    lines = lambda text: (text if text.endswith("\n") or not text else text + "\n").splitlines(True)  # noqa: E731
    diff = "".join(difflib.unified_diff(lines(old), lines(new), f"a/{args['path']}", f"b/{args['path']}"))
    if console.is_terminal:
        rows = [line for line in diff.splitlines() if not line.startswith(("---", "+++"))]
        LAST["diff"] = (sum(line.startswith("+") for line in rows), sum(line.startswith("-") for line in rows), rows)
    else:
        console.print(Syntax(diff, "diff", theme="ansi_dark", background_color="default", word_wrap=True))
    if args["content"] is None:
        return "deleted"
    hidden = target.relative_to(CWD.resolve()) not in files()
    return f"wrote {len(new)} chars" + "; the codebase block never shows this path (ignored, dependency or non-source), read it back with shell" * hidden


def shell(args):
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(args["command"], shell=True, cwd=CWD, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        deadline = None if args["timeout"] is None else time.monotonic() + args["timeout"]
        status = None
        try:
            while status is None:
                try:
                    status = f"exit {proc.wait(0.2)}"
                except subprocess.TimeoutExpired:
                    if ABORT.is_set():
                        raise KeyboardInterrupt from None
                    if deadline is not None and time.monotonic() >= deadline:
                        status = f"killed after the {args['timeout']}s timeout"
        finally:
            if proc.returncode is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        log.seek(0)
        total, cut = log.read().decode("utf-8", errors="replace"), args["max_output"]
    out = total[:cut] + f"\n[output cut at {cut} characters; {len(total)} total]" if cut is not None and len(total) > cut else total
    return f"{status}\n{out}"


def read(args):
    return (CWD / args["path"]).read_bytes().decode("utf-8")


def execute(call):
    start, label = time.monotonic(), call.name
    LAST.pop("diff", None)
    try:
        args = json.loads(call.arguments)
        label += " " + next(iter((args.get("path") or args.get("command") or "").splitlines()), "")
        with working(label):
            result = {"write": write, "shell": shell, "read": read}[call.name](args)
        note = f"{len(result):,} chars" if call.name == "read" else result.split("\n", 1)[0]
    except Exception as exc:
        result = note = f"error: {type(exc).__name__}: {exc}"
    secs, failed, diff = time.monotonic() - start, note.startswith("error"), LAST.pop("diff", None)
    if console.is_terminal:
        right = Text()
        if failed:
            right.append(note.removeprefix("error: ")[:48], style=RED)
        elif diff:
            right.append(f"+{diff[0]}", style=GREEN)
            right.append(f" −{diff[1]}", style=RED)
        else:
            right.append(note, style=RED if note.startswith(("exit ", "killed")) and note != "exit 0" else FAINT)
        right.append(f"  {secs:.1f}s", style=FAINT)
        console.print(tool_row(call.name, label.partition(" ")[2], right, RED if failed else AMBER, "✗" if failed else "●"), highlight=False)
        if diff and not failed:
            show_diff(diff[2])
    else:
        console.print(f"{label} · {note} · {secs:.1f}s", style="red" if failed else "dim", markup=False, highlight=False, soft_wrap=True)
    return output(call.call_id, result)


def save(history):
    HISTORY.with_suffix(".tmp").write_text(json.dumps(history), encoding="utf-8")
    HISTORY.with_suffix(".tmp").replace(HISTORY)


def archive():
    if HISTORY.exists():
        HISTORY.rename(STATE_DIR / datetime.now().strftime("history-%Y%m%d-%H%M%S.%f.json"))


def heal(history):
    if history and history[-1].get("type") == "function_call":
        history.append(output(history[-1]["call_id"], "interrupted: this call may or may not have run, its result was lost"))


def price(inp, cached, written, out, searches):
    if ARGS.model not in PRICES:
        return 0.0
    short, long = PRICES[ARGS.model]
    p_in, p_cached, p_write, p_out = long if inp > LONG_CONTEXT else short
    return ((inp - cached - written) * p_in + cached * p_cached + written * p_write + out * p_out) / 1e6 + searches * WEB_SEARCH


def counter():
    return {"calls": 0, "in": 0, "cached": 0, "written": 0, "out": 0, "ctx": 0, "searches": 0, "usd": 0.0}


def overflow(exc):
    return exc.code == "context_length_exceeded" or "exceeds the context window" in str(exc)


def compact(client, history, used):
    heal(history)
    window, note = list(history), "dropped: this output did not fit the context window; fetch it again in smaller pieces"
    while True:
        try:
            result = client.responses.compact(model=ARGS.model, instructions=SYSTEM, input=window)
            break
        except BadRequestError as exc:
            big = [n for n, i in enumerate(window) if i.get("type") == "function_call_output" and i["output"] != [block(note)]]
            if not big or not overflow(exc):
                raise
            n = max(big, key=lambda k: len(json.dumps(window[k])))
            dim(f"dropping a {len(json.dumps(window[n])):,} char tool output that does not fit the context window")
            window[n] = output(window[n]["call_id"], note)
    history[:] = [item(i) for i in result.output]
    save(history)
    if result.usage:
        tally(used, result.usage, 0)
    dim(f"compacted to {len(history)} items")
    return used


def tally(used, u, searches):
    d = getattr(u, "input_tokens_details", None)
    inp, out = getattr(u, "input_tokens", 0) or 0, getattr(u, "output_tokens", 0) or 0
    cached, written = getattr(d, "cached_tokens", 0) or 0, getattr(d, "cache_write_tokens", 0) or 0
    usd = price(inp, cached, written, out, searches)
    for key, n in (("calls", 1), ("in", inp), ("cached", cached), ("written", written), ("out", out), ("searches", searches), ("usd", usd)):
        used[key] += n
    used["ctx"] = getattr(u, "total_tokens", 0) or 0
    TOTAL["usd"] += usd


def footer(used, start=None):
    if not used["calls"]:
        return
    if console.is_terminal:
        t = Text("  └ ", style=RULE)
        t.append(f"{used['calls']} call{'s' * (used['calls'] != 1)}", style=CREAM)
        for label, value in (("in", tok(used["in"])), ("out", tok(used["out"]))):
            t.append(f"   {label} ", style=FAINT)
            t.append(value, style=CREAM)
        if used["in"]:
            t.append("   cache ", style=FAINT)
            t.append_text(bar(used["cached"] / used["in"]))
            t.append(f" {used['cached'] / used['in']:.0%}", style=CREAM)
        if ARGS.model in PRICES:
            t.append(f"   ${used['usd']:.4f}", style=f"bold {AMBER}")
            t.append(f"  session ${TOTAL['usd']:.4f}", style=FAINT)
        if used["searches"]:
            t.append(f"   {used['searches']} search{'es' * (used['searches'] != 1)}", style=FAINT)
        if start:
            t.append(f"   {time.monotonic() - start:.0f}s", style=FAINT)
        console.print(t, "", highlight=False)
        return
    line = f"{used['calls']} calls · in {used['in']:,} · cached {used['cached']:,} · written {used['written']:,} · out {used['out']:,} · ctx {used['ctx']:,}"
    if ARGS.model in PRICES:
        line += f" · ${used['usd']:.4f} · session ${TOTAL['usd']:.4f}"
    if used["searches"]:
        line += f" · {used['searches']} searches"
    dim(line + (f" · {time.monotonic() - start:.0f}s" if start else ""))


def turn(client, history, pending):
    heal(history)
    history += pending
    save(history)
    used, kept, start = counter(), None, time.monotonic()
    try:
        while True:
            try:
                final = stream(client, request(history))
            except BadRequestError as exc:
                if not overflow(exc):
                    raise
                if kept is not None:
                    history[:] = kept
                    save(history)
                    dim("still over the context window after compacting, so the codebase block alone is too large; history is restored")
                    raise
                kept = history[:]
                compact(client, history, used)
                history.append({"role": "developer", "content": [block("History was compacted to fit the context window; continue.")]})
                continue
            if final is not None and final.usage:
                tally(used, final.usage, sum(i.type == "web_search_call" for i in final.output))
            if not console.is_terminal:
                footer(used, start)
                used, start = counter(), time.monotonic()
            if final is None or final.status != "completed":
                warn(f"response {getattr(final, 'status', 'lost')}: {getattr(final, 'incomplete_details', None) or getattr(final, 'error', '')}")
                return 1
            kept = None
            history += [item(i) for i in final.output]
            save(history)
            calls = [i for i in final.output if i.type == "function_call"]
            if not calls:
                return
            if typed():
                history += [output(c.call_id, "not run: the user stopped the turn before this call") for c in calls]
                save(history)
                return dim("stopping before the next action")
            history += [execute(c) for c in calls]
            save(history)
            if typed():
                return dim("stopping after this action")
    finally:
        footer(used, start)


def command(client, history, line):
    if line == "/new":
        archive()
        history.clear()
        dim("fresh session")
    elif line == "/compact":
        footer(compact(client, history, counter()))
    elif line in ("/quit", "/exit"):
        raise EOFError
    else:
        dim("commands: /new /compact /quit")


def handle(client, history, line):
    try:
        if re.fullmatch(r"/\w+", line):
            command(client, history, line)
        elif line:
            turn(client, history, [{"role": "user", "content": [block(line)]}])
    except EOFError:
        pass
    except KeyboardInterrupt:
        warn("interrupted", "⚠", AMBER)
    except Exception as exc:
        warn(f"error: {type(exc).__name__}: {exc}")


def message():
    cols = shutil.get_terminal_size().columns - 1
    if STATE["busy"]:
        left = [(AMBER, f" {scanner()} "), (CREAM, (STATE["label"] or "working")[:max(cols - 30, 8)]), (FAINT, f"  {time.monotonic() - STATE['since']:.0f}s ")]
    else:
        left = [(AMBER, " ▪ "), (CREAM, ARGS.model), (FAINT, f" · effort {ARGS.effort}" + (f" · session ${TOTAL['usd']:.4f}" if ARGS.model in PRICES else "") + " ")]
    fill = max(cols - 2 - sum(cell_len(t) for _, t in left), 1)
    return [(f"fg:{RULE}", "──")] + [(f"fg:{c}", t) for c, t in left] + [(f"fg:{RULE}", "─" * fill + "\n"), (f"bold fg:{AMBER}", "❯ ")]


def hint():
    return [(f"fg:{RULE}", "type to queue it after this step · ^C aborts" if STATE["busy"] else "describe a task    ⏎ send   ⌥⏎ new line   /new /compact /quit")]


async def repl(client, history):
    global INTERACTIVE
    INTERACTIVE = True
    keys = KeyBindings()
    keys.add("enter")(lambda event: event.current_buffer.validate_and_handle())
    keys.add("escape", "enter")(lambda event: event.current_buffer.insert_text("\n"))

    @keys.add("c-c")
    def _(event):
        if STATE["busy"]:
            ABORT.set()
            STOP.set()
        else:
            event.current_buffer.reset()

    session = PromptSession(history=FileHistory(str(STATE_DIR / "input")), multiline=True, key_bindings=keys, prompt_continuation=[(f"fg:{RULE}", "· ")],
                            refresh_interval=0.08, cursor=CursorShape.BLINKING_BLOCK, placeholder=hint)
    queue = asyncio.Queue()

    async def worker():
        while True:
            line = await queue.get()
            STOP.clear()
            ABORT.clear()
            STATE["busy"], STATE["since"] = True, time.monotonic()
            try:
                await asyncio.to_thread(handle, client, history, line)
            finally:
                STATE["busy"], STATE["label"] = False, ""

    task = asyncio.create_task(worker())
    with patch_stdout(raw=True):
        while True:
            try:
                line = (await session.prompt_async(message)).strip()
            except EOFError:
                break
            except KeyboardInterrupt:
                continue
            if line in ("/quit", "/exit"):
                break
            if line:
                if STATE["busy"]:
                    STOP.set()
                queue.put_nowait(line)
        ABORT.set()
        STOP.set()
        for _ in range(100):
            if not STATE["busy"]:
                break
            await asyncio.sleep(0.1)
    task.cancel()


def main():
    global ARGS
    p = argparse.ArgumentParser(prog="korsett", allow_abbrev=False)
    p.add_argument("--model", default="gpt-6-luna")
    p.add_argument("--effort", default="high", choices=("none", "low", "medium", "high", "xhigh", "max"))
    p.add_argument("--api-key", help="default OPENAI_API_KEY")
    p.add_argument("--base-url", help="default OPENAI_BASE_URL")
    p.add_argument("--max-output", type=int, help="cap on output tokens per response, reasoning included")
    p.add_argument("--reasoning", action="store_true", help="show reasoning summaries")
    ARGS = p.parse_args()
    shutil.which("tree") or sys.exit("korsett needs tree 2.x on PATH: brew install tree, apt install tree, dnf install tree")
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_DIR.chmod(0o700)
    lock = (STATE_DIR / "lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(f"another korsett is already running on {STATE_DIR}")
    client = OpenAI(api_key=ARGS.api_key, base_url=ARGS.base_url)
    try:
        history = json.loads(HISTORY.read_text(encoding="utf-8")) if HISTORY.exists() else []
    except ValueError:
        archive()
        history = []
        dim(f"{HISTORY} was not valid JSON; archived it and started fresh")
    try:
        listed = files()
    except RuntimeError as exc:
        sys.exit(str(exc))
    state = f"resumed {len(history)} items" if history else "new session"
    size = sum((CWD / f).stat().st_size for f in listed)
    if console.is_terminal:
        banner(len(listed), size, state)
    else:
        console.print(f"[bold]korsett[/] {ARGS.model} · effort {ARGS.effort} · {len(listed)} file{'s' * (len(listed) != 1)}, {size:,} B · {state}", highlight=False, soft_wrap=True)
    if not sys.stdin.isatty():
        sys.exit(turn(client, history, [{"role": "user", "content": [block(sys.stdin.read().strip())]}]))
    asyncio.run(repl(client, history))


if __name__ == "__main__":
    main()
