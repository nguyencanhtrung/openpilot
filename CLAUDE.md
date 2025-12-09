# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## About openpilot

openpilot is an operating system for robotics that currently upgrades the driver assistance system in 300+ supported cars. It's a real-time, safety-critical system developed by comma.ai following ISO26262 guidelines.

## Build System

openpilot uses **SCons** as its build system for C/C++ components, with Python managed via `pyproject.toml`.

### Building the project
```bash
# Full build (uses half the CPU cores by default)
scons -u -j$(nproc)

# Build specific component
scons -u selfdrive/controls/

# Build with sanitizers
scons --asan          # Address sanitizer
scons --ubsan         # Undefined behavior sanitizer

# Minimal build (no tests/tools)
scons --minimal

# Clean build
scons -c
```

### Python environment
```bash
# Setup environment (first time)
tools/op.sh setup

# Activate virtual environment
source .venv/bin/activate

# Install dependencies manually
uv sync --all-extras
```

## Testing

openpilot uses **pytest** with parallel execution.

### Running tests
```bash
# Run all tests (uses logical CPU groups for parallelization)
pytest -n logical

# Run specific test file
pytest system/manager/test/test_manager.py

# Run tests in a specific directory
pytest selfdrive/controls/

# Run tests with specific markers
pytest -m "not slow"        # Skip slow tests
pytest -m tici              # Only TICI device tests

# Run with verbose output
pytest -v --durations=10    # Show 10 slowest tests

# Run single test function
pytest path/to/test_file.py::test_function_name
```

### Test conventions
- Test files: `test_*.py` or `*_test.py`
- C++ tests: `test_*.cc` (integrated via pytest-cpp)
- Use pytest fixtures from [conftest.py](conftest.py) for setup/cleanup
- Tests run in isolated environment via `openpilot_function_fixture`

## Code Quality

### Linting and formatting
```bash
# Run ruff linter
ruff check .

# Auto-fix linting issues
ruff check --fix .

# Run mypy type checker
mypy .

# Run codespell
codespell
```

### Pre-commit checks
The CI runs comprehensive checks. Major ones:
- ruff (linting)
- mypy (type checking)
- pytest (all tests)
- Build verification on Linux and macOS

## Architecture Overview

### Directory structure
- **[selfdrive/](selfdrive/)** - Core self-driving functionality
  - `controls/` - Control algorithms (steering, throttle, brakes)
  - `modeld/` - Neural network models
  - `locationd/` - Localization and pose estimation
  - `car/` - Car-specific implementations
  - `ui/` - Main user interface
- **[system/](system/)** - System services and hardware abstraction
  - `manager/` - Process lifecycle management (manager.py is the orchestrator)
  - `camerad/` - Camera drivers
  - `loggerd/` - Data logging
  - `hardware/` - Hardware abstraction layer
  - `athena/` - Remote management
- **[common/](common/)** - Shared utilities
  - `params.py` - Key-value parameter storage
  - `realtime.py` - Real-time scheduling (DT_CTRL=10ms, DT_MDL=50ms)
  - `transformations/` - Camera and pose math
- **[cereal/](cereal/)** - Message definitions using Cap'n Proto
- **[tools/](tools/)** - Development tools
  - `replay/` - Replay recorded drives
  - `cabana/` - CAN message viewer
  - `sim/` - Simulator integration

### Inter-process communication
openpilot uses a **messaging layer** built on Cap'n Proto and msgq (shared memory pub/sub):

```python
import cereal.messaging as messaging

# Subscribe to messages
sm = messaging.SubMaster(['carState', 'controlsState'])

# Publish messages
pm = messaging.PubMaster(['sendcan'])

# Main loop
while True:
    sm.update()  # Wait for new messages

    if sm.updated['carState']:
        # Process new car state
        car_state = sm['carState']

    # Send CAN messages
    msg = messaging.new_message('sendcan')
    pm.send('sendcan', msg)
```

All message types are defined in [cereal/log.capnp](cereal/log.capnp).

### Process management
The [system/manager/manager.py](system/manager/manager.py) orchestrates all processes:
- Process definitions in [system/manager/process_config.py](system/manager/process_config.py)
- Conditional execution based on vehicle state (`started`/`onroad`), hardware, and parameters
- Automatic restart on crashes with backoff

Key processes run at different rates:
- **controlsd**: 100Hz (steering/throttle/brake control)
- **modeld**: 20Hz (neural network inference)
- **plannerd**: 20Hz (trajectory planning)
- **card**: 100Hz (CAN message parsing)

