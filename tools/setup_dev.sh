#!/usr/bin/env bash
#
# Install everything a checkout needs for development.
#
#   tools/setup_dev.sh          into the Python on the PATH (dev container)
#   tools/setup_dev.sh --venv   into .venv, created when missing (VM, laptop, cloud)
#
# The devcontainer, the dedicated VM and the cloud environment all run this
# one script, so an install step has a single home. Running it again is safe.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

case "${1:-}" in
  "") ;;
  --venv)
    [ -d .venv ] || python3 -m venv .venv
    # shellcheck source=/dev/null
    . .venv/bin/activate
    ;;
  *)
    echo "usage: $0 [--venv]" >&2
    exit 2
    ;;
esac

python -m pip install -r requirements/dev.txt -c requirements/constraints.txt
python -m pip install -e . --no-deps
python -m pre_commit install

if [ "${1:-}" = "--venv" ]; then
  echo "Setup complete. Activate it with: source .venv/bin/activate"
fi
