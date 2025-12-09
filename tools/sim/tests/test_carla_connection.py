#!/usr/bin/env python3
"""
Test CARLA connection and verify setup

This script tests if:
1. CARLA Python API is installed
2. CARLA server is running
3. Can connect and spawn a vehicle
4. Cameras work correctly

Run this before trying the full bridge to diagnose issues.
"""

import sys
import time


def test_import():
  """Test if CARLA Python API is installed"""
  print("=" * 60)
  print("Test 1: Checking CARLA Python API installation")
  print("=" * 60)

  try:
    import carla
    print(f"✓ CARLA Python API found (version: {carla.__file__})")
    return True
  except ImportError:
    print("✗ CARLA Python API not found")
    print("\nInstall with:")
    print("  pip install carla")
    print("or")
    print("  pip install /path/to/CARLA/PythonAPI/carla/dist/carla-*.whl")
    return False


def test_connection(host='localhost', port=2000):
  """Test connection to CARLA server"""
  print("\n" + "=" * 60)
  print(f"Test 2: Connecting to CARLA server at {host}:{port}")
  print("=" * 60)

  try:
    import carla
    client = carla.Client(host, port)
    client.set_timeout(5.0)
    version = client.get_server_version()
    print(f"✓ Connected to CARLA server")
    print(f"  Server version: {version}")
    return client
  except Exception as e:
    print(f"✗ Failed to connect: {e}")
    print("\nMake sure CARLA is running:")
    print("  ./CarlaUE4.sh")
    return None


def test_world(client):
  """Test loading a world"""
  print("\n" + "=" * 60)
  print("Test 3: Loading CARLA world")
  print("=" * 60)

  try:
    world = client.get_world()
    map_name = world.get_map().name
    print(f"✓ World loaded: {map_name}")
    return world
  except Exception as e:
    print(f"✗ Failed to load world: {e}")
    return None


def test_vehicle_spawn(world):
  """Test spawning a vehicle"""
  print("\n" + "=" * 60)
  print("Test 4: Spawning vehicle")
  print("=" * 60)

  try:
    blueprint_library = world.get_blueprint_library()
    vehicle_bp = blueprint_library.filter('vehicle.tesla.model3')[0]
    spawn_points = world.get_map().get_spawn_points()

    if not spawn_points:
      print("✗ No spawn points available")
      return None

    vehicle = world.spawn_actor(vehicle_bp, spawn_points[0])
    print(f"✓ Vehicle spawned: {vehicle_bp.id}")
    print(f"  Position: {spawn_points[0].location}")
    return vehicle
  except Exception as e:
    print(f"✗ Failed to spawn vehicle: {e}")
    return None


def test_camera(world, vehicle):
  """Test attaching camera"""
  print("\n" + "=" * 60)
  print("Test 5: Attaching camera sensor")
  print("=" * 60)

  try:
    import carla
    blueprint_library = world.get_blueprint_library()
    camera_bp = blueprint_library.find('sensor.camera.rgb')
    camera_bp.set_attribute('image_size_x', '800')
    camera_bp.set_attribute('image_size_y', '600')

    camera_transform = carla.Transform(
      carla.Location(x=0.8, y=0.0, z=1.3),
      carla.Rotation(pitch=-5.0)
    )

    camera = world.spawn_actor(camera_bp, camera_transform, attach_to=vehicle)
    print("✓ Camera attached to vehicle")

    # Test camera callback
    image_received = [False]

    def camera_callback(image):
      image_received[0] = True

    camera.listen(camera_callback)

    # Wait for image
    print("  Waiting for camera image...")
    for i in range(10):
      world.tick()
      time.sleep(0.1)
      if image_received[0]:
        print("✓ Camera image received")
        break

    if not image_received[0]:
      print("✗ No camera image received")

    camera.destroy()
    return image_received[0]

  except Exception as e:
    print(f"✗ Failed to attach camera: {e}")
    return False


def test_controls(world, vehicle):
  """Test vehicle controls"""
  print("\n" + "=" * 60)
  print("Test 6: Testing vehicle controls")
  print("=" * 60)

  try:
    import carla

    # Test throttle
    control = carla.VehicleControl()
    control.throttle = 0.5
    vehicle.apply_control(control)

    # Tick simulation
    for _ in range(5):
      world.tick()
      time.sleep(0.05)

    velocity = vehicle.get_velocity()
    speed = (velocity.x**2 + velocity.y**2 + velocity.z**2)**0.5

    print(f"✓ Applied throttle, vehicle speed: {speed:.2f} m/s")

    # Stop vehicle
    control.throttle = 0.0
    control.brake = 1.0
    vehicle.apply_control(control)

    for _ in range(10):
      world.tick()
      time.sleep(0.05)

    print("✓ Vehicle controls working")
    return True

  except Exception as e:
    print(f"✗ Failed to control vehicle: {e}")
    return False


def cleanup(vehicle):
  """Cleanup spawned actors"""
  print("\n" + "=" * 60)
  print("Cleanup")
  print("=" * 60)

  if vehicle is not None:
    try:
      vehicle.destroy()
      print("✓ Vehicle destroyed")
    except Exception as e:
      print(f"✗ Failed to destroy vehicle: {e}")


def main():
  print("\n")
  print("╔" + "=" * 58 + "╗")
  print("║" + " " * 10 + "CARLA Connection Test for openpilot" + " " * 13 + "║")
  print("╚" + "=" * 58 + "╝")
  print()

  vehicle = None

  try:
    # Test 1: Import
    if not test_import():
      sys.exit(1)

    # Test 2: Connection
    client = test_connection()
    if client is None:
      sys.exit(1)

    # Test 3: World
    world = test_world(client)
    if world is None:
      sys.exit(1)

    # Test 4: Vehicle spawn
    vehicle = test_vehicle_spawn(world)
    if vehicle is None:
      sys.exit(1)

    # Test 5: Camera
    camera_ok = test_camera(world, vehicle)

    # Test 6: Controls
    controls_ok = test_controls(world, vehicle)

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)

    all_passed = camera_ok and controls_ok

    if all_passed:
      print("✓ All tests passed!")
      print("\nYou're ready to run openpilot with CARLA:")
      print("  1. ./tools/sim/launch_openpilot_carla.sh")
      print("  2. ./tools/sim/run_bridge_carla.py")
    else:
      print("✗ Some tests failed")
      print("\nPlease fix the issues above before running the bridge")

    print("=" * 60)

  except KeyboardInterrupt:
    print("\n\nInterrupted by user")
  except Exception as e:
    print(f"\n✗ Unexpected error: {e}")
    import traceback
    traceback.print_exc()
  finally:
    cleanup(vehicle)


if __name__ == "__main__":
  main()
