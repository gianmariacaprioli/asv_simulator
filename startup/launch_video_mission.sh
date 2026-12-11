#!/usr/bin/env bash
set -euo pipefail

usage() {
  printf 'Usage: %s [viana|wind-turbine] [countdown-seconds]\n' "${0##*/}"
}

case "${1:-viana}" in
  viana) world=viana_port ;;
  wind-turbine) world=ocean_world ;;
  -h|--help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac

countdown="${2:-0}"
if (( $# > 2 )) || [[ ! "$countdown" =~ ^[0-9]+([.][0-9]+)?$ ]]; then
  usage >&2
  exit 2
fi

launch_args=(
  ros2 launch vessel_system fleet_inspection.launch.py "world:=$world"
  start_gz_gui:=true start_rviz:=true show_trajectories:=true
  camera_director:=true "countdown:=$countdown"
)
entrypoint=/ros_entrypoint_workspace.sh

if [[ -f /.dockerenv && -x "$entrypoint" ]]; then
  exec "$entrypoint" "${launch_args[@]}"
fi

docker_args=(exec -i)
if [[ -t 0 && -t 1 ]]; then
  docker_args+=(-t)
fi

python3 - <<'PY' &
import ctypes as c
from ctypes.util import find_library
import re
import subprocess
import time

x11 = c.CDLL(find_library("X11"))
xtest = c.CDLL(find_library("Xtst"))
x11.XOpenDisplay.restype = c.c_void_p
display = c.c_void_p(x11.XOpenDisplay(None))
if not display:
    raise SystemExit("X11 display is unavailable")
x11.XStringToKeysym.restype = c.c_ulong

def key(name, pressed):
    symbol = c.c_ulong(x11.XStringToKeysym(name.encode()))
    code = x11.XKeysymToKeycode(display, symbol)
    xtest.XTestFakeKeyEvent(display, code, pressed, c.c_ulong(0))

def tile(window_id, side):
    x11.XSetInputFocus(display, c.c_ulong(int(window_id, 16)), 2, c.c_ulong(0))
    x11.XFlush(display)
    time.sleep(0.25)
    key("Super_L", 1)
    key(side, 1)
    key(side, 0)
    key("Super_L", 0)
    x11.XFlush(display)
    time.sleep(0.25)

workarea = subprocess.check_output(["xprop", "-root", "_NET_WORKAREA"], text=True)
left, _, width, _ = map(int, re.findall(r"-?\d+", workarea.split("=")[1])[:4])
half = width // 2

def aligned(window, expected_x, expected_width):
    info = subprocess.check_output(["xwininfo", "-id", window], text=True)
    x = int(re.search(r"Absolute upper-left X:\s*(-?\d+)", info)[1])
    width = int(re.search(r"Width:\s*(\d+)", info)[1])
    return abs(x - expected_x) <= 1 and abs(width - expected_width) <= 1

deadline = time.monotonic() + 65
stable_since = None
while time.monotonic() < deadline:
    windows = subprocess.check_output(["xwininfo", "-root", "-tree"], text=True)
    gazebo = re.search(r'^\s*(0x[\da-f]+) "Gazebo Sim": \("gz-sim-gui"', windows, re.M)
    rviz = re.search(r'^\s*(0x[\da-f]+) "[^"\n]* - RViz": \("rviz2"', windows, re.M)
    if gazebo and rviz:
        placements = ((gazebo[1], "Left", left, half),
                      (rviz[1], "Right", left + half, width - half))
        if all(aligned(window, x, w) for window, _, x, w in placements):
            stable_since = stable_since or time.monotonic()
            if time.monotonic() - stable_since >= 20:
                print("Window layout verified. Gazebo is on the left and RViz2 is on the right.")
                break
        else:
            stable_since = None
            for window, side, x, w in placements:
                if not aligned(window, x, w):
                    tile(window, side)
    time.sleep(0.75)
else:
    raise SystemExit("Gazebo and RViz2 did not settle into the requested layout within 65 seconds")

PY
layout_pid=$!
trap 'kill "$layout_pid" 2>/dev/null || true' EXIT

docker "${docker_args[@]}" uvs_system "$entrypoint" "${launch_args[@]}"
