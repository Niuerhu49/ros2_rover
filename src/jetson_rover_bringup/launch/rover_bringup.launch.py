from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    mavlink_url = LaunchConfiguration("mavlink_url")
    use_slam = LaunchConfiguration("use_slam")
    use_nav2 = LaunchConfiguration("use_nav2")
    use_bridge = LaunchConfiguration("use_bridge")
    use_open_loop_odom = LaunchConfiguration("use_open_loop_odom")
    use_lidar = LaunchConfiguration("use_lidar")
    lidar_launch = LaunchConfiguration("lidar_launch")

    bringup_share = FindPackageShare("jetson_rover_bringup")
    bridge_share = FindPackageShare("ap_nav_bridge")

    nav2_params = PathJoinSubstitution([bringup_share, "config", "nav2.yaml"])
    slam_params = PathJoinSubstitution([bringup_share, "config", "slam_toolbox.yaml"])
    bridge_params = PathJoinSubstitution([bridge_share, "config", "bridge.yaml"])

    return LaunchDescription(
        [
            DeclareLaunchArgument("mavlink_url", default_value="serial:/dev/ttyACM0:115200"),
            DeclareLaunchArgument("use_slam", default_value="true"),
            DeclareLaunchArgument("use_nav2", default_value="false"),
            DeclareLaunchArgument("use_bridge", default_value="true"),
            DeclareLaunchArgument("use_open_loop_odom", default_value="true"),
            DeclareLaunchArgument("use_lidar", default_value="false"),
            DeclareLaunchArgument("lidar_launch", default_value=""),

            Node(
                package="tf2_ros",
                executable="static_transform_publisher",
                name="base_to_laser_tf",
                arguments=["0.18", "0.0", "0.18", "0.0", "0.0", "0.0", "base_link", "laser"],
                output="screen",
            ),
            Node(
                package="ap_nav_bridge",
                executable="open_loop_odom",
                name="open_loop_odom",
                output="screen",
                remappings=[("cmd_vel", "/cmd_vel"), ("odom", "/odom")],
                condition=IfCondition(use_open_loop_odom),
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(lidar_launch),
                condition=IfCondition(use_lidar),
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    PathJoinSubstitution([bridge_share, "launch", "bridge.launch.py"])
                ),
                launch_arguments={
                    "mavlink_url": mavlink_url,
                    "params_file": bridge_params,
                }.items(),
                condition=IfCondition(use_bridge),
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    PathJoinSubstitution([FindPackageShare("slam_toolbox"), "launch", "online_async_launch.py"])
                ),
                launch_arguments={"slam_params_file": slam_params}.items(),
                condition=IfCondition(use_slam),
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    PathJoinSubstitution([FindPackageShare("nav2_bringup"), "launch", "navigation_launch.py"])
                ),
                launch_arguments={
                    "use_sim_time": "false",
                    "params_file": nav2_params,
                }.items(),
                condition=IfCondition(use_nav2),
            ),
        ]
    )
