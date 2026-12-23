#!/usr/bin/env python3
"""Evaluacion segun el informe: AP interpolada de 11 puntos (ec. 3.34), IoU 0.5 y un umbral
de confianza elegido en validacion (maximo F1) y aplicado una sola vez a prueba.
Compara YOLO con una linea base de umbral de color HSV."""
import glob, json, os
import cv2
import numpy as np
from ultralytics import YOLO

Y = os.path.dirname(os.path.abspath(__file__))


def cargar(part):
    res = []
    for f in sorted(glob.glob(f'{Y}/dataset/images/{part}/*.jpg')):
        gt = []
        for l in open(f.replace('/images/', '/labels/').replace('.jpg', '.txt')):
            _, x, y, w, h = map(float, l.split())
            gt.append([(x - w / 2) * 640, (y - h / 2) * 480, (x + w / 2) * 640, (y + h / 2) * 480])
        res.append((f, gt))
    return res


def iou(a, b):
    x = max(0, min(a[2], b[2]) - max(a[0], b[0])); y = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    i = x * y
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i + 1e-9)


def emparejar(datos, preds):
    """Lista (confianza, es_verdadero_positivo) y total de instancias."""
    res, total = [], 0
    for (_, gt), pr in zip(datos, preds):
        total += len(gt)
        libres = list(range(len(gt)))
        for conf, caja in sorted(pr, reverse=True):
            mejor = max(libres, key=lambda i: iou(caja, gt[i]), default=None)
            if mejor is not None and iou(caja, gt[mejor]) >= 0.5:
                libres.remove(mejor); res.append((conf, True))
            else:
                res.append((conf, False))
    return sorted(res, reverse=True), total


def ap11(res, total):
    tp = np.cumsum([r[1] for r in res]); n = np.arange(1, len(res) + 1)
    if not len(res):
        return 0.0
    p, r = tp / n, tp / total
    return float(np.mean([p[r >= t].max() if np.any(r >= t) else 0.0 for t in np.linspace(0, 1, 11)]))


def metricas(res, total, u):
    tp = sum(1 for c, v in res if c >= u and v); fp = sum(1 for c, v in res if c >= u and not v)
    fn = total - tp; p = tp / max(tp + fp, 1); r = tp / max(total, 1)
    return {'VP': tp, 'FP': fp, 'FN': fn, 'precision': p, 'sensibilidad': r, 'F1': 2 * p * r / max(p + r, 1e-9)}


def pred_yolo(modelo, datos):
    preds = []
    for i in range(0, len(datos), 32):
        for r in modelo.predict([d[0] for d in datos[i:i + 32]], conf=0.001, iou=0.6, imgsz=640, verbose=False):
            preds.append([(float(c), b.tolist()) for c, b in zip(r.boxes.conf.cpu(), r.boxes.xyxy.cpu())])
    return preds


def pred_hsv(datos, bajo=(18, 90, 60), alto=38):
    """Linea base: pixeles amarillos; la 'confianza' es el area relativa de la region."""
    preds = []
    for f, _ in datos:
        h = cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2HSV)
        m = cv2.inRange(h, bajo, (alto, 255, 255))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
        n, _, s, _ = cv2.connectedComponentsWithStats(m)
        preds.append([(min(1.0, s[i, 4] / 600), [s[i, 0], s[i, 1], s[i, 0] + s[i, 2], s[i, 1] + s[i, 3]])
                      for i in range(1, n) if s[i, 4] >= 10])
    return preds


def ajustar_hsv(val):
    """Busca en validacion el rango de color con mejor F1."""
    mejor = None
    for h0 in (18, 21, 23, 25, 27):
        for s0 in (60, 100, 140):
            for v0 in (40, 90, 140):
                for h1 in (34, 38, 45):
                    r, n = emparejar(val, pred_hsv(val, (h0, s0, v0), h1))
                    f1 = max((metricas(r, n, u)['F1'] for u in (0.03, 0.1, 0.2, 0.35, 0.5, 0.75)), default=0)
                    if mejor is None or f1 > mejor[0]:
                        mejor = (f1, (h0, s0, v0), h1)
    return mejor[1], mejor[2]


def main():
    val, test = cargar('val'), cargar('test')
    modelo = YOLO(f'{Y}/modelo/clorosis.pt')
    salida = {'datos': {'prueba_imagenes': len(test), 'prueba_con_clorosis': sum(bool(g) for _, g in test),
                        'prueba_instancias': sum(len(g) for _, g in test)}}
    bajo, alto = ajustar_hsv(val)
    salida['datos']['hsv_ajustado_en_val'] = {'minimo': bajo, 'matiz_max': alto}
    for nombre, f in (('YOLO11n', lambda d: pred_yolo(modelo, d)), ('HSV', lambda d: pred_hsv(d, bajo, alto))):
        rv, nv = emparejar(val, f(val))
        u = max(sorted({round(c, 3) for c, _ in rv}), key=lambda t: metricas(rv, nv, t)['F1'])
        rt, nt = emparejar(test, f(test))
        salida[nombre] = {'umbral_fijado_en_val': u, 'mAP50_11puntos': ap11(rt, nt), **metricas(rt, nt, u)}
    r = modelo.val(data=f'{Y}/dataset/clorosis.yaml', split='test', plots=False, verbose=False,
                   project=f'{Y}/runs', name='val_test', exist_ok=True)
    salida['YOLO11n']['mAP50_ultralytics_101puntos'] = float(r.box.map50)
    json.dump(salida, open(f'{Y}/modelo/metricas.json', 'w'), indent=2)
    json.dump({'umbral': salida['YOLO11n']['umbral_fijado_en_val']}, open(f'{Y}/modelo/umbral.json', 'w'))
    print(json.dumps(salida, indent=2))


if __name__ == '__main__':
    main()
