# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Evaluador de la ruta gyroide (tpms_gyroid) con SfePy — RFC-001 rev2 §4.

Lee un geometry_report.json (generado por el generador unificado SRS-2 ruta B)
y evalua masa + desplazamiento maximo bajo carga de impacto en multiples
orientaciones (RFC §3.2). Devuelve el PEOR caso (max desplazamiento).

UNIDADES: longitudes mm, fuerzas N, modulos MPa -> desplazamientos mm.

CONTRATO DEL ARCHIVO volume_grid (firmas_verificadas.md ADDENDA §D):
  {
    "id": str,
    "tipo": "tpms_gyroid",
    "origin": [x, y, z],    # mm
    "spacing": float,        # mm (lado del voxel)
    "dims": [nx, ny, nz],    # numero de celdas en cada dimension
    "occupied": [[i,j,k], ...] # indices de celdas ocupadas
  }

CONTRATO DEL ARCHIVO geometry_report:
  {
    "id": str,
    "TipoGeometria": "tpms_gyroid",
    "ok": bool,
    "volumen_mm3": float,
    "ruta_volume_grid": str,
    "n_celdas_volumen": int,
    ...
  }

ORIENTACIONES evaluadas (RFC §3.2):
  Seis caras ortogonales del bounding box:
    +X (impacto cara x_max, apoyo cara x_min)
    -X (impacto cara x_min, apoyo cara x_max)
    +Y / -Y
    +Z / -Z

Para cada orientacion, la cara de impacto recibe F_eq y la cara opuesta
se empotra. Se toma el maximo desplazamiento entre todas las orientaciones.

LIMITACION (RFC §3.3, declarada):
  F_eq es un proxy cuasi-estatico para ORDENAR disenos, no para predecir
  la desaceleracion absoluta del CubeSat. Ver impact_load.py.
