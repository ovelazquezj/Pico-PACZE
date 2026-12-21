# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Barrido NSGA-II gyroide — CubeSat 1U real.

Parametriza run_gyroide.py / problem_gyroide.py para el dominio 1U:
  - Cavidad: 105 x 105 x 118.5 mm (CubeSat 100x100x113.5 + 2.5 mm/cara holgura)
  - Paracaidas: D_p=1.10 m (v=6.01 m/s, Ec=24.0 J a 1880 m s.n.m.)
  - ResolucionVoxel=0.6 mm  (EspExt_min=3*0.6=1.8 mm, guardrail B3)
  - PasoMallaVolumen=5.5 mm (malla hex ~10–40k hexaedros para dominio 1U)
  - Rangos ajustados al guardrail B3: espExt_min=1.8 mm
  - Seed FIJA=1 (reproducible)
  - ExportarStl=False en el bucle; True solo para finalistas (Paso 4)

RECONCILIACION PARACAIDAS (§D3):
  RFC-001 §3.1 cita v~6.0 m/s, Ec~23.9 J como objetivo.
  Con los defaults D_p=0.97, rho=1.013, m=1.33, Cd=0.75 se obtiene v=6.82 m/s, Ec=30.9 J.
  Para recuperar v~6.0 m/s se necesita D_p~1.10 m (A~0.95 m2).
  D_p=1.10 da: A=0.9503 m2, v=6.0118 m/s, Ec=24.034 J. <- implementado aqui.
  El default de impact_load.py (D_p=0.97) se ANULA pasando D_p=1.10 via kwargs
  a F_eq_desde_grosor_mm. Esto es ADITIVO: no rompe el demostrador 30^3.

PRESUPUESTO:
  Sonda pre-run mide t_ciclo; si > 180 s se reporta y aborta.
  pop=10, gen=4 -> ~40 evals. A 60 s/ciclo => 40 min.
  Minimo aceptable: pop=8, gen=3 (frente no vacio).

Salidas en optim/resultados_gyroide_1U/:
  frente_pareto_gyroide_1U.csv
  frente_pareto_gyroide_1U.png
  meta_gyroide_1U.json

LIMITACION (RFC §3.3): proxy cuasi-estatico; no predice colapso real.
NOTA LOCKING: SfePy Q1 hex con nu~0.48 puede tener error 15-35% vs analitico.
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

from impact_load import F_eq_desde_grosor_mm
from tpu_material import TPU
from seleccion_frente import indices_finalistas, indice_rodilla
from cs_run import run_cs

HERE = os.path.dirname(os.path.abspath(__file__))
_CS_DLL = os.path.join(HERE, "..", "ProtectorApp", "bin", "Release", "net9.0",
                       "ProtectorApp.dll")

# ---------------------------------------------------------------------------
# Parametros del dominio 1U
# ---------------------------------------------------------------------------
# Cavidad: CubeSat 1U = 100x100x113.5 mm + 2.5 mm/cara de holgura = 105x105x118.5 mm
CAJA_1U = [105.0, 105.0, 118.5]

# Paracaidas D_p=1.10 m para v~6.01 m/s (reconciliacion RFC §3.1)
D_P_1U = 1.10   # m

# ResolucionVoxel: 0.6 mm -> EspExt_min = 3*0.6 = 1.8 mm (guardrail B3)
VOXEL_1U = 0.6   # mm

# PasoMallaVolumen: 5.5 mm -> dominio (105+2*12)x(105+2*12)x(118.5+2*12) = 129x129x142.5 mm
# nx=ceil(129/5.5)=24, ny=24, nz=ceil(142.5/5.5)=26 -> max 24*24*26=14976 celdas candidatas
# Con porosidad gyroide ~40%, hexaedros efectivos ~6000. Tratable para SfePy.
PASO_MALLA_1U = 5.5  # mm

# Rangos de variables (ajustados para dominio 1U, guardrail B3: espExt >= 3*0.6=1.8)
ESP_EXT_RANGE = [1.8, 4.0]   # EspesorParedExterior [mm]
ESP_INT_RANGE = [3.0, 8.0]   # EspesorParedInterior [mm]
CELDA_RANGE   = [6.0, 14.0]  # TamanoCeldaGyroid    [mm]
GROSOR_RANGE  = [8.0, 16.0]  # GrosorProtector      [mm]

SEED = 1                     # seed fija
PRESUPUESTO_MAX_CICLO_S = 180  # 3 min — si supera, abortar el bucle

# Punto representativo para la sonda (especificado por la instruccion)
SONDA_PARAMS = {
    "grosor":  12.0,
    "celda":   10.0,
    "esp_ext":  2.0,
    "esp_int":  4.0,
}


