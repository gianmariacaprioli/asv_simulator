# Fleet launch for video recording

Run the launcher from a graphical terminal on the Docker host. It opens the
full fleet in the running `uvs_system` container, with Gazebo on the left and
RViz2 on the right. The host needs Docker, Python 3, `xprop`, `xwininfo`, and an
X11 desktop with Super+Left and Super+Right bound to window tiling.

```bash
./startup/launch_video_mission.sh viana 15
./startup/launch_video_mission.sh wind-turbine 15
```

The optional second argument is the mission countdown in wall-clock seconds.
The countdown starts after the selected vehicles and scene targets are
present. Its default is zero. The Gazebo camera director and RViz trajectories
are enabled in both scenarios. The launcher arranges the windows for
recording. Start the recording separately.

The launcher also works from the source checkout inside `uvs_system`:

```bash
cd /root/ros2_ws/src/asv_simulator/startup
./launch_video_mission.sh viana
```

Inside the container it runs ROS directly. Use the host checkout when you
want the launcher to arrange the host desktop windows automatically.

Press Ctrl+C in the launch terminal to stop the mission before opening a
different world. The container launcher and the image entrypoint are supplied
by the separate `uvs_system_docker` repository.
