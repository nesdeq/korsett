import re

USAGE = re.compile(r"^(\d+) calls · in ([\d,]+) · cached ([\d,]+) · written ([\d,]+) · out ([\d,]+) · ctx [\d,]+(?: · \$([\d.]+))?", re.M)


def tally(log):
    rows = USAGE.findall(log)
    if not rows:
        return None
    n = lambda s: int(s.replace(",", ""))  # noqa: E731
    calls, inp, cached, written, out = (sum(n(r[i]) for r in rows) for i in range(5))
    cost = sum(float(r[5]) for r in rows) if all(r[5] for r in rows) else None
    return {"calls": calls, "input": inp, "cached": cached, "written": written, "output": out, "cost_usd": cost}
