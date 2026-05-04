# QR Sorting Robot — ROS2 + Gazebo

A robotic arm simulation that scans QR codes on objects and sorts them into bins.

## Features
- QR code detection via camera using pyzbar
- Automated pick-and-place using IFRA LinkAttacher
- Full Gazebo simulation with custom world

## Dependencies
- ROS2 Humble
- Gazebo Classic
- gazebo_ros2_control
- IFRA_LinkAttacher
- pyzbar, opencv-python

## Launch
```bash
ros2 launch robot_description gazebo.launch.py
```
