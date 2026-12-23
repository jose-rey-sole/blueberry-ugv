#!/usr/bin/env python3
"""Compara SLAM y odometria contra la pose real de Gazebo y mide el error lateral (K4)."""
import csv, math, os, time
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.time import Time
from nav_msgs.msg import Odometry
from tf2_ros import Buffer, TransformException, TransformListener
from mision import INICIO, ruta_mundo


def estadisticas(e):
    if not e:
        return 'sin datos'
    s = sorted(e)
    return (f'RMSE {math.sqrt(sum(v * v for v in s) / len(s)):.3f}  P95 {s[int(0.95 * (len(s) - 1))]:.3f}  '
            f'max {s[-1]:.3f} m  (n={len(s)})')


class Evaluar(Node):
    def __init__(self):
        super().__init__('evaluar')
        self.etiqueta = self.declare_parameter('etiqueta', 'slam').value
        self.buf = Buffer()
        TransformListener(self.buf, self)
        self.ruta = ruta_mundo()
        self.i = 0
        self.err = {'slam': [], 'odometria': [], 'lat_recta': [], 'lat_giro': []}
        self.pendiente = []
        carpeta = os.path.join(os.environ.get('UGV_HOME', os.path.expanduser('~/blueberry-ugv')), 'results')
        os.makedirs(carpeta, exist_ok=True)
        self.base = os.path.join(carpeta, f'{self.etiqueta}_{time.strftime("%Y%m%d_%H%M%S")}')
        self.f = open(self.base + '.csv', 'w', newline='')
        self.csv = csv.writer(self.f)
        self.csv.writerow(['t', 'x_real', 'y_real', 'x_slam', 'y_slam', 'x_odom', 'y_odom', 'err_lateral', 'recta'])
        self.ultimo = 0.0
        self.create_subscription(Odometry, 'ground_truth', self.cb, 10)
        self.create_timer(5.0, self.resumen, clock=rclpy.clock.Clock())

    def cb(self, m):
        t = Time.from_msg(m.header.stamp).nanoseconds * 1e-9
        if t - self.ultimo >= 0.1:
            self.ultimo = t
            self.pendiente.append((t, m))
        # espera 0.6 s para que existan las transformadas de ese instante
        while self.pendiente and t - self.pendiente[0][0] > 0.6:
            self.procesar(*self.pendiente.pop(0))

    def procesar(self, t, m):
        stamp = Time.from_msg(m.header.stamp)
        try:
            s = self.buf.lookup_transform('map', 'base_footprint', stamp).transform.translation
            o = self.buf.lookup_transform('odom', 'base_footprint', stamp).transform.translation
        except TransformException:
            return
        x, y = m.pose.pose.position.x, m.pose.pose.position.y
        rx, ry = x - INICIO[0], y - INICIO[1]
        es, eo = math.hypot(s.x - rx, s.y - ry), math.hypot(o.x - rx, o.y - ry)
        # punto de ruta mas cercano, buscando solo hacia delante
        ven = range(self.i, min(self.i + 80, len(self.ruta)))
        self.i = min(ven, key=lambda k: (self.ruta[k][0] - x) ** 2 + (self.ruta[k][1] - y) ** 2)
        px, py, recta = self.ruta[self.i]
        lat = math.hypot(px - x, py - y)
        self.err['slam'].append(es)
        self.err['odometria'].append(eo)
        if 0 < self.i < len(self.ruta) - 1:
            # en rectas se evalua solo dentro de la zona de plantas
            if recta and 0.0 <= x <= 14.0:
                self.err['lat_recta'].append(lat)
            elif not recta:
                self.err['lat_giro'].append(lat)
        self.csv.writerow([f'{v:.4f}' for v in (t, rx, ry, s.x, s.y, o.x, o.y, lat)] + [int(recta)])

    def texto(self):
        return '\n'.join([f'Configuracion: {self.etiqueta}',
                          f'Avance en la ruta: {100 * self.i / (len(self.ruta) - 1):.0f} %',
                          f'Error de pose SLAM:      {estadisticas(self.err["slam"])}',
                          f'Error de odometria EKF:  {estadisticas(self.err["odometria"])}',
                          f'Error lateral en rectas: {estadisticas(self.err["lat_recta"])}',
                          f'Error lateral en giros:  {estadisticas(self.err["lat_giro"])}'])

    def resumen(self):
        if not self.err['slam']:
            return
        self.f.flush()
        with open(self.base + '.txt', 'w') as h:
            h.write(self.texto() + '\n')
        self.get_logger().info('\n' + self.texto(), throttle_duration_sec=20.0)


def main():
    rclpy.init()
    n = Evaluar()
    try:
        rclpy.spin(n)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if n.err['slam']:
            with open(n.base + '.txt', 'w') as h:
                h.write(n.texto() + '\n')
        n.f.close()


if __name__ == '__main__':
    main()