def build_cfg_1U(acoplar_masa: bool = False, bridge_dir: str | None = None):
    """Configuracion del dominio 1U para problem_gyroide.ProtectorProblemGyroide."""
    return {
        "caja":         CAJA_1U,
        "boquilla":     0.4,          # mm — diametro boquilla FDM
        "voxel":        VOXEL_1U,
        "paso_malla":   PASO_MALLA_1U,
        "familia_tpms": "gyroid",
        "espExt":  ESP_EXT_RANGE,
        "espInt":  ESP_INT_RANGE,
        "celda":   CELDA_RANGE,
        "grosor":  GROSOR_RANGE,
        "bridge_dir": bridge_dir or os.path.join(HERE, "bridge_gyroide_1U"),
        "cs_cmd":     ["dotnet", _CS_DLL],
        "orientaciones": None,         # 6 ortogonales
        # Parametro extra: override D_p para impact_load (no en problem_gyroide —
        # se pasa directamente en la llamada a F_eq_desde_grosor_mm)
        "_D_p": D_P_1U,
        # Acoplamiento masa->carga (default False = comportamiento v1.0.0):
        # m_total = m_CubeSat + masa f1 del individuo (volumen bIsInside x densidad).
        "_acoplar_masa": acoplar_masa,
    }


# ---------------------------------------------------------------------------
# Problema pymoo 1U con D_p override
# ---------------------------------------------------------------------------

import numpy as np
from pymoo.core.problem import Problem
from evaluator_gyroide import evaluar_gyroide, UMBRAL_DESP_MM

_BIG = 1.0e9


class ProtectorProblemGyroide1U(Problem):
    """Analogo a ProtectorProblemGyroide con D_p override para 1U.

    Parametros identicos a ProtectorProblemGyroide excepto que usa
    cfg['_D_p'] para calcular F_eq_N con el paracaidas 1.10 m.
    """

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.gen = 0
        self.invalidos = []   # individuos descartados por el filtro de validez

        xl = np.array([cfg["espExt"][0], cfg["espInt"][0],
                       cfg["celda"][0],  cfg["grosor"][0]])
        xu = np.array([cfg["espExt"][1], cfg["espInt"][1],
                       cfg["celda"][1],  cfg["grosor"][1]])

        # G3 = filtro de validez (mecanismo, desplazamiento > UMBRAL_DESP_MM): 0 si
        # valido, 1 si no valido (con G<=0 factible, un valido no altera la CV).
        super().__init__(n_var=4, n_obj=2, n_ieq_constr=4, xl=xl, xu=xu)

    def _evaluate(self, X, out, *args, **kwargs):
        cfg       = self.cfg
        n         = X.shape[0]
        acoplar   = bool(cfg.get("_acoplar_masa", False))
        bridge    = cfg.get("bridge_dir", os.path.join(HERE, "bridge_gyroide_1U"))
        os.makedirs(bridge, exist_ok=True)

        cs_cmd   = cfg.get("cs_cmd", ["dotnet", _CS_DLL])
        familia  = cfg.get("familia_tpms", "gyroid")
        caja     = cfg.get("caja", CAJA_1U)
        boquilla = float(cfg.get("boquilla", 0.4))
        voxel    = float(cfg.get("voxel", VOXEL_1U))
        paso_m   = float(cfg.get("paso_malla", PASO_MALLA_1U))
        D_p      = float(cfg.get("_D_p", D_P_1U))
        orientaciones = cfg.get("orientaciones", None)

        F  = np.full((n, 2), _BIG, dtype=float)
        G  = np.zeros((n, 4), dtype=float)

        for k in range(n):
            esp_ext, esp_int, celda, grosor = (float(v) for v in X[k])

            # Restricciones geometricas (convencion pymoo: G<=0 factible)
            G[k, 0] = esp_ext - esp_int       # espExt < espInt
            G[k, 1] = boquilla - esp_ext      # espExt >= boquilla
            G[k, 2] = 3.0 * voxel - esp_ext  # espExt >= 3*voxel

            iid     = f"1U_g{self.gen:03d}_i{k:03d}"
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
                "FamiliaTPMS":          familia,
            }

            params_path = os.path.join(bridge, f"params_{iid}.json")
            out_dir_ind = os.path.join(bridge, iid)
            os.makedirs(out_dir_ind, exist_ok=True)

            with open(params_path, "w", encoding="utf-8") as pf:
                json.dump(params, pf, ensure_ascii=False)

            t_start = time.time()
            try:
                run_cs(
                    cs_cmd + ["gyroide", params_path, out_dir_ind],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=600,
                )
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
                print(f"  [1U g{self.gen} i{k}] dotnet fallo: {exc}")
                continue

            t_gen = time.time() - t_start

            rep_path = os.path.join(out_dir_ind, f"geometry_report_{iid}.json")
            if not os.path.exists(rep_path):
                print(f"  [1U g{self.gen} i{k}] geometry_report no encontrado")
                continue

            with open(rep_path, "r", encoding="utf-8") as rf:
                report = json.load(rf)

            if not report.get("ok", False):
                print(f"  [1U g{self.gen} i{k}] geometry_report.ok=False: "
                      f"{report.get('error','?')}")
                continue

            # Leer ms_render del report si existe
            ms_render = report.get("ms_render", None)

            # F_eq con D_p=1.10 m (override)
            try:
                if acoplar:
                    # Misma masa que f1: volumen del report (bIsInside) x densidad
                    m_prot_g = float(report["volumen_mm3"]) * TPU.densidad_g_mm3
                    F_eq_N = F_eq_desde_grosor_mm(grosor, D_p=D_p,
                                                  masa_protector_kg=m_prot_g / 1000.0)
                else:
                    F_eq_N = F_eq_desde_grosor_mm(grosor, D_p=D_p)
                masa_g, desp_max, det = evaluar_gyroide(
                    geometry_report_path=rep_path,
                    F_eq_N=F_eq_N,
                    grosor_protector_mm=grosor,
                    orientaciones=orientaciones,
                )
                t_total = time.time() - t_start
                n_hexas = det.get("n_hexas", "?")
                print(f"  [1U g{self.gen} i{k}] masa={masa_g:.3f}g "
                      f"desp={desp_max:.4f}mm F_eq={F_eq_N:.1f}N "
                      f"t_gen={t_gen:.1f}s t_total={t_total:.1f}s "
                      f"n_hexas={n_hexas} ms_render={ms_render} "
                      f"comp_caras={det.get('frac_componente_caras', float('nan')):.3f}")
                if not det.get("valido", True):
                    # Filtro de validez: penalizar como restriccion + objetivo _BIG
                    G[k, 3] = 1.0
                    print(f"  [1U g{self.gen} i{k}] NO VALIDO -> penalizado: "
                          f"{det.get('motivo_invalido')}")
                    self.invalidos.append({
                        "id": iid, "x": [esp_ext, esp_int, celda, grosor],
                        "masa_g": masa_g, "desp_peor_mm": desp_max,
                        "frac_componente_caras": det.get("frac_componente_caras"),
                        "motivo": det.get("motivo_invalido"),
                    })
                    continue
                F[k, 0] = masa_g
                F[k, 1] = desp_max
            except Exception as exc:
                print(f"  [1U g{self.gen} i{k}] FEM fallo: {exc}")

        out["F"] = F
        out["G"] = G
        self.gen += 1


