#!/usr/bin/env bash
set -euo pipefail

ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: ${1:-0.15}, y: 0.0, z: 0.0}, angular: {x: 0.0, y: 0.0, z: ${2:-0.0}}}"

