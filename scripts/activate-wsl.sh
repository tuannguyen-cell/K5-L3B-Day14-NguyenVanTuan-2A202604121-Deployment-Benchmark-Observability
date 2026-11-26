# Source from Ubuntu: source scripts/activate-wsl.sh [security]
DAY14_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
DAY14_RUNTIME="$(dirname "$DAY14_ROOT")/.runtime/day14-linux"
export PATH="$DAY14_RUNTIME/railway:$DAY14_RUNTIME/uv:$PATH"
if [[ "${1:-}" == security ]]; then
    source "$DAY14_ROOT/.venv-wsl-security/bin/activate"
else
    source "$DAY14_ROOT/.venv-wsl/bin/activate"
fi
unset DAY14_ROOT DAY14_RUNTIME
