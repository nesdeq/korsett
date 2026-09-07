import re

USAGE = re.compile(r"^in ([\d,]+) · cached ([\d,]+) · written ([\d,]+) · out ([\d,]+) · ctx [\d,]+(?: · \$([\d.]+))?", re.M)


def tally(log):
    rows = USAGE.findall(log)
    if not rows:
        return None
    n = lambda s: int(s.replace(",", ""))  # noqa: E731
    inp, cached, written, out = (sum(n(r[i]) for r in rows) for i in range(4))
    cost = sum(float(r[4]) for r in rows) if all(r[4] for r in rows) else None
    return {"calls": len(rows), "input": inp, "cached": cached, "written": written, "output": out, "cost_usd": cost}
