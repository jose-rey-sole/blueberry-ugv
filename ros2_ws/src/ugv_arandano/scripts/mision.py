#!/usr/bin/env python3
"""Recorre los tres pasillos en serpentina enviando la ruta de referencia a Nav2 (FollowPath)."""
import math
import rclpy
from rclpy.action import ActionClient
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile
from geometry_msgs.msg import PoseStamped
from nav_msgs.msg import Path
from nav2_msgs.action import FollowPath

INICIO = (-1.0, -2.2)          # pose de aparicion en el mundo; es el origen del mapa
PASO = 0.05


def ruta_mundo():
    """Lista de (x, y, es_recta) en coordenadas del mundo."""
    pts = []

    def recta(x0, x1, y):
        n = int(abs(x1 - x0) / PASO)
        pts.extend((x0 + (x1 - x0) * i / n, y, True) for i in range(n + 1))

    def giro(cx, y0, y1, lado):
        r, cy = (y1 - y0) / 2, (y0 + y1) / 2
        n = int(math.pi * r / PASO)
        pts.extend((cx + lado * r * math.sin(math.pi * i / n), cy - r * math.cos(math.pi * i / n), False)
                   for i in range(1, n))

    recta(INICIO[0], 15.2, -2.2)
    giro(15.2, -2.2, 0.0, 1)
    recta(15.2, -1.2, 0.0)
    giro(-1.2, 0.0, 2.2, -1)
    recta(-1.2, 15.0, 2.2)
    return pts


class Mision(Node):
    def __init__(self):
        super().__init__('mision')
        qos = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.pub = self.create_publisher(Path, 'mision/ruta', qos)
        self.cli = ActionClient(self, FollowPath, 'follow_path')

    def mensaje(self):
        m = Path()
        m.header.frame_id = 'map'
        pts = ruta_mundo()
        for i, (x, y, _) in enumerate(pts):
            a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
            yaw = math.atan2(b[1] - a[1], b[0] - a[0])
            p = PoseStamped()
            p.header.frame_id = 'map'
            p.pose.position.x, p.pose.position.y = x - INICIO[0], y - INICIO[1]
            p.pose.orientation.z, p.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
            m.poses.append(p)
        return m

    def ejecutar(self):
        ruta = self.mensaje()
        self.pub.publish(ruta)
        self.get_logger().info('Esperando a Nav2...')
        self.cli.wait_for_server()
        for intento in range(30):
            goal = FollowPath.Goal(path=ruta, controller_id='FollowPath', goal_checker_id='general_goal_checker')
            f = self.cli.send_goal_async(goal)
            rclpy.spin_until_future_complete(self, f)
            if f.result().accepted:
                break
            self.get_clock().sleep_for(rclpy.duration.Duration(seconds=2))
        else:
            self.get_logger().error('Nav2 no acepto la ruta')
            return
        self.get_logger().info('Mision iniciada')
        r = f.result().get_result_async()
        rclpy.spin_until_future_complete(self, r)
        estado = 'COMPLETADA' if r.result().status == 4 else f'FALLIDA (estado {r.result().status})'
        self.get_logger().info(f'Mision {estado}')


def main():
    rclpy.init()
    n = Mision()
    try:
        n.ejecutar()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == '__main__':
    main()
