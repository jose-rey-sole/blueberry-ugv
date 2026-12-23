# source: entorno de Python para YOLO (aislado de los paquetes de usuario)
export UGV_HOME="${UGV_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
export PYTHONNOUSERSITE=1
export YOLO_CONFIG_DIR="$UGV_HOME/vision/config"
export YOLO_VERBOSE=true
export MPLBACKEND=Agg
