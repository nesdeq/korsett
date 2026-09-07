import re

USAGE = re.compile(r"^in (\d+) \(cached (\d+), written (\d+)\) · out (\d+)", re.M)
# USD per 1M tokens: uncached input, cached input, cache write, output; developers.openai.com, verified 2026-08-31
PRICES = {
    "gpt-5.6-luna": (0.20, 0.02, 0.25, 1.20),
    "gpt-5.6-terra": (2.00, 0.20, 2.50, 12.00),
    "gpt-5.6-sol": (4.00, 0.40, 5.00, 20.00),
}


def tally(log, model):
    rows = [tuple(map(int, m)) for m in USAGE.findall(log)]
    if not rows:
        return None
    inp, cached, written, out = (sum(col) for col in zip(*rows))
    cost = None
    if model in PRICES:
        p_in, p_cached, p_write, p_out = PRICES[model]
        cost = ((inp - cached - written) * p_in + cached * p_cached + written * p_write + out * p_out) / 1e6
    return {"calls": len(rows), "input": inp, "cached": cached, "written": written, "output": out, "cost_usd": cost}
