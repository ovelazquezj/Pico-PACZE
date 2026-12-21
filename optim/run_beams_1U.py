# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Barrido NSGA-II beams — CubeSat 1U (comparacion apples-to-apples con gyroide 1U).

OBJETIVO: frente de Pareto COMPARABLE con resultados_gyroide_1U/ usando:
  - MISMO dominio: DimensionesCaja=[105, 105, 118.5] mm
  - MISMA carga: F_eq con D_p=1.10 m (v~6.01 m/s, Ec~24.0 J)
  - MISMAS 6 orientaciones peor-caso
  - MISMO rango GrosorProtector: [8, 16] mm
  - MISMA seed=1

Diferencias beams vs gyroide:
  - Variables: RadioVigaExterior/RadioVigaInterior/PasoCelda (en lugar de EspExt/EspInt/Celda)
  - Generador: graph-batch (C# puro, sin PicoGK) -> mucho mas rapido por individuo
  - FEM: PyNite frame 3D (en lugar de SfePy FEM hexaedrico)
  - Masa en bucle: volumen analitico (proxy monotono); masa exacta (PicoGK) para frente final

FLUJO:
  1) Sonda de costo: 1 individuo representativo, mide t_ciclo (graph-batch + PyNite 6-ori)
  2) Si t_ciclo > 4 min/individuo: engrosa PasoCelda y reporta blocker
  3) Dimensiona pop/gen a ~90 min de presupuesto (pop*gen*t_ciclo <= 5400 s)
  4) NSGA-II headless, seed=1
  5) Post-proceso frente final: volumen EXACTO PicoGK (generate) por cada solucion
  6) Reproducibilidad: 2x GEN=1, seed=1 -> frentes identicos
  7) STL de 2-3 finalistas (mas ligero, rodilla, mas rigido)
  8) Guardar todo en resultados_beams_1U/ (raiz del proyecto)

LIMITACION (RFC §3.3, declarada):
  FEM lineal-cuasi-estatico. F_eq es PROXY para ORDENAR diseños.
  NO predice colapso dinamico, absorcion de impacto real ni g del CubeSat.

