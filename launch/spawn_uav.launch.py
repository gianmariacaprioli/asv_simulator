"""Spawn the x500 UAV in an already running Gazebo ocean world."""

import os
import re
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, GroupAction, IncludeLaunchDescription, OpaqueFunction
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def spawn_nodes(context):
    package_share = get_package_share_directory('asv_simulator')
    vehicle = LaunchConfiguration('vehicle_name').perform(context)
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', vehicle):
        raise ValueError(f'Invalid UAV name: {vehicle!r}')
    # PX4's Gazebo bridge resolves the native sensor path from the model name.
    # The ROS bridge exposes this fix in the vehicle namespace.
    imu_topic = [
        '/world/', LaunchConfiguration('world'),
        f'/model/{vehicle}/link/base_link/sensor/imu_sensor/imu',
    ]
    navsat_topic = [
        '/world/', LaunchConfiguration('world'),
        f'/model/{vehicle}/link/base_link/sensor/navsat_sensor/navsat',
    ]
    model_file = os.path.join(
        package_share,
        'models',
        'x500',
        'model.sdf',
    )

    external = IfCondition(LaunchConfiguration('external_control')).evaluate(context)
    model_arguments = ['-file', model_file]
    command_bridges = [
        f'/{vehicle}/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',
        f'/{vehicle}/enable@std_msgs/msg/Bool]gz.msgs.Boolean',
    ]
    joint_state_topic = f'/{vehicle}/joint_states'
    if external or vehicle != 'x500':
        sdf = ET.parse(model_file).getroot()
        model = sdf.find('model')
        controller = model.find(
            "plugin[@name='gz::sim::systems::MulticopterVelocityControl']"
        )
        model.set('name', vehicle)
        odometry = model.find("plugin[@name='gz::sim::systems::OdometryPublisher']")
        for key in ('odom_topic', 'odom_covariance_topic', 'tf_topic',
                    'odom_frame', 'robot_base_frame'):
            topic = odometry.find(key)
            topic.text = topic.text.replace('x500/', f'{vehicle}/', 1)
        joint_states = model.find("plugin[@name='gz::sim::systems::JointStatePublisher']")
        joint_states.find('topic').text = joint_state_topic
        if external:
            model.remove(controller)
            command_bridges = []
        else:
            controller.find('robotNamespace').text = f'/{vehicle}'
        model_arguments = ['-string', ET.tostring(sdf, encoding='unicode')]

    spawn = Node(
        package='ros_gz_sim',
        executable='create',
        name=f'spawn_{vehicle}',
        output='screen',
        arguments=[
            '-world', LaunchConfiguration('world'),
            *model_arguments,
            '-name', vehicle,
            '-allow_renaming', 'false',
            '-x', LaunchConfiguration('x'),
            '-y', LaunchConfiguration('y'),
            '-z', LaunchConfiguration('z'),
            '-R', LaunchConfiguration('roll'),
            '-P', LaunchConfiguration('pitch'),
            '-Y', LaunchConfiguration('yaw'),
        ],
    )

    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name=f'{vehicle}_bridge',
        output='screen',
        arguments=[
            f'/{vehicle}/odometry@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            f'{joint_state_topic}@sensor_msgs/msg/JointState[gz.msgs.Model',
            *command_bridges,
            [*navsat_topic, '@sensor_msgs/msg/NavSatFix[gz.msgs.NavSat'],
            [*imu_topic, '@sensor_msgs/msg/Imu[gz.msgs.IMU'],
        ],
        remappings=[
            (imu_topic, f'/{vehicle}/imu/data'),
            (
                navsat_topic,
                f'/{vehicle}/gps/fix',
            ),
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
                    'model': 'x500',
                    'entity_name': vehicle,
                    'world': LaunchConfiguration('world'),
                }.items(),
            ),
        ]),
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('vehicle_name', default_value='x500'),
        DeclareLaunchArgument('external_control', default_value='false'),
        DeclareLaunchArgument('world', default_value='ocean_world'),
        DeclareLaunchArgument('x', default_value='-2.5'),
        DeclareLaunchArgument('y', default_value='0.0'),
        DeclareLaunchArgument('z', default_value='2.0'),
        DeclareLaunchArgument('roll', default_value='0.0'),
        DeclareLaunchArgument('pitch', default_value='0.0'),
        DeclareLaunchArgument('yaw', default_value='0.0'),
        OpaqueFunction(function=spawn_nodes),
    ])
