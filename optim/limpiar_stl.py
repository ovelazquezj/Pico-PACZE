# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Quita las islas diminutas de un STL binario antes de imprimirlo.

El gyroide deja burbujas cerradas de un voxel dentro del material y algun
cubito suelto en las esquinas del recorte contra la caja. Se conservan solo las
componentes conexas (por vertices compartidos) cuyo |volumen| es al menos el 1 %
de la mayor: en una carcasa, la piel exterior y la piel de la cavidad.

Uso: python optim/limpiar_stl.py entrada.stl salida.stl
"""
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

_DT = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])


def _componentes(tri):
    """Etiqueta de componente por triangulo y volumen con signo por componente."""
    uv, idx = np.unique(tri["v"].reshape(-1, 3), axis=0, return_inverse=True)
    idx = idx.reshape(-1, 3)
    n = len(uv)
    r = np.concatenate([idx[:, 0], idx[:, 1]])
    c = np.concatenate([idx[:, 1], idx[:, 2]])
    k, lab = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(n, n)),
                                  directed=False)
    tl = lab[idx[:, 0]]
    p0, p1, p2 = (uv[idx[:, i]].astype(np.float64) for i in range(3))
    vol = np.bincount(tl, np.einsum("ij,ij->i", p0, np.cross(p1, p2)) / 6, minlength=k)
    return tl, vol


def limpiar(entrada, salida, frac=0.01):
    b = open(entrada, "rb").read()
    tri = np.frombuffer(b, dtype=_DT, count=int.from_bytes(b[80:84], "little"), offset=84)
    tl, vol = _componentes(tri)
    keep = np.abs(vol) >= frac * np.abs(vol).max()
    limpio = tri[keep[tl]]
    with open(salida, "wb") as f:
        f.write(b[:80])
        f.write(np.uint32(len(limpio)).tobytes())
        f.write(limpio.tobytes())
    # comprobacion: el archivo escrito tiene las componentes y el volumen esperados
    _, vol2 = _componentes(limpio)
    assert len(vol2) == keep.sum()
    assert abs(vol2.sum() - vol[keep].sum()) < 1e-6 * abs(vol[keep].sum())
    return len(vol), len(vol2), vol.sum(), vol2.sum(), len(tri), len(limpio)


if __name__ == "__main__":
    k1, k2, v1, v2, t1, t2 = limpiar(sys.argv[1], sys.argv[2])
    print(f"componentes {k1} -> {k2}; volumen {v1:.0f} -> {v2:.0f} mm3; "
          f"triangulos {t1} -> {t2}")
