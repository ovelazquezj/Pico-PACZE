# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Driver NSGA-II headless para la ruta gyroide — RFC-001 rev2 §6.

Config por variables de entorno:
  POP   : int, tamano de la poblacion (default 4 para demostrador).
  GEN   : int, numero de generaciones (default 2 para demostrador).
  SEED  : int, semilla aleatoria (default 1, reproducible).
  NOFF  : int, descendientes por generacion (default igual a POP).

Antes de lanzar el NSGA-II, corre 1 individuo de prueba y reporta
el costo de ciclo (t_gen_C# + t_fem_SfePy) en segundos.

Salidas en optim/resultados_gyroide/:
  frente_pareto_gyroide.csv
  frente_pareto_gyroide.png
  meta_gyroide.json

CRITERIO RFC §8: frente NO vacio. Si al terminar el frente estuviera vacio,
se reduce la restriccion G2 (boquilla) a la mitad y se vuelve a intentar
(documentado en meta.json).

LIMITACION (RFC §3.3): proxy cuasi-estatico; no predice colapso real.
NOTA LOCKING (SfePy Q1 hex): documentada en fea_sfepy.py y en meta.json.
"""
import os
import sys
import json
import csv
import time
import subprocess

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

from problem_gyroide import ProtectorProblemGyroide
from impact_load import F_eq_desde_grosor_mm
from evaluator_gyroide import evaluar_gyroide
from tpu_material import TPU
from cs_run import run_cs

HERE = os.path.dirname(os.path.abspath(__file__))
_CS_DLL = os.path.join(HERE, "..", "ProtectorApp", "bin", "Release", "net9.0",
                       "ProtectorApp.dll")


def build_cfg(overrides=None):
    """Configuracion del demostrador (caja pequena, malla gruesa, costo bajo)."""
    cfg = {
        # Caja pequena para mantener el render PicoGK tratable
        "caja":         [float(x) for x in os.environ.get("CAJA", "30,30,30").split(",")],
        "boquilla":     0.4,     # mm — diametro boquilla FDM
        "voxel":        0.5,     # mm — ResolucionVoxel PicoGK
        "paso_malla":   4.0,     # mm — PasoMallaVolumen (malla SfePy gruesa)
        "familia_tpms": "gyroid",

        # Rangos de variables (demostrador acotado).
        # espExt_min >= 3*voxel = 3*0.5 = 1.5 mm (guardrail B3 del generador C#).
        # espInt_min > espExt_min (gradiente de pared).
        "espExt":  [1.5,  3.0],   # EspesorParedExterior [mm]  (>= 3*voxel=1.5)
        "espInt":  [2.0,  5.0],   # EspesorParedInterior [mm]  (> espExt)
        "celda":   [4.0, 10.0],   # TamanoCeldaGyroid    [mm]
        "grosor":  [6.0, 14.0],   # GrosorProtector      [mm]

        "bridge_dir": os.path.join(HERE, "bridge_gyroide"),
        "cs_cmd":     ["dotnet", _CS_DLL],
        "orientaciones": None,    # None = 6 ortogonales
    }
    if overrides:
        cfg.update(overrides)
    return cfg


def medir_costo_ciclo(cfg: dict) -> tuple[float, str]:
    """Corre 1 individuo de prueba y devuelve (t_total_s, ruta_report).

    Usa un punto fijo en el centro del espacio de variables.
    Devuelve (tiempo_s, ruta_report|None).
    """
    bridge   = cfg["bridge_dir"]
    os.makedirs(bridge, exist_ok=True)
    cs_cmd   = cfg["cs_cmd"]
    caja     = cfg["caja"]
    boquilla = cfg["boquilla"]
    voxel    = cfg["voxel"]
    paso_m   = cfg["paso_malla"]

    # Punto medio del espacio de variables
    esp_ext = (cfg["espExt"][0] + cfg["espExt"][1]) / 2.0
    esp_int = (cfg["espInt"][0] + cfg["espInt"][1]) / 2.0
    celda   = (cfg["celda"][0]  + cfg["celda"][1])  / 2.0
    grosor  = (cfg["grosor"][0] + cfg["grosor"][1]) / 2.0

    iid     = "probe_costo"
    params  = {
        "id":                   iid,
        "TipoGeometria":        "tpms_gyroid",
        "DimensionesCaja":      caja,
        "GrosorProtector":      grosor,
        "GrosorProtector_mm":   grosor,
        "TamanoCeldaGyroid":    celda,
        "EspesorParedExterior": esp_ext,
        "EspesorParedInterior": esp_int,
        "ResolucionVoxel":      voxel,
        "PasoMallaVolumen":     paso_m,
        "DiametroBoquilla":     boquilla,
        "ExportarStl":          False,
        "FamiliaTPMS":          cfg["familia_tpms"],
    }

    params_path = os.path.join(bridge, f"params_{iid}.json")
    out_dir     = os.path.join(bridge, iid)
    os.makedirs(out_dir, exist_ok=True)

    with open(params_path, "w", encoding="utf-8") as f:
        json.dump(params, f, ensure_ascii=False)

    t0 = time.time()
    try:
        run_cs(
            cs_cmd + ["gyroide", params_path, out_dir],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=300,
        )
    except Exception as exc:
        return None, str(exc)

    rep_path = os.path.join(out_dir, f"geometry_report_{iid}.json")
    if not os.path.exists(rep_path):
        return None, f"geometry_report no encontrado: {rep_path}"

    with open(rep_path, "r", encoding="utf-8") as f:
        report = json.load(f)

    if not report.get("ok", False):
        return None, "geometry_report.ok=False"

    try:
        F_eq_N = F_eq_desde_grosor_mm(grosor)
        masa_g, desp_max, det = evaluar_gyroide(
            geometry_report_path=rep_path,
            F_eq_N=F_eq_N,
            grosor_protector_mm=grosor,
        )
    except Exception as exc:
        return None, f"evaluar_gyroide fallo: {exc}"

    t_ciclo = time.time() - t0
    return t_ciclo, rep_path


def main():
    pop  = int(os.environ.get("POP", 4))
    gen  = int(os.environ.get("GEN", 2))
    seed = int(os.environ.get("SEED", 1))
    n_off = int(os.environ.get("NOFF", pop))

    cfg = build_cfg()

    out_dir = os.path.join(HERE, "resultados_gyroide")
    os.makedirs(out_dir, exist_ok=True)

    print("=" * 68)
    print("RUN GYROIDE — NSGA-II RFC-001 rev2")
    print(f"  pop={pop}, gen={gen}, n_off={n_off}, seed={seed}")
    print(f"  caja={cfg['caja']} mm, voxel={cfg['voxel']} mm, "
          f"paso_malla={cfg['paso_malla']} mm")
    print(f"  bridge: {cfg['bridge_dir']}")
    print("=" * 68)

    # --- Medir costo de 1 ciclo ANTES de lanzar NSGA-II ---
    print("\n[1/3] Midiendo costo de 1 ciclo generar+evaluar...")
    t_ciclo, probe_info = medir_costo_ciclo(cfg)

    if t_ciclo is None:
        print(f"  ADVERTENCIA: sonda de costo fallo: {probe_info}")
        print("  Se continua con el NSGA-II de todas formas.")
        costo_str = "N/A (sonda fallo)"
    else:
        print(f"  Costo 1 ciclo: {t_ciclo:.1f} s")
        print(f"  Estimacion total: ~{t_ciclo * pop * gen:.0f} s "
              f"({t_ciclo * pop * gen / 60:.1f} min)")
        costo_str = f"{t_ciclo:.1f} s"

    # --- NSGA-II ---
    print(f"\n[2/3] Lanzando NSGA-II (pop={pop}, gen={gen})...")
    problem = ProtectorProblemGyroide(cfg)
    algorithm = NSGA2(
        pop_size=pop,
        n_offsprings=n_off,
        sampling=FloatRandomSampling(),
        crossover=SBX(prob=0.9, eta=15),
        mutation=PM(eta=20),
        eliminate_duplicates=True,
    )

    t0 = time.time()
    res = minimize(problem, algorithm, ("n_gen", gen), seed=seed, verbose=True)
    dt = time.time() - t0

    # --- Guardar resultados ---
    print(f"\n[3/3] Guardando resultados en {out_dir}...")

    if res.F is None or len(res.F) == 0:
        print("  ADVERTENCIA: frente vacio. Reduciendo restriccion boquilla y reintentando...")
        cfg2 = dict(cfg)
        cfg2["boquilla"] = cfg["boquilla"] / 2.0
        problem2 = ProtectorProblemGyroide(cfg2)
        problem2.gen = 100  # offset para no pisar archivos del primer run
        res = minimize(problem2, algorithm, ("n_gen", gen), seed=seed + 1, verbose=True)
        nota_frente = (f"Frente original vacio; reintentado con boquilla={cfg2['boquilla']}mm. "
                       f"RFC §8: frente no vacio exigido.")
    else:
        nota_frente = "OK"

    if res.F is None or len(res.F) == 0:
        print("  ERROR: frente sigue vacio tras segundo intento. "
              "Revisar configuracion (rangos de vars, voxel, caja).")
        n_frente = 0
    else:
        F_arr = np.atleast_2d(res.F)
        X_arr = np.atleast_2d(res.X)
        order = np.argsort(F_arr[:, 0])
        F_arr, X_arr = F_arr[order], X_arr[order]
        n_frente = len(F_arr)

        # CSV
        csv_path = os.path.join(out_dir, "frente_pareto_gyroide.csv")
        with open(csv_path, "w", newline="", encoding="utf-8") as cf:
            w = csv.writer(cf)
            w.writerow(["masa_g", "desplazamiento_mm",
                        "EspesorParedExterior", "EspesorParedInterior",
                        "TamanoCeldaGyroid", "GrosorProtector"])
            for i in range(n_frente):
                w.writerow([f"{F_arr[i,0]:.6g}", f"{F_arr[i,1]:.6g}",
                            *[f"{v:.4f}" for v in X_arr[i]]])

        # PNG
        png_path = os.path.join(out_dir, "frente_pareto_gyroide.png")
        plt.figure(figsize=(7, 5))
        plt.scatter(F_arr[:, 0], F_arr[:, 1], c="tab:orange", s=60, zorder=3)
        if n_frente > 1:
            plt.plot(F_arr[:, 0], F_arr[:, 1], c="tab:orange", alpha=0.4, zorder=2)
        plt.xlabel("Masa [g]  (volumen PicoGK x densidad TPU)  -> menos material")
        plt.ylabel("Desplazamiento max [mm]  (peor orientacion)  -> mas rigido")
        plt.title(f"Frente Pareto NSGA-II Gyroide — {n_frente} sol. "
                  f"(seed={seed}, pop={pop}, gen={gen})")
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(png_path, dpi=130, bbox_inches="tight")
        plt.close()
        print(f"  PNG: {png_path}")

        print(f"\n  FRENTE: {n_frente} soluciones no dominadas (tiempo {dt:.1f}s)")

    # meta.json
    meta = {
        "n_frente":           n_frente,
        "seed":               seed,
        "pop":                pop,
        "gen":                gen,
        "n_offsprings":       n_off,
        "tiempo_total_s":     round(dt, 1),
        "costo_ciclo_s":      costo_str,
        "caja_mm":            cfg["caja"],
        "voxel_mm":           cfg["voxel"],
        "paso_malla_mm":      cfg["paso_malla"],
        "familia_tpms":       cfg["familia_tpms"],
        "material_fuente":    TPU.fuente,
        "nota_frente":        nota_frente,
        "limitacion_proxy": (
            "FEM lineal-cuasi-estatico (RFC §3.3): F_eq es proxy para ORDENAR "
            "disenos por rigidez relativa. NO predice colapso dinamico, absorcion "
            "de impacto real ni g del CubeSat. Ver impact_load.py."
        ),
        "nota_locking": (
            "SfePy Q1 hex presenta locking volumetrico para nu~0.5 (TPU). "
            "Con malla gruesa (paso_malla=4mm) el error vs analitico puede ser 15-35%; "
            "es sistematico y no cambia el orden relativo de los disenos. "
            "Ver fea_sfepy.py y calib_validacion.py para tabla de errores. "
            "RFC-001 rev2 §4.3 y §5.3."
        ),
        "vars_gyroide": [
            "x[0]=EspesorParedExterior [mm]",
            "x[1]=EspesorParedInterior [mm]",
            "x[2]=TamanoCeldaGyroid    [mm]",
            "x[3]=GrosorProtector      [mm]",
        ],
        "restricciones": [
            "G0 = espExt - espInt <= 0  (gradiente de pared: ext < int)",
            "G1 = boquilla - espExt <= 0  (imprimibilidad: espExt >= boquilla)",
            "G2 = 3*voxel - espExt <= 0  (resolucion: espExt >= 3*voxel)",
        ],
    }
    meta_path = os.path.join(out_dir, "meta_gyroide.json")
    with open(meta_path, "w", encoding="utf-8") as mf:
        json.dump(meta, mf, indent=2, ensure_ascii=False)
    print(f"  meta: {meta_path}")

    print("\n  LIMITACION (RFC §3.3): proxy lineal -> ranking de rigidez, "
          "NO colapso por impacto.")
    print(f"  Costo/ciclo medido: {costo_str}")
    print(f"  Soluciones en frente: {n_frente}")

    return n_frente


if __name__ == "__main__":
    main()