### Real-time constraints
Critical processes use real-time scheduling:
```python
from openpilot.common.realtime import Ratekeeper, config_realtime_process

config_realtime_process(cores=1, priority=51)
rk = Ratekeeper(100)  # 100 Hz

while True:
    # Do work
    rk.keep_time()  # Sleep to maintain rate
```

## Development Tools

### Replay system
Replay recorded drives for debugging:
```bash
# Replay a route
tools/replay/replay --route "route_name|segment_number"

# Replay with specific process
REPLAY=1 python -m openpilot.selfdrive.controls.controlsd
```

### Cabana
View and analyze CAN messages:
```bash
tools/cabana/cabana
```

### Simulator

Run openpilot with MetaDrive simulator:
```bash
cd tools/sim
./launch_openpilot.sh
```

Run openpilot with CARLA simulator:
```bash
# Terminal 1: Start CARLA
./CarlaUE4.sh

# Terminal 2: Start openpilot
./tools/sim/launch_openpilot_carla.sh

# Terminal 3: Start CARLA bridge
./tools/sim/run_bridge_carla.py

# See tools/sim/QUICKSTART_CARLA.md for details
```

## Important Coding Conventions

### Import style
Always use absolute imports with the `openpilot.` prefix:
```python
# Correct
from openpilot.common.params import Params
from openpilot.selfdrive.controls.lib import drive_helpers
import cereal.messaging as messaging

# Incorrect (will trigger ruff error)
from common.params import Params
from selfdrive.controls.lib import drive_helpers
```

### Parameter storage
Use `Params()` for persistent configuration:
```python
from openpilot.common.params import Params

params = Params()
params.put("MyParam", "value")
value = params.get("MyParam")
params.put_bool("MyFlag", True)
```

### Logging
Use `cloudlog` for structured logging:
```python
from openpilot.common.swaglog import cloudlog

cloudlog.info("message")
cloudlog.warning("warning message")
cloudlog.error("error message")
```

### Time
Always use monotonic time, never `time.time()`:
```python
import time

# Correct
current_time = time.monotonic()

# Incorrect (will trigger ruff error)
current_time = time.time()
```

### Hardware abstraction
Access hardware through the abstraction layer:
```python
from openpilot.system.hardware import HARDWARE, PC, TICI

if HARDWARE.is_tici():
    # Device-specific code
    pass
```

## Car Integration

Car-specific code lives in [selfdrive/car/](selfdrive/car/):
- Each manufacturer has a subdirectory (e.g., `toyota/`, `honda/`)
- `interface.py` provides the `CarInterface` class
- `values.py` defines supported models in `CAR` enum
- `carstate.py` parses CAN messages to populate `carState`
- `carcontroller.py` generates control CAN messages

When working on car ports, see [docs/car-porting/](docs/car-porting/).

## Safety Model

The safety model is **enforced by panda** (CAN interface hardware):
- Safety code written in C: [panda/board/safety/](panda/board/safety/)
- Tests: [panda/tests/safety/](panda/tests/safety/)
- Limits steering angle, rate, torque based on vehicle speed
- Disables on driver intervention
- **Never modify safety code without extensive testing**

## Submitting Changes

openpilot priorities: **safety > stability > quality > features**

### Pull request guidelines
- PRs should target the `master` branch
- Include verification: how did you test this?
- Keep PRs focused and under 500 lines when possible
- Run tests locally before submitting: `pytest -n logical`
- Ensure CI passes (build + tests)

### What gets merged
- Bug fixes with clear reproduction
- Car ports following the [car porting guide](docs/car-porting/)
- Performance improvements with benchmarks
- Code cleanup removing unused code

### What doesn't get merged
- Style-only changes
- Large PRs without clear structure
- New features (openpilot is feature-complete; refinement focused)
- UI design changes (no review process yet)

See [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) for details.

## Environment Variables

Useful for development/debugging:
- `REPLAY=1` - Disable real hardware, use replay mode
- `SIMULATION=1` - Disable camera/sensors
- `NOBOARD=1` - Skip panda initialization
- `TESTING_CLOSET=1` - Special test environment mode
- `USE_WEBCAM=1` - Use USB camera instead of device cameras
- `SKIP_FW_QUERY=1` - Skip firmware version checks

## Additional Resources

- Official docs: https://docs.comma.ai
- Community wiki: https://github.com/commaai/openpilot/wiki
- Discord: https://discord.comma.ai
- Supported cars: [docs/CARS.md](docs/CARS.md)
- Architecture details: [docs/contributing/architecture.md](docs/contributing/architecture.md)
