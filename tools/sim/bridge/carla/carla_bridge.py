"""
CARLA Bridge for openpilot

This bridge connects openpilot to the CARLA simulator.
Based on the MetaDrive bridge implementation.
"""
import math
from multiprocessing import Queue

from openpilot.tools.sim.bridge.common import SimulatorBridge
from openpilot.tools.sim.bridge.carla.carla_world import CarlaWorld


class CarlaBridge(SimulatorBridge):
  """Bridge between openpilot and CARLA simulator"""

  TICKS_PER_FRAME = 5

  def __init__(self, dual_camera, high_quality, host='localhost', port=2000,
               town='Town01', test_duration=math.inf, test_run=False):
    """
    Initialize CARLA bridge

    Args:
      dual_camera: Enable wide camera in addition to road camera
      high_quality: Use high quality rendering (not used currently)
      host: CARLA server host
      port: CARLA server port
      town: CARLA town/map to use (Town01-Town12, Town15)
      test_duration: Duration for test runs
      test_run: Whether this is a test run
    """
    super().__init__(dual_camera, high_quality)

    self.host = host
    self.port = port
    self.town = town
    self.should_render = True  # CARLA requires rendering
    self.test_run = test_run
    self.test_duration = test_duration if self.test_run else math.inf

  def spawn_world(self, queue: Queue):
    """Create and return a CarlaWorld instance"""
    return CarlaWorld(
      queue=queue,
      host=self.host,
      port=self.port,
      town=self.town,
      dual_camera=self.dual_camera,
      test_duration=self.test_duration,
      test_run=self.test_run
    )
