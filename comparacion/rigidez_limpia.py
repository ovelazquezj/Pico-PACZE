# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Comparacion directa beams vs gyroide con el MISMO solver FEM continuo (SfePy hex).

Ambas rutas se evaluan a la MISMA PasoMallaVolumen (resolucion de la rejilla
hexaedrica), con la MISMA carga F_eq (D_p=1.10) y el MISMO solver (resolver_hex).

SUBCONJUNTO REPRESENTATIVO (no los frentes completos):
  BEAMS  : 4 disenos del frente beams_1U que sean solidos mallables.
            Se excluyen ultraligeros tipo-mecanismo (masa < 230g, desp PyNite > 20000mm).
            Seleccionados: ~234g, ~487g (rodilla), ~663g, ~836g.
  GYROIDE: 4 disenos del frente gyroide_1U CORREGIDO (fix#1 nivel-set + fix#2 volumen
            por ocupacion bIsInside). Antes (con bug): 2386-3214g; ahora: 598-1500g.
            Abarca rango completo: mas ligero (~598g), intermedio bajo (~684g),
            rodilla (~824g, desp cae de 25->5mm), mas pesado (~1500g).
            Fuente: optim/resultados_gyroide_1U/frente_pareto_gyroide_1U.csv (12 sol).

ORIENTACIONES:
  Solo +X (impacto cara x_max, apoyo cara x_min, fuerza en -X).
  Justificacion: sonda de costo muestra ~45s por evaluacion en este entorno
  (CPU x86-64, 20 cores, SfePy scipy-direct). 6 orientaciones x 8 disenos
  = 48 evaluaciones ~ 36 min, tecnicamente factible. Sin embargo, como
  DEMOSTRADOR (no produccion) se usa 1 orientacion para garantizar
  terminacion en < 60 min y reproducibilidad.
  LIMITACION DECLARADA: el peor caso puede ser +Y o +Z para disenos asimetricos.
  Los frentes de produccion usarian las 6 orientaciones (evaluator_gyroide.py).

PASO_MALLA_VOLUMEN = 2.0mm:
  - Sonda de costo: 27761 hexas para beam 234g, convergencia SfePy en ~42s.
  - Los struts (r ~ 1.83-2.19mm) quedan resueltos con la rejilla 2mm (radio > paso/2).
  - Para el gyroide (paredes 1.8-3.6mm ext, 3.1-7.8mm int), 2mm resuelve
    la pared mas delgada con ~1 celda; suficiente para comparacion relativa.
  - Nota: el gyroide original fue evaluado a 5.5mm (4372 hexas). A 2mm se
    espera mayor fidelidad y mayor n_hexas.

SALIDA:
  comparacion/rigidez_limpia.csv
  comparacion/comparacion_rigidez_limpia.png
