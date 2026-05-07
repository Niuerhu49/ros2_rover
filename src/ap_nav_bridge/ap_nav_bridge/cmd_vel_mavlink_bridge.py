import math
import time
from dataclasses import dataclass
from typing import Optional

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from std_msgs.msg import Bool

try:
    from pymavlink import mavutil
except ImportError:  # pragma: no cover - exercised on target system
    mavutil = None


@dataclass
class ControlOutput:
    throttle: int
    steering: int


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


class CmdVelMavlinkBridge(Node):
    """Convert Nav2 cmd_vel into ArduPilot Rover MAVLink control messages."""

    def __init__(self) -> None:
        super().__init__("cmd_vel_mavlink_bridge")

        self.declare_parameter("mavlink_url", "serial:/dev/ttyACM0:115200")
        self.declare_parameter("target_system", 1)
        self.declare_parameter("target_component", 1)
        self.declare_parameter("control_mode", "rc_override")
        self.declare_parameter("max_linear_speed", 0.6)
        self.declare_parameter("max_angular_speed", 1.2)
        self.declare_parameter("command_rate_hz", 20.0)
        self.declare_parameter("cmd_timeout_sec", 0.5)
        self.declare_parameter("steering_channel", 1)
        self.declare_parameter("throttle_channel", 3)
        self.declare_parameter("steering_pwm_center", 1500)
        self.declare_parameter("throttle_pwm_center", 1500)
        self.declare_parameter("steering_pwm_range", 400)
        self.declare_parameter("throttle_pwm_range", 400)
        self.declare_parameter("throttle_trim", 0)
        self.declare_parameter("steering_trim", 0)
        self.declare_parameter("reverse_throttle", False)
        self.declare_parameter("reverse_steering", False)
        self.declare_parameter("send_heartbeat", True)
        self.declare_parameter("heartbeat_rate_hz", 1.0)
        self.declare_parameter("require_armed", False)
        self.declare_parameter("allow_negative_throttle", True)

        qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE)
        self.create_subscription(Twist, "cmd_vel", self.on_cmd_vel, qos)
        self.enabled_pub = self.create_publisher(Bool, "mavlink_bridge/enabled", 10)

        self.master = None
        self.last_cmd: Optional[Twist] = None
        self.last_cmd_time = 0.0
        self.last_heartbeat_time = 0.0
        self.armed = False

        self.connect_mavlink()

        rate_hz = float(self.get_parameter("command_rate_hz").value)
        self.timer = self.create_timer(1.0 / max(rate_hz, 1.0), self.on_timer)

    def connect_mavlink(self) -> None:
        if mavutil is None:
            raise RuntimeError("pymavlink is not installed. Run: python3 -m pip install --user pymavlink")

        url = str(self.get_parameter("mavlink_url").value)
        self.get_logger().info(f"Connecting MAVLink: {url}")
        self.master = mavutil.mavlink_connection(**self.parse_mavlink_url(url), autoreconnect=True)
        self.get_logger().info("Waiting for ArduPilot heartbeat...")
        self.master.wait_heartbeat(timeout=10)
        self.get_logger().info(
            f"MAVLink heartbeat from system {self.master.target_system}, component {self.master.target_component}"
        )

    @staticmethod
    def parse_mavlink_url(url: str) -> dict:
        if url.startswith("serial:"):
            serial_url = url[len("serial:") :]
            if ":" not in serial_url:
                return {"device": serial_url}

            device, baud = serial_url.rsplit(":", 1)
            return {"device": device, "baud": int(baud)}

        return {"device": url}

    def on_cmd_vel(self, msg: Twist) -> None:
        self.last_cmd = msg
        self.last_cmd_time = time.monotonic()

    def on_timer(self) -> None:
        now = time.monotonic()
        self.pump_mavlink_status()
        self.maybe_send_heartbeat(now)

        if self.last_cmd is None or now - self.last_cmd_time > float(self.get_parameter("cmd_timeout_sec").value):
            output = ControlOutput(throttle=0, steering=0)
        else:
            output = self.twist_to_manual_control(self.last_cmd)

        enabled = Bool()
        enabled.data = self.can_send_motion()
        self.enabled_pub.publish(enabled)

        if enabled.data:
            self.send_control(output)
        else:
            self.send_control(ControlOutput(throttle=0, steering=0))

    def pump_mavlink_status(self) -> None:
        if self.master is None:
            return

        while True:
            msg = self.master.recv_match(blocking=False)
            if msg is None:
                return

            if msg.get_type() == "HEARTBEAT":
                base_mode = getattr(msg, "base_mode", 0)
                self.armed = bool(base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED)

    def maybe_send_heartbeat(self, now: float) -> None:
        if not bool(self.get_parameter("send_heartbeat").value):
            return

        rate = float(self.get_parameter("heartbeat_rate_hz").value)
        if now - self.last_heartbeat_time < 1.0 / max(rate, 0.1):
            return

        self.last_heartbeat_time = now
        self.master.mav.heartbeat_send(
            mavutil.mavlink.MAV_TYPE_ONBOARD_CONTROLLER,
            mavutil.mavlink.MAV_AUTOPILOT_INVALID,
            0,
            0,
            mavutil.mavlink.MAV_STATE_ACTIVE,
        )

    def can_send_motion(self) -> bool:
        if not bool(self.get_parameter("require_armed").value):
            return True
        return self.armed

    def twist_to_manual_control(self, msg: Twist) -> ControlOutput:
        max_v = float(self.get_parameter("max_linear_speed").value)
        max_w = float(self.get_parameter("max_angular_speed").value)
        allow_negative = bool(self.get_parameter("allow_negative_throttle").value)

        throttle_norm = 0.0 if math.isclose(max_v, 0.0) else clamp(msg.linear.x / max_v, -1.0, 1.0)
        steering_norm = 0.0 if math.isclose(max_w, 0.0) else clamp(msg.angular.z / max_w, -1.0, 1.0)

        if not allow_negative:
            throttle_norm = clamp(throttle_norm, 0.0, 1.0)
        if bool(self.get_parameter("reverse_throttle").value):
            throttle_norm *= -1.0
        if bool(self.get_parameter("reverse_steering").value):
            steering_norm *= -1.0

        throttle = int(round(throttle_norm * 1000.0)) + int(self.get_parameter("throttle_trim").value)
        steering = int(round(steering_norm * 1000.0)) + int(self.get_parameter("steering_trim").value)

        return ControlOutput(
            throttle=int(clamp(throttle, -1000, 1000)),
            steering=int(clamp(steering, -1000, 1000)),
        )

    def send_control(self, output: ControlOutput) -> None:
        mode = str(self.get_parameter("control_mode").value)
        if mode == "rc_override":
            self.send_rc_override(output)
            return

        if mode != "manual_control":
            self.get_logger().warn(f"Unsupported control_mode '{mode}', using rc_override", throttle_duration_sec=5.0)
            self.send_rc_override(output)
            return

        target_system = int(self.get_parameter("target_system").value)
        self.master.mav.manual_control_send(
            target_system,
            output.throttle,
            0,
            500,
            output.steering,
            0,
        )

    def send_rc_override(self, output: ControlOutput) -> None:
        target_system = int(self.get_parameter("target_system").value)
        target_component = int(self.get_parameter("target_component").value)
        steering_channel = int(self.get_parameter("steering_channel").value)
        throttle_channel = int(self.get_parameter("throttle_channel").value)
        steering_center = int(self.get_parameter("steering_pwm_center").value)
        throttle_center = int(self.get_parameter("throttle_pwm_center").value)
        steering_range = int(self.get_parameter("steering_pwm_range").value)
        throttle_range = int(self.get_parameter("throttle_pwm_range").value)

        channels = [65535] * 18
        channels[steering_channel - 1] = int(
            clamp(steering_center + output.steering / 1000.0 * steering_range, 1000, 2000)
        )
        channels[throttle_channel - 1] = int(
            clamp(throttle_center + output.throttle / 1000.0 * throttle_range, 1000, 2000)
        )

        self.master.mav.rc_channels_override_send(target_system, target_component, *channels)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = CmdVelMavlinkBridge()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
