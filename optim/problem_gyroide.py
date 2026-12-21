# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Problema pymoo para la ruta gyroide — RFC-001 rev2 §4.2 + §6.

Analogo a problem.py pero para tpms_gyroid. NSGA-II minimiza:
  f1 = masa_g      (volumen PicoGK via geometry_report x densidad TPU)
  f2 = desp_max_mm (SfePy, peor orientacion)

Variables de decision (n_var=4):
  x[0] = EspesorParedExterior  [mm]
  x[1] = EspesorParedInterior  [mm]
  x[2] = TamanoCeldaGyroid     [mm]
  x[3] = GrosorProtector       [mm]

Restricciones (n_ieq_constr=3, convencion pymoo: G <= 0 es factible):
  G0 = espExt - espInt         <= 0   (espExt < espInt, gradiente de pared)
  G1 = boquilla - espExt       <= 0   (espExt >= boquilla, imprimibilidad)
  G2 = 3*voxel - espExt        <= 0   (voxel <= espExt/3, resolucion FDM)

COSTO: cada individuo llama dotnet (render PicoGK) + SfePy multi-orientacion.
Para el DEMOSTRADOR se usa caja pequena (30x30x30 mm), PasoMallaVolumen grueso
(4 mm) y ResolucionVoxel 0.5 mm para mantener el costo tratable (~10-40 s/ind).
Registra el tiempo en detalle por individuo.

LIMITACION (RFC §3.3): proxy cuasi-estatico; no predice colapso real.
"""
import os
import sys
import json
import subprocess
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from pymoo.core.problem import Problem
from evaluator_gyroide import evaluar_gyroide
from impact_load import F_eq_desde_grosor_mm
from tpu_material import TPU
from cs_run import run_cs

_BIG = 1.0e9   # penalizacion para individuos invalidos / FEM fallido

HERE = os.path.dirname(os.path.abspath(__file__))
_CS_DLL = os.path.join(HERE, "..", "ProtectorApp", "bin", "Release", "net9.0",
                       "ProtectorApp.dll")


def _default_cs_cmd():
    return ["dotnet", _CS_DLL]


class ProtectorProblemGyroide(Problem):
    """Problema pymoo para optimizacion de la ruta gyroide (tpms_gyroid).

    Parametros de cfg:
      caja          : [lx, ly, lz] mm — dimensiones de la cavidad del CubeSat.
      boquilla      : float mm — diametro de boquilla de impresion.
      voxel         : float mm — resolucion de voxel PicoGK (afecta G2 y calidad).
      paso_malla    : float mm — PasoMallaVolumen para la malla hexaedrica SfePy.
      espExt        : [min, max] mm — rango EspesorParedExterior.
      espInt        : [min, max] mm — rango EspesorParedInterior.
      celda         : [min, max] mm — rango TamanoCeldaGyroid.
      grosor        : [min, max] mm — rango GrosorProtector.
      bridge_dir    : str — directorio para archivos de puente JSON.
      cs_cmd        : lista — comando dotnet (defecto: ['dotnet', <dll_path>]).
      familia_tpms  : str — FamiliaTPMS, default 'gyroid'.
      orientaciones : list[str]|None — orientaciones FEM, None=6 ortogonales.
    """

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.gen = 0

        xl = np.array([
            cfg["espExt"][0],
            cfg["espInt"][0],
            cfg["celda"][0],
            cfg["grosor"][0],
        ])
        xu = np.array([
            cfg["espExt"][1],
            cfg["espInt"][1],
            cfg["celda"][1],
            cfg["grosor"][1],
        ])

        super().__init__(
            n_var=4,
            n_obj=2,
            n_ieq_constr=3,
            xl=xl,
            xu=xu,
        )

    def _evaluate(self, X, out, *args, **kwargs):
        cfg      = self.cfg
        n        = X.shape[0]
        bridge   = cfg.get("bridge_dir", os.path.join(HERE, "bridge_gyroide"))
        os.makedirs(bridge, exist_ok=True)

        cs_cmd  = cfg.get("cs_cmd", _default_cs_cmd())
        familia = cfg.get("familia_tpms", "gyroid")
        caja    = cfg.get("caja", [30.0, 30.0, 30.0])
        boquilla = float(cfg.get("boquilla", 0.4))
        voxel    = float(cfg.get("voxel", 0.5))
        paso_m   = float(cfg.get("paso_malla", 4.0))
        orientaciones = cfg.get("orientaciones", None)

        F  = np.full((n, 2), _BIG, dtype=float)
        G  = np.zeros((n, 3), dtype=float)

        for k in range(n):
            esp_ext, esp_int, celda, grosor = (float(v) for v in X[k])

            # Restricciones geometricas (calculo previo al FEM)
            G[k, 0] = esp_ext - esp_int        # espExt < espInt
            G[k, 1] = boquilla - esp_ext       # espExt >= boquilla
            G[k, 2] = 3.0 * voxel - esp_ext   # espExt >= 3*voxel

            iid      = f"g{self.gen:03d}_i{k:03d}"
            params   = {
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

            params_path  = os.path.join(bridge, f"params_{iid}.json")
            out_dir_ind  = os.path.join(bridge, iid)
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
                    timeout=300,
                )
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
                # Generador fallo: mantener penalizacion
                print(f"  [g{self.gen} i{k}] dotnet fallo: {exc}")
                continue

            t_gen = time.time() - t_start

            # Leer geometry_report
            rep_path = os.path.join(out_dir_ind, f"geometry_report_{iid}.json")
            if not os.path.exists(rep_path):
                print(f"  [g{self.gen} i{k}] geometry_report no encontrado: {rep_path}")
                continue

            with open(rep_path, "r", encoding="utf-8") as rf:
                report = json.load(rf)

            if not report.get("ok", False):
                print(f"  [g{self.gen} i{k}] geometry_report.ok=False")
                continue

            # Evaluar con SfePy (multi-orientacion)
            try:
                F_eq_N = F_eq_desde_grosor_mm(grosor)
                masa_g, desp_max, _ = evaluar_gyroide(
                    geometry_report_path=rep_path,
                    F_eq_N=F_eq_N,
                    grosor_protector_mm=grosor,
                    orientaciones=orientaciones,
                )
                t_total = time.time() - t_start
                print(f"  [g{self.gen} i{k}] masa={masa_g:.3f}g desp={desp_max:.4f}mm "
                      f"t_gen={t_gen:.1f}s t_total={t_total:.1f}s")
                F[k, 0] = masa_g
                F[k, 1] = desp_max
            except Exception as exc:
                print(f"  [g{self.gen} i{k}] FEM fallo: {exc}")

        out["F"] = F
        out["G"] = G
        self.gen += 1
