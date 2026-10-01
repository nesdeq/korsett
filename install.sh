#!/bin/sh
set -eu
REPO=${KORSETT_REPO:-https://github.com/nesdeq/korsett}
CHECKOUT=${KORSETT_HOME:-$HOME/.local/share/korsett}
BIN="$HOME/.local/bin"
case $0 in *install.sh) DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) ;; *) DIR= ;; esac
command -v uv >/dev/null 2>&1 || { echo "error: uv not found on PATH" >&2; exit 1; }
command -v tree >/dev/null 2>&1 || { echo "error: tree not found on PATH (brew install tree, apt install tree, dnf install tree)" >&2; exit 1; }
if [ -z "$DIR" ] || [ ! -f "$DIR/korsett.py" ]; then  # piped from curl, or no checkout beside the script: fetch one
    command -v git >/dev/null 2>&1 || { echo "error: git not found on PATH" >&2; exit 1; }
    if [ -d "$CHECKOUT/.git" ]; then git -C "$CHECKOUT" pull -q; else git clone -q "$REPO" "$CHECKOUT"; fi
    DIR=$CHECKOUT
fi
chmod +x "$DIR/korsett.py"
mkdir -p "$BIN"
printf "#!/bin/sh\nexec uv run --script '%s' \"\$@\"\n" "$(printf '%s' "$DIR/korsett.py" | sed "s/'/'\\\\''/g")" > "$BIN/korsett"
chmod +x "$BIN/korsett"
"$BIN/korsett" --help >/dev/null
echo "installed: $BIN/korsett -> $DIR/korsett.py"
case ":$PATH:" in *":$BIN:"*) ;; *) echo "note: add $BIN to PATH" ;; esac
