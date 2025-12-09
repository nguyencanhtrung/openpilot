"""
CARLA World implementation for openpilot bridge

Handles CARLA connection, vehicle spawning, sensor setup, and data streaming.
"""
import ctypes
import math
import multiprocessing
import numpy as np
import time
import weakref

from multiprocessing import Array
from typing import Optional

from openpilot.tools.sim.bridge.common import QueueMessage, QueueMessageType
from openpilot.tools.sim.lib.common import SimulatorState, World, vec3
from openpilot.tools.sim.lib.camerad import W, H


class CarlaWorld(World):
  """CARLA simulator world interface"""

  def __init__(self, queue, host, port, town, dual_camera, test_duration, test_run):
    super().__init__(dual_camera)

    self.status_q = queue
    self.host = host
    self.port = port
    self.town = town
    self.test_run = test_run
    self.test_duration = test_duration

    # Shared memory for camera images
    self.camera_array = Array(ctypes.c_uint8, W*H*3)
    self.road_image = np.frombuffer(self.camera_array.get_obj(), dtype=np.uint8).reshape((H, W, 3))

    if dual_camera:
      self.wide_camera_array = Array(ctypes.c_uint8, W*H*3)
      self.wide_road_image = np.frombuffer(self.wide_camera_array.get_obj(), dtype=np.uint8).reshape((H, W, 3))
    else:
      self.wide_camera_array = None

    # CARLA connection
    self.client = None
    self.world = None
    self.vehicle = None
    self.camera_road = None
    self.camera_wide = None
    self.collision_sensor = None

    # Vehicle state
    self.steer_angle = 0.0
    self.throttle = 0.0
    self.brake = 0.0
    self.vehicle_transform = None

    # Test tracking
    self.first_engage = None
    self.last_check_timestamp = 0
    self.distance_moved = 0
    self.vehicle_last_pos = None

    # Initialize CARLA
    self._init_carla()

  def _init_carla(self):
    """Initialize connection to CARLA and spawn vehicle with sensors"""
    try:
      import carla
    except ImportError:
      raise ImportError(
        "CARLA Python API not found. Install it with:\n"
        "pip install carla\n"
        "Or download from: https://github.com/carla-simulator/carla/releases"
      )

    print("----------------------------------------------------------")
    print(f"---- Connecting to CARLA at {self.host}:{self.port} ----")
    print("----------------------------------------------------------")

    # Connect to CARLA
    self.client = carla.Client(self.host, self.port)
    self.client.set_timeout(10.0)

    # Load world
    self.world = self.client.load_world(self.town)
    print(f"Loaded CARLA world: {self.town}")

    # Set synchronous mode
    settings = self.world.get_settings()
    settings.synchronous_mode = True
    settings.fixed_delta_seconds = 0.05  # 20 FPS
    self.world.apply_settings(settings)

    # Get blueprint library
    blueprint_library = self.world.get_blueprint_library()

    # Spawn vehicle (Tesla Model 3 for better camera mounting)
    vehicle_bp = blueprint_library.filter('vehicle.tesla.model3')[0]
    spawn_points = self.world.get_map().get_spawn_points()
    spawn_point = spawn_points[0] if spawn_points else carla.Transform()

    self.vehicle = self.world.spawn_actor(vehicle_bp, spawn_point)
    print(f"Spawned vehicle: {vehicle_bp.id}")

    # Attach road camera (main front camera)
    camera_bp = blueprint_library.find('sensor.camera.rgb')
    camera_bp.set_attribute('image_size_x', str(W))
    camera_bp.set_attribute('image_size_y', str(H))
    camera_bp.set_attribute('fov', '90')  # Field of view

    # Camera mounting position (approximate comma device position)
    camera_transform = carla.Transform(
      carla.Location(x=0.8, y=0.0, z=1.3),  # Hood mount position
      carla.Rotation(pitch=-5.0)  # Slight downward angle
    )

    self.camera_road = self.world.spawn_actor(
      camera_bp,
      camera_transform,
      attach_to=self.vehicle
    )
    self.camera_road.listen(lambda image: self._process_road_camera(image))
    print("Attached road camera")

    # Attach wide camera if dual camera mode
    if self.dual_camera:
      camera_wide_bp = blueprint_library.find('sensor.camera.rgb')
      camera_wide_bp.set_attribute('image_size_x', str(W))
      camera_wide_bp.set_attribute('image_size_y', str(H))
      camera_wide_bp.set_attribute('fov', '120')  # Wider FOV

      self.camera_wide = self.world.spawn_actor(
        camera_wide_bp,
        camera_transform,
        attach_to=self.vehicle
      )
      self.camera_wide.listen(lambda image: self._process_wide_camera(image))
      print("Attached wide camera")

    # Attach collision sensor
    collision_bp = blueprint_library.find('sensor.other.collision')
    self.collision_sensor = self.world.spawn_actor(
      collision_bp,
      carla.Transform(),
      attach_to=self.vehicle
    )
    self.collision_sensor.listen(lambda event: self._on_collision(event))

    # Initial tick to stabilize
    for _ in range(10):
      self.world.tick()

    # Get initial position
    transform = self.vehicle.get_transform()
    self.vehicle_last_pos = [transform.location.x, transform.location.y]
    self.vehicle_transform = transform

    self.status_q.put(QueueMessage(QueueMessageType.START_STATUS, "started"))
    print("CARLA world initialized and ready!")

  def _process_road_camera(self, image):
    """Process road camera image from CARLA"""
    # Convert CARLA image to numpy array
    array = np.frombuffer(image.raw_data, dtype=np.uint8)
    array = array.reshape((H, W, 4))  # BGRA format
    array = array[:, :, :3]  # Drop alpha channel
    array = array[:, :, ::-1]  # BGR to RGB

    # Copy to shared memory
    np.copyto(self.road_image, array)
    self.image_lock.release()

  def _process_wide_camera(self, image):
    """Process wide camera image from CARLA"""
    if not self.dual_camera:
      return

    # Convert CARLA image to numpy array
    array = np.frombuffer(image.raw_data, dtype=np.uint8)
    array = array.reshape((H, W, 4))  # BGRA format
    array = array[:, :, :3]  # Drop alpha channel
    array = array[:, :, ::-1]  # BGR to RGB

    # Copy to shared memory
    np.copyto(self.wide_road_image, array)

  def _on_collision(self, event):
    """Handle collision events"""
    print(f"Collision detected with {event.other_actor.type_id}")
    # Optionally terminate on collision
    # self.exit_event.set()

  def apply_controls(self, steer_angle, throttle_out, brake_out):
    """Apply control commands to CARLA vehicle"""
    if self.vehicle is None:
      return

    import carla

    # Convert steering angle to steering ratio (-1 to 1)
    # Typical car steering ratio is around 15:1
    steer_ratio = steer_angle / 40.0  # Max ~40 degrees
    steer_ratio = np.clip(steer_ratio, -1.0, 1.0)

    # Create control command
    control = carla.VehicleControl()
    control.steer = float(steer_ratio)
    control.throttle = float(np.clip(throttle_out, 0.0, 1.0))
    control.brake = float(np.clip(brake_out, 0.0, 1.0))
    control.hand_brake = False
    control.manual_gear_shift = False

    # Apply control
    self.vehicle.apply_control(control)

    # Store for state reading
    self.steer_angle = steer_angle
    self.throttle = throttle_out
    self.brake = brake_out

  def read_state(self):
    """Read simulation state (collisions, completion, etc.)"""
    # Check for test duration timeout
    if self.first_engage is not None:
      elapsed = time.monotonic() - self.first_engage
      if elapsed >= self.test_duration:
        self.status_q.put(QueueMessage(
          QueueMessageType.TERMINATION_INFO,
          {"test_duration_reached": True}
        ))
        self.exit_event.set()

  def read_sensors(self, state: SimulatorState):
    """Read vehicle sensors and update simulator state"""
    if self.vehicle is None:
      return

    # Get vehicle transform and velocity
    transform = self.vehicle.get_transform()
    velocity = self.vehicle.get_velocity()
    angular_velocity = self.vehicle.get_angular_velocity()
    acceleration = self.vehicle.get_acceleration()

    # Update position
    curr_pos = [transform.location.x, transform.location.y]

    # Update velocity (convert to m/s)
    state.velocity = vec3(
      x=velocity.x,
      y=velocity.y,
      z=velocity.z
    )

    # Update bearing (yaw in radians)
    state.bearing = math.radians(transform.rotation.yaw)

    # Update steering angle
    state.steering_angle = self.steer_angle

    # Update GPS from position
    state.gps.from_xy(curr_pos)

    # Update IMU
    state.imu.accelerometer = vec3(
      x=acceleration.x,
      y=acceleration.y,
      z=acceleration.z
    )
    state.imu.gyroscope = vec3(
      x=math.radians(angular_velocity.x),
      y=math.radians(angular_velocity.y),
      z=math.radians(angular_velocity.z)
    )
    state.imu.bearing = state.bearing

    state.valid = True

    # Track engagement for testing
    is_engaged = state.is_engaged
    if is_engaged and self.first_engage is None:
      self.first_engage = time.monotonic()

    # Check if vehicle is moving (for test runs)
    if self.test_run and is_engaged and self.first_engage is not None:
      time_since_engage = time.monotonic() - self.first_engage

      if time_since_engage >= 5:  # Check after 5 seconds
        x_dist = abs(curr_pos[0] - self.vehicle_last_pos[0])
        y_dist = abs(curr_pos[1] - self.vehicle_last_pos[1])

        if x_dist >= 1 or y_dist >= 1:
          self.distance_moved += x_dist + y_dist

        current_time = time.monotonic()
        since_last_check = current_time - self.last_check_timestamp

        if since_last_check >= 29:
          if self.distance_moved == 0:
            self.status_q.put(QueueMessage(
              QueueMessageType.TERMINATION_INFO,
              {"vehicle_not_moving": True}
            ))
            self.exit_event.set()

          self.last_check_timestamp = current_time
          self.distance_moved = 0
          self.vehicle_last_pos = curr_pos

  def read_cameras(self):
    """Cameras are read asynchronously via callbacks"""
    pass

  def tick(self):
    """Advance simulation by one tick"""
    if self.world is not None:
      self.world.tick()

  def reset(self):
    """Reset vehicle to spawn point"""
    if self.vehicle is None:
      return

    spawn_points = self.world.get_map().get_spawn_points()
    spawn_point = spawn_points[0] if spawn_points else None

    if spawn_point:
      self.vehicle.set_transform(spawn_point)
      self.vehicle.set_target_velocity(carla.Vector3D(0, 0, 0))
      self.vehicle.set_target_angular_velocity(carla.Vector3D(0, 0, 0))

    print("Vehicle reset to spawn point")

  def close(self, reason: str):
    """Clean up CARLA resources"""
    print(f"Closing CARLA world: {reason}")
    self.status_q.put(QueueMessage(QueueMessageType.CLOSE_STATUS, reason))
    self.exit_event.set()

    # Destroy actors
    if self.camera_road is not None:
      self.camera_road.destroy()
    if self.camera_wide is not None:
      self.camera_wide.destroy()
    if self.collision_sensor is not None:
      self.collision_sensor.destroy()
    if self.vehicle is not None:
      self.vehicle.destroy()

    # Reset to asynchronous mode
    if self.world is not None:
      settings = self.world.get_settings()
      settings.synchronous_mode = False
      self.world.apply_settings(settings)

    print("CARLA world closed")
