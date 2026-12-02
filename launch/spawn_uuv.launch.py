"""Spawn the BlueROV2 Heavy UUV in an already running ocean world."""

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
        'uuv_bluerov2_heavy',
        'model.sdf',
    )

    spawn = Node(
        package='ros_gz_sim',
        executable='create',
        name='spawn_uuv_bluerov2_heavy',
        output='screen',
        arguments=[
            '-world', LaunchConfiguration('world'),
            '-file', model_file,
            '-name', 'uuv_bluerov2_heavy',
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
        '/world/', LaunchConfiguration('world'), '/model/uuv_bluerov2_heavy/link/base_link/sensor/imu_sensor/imu',
    ]
    navsat_topic = [
        '/world/', LaunchConfiguration('world'), '/model/uuv_bluerov2_heavy/link/base_link/sensor/navsat_sensor/navsat',
    ]

    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='uuv_bridge',
        output='screen',
        arguments=[
            [*imu_topic, '@sensor_msgs/msg/Imu[gz.msgs.IMU'],
            [*navsat_topic, '@sensor_msgs/msg/NavSatFix[gz.msgs.NavSat'],
            '/uuv_bluerov2_heavy/odometry@nav_msgs/msg/Odometry[gz.msgs.Odometry',
        ],
        remappings=[
            (imu_topic, '/uuv_bluerov2_heavy/imu/data'),
            (navsat_topic, '/uuv_bluerov2_heavy/gps/fix'),
        ],
    )

    motor_bridge = Node(
        package='ros_gz_bridge', executable='parameter_bridge',
        name='uuv_motor_bridge', output='screen',
        arguments=['/uuv_bluerov2_heavy/command/motor_speed_local@actuator_msgs/msg/Actuators]gz.msgs.Actuators'],
        remappings=[('/uuv_bluerov2_heavy/command/motor_speed_local',
                     '/uuv_bluerov2_heavy/command/motor_speed')],
        condition=UnlessCondition(LaunchConfiguration('external_control')),
    )

    return LaunchDescription([
        DeclareLaunchArgument('world', default_value='ocean_world'),
        DeclareLaunchArgument('external_control', default_value='false'),
        DeclareLaunchArgument('x', default_value='5.0'),
        DeclareLaunchArgument('y', default_value='0.0'),
        DeclareLaunchArgument('z', default_value='-1.0'),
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
                    'model': 'uuv_bluerov2_heavy',
                    'world': LaunchConfiguration('world'),
                }.items(),
            ),
        ]),
    ])
