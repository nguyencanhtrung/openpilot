# CARLA Integration

## Overview

This document summarizes the CARLA simulator integration for openpilot, implemented as an alternative to the existing MetaDrive simulator.

## What Was Implemented

### 1. CARLA Bridge Architecture

Following the existing `SimulatorBridge` pattern, we created:

```
tools/sim/bridge/carla/
├── __init__.py
├── carla_bridge.py       # Main bridge class
└── carla_world.py        # CARLA world interface
```

### 2. Key Components

#### CarlaBridge ([carla_bridge.py](carla/carla_bridge.py))
- Inherits from `SimulatorBridge`
- Configurable CARLA connection (host, port, town)
- Supports dual camera mode (road + wide cameras)
- Implements `spawn_world()` to create CarlaWorld instance

#### CarlaWorld ([carla_world.py](carla/carla_world.py))
- Inherits from `World` abstract class
- Manages CARLA client connection
- Spawns vehicle (Tesla Model 3)
- Attaches RGB cameras with proper FOV and mounting
- Implements required methods:
  - `apply_controls()` - Sends steering/throttle/brake to CARLA
  - `read_sensors()` - Reads vehicle state, GPS, IMU
  - `read_cameras()` - Camera data via callbacks
  - `tick()` - Advances simulation
  - `reset()` - Resets vehicle position
  - `close()` - Cleanup

### 3. Data Flow

```
CARLA → CarlaWorld → SimulatorBridge → openpilot
  ↑                                        ↓
  └────────── Control Commands ←──────────┘
```

**From CARLA to openpilot:**
- RGB camera images (1928x1208, 90° FOV road, 120° FOV wide)
- Vehicle state (position, velocity, acceleration)
- IMU data (accelerometer, gyroscope)
- GPS coordinates (converted from XY)
- Steering angle

**From openpilot to CARLA:**
- Steering angle (converted to -1 to 1 ratio)
- Throttle (0 to 1)
- Brake (0 to 1)

### 4. Scripts and Documentation

Created comprehensive documentation and helper scripts:

1. **[run_bridge_carla.py](run_bridge_carla.py)** - Main bridge launcher with CLI args
2. **[launch_openpilot_carla.sh](launch_openpilot_carla.sh)** - Convenience script for openpilot


## Architecture Decisions

### Why This Approach?

1. **Follows Existing Pattern**: Mirrors MetaDrive implementation for consistency
2. **Minimal Core Changes**: No modifications to openpilot core required
3. **Drop-in Replacement**: Can switch between MetaDrive and CARLA easily
4. **Extensible**: Easy to add more simulators following this pattern

### Key Design Choices

1. **Synchronous Mode**: CARLA runs in synchronous mode for deterministic simulation
2. **Tesla Model 3**: Chosen for realistic camera mounting points
3. **Shared Memory**: Camera images use multiprocessing shared arrays (fast IPC)
4. **Camera Positioning**: Mounted at (0.8m, 0.0m, 1.3m) to simulate hood mount
5. **FOV Settings**: 90° for road camera, 120° for wide camera
6. **Fixed Delta Time**: 0.05s (20 FPS) for stable simulation

## Usage

### Basic Usage

```bash
# Terminal 1: CARLA
./CarlaUE4.sh

# Terminal 2: openpilot
./tools/sim/launch_openpilot_carla.sh

# Terminal 3: Bridge
./tools/sim/run_bridge_carla.py
```

### Advanced Usage

```bash
# Different town
./tools/sim/run_bridge_carla.py --town Town03

# Remote CARLA server
./tools/sim/run_bridge_carla.py --host 192.168.1.100 --port 2000

# Dual camera mode
./tools/sim/run_bridge_carla.py --dual_camera

# Joystick control
./tools/sim/run_bridge_carla.py --joystick
```

## Comparison: CARLA vs MetaDrive

| Aspect | CARLA | MetaDrive |
|--------|-------|-----------|
| **Graphics Engine** | Unreal Engine 4 | Panda3D |
| **Realism** | High fidelity | Medium |
| **Performance** | GPU-intensive | Lighter |
| **Maps** | Detailed cities (12+ towns) | Procedural tracks |
| **Setup** | Separate binary | Python package |
| **Customization** | Extensive API | Limited |
| **Community** | Large (automotive industry) | Growing |
| **Traffic** | Realistic traffic simulation | Basic |
| **Weather** | Dynamic weather system | Limited |
| **Sensors** | 20+ sensor types | Basic cameras |
| **Best For** | Realistic testing, validation | Quick prototyping |

## Testing Recommendations

### 1. Basic Functionality
- [ ] Vehicle spawns correctly
- [ ] Cameras provide images to openpilot
- [ ] openpilot can engage
- [ ] Steering control works
- [ ] Throttle/brake control works

### 2. Different Environments
- [ ] Test on Town01 (simple)
- [ ] Test on Town03 (urban)
- [ ] Test on Town04 (highway)
- [ ] Test on Town05 (complex)

### 3. Edge Cases
- [ ] Vehicle reset works
- [ ] Collision detection
- [ ] Engagement/disengagement
- [ ] Manual control override
- [ ] Bridge reconnection after CARLA restart

### 4. Performance
- [ ] Stable framerate (20 FPS)
- [ ] Low latency controls
- [ ] Camera feed responsive
- [ ] CPU/GPU usage acceptable

## Potential Enhancements

### Short Term
1. **Weather Control**: Add CLI args for rain, fog, sun angle
2. **Traffic**: Enable configurable traffic density
3. **Multiple Vehicles**: Support spawning at different locations
4. **Sensor Suite**: Add LIDAR, depth cameras, radar
5. **Spawn Point Selection**: Choose from available spawn points

### Medium Term
1. **Scenario Recording**: Record CARLA scenarios for replay
2. **Autopilot Comparison**: Compare openpilot vs CARLA autopilot
3. **Metrics Collection**: Distance traveled, interventions, etc.
4. **Multi-Camera Rig**: Support 3+ cameras
5. **Night Driving**: Test with different lighting conditions

### Long Term
1. **Co-Simulation**: Multiple openpilot instances in same CARLA world
2. **Map Generation**: Custom maps for specific test scenarios
3. **Adversarial Testing**: Intentional challenging scenarios
4. **Hardware-in-Loop**: Connect to real panda via bridge
5. **ROS Bridge**: Integrate with ROS ecosystem

## Known Limitations

1. **CARLA Required**: Must have CARLA installed separately
2. **GPU Intensive**: Requires decent GPU for good performance
3. **Linux/Windows Only**: CARLA doesn't support macOS well
4. **Memory Usage**: Higher memory footprint than MetaDrive
5. **Startup Time**: CARLA takes longer to initialize

## Troubleshooting Guide

### Common Issues

1. **Connection Failed**
   - Ensure CARLA is running
   - Check port 2000 is not blocked
   - Verify CARLA version compatibility

2. **Poor Performance**
   - Use `-quality-level=Low` in CARLA
   - Choose simpler town (Town01)
   - Close other GPU applications

3. **Camera Issues**
   - Check synchronous mode is enabled
   - Verify camera attachment to vehicle
   - Restart bridge if cameras freeze

4. **Control Latency**
   - Ensure CARLA is in synchronous mode
   - Check system isn't overloaded
   - Verify fixed_delta_seconds setting

## Future Work

1. **Testing**: Add pytest tests for CARLA bridge
2. **CI Integration**: Add CARLA tests to GitHub Actions (if feasible)
3. **Performance Tuning**: Optimize camera callbacks and control loop
4. **Documentation**: Add video tutorials
5. **Examples**: Create example scenarios (lane keeping, ACC, etc.)
