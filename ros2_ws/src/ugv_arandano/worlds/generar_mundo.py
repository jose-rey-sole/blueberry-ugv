#!/usr/bin/env python3
"""Genera arandanos.world: 4 hileras de plantas en maceta (valores supuestos de la Tabla 5.5)."""
import argparse, json, math, os, random

FILAS_Y = [-3.3, -1.1, 1.1, 3.3]      # pasillos en y = -2.2, 0, 2.2
LARGO = 14.0
AQUI = os.path.dirname(os.path.abspath(__file__))
args = argparse.ArgumentParser()
args.add_argument('--semilla', type=int, default=7)
args.add_argument('--salida', default=os.path.join(AQUI, 'arandanos.world'))
args = args.parse_args()
random.seed(args.semilla)
PLANTAS = json.load(open(os.path.join(AQUI, '..', 'meshes', 'plantas', 'plantas.json')))
verdad = []


def malla(nombre, archivo, pos, rpy, escala=1.0):
    """Solo visual (con los materiales y texturas del DAE)."""
    return (f'<visual name="{nombre}"><pose>{pos[0]:.3f} {pos[1]:.3f} {pos[2]:.3f} '
            f'{rpy[0]:.3f} {rpy[1]:.3f} {rpy[2]:.3f}</pose><geometry><mesh>'
            f'<uri>model://ugv_arandano/meshes/plantas/{archivo}.dae</uri>'
            f'<scale>{escala:.3f} {escala:.3f} {escala:.3f}</scale></mesh></geometry></visual>\n')


def punto_en_copa(hojas, px, cara):
    """Punto sobre la superficie del follaje que mira hacia el lado 'cara' (+1 o -1 en y)."""
    for _ in range(40):
        x, z = px + random.uniform(-0.17, 0.17), random.uniform(0.37, 0.66)
        cerca = [h for h in hojas if abs(h[0] - x) < 0.05 and abs(h[2] - z) < 0.05]
        if len(cerca) < 4:
            continue
        y = max(h[1] * cara for h in cerca) * cara
        return [x, y + cara * 0.025, z]
    return None


def pieza(nombre, x, y, z, geom, color):
    mat = (f'<material><ambient>{color} 1</ambient><diffuse>{color} 1</diffuse></material>')
    return (f'<collision name="c{nombre}"><pose>{x:.3f} {y:.3f} {z:.3f} 0 0 0</pose><geometry>{geom}</geometry></collision>'
            f'<visual name="v{nombre}"><pose>{x:.3f} {y:.3f} {z:.3f} 0 0 0</pose><geometry>{geom}</geometry>{mat}</visual>\n')


def colision(nombre, x, y, z, geom):
    """Solo colision: aproxima el volumen de la planta para el LiDAR y la fisica."""
    return f'<collision name="c{nombre}"><pose>{x:.3f} {y:.3f} {z:.3f} 0 0 0</pose><geometry>{geom}</geometry></collision>\n'


def cil(r, h):
    return f'<cylinder><radius>{r:.3f}</radius><length>{h:.3f}</length></cylinder>'


def esfera(r):
    return f'<sphere><radius>{r:.3f}</radius></sphere>'


def modelo(nombre, cuerpo):
    return f'<model name="{nombre}"><static>true</static><link name="l">\n{cuerpo}</link></model>\n'


