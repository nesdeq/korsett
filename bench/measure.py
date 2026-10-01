# /// script
# requires-python = ">=3.12"
# dependencies = ["openai>=3.8", "rich>=14", "prompt_toolkit>=3.0", "tiktoken"]
# ///
import subprocess
import sys
import tempfile
from pathlib import Path

import tiktoken

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import korsett  # noqa: E402

enc = tiktoken.get_encoding("o200k_base")


def checkout(spec, into):
    repo, _, sha = spec.partition("@")
    url = repo if "://" in repo else f"https://github.com/{repo}"
    if not sha:
        subprocess.run(["git", "clone", "-q", "--depth", "1", url, str(into)], check=True)
        return
    subprocess.run(["git", "init", "-q", str(into)], check=True)
    subprocess.run(["git", "-C", str(into), "fetch", "-q", "--depth", "1", url, sha], check=True)
    subprocess.run(["git", "-C", str(into), "checkout", "-q", "FETCH_HEAD"], check=True)


def main():
    print(f"{'target':50} {'files':>6} {'bytes':>12} {'tokens':>11}")
    for spec in sys.argv[1:]:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(spec)
            if not path.is_dir():
                path = Path(tmp) / "repo"
                checkout(spec, path)
            korsett.CWD = path
            dump = korsett.dump()
            print(f"{spec:50} {len(korsett.files()):6} {len(dump.encode()):12,} {len(enc.encode(dump, disallowed_special=())):11,}")


if __name__ == "__main__":
    main()
