# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Evaluador beams MULTI-ORIENTACION con F_eq — RFC-001 rev2 §3.2 y §4.1.

Version multi-orientacion de evaluator.py. NO modifica ese modulo.

Para cada orientacion en {+X,-X,+Y,-Y,+Z,-Z} (y opcionalmente esquina(1,1,1)):
  - Identifica la cara de impacto (nodos en el extremo del eje en esa direccion)
    y la cara OPUESTA (empotrada, 6 GDL).
  - Reparte F_eq en los nodos de la cara de impacto en la direccion de impacto.
  - Resuelve PyNite lineal.
  - Toma el desplazamiento nodal maximo (norma 3D).

Devuelve (peor_desp_mm, dict_por_orientacion).

El calculo de masa usa volumen_analitico_mm3 de evaluator.py (proxy monotono).

LIMITACION (RFC §3.3, declarada):
  FEM lineal-cuasi-estatico. F_eq es proxy para ORDENAR disenos,
  NO para predecir absorcion de impacto o g reales del CubeSat.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from Pynite import FEModel3D
from tpu_material import TPU
from impact_load import F_eq_desde_grosor_mm
from evaluator import volumen_analitico_mm3

_TOL = 1e-3   # mm, tolerancia para identificar caras

# Orientaciones RFC §3.2.
# (nombre, eje_idx [0=X,1=Y,2=Z], lado_impacto ['min'|'max'], dir_fuerza_unitario)
# lado_impacto='max' -> impacto llega por cara en extremo maximo -> fuerza apunta hacia -eje
# lado_impacto='min' -> impacto llega por cara en extremo minimo -> fuerza apunta hacia +eje
_ORIENTACIONES_BASE = [
    ('+X', 0, 'max', (-1.0,  0.0,  0.0)),
    ('-X', 0, 'min', ( 1.0,  0.0,  0.0)),
    ('+Y', 1, 'max', ( 0.0, -1.0,  0.0)),
    ('-Y', 1, 'min', ( 0.0,  1.0,  0.0)),
    ('+Z', 2, 'max', ( 0.0,  0.0, -1.0)),
    ('-Z', 2, 'min', ( 0.0,  0.0,  1.0)),
]


def _build_fem(g) -> tuple:
    """Construye el modelo FEModel3D con nodos y miembros.

    Devuelve (model, coords, sec_cache) donde coords es lista de [x,y,z].
    La llamada add_member usa una seccion representativa por radio medio.
    """
    nodos, vigas, rA, rB = g["nodos"], g["vigas"], g["radioA"], g["radioB"]
    if len(vigas) == 0:
        raise ValueError("grafo sin vigas")

    m = FEModel3D()
    m.add_material("TPU", TPU.E, TPU.G, TPU.nu, TPU.rho)

    for i, (x, y, z) in enumerate(nodos):
        m.add_node(f"N{i}", x, y, z)

    sec_cache = {}

    def nombre_seccion(r):
        key = max(int(round(r / 0.05)), 1)
        if key not in sec_cache:
            rr = key * 0.05
            A  = math.pi * rr * rr
            I  = math.pi * rr ** 4 / 4.0
            J  = math.pi * rr ** 4 / 2.0
            nm = f"S{key}"
            m.add_section(nm, A, I, I, J)
            sec_cache[key] = nm
        return sec_cache[key]

    for e, (ia, ib) in enumerate(vigas):
        r = 0.5 * (rA[e] + rB[e])
        m.add_member(f"M{e}", f"N{ia}", f"N{ib}", "TPU", nombre_seccion(r))

    return m, nodos, sec_cache


