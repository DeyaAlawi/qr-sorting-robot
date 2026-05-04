import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, ExecuteProcess, RegisterEventHandler, TimerAction
from launch.event_handlers import OnProcessExit
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
import xacro

def generate_launch_description():
    package_name = 'robot_description'
    
    # 1. Process the Xacro file
    pkg_path = get_package_share_directory(package_name)
    xacro_file = os.path.join(pkg_path, 'urdf', 'robot.urdf.xacro')
    robot_description_config = xacro.process_file(xacro_file).toxml()

    # 2. Path to your world file (Verified Path)
    world_path = '/home/deya/ros2_ws/src/robot_description/world/my_robot_world.world'

    # 3. Robot State Publisher
    node_robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description_config,
            'use_sim_time': True # Critical for sync in Gazebo
        }]
    )

    # 4. Launch Gazebo
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([os.path.join(
            get_package_share_directory('gazebo_ros'), 'launch', 'gazebo.launch.py')]),
        launch_arguments={'world': world_path}.items()
    )

    # 5. Spawn the robot
    spawn_entity = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        arguments=['-topic', 'robot_description', '-entity', 'my_robot'],
        output='screen'
    )

    # --- AUTOMATION ACTIONS ---

    # Load Joint State Broadcaster (Needed for robot visuals)
    load_joint_state_broadcaster = ExecuteProcess(
        cmd=['ros2', 'run', 'controller_manager', 'spawner', 'joint_state_broadcaster'],
        output='screen'
    )

    # Load Arm Controller (Forces the robot to stand up)
    load_arm_controller = ExecuteProcess(
        cmd=['ros2', 'run', 'controller_manager', 'spawner', 'arm_controller'],
        output='screen'
    )

    # Open Camera View
    run_rqt_image = ExecuteProcess(
        cmd=['ros2', 'run', 'rqt_image_view', 'rqt_image_view'],
        output='screen'
    )

    # Run Coordinator Node
    run_coordinator = Node(
        package=package_name,
        executable='coordinator_node',
        output='screen'
    )

    # --- LOGIC FLOW (The Chain) ---

    return LaunchDescription([
        node_robot_state_publisher,
        gazebo,
        # Give Gazebo 5 seconds to load the floor/light before spawning the robot
        TimerAction(
            period=6.0,
            actions=[spawn_entity]
        ),
        # ONLY start controllers and AI after the robot successfully spawns
        RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=spawn_entity,
                on_exit=[
                    load_joint_state_broadcaster,
                    load_arm_controller,
                    #run_rqt_image,
                    run_coordinator,
                    Node(package=package_name, executable='qr_detector', output='screen')
                ],
            )
        ),
    ])