# ---------------------------------------------------------------------------
# PASO 1: Sonda de costo
# ---------------------------------------------------------------------------

def medir_costo_sonda(cfg: dict) -> tuple:
    """Corre el individuo representativo especificado (grosor=12, celda=10, espExt=2, espInt=4).

    Returns (t_ciclo_s, report_data | error_str).
    """
    bridge   = cfg["bridge_dir"]
    os.makedirs(bridge, exist_ok=True)
    cs_cmd   = cfg["cs_cmd"]
    caja     = cfg["caja"]
    boquilla = cfg.get("boquilla", 0.4)
    voxel    = cfg["voxel"]
    paso_m   = cfg["paso_malla"]
    D_p      = cfg.get("_D_p", D_P_1U)
    acoplar  = bool(cfg.get("_acoplar_masa", False))

    p = SONDA_PARAMS
    iid = "sonda_1U"
    params = {
        "id":                   iid,
        "TipoGeometria":        "tpms_gyroid",
        "DimensionesCaja":      caja,
        "GrosorProtector":      p["grosor"],
        "GrosorProtector_mm":   p["grosor"],
        "TamanoCeldaGyroid":    p["celda"],
        "EspesorParedExterior": p["esp_ext"],
        "EspesorParedInterior": p["esp_int"],
        "ResolucionVoxel":      voxel,
        "PasoMallaVolumen":     paso_m,
        "DiametroBoquilla":     boquilla,
        "ExportarStl":          False,
        "FamiliaTPMS":          "gyroid",
    }

    params_path = os.path.join(bridge, f"params_{iid}.json")
    out_dir     = os.path.join(bridge, iid)
    os.makedirs(out_dir, exist_ok=True)

    with open(params_path, "w", encoding="utf-8") as f:
        json.dump(params, f, ensure_ascii=False)

    print(f"  Sonda: caja={caja}, voxel={voxel}mm, paso_malla={paso_m}mm")
    print(f"         grosor={p['grosor']}mm, celda={p['celda']}mm, "
          f"espExt={p['esp_ext']}mm, espInt={p['esp_int']}mm")

    t0 = time.time()
    try:
        run_cs(
            cs_cmd + ["gyroide", params_path, out_dir],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=600,
        )
    except Exception as exc:
        return None, str(exc)
    t_render = time.time() - t0

    rep_path = os.path.join(out_dir, f"geometry_report_{iid}.json")
    if not os.path.exists(rep_path):
        return None, f"geometry_report no encontrado: {rep_path}"

    with open(rep_path, "r", encoding="utf-8") as f:
        report = json.load(f)

    if not report.get("ok", False):
        return None, f"geometry_report.ok=False: {report.get('error','?')}"

    ms_render  = report.get("ms_render", None)
    n_celdas   = report.get("n_celdas_volumen", None)
    vol_mm3    = report.get("volumen_mm3", None)

    print(f"  -> render PicoGK: {ms_render} ms (t_subprocess={t_render:.1f}s)")
    print(f"  -> n_celdas_volumen={n_celdas}, volumen={vol_mm3:.1f} mm3")

    # FEM SfePy multi-orientacion
    t_fem0 = time.time()
    try:
        if acoplar:
            m_prot_g = float(report["volumen_mm3"]) * TPU.densidad_g_mm3
            F_eq_N = F_eq_desde_grosor_mm(p["grosor"], D_p=D_p,
                                          masa_protector_kg=m_prot_g / 1000.0)
        else:
            F_eq_N = F_eq_desde_grosor_mm(p["grosor"], D_p=D_p)
        masa_g, desp_max, det = evaluar_gyroide(
            geometry_report_path=rep_path,
            F_eq_N=F_eq_N,
            grosor_protector_mm=p["grosor"],
        )
        if not det.get("valido", True):
            print(f"  -> SONDA NO VALIDA (solo se usa para medir costo): "
                  f"{det.get('motivo_invalido')}")
        t_fem = time.time() - t_fem0
        print(f"  -> FEM SfePy 6-ori: {t_fem:.1f}s  masa={masa_g:.3f}g  desp_peor={desp_max:.4f}mm")
        print(f"  -> n_nodos={det['n_nodos']}, n_hexas={det['n_hexas']}")
        print(f"  -> orientacion peor: {det['orientacion_peor']}")
    except Exception as exc:
        t_fem = None
        print(f"  -> FEM fallo: {exc}")
        det = {}

    t_total = time.time() - t0
    print(f"  -> COSTO TOTAL CICLO: {t_total:.1f} s")

    data = {
        "ms_render":      ms_render,
        "t_render_s":     t_render,
        "t_fem_s":        t_fem,
        "t_ciclo_s":      t_total,
        "n_celdas_vol":   n_celdas,
        "volumen_mm3":    vol_mm3,
        "n_nodos":        det.get("n_nodos"),
        "n_hexas":        det.get("n_hexas"),
        "masa_g":         det.get("masa_g"),
        "desp_peor_mm":   det.get("desp_peor_mm"),
        "orientacion_peor": det.get("orientacion_peor"),
        "F_eq_N":         det.get("F_eq_N"),
        "valido":         det.get("valido"),
        "motivo_invalido": det.get("motivo_invalido"),
        "frac_componente_caras": det.get("frac_componente_caras"),
    }
    return t_total, data


