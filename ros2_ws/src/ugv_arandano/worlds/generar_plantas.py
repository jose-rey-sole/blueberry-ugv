#!/usr/bin/env python3
"""Crea los modelos 3D de arbustos de arandano (macas, hojas con nervaduras, frutos) y los
brotes sanos y con clorosis. Salida: meshes/plantas/*.dae, texturas y plantas.json."""
import json, math, os, random, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'meshes', 'plantas')
BASE = 0.26                                    # tope de la maceta [m]

# nombre: (color de la lamina, color de las nervaduras)
HOJAS = {'hoja_oscura': ((52, 92, 56), (92, 128, 78)), 'hoja_media': ((70, 116, 52), (118, 150, 80)),
         'hoja_glauca': ((82, 112, 82), (128, 150, 112)), 'hoja_nueva': ((112, 150, 56), (150, 175, 88)),
         # clorosis ferrica: lamina amarilla entre nervaduras que siguen verdes
         'clorosis_fuerte': ((222, 214, 96), (128, 150, 56)), 'clorosis_media': ((188, 196, 70), (92, 128, 50))}
LISOS = {'madera': (0.34, 0.20, 0.13), 'ramita': (0.46, 0.24, 0.17), 'fruto_maduro': (0.17, 0.20, 0.42),
         'fruto_azul': (0.30, 0.36, 0.60), 'fruto_verde': (0.50, 0.62, 0.30), 'fruto_pinton': (0.55, 0.20, 0.36)}


