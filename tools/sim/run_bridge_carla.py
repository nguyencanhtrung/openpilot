#!/usr/bin/env python3
"""
CARLA Bridge Runner for openpilot

This script launches the bridge between openpilot and CARLA simulator.
Make sure CARLA is running before executing this script.

Usage:
  ./run_bridge_carla.py --town Town01 --host localhost --port 2000
"""
import argparse
from typing import Any
from multiprocessing import Queue

from openpilot.tools.sim.bridge.carla.carla_bridge import CarlaBridge


def create_bridge(dual_camera, high_quality, host, port, town):
  """Create CARLA bridge instance"""
  queue: Any = Queue()

  simulator_bridge = CarlaBridge(
    dual_camera=dual_camera,
    high_quality=high_quality,
    host=host,
    port=port,
    town=town
  )
  simulator_process = simulator_bridge.run(queue)

  return queue, simulator_process, simulator_bridge


def parse_args(add_args=None):
  parser = argparse.ArgumentParser(
    description='Bridge between openpilot and CARLA simulator.',
    formatter_class=argparse.RawDescriptionHelpFormatter,
    epilog="""
Examples:
  # Connect to local CARLA server with default settings
  ./run_bridge_carla.py

  # Connect to remote CARLA server
  ./run_bridge_carla.py --host 192.168.1.100 --port 2000

  # Use different town/map
  ./run_bridge_carla.py --town Town03

  # Enable dual camera mode
  ./run_bridge_carla.py --dual_camera

Available CARLA Towns:
  Town01 - Basic town layout
  Town02 - Small town with variety of structures
  Town03 - Larger urban map with more variety
  Town04 - Small town with a highway
  Town05 - Urban downtown with multiple lanes
  Town06 - Low density town with many highways
  Town07 - Rural environment
  Town10 - Downtown urban environment
  Town11 - Large map with unstructured roads
  Town12 - Large map with regions of different morphology
  Town15 - Town with environment variety
    """
  )
  parser.add_argument('--host', default='localhost',
                      help='CARLA server host (default: localhost)')
  parser.add_argument('--port', type=int, default=2000,
                      help='CARLA server port (default: 2000)')
  parser.add_argument('--town', default='Town01',
                      help='CARLA town/map to load (default: Town01)')
  parser.add_argument('--joystick', action='store_true',
                      help='Use joystick/steering wheel for manual control')
  parser.add_argument('--dual_camera', action='store_true',
                      help='Enable wide camera in addition to road camera')
  parser.add_argument('--high_quality', action='store_true',
                      help='Use high quality rendering (not implemented)')

  return parser.parse_args(add_args)


def main():
  args = parse_args()

  print("=" * 60)
  print("CARLA Bridge for openpilot")
  print("=" * 60)
  print(f"Connecting to: {args.host}:{args.port}")
  print(f"Town: {args.town}")
  print(f"Dual camera: {args.dual_camera}")
  print("=" * 60)
  print("\nMake sure CARLA is running!")
  print("Start CARLA with: ./CarlaUE4.sh\n")
  print("Controls:")
  print("  1 - Cruise Resume / Accel")
  print("  2 - Cruise Set / Decel")
  print("  3 - Cruise Cancel")
  print("  r - Reset vehicle")
  print("  i - Toggle ignition")
  print("  q - Quit")
  print("  wasd - Manual control")
  print("=" * 60)

  try:
    queue, simulator_process, simulator_bridge = create_bridge(
      args.dual_camera,
      args.high_quality,
      args.host,
      args.port,
      args.town
    )

    if args.joystick:
      # Start input poll for joystick
      from openpilot.tools.sim.lib.manual_ctrl import wheel_poll_thread
      wheel_poll_thread(queue)
    else:
      # Start input poll for keyboard
      from openpilot.tools.sim.lib.keyboard_ctrl import keyboard_poll_thread
      keyboard_poll_thread(queue)

    simulator_bridge.shutdown()
    simulator_process.join()

  except KeyboardInterrupt:
    print("\n\nShutting down...")
  except Exception as e:
    print(f"\n\nError: {e}")
    print("\nTroubleshooting:")
    print("1. Make sure CARLA is running: ./CarlaUE4.sh")
    print("2. Check host and port are correct")
    print("3. Verify CARLA Python API is installed: pip install carla")
    raise


if __name__ == "__main__":
  main()