# ---------------------------------------------------------------------------
# PASO 2: Dimensionar pop/gen
# ---------------------------------------------------------------------------

def dimensionar_pop_gen(t_ciclo_s: float) -> tuple[int, int]:
    """Elige pop/gen dentro del presupuesto ~75 min total.

    Restricciones:
      pop >= 8, gen >= 3 (frente no vacio minimo)
      pop * gen * t_ciclo <= 75 * 60 s = 4500 s
    Estrategia: maximizar pop (diversidad) dentro del presupuesto.
    """
    MAX_S = 75 * 60   # 4500 s
    # Intentar combinaciones razonables (descending by total evals)
    candidatos = [
        (12, 5), (10, 5), (10, 4), (10, 3), (8, 5), (8, 4), (8, 3),
    ]
    for pop, gen in candidatos:
        if pop * gen * t_ciclo_s <= MAX_S:
            return pop, gen
    # Si incluso 8*3 no cabe, volver al minimo y avisar
    return 8, 3


# ---------------------------------------------------------------------------
# PASO 3: NSGA-II 1U
# ---------------------------------------------------------------------------

def _parse_args(argv=None):
    ap = argparse.ArgumentParser(description="NSGA-II gyroide CubeSat 1U")
    ap.add_argument("--acoplar-masa", action="store_true",
                    help="Suma la masa f1 del individuo a la del CubeSat en la "
                         "cadena de carga (m_total en v y Ec). Default: apagado.")
    ap.add_argument("--pop", type=int, default=None,
                    help="Fija pop (omite el dimensionado por sonda).")
    ap.add_argument("--gen", type=int, default=None,
                    help="Fija gen (omite el dimensionado por sonda).")
    ap.add_argument("--out-dir", default=None,
                    help="Carpeta de salida (default optim/resultados_gyroide_1U).")
    ap.add_argument("--bridge-dir", default=None,
                    help="Carpeta del puente (default optim/bridge_gyroide_1U).")
    ap.add_argument("--sin-finalistas", action="store_true",
                    help="No exporta STL de finalistas (PASO 4).")
    return ap.parse_args(argv)


