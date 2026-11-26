#!/usr/bin/env bash
# Run with: bash scripts/setup-wsl.sh (inside Ubuntu WSL2).
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [[ "$(uname -s)" != Linux ]]; then
    echo 'Run this script in Ubuntu WSL2.' >&2
    exit 1
fi
RUNTIME="$(dirname "$ROOT")/.runtime/day14-linux"
export UV_PYTHON_INSTALL_DIR="$RUNTIME/python"
# Keep the package cache on Linux to avoid NTFS rename/locking failures.
export UV_CACHE_DIR="${TMPDIR:-/tmp}/day14-uv-cache-$(id -u)"
export UV_LINK_MODE=copy
UV="$RUNTIME/uv/uv"
if [[ ! -x "$UV" ]]; then
    echo "uv is missing at $UV; install uv there first." >&2
    exit 1
fi
"$UV" python install 3.11
for environment in .venv-wsl .venv-wsl-security; do
    if [[ ! -x "$environment/bin/python" ]]; then
        "$UV" venv --python 3.11 --seed "$environment"
    fi
done
# Part 6 and Part 7 pin pydantic 2.9; Part 4 production requires >=2.11.
"$UV" pip install --python .venv-wsl/bin/python \
    -r 06-lab-complete/requirements.txt \
    -r 06-lab-complete/benchmark-observability/develop/requirements.txt
"$UV" pip install --python .venv-wsl-security/bin/python \
    -r 04-api-gateway/production/requirements.txt \
    'fastapi==0.115.0' 'uvicorn[standard]==0.30.0' \
    'pydantic==2.11.0' 'pyjwt==2.9.0'
for directory in 02-docker/production 05-scaling-reliability/production; do
    touch "$directory/.env.local"
done
for directory in 01-localhost-vs-production/production \
    06-lab-complete/benchmark-observability/production; do
    if [[ ! -e "$directory/.env" ]]; then
        cp "$directory/.env.example" "$directory/.env"
    fi
done
mkdir -p reports benchmark-results screenshots \
    06-lab-complete/benchmark-observability/develop/reports \
    06-lab-complete/benchmark-observability/production/benchmark-results
.venv-wsl/bin/python -m pip check
.venv-wsl-security/bin/python -m pip check
echo 'Python environments ready. Activate: source .venv-wsl/bin/activate'
echo 'For Part 4 production: source .venv-wsl-security/bin/activate'
