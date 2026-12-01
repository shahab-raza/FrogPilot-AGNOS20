#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$DIR"
export PYTHONPATH="$DIR/frogpilot/third_party:$DIR${PYTHONPATH:+:$PYTHONPATH}"
export OPENPILOT_PREFIX="${OPENPILOT_PREFIX:-frogpilot-agnos20-sim}"
export FROGPILOT_SIM_ROOT="${FROGPILOT_SIM_ROOT:-${HOME}/.comma${OPENPILOT_PREFIX}}"
export PARAMS_ROOT="${PARAMS_ROOT:-${FROGPILOT_SIM_ROOT}/params}"
python3 -c 'from openpilot.tools.agnos20.safety import setup_simulation; setup_simulation()'

export PASSIVE="0"
export NOBOARD="1"
export SIMULATION="1"
export SKIP_FW_QUERY="1"
export FINGERPRINT="HONDA_CIVIC_2022"

export BLOCK="${BLOCK:-},camerad,loggerd,encoderd,micd,logmessaged"
if [[ "${CI:-}" ]]; then
  # TODO: offscreen UI should work
  export BLOCK="${BLOCK},ui"
fi

python3 -c "from openpilot.selfdrive.test.helpers import set_params_enabled; set_params_enabled()"
cd "$DIR/system/manager"
exec python3 ./manager.py
