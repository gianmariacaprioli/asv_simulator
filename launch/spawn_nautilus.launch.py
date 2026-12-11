"""Spawn nautilus_vessel in an already running Gazebo ocean world."""

import os
from xml.etree import ElementTree as ET

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription, OpaqueFunction
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def spawn_nodes(context):
    package_share = get_package_share_directory('asv_simulator')
    model_file = os.path.join(
        package_share,
        'models',
        'nautilus_vessel',
        'model.sdf',
    )
    perception = IfCondition(LaunchConfiguration('nautilus_perception')).evaluate(context)
    model = ET.parse(model_file).getroot()
    link = model.find("./model/link[@name='base_link']")
    perception_sensors = ('lidar_3d', 'mbes', 'rgb_left', 'rgb_right', 'thermal')
    for sensor in link.findall('sensor'):
        if sensor.attrib['name'] in perception_sensors:
            if perception:
                sensor.find('always_on').text = 'true'
            else:
                link.remove(sensor)
    sensor_bridges = []
    if perception:
        sensor_bridges.extend(
            f'/nautilus/{sensor}/points@sensor_msgs/msg/PointCloud2[gz.msgs.PointCloudPacked'
            for sensor in ('lidar', 'mbes')
        )
        sensor_bridges.extend(
            f'/nautilus/{sensor}/image@sensor_msgs/msg/Image[gz.msgs.Image'
            for sensor in ('rgb_left', 'rgb_right', 'thermal')
        )

    odom_topic = '/nautilus/odometry'
    joint_state_topic = '/nautilus/joint_states'

    spawn = Node(
        package='ros_gz_sim',
        executable='create',
        name='spawn_nautilus_vessel',
        output='screen',
        arguments=[
            '-world', LaunchConfiguration('world'),
            '-string', ET.tostring(model, encoding='unicode'),
            '-name', 'nautilus_vessel',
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
        '/world/', LaunchConfiguration('world'), '/model/nautilus_vessel/link/base_link/sensor/imu_sensor/imu',
    ]
    navsat_topic = [
        '/world/', LaunchConfiguration('world'), '/model/nautilus_vessel/link/base_link/sensor/navsat_sensor/navsat',
    ]

    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='nautilus_bridge',
        output='screen',
        arguments=[
            [*imu_topic, '@sensor_msgs/msg/Imu[gz.msgs.IMU'],
            [*navsat_topic, '@sensor_msgs/msg/NavSatFix[gz.msgs.NavSat'],
            '/nautilus/command/motor_speed@actuator_msgs/msg/Actuators]gz.msgs.Actuators',
            f'{odom_topic}@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            f'{joint_state_topic}@sensor_msgs/msg/JointState[gz.msgs.Model',
            *sensor_bridges,
        ],
        remappings=[
            (imu_topic, '/nautilus/imu/data'),
            (navsat_topic, '/nautilus/gps/fix'),
        ],
    )

    return [
        spawn,
        bridge,
        GroupAction([
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    os.path.join(package_share, 'launch', 'vehicle_tf.launch.py')
                ),
                launch_arguments={
                    'model': 'nautilus_vessel',
                    'world': LaunchConfiguration('world'),
                }.items(),
            ),
        ]),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('world', default_value='ocean_world'),
        DeclareLaunchArgument('x', default_value='-10.0'),
        DeclareLaunchArgument('y', default_value='0.0'),
        DeclareLaunchArgument('z', default_value='0.127311'),
        DeclareLaunchArgument('roll', default_value='0.0'),
        DeclareLaunchArgument('pitch', default_value='0.0'),
        DeclareLaunchArgument('yaw', default_value='0.0'),
        DeclareLaunchArgument('nautilus_perception', default_value='false',
                              description='Enable the optional Nautilus perception sensors.'),
        OpaqueFunction(function=spawn_nodes),
    ])
