#!/usr/bin/env bash
# Explicit recovery only. Requires local Python 3.12 and pip with --python.
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-}" in
    dev) dir=.venv ;;
    nano|asr|vg) dir=".venv-$1" ;;
    *) printf 'Usage: bash scripts/setup_env.sh dev|nano|asr|vg\n' >&2; exit 2 ;;
esac
export PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1
export XDG_CACHE_HOME="$PWD/state/local/cache" TMPDIR="$PWD/state/local/tmp"
export PIP_CACHE_DIR="$XDG_CACHE_HOME/pip"
mkdir -p "$TMPDIR" "$PIP_CACHE_DIR"
if [[ -L "$dir" || ( -e "$dir" && ! -f "$dir/pyvenv.cfg" ) ]]; then
    printf 'Refusing an unrelated target %s\n' "$dir" >&2
    exit 1
fi
if [[ ! -x "$dir/bin/python" ]]; then python3 -m venv --without-pip "$dir"; fi
if [[ $1 == vg ]]; then
    export PIP_NO_INDEX=1 PIP_NO_CACHE_DIR=1 PIP_FIND_LINKS="$PWD/state/local/r002/wheels"
fi
python3 -m pip --python "$dir" install --only-binary=:all: --require-hashes -r "requirements-$1.lock"
python3 -m pip --python "$dir" check