modelos = []
for i, fy in enumerate(FILAS_Y):
    cuerpo, x, k = '', 0.2, 0
    while x < LARGO:
        px, py = x + random.uniform(-0.06, 0.06), fy + random.uniform(-0.07, 0.07)
        cuerpo += pieza(f'm{k}', px, py, 0.13, cil(0.17, 0.26), '0.08 0.08 0.08')
        cuerpo += pieza(f's{k}', px, py, 0.262, cil(0.158, 0.006), '0.16 0.10 0.06')
        variante, giro, esc = random.randrange(6), random.uniform(-3.14, 3.14), random.uniform(0.92, 1.10)
        co, se = math.cos(giro), math.sin(giro)

        def al_mundo(q):
            return [px + esc * (co * q[0] - se * q[1]), py + esc * (se * q[0] + co * q[1]),
                    0.26 + esc * (q[2] - 0.26)]
        cuerpo += malla(f'a{k}', f'planta_{variante + 1}', [px, py, 0.26 * (1 - esc)], [0, 0, giro], esc)
        cuerpo += colision(f't{k}', px, py, 0.33, cil(0.02, 0.14))
        for j, (ex, ey, ez, r) in enumerate(PLANTAS[variante]['colision']):
            cuerpo += colision(f'h{k}_{j}', *al_mundo((ex, ey, ez)), esfera(r * esc))
        hojas = [al_mundo(h) for h in PLANTAS[variante]['hojas']]
        for cara in (-1, 1):
            enfermos = 1 if random.random() < 0.28 else 0
            puestos = []
            for j in range(enfermos + random.randint(0, 2)):
                q = punto_en_copa(hojas, px, cara)
                if q is None or any(math.dist(q, o) < 0.15 for o in puestos):
                    continue
                puestos.append(q)
                mal, v = j < enfermos, random.randint(1, 4)
                # el eje del brote apunta hacia fuera y arriba
                rpy = [-cara * random.uniform(0.5, 1.2), random.uniform(-0.5, 0.5), random.uniform(-0.4, 0.4)]
                cuerpo += malla(f'b{k}_{cara + 1}_{j}', f'{"racimo" if mal else "brote"}_{v}', q, rpy)
                if mal:
                    verdad.append({'id': len(verdad), 'x': q[0], 'y': q[1], 'z': q[2], 'hilera': i, 'cara': cara,
                                   'malla': v, 'rpy': [round(a, 3) for a in rpy]})
        x += random.uniform(0.50, 0.75)
        k += 1
    for j, px in enumerate([-0.15, LARGO * 0.37, LARGO * 0.71, LARGO + 0.15]):
        cuerpo += pieza(f'p{j}', px, fy, 0.55, cil(0.045, 1.1), '0.45 0.35 0.2')
    modelos.append(modelo(f'hilera_{i}', cuerpo))

# Referencias fijas del perimetro: rompen la simetria entre hileras
ref = ''
ref += pieza('tanque', 19.0, 3.0, 0.8, cil(0.7, 1.6), '0.1 0.2 0.5')
ref += pieza('caseta', -5.0, -2.5, 0.9, '<box><size>1.5 2.5 1.8</size></box>', '0.6 0.55 0.5')
ref += pieza('caja', 17.8, -4.5, 0.4, '<box><size>1.2 0.8 0.8</size></box>', '0.6 0.2 0.1')
for j in range(12):
    ref += pieza(f'cerco_n{j}', -4 + j * 2.1 + random.uniform(-0.4, 0.4), 5.8, 0.6, cil(0.07, 1.2), '0.4 0.3 0.2')
    ref += pieza(f'cerco_s{j}', -4 + j * 2.1 + random.uniform(-0.4, 0.4), -5.8, 0.6, cil(0.07, 1.2), '0.4 0.3 0.2')
modelos.append(modelo('referencias', ref))

mundo = f'''<?xml version="1.0"?>
<sdf version="1.6"><world name="arandanos">
<include><uri>model://sun</uri></include>
<physics type="ode"><max_step_size>0.002</max_step_size><real_time_update_rate>500</real_time_update_rate>
  <ode><solver><iters>80</iters></solver></ode></physics>
<scene><ambient>0.65 0.65 0.65 1</ambient><background>0.62 0.74 0.88 1</background><shadows>false</shadows></scene>
<model name="suelo"><static>true</static><link name="l">
  <collision name="c"><geometry><plane><normal>0 0 1</normal><size>80 80</size></plane></geometry>
    <surface><friction><ode><mu>0.9</mu><mu2>0.9</mu2></ode></friction></surface></collision>
  <visual name="v"><geometry><plane><normal>0 0 1</normal><size>80 80</size></plane></geometry>
    <material><ambient>0.62 0.50 0.32 1</ambient><diffuse>0.62 0.50 0.32 1</diffuse></material></visual>
</link></model>
{''.join(modelos)}</world></sdf>
'''
with open(args.salida, 'w') as h:
    h.write(mundo)
with open(os.path.splitext(args.salida)[0] + '.clorosis.json', 'w') as h:
    json.dump(verdad, h, indent=1)
print(f'{args.salida}: {len(verdad)} racimos con clorosis')
