from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    mavlink_url = LaunchConfiguration("mavlink_url")
    params_file = LaunchConfiguration("params_file")

    return LaunchDescription(
        [
            DeclareLaunchArgument("mavlink_url", default_value="serial:/dev/ttyACM0:115200"),
            DeclareLaunchArgument(
                "params_file",
                default_value=PathJoinSubstitution(
                    [FindPackageShare("ap_nav_bridge"), "config", "bridge.yaml"]
                ),
            ),
            Node(
                package="ap_nav_bridge",
                executable="cmd_vel_mavlink_bridge",
                name="cmd_vel_mavlink_bridge",
                output="screen",
                parameters=[params_file, {"mavlink_url": mavlink_url}],
                remappings=[("cmd_vel", "/cmd_vel")],
            ),
        ]
    )

