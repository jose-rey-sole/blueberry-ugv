#!/usr/bin/env python3
"""K6: compara los hallazgos del mapa con la posicion real de los racimos.

Uso: evaluar_hallazgos.py [carpeta_deteccion]   (por defecto la mas reciente)
"""
import glob, json, math, os, sys
from ament_index_python.packages import get_package_share_directory
from mision import INICIO

FILAS = 4


def main():
    base = os.path.join(os.environ.get('UGV_HOME', os.path.expanduser('~/blueberry-ugv')), 'results')
    d = sys.argv[1] if len(sys.argv) > 1 else max(glob.glob(base + '/deteccion_*'), key=os.path.getmtime)
    det = json.load(open(d + '/hallazgos.json'))
    verdad = json.load(open(os.path.join(get_package_share_directory('ugv_arandano'), 'worlds',
                                         'arandanos.clorosis.json')))
    # las caras exteriores de las hileras extremas no dan a ningun pasillo recorrido
    obs = [v for v in verdad if not (v['hilera'] == 0 and v['cara'] == -1)
           and not (v['hilera'] == FILAS - 1 and v['cara'] == 1)]
    pares = sorted((math.hypot(h['x'] - (v['x'] - INICIO[0]), h['y'] - (v['y'] - INICIO[1])), i, v['id'])
                   for i, h in enumerate(det['hallazgos']) for v in verdad)
    uh, uv, err = set(), set(), []
    for e, i, j in pares:
        if e > 0.5:
            break
        if i not in uh and j not in uv:
            uh.add(i); uv.add(j); err.append(e)
    n_obs_ids = {v['id'] for v in obs}
    s = sorted(err)
    filas = open(d + '/observaciones.csv').read().splitlines()[1:]
    estados = {}
    for f in filas:
        e = f.rsplit(',', 1)[1]
        estados[e] = estados.get(e, 0) + 1
    texto = [f'Carpeta: {d}',
             f'Racimos con clorosis en el mundo: {len(verdad)} (observables desde los pasillos: {len(obs)})',
             f'Hallazgos confirmados: {len(det["hallazgos"])}',
             f'Racimos observables encontrados: {len(uv & n_obs_ids)}/{len(obs)}',
             f'Hallazgos sin racimo a menos de 0.5 m (falsos o duplicados): {len(det["hallazgos"]) - len(uh)}']
    if s:
        texto.append(f'K6 error 2D: mediana {s[len(s) // 2]:.3f}  P95 {s[int(0.95 * (len(s) - 1))]:.3f}  '
                     f'max {s[-1]:.3f} m (n={len(s)})')
    texto.append(f'Observaciones: {len(filas)} {estados}')
    texto.append(f'Latencia YOLO mediana: {det["latencia_ms_mediana"]:.1f} ms')
    open(d + '/resumen.txt', 'w').write('\n'.join(texto) + '\n')
    print('\n'.join(texto))


if __name__ == '__main__':
    main()
