# ROS 2 Jetson ArduPilot 差速车导航工程

这是一个运行在 Jetson 上的 ROS 2 Humble 工作空间，用于四轮驱动、同侧并联的差速底盘。底层电机仍然由 ArduPilot Rover 4.6.3 通过 PWM 驱动，Jetson 负责激光雷达、建图、路径规划和自动驾驶指令输出。

目标控制链路：

```text
A2M8/RPLIDAR 二维激光雷达 -> /scan -> slam_toolbox/Nav2 -> /cmd_vel
  -> ap_nav_bridge -> MAVLink -> ArduPilot Rover -> PWM -> 电机驱动器
```

## 工程包说明

- `ap_nav_bridge`：把 ROS 2 的 `geometry_msgs/Twist` 速度指令转换成 ArduPilot 可接收的 MAVLink 控制指令。
- `jetson_rover_bringup`：放置激光雷达、TF、SLAM、Nav2、MAVLink 桥接相关的启动文件和配置文件。

## Jetson 环境准备

目标系统：

```text
Ubuntu 22.04
ROS 2 Humble
ArduPilot Rover 4.6.3
```

安装依赖：

```bash
sudo apt update
sudo apt install -y \
  python3-colcon-common-extensions \
  python3-pip \
  ros-humble-navigation2 \
  ros-humble-nav2-bringup \
  ros-humble-slam-toolbox \
  ros-humble-tf-transformations \
  ros-humble-robot-localization

python3 -m pip install --user pymavlink
```

激光雷达驱动需要单独安装。A2M8/RPLIDAR 类二维雷达通常可以使用 `rplidar_ros` 或厂商提供的 ROS 2 驱动。本工程默认要求雷达发布：

```text
topic: /scan
frame_id: laser
```

## 编译

```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
```

## 第一次 MAVLink 控制测试

Jetson 可以通过 USB、串口或 UDP 连接飞控。常见连接写法：

- USB：`serial:/dev/ttyACM0:115200`
- Telem 串口：`serial:/dev/ttyTHS1:57600`
- UDP：`udp:127.0.0.1:14550`

先只启动飞控桥接节点。本工程第一版默认使用 `RC_CHANNELS_OVERRIDE`，因为你现有的“遥控器 -> 飞控 -> PWM -> 电机驱动器”链路已经跑通，用模拟遥控通道的方式最容易验证 Jetson 是否能接管控制。

```bash
ros2 launch ap_nav_bridge bridge.launch.py mavlink_url:=serial:/dev/ttyACM0:115200
```

另开一个终端，发送一个低速前进指令：

```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.2}, angular: {z: 0.0}}"
```

第一次测试时一定要把车架起来，让轮子离地。

默认遥控通道映射：

```text
CH1 = 转向
CH3 = 油门
1500 us = 中位
1100-1900 us = 控制范围
```

如果你的 ArduPilot 遥控通道映射不同，请修改：

```text
src/ap_nav_bridge/config/bridge.yaml
```

## 完整启动

```bash
ros2 launch jetson_rover_bringup rover_bringup.launch.py \
  mavlink_url:=serial:/dev/ttyACM0:115200 \
  use_slam:=true \
  use_nav2:=true
```

## 安全注意事项

- 保留遥控器接管能力，确保 ArduPilot failsafe 配置正确。
- 第一次调试建议保持 `require_armed: false`，先确认模式切换、方向和通道映射。
- 起步阶段把 `max_linear_speed` 和 `max_angular_speed` 调低。
- 在启用 Nav2 自动导航前，先确认 `reverse_throttle`、`reverse_steering`、`throttle_trim`、`steering_trim` 是否正确。
- 当前工程带有一个开环里程计节点，方便早期调试；正式导航前建议接入真实轮速编码器或飞控速度反馈。
