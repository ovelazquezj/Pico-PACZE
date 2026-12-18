# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Evaluador (Nivel 1, proxy barato) — RFC-001 §5.

Para cada individuo:
  - f1 (material): VOLUMEN ANALITICO de la lattice (suma de frustums) x densidad TPU.
    [Decision de ingenieria: el volumen PicoGK exacto costaba ~27 s/individuo a voxel
     0.13 -> inviable. El volumen analitico es monotono con el real -> valido para
     RANKEAR. El volumen exacto PicoGK se recalcula para los FINALISTAS (finalize.py).]
  - f2 (rigidez inversa): DESPLAZAMIENTO nodal maximo de un frame-FEM lineal-estatico
    (PyNite). Base inferior EMPOTRADA + carga vertical unitaria en la cara superior.

LIMITACION CRITICA (RFC §5, declarada): el FEM es lineal-elastico y cuasi-estatico.
NO modela el colapso real (no-lineal, dinamico). Sirve para ORDENAR diseños por
rigidez relativa, NO para predecir absorcion de impacto absoluta.
"""
import os
import sys
import json
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from Pynite import FEModel3D                      # noqa: E402
from tpu_material import TPU                       # noqa: E402

_TOL = 1e-3   # mm, tolerancia para identificar caras


def cargar_grafo(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def volumen_analitico_mm3(g) -> float:
    """Suma de volumenes de frustum conico por viga: V = (pi*L/3)(rA^2 + rA*rB + rB^2).
    Sobreestima donde las vigas se solapan en los nodos; es un PROXY monotono para ranking."""
    nodos, vigas, rA, rB = g["nodos"], g["vigas"], g["radioA"], g["radioB"]
    V = 0.0
    for e, (ia, ib) in enumerate(vigas):
        a, b = nodos[ia], nodos[ib]
        L = math.dist(a, b)
        ra, rb = rA[e], rB[e]
        V += (math.pi * L / 3.0) * (ra * ra + ra * rb + rb * rb)
    return V


def desplazamiento_max_mm(g, carga_total_N: float = 1.0):
    """Frame-FEM lineal: base (z min) empotrada, carga -FZ repartida en top (z max).
    Devuelve (desplazamiento_max_mm, n_base, n_top, n_nodos, n_vigas)."""
    nodos, vigas, rA, rB = g["nodos"], g["vigas"], g["radioA"], g["radioB"]
    if len(vigas) == 0:
        raise ValueError("grafo sin vigas")

    m = FEModel3D()
    m.add_material("TPU", TPU.E, TPU.G, TPU.nu, TPU.rho)

    for i, (x, y, z) in enumerate(nodos):
        m.add_node(f"N{i}", x, y, z)

    # Secciones circulares por radio, "binned" a 0.05 mm para reutilizar (acelera).
    sec_cache = {}

    def nombre_seccion(r):
        key = max(int(round(r / 0.05)), 1)
        if key not in sec_cache:
            rr = key * 0.05
            A = math.pi * rr * rr
            I = math.pi * rr ** 4 / 4.0      # Iy = Iz para seccion circular
            J = math.pi * rr ** 4 / 2.0
            nm = f"S{key}"
            m.add_section(nm, A, I, I, J)
            sec_cache[key] = nm
        return sec_cache[key]

    for e, (ia, ib) in enumerate(vigas):
        r = 0.5 * (rA[e] + rB[e])            # radio representativo (seccion prismatica)
        m.add_member(f"M{e}", f"N{ia}", f"N{ib}", "TPU", nombre_seccion(r))

    zs = [n[2] for n in nodos]
    zmin, zmax = min(zs), max(zs)
    base = [i for i, n in enumerate(nodos) if abs(n[2] - zmin) <= _TOL]
    top = [i for i, n in enumerate(nodos) if abs(n[2] - zmax) <= _TOL]
    if not base or not top:
        raise ValueError("no se hallaron nodos de base o de carga")

    for i in base:                            # base inferior EMPOTRADA (6 GDL)
        m.def_support(f"N{i}", True, True, True, True, True, True)

    P = carga_total_N / len(top)              # carga vertical unitaria repartida
    for i in top:
        m.add_node_load(f"N{i}", "FZ", -P)

    m.analyze_linear(check_statics=False)

    nodo0 = next(iter(m.nodes.values()))
    combo = next(iter(nodo0.DX.keys()))       # combo por defecto creado por el solver
    dmax = 0.0
    for n in m.nodes.values():
        d = (n.DX[combo] ** 2 + n.DY[combo] ** 2 + n.DZ[combo] ** 2) ** 0.5
        if d > dmax:
            dmax = d
    return dmax, len(base), len(top), len(nodos), len(vigas)


def evaluar(g):
    """Devuelve (masa_g, desplazamiento_mm)."""
    vol = volumen_analitico_mm3(g)
    masa_g = vol * TPU.densidad_g_mm3
    dmax, *_ = desplazamiento_max_mm(g)
    return masa_g, dmax


if __name__ == "__main__":
    import time
    ruta = sys.argv[1]
    g = cargar_grafo(ruta)
    t0 = time.time()
    vol = volumen_analitico_mm3(g)
    dmax, nb, nt, nn, nv = desplazamiento_max_mm(g)
    dt = time.time() - t0
    print(f"nodos={nn} vigas={nv} base={nb} top={nt}")
    print(f"volumen_analitico_mm3={vol:.1f}  masa_g={vol * TPU.densidad_g_mm3:.3f}")
    print(f"desplazamiento_max_mm={dmax:.6g}")
    print(f"tiempo_FEM={dt:.2f}s")
    print(f"material: {TPU.fuente}")
