#!/usr/bin/env python3
"""Captura imagenes sinteticas en Gazebo y las etiqueta con la verdad de terreno.

Uso: generar_dataset.py mundo.world mundo.clorosis.json carpeta particion cantidad semilla
La visibilidad de cada racimo se comprueba contra la imagen de profundidad (sin usar el color).
"""
import json, math, os, random, signal, struct, subprocess, sys
import numpy as np
import rclpy
from gazebo_msgs.srv import SetEntityState
from sensor_msgs.msg import CameraInfo, Image
from PIL import Image as PIL

AQUI = os.path.dirname(os.path.abspath(__file__))
MALLAS = os.path.join(AQUI, '..', 'ros2_ws', 'src', 'ugv_arandano', 'meshes', 'plantas')
CAMARA = '''<model name="cap"><pose>0 -8 1 0 0 0</pose><link name="l"><gravity>false</gravity>
<inertial><mass>0.1</mass></inertial><sensor name="cap" type="depth"><always_on>true</always_on><update_rate>20</update_rate>
<camera><horizontal_fov>1.2043</horizontal_fov><image><width>640</width><height>480</height><format>R8G8B8</format></image>
<clip><near>0.1</near><far>8.0</far></clip></camera>
<plugin name="p" filename="libgazebo_ros_camera.so"><camera_name>cap</camera_name></plugin></sensor></link></model>
<plugin name="estado" filename="libgazebo_ros_state.so"/>'''


def rot(r, p, y):
    cr, sr, cp, sp, cy, sy = math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y)
    return np.array([[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
                     [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
                     [-sp, cp * sr, cp * cr]])


def cuaternion(r, p, y):
    cr, sr, cp, sp, cy, sy = [f(a / 2) for a in (r, p, y) for f in (math.cos, math.sin)]
    return (sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy,
            cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy)


def puntos_racimos(verdad):
    g = np.random.default_rng(0)
    res = []
    for v in verdad:
        b = open(os.path.join(MALLAS, f'racimo_{v["malla"]}.stl'), 'rb').read()
        n = struct.unpack_from('<I', b, 80)[0]
        t = np.frombuffer(b, np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]), n, 84)['v'].astype(float)
        i = g.integers(0, n, 500)
        w = g.random((500, 2)); m = w.sum(1) > 1; w[m] = 1 - w[m]
        q = t[i, 0] + w[:, :1] * (t[i, 1] - t[i, 0]) + w[:, 1:] * (t[i, 2] - t[i, 0])
        res.append(q @ rot(*v['rpy']).T + [v['x'], v['y'], v['z']])
    return res


def etiquetar(pose, puntos, depth, K):
    """Devuelve (cajas, ambigua)."""
    R, c = rot(*pose[3:]), np.array(pose[:3])
    cajas, ambigua = [], False
    for q in puntos:
        l = (q - c) @ R
        l = l[(l[:, 0] > 0.15) & (l[:, 0] < 7.9)]
        if len(l) < 50:
            continue
        u = K[2] - K[0] * l[:, 1] / l[:, 0]
        v = K[5] - K[4] * l[:, 2] / l[:, 0]
        d = (u >= 0) & (u < 639.5) & (v >= 0) & (v < 479.5)
        if d.sum() < 25:
            continue
        ui, vi, x = np.round(u[d]).astype(int), np.round(v[d]).astype(int), l[d, 0]
        ui, vi = np.minimum(ui, 639), np.minimum(vi, 479)
        vis = np.abs(depth[vi, ui] - x) < 0.025
        frac = vis.sum() / len(q)
        if vis.sum() < 20 or frac < 0.07:
            continue
        x0, x1 = np.percentile(u[d][vis], [0.5, 99.5]); y0, y1 = np.percentile(v[d][vis], [0.5, 99.5])
        if min(x1 - x0, y1 - y0) < 8:
            continue                      # demasiado pequeno para etiquetarlo
        if frac < 0.18 or np.median(x) > 5.0:
            ambigua = True                # ni positivo claro ni negativo: se descarta la imagen
            continue
        cajas.append(((x0 + x1) / 1280, (y0 + y1) / 960, (x1 - x0) / 640, (y1 - y0) / 480))
    return cajas, ambigua


