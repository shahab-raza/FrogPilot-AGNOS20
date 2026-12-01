#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$DIR/launch_env.sh"

case "${1:-}" in
  --simulation)
    shift
    exec "$DIR/tools/sim/launch_openpilot.sh" "$@"
    ;;
  --disconnected-bench)
    shift
    cd "$DIR"
    exec python3 -m openpilot.tools.agnos20.bench "$@"
    ;;
  *)
    echo "Experimental FrogPilot requires --simulation or --disconnected-bench --confirm-disconnected." >&2
    exit 1
    ;;
esac
