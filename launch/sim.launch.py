import os
from launch import LaunchDescription
from launch.actions import (
    AppendEnvironmentVariable,
    DeclareLaunchArgument,
    ExecuteProcess,
    GroupAction,
    IncludeLaunchDescription,
    OpaqueFunction,
)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import (
    AndSubstitution,
    EqualsSubstitution,
    IfElseSubstitution,
    LaunchConfiguration,
    NotSubstitution,
    OrSubstitution,
    PathJoinSubstitution,
)
from launch_ros.actions import Node, LifecycleNode
from ament_index_python.packages import (
    get_package_prefix,
    get_package_share_directory,
)


def generate_launch_description():
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')
    pkg_asv_sim = get_package_share_directory('asv_simulator')
    pkg_asv_sim_prefix = get_package_prefix('asv_simulator')
    
    world = LaunchConfiguration('world')
    is_viana = EqualsSubstitution(world, 'viana_port')
    world_file = PathJoinSubstitution([pkg_asv_sim, 'worlds', [world, '.sdf']])
    rviz_config = PathJoinSubstitution([
        pkg_asv_sim, 'configs', LaunchConfiguration('rviz_config')
    ])
    map_yaml_file = os.path.join(pkg_asv_sim, 'map', 'map.yaml')
    with open(os.path.join(pkg_asv_sim, 'urdf', 'a36_ocean_infinity.urdf')) as urdf_file:
        a36_robot_description = urdf_file.read()

    set_model_path = AppendEnvironmentVariable(
        'GZ_SIM_RESOURCE_PATH',
        os.path.join(pkg_asv_sim, 'models')
    )

    set_plugin_path = AppendEnvironmentVariable(
        'GZ_SIM_SYSTEM_PLUGIN_PATH',
        os.path.join(pkg_asv_sim_prefix, 'lib')
    )

    # DURIUS and the turbine live in their respective worlds; other models are optional.
    def scene_model(name, *, x='0', y='0', z='0'):
        return Node(
            package='ros_gz_sim', executable='create', name=f'spawn_{name}',
            output='screen', condition=IfCondition(LaunchConfiguration('spawn_scene')),
            arguments=[
                '-world', world,
                '-file', os.path.join(pkg_asv_sim, 'models', name, 'model.sdf'),
                '-name', name, '-allow_renaming', 'false',
                '-x', x, '-y', y, '-z', z,
            ],
        )

    scene_models = [
        scene_model('water_plane'),
        scene_model('a36_ocean_infinity', y=IfElseSubstitution(is_viana, '40', '70')),
        GroupAction(condition=IfCondition(is_viana), actions=[
            scene_model('viana_port_terrain'),
        ]),
        GroupAction(condition=IfCondition(EqualsSubstitution(world, 'ocean_world')), actions=[
            # Mesh peak is -66.23535 m: place the highest seabed point at -40 m.
            scene_model('ocean_depths', z='26.23535'),
        ]),
    ]

    # Start physics independently. Gazebo's combined mode can wait for GUI
    # startup before loading the world, which also blocks entity creation.
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={
            'gz_args': ['-s -r -v 4 "', world_file, '"'],
        }.items(),
    )
    def start_gazebo_gui(context):
        cmd = ['gz', 'sim', '-g', '-v', '3',
               '--render-engine-gui', LaunchConfiguration('gui_render_engine')]
        config = LaunchConfiguration('gz_gui_config').perform(context)
        if config:
            cmd.extend(['--gui-config', config])
        processes = [ExecuteProcess(cmd=cmd, output='screen')]
        viana = is_viana.perform(context).lower() == 'true'
        director = IfCondition(LaunchConfiguration('camera_director')).evaluate(context)
        if viana:
            # Apply the overview after CameraTracking has initialized.
            pose = (
                'pose: {position: {x: -34, y: -48, z: 25}, '
                'orientation: {x: -0.09085912, y: 0.17667519, z: 0.44822213, w: 0.87156607}}'
            )
        else:
            pose = (
                'pose: {position: {x: -108, y: -95, z: 98}, '
                'orientation: {x: -0.10004598, y: 0.19941728, z: 0.43711990, w: 0.87129199}}'
            )
        processes.append(ExecuteProcess(
            cmd=[os.path.join(pkg_asv_sim_prefix, 'lib', 'asv_simulator', 'fleet_camera.py'),
                 pose, str(director).lower()],
            name='fleet_camera',
            output='screen',
        ))
        return processes

    gz_gui = OpaqueFunction(
        function=start_gazebo_gui,
        condition=IfCondition(AndSubstitution(
            NotSubstitution(LaunchConfiguration('headless')), LaunchConfiguration('start_gz_gui')
        )),
    )

    # -------------------------------------------------------------------------
    # OPTIONAL DYNAMIC MODEL SPAWN
    #
    # No dynamic vehicle is spawned by default. Each flag includes the same
    # dedicated spawn_*.launch.py that can also be invoked later by the user.
    # Every include has an isolated launch-configuration scope, so generic
    # child arguments such as x/y/z cannot leak from one model into another.
    # Fixed entity names preserve topics, controllers and buoyancy filters.
    # -------------------------------------------------------------------------
    def optional_spawn_launch(launch_file, enabled, **configurations):
        return GroupAction(
            scoped=True,
            forwarding=False,
            launch_configurations={'world': world, **configurations},
            condition=IfCondition(enabled),
            actions=[
                IncludeLaunchDescription(
                    PythonLaunchDescriptionSource(
                        os.path.join(pkg_asv_sim, 'launch', launch_file)
                    )
                )
            ],
        )

    spawn_tug_boat = optional_spawn_launch(
        'spawn_tug_boat.launch.py',
        LaunchConfiguration('spawn_tug_boat'),
        x=IfElseSubstitution(is_viana, '-25.0', '0.0'),
    )
    spawn_uav = optional_spawn_launch(
        'spawn_uav.launch.py',
        LaunchConfiguration('spawn_uav'),
        external_control=LaunchConfiguration('x500_external_control'),
        x=IfElseSubstitution(is_viana, '0.0', '-2.5'),
        y=IfElseSubstitution(is_viana, '-18.0', '0.0'),
    )
    spawn_uuv = optional_spawn_launch(
        'spawn_uuv.launch.py',
        LaunchConfiguration('spawn_uuv'),
        x=IfElseSubstitution(is_viana, '20.0', '5.0'),
    )
    spawn_durius = optional_spawn_launch(
        'spawn_durius.launch.py',
        OrSubstitution(is_viana, LaunchConfiguration('spawn_durius')),
        spawn_entity=NotSubstitution(is_viana),
        x=IfElseSubstitution(is_viana, '0.0', '25.0'),
        y='0.0', z='1.8',
    )
    windturbine_imu_topic = [
        '/world/', world, '/model/floating_windturbine/link/platform/sensor/imu_sensor/imu',
    ]
    windturbine_navsat_topic = [
        '/world/', world, '/model/floating_windturbine/link/platform/sensor/navsat_sensor/navsat',
    ]
    windturbine_visualization = GroupAction(
        condition=IfCondition(AndSubstitution(LaunchConfiguration('spawn_scene'), EqualsSubstitution(world, 'ocean_world'))),
        actions=[
            Node(
                package='ros_gz_bridge',
                executable='parameter_bridge',
                name='windturbine_sensor_bridge',
                arguments=[
                    '/floating_windturbine/odometry@nav_msgs/msg/Odometry[gz.msgs.Odometry',
                    [*windturbine_imu_topic, '@sensor_msgs/msg/Imu[gz.msgs.IMU'],
                    [*windturbine_navsat_topic, '@sensor_msgs/msg/NavSatFix[gz.msgs.NavSat'],
                ],
                remappings=[
                    (windturbine_imu_topic, '/floating_windturbine/imu/data'),
                    (windturbine_navsat_topic, '/floating_windturbine/gps/fix'),
                ],
                output='screen',
            ),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    os.path.join(pkg_asv_sim, 'launch', 'vehicle_tf.launch.py')
                ),
                launch_arguments={'world': world, 'model': 'floating_windturbine'}.items(),
            ),
        ],
    )
    spawn_nautilus = optional_spawn_launch(
        'spawn_nautilus.launch.py',
        LaunchConfiguration('spawn_nautilus'),
        nautilus_perception=LaunchConfiguration('nautilus_perception'),
        x=IfElseSubstitution(is_viana, '-37.0', '-10.0'),
        y=IfElseSubstitution(is_viana, '-17.0', '0.0'),
    )
    
    # Global bridge. Entity-specific bridges live in their spawn launch files.
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='clock_bridge',
        arguments=[
            '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
        ],
        output='screen'
    )

    a36_gps_bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='a36_gps_bridge',
        arguments=['/a36_ocean_infinity/gps/fix@sensor_msgs/msg/NavSatFix[gz.msgs.NavSat'],
        condition=IfCondition(LaunchConfiguration('spawn_scene')),
    )

    # The A36 is static in both supported maritime worlds. Gazebo does not
    # publish odometry for static models, so RViz receives its known world pose
    # through a static transform and its mesh through robot_state_publisher.
    a36_visualization = GroupAction(
        condition=IfCondition(LaunchConfiguration('spawn_scene')),
        actions=[
            Node(
                package='tf2_ros',
                executable='static_transform_publisher',
                name='a36_world_transform',
                arguments=[
                    '0', IfElseSubstitution(is_viana, '40', '70'), '0',
                    '0', '0', '0',
                    world, 'a36_ocean_infinity/base_link',
                ],
            ),
            Node(
                package='robot_state_publisher',
                executable='robot_state_publisher',
                namespace='a36_ocean_infinity',
                name='robot_state_publisher',
                parameters=[{
                    'robot_description': a36_robot_description,
                    'use_sim_time': True,
                }],
            ),
        ],
    )

    # 3. Map Server (Lifecycle Node)
    map_server = LifecycleNode(
        package='nav2_map_server',
        executable='map_server',
        namespace ='',
        name='map_server',
        output='screen',
        parameters=[
            {'yaml_filename': map_yaml_file},
            {'frame_id': 'map'},
            {'topic_name': 'map'},
            {'use_sim_time': True}
        ],
    )

    # 4. Lifecycle Manager (Attiva automaticamente il map_server)
    lifecycle_manager = Node(
        package='nav2_lifecycle_manager',
        executable='lifecycle_manager',
        name='lifecycle_manager',
        output='screen',
        parameters=[
            {'use_sim_time': True},
            {'autostart': True},
            {'node_names': ['map_server']}
        ]
    )

    # Nodo RViz2
    rviz_node = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        condition=IfCondition(AndSubstitution(
            LaunchConfiguration('start_rviz'),
            OrSubstitution(
                NotSubstitution(LaunchConfiguration('headless')),
                LaunchConfiguration('rviz_with_headless'),
            ),
        )),
        arguments=['-d', rviz_config, '-f', world],
        parameters=[{'use_sim_time': True}], # 
        output='screen'
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'world', default_value='ocean_world',
            choices=['ocean_world', 'viana_port', 'cadiz_bay'],
            description='World to load from the simulator package.',
        ),
        DeclareLaunchArgument(
            'headless',
            default_value='false',
            description='Run Gazebo without its GUI.',
        ),
        DeclareLaunchArgument(
            'start_gz_gui',
            default_value='true',
            description='Open the Gazebo GUI. The simulation server is always started.',
        ),
        DeclareLaunchArgument(
            'start_rviz',
            default_value='true',
            description='Open RViz when permitted by the headless settings.',
        ),
        DeclareLaunchArgument(
            'rviz_with_headless', default_value='false',
            description='Keep RViz open when the Gazebo GUI is disabled with headless.',
        ),
        DeclareLaunchArgument(
            'rviz_config',
            default_value='vessel_viz.rviz',
            description='RViz configuration file inside the simulator configs directory.',
        ),
        DeclareLaunchArgument('nautilus_perception', default_value='false'),
        DeclareLaunchArgument('camera_director', default_value='false'),
        DeclareLaunchArgument(
            'gui_render_engine',
            default_value=IfElseSubstitution(is_viana, 'ogre2', 'ogre'),
            description='Rendering engine used by the Gazebo GUI.',
        ),
        DeclareLaunchArgument(
            'gz_gui_config',
            default_value=IfElseSubstitution(
                is_viana,
                os.path.join(pkg_asv_sim, 'configs', 'viana_gazebo.gui.config'),
                os.path.join(pkg_asv_sim, 'configs', 'ocean_gazebo.gui.config'),
            ),
            description='Gazebo GUI configuration file.',
        ),
        DeclareLaunchArgument(
            'spawn_tug_boat',
            default_value='false',
            description='Include the tug_boat spawn launcher.',
        ),
        DeclareLaunchArgument('spawn_scene', default_value='false',
                              description='Create the scene models for a fleet mission.'),
        DeclareLaunchArgument(
            'spawn_uav',
            default_value='false',
            description='Include the x500 UAV spawn launcher.',
        ),
        DeclareLaunchArgument(
            'x500_external_control',
            default_value='false',
            description='Spawn X500 without the local Gazebo velocity controller.',
        ),
        DeclareLaunchArgument(
            'spawn_uuv',
            default_value='false',
            description='Include the BlueROV2 Heavy spawn launcher.',
        ),
        DeclareLaunchArgument(
            'spawn_durius',
            default_value='false',
            description='Optionally spawn DURIUS with the main simulator.',
        ),
        DeclareLaunchArgument(
            'spawn_nautilus',
            default_value='false',
            description='Optionally spawn Nautilus with the main simulator.',
        ),
        set_model_path,
        set_plugin_path,
        gz_sim,
        *scene_models,
        gz_gui,
        spawn_tug_boat,
        spawn_uav,
        spawn_uuv,
        spawn_durius,
        windturbine_visualization,
        spawn_nautilus,
        bridge,
        a36_gps_bridge,
        a36_visualization,

        # Map server / SLAM restano disabilitati per ora.
        # map_server,
        # lifecycle_manager,

        rviz_node,
    ])
