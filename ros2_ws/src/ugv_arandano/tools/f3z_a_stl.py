#!/usr/bin/env python3
"""Extrae las mallas de renderizado de TESISENSAMBLE.f3z a STL (solo lectura del CAD).

Uso: python3 f3z_a_stl.py TESISENSAMBLE.f3z carpeta_salida
Formato deducido por ingenieria inversa: cada cara es [nv x (pos3, normal3, uv2)] + indices.
"""
import io, os, struct, subprocess, sys, zipfile
import numpy as np

# Centro del robot en coordenadas CAD (cm): punto medio entre ejes y entre ruedas
ORIGEN = np.array([17.5, 12.75, 8.0])


def leer(zf, ruta, info):
    if info.compress_type != 93:                      # 93 = zstd
        return zf.read(info)
    with open(ruta, 'rb') if isinstance(ruta, str) else io.BytesIO(ruta) as h:
        h.seek(info.header_offset)
        n, e = struct.unpack('<HH', h.read(30)[26:30])
        h.seek(n + e, 1)
        crudo = h.read(info.compress_size)
    return subprocess.run(['zstd', '-dc'], input=crudo, capture_output=True, check=True).stdout


def caras(m):
    f = np.frombuffer(m[:len(m) // 4 * 4], '<f4')
    n = len(f)
    with np.errstate(all='ignore'):
        nn = sum(f[k:n - 5 + k].astype(float) ** 2 for k in (3, 4, 5))
        pos = np.abs(np.stack([f[k:n - 5 + k] for k in (0, 1, 2)]))
        ok = (np.abs(nn - 1) < 2e-3) & np.all(pos < 300, 0)
    res, s = [], 0
    while s < n - 8:
        mejor, nv = None, 1
        while ok[s]:
            if nv >= 3:
                io_ = (s + 8 * nv) * 4
                for dt, w in (('<u4', 4), ('<u2', 2)):
                    if len(m) - io_ < 3 * w:
                        continue
                    h = np.frombuffer(m, dt, 3, io_)
                    if h.max() >= nv or len(set(h.tolist())) < 3:
                        continue
                    idx = np.frombuffer(m, dt, min((len(m) - io_) // w, nv * 7 + 12), io_)
                    malos = np.flatnonzero(idx >= nv)
                    k = int(malos[0]) if len(malos) else len(idx)
                    k -= k % 3
                    while k >= 3:
                        j = idx[:k]
                        t = j.reshape(-1, 3)
                        if (j.max() == nv - 1 and len(np.unique(j)) == nv and
                                np.mean((t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2])) > .95):
                            break
                        k -= 3
                    if k >= 3 and k >= 1.5 * (nv - 2):
                        mejor = (nv, k, dt, io_ + k * w)
                        break
                if mejor:
                    break
            t_ = s + 8 * nv
            if t_ >= len(ok) or not ok[t_]:
                break
            nv += 1
        if mejor:
            nv, k, dt, fin = mejor
            v = f[s:s + 8 * nv].reshape(-1, 8)[:, :3]
            idx = np.frombuffer(m, dt, k, (s + 8 * nv) * 4).reshape(-1, 3)
            res.append(v[idx].astype(float))
            s = (fin + 3) // 4
        else:
            s += 1
    return res


def guardar_stl(ruta, tri):
    nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nrm /= np.linalg.norm(nrm, axis=1)[:, None] + 1e-12
    d = np.zeros(len(tri), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
    d['n'], d['v'] = nrm, tri
    with open(ruta, 'wb') as h:
        h.write(b'\0' * 80 + struct.pack('<I', len(tri)) + d.tobytes())
    p = tri.reshape(-1, 3)
    print(f'{os.path.basename(ruta)}: {len(tri)} triangulos, '
          f'min {p.min(0).round(4)}, max {p.max(0).round(4)} m')


def main(f3z, salida):
    os.makedirs(salida, exist_ok=True)
    with zipfile.ZipFile(f3z) as ens:
        for nombre in ens.namelist():
            if not nombre.endswith('.f3d'):
                continue
            datos = ens.read(nombre)
            with zipfile.ZipFile(io.BytesIO(datos)) as z:
                mallas = [i for i in z.infolist() if i.filename.endswith('Fusion_mesh_000')]
                if not mallas:
                    continue                          # el ensamblaje no tiene solidos
                cs = caras(leer(z, datos, mallas[0]))
            tri = np.concatenate(cs)
            if np.ptp(tri.reshape(-1, 3), axis=0).max() < 15:      # rueda (cm)
                guardar_stl(os.path.join(salida, 'rueda.stl'), tri * 0.01)
                continue
            # carroceria: descarta rellenos de bocetos (z = 0) y separa por color
            cs = [c for c in cs if c[..., 2].max() > 0.01]
            negro = [c for c in cs if c[..., 2].min() >= 22.2 or c[..., 2].max() <= 11.2
                     or c[..., 0].max() <= 3.5]
            ids = {id(c) for c in negro}
            gris = [c for c in cs if id(c) not in ids]
            for archivo, grupo in (('carroceria_gris.stl', gris), ('carroceria_negra.stl', negro)):
                guardar_stl(os.path.join(salida, archivo), (np.concatenate(grupo) - ORIGEN) * 0.01)


if __name__ == '__main__':
    main(*sys.argv[1:3])