def main(argv=None):
    args = _parse_args(argv)
    cfg = build_cfg_1U(acoplar_masa=args.acoplar_masa,
                       bridge_dir=(os.path.abspath(args.bridge_dir)
                                   if args.bridge_dir else None))

    out_dir = (os.path.abspath(args.out_dir) if args.out_dir
               else os.path.join(HERE, "resultados_gyroide_1U"))
    os.makedirs(out_dir, exist_ok=True)

    print("=" * 72)
    print("RUN GYROIDE 1U — NSGA-II CubeSat real RFC-001 rev2")
    print(f"  caja={CAJA_1U} mm  (CubeSat 100x100x113.5 + 2.5mm/cara holgura)")
    print(f"  voxel={VOXEL_1U} mm  paso_malla={PASO_MALLA_1U} mm")
    print(f"  D_p={D_P_1U} m -> v~6.01 m/s, Ec~24.0 J (paracaidas reconciliado)")
    print(f"  bridge: {cfg['bridge_dir']}")
    if args.acoplar_masa:
        print("  ACOPLAMIENTO MASA->CARGA: ON (m_total = m_CubeSat + masa_f1_individuo)")
    print("=" * 72)

    # -----------------------------------------------------------------------
    # PASO 1: Sonda
    # -----------------------------------------------------------------------
    print("\n[PASO 1] Sonda de costo (individuo representativo)...")
    t_ciclo, sonda_data = medir_costo_sonda(cfg)

    if t_ciclo is None:
        print(f"\n  BLOCKER: sonda fallo: {sonda_data}")
        print("  Abortando. Verifica que dotnet y DLL esten disponibles.")
        return

    if t_ciclo > PRESUPUESTO_MAX_CICLO_S and args.pop is not None and args.gen is not None:
        print(f"\n  AVISO: {t_ciclo:.0f} s/ciclo > {PRESUPUESTO_MAX_CICLO_S} s, pero pop/gen "
              f"fijados por argumento: se continua (la sonda solo informa el costo).")
    elif t_ciclo > PRESUPUESTO_MAX_CICLO_S:
        print(f"\n  PRESUPUESTO EXCEDIDO: {t_ciclo:.0f} s/ciclo > {PRESUPUESTO_MAX_CICLO_S} s.")
        print("  Recomendacion: subir voxel y paso_malla antes de lanzar bucle.")
        print("  Ajustar VOXEL_1U y PASO_MALLA_1U en run_gyroide_1U.py y re-ejecutar.")
        print(f"  sonda_data: {json.dumps(sonda_data, indent=2, default=str)}")
        return

    # -----------------------------------------------------------------------
    # PASO 2: Dimensionar pop/gen
    # -----------------------------------------------------------------------
    pop, gen = dimensionar_pop_gen(t_ciclo)
    if args.pop is not None:
        pop = args.pop
    if args.gen is not None:
        gen = args.gen
    n_off = pop
    est_min = t_ciclo * pop * gen / 60.0

    print(f"\n[PASO 2] Presupuesto: t_ciclo={t_ciclo:.1f}s, pop={pop}, gen={gen}")
    print(f"  Estimacion total: ~{pop*gen} evals x {t_ciclo:.0f}s = ~{est_min:.0f} min")
    print(f"  (target <= 75 min)")

    print(f"\n[PASO 3] Lanzando NSGA-II 1U (pop={pop}, gen={gen}, seed={SEED})...")
    problem = ProtectorProblemGyroide1U(cfg)
    algorithm = NSGA2(
        pop_size=pop,
        n_offsprings=n_off,
        sampling=FloatRandomSampling(),
        crossover=SBX(prob=0.9, eta=15),
        mutation=PM(eta=20),
        eliminate_duplicates=True,
    )

    t0 = time.time()
    res = minimize(problem, algorithm, ("n_gen", gen), seed=SEED, verbose=True)
    dt = time.time() - t0

    # -----------------------------------------------------------------------
    # PASO 3 cont: Guardar resultados
    # -----------------------------------------------------------------------
    print(f"\n[PASO 3 cont] Guardando resultados en {out_dir}...")

    nota_frente = "OK"
    if res.F is None or len(res.F) == 0:
        print("  ADVERTENCIA: frente vacio. Reduciendo restriccion boquilla y reintentando...")
        cfg2 = dict(cfg)
        cfg2["boquilla"] = cfg["boquilla"] / 2.0
        problem2 = ProtectorProblemGyroide1U(cfg2)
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

        # CSV
        csv_path = os.path.join(out_dir, "frente_pareto_gyroide_1U.csv")
        with open(csv_path, "w", newline="", encoding="utf-8") as cf:
            w = csv.writer(cf)
            cab = ["masa_g", "desplazamiento_mm",
                   "EspesorParedExterior", "EspesorParedInterior",
                   "TamanoCeldaGyroid", "GrosorProtector"]
            if args.acoplar_masa:
                cab += ["m_total_kg", "F_eq_N"]
            w.writerow(cab)
            for i in range(n_frente):
                fila = [f"{F_arr[i,0]:.6g}", f"{F_arr[i,1]:.6g}",
                        *[f"{v:.4f}" for v in X_arr[i]]]
                if args.acoplar_masa:
                    feq = F_eq_desde_grosor_mm(float(X_arr[i, 3]), D_p=D_P_1U,
                                               masa_protector_kg=F_arr[i, 0] / 1000.0)
                    fila += [f"{1.33 + F_arr[i,0]/1000.0:.6g}", f"{feq:.6g}"]
                w.writerow(fila)
        print(f"  CSV: {csv_path}")

        # PNG
        png_path = os.path.join(out_dir, "frente_pareto_gyroide_1U.png")
        plt.figure(figsize=(8, 6))
        scatter = plt.scatter(F_arr[:, 0], F_arr[:, 1],
                              c="tab:orange", s=80, zorder=3, label="Frente Pareto")
        if n_frente > 1:
            plt.plot(F_arr[:, 0], F_arr[:, 1], c="tab:orange", alpha=0.4, zorder=2)
        # Marcar finalistas
        if n_frente >= 3:
            # Mas ligero, rodilla (mitad), mas rigido
            idx_rod = indice_rodilla(F_arr)
            for idx, lbl in [(0, "mas ligero"), (idx_rod, "rodilla"),
                             (n_frente-1, "mas rigido")]:
                plt.annotate(lbl,
                             (F_arr[idx, 0], F_arr[idx, 1]),
                             textcoords="offset points", xytext=(6, 4),
                             fontsize=8, color="navy")
        elif n_frente > 0:
            plt.annotate("sol 0",
                         (F_arr[0, 0], F_arr[0, 1]),
                         textcoords="offset points", xytext=(6, 4),
                         fontsize=8, color="navy")

        plt.xlabel("Masa [g]  (vol PicoGK x densidad TPU)  -> menos material")
        plt.ylabel("Desplazamiento max [mm]  (peor orientacion, 6-ori)  -> mas rigido")
        plt.title(f"Frente Pareto NSGA-II Gyroide — CubeSat 1U\n"
                  f"{n_frente} soluciones  seed={SEED}  pop={pop}  gen={gen}  "
                  f"voxel={VOXEL_1U}mm  paso={PASO_MALLA_1U}mm")
        plt.grid(True, alpha=0.3)
        plt.legend(loc="upper right")
        plt.tight_layout()
        plt.savefig(png_path, dpi=150, bbox_inches="tight")
        plt.close()
        print(f"  PNG: {png_path}")

        # Rango del frente
        print(f"\n  FRENTE: {n_frente} soluciones no dominadas (tiempo NSGA-II: {dt:.1f}s)")
        print(f"  Masa:          min={F_arr[:,0].min():.3f}g  max={F_arr[:,0].max():.3f}g")
        print(f"  Desplaz. max:  min={F_arr[:,1].min():.4f}mm  max={F_arr[:,1].max():.4f}mm")

    # meta.json
    meta = {
        # Identificacion de la corrida
        "descripcion":    "Barrido NSGA-II gyroide CubeSat 1U real",
        "seed":           SEED,
        "pop":            pop,
        "gen":            gen,
        "n_offsprings":   n_off,
        "tiempo_nsga2_s": round(dt, 1),

        # Costo medido
        "costo_ciclo_s":  round(t_ciclo, 1) if t_ciclo else None,
        "justificacion_pop_gen": (
            f"t_ciclo={t_ciclo:.1f}s; pop={pop}, gen={gen} -> "
            f"~{pop*gen} evals x {t_ciclo:.0f}s = ~{est_min:.0f} min "
            f"(target <=75 min). Minimo aceptable: pop=8, gen=3."
        ),
        "sonda_data":     sonda_data,

        # Dominio 1U
        "caja_mm":        CAJA_1U,
        "nota_caja": (
            "CubeSat 1U = 100x100x113.5 mm + 2.5 mm/cara holgura de amortiguacion "
            "= 105x105x118.5 mm (DimensionesCaja en el params.json)."
        ),
        "voxel_mm":       VOXEL_1U,
        "paso_malla_mm":  PASO_MALLA_1U,
        "familia_tpms":   "gyroid",

        # Paracaidas reconciliado
        "D_p_m":          D_P_1U,
        "reconciliacion_paracaidas": (
            "RFC-001 §3.1 objetivo: v~6.0 m/s, Ec~23.9 J. "
            "Con defaults D_p=0.97m (rho=1.013, m=1.33, Cd=0.75) "
            "se obtiene v=6.82 m/s, Ec=30.9 J — inconsistencia del RFC. "
            "Para v~6.0 m/s se necesita D_p~1.10 m (A~0.95 m2). "
            "D_p=1.10 da: A=0.9503 m2, v=6.0118 m/s, Ec=24.034 J. "
            "Implementado como override D_p=1.10 en F_eq_desde_grosor_mm. "
            "Default de impact_load.py (D_p=0.97) no fue modificado."
        ),

        # Material
        "material_fuente": TPU.fuente,

        # Rangos de variables
        "rangos_variables": {
            "EspesorParedExterior_mm": ESP_EXT_RANGE,
            "EspesorParedInterior_mm": ESP_INT_RANGE,
            "TamanoCeldaGyroid_mm":    CELDA_RANGE,
            "GrosorProtector_mm":      GROSOR_RANGE,
            "nota_espExt_min": (
                f"espExt_min={ESP_EXT_RANGE[0]} mm = 3*voxel = 3*{VOXEL_1U} mm "
                f"(guardrail B3; leccion del demostrador 30^3)."
            ),
        },

        # Restricciones
        "restricciones": [
            "G0 = espExt - espInt <= 0  (gradiente pared: ext < int)",
            "G1 = boquilla - espExt <= 0  (imprimibilidad: espExt >= 0.4mm)",
            "G2 = 3*voxel - espExt <= 0  (resolucion: espExt >= 3*0.6=1.8mm)",
        ],

        # Resultados
        "n_frente":    n_frente,
        "nota_frente": nota_frente,

        # Limitaciones declaradas
        "limitacion_seccion_3_3": (
            "FEM lineal-cuasi-estatico (RFC §3.3): F_eq es PROXY para ORDENAR "
            "disenos por rigidez relativa. NO predice colapso dinamico, absorcion "
            "de impacto real ni g del CubeSat. Ver impact_load.py."
        ),
        "nota_locking_seccion_5_3": (
            "SfePy Q1 hex presenta locking volumetrico para nu~0.48 (TPU). "
            "Con paso_malla=5.5mm el error vs analitico puede ser 15-35%; "
            "es sistematico y no cambia el orden relativo. "
            "RFC-001 rev2 §4.3 y §5.3."
        ),
        "vars_gyroide": [
            "x[0]=EspesorParedExterior [mm]",
            "x[1]=EspesorParedInterior [mm]",
            "x[2]=TamanoCeldaGyroid    [mm]",
            "x[3]=GrosorProtector      [mm]",
        ],
        "filtro_validez": {
            "regla": (f"individuo NO valido si desp_peor > {UMBRAL_DESP_MM:g} mm (mecanismo; SfePy "
                      f"devuelve 1e12-1e13 mm sin fallar). La conectividad por caras se "
                      f"registra como diagnostico, sin invalidar. "
                      f"Penalizacion: G3=1 (restriccion violada) y F=_BIG."),
            "n_invalidos": len(problem.invalidos),
            "invalidos": problem.invalidos,
        },
        "criterio_rodilla": ("punto mas cercano a la utopia normalizada "
                             "(optim/seleccion_frente.py), no el indice n//2"),
    }
    if args.acoplar_masa:
        acop = {
            "acoplar_masa": True,
            "D_p_m": D_P_1U,
            "m_CubeSat_kg": 1.33,
            "masa_usada_en_carga": ("masa f1 del individuo = volumen_mm3 del "
                                    "geometry_report (bIsInside 2 mm) x densidad TPU"),
            "formula": "m_total = m_CubeSat + m_protector; v = sqrt(2 m_total g/(rho Cd A)); "
                       "Ec = 0.5 m_total v^2; F_eq = Ec/s  (F_eq ~ m_total^2)",
        }
        if n_frente > 0 and F_arr is not None:
            filas = []
            for i in range(n_frente):
                gr = float(X_arr[i, 3])
                filas.append({
                    "masa_g": round(float(F_arr[i, 0]), 3),
                    "m_total_kg": round(1.33 + float(F_arr[i, 0]) / 1000.0, 4),
                    "GrosorProtector_mm": round(gr, 4),
                    "F_eq_N": round(F_eq_desde_grosor_mm(
                        gr, D_p=D_P_1U, masa_protector_kg=float(F_arr[i, 0]) / 1000.0), 2),
                    "F_eq_sin_acoplar_N": round(F_eq_desde_grosor_mm(gr, D_p=D_P_1U), 2),
                    "desplazamiento_mm": float(F_arr[i, 1]),
                })
            acop["por_individuo_frente"] = filas
            acop["rango_F_eq_N"] = [min(f["F_eq_N"] for f in filas),
                                    max(f["F_eq_N"] for f in filas)]
            acop["rango_m_total_kg"] = [min(f["m_total_kg"] for f in filas),
                                        max(f["m_total_kg"] for f in filas)]
        meta["acoplamiento_masa"] = acop

    meta_path = os.path.join(out_dir, "meta_gyroide_1U.json")
    with open(meta_path, "w", encoding="utf-8") as mf:
        json.dump(meta, mf, indent=2, ensure_ascii=False)
    print(f"  meta: {meta_path}")

    print("\n  LIMITACION (RFC §3.3): proxy lineal -> ranking de rigidez, NO colapso.")
    print(f"  Seed fija={SEED}. Corrida determinista (generador C# determinista).")
    print(f"  Costo/ciclo medido: {t_ciclo:.1f}s  pop={pop}  gen={gen}")
    print(f"  Soluciones en frente: {n_frente}")

    # -----------------------------------------------------------------------
    # PASO 4: Finalistas STL (2-3 representativos del frente)
    # -----------------------------------------------------------------------
    if n_frente > 0 and F_arr is not None and not args.sin_finalistas:
        print("\n[PASO 4] Exportando STL de finalistas...")
        exportar_finalistas(cfg, F_arr, X_arr, out_dir, n_frente)

    return n_frente