NOTA TECNICA:
  El costo dominante es PyNite 6-orientaciones (frame 3D) sobre la lattice 1U.
  graph-batch (C# puro) es tipicamente < 100 ms para toda una generacion.
  PyNite escala con n_vigas^3 aproximadamente; PasoCelda grande -> menos vigas -> mas rapido.
"""
import os
import sys
import json
import csv
import time
import subprocess
import math
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PM
from pymoo.operators.sampling.rnd import FloatRandomSampling
from pymoo.optimize import minimize

from problem_beams_1U import (
    ProtectorProblemBeams1U, build_cfg_beams_1U,
    CAJA_1U, D_P_1U, VOXEL_PRINT, BOQUILLA,
    RADIO_EXT_RANGE, RADIO_INT_RANGE, PASO_RANGE, GROSOR_RANGE,
)
from evaluator_beams_mo import desplazamiento_max_mo
from evaluator import cargar_grafo, volumen_analitico_mm3
from impact_load import F_eq_desde_grosor_mm
from tpu_material import TPU
from seleccion_frente import indices_finalistas, indice_rodilla
from cs_run import run_cs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")   # raiz del proyecto

_CS_DLL = os.path.join(HERE, "..", "ProtectorApp", "bin", "Release", "net9.0",
                        "ProtectorApp.dll")

# ---------------------------------------------------------------------------
# Constantes — apples-to-apples con gyroide 1U
# ---------------------------------------------------------------------------
SEED = 1                       # MISMA seed que gyroide 1U
PRESUPUESTO_MAX_CICLO_S = 240  # 4 min/individuo — si supera, engrosar PasoCelda
PRESUPUESTO_TOTAL_S = 90 * 60  # 90 min de budget total

# Punto representativo para la sonda de costo
# Elegido como punto medio de los rangos
SONDA_REXT   = 1.5    # mm — RadioVigaExterior representativo
SONDA_RINT   = 3.0    # mm — RadioVigaInterior representativo
SONDA_PASO   = 11.0   # mm — PasoCelda representativo (central del rango [8,14])
SONDA_GROSOR = 12.0   # mm — GrosorProtector representativo (igual que gyroide)

# Directorio de salida — en la RAIZ del proyecto (preferencia usuario)
OUT_DIR = os.path.join(ROOT, "resultados_beams_1U")


# ---------------------------------------------------------------------------
# PASO 1: Sonda de costo
# ---------------------------------------------------------------------------

def medir_costo_sonda(cfg: dict) -> tuple:
    """Mide el costo de un ciclo: graph-batch (1 individuo) + PyNite 6-orientacion.

    Returns (t_ciclo_s, sonda_data_dict | error_str).
    """
    bridge      = cfg["bridge_dir"]
    cs_cmd      = cfg["cs_cmd"]
    caja        = cfg["caja"]
    boquilla    = float(cfg.get("boquilla", BOQUILLA))
    voxel_print = float(cfg.get("voxel_print", VOXEL_PRINT))
    D_p         = float(cfg.get("_D_p", D_P_1U))
    os.makedirs(bridge, exist_ok=True)

    iid = "sonda_b1U"
    # ResolucionVoxel G3-valido: C# valida voxel <= rext/3 incluso en graph-batch
    voxel_sonda = min(voxel_print,
                      math.floor(SONDA_REXT / 3.0 * 1000) / 1000.0)
    voxel_sonda = max(voxel_sonda, 0.05)
    batch = [{
        "id":                iid,
        "RadioVigaExterior": SONDA_REXT,
        "RadioVigaInterior": SONDA_RINT,
        "PasoCelda":         SONDA_PASO,
        "GrosorProtector":   SONDA_GROSOR,
        "ResolucionVoxel":   voxel_sonda,
        "DimensionesCaja":   caja,
        "DiametroBoquilla":  boquilla,
        "ExportarStl":       False,
        "Topologia":         "ortogonal",
        "FormaMacro":        "caja",
    }]

    batch_path  = os.path.join(bridge, "batch_sonda.json")
    with open(batch_path, "w", encoding="utf-8") as f:
        json.dump(batch, f, ensure_ascii=False)

    print(f"  Sonda: caja={caja}")
    print(f"         rext={SONDA_REXT}mm rint={SONDA_RINT}mm "
          f"paso={SONDA_PASO}mm grosor={SONDA_GROSOR}mm")

    # graph-batch (C# puro)
    t0 = time.time()
    try:
        run_cs(
            cs_cmd + ["graph-batch", batch_path, bridge],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=60,
        )
    except Exception as exc:
        return None, f"graph-batch fallo: {exc}"
    t_graph = time.time() - t0
    print(f"  -> graph-batch: {t_graph:.3f}s")

    rep_path   = os.path.join(bridge, f"geometry_report_{iid}.json")
    graph_path = os.path.join(bridge, f"lattice_graph_{iid}.json")

    if not os.path.exists(rep_path):
        return None, f"geometry_report no encontrado: {rep_path}"
    with open(rep_path, encoding="utf-8") as f:
        report = json.load(f)
    if not report.get("ok", False):
        return None, f"geometry_report.ok=False: {report.get('error','?')}"

    n_nodos = report.get("n_nodos", "?")
    n_vigas = report.get("n_beams", "?")
    vol_analitico = report.get("volumen_mm3_analitico", None)
    print(f"  -> n_nodos={n_nodos}  n_vigas={n_vigas}  vol_analitico={vol_analitico}")

    if not os.path.exists(graph_path):
        return None, f"lattice_graph no encontrado: {graph_path}"

    # PyNite 6-orientaciones
    t_fem0 = time.time()
    try:
        g      = cargar_grafo(graph_path)
        if cfg.get("_acoplar_masa", False):
            m_sonda_g = volumen_analitico_mm3(g) * TPU.densidad_g_mm3
            F_eq_N = F_eq_desde_grosor_mm(SONDA_GROSOR, D_p=D_p,
                                          masa_protector_kg=m_sonda_g / 1000.0)
        else:
            F_eq_N = F_eq_desde_grosor_mm(SONDA_GROSOR, D_p=D_p)
        peor_desp, resultados, ori_peor = desplazamiento_max_mo(g, F_eq_N, None)
        t_fem = time.time() - t_fem0
        masa_g = volumen_analitico_mm3(g) * TPU.densidad_g_mm3
        print(f"  -> PyNite 6-ori: {t_fem:.2f}s  F_eq={F_eq_N:.1f}N  "
              f"masa={masa_g:.3f}g  desp_peor={peor_desp:.4f}mm  ori_peor={ori_peor}")
    except Exception as exc:
        t_fem   = None
        masa_g  = None
        peor_desp = None
        ori_peor  = None
        resultados = {}
        print(f"  -> PyNite fallo: {exc}")
        return None, f"PyNite fallo: {exc}"

    t_total = time.time() - t0
    print(f"  -> COSTO TOTAL CICLO: {t_total:.2f}s")

    sonda_data = {
        "t_graph_s":        round(t_graph, 3),
        "t_fem_s":          round(t_fem, 3) if t_fem else None,
        "t_ciclo_s":        round(t_total, 3),
        "n_nodos":          n_nodos,
        "n_vigas":          n_vigas,
        "vol_analitico_mm3": vol_analitico,
        "masa_g_analitica": round(masa_g, 4) if masa_g else None,
        "desp_peor_mm":     round(peor_desp, 6) if peor_desp else None,
        "orientacion_peor": ori_peor,
        "F_eq_N":           round(F_eq_N, 2),
        "D_p_m":            D_p,
    }
    return t_total, sonda_data


# ---------------------------------------------------------------------------
# PASO 2: Dimensionar pop/gen
# ---------------------------------------------------------------------------

def dimensionar_pop_gen(t_ciclo_s: float) -> tuple:
    """Elige pop/gen para presupuesto ~90 min total.

    pop * gen * t_ciclo_s <= 5400 s (90 min)
    Minimo: pop=8, gen=3 (frente no vacio).
    Estrategia: maximizar pop (diversidad) despues de asegurar gen minimo.
    """
    MAX_S = PRESUPUESTO_TOTAL_S
    # Candidatos (pop, gen) en orden descendente de total_evals
    candidatos = [
        (16, 6), (14, 6), (12, 6), (12, 5), (10, 6), (10, 5),
        (10, 4), (10, 3), (8, 6), (8, 5), (8, 4), (8, 3),
    ]
    for pop, gen in candidatos:
        if pop * gen * t_ciclo_s <= MAX_S:
            return pop, gen
    # Si ni 8*3 cabe, lanzar con minimo y advertir
    print(f"  ADVERTENCIA: t_ciclo={t_ciclo_s:.1f}s muy alto; "
          f"lanzando minimo pop=8, gen=3 ({8*3*t_ciclo_s/60:.0f} min estimado).")
    return 8, 3


# ---------------------------------------------------------------------------
# PASO 5: Volumen exacto PicoGK para el frente final
# ---------------------------------------------------------------------------

def recalcular_volumen_exacto(cfg: dict, X_frente: np.ndarray,
                               out_dir: str, ids_frente: list) -> list:
    """Recalcula volumen exacto PicoGK (generate, sin STL) para cada solucion del frente.

    Returns lista de masa_g exactas (misma longitud que X_frente).
    """
    cs_cmd      = cfg["cs_cmd"]
    caja        = cfg["caja"]
    boquilla    = float(cfg.get("boquilla", BOQUILLA))
    voxel_print = float(cfg.get("voxel_print", VOXEL_PRINT))

    masas_exactas = []
    bridge_exact = os.path.join(out_dir, "generate_exact")
    os.makedirs(bridge_exact, exist_ok=True)

    for k, (iid, x) in enumerate(zip(ids_frente, X_frente)):
        rext, rint, paso, grosor = (float(v) for v in x)

        # voxel G3-valido para generate: FLOOR(rext/3) para no violar radioExt >= 3*voxel
        voxel_exact = math.floor((rext / 3.0) * 1000) / 1000.0
        voxel_exact = max(voxel_exact, 0.05)   # minimo practico

        params = {
            "id":                iid,
            "RadioVigaExterior": rext,
            "RadioVigaInterior": rint,
            "PasoCelda":         paso,
            "GrosorProtector":   grosor,
            "ResolucionVoxel":   voxel_exact,
            "DimensionesCaja":   caja,
            "DiametroBoquilla":  boquilla,
            "ExportarStl":       False,
            "Topologia":         "ortogonal",
            "FormaMacro":        "caja",
        }
        out_dir_k = os.path.join(bridge_exact, iid)
        os.makedirs(out_dir_k, exist_ok=True)
        params_path = os.path.join(out_dir_k, f"params_{iid}.json")
        with open(params_path, "w", encoding="utf-8") as f:
            json.dump(params, f, ensure_ascii=False)

        print(f"  [exacto {k+1}/{len(X_frente)}] {iid}: "
              f"rext={rext:.3f} rint={rint:.3f} paso={paso:.3f} grosor={grosor:.3f} "
              f"voxel={voxel_exact:.3f}mm ...")
        t0 = time.time()
        try:
            run_cs(
                cs_cmd + ["generate", params_path, out_dir_k],
                check=True,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=600,
            )
        except Exception as exc:
            print(f"    generate fallo: {exc}. Usando masa analitica.")
            masas_exactas.append(None)
            continue
        dt = time.time() - t0

        rep_path = os.path.join(out_dir_k, f"geometry_report_{iid}.json")
        if not os.path.exists(rep_path):
            print(f"    geometry_report no encontrado. Usando masa analitica.")
            masas_exactas.append(None)
            continue

        with open(rep_path, encoding="utf-8") as f:
            rep = json.load(f)

        if not rep.get("ok", False):
            print(f"    generate ok=False: {rep.get('error','?')}. Usando masa analitica.")
            masas_exactas.append(None)
            continue

        vol_exacto = rep.get("volumen_mm3", None)
        if vol_exacto is None:
            print(f"    volumen_mm3 no en report. Usando masa analitica.")
            masas_exactas.append(None)
            continue

        masa_exacta = vol_exacto * TPU.densidad_g_mm3
        print(f"    vol_exacto={vol_exacto:.1f}mm3 -> masa_exacta={masa_exacta:.4f}g  t={dt:.1f}s")
        masas_exactas.append(masa_exacta)

    return masas_exactas


# ---------------------------------------------------------------------------
# PASO 6: STL finalistas
# ---------------------------------------------------------------------------

def exportar_finalistas(cfg: dict, F_arr: np.ndarray, X_arr: np.ndarray,
                         out_dir: str, n_frente: int):
    """Exporta STL para 2-3 representativos del frente con voxel G3-valido.

    voxel_stl = floor(rext/3 * 1000) / 1000  (FLOOR, no round, para no violar G3)
    """
    cs_cmd   = cfg["cs_cmd"]
    caja     = cfg["caja"]
    boquilla = float(cfg.get("boquilla", BOQUILLA))

    # Rodilla = punto mas cercano a la utopia normalizada, desplazamiento en log10
    # (seleccion_frente.py; el desplazamiento beams abarca varios ordenes de magnitud)
    idxs = indices_finalistas(F_arr[:n_frente], log_f2=True)

    print(f"  Exportando {len(idxs)} STL finalistas a {out_dir}/")

    for idx, pos_name in idxs:
        rext, rint, paso, grosor = [float(v) for v in X_arr[idx]]
        masa_g  = F_arr[idx, 0]
        desp_mm = F_arr[idx, 1]

        # voxel G3-valido: FLOOR para garantizar radioExt >= 3*voxel
        voxel_stl = math.floor((rext / 3.0) * 1000) / 1000.0
        voxel_stl = max(voxel_stl, 0.05)

        nombre = f"{pos_name}_{masa_g:.0f}g_{desp_mm:.3f}mm"
        iid    = f"final_{pos_name}"

        params = {
            "id":                iid,
            "RadioVigaExterior": rext,
            "RadioVigaInterior": rint,
            "PasoCelda":         paso,
            "GrosorProtector":   grosor,
            "ResolucionVoxel":   voxel_stl,
            "DimensionesCaja":   caja,
            "DiametroBoquilla":  boquilla,
            "ExportarStl":       True,
            "Topologia":         "ortogonal",
            "FormaMacro":        "caja",
        }

        out_dir_fin = os.path.join(out_dir, f"stl_{nombre}")
        os.makedirs(out_dir_fin, exist_ok=True)
        params_path = os.path.join(out_dir_fin, f"params_{iid}.json")

        with open(params_path, "w", encoding="utf-8") as f:
            json.dump(params, f, ensure_ascii=False)

        print(f"  [{pos_name}] masa={masa_g:.1f}g desp={desp_mm:.4f}mm "
              f"rext={rext:.2f} voxel_stl={voxel_stl:.3f}mm ...")
        t0 = time.time()
        try:
            proc = run_cs(
                cs_cmd + ["generate", params_path, out_dir_fin],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=600,
            )
            dt = time.time() - t0
            # Buscar STL
            stl_path = os.path.join(out_dir_fin, f"{iid}.stl")
            if os.path.exists(stl_path):
                size_mb = os.path.getsize(stl_path) / 1e6
                print(f"    STL: {stl_path}  ({size_mb:.1f} MB)  t={dt:.1f}s")
            else:
                # Consultar geometry_report por ruta_stl alternativa
                rep_path = os.path.join(out_dir_fin, f"geometry_report_{iid}.json")
                if os.path.exists(rep_path):
                    with open(rep_path) as rf:
                        rep = json.load(rf)
                    stl_path = rep.get("ruta_stl", None)
                    if stl_path and os.path.exists(stl_path):
                        size_mb = os.path.getsize(stl_path) / 1e6
                        print(f"    STL: {stl_path}  ({size_mb:.1f} MB)  t={dt:.1f}s")
                    else:
                        print(f"    STL no encontrado (ver {rep_path})")
                else:
                    print(f"    geometry_report no encontrado en {out_dir_fin}")
        except Exception as exc:
            print(f"    ERROR STL finalista: {exc}")


# ---------------------------------------------------------------------------
# PASO 7: Reproducibilidad
# ---------------------------------------------------------------------------

def verificar_reproducibilidad(cfg: dict, seed: int = SEED):
    """Corre 2 veces con GEN=1 y seed fija; compara frentes.

    Suficiente para demostrar determinismo sin re-correr el barrido completo.
    """
    print(f"\n[PASO 7] Verificacion reproducibilidad (2x GEN=1, seed={seed})...")

    def make_algo():
        return NSGA2(
            pop_size=4,
            n_offsprings=4,
            sampling=FloatRandomSampling(),
            crossover=SBX(prob=0.9, eta=15),
            mutation=PM(eta=20),
            eliminate_duplicates=True,
        )

    Fs = []
    for run in [1, 2]:
        bridge_repro = f"{cfg['bridge_dir']}_repro{run}"
        cfg_r = dict(cfg, bridge_dir=bridge_repro)
        prob  = ProtectorProblemBeams1U(cfg_r)
        res   = minimize(prob, make_algo(), ("n_gen", 1), seed=seed, verbose=False)
        F = np.atleast_2d(res.F) if res.F is not None and len(res.F) > 0 else np.empty((0, 2))
        order = np.argsort(F[:, 0]) if len(F) > 0 else []
        F = F[order] if len(F) > 0 else F
        Fs.append(F)
        print(f"  Run {run}: {len(F)} soluciones  F={F[:3]}...")

    if len(Fs[0]) == 0 or len(Fs[1]) == 0:
        print("  REPRO: SKIP (frente vacio en al menos una corrida)")
        return None

    if Fs[0].shape != Fs[1].shape:
        print(f"  REPRO FAIL: shapes distintos {Fs[0].shape} vs {Fs[1].shape}")
        return False

    ok = np.allclose(Fs[0], Fs[1], rtol=1e-4, atol=1e-6)
    if ok:
        print("  REPRO PASS: frentes identicos (tol=1e-4 rel / 1e-6 abs)")
    else:
        diff = np.abs(Fs[0] - Fs[1])
        print(f"  REPRO FAIL: diferencia maxima {diff.max():.6g}")
    return ok


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

def _parse_args(argv=None):
    ap = argparse.ArgumentParser(description="NSGA-II beams CubeSat 1U")
    ap.add_argument("--acoplar-masa", action="store_true",
                    help="Suma la masa f1 del individuo a la del CubeSat en la "
                         "cadena de carga (m_total en v y Ec). Default: apagado.")
    ap.add_argument("--pop", type=int, default=None,
                    help="Fija pop (omite el dimensionado por sonda).")
    ap.add_argument("--gen", type=int, default=None,
                    help="Fija gen (omite el dimensionado por sonda).")
    ap.add_argument("--out-dir", default=None,
                    help=f"Carpeta de salida (default {OUT_DIR}).")
    ap.add_argument("--bridge-dir", default=None,
                    help="Carpeta del puente (default optim/bridge_beams_1U).")
    ap.add_argument("--umbral-desp-mm", type=float, default=None,
                    help="Filtro OPCIONAL: individuo con desp_peor > umbral se "
                         "penaliza como restriccion. Default: apagado.")
    ap.add_argument("--sin-repro", action="store_true",
                    help="Omite la verificacion de reproducibilidad (PASO 7).")
    return ap.parse_args(argv)


def main(argv=None):
    args = _parse_args(argv)
    out_dir_run = os.path.abspath(args.out_dir) if args.out_dir else OUT_DIR
    os.makedirs(out_dir_run, exist_ok=True)

    cfg = build_cfg_beams_1U(
        bridge_dir=(os.path.abspath(args.bridge_dir) if args.bridge_dir
                    else os.path.join(HERE, "bridge_beams_1U")),
        acoplar_masa=args.acoplar_masa,
        umbral_desp_mm=args.umbral_desp_mm,
    )

    print("=" * 72)
    print("RUN BEAMS 1U — NSGA-II CubeSat beams vs gyroide (apples-to-apples)")
    print(f"  caja={CAJA_1U} mm  (CubeSat 100x100x113.5 + 2.5mm/cara holgura)")
    print(f"  D_p={D_P_1U} m -> v~6.01 m/s, Ec~24.0 J (MISMO que gyroide 1U)")
    print(f"  voxel_print={VOXEL_PRINT} mm  boquilla={BOQUILLA} mm")
    print(f"  GrosorProtector: {GROSOR_RANGE} mm (MISMO que gyroide 1U)")
    print(f"  Seed: {SEED} (MISMA que gyroide 1U)")
    if args.acoplar_masa:
        print("  ACOPLAMIENTO MASA->CARGA: ON (m_total = m_CubeSat + masa_f1_individuo)")
    print(f"  Salida: {out_dir_run}")
    print("=" * 72)

    # -----------------------------------------------------------------------
    # PASO 1: Sonda de costo
    # -----------------------------------------------------------------------
    print("\n[PASO 1] Sonda de costo (graph-batch + PyNite 6-ori)...")
    t_ciclo, sonda_data = medir_costo_sonda(cfg)

    if t_ciclo is None:
        print(f"\n  BLOCKER: sonda fallo: {sonda_data}")
        print("  Verifica que dotnet y ProtectorApp.dll esten disponibles.")
        return

    if t_ciclo > PRESUPUESTO_MAX_CICLO_S:
        print(f"\n  ADVERTENCIA: t_ciclo={t_ciclo:.0f}s > {PRESUPUESTO_MAX_CICLO_S}s.")
        print("  El costo dominante es PyNite con muchos nodos.")
        print("  Ajuste: engrosar PasoCelda (menos nodos) antes de lanzar.")
        print("  Recomendacion: cambiar SONDA_PASO y PASO_RANGE a [12, 18] en run_beams_1U.py")
        print(f"  sonda_data: {json.dumps(sonda_data, indent=2, default=str)}")
        # No abortamos: lanzamos con pop/gen minimo y advertimos
        print("  Lanzando con pop=8, gen=3 (minimo aceptable).")

    # -----------------------------------------------------------------------
    # PASO 2: Dimensionar pop/gen
    # -----------------------------------------------------------------------
    pop, gen = dimensionar_pop_gen(t_ciclo)
    if args.pop is not None:
        pop = args.pop
    if args.gen is not None:
        gen = args.gen
    n_off    = pop
    est_min  = t_ciclo * pop * gen / 60.0

    print(f"\n[PASO 2] Presupuesto: t_ciclo={t_ciclo:.2f}s, pop={pop}, gen={gen}")
    print(f"  Estimacion total: ~{pop*gen} evals x {t_ciclo:.1f}s = ~{est_min:.0f} min")
    print(f"  (target <= 90 min = {PRESUPUESTO_TOTAL_S/60:.0f} min)")

    # -----------------------------------------------------------------------
    # PASO 3: NSGA-II
    # -----------------------------------------------------------------------
    print(f"\n[PASO 3] Lanzando NSGA-II beams 1U (pop={pop}, gen={gen}, seed={SEED})...")
    problem   = ProtectorProblemBeams1U(cfg)
    algorithm = NSGA2(
        pop_size=pop,
        n_offsprings=n_off,
        sampling=FloatRandomSampling(),
        crossover=SBX(prob=0.9, eta=15),
        mutation=PM(eta=20),
        eliminate_duplicates=True,
    )

    t0  = time.time()
    res = minimize(problem, algorithm, ("n_gen", gen), seed=SEED, verbose=True)
    dt  = time.time() - t0

    # -----------------------------------------------------------------------
    # PASO 4: Procesar frente
    # -----------------------------------------------------------------------
    nota_frente = "OK"
    if res.F is None or len(res.F) == 0:
        print("  ADVERTENCIA: frente vacio. Relajando restriccion boquilla y reintentando...")
        cfg2 = dict(cfg)
        cfg2["boquilla"] = cfg["boquilla"] / 2.0
        problem2 = ProtectorProblemBeams1U(cfg2)
        problem2.gen = 100
        res = minimize(problem2, algorithm, ("n_gen", gen), seed=SEED + 1, verbose=True)
        nota_frente = (f"Frente original vacio; reintentado con boquilla={cfg2['boquilla']}mm.")

    if res.F is None or len(res.F) == 0:
        print("  ERROR: frente sigue vacio. Reportar al orquestador.")
        n_frente = 0
        F_arr = X_arr = None
    else:
        F_arr = np.atleast_2d(res.F)
        X_arr = np.atleast_2d(res.X)
        order = np.argsort(F_arr[:, 0])
        F_arr, X_arr = F_arr[order], X_arr[order]
        n_frente = len(F_arr)

    print(f"\n  FRENTE PROVISIONAL: {n_frente} soluciones (masa = volumen analitico x densidad)")
    if F_arr is not None and n_frente > 0:
        print(f"  Masa analitica: [{F_arr[:,0].min():.3f}, {F_arr[:,0].max():.3f}] g")
        print(f"  Desplaz. max:   [{F_arr[:,1].min():.4f}, {F_arr[:,1].max():.4f}] mm")

    # -----------------------------------------------------------------------
    # PASO 5: Volumen exacto PicoGK para el frente final
    # -----------------------------------------------------------------------
    masas_exactas = []
    F_arr_exacto  = None

    if n_frente > 0 and F_arr is not None:
        print(f"\n[PASO 5] Recalculando volumen exacto PicoGK para {n_frente} soluciones del frente...")
        ids_frente = [f"fin_{i:03d}" for i in range(n_frente)]
        masas_exactas = recalcular_volumen_exacto(cfg, X_arr, out_dir_run, ids_frente)

        # Reemplazar masa en F_arr si se obtuvo exitosamente
        F_arr_exacto = F_arr.copy()
        n_exactos = 0
        for i, m_ex in enumerate(masas_exactas):
            if m_ex is not None:
                F_arr_exacto[i, 0] = m_ex
                n_exactos += 1
        print(f"  Masas exactas obtenidas: {n_exactos}/{n_frente}")
        if n_exactos > 0:
            print(f"  Masa EXACTA PicoGK: [{F_arr_exacto[:,0].min():.3f}, "
                  f"{F_arr_exacto[:,0].max():.3f}] g")

    # Usar masa exacta si disponible; si no, la analitica (fallback)
    F_final = F_arr_exacto if F_arr_exacto is not None else F_arr
    masa_base = "exacta_PicoGK" if (F_arr_exacto is not None and
                                     any(m is not None for m in masas_exactas)) else "analitica"

    # -----------------------------------------------------------------------
    # PASO 4 cont: CSV + PNG con masa final
    # -----------------------------------------------------------------------
    if n_frente > 0 and F_final is not None:
        print(f"\n[PASO 4 cont] Guardando resultados en {out_dir_run}...")

        # CSV — con masa exacta PicoGK
        csv_path = os.path.join(out_dir_run, "frente_pareto_beams_1U.csv")
        with open(csv_path, "w", newline="", encoding="utf-8") as cf:
            w = csv.writer(cf)
            cab = ["masa_g", "desplazamiento_mm",
                   "RadioVigaExterior", "RadioVigaInterior",
                   "PasoCelda", "GrosorProtector",
                   "base_masa"]
            if args.acoplar_masa:
                cab += ["masa_carga_g", "m_total_kg", "F_eq_N"]
            w.writerow(cab)
            for i in range(n_frente):
                base_i = "exacta" if (masas_exactas and masas_exactas[i] is not None) else "analitica"
                fila = [f"{F_final[i,0]:.6g}", f"{F_final[i,1]:.6g}",
                        *[f"{v:.4f}" for v in X_arr[i]],
                        base_i]
                if args.acoplar_masa:
                    m_c = float(F_arr[i, 0])   # masa analitica usada como f1 y en la carga
                    feq = F_eq_desde_grosor_mm(float(X_arr[i, 3]), D_p=D_P_1U,
                                               masa_protector_kg=m_c / 1000.0)
                    fila += [f"{m_c:.6g}", f"{1.33 + m_c/1000.0:.6g}", f"{feq:.6g}"]
                w.writerow(fila)
        print(f"  CSV: {csv_path}")

        # PNG
        png_path = os.path.join(out_dir_run, "frente_pareto_beams_1U.png")
        plt.figure(figsize=(9, 6))
        sc = plt.scatter(F_final[:, 0], F_final[:, 1],
                         c="tab:blue", s=80, zorder=3, label="Frente Pareto (beams 1U)")
        if n_frente > 1:
            plt.plot(F_final[:, 0], F_final[:, 1], c="tab:blue", alpha=0.4, zorder=2)

        # Anotaciones finalistas
        if n_frente >= 3:
            idx_rod = indice_rodilla(F_final[:n_frente], log_f2=True)
            for idx, lbl in [(0, "mas ligero"), (idx_rod, "rodilla"),
                             (n_frente - 1, "mas rigido")]:
                plt.annotate(lbl,
                             (F_final[idx, 0], F_final[idx, 1]),
                             textcoords="offset points", xytext=(6, 4),
                             fontsize=8, color="navy")
        elif n_frente > 0:
            plt.annotate("sol 0",
                         (F_final[0, 0], F_final[0, 1]),
                         textcoords="offset points", xytext=(6, 4),
                         fontsize=8, color="navy")

        plt.xlabel(f"Masa [g]  ({masa_base})  -> menos material")
        plt.ylabel("Desplazamiento max [mm]  (peor orientacion, 6-ori)  -> mas rigido")
        plt.title(f"Frente Pareto NSGA-II Beams — CubeSat 1U\n"
                  f"{n_frente} soluciones  seed={SEED}  pop={pop}  gen={gen}  "
                  f"D_p={D_P_1U}m  voxel_print={VOXEL_PRINT}mm")
        plt.grid(True, alpha=0.3)
        plt.legend(loc="upper right")
        plt.tight_layout()
        plt.savefig(png_path, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"  PNG: {png_path}")

        print(f"\n  FRENTE FINAL: {n_frente} soluciones  (t_NSGA2={dt:.1f}s)")
        print(f"  Masa [{masa_base}]: min={F_final[:,0].min():.3f}g  "
              f"max={F_final[:,0].max():.3f}g")
        print(f"  Desplaz. max: min={F_final[:,1].min():.4f}mm  "
              f"max={F_final[:,1].max():.4f}mm")

    # -----------------------------------------------------------------------
    # Meta JSON
    # -----------------------------------------------------------------------
    meta = {
        "descripcion": "Barrido NSGA-II beams CubeSat 1U — comparacion apples-to-apples con gyroide 1U",
        "seed":            SEED,
        "pop":             pop,
        "gen":             gen,
        "n_offsprings":    n_off,
        "tiempo_nsga2_s":  round(dt, 1),

        "costo_ciclo_s":   round(t_ciclo, 2) if t_ciclo else None,
        "justificacion_pop_gen": (
            f"t_ciclo={t_ciclo:.2f}s (graph-batch C# + PyNite 6-ori); "
            f"pop={pop}, gen={gen} -> ~{pop*gen} evals x {t_ciclo:.1f}s = "
            f"~{est_min:.0f} min (target <= 90 min). Minimo aceptable: pop=8, gen=3."
        ),
        "sonda_data": sonda_data,

        # Dominio — identico al gyroide 1U
        "caja_mm":         CAJA_1U,
        "nota_caja": (
            "CubeSat 1U = 100x100x113.5 mm + 2.5 mm/cara holgura = 105x105x118.5 mm. "
            "IDENTICO al gyroide 1U (apples-to-apples)."
        ),
        "voxel_print_mm":  VOXEL_PRINT,
        "boquilla_mm":     BOQUILLA,

        # Carga — identica al gyroide 1U
        "D_p_m":           D_P_1U,
        "nota_carga": (
            "D_p=1.10 m -> A=0.9503 m2, v=6.0118 m/s, Ec=24.034 J. "
            "IDENTICA a la carga del gyroide 1U (apples-to-apples). "
            "Cadena: impact_load.F_eq_desde_grosor_mm(grosor_mm, D_p=1.10)."
        ),
        "orientaciones": "6 ortogonales (+X,-X,+Y,-Y,+Z,-Z) — IDENTICAS al gyroide 1U",

        # Material
        "material_fuente": TPU.fuente,

        # Rangos de variables beams
        "rangos_variables": {
            "RadioVigaExterior_mm": RADIO_EXT_RANGE,
            "RadioVigaInterior_mm": RADIO_INT_RANGE,
            "PasoCelda_mm":         PASO_RANGE,
            "GrosorProtector_mm":   GROSOR_RANGE,
        },
        "nota_grosor_range": (
            "GrosorProtector [8, 16] mm — MISMO rango que gyroide 1U (apples-to-apples)."
        ),

        # Restricciones
        "restricciones": [
            "G0 = radioExt - radioInt <= 0  (radioExt < radioInt)",
            "G1 = boquilla - 2*radioExt <= 0  (2*radioExt >= boquilla=0.4mm, G12)",
            "G2 = 3*voxel_print - radioExt <= 0  (radioExt >= 3*0.6=1.8mm, G3)",
        ],

        # Resultados
        "n_frente":           n_frente,
        "nota_frente":        nota_frente,
        "base_volumen":       masa_base,
        "nota_base_volumen": (
            "Masa en bucle NSGA-II: volumen ANALITICO (frustum) * densidad_TPU (proxy monotono). "
            "Masa en frente final: volumen EXACTO PicoGK (CalculateProperties) * densidad_TPU "
            "— base identica al gyroide 1U. Si generate falla para alguna solucion, "
            "se usa la masa analitica y se marca 'analitica' en el CSV."
        ),

        # Comparacion con gyroide
        "comparacion_gyroide_1U": {
            "archivo_referencia": "optim/resultados_gyroide_1U/meta_gyroide_1U.json",
            "igualan": [
                "DimensionesCaja = [105, 105, 118.5] mm",
                "D_p = 1.10 m (v~6.01 m/s, Ec~24.0 J)",
                "6 orientaciones ortogonales",
                "GrosorProtector rango [8, 16] mm",
                "seed = 1",
                "base masa = volumen exacto PicoGK para el frente final",
                "material TPU (mismos E, nu, densidad)",
            ],
            "difieren": [
                "Variables: beams usa RadioVigaExterior/RadioVigaInterior/PasoCelda; "
                "gyroide usa EspesorParedExterior/EspesorParedInterior/TamanoCeldaGyroid",
                "Generador: beams=graph-batch (C# puro, ms); gyroide=PicoGK (s)",
                "FEM: beams=PyNite frame 3D; gyroide=SfePy FEM hexaedrico",
                "Restricciones: beams tiene G12 (2*rext>=boquilla); gyroide tiene boquilla-espExt",
            ],
        },

        # Limitaciones
        "limitacion_seccion_3_3": (
            "FEM lineal-cuasi-estatico (RFC §3.3): F_eq es PROXY para ORDENAR "
            "diseños por rigidez relativa. NO predice colapso dinamico, absorcion "
            "de impacto real ni g del CubeSat. Ver impact_load.py."
        ),
        "nota_pynite_vs_sfepy": (
            "PyNite frame 3D (beams) vs SfePy FEM hexaedrico (gyroide): "
            "ambos son proxies lineales-cuasi-estaticos para ranking. "
            "Los desplazamientos absolutos NO son directamente comparables entre si "
            "(modelos estructurales distintos), pero el ranking interno de cada frente "
            "es valido para comparar la 'rigidez relativa' de diseños del mismo tipo."
        ),
        "vars_beams": [
            "x[0]=RadioVigaExterior [mm]",
            "x[1]=RadioVigaInterior [mm]",
            "x[2]=PasoCelda         [mm]",
            "x[3]=GrosorProtector   [mm]",
        ],
    }

    meta["filtro_validez_beams"] = {
        "umbral_desp_mm": args.umbral_desp_mm,
        "n_invalidos": len(problem.invalidos),
        "nota": "opcional; None = apagado (comportamiento v1.0.0)",
    }
    meta["criterio_rodilla"] = ("punto mas cercano a la utopia normalizada, desplazamiento en log10 "
                                "(optim/seleccion_frente.py), no el indice n//2")
    if args.acoplar_masa:
        acop = {
            "acoplar_masa": True,
            "D_p_m": D_P_1U,
            "m_CubeSat_kg": 1.33,
            "masa_usada_en_carga": (
                "masa f1 del bucle = volumen ANALITICO (frustums) x densidad TPU; es la "
                "misma masa que NSGA-II usa como f1. La masa del CSV final es la EXACTA "
                "PicoGK (menor: el analitico sobreestima solapes) -> la F_eq aplicada es "
                "algo MAYOR que la que daria la masa exacta (sesgo conservador)."
            ),
            "formula": "m_total = m_CubeSat + m_protector; v = sqrt(2 m_total g/(rho Cd A)); "
                       "Ec = 0.5 m_total v^2; F_eq = Ec/s  (F_eq ~ m_total^2)",
        }
        if n_frente > 0 and F_arr is not None:
            filas = []
            for i in range(n_frente):
                m_c = float(F_arr[i, 0])
                gr  = float(X_arr[i, 3])
                feq = F_eq_desde_grosor_mm(gr, D_p=D_P_1U, masa_protector_kg=m_c / 1000.0)
                feq0 = F_eq_desde_grosor_mm(gr, D_p=D_P_1U)
                filas.append({
                    "masa_frente_g": round(float(F_final[i, 0]), 3),
                    "masa_carga_g": round(m_c, 3),
                    "m_total_kg": round(1.33 + m_c / 1000.0, 4),
                    "GrosorProtector_mm": round(gr, 4),
                    "F_eq_N": round(feq, 2),
                    "F_eq_sin_acoplar_N": round(feq0, 2),
                    "desplazamiento_mm": float(F_final[i, 1]),
                })
            acop["por_individuo_frente"] = filas
            acop["rango_F_eq_N"] = [min(f["F_eq_N"] for f in filas),
                                    max(f["F_eq_N"] for f in filas)]
            acop["rango_m_total_kg"] = [min(f["m_total_kg"] for f in filas),
                                        max(f["m_total_kg"] for f in filas)]
        meta["acoplamiento_masa"] = acop

    meta_path = os.path.join(out_dir_run, "meta_beams_1U.json")
    with open(meta_path, "w", encoding="utf-8") as mf:
        json.dump(meta, mf, indent=2, ensure_ascii=False)
    print(f"  meta: {meta_path}")

    print(f"\n  LIMITACION (RFC §3.3): proxy lineal -> ranking de rigidez, NO colapso.")
    print(f"  Seed fija={SEED}. Corrida determinista.")
    print(f"  Costo/ciclo medido: {t_ciclo:.2f}s  pop={pop}  gen={gen}")
    print(f"  Soluciones en frente: {n_frente}")
    print(f"  Base masa frente: {masa_base}")

    # -----------------------------------------------------------------------
    # PASO 6: STL finalistas
    # -----------------------------------------------------------------------
    if n_frente > 0 and F_final is not None:
        print("\n[PASO 6] Exportando STL de finalistas...")
        exportar_finalistas(cfg, F_final, X_arr, out_dir_run, n_frente)

    # -----------------------------------------------------------------------
    # PASO 7: Reproducibilidad
    # -----------------------------------------------------------------------
    repro_ok = (None if args.sin_repro
                else verificar_reproducibilidad(cfg, seed=SEED))

    # Actualizar meta con resultado de reproducibilidad
    meta["reproducibilidad"] = {
        "metodo":    "2x GEN=1 seed=1, compara frentes con np.allclose(rtol=1e-4, atol=1e-6)",
        "resultado": ("PASS" if repro_ok is True else
                      "FAIL" if repro_ok is False else
                      ("OMITIDA (--sin-repro)" if args.sin_repro else "SKIP (frente vacio)")),
    }
    with open(meta_path, "w", encoding="utf-8") as mf:
        json.dump(meta, mf, indent=2, ensure_ascii=False)

    print("\n" + "=" * 72)
    print("RESUMEN FINAL")
    print(f"  Frente Pareto: {n_frente} soluciones")
    if n_frente > 0 and F_final is not None:
        print(f"  Masa [{masa_base}]:  [{F_final[:,0].min():.3f}, {F_final[:,0].max():.3f}] g")
        print(f"  Desplaz. max:        [{F_final[:,1].min():.4f}, {F_final[:,1].max():.4f}] mm")
    print(f"  Costo/ciclo:  {t_ciclo:.2f}s  |  pop={pop}  gen={gen}  "
          f"~{pop*gen} evals  ~{est_min:.0f} min")
    print(f"  Reproducibilidad: {meta['reproducibilidad']['resultado']}")
    print(f"  CSV:  {os.path.join(out_dir_run, 'frente_pareto_beams_1U.csv')}")
    print(f"  PNG:  {os.path.join(out_dir_run, 'frente_pareto_beams_1U.png')}")
    print(f"  Meta: {meta_path}")
    print(f"  Gyroide ref: {os.path.join(HERE, 'resultados_gyroide_1U', 'meta_gyroide_1U.json')}")
    print("=" * 72)

    return n_frente


if __name__ == "__main__":
    main()
