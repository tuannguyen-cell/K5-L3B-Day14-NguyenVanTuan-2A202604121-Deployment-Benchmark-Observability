#!/usr/bin/env bash
# Read-only checks. Does not start the lab or modify grading files.
set -uo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
failures=0
check() {
    local label="$1"
    shift
    if "$@"; then
        echo "PASS: $label"
    else
        echo "FAIL: $label"
        failures=$((failures + 1))
    fi
}
check 'Linux Python 3.11' .venv-wsl/bin/python -c \
    'import os,sys; print(sys.version, os.name); assert os.name == "posix" and sys.version_info[:2] == (3,11)'
check 'Part 1/5/6/7 imports' .venv-wsl/bin/python -c \
    'import fastapi,uvicorn,pydantic,jwt,dotenv,redis,psutil,httpx,prometheus_client; print("pydantic",pydantic.__version__)'
check 'Part 4 JWT imports' .venv-wsl-security/bin/python -c \
    'import fastapi,uvicorn,jwt,pydantic; print("pydantic",pydantic.__version__); assert tuple(map(int,pydantic.__version__.split(".")[:2])) >= (2,11)'
check 'Main dependencies' .venv-wsl/bin/python -m pip check
check 'JWT dependencies' .venv-wsl-security/bin/python -m pip check
check 'Git' git --version
check 'curl' curl --version
check 'Docker daemon in Ubuntu' docker info --format '{{.OSType}}'
check 'Docker Compose' docker compose version
check 'Railway CLI' "$(dirname "$ROOT")/.runtime/day14-linux/railway/railway" --version
for directory in 02-docker/production 05-scaling-reliability/production; do
    check "$directory/.env.local" test -f "$directory/.env.local"
done
check 'Part 2 Compose' docker compose -p k5-day14-docker -f 02-docker/production/docker-compose.yml config --quiet
check 'Part 5 Compose' docker compose -p k5-day14-scaling -f 05-scaling-reliability/production/docker-compose.yml config --quiet
check 'Part 7 Compose' docker compose -p k5-day14-observability -f 06-lab-complete/benchmark-observability/production/docker-compose.yml config --quiet
echo "Environment checks: $failures failure(s). Part 6 TODOs are assessed separately."
exit "$((failures > 0))"
