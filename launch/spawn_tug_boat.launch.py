"""Spawn tug_boat in an already running Gazebo ocean world."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription
from launch.conditions import UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    package_share = get_package_share_directory('asv_simulator')
    model_file = os.path.join(
        package_share,
        'models',
        'tug_boat',
        'tug_boat.sdf',
    )

    spawn = Node(
        package='ros_gz_sim',
        executable='create',
        name='spawn_tug_boat',
        output='screen',
        arguments=[
            '-world', LaunchConfiguration('world'),
            '-file', model_file,
            '-name', 'tug_boat',
            '-allow_renaming', 'false',
            '-x', LaunchConfiguration('x'),
            '-y', LaunchConfiguration('y'),
            '-z', LaunchConfiguration('z'),
            '-R', LaunchConfiguration('roll'),
            '-P', LaunchConfiguration('pitch'),
            '-Y', LaunchConfiguration('yaw'),
        ],
    )

    imu_topic = [
        '/world/', LaunchConfiguration('world'), '/model/tug_boat/link/base_link/sensor/imu_sensor/imu',
    ]

    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='tug_boat_bridge',
        output='screen',
        arguments=[
            [*imu_topic, '@sensor_msgs/msg/Imu[gz.msgs.IMU'],
            '/tug_boat/odometry@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            '/tug_boat/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model',
            '/tug_boat/camera@sensor_msgs/msg/Image[gz.msgs.Image',
            '/tug_boat/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo',
            '/tug_boat/lidar/points@sensor_msgs/msg/PointCloud2[gz.msgs.PointCloudPacked',
            '/tug_boat/sonar/points@sensor_msgs/msg/PointCloud2[gz.msgs.PointCloudPacked',
            '/tug_boat/gps/fix@sensor_msgs/msg/NavSatFix[gz.msgs.NavSat',
        ],
        remappings=[
            (imu_topic, '/tug_boat/imu/data'),
        ],
    )

    motor_bridge = Node(
        package='ros_gz_bridge', executable='parameter_bridge',
        name='tug_boat_motor_bridge', output='screen',
        arguments=['/tug_boat/command/motor_speed_local@actuator_msgs/msg/Actuators]gz.msgs.Actuators'],
        remappings=[('/tug_boat/command/motor_speed_local', '/tug_boat/command/motor_speed')],
        condition=UnlessCondition(LaunchConfiguration('external_control')),
    )

    return LaunchDescription([
        DeclareLaunchArgument('world', default_value='ocean_world'),
        DeclareLaunchArgument('external_control', default_value='false'),
        DeclareLaunchArgument('x', default_value='0.0'),
        DeclareLaunchArgument('y', default_value='0.0'),
        DeclareLaunchArgument('z', default_value='0.0'),
        DeclareLaunchArgument('roll', default_value='0.0'),
        DeclareLaunchArgument('pitch', default_value='0.0'),
        DeclareLaunchArgument('yaw', default_value='0.0'),
        spawn,
        bridge,
        motor_bridge,
        GroupAction([
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    os.path.join(package_share, 'launch', 'vehicle_tf.launch.py')
                ),
                launch_arguments={
                    'model': 'tug_boat',
                    'world': LaunchConfiguration('world'),
                }.items(),
            ),
        ]),
    ])