def pose_aleatoria(verdad):
    if random.random() < 0.65:
        v = random.choice(verdad)
        cara, d = v['cara'], random.uniform(0.45, 1.7)
        x, y = v['x'] + random.uniform(-0.55, 0.55), v['y'] + cara * d
    else:
        fila = random.choice([-3.3, -1.1, 1.1, 3.3])
        cara = random.choice([-1, 1])
        x, y = random.uniform(-1.0, 15.0), fila + cara * random.uniform(0.55, 1.6)
    yaw = -cara * math.pi / 2 + random.uniform(-0.45, 0.45)
    return [x, y, random.uniform(0.19, 0.36), random.uniform(-0.04, 0.04), random.uniform(-0.12, 0.08), yaw]


def main():
    mundo, fverdad, salida, particion, cantidad, semilla = sys.argv[1:7]
    cantidad = int(cantidad); random.seed(int(semilla))
    verdad = json.load(open(fverdad))
    puntos = puntos_racimos(verdad)
    tmp = os.path.join(AQUI, 'mundo_captura.world')
    open(tmp, 'w').write(open(mundo).read().replace('</world>', CAMARA + '</world>'))
    gz = subprocess.Popen(['gzserver', tmp, '-s', 'libgazebo_ros_init.so', '-s', 'libgazebo_ros_factory.so'],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        rclpy.init()
        n = rclpy.create_node('captura')
        ult = {}
        def guardar(k):
            return lambda m: ult.__setitem__(k, m)
        n.create_subscription(Image, '/cap/image_raw', guardar('rgb'), 1)
        n.create_subscription(Image, '/cap/depth/image_raw', guardar('d'), 1)
        n.create_subscription(CameraInfo, '/cap/camera_info', guardar('k'), 1)
        cli = n.create_client(SetEntityState, '/set_entity_state')
        if not cli.wait_for_service(timeout_sec=60):
            raise RuntimeError('Gazebo no ofrece /set_entity_state')
        t = lambda m: m.header.stamp.sec + 1e-9 * m.header.stamp.nanosec
        while len(ult) < 3:
            rclpy.spin_once(n, timeout_sec=1.0)
        for d in ('images', 'labels'):
            os.makedirs(os.path.join(salida, d, particion), exist_ok=True)
        hechas, manifiesto = 0, []
        while hechas < cantidad:
            pose = pose_aleatoria(verdad)
            req = SetEntityState.Request()
            req.state.name = 'cap'
            p, o = req.state.pose.position, req.state.pose.orientation
            p.x, p.y, p.z = pose[:3]
            o.x, o.y, o.z, o.w = cuaternion(*pose[3:])
            antes = t(ult['rgb'])
            f = cli.call_async(req)
            rclpy.spin_until_future_complete(n, f)
            antes = max(antes, t(ult['rgb']))
            while not (t(ult['rgb']) > antes + 0.16 and abs(t(ult['rgb']) - t(ult['d'])) < 1e-4):
                rclpy.spin_once(n, timeout_sec=1.0)
            rgb = np.frombuffer(ult['rgb'].data, np.uint8).reshape(480, 640, 3)
            depth = np.frombuffer(ult['d'].data, np.float32).reshape(480, 640)
            cajas, ambigua = etiquetar(pose, puntos, depth, ult['k'].k)
            if ambigua:
                continue
            nombre = f'{particion}_{semilla}_{hechas:04d}'
            PIL.fromarray(rgb).save(os.path.join(salida, 'images', particion, nombre + '.jpg'), quality=92)
            with open(os.path.join(salida, 'labels', particion, nombre + '.txt'), 'w') as h:
                h.write(''.join('0 %.5f %.5f %.5f %.5f\n' % c for c in cajas))
            manifiesto.append({'imagen': nombre, 'mundo': os.path.basename(mundo), 'pose_camara': pose, 'cajas': len(cajas)})
            hechas += 1
        json.dump(manifiesto, open(os.path.join(salida, f'manifiesto_{particion}_{semilla}.json'), 'w'))
        print(f'{particion} semilla {semilla}: {hechas} imagenes, {sum(m["cajas"] for m in manifiesto)} cajas, '
              f'{sum(m["cajas"] == 0 for m in manifiesto)} sin clorosis', flush=True)
    finally:
        os.killpg(gz.pid, signal.SIGINT)
        try:
            gz.wait(15)
        except subprocess.TimeoutExpired:
            os.killpg(gz.pid, signal.SIGKILL)


if __name__ == '__main__':
    main()
