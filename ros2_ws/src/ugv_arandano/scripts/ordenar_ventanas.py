#!/usr/bin/env python3
"""Acomoda Gazebo (arriba izq.), deteccion (abajo izq.) y RViz (derecha) en el monitor principal.

Usa libX11 (las ventanas corren en X11/XWayland); no requiere paquetes extra.
"""
import ctypes as C
import re
import subprocess
import time

VENTANAS = {'gazebo': r'^Gazebo$', 'deteccion': r'^Deteccion de clorosis', 'rviz': r'RViz$'}


def monitor_principal():
    t = subprocess.run(['xrandr', '--query'], capture_output=True, text=True).stdout
    m = re.search(r' primary (\d+)x(\d+)\+(\d+)\+(\d+)', t) or re.search(r' connected (\d+)x(\d+)\+(\d+)\+(\d+)', t)
    w, h, x, y = map(int, m.groups())
    t = subprocess.run(['xprop', '-root', '_NET_WORKAREA'], capture_output=True, text=True).stdout
    a = [int(v) for v in re.findall(r'\d+', t.split('=')[-1])][:4]
    if len(a) == 4:                      # descuenta la barra superior y el dock
        x0, y0 = max(x, a[0]), max(y, a[1])
        return x0, y0, min(x + w, a[0] + a[2]) - x0, min(y + h, a[1] + a[3]) - y0
    return x, y, w, h


def disposicion(x, y, w, h, titulo=37):
    izq = int(w * 0.56)
    alto_det = int(izq * 524 / 1280)     # proporcion de las dos camaras mas la barra
    alto_gz = h - alto_det - 2 * titulo
    return {'gazebo': (x, y, izq, alto_gz),
            'deteccion': (x, y + titulo + alto_gz, izq, alto_det),
            'rviz': (x + izq, y, w - izq, h - titulo)}


class X:
    def __init__(self):
        self.l = C.CDLL('libX11.so.6')
        self.l.XOpenDisplay.restype = C.c_void_p
        self.l.XDefaultRootWindow.restype = C.c_ulong
        self.l.XDefaultRootWindow.argtypes = [C.c_void_p]
        self.l.XQueryTree.argtypes = [C.c_void_p, C.c_ulong] + [C.c_void_p] * 4
        self.l.XFetchName.argtypes = [C.c_void_p, C.c_ulong, C.c_void_p]
        self.l.XMoveResizeWindow.argtypes = [C.c_void_p, C.c_ulong, C.c_int, C.c_int, C.c_uint, C.c_uint]
        self.l.XFree.argtypes = [C.c_void_p]
        self.l.XFlush.argtypes = [C.c_void_p]
        self.l.XSync.argtypes = [C.c_void_p, C.c_int]
        # una ventana puede desaparecer mientras se recorre el arbol: no abortar por eso
        self.manejador = C.CFUNCTYPE(C.c_int, C.c_void_p, C.c_void_p)(lambda d, e: 0)
        self.l.XSetErrorHandler(self.manejador)
        self.d = self.l.XOpenDisplay(None)

    def buscar(self, patron, w=None):
        w = w or self.l.XDefaultRootWindow(self.d)
        nombre = C.c_char_p()
        if self.l.XFetchName(self.d, w, C.byref(nombre)) and nombre.value:
            ok = re.search(patron, nombre.value.decode('utf-8', 'replace'))
            self.l.XFree(nombre)
            if ok:
                return w
        raiz, padre, hijos, n = C.c_ulong(), C.c_ulong(), C.POINTER(C.c_ulong)(), C.c_uint()
        if not self.l.XQueryTree(self.d, w, C.byref(raiz), C.byref(padre), C.byref(hijos), C.byref(n)):
            return None
        lista = [hijos[i] for i in range(n.value)]
        if n.value:
            self.l.XFree(hijos)
        return next((r for r in (self.buscar(patron, h) for h in lista) if r), None)

    def mover(self, w, x, y, ancho, alto):
        self.l.XMoveResizeWindow(self.d, w, x, y, ancho, alto)
        self.l.XSync(self.d, 0)


def main():
    x = X()
    sitios = disposicion(*monitor_principal())
    veces = dict.fromkeys(VENTANAS, 0)
    fin = time.time() + 90
    try:
        # cada ventana se coloca varias veces porque algunas restauran su tamano al arrancar
        while time.time() < fin and min(veces.values()) < 4:
            for nombre, patron in VENTANAS.items():
                if veces[nombre] < 4:
                    w = x.buscar(patron)
                    if w:
                        x.mover(w, *sitios[nombre])
                        veces[nombre] += 1
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