def textura(nombre, lamina, nervio, g):
    n = 256
    ruido = np.array(Image.fromarray((g.random((32, 32)) * 255).astype(np.uint8)).resize((n, n), Image.BICUBIC)) / 255
    grano = g.random((n, n))
    base = np.array(lamina, float)[None, None] * (0.86 + 0.22 * ruido[..., None] + 0.08 * grano[..., None])
    im = Image.fromarray(base.clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.line([(n / 2, 0), (n / 2, n)], fill=nervio, width=7)
    for k in range(1, 7):
        y = n - k * n / 7.5
        for s in (-1, 1):
            d.line([(n / 2, y), (n / 2 + s * n * 0.22, y - n * 0.07), (n / 2 + s * n * 0.44, y - n * 0.17)],
                   fill=nervio, width=3)
    im.filter(ImageFilter.GaussianBlur(0.8)).save(os.path.join(DIR, nombre + '.png'))


def unit(v):
    return v / (np.linalg.norm(v) + 1e-12)


class Malla:
    def __init__(self):
        self.tris = {}                         # material -> [(puntos 3x3, uv 3x2)]

    def tri(self, mat, p, uv=((0, 0), (0, 0), (0, 0))):
        self.tris.setdefault(mat, []).append((np.array(p), np.array(uv, float)))

    def hoja(self, mat, origen, eje, normal, largo):
        eje = unit(eje); lado = unit(np.cross(normal, eje)); arriba = np.cross(eje, lado)
        ancho = largo * 0.56

        def p(t, s, w):                        # t a lo largo, s lado, w ancho relativo
            q = origen + eje * largo * t + lado * s * ancho * w / 2
            q = q + arriba * (0.16 * ancho * abs(s) * w - 0.10 * largo * t * t)   # plegada y curvada
            return q, (0.5 + 0.5 * s * w, t)
        b, m1, m2, a = p(0, 0, 0), p(0.35, 0, 0), p(0.70, 0, 0), p(1, 0, 0)
        caras = []
        for s in (-1, 1):
            e1, e2 = p(0.30, s, 0.95), p(0.66, s, 0.82)
            c = [(b, e1, m1), (e1, e2, m1), (m1, e2, m2), (e2, a, m2)]
            caras += c if s < 0 else [(x, z, y) for x, y, z in c]
        for c in caras:
            for orden in (c, (c[0], c[2], c[1])):                      # visible por ambas caras
                self.tri(mat, [v[0] for v in orden], [v[1] for v in orden])

    def rama(self, mat, puntos, r0, r1, lados=5):
        anillos = []
        for i, q in enumerate(puntos):
            d = unit(puntos[min(i + 1, len(puntos) - 1)] - puntos[max(i - 1, 0)])
            u = unit(np.cross(d, [0.3, 0.7, 0.1])); v = np.cross(d, u)
            r = r0 + (r1 - r0) * i / (len(puntos) - 1)
            anillos.append([q + r * (math.cos(t) * u + math.sin(t) * v)
                            for t in np.linspace(0, 2 * math.pi, lados, endpoint=False)])
        for a, b in zip(anillos, anillos[1:]):
            for i in range(lados):
                j = (i + 1) % lados
                self.tri(mat, [a[i], a[j], b[j]]); self.tri(mat, [a[i], b[j], b[i]])

    def fruto(self, mat, c, r):
        v = [c + r * np.array(d, float) for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
        for i, j, k in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)):
            m = [unit((v[a] + v[b]) / 2 - c) * r + c for a, b in ((i, j), (j, k), (k, i))]
            for t in ((v[i], m[0], m[2]), (m[0], v[j], m[1]), (m[2], m[1], v[k]), (m[0], m[1], m[2])):
                self.tri(mat, t)

    def puntos(self):
        return np.concatenate([np.stack([t[0] for t in l]) for l in self.tris.values()])

    def guardar_stl(self, ruta):
        t = self.puntos()
        d = np.zeros(len(t), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
        d['v'] = t
        with open(ruta, 'wb') as h:
            h.write(b'\0' * 80 + struct.pack('<I', len(t)) + d.tobytes())

    def guardar_dae(self, ruta):
        imgs, efectos, mats, geos, nodos = [], [], [], [], []
        for m, l in self.tris.items():
            if m in HOJAS:
                imgs.append(f'<image id="img_{m}"><init_from>{m}.png</init_from></image>')
                dif = f'<texture texture="s_{m}" texcoord="UV"/>'
                params = (f'<newparam sid="f_{m}"><surface type="2D"><init_from>img_{m}</init_from></surface></newparam>'
                          f'<newparam sid="s_{m}"><sampler2D><source>f_{m}</source></sampler2D></newparam>')
                amb, emi = '0.75 0.75 0.75 1', '0.07 0.08 0.05 1'
            else:
                c = LISOS[m]
                dif, params = f'<color>{c[0]} {c[1]} {c[2]} 1</color>', ''
                amb = f'{c[0]} {c[1]} {c[2]} 1'; emi = '0.02 0.02 0.02 1'
            efectos.append(f'<effect id="fx_{m}"><profile_COMMON>{params}<technique sid="c"><lambert>'
                           f'<emission><color>{emi}</color></emission><ambient><color>{amb}</color></ambient>'
                           f'<diffuse>{dif}</diffuse></lambert></technique></profile_COMMON></effect>')
            mats.append(f'<material id="mat_{m}" name="{m}"><instance_effect url="#fx_{m}"/></material>')
            p = np.stack([t[0] for t in l]); uv = np.stack([t[1] for t in l])
            nn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); nn /= np.linalg.norm(nn, axis=1)[:, None] + 1e-12
            nv, nt = len(l) * 3, len(l)

            def fuente(sid, datos, ejes, g=m):
                n = len(datos)
                return (f'<source id="{g}_{sid}"><float_array id="{g}_{sid}_a" count="{datos.size}">'
                        + ' '.join(f'{x:.4f}' for x in datos.ravel()) +
                        f'</float_array><technique_common><accessor source="#{g}_{sid}_a" count="{n}" stride="{len(ejes)}">'
                        + ''.join(f'<param name="{e}" type="float"/>' for e in ejes) +
                        '</accessor></technique_common></source>')
            idx = ' '.join(f'{i} {i // 3} {i}' for i in range(nv))
            geos.append(f'<geometry id="g_{m}"><mesh>{fuente("p", p.reshape(-1, 3), "XYZ")}{fuente("n", nn, "XYZ")}'
                        f'{fuente("uv", uv.reshape(-1, 2), "ST")}<vertices id="{m}_v"><input semantic="POSITION" source="#{m}_p"/></vertices>'
                        f'<triangles material="{m}" count="{nt}"><input semantic="VERTEX" source="#{m}_v" offset="0"/>'
                        f'<input semantic="NORMAL" source="#{m}_n" offset="1"/><input semantic="TEXCOORD" source="#{m}_uv" offset="2" set="0"/>'
                        f'<p>{idx}</p></triangles></mesh></geometry>')
            nodos.append(f'<node id="n_{m}"><instance_geometry url="#g_{m}"><bind_material><technique_common>'
                         f'<instance_material symbol="{m}" target="#mat_{m}"><bind_vertex_input semantic="UV" input_semantic="TEXCOORD" input_set="0"/>'
                         f'</instance_material></technique_common></bind_material></instance_geometry></node>')
        with open(ruta, 'w') as h:
            h.write('<?xml version="1.0" encoding="utf-8"?>\n<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">'
                    '<asset><unit meter="1" name="meter"/><up_axis>Z_UP</up_axis></asset>'
                    f'<library_images>{"".join(imgs)}</library_images><library_effects>{"".join(efectos)}</library_effects>'
                    f'<library_materials>{"".join(mats)}</library_materials><library_geometries>{"".join(geos)}</library_geometries>'
                    f'<library_visual_scenes><visual_scene id="e">{"".join(nodos)}</visual_scene></library_visual_scenes>'
                    '<scene><instance_visual_scene url="#e"/></scene></COLLADA>\n')


