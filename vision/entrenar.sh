#!/bin/bash
# Genera datos (si faltan), entrena y evalua el detector.
set -e
export UGV_HOME="${UGV_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
Y=$UGV_HOME/vision
[ -f $Y/dataset/clorosis.yaml ] || bash $Y/preparar_datos.sh
source $Y/entorno.sh; mkdir -p $YOLO_CONFIG_DIR
PY=$Y/venv_yolo/bin/python
$Y/venv_yolo/bin/yolo settings sync=False > /dev/null
$PY $Y/entrenar.py
$PY $Y/evaluar_detector.py
