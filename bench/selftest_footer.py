# /// script
# requires-python = ">=3.12"
# dependencies = ["openai>=3.8", "rich>=14", "prompt_toolkit>=3.0"]
# ///
import io
import sys
from pathlib import Path
from types import SimpleNamespace

from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import korsett  # noqa: E402

from bench import usage  # noqa: E402


def call(inp, cached, written, out):
    details = SimpleNamespace(cached_tokens=cached, cache_write_tokens=written)
    return SimpleNamespace(input_tokens=inp, output_tokens=out, total_tokens=inp + out, input_tokens_details=details)


def log(model, *footers):
    korsett.ARGS.model, korsett.TOTAL["usd"] = model, 0.0
    korsett.console = Console(file=io.StringIO())
    for calls in footers:
        used = korsett.counter()
        for u, searches in calls:
            korsett.tally(used, u, searches)
        korsett.footer(used)
    return korsett.console.file.getvalue()


text = log("gpt-6-luna", [(call(6241, 0, 6095, 29), 0)], [(call(6286, 6095, 45, 5), 0)])
assert text == (
    "1 calls · in 6,241 · cached 0 · written 6,095 · out 29 · ctx 6,270 · $0.0008 · session $0.0008\n"
    "1 calls · in 6,286 · cached 6,095 · written 45 · out 5 · ctx 6,291 · $0.0001 · session $0.0009\n"
), text
parsed = usage.tally(text)
assert parsed == {"calls": 2, "input": 12527, "cached": 6095, "written": 6140, "output": 34, "cost_usd": parsed["cost_usd"]}, parsed
assert abs(parsed["cost_usd"] - 0.0009) < 1e-9, parsed

text = log("gpt-6-luna", [(call(6241, 0, 6095, 29), 0), (call(6286, 6095, 45, 5), 0)])
assert text == "2 calls · in 12,527 · cached 6,095 · written 6,140 · out 34 · ctx 6,291 · $0.0009 · session $0.0009\n", text

text = log("gpt-6.1-sol", [(call(300_000, 200_000, 50_000, 1_000), 2)])
assert text == "1 calls · in 300,000 · cached 200,000 · written 50,000 · out 1,000 · ctx 301,000 · $0.5250 · session $0.5250 · 2 searches\n", text
assert usage.tally(text)["cost_usd"] == 0.525, usage.tally(text)

assert " · $0.5440 · " in log("gpt-6-sol", [(call(272_000, 0, 0, 0), 0)])
assert " · $1.0880 · " in log("gpt-6-sol", [(call(272_001, 0, 0, 0), 0)])

text = log("some-other-model", [(SimpleNamespace(), 0)], [(call(10, 0, 0, 5), 1)])
assert text == (
    "1 calls · in 0 · cached 0 · written 0 · out 0 · ctx 0\n"
    "1 calls · in 10 · cached 0 · written 0 · out 5 · ctx 15 · 1 searches\n"
), text
assert usage.tally(text) == {"calls": 2, "input": 10, "cached": 0, "written": 0, "output": 5, "cost_usd": None}, usage.tally(text)

for model in korsett.PRICES:
    assert "$" in log(model, [(call(1, 0, 0, 1), 0)], [(call(272_001, 0, 0, 1), 0)]), model
assert log("gpt-6-luna", []) == ""
print("footer selftest OK")
