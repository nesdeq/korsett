import hashlib
import shlex
from pathlib import Path

from harbor.agents.installed.base import BaseInstalledAgent, CliFlag, PackageSpec, with_prompt_template
from harbor.agents.model_connection import ModelConnectionSpec

from bench.usage import tally

SCRIPT = Path(__file__).resolve().parent.parent / "korsett.py"
REMOTE = "/installed-agent/korsett.py"
LOG = "korsett.txt"
PATH = 'export PATH="$HOME/.local/bin:$PATH"; '


class Korsett(BaseInstalledAgent):
    MODEL_CONNECTION = ModelConnectionSpec(default_provider="openai", passthrough=True)
    SYSTEM_PACKAGES = {**BaseInstalledAgent.SYSTEM_PACKAGES, "tree": PackageSpec.standard("tree")}
    CLI_FLAGS = [
        CliFlag("effort", cli="--effort", type="enum", choices=["none", "minimal", "low", "medium", "high", "xhigh", "max"]),
        CliFlag("max_output", cli="--max-output", type="int"),
    ]

    @staticmethod
    def name():
        return "korsett"

    def version(self):
        return self._version or hashlib.sha256(SCRIPT.read_bytes()).hexdigest()

    def _model(self):
        return (self.model_name or "").split("/", 1)[-1]

    async def install(self, environment):
        await self.ensure_system_dependencies(environment, ("curl", "git", "tree", "ca_certificates"))
        await self._upload_agent_owned_file(environment, SCRIPT, REMOTE)
        await self.exec_as_agent(environment, command=(
            "set -euo pipefail; command -v uv >/dev/null 2>&1 || curl -LsSf https://astral.sh/uv/install.sh | sh; "
            f"{PATH}uv run {REMOTE} --help >/dev/null"
        ))

    @with_prompt_template
    async def run(self, instruction, environment, context):
        flags = self.build_cli_flags()
        await self.exec_as_agent(environment, command=(
            f"{PATH}export KORSETT_STATE={self.environment_logs_dir}/korsett-state; "
            f"printf %s {shlex.quote(instruction)} | uv run {REMOTE} --model {shlex.quote(self._model())} {flags} "
            f"2>&1 | tee {self.environment_logs_dir}/{LOG}"
        ), env=dict(self.model_connection.env))

    def populate_context_post_run(self, context):
        log = self.logs_dir / LOG
        used = tally(log.read_text(encoding="utf-8", errors="replace"), self._model()) if log.exists() else None
        if used:
            context.n_input_tokens, context.n_cache_tokens, context.n_output_tokens = used["input"], used["cached"], used["output"]
            context.cost_usd = used["cost_usd"]
            context.metadata = {"calls": used["calls"], "cache_write_tokens": used["written"]}
