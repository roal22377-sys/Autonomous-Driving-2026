from launch import LaunchDescription
from launch_ros.actions import Node
from launch.substitutions import Command
from launch.substitutions import LaunchConfiguration
from launch.actions import DeclareLaunchArgument
from launch.actions import IncludeLaunchDescription
from launch.conditions import IfCondition
from launch_xml.launch_description_sources import XMLLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory
import os
import yaml
import argparse
import sys

def generate_launch_description():
    
    vesc_config = os.path.join(
        get_package_share_directory('f1tenth_stack'),
        'config',
        'vesc.yaml'
    )
    sensors_config = os.path.join(
        get_package_share_directory('f1tenth_stack'),
        'config',
        'sensors.yaml'
    )
    mux_config = os.path.join(
        get_package_share_directory('f1tenth_stack'),
        'config',
        'mux.yaml'
    )
    agent_config = os.path.join(
        get_package_share_directory('f1tenth_stack'),
        'config',
        'agent.yaml'
    )

    vesc_la = DeclareLaunchArgument(
        'vesc_config',
        default_value=vesc_config,
        description='Descriptions for vesc configs')
    sensors_la = DeclareLaunchArgument(
        'sensors_config',
        default_value=sensors_config,
        description='Descriptions for sensor configs')
    mux_la = DeclareLaunchArgument(
        'mux_config',
        default_value=mux_config,
        description='Descriptions for ackermann mux configs')
    
    '''
        TODO: uncomment this and add "agent_la" in LaunchDescription if you want to test your autonomous driving agent.
    '''
    agent_la = DeclareLaunchArgument(
        'agent_config',
        default_value=agent_config,
        description='Descriptions for reinforcement learning agent configs')
    
    '''
        TODO: replace ld
    '''
    # use_agent:=false runs keyboard-only (e.g. calibration), so the policy's /drive
    # can't take over the servo/motor whenever no key is pressed.
    use_agent_la = DeclareLaunchArgument(
        'use_agent',
        default_value='true',
        description='Launch agent_node (autonomous driving policy)')
    use_watchdog_la = DeclareLaunchArgument(
        'use_watchdog',
        default_value='true',
        description='Launch drive_watchdog (stops the car when the agent output goes silent)')
    ld = LaunchDescription([vesc_la, sensors_la, mux_la, agent_la, use_agent_la, use_watchdog_la])

    '''
        TODO: uncomment this if you want to test your autonomous driving agent.
    '''
    agent_node = Node(
        package='f1tenth_stack',
        executable='agent_node',
        name='agent_node',
        # vesc_config: same servo calibration as the vesc nodes, for the steering limits
        parameters=[LaunchConfiguration('agent_config'), {'vesc_config': LaunchConfiguration('vesc_config')}],
        condition=IfCondition(LaunchConfiguration('use_agent'))
    )
    # (12/14 debate_1214) stale-command watchdog: ramps the car to 0 when the agent's /drive stops (mux priority 50);
    # use_watchdog:=false to run without it
    watchdog_node = Node(
        package='f1tenth_stack',
        executable='drive_watchdog',
        name='drive_watchdog',
        parameters=[{'agent_config': LaunchConfiguration('agent_config')}],
        condition=IfCondition(LaunchConfiguration('use_watchdog'))
    )
    key_to_ackermann_node = Node(
        package='f1tenth_stack',
        executable='keyboard_to_ackermann_drive',
        name='keyboard_to_ackermann_drive'
    )
    ackermann_to_vesc_node = Node(
        package='vesc_ackermann',
        executable='ackermann_to_vesc_node',
        name='ackermann_to_vesc_node',
        parameters=[LaunchConfiguration('vesc_config')]
    )
    vesc_to_odom_node = Node(
        package='vesc_ackermann',
        executable='vesc_to_odom_node',
        name='vesc_to_odom_node',
        parameters=[LaunchConfiguration('vesc_config')]
    )
    vesc_driver_node = Node(
        package='vesc_driver',
        executable='vesc_driver_node',
        name='vesc_driver_node',
        parameters=[LaunchConfiguration('vesc_config')]
    )
    throttle_interpolator_node = Node(
        package='f1tenth_stack',
        executable='throttle_interpolator',
        name='throttle_interpolator',
        parameters=[LaunchConfiguration('vesc_config')]
    )
    urg_node = Node(
        package='urg_node',
        executable='urg_node_driver',
        name='urg_node',
        parameters=[LaunchConfiguration('sensors_config')]
    )
    ackermann_mux_node = Node(
        package='ackermann_mux',
        executable='ackermann_mux',
        name='ackermann_mux',
        parameters=[LaunchConfiguration('mux_config')],
        remappings=[('ackermann_drive_out', 'ackermann_cmd')]
    )
    static_tf_node = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        name='static_baselink_to_laser',
        arguments=['0.13', '0.0', '0.153', '0.0', '0.0', '0.0', 'base_link', 'laser']
    )

    # finalize
    ld.add_action(key_to_ackermann_node)
    ld.add_action(ackermann_to_vesc_node)
    ld.add_action(vesc_to_odom_node)
    ld.add_action(vesc_driver_node)
    ld.add_action(urg_node)
    ld.add_action(ackermann_mux_node)
    # the watchdog runs only once it is built (tools/deploy_car.sh --build adds the drive_watchdog entry point): an old
    # install without it must still bring up the car
    from ament_index_python.packages import get_package_prefix
    if os.path.exists(os.path.join(get_package_prefix('f1tenth_stack'), 'lib', 'f1tenth_stack', 'drive_watchdog')):
        ld.add_action(watchdog_node)
    else:
        print('[bringup] drive_watchdog not built (tools/deploy_car.sh --build): running WITHOUT the stale-command watchdog')
    ld.add_action(static_tf_node)
    '''
        TODO: uncomment this if you want to test your autonomous driving agent.
    '''
    ld.add_action(agent_node)

    return ld