"""
import os
import sys
import json
import time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tpu_material import TPU
from fea_sfepy import resolver_hex
from impact_load import F_eq_desde_grosor_mm


# ---------------------------------------------------------------------------
# 1. Construccion de la malla hexaedrica desde volume_grid
# ---------------------------------------------------------------------------

def cargar_volume_grid(path: str) -> tuple[np.ndarray, np.ndarray]:
    """Lee un volume_grid.json y construye una malla hexaedrica.

    Cada celda ocupada [i, j, k] genera un hexaedro con 8 esquinas en:
      origin + ([i, i+1], [j, j+1], [k, k+1]) * spacing  (mm).

    Los nodos compartidos entre celdas vecinas son DEDUPLICADOS mediante
    un diccionario clave-por-esquina (i, j, k), garantizando conformidad
    de la malla (nodos compartidos exactamente, sin duplicados).

    Args:
        path: ruta al archivo volume_grid_*.json.

    Returns:
        (points, hexas)
          points: (N, 3) float64 — coordenadas de nodos en mm.
          hexas : (M, 8) int32  — indices de nodos por hexaedro (orden VTK).
    """
    with open(path, 'r', encoding='utf-8') as f:
        vg = json.load(f)

    origin  = np.array(vg['origin'],  dtype=np.float64)  # mm
    spacing = float(vg['spacing'])                         # mm
    occupied = vg['occupied']

    node_map: dict[tuple, int] = {}
    points_list: list[list[float]] = []
    hexas_list:  list[list[int]]   = []

    def _node(ii, jj, kk) -> int:
        key = (ii, jj, kk)
        if key not in node_map:
            node_map[key] = len(points_list)
            x = origin[0] + ii * spacing
            y = origin[1] + jj * spacing
            z = origin[2] + kk * spacing
            points_list.append([x, y, z])
        return node_map[key]

    for (i, j, k) in occupied:
        # 8 esquinas del hexaedro — orden VTK (cara inferior CW luego cara superior CW)
        n000 = _node(i,   j,   k  )
        n100 = _node(i+1, j,   k  )
        n110 = _node(i+1, j+1, k  )
        n010 = _node(i,   j+1, k  )
        n001 = _node(i,   j,   k+1)
        n101 = _node(i+1, j,   k+1)
        n111 = _node(i+1, j+1, k+1)
        n011 = _node(i,   j+1, k+1)
        hexas_list.append([n000, n100, n110, n010, n001, n101, n111, n011])

    points = np.array(points_list, dtype=np.float64)
    hexas  = np.array(hexas_list,  dtype=np.int32)
    return points, hexas


# ---------------------------------------------------------------------------
# 1b. Filtro de validez (mecanismo / malla no conexa por caras)
# ---------------------------------------------------------------------------
# Cuando el volume_grid queda unido solo por aristas/vertices, la matriz de
# rigidez es casi singular y SfePy (ScipyDirect) devuelve 1e12-1e13 mm sin
# fallar. Esos individuos se marcan como NO validos (ver NOTA_resultados.md en
# optim/resultados_gyroide_1U/). El unico criterio es el desplazamiento
# (decision del autor, 2026-12-20): la conectividad por caras se sigue calculando
# como diagnostico, pero no invalida (un umbral de 95 % descartaba disenos validos
# y no detectaba un mecanismo de 1e21 mm con la malla conexa al 100 %).
# Umbral 1e6 mm (decision del autor, 2026-12-21; antes 1e3): entre los disenos
# fisicos (max. 847 mm con E = 9.8 MPa; ~1121 mm con E(Z) = 7.4) y los mecanismos
# (min. 1.7e13 mm) hay ~11 ordenes de magnitud. Con 1e3 el mas ligero del frente
# quedaba a 15 % del umbral. Clasifica igual las corridas hechas con 1e3.
UMBRAL_DESP_MM          = 1.0e6   # desplazamiento fisico maximo admisible [mm]


def fraccion_componente_caras(points: np.ndarray, hexas: np.ndarray) -> tuple[float, int]:
    """Fraccion de celdas en el mayor componente conexo por CARAS (6-vecindad).

    Reconstruye los indices enteros (i, j, k) de cada celda desde su esquina
    minima (nodo 0 del hexaedro, orden VTK) y une celdas que comparten cara.

    Returns:
        (fraccion_componente_principal, n_componentes)
    """
    n = len(hexas)
    if n == 0:
        return 0.0, 0
    p0 = points[hexas[:, 0]]
    spacing = float(points[hexas[0, 1], 0] - points[hexas[0, 0], 0])
    ijk = np.rint((p0 - p0.min(axis=0)) / spacing).astype(np.int64)
    idx = {tuple(c): q for q, c in enumerate(ijk.tolist())}

    padre = list(range(n))

    def _raiz(a):
        while padre[a] != a:
            padre[a] = padre[padre[a]]
            a = padre[a]
        return a

    for q, (i, j, k) in enumerate(ijk.tolist()):
        for vec in ((i + 1, j, k), (i, j + 1, k), (i, j, k + 1)):
            r = idx.get(vec)
            if r is not None:
                a, b = _raiz(q), _raiz(r)
                if a != b:
                    padre[a] = b

    raices = np.array([_raiz(q) for q in range(n)])
    _, cuentas = np.unique(raices, return_counts=True)
    return float(cuentas.max()) / n, int(len(cuentas))


# ---------------------------------------------------------------------------
# 2. Evaluador multi-orientacion
# ---------------------------------------------------------------------------

# Orientaciones RFC §3.2.
# Formato: (nombre, eje_carga, lado_carga, eje_apoyo, lado_apoyo, dir_fuerza)
# lado: 'min' = cara en extremo minimo del eje; 'max' = extremo maximo.
# Cuando el impacto llega por la cara 'max' del eje X, la fuerza apunta en -X.
_ORIENTACIONES = [
    ('+X', 'x', 'max', 'x', 'min', (-1.0,  0.0,  0.0)),
    ('-X', 'x', 'min', 'x', 'max', ( 1.0,  0.0,  0.0)),
    ('+Y', 'y', 'max', 'y', 'min', ( 0.0, -1.0,  0.0)),
    ('-Y', 'y', 'min', 'y', 'max', ( 0.0,  1.0,  0.0)),
    ('+Z', 'z', 'max', 'z', 'min', ( 0.0,  0.0, -1.0)),
    ('-Z', 'z', 'min', 'z', 'max', ( 0.0,  0.0,  1.0)),
]


def evaluar_gyroide(
    geometry_report_path: str,
    F_eq_N:               float | None = None,
    grosor_protector_mm:  float | None = None,
    orientaciones:        list[str] | None = None,
) -> tuple[float, float, dict]:
    """Evalua masa y rigidez de un diseno gyroide desde su geometry_report.

    Args:
        geometry_report_path : ruta al geometry_report_*.json.
        F_eq_N               : fuerza de impacto equivalente en N.
                               Si None, se calcula desde impact_load con
                               grosor_protector_mm.
        grosor_protector_mm  : grosor del protector en mm (necesario si F_eq_N
                               es None). Si tambien es None, se intenta leer
                               del geometry_report (campo 'GrosorProtector_mm').
        orientaciones        : lista de nombres de orientacion a evaluar,
                               ej ['+X', '-Z']. None = evalua las 6 ortogonales.

    Returns:
        (masa_g, desp_max_peor_mm, detalle)
          masa_g               : masa estimada en gramos.
          desp_max_peor_mm     : desplazamiento maximo en la peor orientacion.
          detalle              : dict con resultados por orientacion.
    """
    # --- Leer geometry_report ---
    report_dir = os.path.dirname(os.path.abspath(geometry_report_path))
    with open(geometry_report_path, 'r', encoding='utf-8') as f:
        report = json.load(f)

    tipo = report.get('TipoGeometria', '')
    if tipo != 'tpms_gyroid':
        raise ValueError(f"geometry_report tiene TipoGeometria='{tipo}', "
                         f"se esperaba 'tpms_gyroid'")

    if not report.get('ok', False):
        raise ValueError("geometry_report.ok = False; la generacion fallo.")

    volumen_mm3 = float(report['volumen_mm3'])

    # --- Masa ---
    masa_g = volumen_mm3 * TPU.densidad_g_mm3

    # --- Cargar volume_grid ---
    ruta_vg_raw = report['ruta_volume_grid']
    # Normalizar separadores de Windows en la ruta
    ruta_vg_raw = ruta_vg_raw.replace('\\', '/')

    if os.path.isabs(ruta_vg_raw):
        ruta_vg = ruta_vg_raw
    else:
        # El generador SRS-2 puede emitir rutas relativas desde distintos anclas.
        # Se intenta en orden:
        #   1. Relativo al directorio del geometry_report (caso normal)
        #   2. Usando solo el basename (el archivo esta junto al report)
        #   3. Relativo al directorio del script optim/
        #   4. Cada subdirectorio padre del report (hasta 4 niveles)
        basename_vg = os.path.basename(ruta_vg_raw)
        cands = [
            os.path.normpath(os.path.join(report_dir, ruta_vg_raw)),
            os.path.normpath(os.path.join(report_dir, basename_vg)),
            os.path.normpath(os.path.join(
                os.path.dirname(os.path.abspath(__file__)), ruta_vg_raw)),
        ]
        # Ademas intentar desde padres sucesivos del report_dir
        parent = report_dir
        for _ in range(4):
            parent = os.path.dirname(parent)
            cands.append(os.path.normpath(os.path.join(parent, ruta_vg_raw)))
            cands.append(os.path.normpath(os.path.join(parent, basename_vg)))

        ruta_vg = None
        for cand in cands:
            if os.path.exists(cand):
                ruta_vg = cand
                break

        if ruta_vg is None:
            raise FileNotFoundError(
                f"No se encontro el archivo volume_grid.\n"
                f"  ruta en report: {report['ruta_volume_grid']}\n"
                f"  intentados:\n" +
                '\n'.join(f"    {c}" for c in cands)
            )

    points, hexas = cargar_volume_grid(ruta_vg)

    if len(hexas) == 0:
        raise ValueError("La malla hexaedrica esta vacia (0 hexaedros).")

    frac_comp, n_comp = fraccion_componente_caras(points, hexas)

    # --- Fuerza de impacto ---
    if F_eq_N is None:
        if grosor_protector_mm is None:
            grosor_protector_mm = report.get('GrosorProtector_mm', None)
        if grosor_protector_mm is None:
            raise ValueError(
                "Se necesita F_eq_N o grosor_protector_mm para calcular la carga. "
                "Pasa grosor_protector_mm= o F_eq_N= como argumento, o incluye "
                "'GrosorProtector_mm' en el geometry_report."
            )
        F_eq_N = F_eq_desde_grosor_mm(grosor_protector_mm)

    # --- Bounding box para definir caras ---
    bb_min = points.min(axis=0)  # [x_min, y_min, z_min]
    bb_max = points.max(axis=0)  # [x_max, y_max, z_max]

    # --- Multi-orientacion ---
    ori_activas = set(orientaciones) if orientaciones is not None else None

    resultados = {}
    desp_peor  = 0.0
    ori_peor   = None

    for (nombre, eje_carga, lado_carga, eje_apoyo, lado_apoyo, dir_fuerza) in _ORIENTACIONES:
        if ori_activas is not None and nombre not in ori_activas:
            continue

        try:
            t0 = time.time()
            desp, info = resolver_hex(
                points          = points,
                hexas           = hexas,
                E_MPa           = TPU.E,
                nu              = TPU.nu,
                sel_fija        = (eje_apoyo, lado_apoyo),
                sel_carga       = (eje_carga, lado_carga),
                fuerza_total_N  = F_eq_N,
                dir_carga       = dir_fuerza,
            )
            dt = time.time() - t0
            resultados[nombre] = {
                'desp_max_mm': desp,
                'tiempo_s': dt,
                'ok': True,
                'info': info,
            }
            if desp > desp_peor:
                desp_peor = desp
                ori_peor  = nombre
        except Exception as e:
            resultados[nombre] = {
                'desp_max_mm': None,
                'ok': False,
                'error': str(e),
            }

    # --- Filtro de validez (mecanismo) ---
    motivos = []
    if not (desp_peor <= UMBRAL_DESP_MM):   # tambien atrapa NaN
        motivos.append(f"desplazamiento {desp_peor:.4g} mm > {UMBRAL_DESP_MM:.0g} mm "
                       f"(sistema casi singular)")
    if ori_peor is None:
        motivos.append("ninguna orientacion resolvio")
    valido = not motivos

    detalle = {
        'masa_g': masa_g,
        'valido': valido,
        'motivo_invalido': "; ".join(motivos) if motivos else None,
        'frac_componente_caras': frac_comp,
        'n_componentes_caras': n_comp,
        'volumen_mm3': volumen_mm3,
        'F_eq_N': F_eq_N,
        'n_nodos': len(points),
        'n_hexas': len(hexas),
        'desp_peor_mm': desp_peor,
        'orientacion_peor': ori_peor,
        'por_orientacion': resultados,
        'limitacion': (
            "F_eq es proxy cuasi-estatico para ORDENAR disenos. "
            "No predice g reales del impacto. Ver RFC-001 §3.3."
        ),
    }
    return masa_g, desp_peor, detalle


# ---------------------------------------------------------------------------
# CLI: smoke test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python evaluator_gyroide.py <geometry_report.json> [grosor_mm]")
        sys.exit(1)

    report_path = sys.argv[1]
    grosor_mm = float(sys.argv[2]) if len(sys.argv) > 2 else None

    print(f"=== Evaluador Gyroide — RFC-001 rev2 ===")
    print(f"  Report: {report_path}")

    t_total = time.time()
    masa_g, desp_peor, det = evaluar_gyroide(
        report_path,
        grosor_protector_mm=grosor_mm,
    )
    t_total = time.time() - t_total

    print(f"\n  n_nodos  = {det['n_nodos']}")
    print(f"  n_hexas  = {det['n_hexas']}")
    print(f"  volumen  = {det['volumen_mm3']:.2f} mm^3")
    print(f"  masa     = {masa_g:.4f} g")
    print(f"  F_eq     = {det['F_eq_N']:.1f} N")
    print(f"\n  Desplazamientos por orientacion:")
    print(f"  {'Orientacion':<10} {'desp (mm)':>12} {'tiempo (s)':>12} {'ok':>5}")
    print("  " + "-" * 44)
    for ori, r in sorted(det['por_orientacion'].items()):
        if r['ok']:
            print(f"  {ori:<10} {r['desp_max_mm']:>12.6f} {r['tiempo_s']:>12.2f} {'OK':>5}")
        else:
            print(f"  {ori:<10} {'ERROR':>12} {'--':>12} {'FAIL':>5}")
            print(f"    -> {r['error']}")

    print(f"\n  PEOR CASO: orientacion={det['orientacion_peor']}, "
          f"desp={desp_peor:.6f} mm")
    print(f"  Tiempo total: {t_total:.2f} s")
    print(f"\n  LIMITACION: {det['limitacion']}")

    # Verificar que no hay NaN/inf
    finito = (not np.isnan(desp_peor)) and (not np.isinf(desp_peor)) and desp_peor > 0
    print(f"\n  SMOKE PASS (no NaN/inf, desp>0): {finito}")
    sys.exit(0 if finito else 1)
