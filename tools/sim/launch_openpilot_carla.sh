#!/usr/bin/env bash
#
# Launch openpilot for CARLA simulator
# This is a convenience script that sets up environment variables
# and launches openpilot with CARLA-compatible settings
#

set -e

# Navigate to openpilot root
SCRIPT_DIR=$(dirname "$0")
OPENPILOT_DIR=$SCRIPT_DIR/../../
cd $OPENPILOT_DIR

# Activate virtual environment if it exists
if [ -f ".venv/bin/activate" ]; then
  source .venv/bin/activate
  echo "Virtual environment activated"
fi

echo "=========================================="
echo "  Starting openpilot for CARLA"
echo "=========================================="

# Set environment variables for simulation
export PASSIVE="0"                    # Active mode (openpilot controls)
export NOBOARD="1"                    # No panda hardware
export SIMULATION="1"                 # Simulation mode
export SKIP_FW_QUERY="1"              # Skip firmware checks
export FINGERPRINT="HONDA_CIVIC_2022" # Use Honda Civic as default car

# Block hardware-dependent processes
export BLOCK="camerad,loggerd,encoderd,micd,logmessaged"

# Optional: Block UI in headless environments
if [[ "$CI" ]] || [[ "$HEADLESS" ]]; then
  export BLOCK="${BLOCK},ui"
  echo "Running in headless mode (UI disabled)"
fi

# Optional: Enable debug output
if [[ "$DEBUG" ]]; then
  export PYTHONPATH="$OPENPILOT_DIR:$PYTHONPATH"
  echo "Debug mode enabled"
fi

# Enable openpilot parameters
echo "Configuring openpilot parameters..."
python3 << 'EOF'
import cereal.messaging as messaging
from openpilot.common.params import Params
from openpilot.system.version import training_version, terms_version

params = Params()
params.put("HasAcceptedTerms", terms_version)
params.put("CompletedTrainingVersion", training_version)
params.put_bool("OpenpilotEnabledToggle", True)

# Valid calibration
msg = messaging.new_message('liveCalibration')
msg.liveCalibration.validBlocks = 20
msg.liveCalibration.rpyCalib = [0.0, 0.0, 0.0]
params.put("CalibrationParams", msg.to_bytes())
print("✓ Parameters configured")
EOF

echo ""
echo "Environment configured:"
echo "  Car model: $FINGERPRINT"
echo "  Simulation mode: ON"
echo "  Blocked processes: $BLOCK"
echo ""
echo "Next steps:"
echo "  1. Make sure CARLA is running: ./CarlaUE4.sh"
echo "  2. In another terminal, run: ./tools/sim/run_bridge_carla.py"
echo ""
echo "=========================================="
echo ""

# Launch openpilot manager
cd system/manager && exec ./manager.py
