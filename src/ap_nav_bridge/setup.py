from glob import glob
from setuptools import setup

package_name = "ap_nav_bridge"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", [f"resource/{package_name}"]),
        (f"share/{package_name}", ["package.xml"]),
        (f"share/{package_name}/config", glob("config/*.yaml")),
        (f"share/{package_name}/launch", glob("launch/*.launch.py")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Project Maintainer",
    maintainer_email="user@example.com",
    description="ROS 2 cmd_vel to MAVLink bridge for ArduPilot Rover.",
    license="MIT",
    entry_points={
        "console_scripts": [
            "cmd_vel_mavlink_bridge = ap_nav_bridge.cmd_vel_mavlink_bridge:main",
            "open_loop_odom = ap_nav_bridge.open_loop_odom:main",
        ],
    },
)
