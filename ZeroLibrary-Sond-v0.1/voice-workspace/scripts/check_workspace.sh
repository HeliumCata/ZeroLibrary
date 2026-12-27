#!/usr/bin/env bash
# Offline resumption. Run independent checks even if a snapshot changed.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
export PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_INDEX=1
export TMPDIR="$PWD/state/local/tmp" XDG_CACHE_HOME="$PWD/state/local/cache"
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 RUFF_CACHE_DIR="$XDG_CACHE_HOME/ruff"
mkdir -p "$TMPDIR" "$XDG_CACHE_HOME"
failures=0
check_step() {
    printf '\n$ %s\n' "$*"
    if ! "$@"; then
        printf 'FAILED %s\n' "$1" >&2
        failures=$((failures + 1))
    fi
}
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    check_step git status --short --branch
else
    printf 'No Git worktree detected.\n'
fi
check_step python3 scripts/check_sources.py
for name in dev nano asr vg; do
    dir=".venv-$name"
    if [[ $name == dev ]]; then dir=.venv; fi
    if [[ -x "$dir/bin/python" ]]; then
        check_step python3 -m pip --python "$dir" check
        check_step "$dir/bin/python" -c 'import importlib.metadata as meta,sys,pathlib
for line in pathlib.Path(sys.argv[1]).read_text().splitlines():
    if line and not line.startswith("#"):
        package,version=line.split()[0].split("==")
        if meta.version(package)!=version: raise SystemExit("version drift: "+package)
print("Locked versions match")' "requirements-$name.lock"
    else
        printf 'Missing environment %s\n' "$dir" >&2
        failures=$((failures + 1))
    fi
done
check_step .venv/bin/python scripts/validate_contracts.py
check_step .venv/bin/python -m unittest discover -s tests -v
check_step .venv/bin/ruff check --isolated --target-version py312 scripts src tests
check_step .venv/bin/ruff format --isolated --line-length 100 --check scripts src tests
check_step .venv/bin/python scripts/verify_runs.py
check_step .venv/bin/python scripts/fetch_assets.py nano --verify-only
check_step .venv/bin/python scripts/fetch_assets.py asr --verify-only
check_step .venv/bin/python scripts/check_audit.py
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
check_step .venv-vg/bin/python scripts/test_r002_audio.py
if [[ -e runs/casting/R002 || -f experiments/2026-12-23/r002/evidence.json ]]; then
    check_step .venv/bin/python scripts/verify_r002.py
    if [[ -f runs/casting/R002/rejected/diagnostic.json ]]; then
        check_step .venv-asr/bin/python scripts/diagnose_r002.py --check
        check_step .venv-asr/bin/python scripts/r002_pause_page.py
    fi
fi
printf '\nOffline check groups failed: %s\n' "$failures"
exit "$failures"
