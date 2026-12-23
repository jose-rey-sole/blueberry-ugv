#!/bin/bash
# Uso: bash ros2_ws/correr.sh [toolbox|ndt] [argumentos extra, p. ej. mision:=true]
# UGV_HOME: raiz del repositorio (por defecto, la carpeta que contiene a ros2_ws).
export UGV_HOME="${UGV_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
slam=${1:-toolbox}; shift
source /opt/ros/humble/setup.bash
source "$UGV_HOME/ros2_ws/install/setup.bash"
exec ros2 launch ugv_arandano sim.launch.py slam:=$slam "$@"