def desplazamiento_max_mo(
    g,
    F_eq_N: float,
    orientaciones: list[str] | None = None,
) -> tuple[float, dict]:
    """Frame-FEM multi-orientacion sobre lattice_graph.

    Args:
        g            : lattice_graph (dict con nodos/vigas/radioA/radioB).
        F_eq_N       : fuerza de impacto equivalente en N (RFC §3.1).
        orientaciones: lista de nombres, ej ['+Z','-Z']. None = todas 6.

    Returns:
        (peor_desp_mm, dict_por_orientacion)
          peor_desp_mm      : maximo desplazamiento entre todas las orientaciones.
          dict_por_orientacion: {nombre: {desp_max_mm, n_apoyo, n_carga, ok, error?}}.

    LIMITACION (RFC §3.3): proxy cuasi-estatico lineal.
    """
    nodos = g["nodos"]
    coords = [list(n) for n in nodos]

    if not coords:
        raise ValueError("El grafo no tiene nodos.")

    ori_activas = set(orientaciones) if orientaciones is not None else None

    resultados  = {}
    peor_desp   = 0.0
    ori_peor    = None

    for nombre, eje_idx, lado_impacto, dir_fuerza in _ORIENTACIONES_BASE:
        if ori_activas is not None and nombre not in ori_activas:
            continue

        try:
            vals = [c[eje_idx] for c in coords]
            vmin, vmax = min(vals), max(vals)

            if lado_impacto == 'max':
                impacto_ids = [i for i, v in enumerate(vals) if abs(v - vmax) <= _TOL]
                apoyo_ids   = [i for i, v in enumerate(vals) if abs(v - vmin) <= _TOL]
            else:
                impacto_ids = [i for i, v in enumerate(vals) if abs(v - vmin) <= _TOL]
                apoyo_ids   = [i for i, v in enumerate(vals) if abs(v - vmax) <= _TOL]

            if not impacto_ids or not apoyo_ids:
                raise ValueError(
                    f"No se hallaron nodos en cara de impacto ({len(impacto_ids)}) "
                    f"o cara de apoyo ({len(apoyo_ids)}) para {nombre}."
                )

            # Cada orientacion necesita un modelo fresco (PyNite es stateful)
            m, _, _ = _build_fem(g)

            # Empotrar cara de apoyo (6 GDL)
            for i in apoyo_ids:
                m.def_support(f"N{i}", True, True, True, True, True, True)

            # Carga distribuida en cara de impacto
            P = F_eq_N / len(impacto_ids)
            fx, fy, fz = (P * c for c in dir_fuerza)

            for i in impacto_ids:
                if abs(fx) > 0:
                    m.add_node_load(f"N{i}", "FX", fx)
                if abs(fy) > 0:
                    m.add_node_load(f"N{i}", "FY", fy)
                if abs(fz) > 0:
                    m.add_node_load(f"N{i}", "FZ", fz)

            m.analyze_linear(check_statics=False)

            combo = next(iter(next(iter(m.nodes.values())).DX.keys()))
            dmax = 0.0
            for n in m.nodes.values():
                d = (n.DX[combo] ** 2 + n.DY[combo] ** 2 + n.DZ[combo] ** 2) ** 0.5
                if d > dmax:
                    dmax = d

            resultados[nombre] = {
                'desp_max_mm': dmax,
                'n_apoyo':     len(apoyo_ids),
                'n_carga':     len(impacto_ids),
                'ok':          True,
            }
            if dmax > peor_desp:
                peor_desp = dmax
                ori_peor  = nombre

        except Exception as exc:
            resultados[nombre] = {
                'desp_max_mm': None,
                'ok':          False,
                'error':       str(exc),
            }

    return peor_desp, resultados, ori_peor


def evaluar_beams_mo(
    g,
    grosor_protector_mm: float,
    orientaciones: list[str] | None = None,
) -> tuple[float, float, dict]:
    """Evalua masa y rigidez multi-orientacion de una lattice beams.

    Args:
        g                   : lattice_graph.
        grosor_protector_mm : grosor del protector (calcula F_eq via RFC §3.1).
        orientaciones       : orientaciones a evaluar (None = 6 ortogonales).

    Returns:
        (masa_g, peor_desp_mm, detalle)
    """
    F_eq_N = F_eq_desde_grosor_mm(grosor_protector_mm)
    vol    = volumen_analitico_mm3(g)
    masa_g = vol * TPU.densidad_g_mm3

    peor_desp, resultados, ori_peor = desplazamiento_max_mo(g, F_eq_N, orientaciones)

    detalle = {
        'masa_g':             masa_g,
        'volumen_mm3':        vol,
        'F_eq_N':             F_eq_N,
        'grosor_mm':          grosor_protector_mm,
        'desp_peor_mm':       peor_desp,
        'orientacion_peor':   ori_peor,
        'por_orientacion':    resultados,
        'n_nodos':            len(g['nodos']),
        'n_vigas':            len(g['vigas']),
        'limitacion': (
            "F_eq es proxy cuasi-estatico para ORDENAR disenos. "
            "No predice g reales del impacto. Ver RFC-001 §3.3."
        ),
    }
    return masa_g, peor_desp, detalle


# ---------------------------------------------------------------------------
# CLI: smoke test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import json
    import sys
    import time

    if len(sys.argv) < 3:
        print("Uso: python evaluator_beams_mo.py <lattice_graph.json> <grosor_mm>")
        sys.exit(1)

    graph_path = sys.argv[1]
    grosor_mm  = float(sys.argv[2])

    with open(graph_path, "r", encoding="utf-8") as f:
        g = json.load(f)

    print(f"=== Evaluador Beams Multi-Orientacion — RFC-001 rev2 ===")
    print(f"  Grafo  : {graph_path}")
    print(f"  Grosor : {grosor_mm} mm")

    t0 = time.time()
    masa_g, peor_desp, det = evaluar_beams_mo(g, grosor_mm)
    dt = time.time() - t0

    print(f"\n  n_nodos  = {det['n_nodos']}")
    print(f"  n_vigas  = {det['n_vigas']}")
    print(f"  volumen  = {det['volumen_mm3']:.2f} mm^3")
    print(f"  masa     = {masa_g:.4f} g")
    print(f"  F_eq     = {det['F_eq_N']:.1f} N")
    print(f"\n  Desplazamientos por orientacion:")
    print(f"  {'Ori':<6} {'desp (mm)':>12} {'n_apoyo':>8} {'n_carga':>8} {'ok':>5}")
    print("  " + "-" * 42)
    for ori, r in sorted(det['por_orientacion'].items()):
        if r['ok']:
            print(f"  {ori:<6} {r['desp_max_mm']:>12.6f} {r['n_apoyo']:>8} "
                  f"{r['n_carga']:>8} {'OK':>5}")
        else:
            print(f"  {ori:<6} {'ERROR':>12} {'--':>8} {'--':>8} {'FAIL':>5}")
            print(f"    -> {r['error']}")
    print(f"\n  PEOR CASO: {det['orientacion_peor']}, desp={peor_desp:.6f} mm")
    print(f"  Tiempo total: {dt:.2f} s")
    print(f"\n  LIMITACION: {det['limitacion']}")
