import asyncio
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("OPENAI_API_KEY", "sk-selftest")
from harbor.models.agent.context import AgentContext  # noqa: E402

from bench import harbor_agent, usage  # noqa: E402

SAMPLE_LOG = "korsett gpt-5.6-luna · effort high · 3 files, 77 B · new session\nin 6140 (cached 0, written 5949) · out 83 · context 6223\nwrite hello.py\nin 6256 (cached 5949, written 101) · out 35 · context 6291\n"


class FakeEnv:
    default_user = "agent"

    def __init__(self):
        self.calls, self.uploads = [], []

    async def exec(self, command, cwd=None, env=None, timeout_sec=None, user=None):
        self.calls.append((command, user, env))
        return type("R", (), {"return_code": 0, "stdout": "apt-get", "stderr": ""})()

    async def upload_file(self, source_path, target_path):
        self.uploads.append((Path(source_path), target_path))


used = usage.tally(SAMPLE_LOG, "gpt-5.6-luna")
assert used == {"calls": 2, "input": 12396, "cached": 5949, "written": 6050, "output": 118, "cost_usd": used["cost_usd"]}, used
assert abs(used["cost_usd"] - ((12396 - 5949 - 6050) * 0.20 + 5949 * 0.02 + 6050 * 0.25 + 118 * 1.20) / 1e6) < 1e-12
assert usage.tally("nothing here", "gpt-5.6-luna") is None
assert usage.tally(SAMPLE_LOG, "unknown-model")["cost_usd"] is None

with tempfile.TemporaryDirectory() as tmp:
    logs = Path(tmp)
    agent = harbor_agent.Korsett(logs_dir=logs, model_name="openai/gpt-5.6-luna", effort="xhigh")
    assert agent.name() == "korsett" and len(agent.version()) == 64
    env = FakeEnv()
    asyncio.run(agent.install(env))
    assert env.uploads == [(harbor_agent.SCRIPT, harbor_agent.REMOTE)], env.uploads
    assert any("astral.sh/uv/install.sh" in c and "uv run /installed-agent/korsett.py --help" in c for c, _, _ in env.calls), env.calls
    ctx = AgentContext()
    asyncio.run(agent.run("fix the build\nthen run the tests", env, ctx))
    cmd, user, run_env = env.calls[-1]
    assert "printf %s 'fix the build\nthen run the tests' | uv run /installed-agent/korsett.py --model gpt-5.6-luna --effort xhigh" in cmd, cmd
    assert "KORSETT_STATE=/logs/agent/korsett-state" in cmd and "tee /logs/agent/korsett.txt" in cmd, cmd
    assert run_env["OPENAI_API_KEY"] == os.environ["OPENAI_API_KEY"], run_env
    (logs / "korsett.txt").write_text(SAMPLE_LOG, encoding="utf-8")
    agent.populate_context_post_run(ctx)
    assert (ctx.n_input_tokens, ctx.n_cache_tokens, ctx.n_output_tokens) == (12396, 5949, 118), ctx
    assert ctx.metadata == {"calls": 2, "cache_write_tokens": 6050} and ctx.cost_usd == used["cost_usd"]
print("bench selftest OK")
