#!/bin/bash
# Genera el dataset sintetico. Entrenamiento y validacion usan mundos distintos al de prueba (semilla 7).
set -e
export UGV_HOME="${UGV_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
Y=$UGV_HOME/vision; W=$Y/mundos; D=$Y/dataset; export UGV_DATASET=$D
PKG=$UGV_HOME/ros2_ws/src/ugv_arandano
source /opt/ros/humble/setup.bash; source $UGV_HOME/ros2_ws/install/setup.bash
export ROS_DOMAIN_ID=60 GAZEBO_MASTER_URI=http://localhost:11460 GAZEBO_MODEL_DATABASE_URI=
export GAZEBO_MODEL_PATH=$UGV_HOME/ros2_ws/install/ugv_arandano/share:/usr/share/gazebo-11/models
rm -rf $D; mkdir -p $W $D
gen() { # semilla_mundo particion cantidad [semilla_poses]
  if [ $1 = 7 ]; then m=$PKG/worlds/arandanos.world
  else m=$W/mundo_$1.world; python3 $PKG/worlds/generar_mundo.py --semilla $1 --salida $m; fi
  python3 $Y/generar_dataset.py $m ${m%.world}.clorosis.json $D $2 $3 ${4:-$1}
}
for s in 11 12 14 15; do gen $s train 500; done
gen 13 val 400
gen 7 candidatas 700
gen 7 candidatas 600 107     # mas vistas para completar las 150 sin clorosis
gen 7 candidatas 800 207     # margen: este follaje deja menos vistas sin clorosis
# prueba: 150 imagenes con clorosis y 150 sin clorosis (protocolo E1 del informe)
python3 - <<'PY'
import glob, os, random, shutil
D = os.environ['UGV_DATASET']; random.seed(7)
et = sorted(glob.glob(D + '/labels/candidatas/*.txt'))
pos = [f for f in et if os.path.getsize(f)]; neg = [f for f in et if not os.path.getsize(f)]
print('candidatas con/sin clorosis:', len(pos), len(neg))
assert len(pos) >= 150 and len(neg) >= 150
sel = random.sample(pos, 150) + random.sample(neg, 150)
for d in ('images', 'labels'):
    os.makedirs(f'{D}/{d}/test', exist_ok=True)
for f in sel:
    n = os.path.basename(f)[:-4]
    shutil.move(f, f'{D}/labels/test/{n}.txt'); shutil.move(f'{D}/images/candidatas/{n}.jpg', f'{D}/images/test/{n}.jpg')
shutil.rmtree(D + '/images/candidatas'); shutil.rmtree(D + '/labels/candidatas')
print('prueba: 300 imagenes,', sum(len(open(f).readlines()) for f in glob.glob(D + '/labels/test/*.txt')), 'instancias')
open(D + '/clorosis.yaml', 'w').write(f'path: {D}\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n  0: clorosis_visible\n')
PY
