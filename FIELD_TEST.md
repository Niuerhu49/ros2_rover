# 现场测试清单

第一次上车测试建议严格按下面顺序来，先验证控制链路，再验证雷达和建图，最后再打开 Nav2 自动导航。

## 1. 飞控和遥控检查

- 确认飞控刷的是 ArduPilot Rover 4.6.3。
- 确认遥控器手动驾驶仍然正常。
- 确认 CH1 是转向、CH3 是油门；如果不是，修改 `src/ap_nav_bridge/config/bridge.yaml`。
- 第一次测试前把车架起来，让轮子离地。

## 2. 只测试 MAVLink 桥接

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 launch ap_nav_bridge bridge.launch.py mavlink_url:=serial:/dev/ttyACM0:115200
```

前进测试：

```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.10}, angular: {z: 0.0}}"
```

原地转向测试：

```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.0}, angular: {z: 0.30}}"
```

如果方向反了，修改：

```yaml
reverse_throttle: true
reverse_steering: true
```

对应文件：

```text
src/ap_nav_bridge/config/bridge.yaml
```

## 3. 激光雷达检查

启动雷达驱动后，确认 `/scan` 有数据：

```bash
ros2 topic echo /scan --once
```

确认雷达坐标系：

```bash
ros2 run tf2_ros static_transform_publisher 0.18 0 0.18 0 0 0 base_link laser
```

本工程的总启动文件已经包含 `base_link -> laser` 的静态 TF。上面这条命令主要用于单独调试雷达时快速验证。

## 4. SLAM 建图测试

```bash
ros2 launch jetson_rover_bringup rover_bringup.launch.py \
  use_bridge:=false \
  use_slam:=true \
  use_nav2:=false
```

手动遥控慢速行驶，在 RViz 中确认 `/map` 能正常更新。

## 5. Nav2 自动导航测试

只有在 MAVLink 控制方向、雷达数据、SLAM 地图都正确后，再启用 Nav2：

```bash
ros2 launch jetson_rover_bringup rover_bringup.launch.py \
  mavlink_url:=serial:/dev/ttyACM0:115200 \
  use_slam:=true \
  use_nav2:=true
```

当前工程包含一个从 `/cmd_vel` 积分出来的开环里程计，方便早期调试。它不能替代真实里程计。正式自动导航前，建议接入轮速编码器、IMU 或飞控速度反馈，再用 `robot_localization` 做融合。
