# openpilot Simulator Integration

openpilot supports two simulators for testing and development:
- **CARLA**: High-fidelity Unreal Engine simulator with detailed environments
- **MetaDrive**: Lightweight procedural simulator for rapid testing

## Quick Start

### CARLA (Recommended for realistic testing)

**1. Initial Setup** (one-time)
```bash
cd /path/to/openpilot
./tools/sim/quick_setup.sh
```

This script will:
- Install Docker and NVIDIA Container Toolkit
- Setup CARLA 0.9.16 in Docker
- Install CARLA Python package in openpilot virtual environment

**2. Start CARLA Server**
```bash
cd ~/carla-docker
docker-compose up -d
docker-compose logs -f carla  # Optional: view logs
```

**3. Test Connection**
```bash
cd /path/to/openpilot
source .venv/bin/activate
python3 ./tools/sim/test_carla_connection.py
```

**4. Launch openpilot**
```bash
./tools/sim/launch_openpilot_carla.sh
```

**5. Run Bridge** (in another terminal)
```bash
cd /path/to/openpilot
./tools/sim/run_bridge_carla.py
```

### MetaDrive (Lightweight alternative)

**1. Launch openpilot**
```bash
./tools/sim/launch_openpilot.sh
```

**2. Run Bridge**
```bash
./tools/sim/run_bridge.py
```

---

## Controls

Both simulators use the same keyboard controls:

| Key | Function |
|-----|----------|
| **1** | Cruise Resume / Accel |
| **2** | Cruise Set / Decel |
| **3** | Cruise Cancel |
| **r** | Reset vehicle |
| **i** | Toggle ignition |
| **q** | Quit |
| **w/a/s/d** | Manual control |

**Engaging openpilot:**
1. Press **2** to set cruise control
2. Press **1** to increase speed
3. openpilot will engage automatically

**Disengaging:**
- Press **s** (brake) or **3** (cancel cruise)

---

## CARLA Configuration

### Different Maps

```bash
# Urban environment
./tools/sim/run_bridge_carla.py --town Town03

# Highway
./tools/sim/run_bridge_carla.py --town Town04

# Large diverse map
./tools/sim/run_bridge_carla.py --town Town12
```

**Available Towns:**
- **Town01**: Basic residential/commercial layout
- **Town02**: Compact with varied buildings
- **Town03**: Larger urban with downtown
- **Town04**: Small town with highway
- **Town05**: Dense downtown
- **Town06**: Low density with highways
- **Town07**: Rural narrow roads
- **Town10**: Downtown urban
- **Town11**: Large unstructured roads
- **Town12**: Large diverse zones (recommended)

### Dual Camera Mode

Enable wide-angle camera (120° FOV) alongside main camera (90° FOV):
```bash
./tools/sim/run_bridge_carla.py --dual_camera
```

### Remote CARLA Server

```bash
./tools/sim/run_bridge_carla.py --host 192.168.1.100 --port 2000
```

### Joystick/Steering Wheel

```bash
./tools/sim/run_bridge_carla.py --joystick
```

---

## Architecture

### How It Works

```
CARLA/MetaDrive Simulator
         ↓
  Camera, GPS, IMU, Vehicle State
         ↓
    Bridge (Translation Layer)
         ↓
  openpilot (cereal messaging)
         ↓
  Steering, Throttle, Brake Commands
         ↓
    Bridge (Translation Layer)
         ↓
CARLA/MetaDrive Simulator
```

### Bridge Components

1. **SimulatorBridge** (base class)
   - Manages sensor data flow
   - Translates control commands
   - Handles timing/synchronization

2. **CarlaBridge** / **MetaDriveBridge**
   - Simulator-specific implementations
   - Connects to simulator API
   - Manages vehicle and sensors

3. **Data Translation**
   - Camera images → `roadCameraState` / `wideRoadCameraState`
   - Vehicle state → `carState`
   - GPS/IMU → `gpsLocationExternal` / `accelerometer` / `gyroscope`
   - openpilot controls → simulator vehicle controls

---

## Troubleshooting

### CARLA won't start

**Check Docker status:**
```bash
cd ~/carla-docker
docker-compose ps
docker-compose logs carla
```

**Restart CARLA:**
```bash
docker-compose down
docker-compose up -d
```

### Connection refused

1. Verify CARLA is running: `docker-compose ps`
2. Check port 2000 is open: `nc -zv localhost 2000`
3. Ensure firewall isn't blocking connection

### No module named 'carla'

```bash
cd /path/to/openpilot
source .venv/bin/activate
uv pip install carla==0.9.16
```

### Poor performance / Low FPS

**Already optimized in Docker setup:**
- CARLA runs with `-quality-level=Low`
- Uses Xvfb (headless rendering)

**Additional tips:**
- Use simpler towns: `--town Town01` or `--town Town02`
- Close other GPU applications
- Update GPU drivers

### Camera not showing in openpilot

1. Restart all processes (CARLA, openpilot, bridge)
2. Check CARLA logs for errors
3. Verify bridge is receiving camera data (debug output)

---

## Comparison: CARLA vs MetaDrive

| Feature | CARLA | MetaDrive |
|---------|-------|-----------|
| **Realism** | High (Unreal Engine 4) | Medium (Panda3D) |
| **Performance** | GPU-intensive | Lightweight |
| **Maps** | Detailed city environments | Procedural tracks |
| **Setup** | Docker + GPU | Bundled with pip |
| **Customization** | Extensive | Limited |
| **Best For** | Realistic validation | Quick iteration |

---

## Advanced Usage

### Add Traffic (CARLA)

Edit [bridge/carla/carla_world.py](bridge/carla/carla_world.py):
```python
# In __init__ method, add:
self.traffic_manager = self.client.get_trafficmanager(8000)
# Spawn traffic vehicles (see CARLA docs)
```

### Change Weather (CARLA)

```python
# In carla_world.py
weather = carla.WeatherParameters(
    cloudiness=80.0,
    precipitation=30.0,
    sun_altitude_angle=70.0
)
self.world.set_weather(weather)
```

### Record Drives

openpilot automatically logs data. Replay using:
```bash
tools/replay/replay --route "route_name|segment_number"
```

---

## Development

### File Structure

```
tools/sim/
├── bridge/
│   ├── carla/
│   │   ├── carla_bridge.py    # CARLA bridge implementation
│   │   └── carla_world.py     # CARLA connection/sensors
│   ├── metadrive/
│   │   └── metadrive_bridge.py
│   └── common.py              # SimulatorBridge base class
├── run_bridge_carla.py        # CARLA launcher
├── run_bridge.py              # MetaDrive launcher
├── launch_openpilot_carla.sh  # openpilot launcher for CARLA
├── launch_openpilot.sh        # openpilot launcher for MetaDrive
├── test_carla_connection.py   # Connection test utility
└── quick_setup.sh             # CARLA Docker setup script
```

### Adding New Simulators

1. Create a new bridge class inheriting from `SimulatorBridge`
2. Implement required methods: `_get_camera_data`, `_fetch_imu`, etc.
3. Create a launcher script similar to `run_bridge_carla.py`

See [bridge/carla/carla_bridge.py](bridge/carla/carla_bridge.py) as a reference implementation.

---

## Next Steps

- Experiment with different towns and weather
- Add traffic and pedestrians (edit carla_world.py)
- Test edge cases (tight turns, highways, parking)
- Record and analyze drives
- Contribute improvements to the bridge code