def al_azar(g):
    return unit(g.normal(size=3))


def hojas_en(m, g, tallo, cuantas, materiales, pesos, largo, centros, desde=0.0):
    """Hojas alternas a lo largo de un tallo (polilinea)."""
    tramos = np.linalg.norm(np.diff(tallo, axis=0), axis=1); ac = np.r_[0, np.cumsum(tramos)]
    for k in range(cuantas):
        s = ac[-1] * (desde + (1 - desde) * (k + g.random()) / cuantas)
        q = np.array([np.interp(s, ac, tallo[:, i]) for i in range(3)])
        i = min(np.searchsorted(ac, s, 'right') - 1, len(tallo) - 2)
        d = unit(tallo[i + 1] - tallo[i])
        lateral = unit(np.cross(d, al_azar(g)))
        eje = unit(lateral + 0.55 * d + np.array([0, 0, g.uniform(-0.35, 0.25)]))
        normal = unit(np.array([0, 0, 1.0]) + 0.8 * al_azar(g))
        L = g.uniform(*largo)
        m.hoja(g.choice(materiales, p=pesos), q + lateral * 0.006, eje, normal, L)
        centros.append(q + lateral * 0.006 + eje * L / 2)


def arbusto(semilla):
    g = np.random.default_rng(semilla)
    m, centros = Malla(), []
    verdes, pesos = ['hoja_oscura', 'hoja_media', 'hoja_glauca', 'hoja_nueva'], [0.38, 0.34, 0.22, 0.06]
    n_canas = int(g.integers(6, 9))
    for c in range(n_canas):
        ang = 2 * math.pi * (c + g.uniform(-0.3, 0.3)) / n_canas
        radial = np.array([math.cos(ang), math.sin(ang), 0])
        alcance, alto = g.uniform(0.07, 0.21), g.uniform(0.24, 0.52)
        cana = np.array([radial * (0.02 + alcance * t ** 1.4) + [0, 0, BASE - 0.01 + alto * t ** 0.85]
                         + (g.normal(0, 0.008, 3) if t > 0 else 0) for t in np.linspace(0, 1, 6)])
        m.rama('madera', cana, 0.0075, 0.0022)
        hojas_en(m, g, cana, 22, verdes, pesos, (0.032, 0.052), centros, desde=0.3)
        for _ in range(int(g.integers(4, 7))):
            t = g.uniform(0.25, 0.95); i = min(int(t * 5), 4)
            q = cana[i] + (cana[i + 1] - cana[i]) * (t * 5 - i)
            d = unit(radial * g.uniform(-0.2, 0.9) + al_azar(g) * 0.9 + [0, 0, g.uniform(0.1, 0.8)])
            lg = g.uniform(0.07, 0.15)
            ramita = np.array([q + d * lg * s + [0, 0, 0.025 * s * s] for s in np.linspace(0, 1, 4)])
            m.rama('ramita', ramita, 0.0028, 0.0010, 4)
            hojas_en(m, g, ramita, int(g.integers(13, 20)), verdes, pesos, (0.030, 0.050), centros, desde=0.1)
            if g.random() < 0.30:                                   # racimo de frutos colgando
                punta = ramita[g.integers(2, 4)] - [0, 0, 0.012]
                for _ in range(int(g.integers(5, 11))):
                    color = g.choice(['fruto_maduro', 'fruto_azul', 'fruto_verde', 'fruto_pinton'], p=[.45, .3, .17, .08])
                    m.fruto(color, punta + g.normal(0, 0.012, 3) * [1, 1, 0.8], g.uniform(0.0058, 0.0085))
    return m, np.array(centros)


