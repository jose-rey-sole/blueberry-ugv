#!/usr/bin/env python3
"""YOLO sobre las dos camaras RGB-D: caja + profundidad + pose SLAM -> posicion en el mapa.

Guarda observaciones (I2), usa la pose del instante de captura (I1) y fusiona las
detecciones repetidas en hallazgos.
"""
import collections, csv, json, os, time
import cv2
import numpy as np
import rclpy
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rclpy.time import Time
from message_filters import Subscriber, TimeSynchronizer
from sensor_msgs.msg import CameraInfo, Image
from tf2_ros import Buffer, TransformException, TransformListener
from visualization_msgs.msg import Marker, MarkerArray
from ultralytics import YOLO

CAMARAS = ('camara_izq', 'camara_der')


class Detector(Node):
    def __init__(self):
        super().__init__('detector_clorosis')
        casa = os.environ.get('UGV_HOME', os.path.expanduser('~/blueberry-ugv'))
        ruta = self.declare_parameter('modelo', casa + '/vision/modelo/clorosis.pt').value
        umbral = self.declare_parameter('umbral', -1.0).value
        if umbral < 0:
            umbral = json.load(open(os.path.join(os.path.dirname(ruta), 'umbral.json')))['umbral']
        self.umbral = umbral
        self.rango = self.declare_parameter('rango_max', 2.5).value
        self.radio = self.declare_parameter('radio_fusion', 0.22).value
        self.minimo = self.declare_parameter('observaciones_minimas', 3).value
        etiqueta = self.declare_parameter('etiqueta', 'slam').value
        self.ventana = self.declare_parameter('ventana', False).value
        self.vistas = {c: np.zeros((480, 640, 3), np.uint8) for c in CAMARAS}
        self.modelo = YOLO(ruta)
        self.modelo.predict(np.zeros((480, 640, 3), np.uint8), verbose=False)
        self.dir = os.path.join(casa, 'results', f'deteccion_{etiqueta}_{time.strftime("%Y%m%d_%H%M%S")}')
        os.makedirs(self.dir + '/imagenes', exist_ok=True)
        self.f = open(self.dir + '/observaciones.csv', 'w', newline='')
        self.csv = csv.writer(self.f)
        self.csv.writerow(['obs', 'hallazgo', 'camara', 't_captura', 'imagen', 'clase', 'confianza',
                           'u0', 'v0', 'u1', 'v1', 'distancia', 'x', 'y', 'z', 'marco', 'estado'])
        self.n_obs = 0
        self.hallazgos = []
        self.cola = collections.deque(maxlen=60)
        self.descartados = 0
        self.latencias = []
        self.K = {}
        self.buf = Buffer(cache_time=Duration(seconds=30))
        TransformListener(self.buf, self)
        self.pub_img = self.create_publisher(Image, 'deteccion/imagen', 2)
        qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.pub_marc = self.create_publisher(MarkerArray, 'deteccion/marcadores', qos)
        self.sincs = []
        for c in CAMARAS:
            self.create_subscription(CameraInfo, f'{c}/camera_info', lambda m, c=c: self.K.__setitem__(c, m.k),
                                     qos_profile_sensor_data)
            s = TimeSynchronizer([Subscriber(self, Image, f'{c}/image_raw', qos_profile=qos_profile_sensor_data),
                                  Subscriber(self, Image, f'{c}/depth/image_raw',
                                             qos_profile=qos_profile_sensor_data)], 10)
            s.registerCallback(lambda a, b, c=c: self.cola.append((c, a, b, self.get_clock().now())))
            self.sincs.append(s)
        if self.ventana:                      # se abre desde el inicio, sin barra de herramientas
            cv2.namedWindow('Deteccion de clorosis (YOLO)',
                            cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO | cv2.WINDOW_GUI_NORMAL)
            cv2.resizeWindow('Deteccion de clorosis (YOLO)', 1280, 524)
        self.create_timer(0.02, self.procesar)
        self.create_timer(3.0, self.guardar)
        self.get_logger().info(f'Detector listo (umbral {self.umbral:.3f}). Resultados en {self.dir}')

    def procesar(self):
        if not self.cola:
            return
        cam, img, prof, llegada = self.cola[0]
        stamp = Time.from_msg(img.header.stamp)
        try:       # pose del instante de captura, no la mas reciente
            tf = self.buf.lookup_transform('map', img.header.frame_id, stamp)
        except TransformException:
            if (self.get_clock().now() - llegada).nanoseconds < 1.5e9:
                return
            tf = None
        self.cola.popleft()
        if cam not in self.K:
            return
        bgr = np.frombuffer(img.data, np.uint8).reshape(img.height, img.width, 3)[:, :, ::-1].copy()
        depth = np.frombuffer(prof.data, np.float32).reshape(prof.height, prof.width)
        r = self.modelo.predict(bgr, conf=self.umbral, iou=0.6, imgsz=640, verbose=False)[0]
        self.latencias.append(r.speed['preprocess'] + r.speed['inference'] + r.speed['postprocess'])
        nombre = ''
        if len(r.boxes):
            nombre = f'imagenes/{cam}_{stamp.nanoseconds}.jpg'
            cv2.imwrite(os.path.join(self.dir, nombre), bgr, [cv2.IMWRITE_JPEG_QUALITY, 80])
        for conf, caja in zip(r.boxes.conf.cpu().numpy(), r.boxes.xyxy.cpu().numpy()):
            self.observar(cam, stamp, tf, depth, float(conf), caja, nombre)
        anot = r.plot()
        m = Image(height=anot.shape[0], width=anot.shape[1], encoding='bgr8', step=anot.shape[1] * 3,
                  data=anot.tobytes())
        m.header = img.header
        self.pub_img.publish(m)
        if self.ventana:
            self.mostrar(cam, anot)

    def mostrar(self, cam, imagen):
        self.vistas[cam] = imagen
        vista = np.hstack([self.vistas[c] for c in CAMARAS])
        barra = np.zeros((44, vista.shape[1], 3), np.uint8)
        for x, texto in ((10, 'CAMARA IZQUIERDA'), (650, 'CAMARA DERECHA')):
            cv2.putText(vista, texto, (x, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 2)
        cv2.putText(barra, f'Hallazgos confirmados en el mapa: {len(self.confirmados())}    '
                    f'Observaciones: {self.n_obs}', (10, 29), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 230, 255), 2)
        cv2.imshow('Deteccion de clorosis (YOLO)', np.vstack([vista, barra]))
        cv2.waitKey(1)

    def observar(self, cam, stamp, tf, depth, conf, caja, nombre):
        u0, v0, u1, v1 = caja
        du, dv = 0.2 * (u1 - u0), 0.2 * (v1 - v0)
        z = depth[int(v0 + dv):int(v1 - dv) + 1, int(u0 + du):int(u1 - du) + 1]
        z = z[np.isfinite(z) & (z > 0.12) & (z < 7.9)]
        punto, dist, hid = (np.nan,) * 3, np.nan, -1
        if z.size < 5:
            estado = 'sin_profundidad'
        else:
            dist = float(np.percentile(z, 30))     # primer plano: las hojas, no el fondo entre ellas
            if dist > self.rango:
                estado = 'fuera_de_alcance'
            elif tf is None:
                estado = 'sin_pose'
            else:
                k = self.K[cam]
                p = np.array([((u0 + u1) / 2 - k[2]) * dist / k[0], ((v0 + v1) / 2 - k[5]) * dist / k[4], dist])
                q, t = tf.transform.rotation, tf.transform.translation
                a = np.array([q.x, q.y, q.z])
                p = p + 2 * np.cross(a, np.cross(a, p) + q.w * p)
                punto = p + [t.x, t.y, t.z]
                estado = 'localizada'
                hid = self.fusionar(punto, conf, cam, stamp, nombre, dist)
        self.n_obs += 1
        self.csv.writerow([self.n_obs, hid, cam, f'{stamp.nanoseconds * 1e-9:.3f}', nombre, 'clorosis_visible',
                           f'{conf:.3f}', *[int(v) for v in caja], f'{dist:.3f}',
                           *[f'{v:.3f}' for v in punto], 'map', estado])

    def fusionar(self, p, conf, cam, stamp, nombre, dist):
        cerca = min(self.hallazgos, key=lambda h: np.linalg.norm(h['p'] - p), default=None)
        if cerca is None or np.linalg.norm(cerca['p'] - p) > self.radio:
            self.hallazgos.append({'id': len(self.hallazgos), 'p': p.copy(), 'peso': 0.0, 'n': 0,
                                   'conf': 0.0, 'primera_imagen': nombre, 't': stamp.nanoseconds * 1e-9})
            cerca = self.hallazgos[-1]
        w = conf / max(dist, 0.3) ** 2                 # las vistas cercanas pesan mas
        cerca['p'] = (cerca['p'] * cerca['peso'] + p * w) / (cerca['peso'] + w)
        cerca['peso'] += w
        cerca['n'] += 1
        cerca['conf'] = max(cerca['conf'], conf)
        return cerca['id']

    def confirmados(self):
        return [h for h in self.hallazgos if h['n'] >= self.minimo]

    def guardar(self):
        self.f.flush()
        datos = {'umbral': self.umbral, 'observaciones': self.n_obs,
                 'latencia_ms_mediana': float(np.median(self.latencias)) if self.latencias else None,
                 'hallazgos': [{'id': h['id'], 'x': float(h['p'][0]), 'y': float(h['p'][1]), 'z': float(h['p'][2]),
                                'observaciones': h['n'], 'confianza_max': h['conf'], 'primera_imagen': h['primera_imagen']}
                               for h in self.confirmados()]}
        with open(self.dir + '/hallazgos.json', 'w') as f:
            json.dump(datos, f, indent=1)
        ms = MarkerArray()
        for h in self.confirmados():
            m = Marker()
            m.header.frame_id, m.ns, m.id, m.type = 'map', 'clorosis', h['id'], Marker.SPHERE
            m.pose.position.x, m.pose.position.y, m.pose.position.z = [float(v) for v in h['p']]
            m.pose.orientation.w = 1.0
            m.scale.x = m.scale.y = m.scale.z = 0.18
            m.color.r, m.color.g, m.color.a = 1.0, 0.85, 0.9
            ms.markers.append(m)
        if rclpy.ok():
            self.pub_marc.publish(ms)


def main():
    rclpy.init()
    n = Detector()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        n.guardar()
        n.f.close()


if __name__ == '__main__':
    main()