# ---------------------------------------------------------------------------
# PASO 4: Exportar finalistas STL
# ---------------------------------------------------------------------------

def exportar_finalistas(cfg, F_arr, X_arr, out_dir, n_frente):
    """Exporta STL para 2-3 representativos del frente con voxel G3-valido.

    voxel_stl = espExt / 3  (G3: ResolucionVoxel <= EspesorParedExterior/3)
    Nombre: {posicion_frente}_{masa_g:.0f}g_{desp:.3f}mm.stl
    """
    bridge  = cfg["bridge_dir"]
    cs_cmd  = cfg["cs_cmd"]
    caja    = cfg["caja"]
    boquilla = cfg.get("boquilla", 0.4)

    # Finalistas: mas ligero (0), rodilla (utopia normalizada), mas rigido (n-1)
    idxs = indices_finalistas(F_arr[:n_frente])

    print(f"  Exportando {len(idxs)} finalistas a {out_dir}/")

    for idx, pos_name in idxs:
        esp_ext, esp_int, celda, grosor = [float(v) for v in X_arr[idx]]
        masa_g   = F_arr[idx, 0]
        desp_mm  = F_arr[idx, 1]

        # voxel G3-valido: <= espExt/3 — usar FLOOR (no round) para no violar G3
        voxel_stl = math.floor((esp_ext / 3.0) * 100) / 100.0
        voxel_stl = max(voxel_stl, 0.1)  # minimo practico

        nombre = f"{pos_name}_{masa_g:.0f}g_{desp_mm:.3f}mm"
        iid    = f"final_{pos_name}"
        params = {
            "id":                   iid,
            "TipoGeometria":        "tpms_gyroid",
            "DimensionesCaja":      caja,
            "GrosorProtector":      grosor,
            "GrosorProtector_mm":   grosor,
            "TamanoCeldaGyroid":    celda,
            "EspesorParedExterior": esp_ext,
            "EspesorParedInterior": esp_int,
            "ResolucionVoxel":      voxel_stl,
            "PasoMallaVolumen":     cfg.get("paso_malla", PASO_MALLA_1U),
            "DiametroBoquilla":     boquilla,
            "ExportarStl":          True,
            "FamiliaTPMS":          "gyroid",
        }

        out_dir_fin = os.path.join(out_dir, f"stl_{nombre}")
        os.makedirs(out_dir_fin, exist_ok=True)
        params_path = os.path.join(out_dir_fin, f"params_{iid}.json")

        with open(params_path, "w", encoding="utf-8") as pf:
            json.dump(params, pf, ensure_ascii=False)

        print(f"  [{pos_name}] masa={masa_g:.1f}g desp={desp_mm:.4f}mm "
              f"espExt={esp_ext:.2f} voxel_stl={voxel_stl:.2f}mm ...")
        t0 = time.time()
        try:
            proc = run_cs(
                cs_cmd + ["gyroide", params_path, out_dir_fin],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=600,
            )
            dt = time.time() - t0
            stl_path = os.path.join(out_dir_fin, f"{iid}.stl")
            if os.path.exists(stl_path):
                size_mb = os.path.getsize(stl_path) / 1e6
                print(f"    STL: {stl_path}  ({size_mb:.1f} MB)  t={dt:.1f}s")
            else:
                # Intentar con el nombre alternativo del geometry_report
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
            print(f"    ERROR: {exc}")


# ---------------------------------------------------------------------------
# PASO 5: Reproducibilidad (verificacion rapida GEN=1)
# ---------------------------------------------------------------------------

def verificar_reproducibilidad(cfg, seed=SEED):
    """Corre 2 veces con GEN=1 y seed fija; compara frentes.

    Suficiente para demostrar determinismo sin re-correr el barrido completo.
    """
    print("\n[PASO 5] Verificacion reproducibilidad (2x GEN=1)...")

    algorithm_fn = lambda: NSGA2(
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
        prob  = ProtectorProblemGyroide1U(cfg_r)
        res   = minimize(prob, algorithm_fn(), ("n_gen", 1), seed=seed, verbose=False)
        F = np.atleast_2d(res.F) if res.F is not None and len(res.F) > 0 else np.empty((0, 2))
        order = np.argsort(F[:, 0]) if len(F) > 0 else []
        F = F[order] if len(F) > 0 else F
        Fs.append(F)
        print(f"  Run {run}: {len(F)} soluciones  F={F}")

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


if __name__ == "__main__":
    main()