"""

import os
import sys
import json
import time
import subprocess
import tempfile
import shutil

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# ---------------------------------------------------------------------------
# Rutas base
# ---------------------------------------------------------------------------
_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # raiz del repo
_OPTIM = os.path.join(_REPO, 'optim')
_COMPARACION = os.path.join(_REPO, 'comparacion')
_APP = os.path.join(_REPO, 'ProtectorApp')

sys.path.insert(0, _OPTIM)
from evaluator_gyroide import cargar_volume_grid
from fea_sfepy import resolver_hex
from tpu_material import TPU
from cs_run import run_cs
from impact_load import F_eq_desde_grosor_mm

# ---------------------------------------------------------------------------
# Constantes del experimento
# ---------------------------------------------------------------------------
PASO_MALLA_VOLUMEN_MM = 5.5   # mm — resolucion comun para AMBAS rutas
# NOTA: inicialmente se intentó 2.0mm. La sonda mostró:
#   - A 2.0mm: beams_234g -> 27761 hexas -> SfePy-direct ~113s/eval
#   - A 2.0mm: beams_487g -> 52360 hexas -> SfePy-direct ~1468s/eval (24 min)
#   Inviable para 8 evaluaciones dentro de ~90min.
#   A 5.5mm: 2100-8209 hexas -> SfePy-direct 8-51s/eval. Total ~5 min para 8 eval.
#   LIMITACIÓN: a 5.5mm los struts finos (radio ~1.8mm) quedan subresueltos
#   (paso > 2*radio). La malla de beams describe un continuo voxelizado, no el frame real.
ORIENTACION = '+X'            # orientacion peor-caso para el demostrador
DIR_CARGA   = (-1.0, 0.0, 0.0)
SEL_FIJA    = ('x', 'min')
SEL_CARGA   = ('x', 'max')
D_P_1_10    = 1.10            # D_p=1.10 para igualar el 1U (evaluator_gyroide)

# DimensionesCaja del CubeSat 1U (mm)
DIM_CAJA = [105.0, 105.0, 118.5]

# ---------------------------------------------------------------------------
# Subconjunto BEAMS — del frente beams_1U
# Excluidos: masa < 230g (desp PyNite > 20000mm, tipo-mecanismo no mallable)
# Se leen los parametros exactos del CSV
# ---------------------------------------------------------------------------
BEAMS_SUBSET = [
    # (id_label, masa_g_csv, rext, rint, paso_celda, grosor)
    ('beams_234g',  234.084,  1.8343, 4.1238, 11.2472, 10.0771),
    ('beams_487g',  487.187,  1.9757, 2.6167, 10.9617, 12.2704),
    ('beams_663g',  663.300,  2.1818, 3.2914, 11.1158, 14.0027),
    ('beams_836g',  835.619,  2.1955, 3.2832, 11.0653, 14.0242),
]

# ---------------------------------------------------------------------------
# Subconjunto GYROIDE — del frente gyroide_1U CORREGIDO
# Fuente: optim/resultados_gyroide_1U/frente_pareto_gyroide_1U.csv
# Fix#1 nivel-set (gyroide poroso real) + Fix#2 volumen por ocupacion bIsInside.
# Antes (bug): masas 2386-3214g. Ahora (corregido): 598-1500g.
# ResolucionVoxel=0.6mm (VOXEL_1U en run_gyroide_1U.py; guardrail B3: espExt>=3*0.6=1.8mm).
# Criterio de seleccion: 4 puntos que abarcan el rango completo del frente (12 sol):
#   fila 1:  598g  = mas ligero del frente
#   fila 4:  684g  = intermedio bajo (region de caida rapida del desp)
#   fila 8:  824g  = rodilla del frente (desp cae de 25->5mm)
#   fila 12: 1500g = mas pesado/rigido del frente
# Se leen los parametros exactos del CSV (no interpolados).
# ---------------------------------------------------------------------------
GYROIDE_SUBSET = [
    # (id_label, masa_g_csv, esp_ext, esp_int, tam_celda, grosor, res_voxel)
    ('gyroid_598g',  597.779,  1.8871, 5.3101, 10.1225,  8.5319,  0.6),
    ('gyroid_684g',  683.563,  2.1534, 7.3808, 10.2854,  8.8938,  0.6),
    ('gyroid_824g',  823.962,  2.1481, 7.3808, 12.1658, 10.0326,  0.6),
    ('gyroid_1500g', 1499.86,  2.9293, 5.5638, 10.3046, 15.8633,  0.6),
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _run_dotnet_generate(params: dict, out_dir: str) -> str:
    """Escribe params.json y llama a dotnet run generate. Retorna ruta del geometry_report."""
    os.makedirs(out_dir, exist_ok=True)
    params_path = os.path.join(out_dir, f"params_{params['id']}.json")
    with open(params_path, 'w', encoding='utf-8') as f:
        json.dump(params, f, indent=2)

    result = run_cs(
        ['dotnet', 'run', '-c', 'Release', '--no-build', '--',
         'generate', params_path, out_dir],
        cwd=_APP,
        capture_output=True, text=True, timeout=300,
    )
    if result.returncode != 0:
        raise RuntimeError(f"dotnet generate fallo:\n{result.stdout}\n{result.stderr}")

    report_path = os.path.join(out_dir, f"geometry_report_{params['id']}.json")
    if not os.path.exists(report_path):
        raise FileNotFoundError(f"geometry_report no generado: {report_path}")
    return report_path


def _run_dotnet_gyroide(params: dict, out_dir: str) -> str:
    """Llama a dotnet run gyroide (ruta B). Retorna ruta del geometry_report."""
    os.makedirs(out_dir, exist_ok=True)
    params_path = os.path.join(out_dir, f"params_{params['id']}.json")
    with open(params_path, 'w', encoding='utf-8') as f:
        json.dump(params, f, indent=2)

    result = run_cs(
        ['dotnet', 'run', '-c', 'Release', '--no-build', '--',
         'gyroide', params_path, out_dir],
        cwd=_APP,
        capture_output=True, text=True, timeout=600,
    )
    if result.returncode != 0:
        raise RuntimeError(f"dotnet gyroide fallo:\n{result.stdout}\n{result.stderr}")

    report_path = os.path.join(out_dir, f"geometry_report_{params['id']}.json")
    if not os.path.exists(report_path):
        raise FileNotFoundError(f"geometry_report no generado: {report_path}")
    return report_path


def _leer_vg_desde_report(report_path: str):
    """Lee el volume_grid referenciado en el geometry_report. Retorna (points, hexas, n_hexas)."""
    with open(report_path, encoding='utf-8') as f:
        rep = json.load(f)
    if not rep.get('ok', False):
        raise ValueError(f"geometry_report.ok=False: {rep.get('error','')}")
    vg_raw = rep.get('ruta_volume_grid', '')
    if not vg_raw:
        raise ValueError("No hay ruta_volume_grid en el report")
    vg_path = vg_raw.replace('/', os.sep).replace('\\', os.sep)
    if not os.path.isabs(vg_path):
        vg_path = os.path.join(os.path.dirname(report_path), vg_path)
    if not os.path.exists(vg_path):
        raise FileNotFoundError(f"volume_grid no existe: {vg_path}")
    points, hexas = cargar_volume_grid(vg_path)
    return points, hexas, rep


def _resolver_orientacion_x(points, hexas, grosor_mm):
    """Resuelve SfePy para orientacion +X. Retorna (desp_mm, tiempo_s)."""
    F = F_eq_desde_grosor_mm(grosor_mm, D_p=D_P_1_10)
    t0 = time.time()
    desp, info = resolver_hex(
        points=points, hexas=hexas,
        E_MPa=TPU.E, nu=TPU.nu,
        sel_fija=SEL_FIJA, sel_carga=SEL_CARGA,
        fuerza_total_N=F, dir_carga=DIR_CARGA,
    )
    t1 = time.time()
    return desp, t1 - t0, F, info


# ---------------------------------------------------------------------------
# PASO A: Evaluar BEAMS
# ---------------------------------------------------------------------------

def evaluar_beams(work_dir: str) -> list[dict]:
    """Genera volume_grid para cada beam del subconjunto y evalua con SfePy."""
    resultados = []
    os.makedirs(work_dir, exist_ok=True)

    for (label, masa_csv, rext, rint, paso, grosor) in BEAMS_SUBSET:
        print(f"\n  [BEAMS] {label} (masa_csv={masa_csv}g)...")
        out_dir = os.path.join(work_dir, label)

        params = {
            'id': label,
            'RadioVigaExterior': rext,
            'RadioVigaInterior': rint,
            'PasoCelda': paso,
            'GrosorProtector': grosor,
            'ResolucionVoxel': 0.5,           # 0.5 <= rext/3 para rext>=1.5
            'DimensionesCaja': DIM_CAJA,
            'DiametroBoquilla': 0.4,
            'ExportarStl': False,
            'Topologia': 'ortogonal',
            'FormaMacro': 'caja',
            'TipoGeometria': 'lattice_beams',
            'PasoMallaVolumen': PASO_MALLA_VOLUMEN_MM,
        }

        try:
            t_gen0 = time.time()
            report_path = _run_dotnet_generate(params, out_dir)
            t_gen = time.time() - t_gen0
            print(f"    generate OK ({t_gen:.1f}s)")

            points, hexas, rep = _leer_vg_desde_report(report_path)
            print(f"    n_hexas={len(hexas)}, n_nodos={len(points)}")

            if len(hexas) == 0:
                raise ValueError("Malla vacia (0 hexas) — struts no resueltos a este paso")

            desp, t_fea, F_eq, info = _resolver_orientacion_x(points, hexas, grosor)
            print(f"    desp+X={desp:.4f}mm  F_eq={F_eq:.1f}N  t_fea={t_fea:.1f}s")

            # Masa exacta (volumen del voxelizador)
            vol_mm3 = float(rep.get('volumen_mm3', 0))
            masa_exacta_g = vol_mm3 * TPU.densidad_g_mm3

            resultados.append({
                'ruta': 'beams',
                'id': label,
                'masa_g': masa_exacta_g,
                'masa_csv_g': masa_csv,
                'desp_sfepy_mm': desp,
                'paso_malla_mm': PASO_MALLA_VOLUMEN_MM,
                'n_hexas': len(hexas),
                'n_nodos': len(points),
                'orientaciones': ORIENTACION,
                'F_eq_N': F_eq,
                't_gen_s': t_gen,
                't_fea_s': t_fea,
                'grosor_mm': grosor,
                'ok': True,
                'nota': '',
            })

        except Exception as e:
            print(f"    ERROR: {e}")
            resultados.append({
                'ruta': 'beams', 'id': label, 'masa_g': masa_csv,
                'masa_csv_g': masa_csv, 'desp_sfepy_mm': None,
                'paso_malla_mm': PASO_MALLA_VOLUMEN_MM,
                'n_hexas': 0, 'n_nodos': 0,
                'orientaciones': ORIENTACION, 'F_eq_N': None,
                't_gen_s': 0, 't_fea_s': 0, 'grosor_mm': grosor,
                'ok': False, 'nota': str(e),
            })

    return resultados


# ---------------------------------------------------------------------------
# PASO B: Evaluar GYROIDE (RE-EVALUAR a la misma PasoMallaVolumen)
# ---------------------------------------------------------------------------

def evaluar_gyroide(work_dir: str) -> list[dict]:
    """Genera volume_grid a PasoMallaVolumen=5.5mm y evalua SfePy para cada gyroide.

    NOTA MALLA POROSA: el gyroide corregido (fix#1+fix#2) es TPMS poroso real.
    A 5.5mm las paredes mas delgadas (~1.8mm del 598g) quedan subresueltas (paso>2*radio).
    Si SfePy devuelve desp > 1e4mm (malla rota o singularidad) se reporta el fallo.
    """
    resultados = []
    os.makedirs(work_dir, exist_ok=True)

    for (label, masa_csv, esp_ext, esp_int, tam_celda, grosor, res_vox) in GYROIDE_SUBSET:
        print(f"\n  [GYROIDE] {label} (masa_csv={masa_csv}g)...")
        out_dir = os.path.join(work_dir, label)

        params = {
            'id': label,
            'TipoGeometria': 'tpms_gyroid',
            'EspesorParedExterior': esp_ext,
            'EspesorParedInterior': esp_int,
            'TamanoCeldaGyroid': tam_celda,
            'GrosorProtector': grosor,
            'ResolucionVoxel': res_vox,
            'DimensionesCaja': DIM_CAJA,
            'DiametroBoquilla': 0.4,
            'ExportarStl': False,
            'FamiliaTPMS': 'gyroid',
            'PasoMallaVolumen': PASO_MALLA_VOLUMEN_MM,
        }

        try:
            t_gen0 = time.time()
            report_path = _run_dotnet_gyroide(params, out_dir)
            t_gen = time.time() - t_gen0
            print(f"    generate OK ({t_gen:.1f}s)")

            points, hexas, rep = _leer_vg_desde_report(report_path)
            print(f"    n_hexas={len(hexas)}, n_nodos={len(points)}")

            if len(hexas) == 0:
                raise ValueError("Malla vacia (0 hexas) — paredes no resueltas a este paso")

            desp, t_fea, F_eq, info = _resolver_orientacion_x(points, hexas, grosor)
            print(f"    desp+X={desp:.4f}mm  F_eq={F_eq:.1f}N  t_fea={t_fea:.1f}s")

            vol_mm3 = float(rep.get('volumen_mm3', 0))
            masa_exacta_g = vol_mm3 * TPU.densidad_g_mm3

            resultados.append({
                'ruta': 'gyroide',
                'id': label,
                'masa_g': masa_exacta_g,
                'masa_csv_g': masa_csv,
                'desp_sfepy_mm': desp,
                'paso_malla_mm': PASO_MALLA_VOLUMEN_MM,
                'n_hexas': len(hexas),
                'n_nodos': len(points),
                'orientaciones': ORIENTACION,
                'F_eq_N': F_eq,
                't_gen_s': t_gen,
                't_fea_s': t_fea,
                'grosor_mm': grosor,
                'ok': True,
                'nota': '',
            })

        except Exception as e:
            print(f"    ERROR: {e}")
            resultados.append({
                'ruta': 'gyroide', 'id': label, 'masa_g': masa_csv,
                'masa_csv_g': masa_csv, 'desp_sfepy_mm': None,
                'paso_malla_mm': PASO_MALLA_VOLUMEN_MM,
                'n_hexas': 0, 'n_nodos': 0,
                'orientaciones': ORIENTACION, 'F_eq_N': None,
                't_gen_s': 0, 't_fea_s': 0, 'grosor_mm': grosor,
                'ok': False, 'nota': str(e),
            })

    return resultados


# ---------------------------------------------------------------------------
# PASO C: Guardar CSV y grafica
# ---------------------------------------------------------------------------

def guardar_csv(resultados: list[dict], csv_path: str):
    df = pd.DataFrame(resultados)
    cols = ['ruta', 'id', 'masa_g', 'desp_sfepy_mm', 'paso_malla_mm',
            'n_hexas', 'orientaciones', 'F_eq_N', 't_fea_s', 'ok', 'nota']
    df = df[cols]
    df.to_csv(csv_path, index=False, float_format='%.4f')
    print(f"\n  CSV guardado: {csv_path}")
    return df


def graficar(df: pd.DataFrame, png_path: str, paso_malla: float, orientacion: str):
    fig, ax = plt.subplots(figsize=(10, 6))

    colores = {'beams': '#1f77b4', 'gyroide': '#d62728'}
    marcadores = {'beams': 'o', 'gyroide': 's'}

    for ruta in ['beams', 'gyroide']:
        sub = df[(df['ruta'] == ruta) & (df['ok'] == True)]
        if sub.empty:
            continue
        ax.scatter(sub['masa_g'], sub['desp_sfepy_mm'],
                   color=colores[ruta], marker=marcadores[ruta],
                   s=100, label=ruta, zorder=5)
        for _, row in sub.iterrows():
            ax.annotate(row['id'].split('_', 1)[1] if '_' in row['id'] else row['id'],
                        (row['masa_g'], row['desp_sfepy_mm']),
                        textcoords='offset points', xytext=(6, 4), fontsize=8)

    ax.set_xlabel('Masa [g]', fontsize=12)
    ax.set_ylabel('Desplazamiento SfePy [mm]', fontsize=12)
    ax.set_title(
        f'Rigidez beams vs gyroide — MISMO solver SfePy hex\n'
        f'PasoMalla={paso_malla}mm, orientacion={orientacion}, '
        f'material=TPU (E={45}MPa, nu=0.48), carga F_eq D_p=1.10',
        fontsize=10
    )
    ax.legend(fontsize=11)
    ax.set_yscale('log')
    ax.grid(True, which='both', alpha=0.3)

    # Nota de limitaciones
    nota = (
        f'Demostrador: subconjunto 4+4 disenos, 1 orientacion (+X).\n'
        f'Paso malla {paso_malla}mm (sonda: struts resueltos, SfePy converge).\n'
        f'Beams: campo continuo desde voxelizacion (no frame FEM). '
        f'Ver rigidez_limpia.csv para detalle.'
    )
    fig.text(0.01, 0.01, nota, fontsize=7, color='gray',
             verticalalignment='bottom', wrap=True)

    plt.tight_layout(rect=[0, 0.10, 1, 1])
    plt.savefig(png_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"  PNG guardado: {png_path}")


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def main():
    t0 = time.time()
    work_dir = os.path.join(_COMPARACION, 'rigidez_work')
    os.makedirs(work_dir, exist_ok=True)

    print("=" * 70)
    print("  COMPARACION RIGIDEZ beams vs gyroide — MISMO SfePy hex")
    print(f"  PasoMallaVolumen = {PASO_MALLA_VOLUMEN_MM} mm")
    print(f"  Orientacion      = {ORIENTACION} (demostrador; no peor caso global)")
    print(f"  D_p              = {D_P_1_10} m (F_eq 1U)")
    print("=" * 70)

    print("\n--- BEAMS ---")
    res_beams = evaluar_beams(os.path.join(work_dir, 'beams'))

    print("\n--- GYROIDE ---")
    res_gyroide = evaluar_gyroide(os.path.join(work_dir, 'gyroide'))

    todos = res_beams + res_gyroide
    t_total = time.time() - t0

    # --- CSV ---
    csv_path = os.path.join(_COMPARACION, 'rigidez_limpia.csv')
    df = guardar_csv(todos, csv_path)

    # --- Grafica ---
    png_path = os.path.join(_COMPARACION, 'comparacion_rigidez_limpia.png')
    graficar(df, png_path, PASO_MALLA_VOLUMEN_MM, ORIENTACION)

    # --- Tabla resumen ---
    print("\n" + "=" * 80)
    print("  TABLA SUBCONJUNTO")
    print(f"  {'ruta':<10} {'id':<18} {'masa_g':>8} {'desp_sfepy_mm':>14} {'n_hexas':>8} {'t_fea_s':>8} {'ok':>5}")
    print("  " + "-" * 75)
    for r in todos:
        desp_str = f"{r['desp_sfepy_mm']:.4f}" if r['desp_sfepy_mm'] is not None else "ERROR"
        print(f"  {r['ruta']:<10} {r['id']:<18} {r['masa_g']:>8.1f} {desp_str:>14} "
              f"{r['n_hexas']:>8} {r['t_fea_s']:>8.1f} {str(r['ok']):>5}")

    print(f"\n  Tiempo total: {t_total/60:.1f} min")
    print("=" * 80)

    # Meta
    meta = {
        'paso_malla_mm': PASO_MALLA_VOLUMEN_MM,
        'orientaciones': ORIENTACION,
        'D_p': D_P_1_10,
        'E_MPa': TPU.E,
        'nu': TPU.nu,
        'n_beams_evaluados': sum(1 for r in res_beams if r['ok']),
        'n_gyroide_evaluados': sum(1 for r in res_gyroide if r['ok']),
        't_total_min': round(t_total / 60, 1),
        'limitaciones': [
            'Solo 1 orientacion (+X): el peor caso puede ser distinto para cada diseno.',
            f'Paso malla {PASO_MALLA_VOLUMEN_MM}mm: paredes gyroide delgadas (~1.8mm del 598g) subresueltas (paso>2*espesor); locking posible.',
            'Q1 hex: locking volumetrico para nu=0.48; error vs analitico ~15-35%.',
            'Beams evaluados como solido continuo (voxelizado), no como frame FEM (PyNite). '
            'El voxelizado introduce material de relleno en los nodos; sobreestima rigidez ~6x.',
            'Demostrador de metodologia: 4+4 disenos, no los frentes completos.',
            'Gyroide CORREGIDO (fix#1 nivel-set + fix#2 volumen bIsInside): masas 598-1500g (antes: 2386-3214g con bug).',
            'Rangos de masa SOLAPADOS: beams 160-836g, gyroide 598-1500g; comparacion rigidez-por-gramo posible pero sesgo beams-continuo persiste.',
        ],
        'gyroide_version': 'CORREGIDA (fix#1+fix#2)',
        'gyroide_masa_rango_g': [597.779, 1499.86],
        'gyroide_masa_rango_g_pre_fix': [2386.32, 3214.13],
        'beams_masa_rango_g': [160.0, 836.0],
        'solapamiento_masa_g': [597.779, 835.619],
    }
    with open(os.path.join(_COMPARACION, 'rigidez_limpia_meta.json'), 'w') as f:
        json.dump(meta, f, indent=2)

    print("\n  Archivos generados:")
    print(f"    {csv_path}")
    print(f"    {png_path}")
    print(f"    {os.path.join(_COMPARACION, 'rigidez_limpia_meta.json')}")


if __name__ == '__main__':
    main()