def brote(semilla, materiales, pesos):
    """Brote terminal de unas 14 hojas centrado en el origen, con eje +z."""
    g = np.random.default_rng(semilla)
    m = Malla()
    tallo = np.array([[0, 0, -0.05], [0.004, 0, -0.01], [0, 0.004, 0.025], [0, 0, 0.05]])
    m.rama('ramita', tallo, 0.0024, 0.001, 4)
    hojas_en(m, g, tallo, 15, materiales, pesos, (0.032, 0.050), [], desde=0.15)
    return m


def main():
    os.makedirs(DIR, exist_ok=True)
    g = np.random.default_rng(1)
    for nombre, (a, b) in HOJAS.items():
        textura(nombre, a, b, g)
    datos = []
    for n in range(1, 7):
        m, c = arbusto(100 + n)
        m.guardar_dae(os.path.join(DIR, f'planta_{n}.dae'))
        # esferas de colision (lo que ve el LiDAR): centros repartidos dentro de la copa
        sel = [int(np.argmax(c[:, 2]))]
        for _ in range(6):
            sel.append(int(np.argmax(np.min([np.linalg.norm(c - c[i], axis=1) for i in sel], axis=0))))
        esferas = []
        for i in sel:
            vec = c[np.linalg.norm(c - c[i], axis=1) < 0.11]
            esferas.append([*np.round(vec.mean(0), 3).tolist(), 0.07])
        datos.append({'hojas': np.round(c, 3).tolist(), 'colision': esferas})
        print(f'planta_{n}: {len(c)} hojas, radio {np.percentile(np.hypot(c[:, 0], c[:, 1]), 99):.2f} m, '
              f'alto {c[:, 2].max():.2f} m')
    for n in range(1, 5):
        m = brote(200 + n, ['clorosis_fuerte', 'clorosis_media'], [0.75, 0.25] if n % 2 else [0.3, 0.7])
        m.guardar_dae(os.path.join(DIR, f'racimo_{n}.dae'))
        m.guardar_stl(os.path.join(DIR, f'racimo_{n}.stl'))
        brote(300 + n, ['hoja_nueva', 'hoja_media'], [0.8, 0.2] if n % 2 else [0.3, 0.7]).guardar_dae(
            os.path.join(DIR, f'brote_{n}.dae'))
    json.dump(datos, open(os.path.join(DIR, 'plantas.json'), 'w'))


if __name__ == '__main__':
    main()
