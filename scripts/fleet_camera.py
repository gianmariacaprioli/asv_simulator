#!/usr/bin/env python3
"""Alternate the Gazebo overview with shots of active fleet vehicles."""

import subprocess
import sys
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.qos import DurabilityPolicy, QoSProfile
from std_msgs.msg import Bool


VEHICLES = (
    ('tug_boat', 'tug_boat', (-13, -7, 7)),
    ('nautilus_vessel', 'nautilus', (-13, -7, 7)),
    ('x500_1', 'x500_1', (15, 1, 3)),
    ('x500_2', 'x500_2', (-13, -7, 7)),
    ('uuv_bluerov2_heavy', 'uuv_bluerov2_heavy', (-8, -5, 2)),
)


def gazebo(*args, timeout=4):
    try:
        result = subprocess.run(
            ['gz', *args], capture_output=True, text=True, timeout=timeout, check=False,
        )
        return result.stdout if result.returncode == 0 else ''
    except subprocess.TimeoutExpired:
        return ''


def main():
    pose, director = sys.argv[1:]
    rclpy.init(args=[])
    node = rclpy.create_node('fleet_camera')
    completed = set()
    qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)

    def update_status(message, model):
        if message.data:
            completed.add(model)
        else:
            completed.discard(model)

    for model, namespace, _ in VEHICLES:
        node.create_subscription(
            Bool, f'/{namespace}/mission_complete',
            lambda message, name=model: update_status(message, name), qos,
        )

    def wait(seconds):
        deadline = time.monotonic() + seconds
        while rclpy.ok() and time.monotonic() < deadline:
            rclpy.spin_once(node, timeout_sec=min(0.2, max(0.0, deadline - time.monotonic())))

    def overview():
        # Gazebo GUI 8 retains prior target names when NONE omits them.
        gazebo('topic', '-t', '/gui/track', '-m', 'gz.msgs.CameraTrack', '-p',
               'track_mode: NONE follow_target: {name: "__uvs_overview__"} '
               'track_target: {name: "__uvs_overview__"}')
        wait(0.5)
        for _ in range(12):
            if not rclpy.ok():
                return False
            response = gazebo(
                'service', '-s', '/gui/move_to/pose', '--reqtype', 'gz.msgs.GUICamera',
                '--reptype', 'gz.msgs.Boolean', '--timeout', '750', '-r', pose,
            )
            if 'data: true' in response:
                return True
            wait(0.5)
        node.get_logger().error('Gazebo camera service unavailable')
        return False

    try:
        gazebo('topic', '-e', '-n', '1', '-t', '/gui/camera/pose', timeout=20)
        if not overview() or director != 'true':
            return
        while rclpy.ok():
            wait(1)
            node.get_logger().info('Panoramic view: 22 seconds')
            wait(22)
            models = gazebo('model', '--list').splitlines()
            present = [(name, offset) for name, _, offset in VEHICLES
                       if f'    - {name}' in models]
            skipped = [name for name, _ in present if name in completed]
            if skipped:
                node.get_logger().info(
                    'Skipping completed vehicles: ' + ', '.join(skipped),
                    throttle_duration_sec=30.0,
                )
            shots = [(name, offset) for name, offset in present if name not in completed]
            if not shots:
                continue
            for name, (x, y, z) in shots:
                if not rclpy.ok():
                    return
                gazebo('topic', '-t', '/gui/track', '-m', 'gz.msgs.CameraTrack', '-p',
                       f'track_mode: FOLLOW follow_target: {{name: "{name}"}} '
                       f'follow_offset: {{x: {x} y: {y} z: {z}}} '
                       'follow_pgain: 0.035 track_pgain: 0.035')
                node.get_logger().info(f'Following {name}: 15 seconds')
                wait(15)
            if not overview():
                return
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
