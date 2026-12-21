# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Problema pymoo NSGA-II beams — CubeSat 1U (comparacion apples-to-apples con gyroide).

Parametros identicos al gyroide 1U (run_gyroide_1U.py):
  - Dominio: DimensionesCaja = [105, 105, 118.5] mm (CubeSat 100x100x113.5 + 2.5mm/cara)
  - Carga: F_eq con D_p=1.10 m (v~6.01 m/s, Ec~24.0 J) — MISMO que gyroide 1U
  - Orientaciones: 6 ortogonales peor-caso — MISMAS que gyroide 1U
  - GrosorProtector: [8, 16] mm — MISMO rango que gyroide 1U
  - Seed: 1 — MISMA que gyroide 1U

Diferencias vs gyroide:
  - Variables: RadioVigaExterior, RadioVigaInterior, PasoCelda, GrosorProtector
    (en lugar de EspExt, EspInt, CeldaGyroid, Grosor)
  - Generador: graph-batch (C# puro, sin PicoGK) — MUCHO mas rapido que gyroide
  - FEM: evaluator_beams_mo.desplazamiento_max_mo (frame FEM PyNite 3D) —
    IGUAL que el evaluador que usa el gyroide (6 orientaciones, misma F_eq)
  - Restricciones beams (G): radioExt < radioInt, 2*radioExt >= boquilla, voxel <= radioExt/3

Estrategia de costo:
  - Bucle: graph-batch (milisegundos por generacion en C#) + PyNite 6-orientacion
  - Post-proceso: volumen exacto PicoGK (generate) solo para el frente final

RESTRICCIONES (convencion pymoo: G <= 0 es factible):
  G[0] = radioExt - radioInt            <= 0   (radioExt < radioInt)
  G[1] = boquilla - 2*radioExt          <= 0   (2*radioExt >= boquilla, G12)
  G[2] = 3*voxel_print - radioExt       <= 0   (radioExt >= 3*voxel, G3)

LIMITACION (RFC §3.3, declarada):
  FEM lineal-cuasi-estatico. F_eq ORDENA diseños por rigidez relativa,
  NO predice colapso dinamico, absorcion de impacto real ni g del CubeSat.
"""
import os
import sys
import json
import math
import subprocess
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from pymoo.core.problem import Problem

from evaluator_beams_mo import desplazamiento_max_mo
from evaluator import cargar_grafo, volumen_analitico_mm3
from impact_load import F_eq_desde_grosor_mm
from tpu_material import TPU
from cs_run import run_cs

_BIG = 1.0e9   # penalizacion para individuos invalidos / FEM fallido

HERE = os.path.dirname(os.path.abspath(__file__))
_CS_DLL = os.path.join(HERE, "..", "ProtectorApp", "bin", "Release", "net9.0",
                       "ProtectorApp.dll")

# ---------------------------------------------------------------------------
# Parametros del dominio 1U — IDENTICOS al gyroide 1U
# ---------------------------------------------------------------------------
CAJA_1U      = [105.0, 105.0, 118.5]   # mm — CubeSat 100x100x113.5 + 2.5mm/cara
D_P_1U       = 1.10                    # m  — D_p reconciliado (v~6.01 m/s, Ec~24.0 J)
VOXEL_PRINT  = 0.6                     # mm — resolucion impresion (guardrail G3 beams)
BOQUILLA     = 0.4                     # mm — diametro boquilla FDM (guardrail G12)

# Rangos de variables beams 1U
# RadioVigaExterior: min = 3*voxel_print = 3*0.6 = 1.8 / 3 = 0.6 (G3: radioExt >= 3*voxel?
#   NO: G3 para beams es radioExt >= 3*voxel_print (no dividido 3)
#   Revisando problem.py: G[2] = 3*voxel_print - radioExt <= 0 -> radioExt >= 3*0.6 = 1.8 mm
#   Pero el SRS dice ResolucionVoxel <= RadioVigaExterior/3 -> lo mismo expresado distinto.
# Para el dominio 1U usamos rangos razonables para una lattice 105x105x118.5:
RADIO_EXT_RANGE = [0.6, 2.5]    # mm — RadioVigaExterior
RADIO_INT_RANGE = [1.5, 5.0]    # mm — RadioVigaInterior
PASO_RANGE      = [8.0, 14.0]   # mm — PasoCelda (engrosa si PyNite es lento)
GROSOR_RANGE    = [8.0, 16.0]   # mm — GrosorProtector (MISMO que gyroide 1U)


class ProtectorProblemBeams1U(Problem):
    """NSGA-II beams CubeSat 1U — comparacion manzanas-contra-manzanas con gyroide 1U.

    Variables (n_var=4):
      x[0] = RadioVigaExterior  [mm]
      x[1] = RadioVigaInterior  [mm]
      x[2] = PasoCelda          [mm]
      x[3] = GrosorProtector    [mm]

    Objetivos (n_obj=2):
      F[0] = masa_g   (volumen analitico * densidad_TPU) — minimizar
      F[1] = desp_max [mm] (peor orientacion 6-ori)      — minimizar

    Restricciones (n_ieq_constr=3, G<=0 factible):
      G[0] = radioExt - radioInt           <= 0
      G[1] = boquilla - 2*radioExt         <= 0
      G[2] = 3*voxel_print - radioExt      <= 0
    """

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.gen = 0

        xl = np.array([cfg["radioExt"][0], cfg["radioInt"][0],
                       cfg["paso"][0],     cfg["grosor"][0]])
        xu = np.array([cfg["radioExt"][1], cfg["radioInt"][1],
                       cfg["paso"][1],     cfg["grosor"][1]])

        self.invalidos = []   # descartados por el umbral de desplazamiento (opcional)
        # G3 = umbral de desplazamiento OPCIONAL (cfg['_umbral_desp_mm'], default
        # None = apagado). Con G3=0 un individuo valido no altera la CV.
        super().__init__(n_var=4, n_obj=2, n_ieq_constr=4, xl=xl, xu=xu)

    def _evaluate(self, X, out, *args, **kwargs):
        cfg       = self.cfg
        n         = X.shape[0]
        bridge    = cfg["bridge_dir"]
        os.makedirs(bridge, exist_ok=True)

        cs_cmd      = cfg.get("cs_cmd", ["dotnet", _CS_DLL])
        caja        = cfg.get("caja", CAJA_1U)
        boquilla    = float(cfg.get("boquilla", BOQUILLA))
        voxel_print = float(cfg.get("voxel_print", VOXEL_PRINT))
        D_p         = float(cfg.get("_D_p", D_P_1U))
        orientaciones = cfg.get("orientaciones", None)   # None = 6 ortogonales
        topologia   = cfg.get("topologia", "ortogonal")
        # Acoplamiento masa->carga (opcional; default False = comportamiento v1.0.0).
        # Si True, la masa f1 del individuo (analitica, la misma del bucle) se suma
        # a la del CubeSat en la cadena de carga: m_total = m_CubeSat + m_protector.
        acoplar_masa = bool(cfg.get("_acoplar_masa", False))
        umbral_desp  = cfg.get("_umbral_desp_mm", None)

        # 1) Construir batch para esta generacion
        ids, batch = [], []
        for k in range(n):
            rext, rint, paso, grosor = (float(v) for v in X[k])
            iid = f"b1U_g{self.gen:03d}_i{k:03d}"
            ids.append(iid)
            # ResolucionVoxel para el batch JSON: DEBE satisfacer G3 en C#
            # (CalcularGrafo valida: voxel <= rext/3, aunque graph-batch no voxeliza).
            # Usamos min(voxel_print, floor(rext/3*1000)/1000) para que individuos
            # con rext pequeño no sean rechazados por C# antes de llegar a pymoo G[2].
            # La restriccion G[2] de pymoo sigue usando voxel_print como referencia
            # de impresion real (para rankear y penalizar infactibles).
            voxel_batch = min(voxel_print,
                              math.floor(rext / 3.0 * 1000) / 1000.0)
            voxel_batch = max(voxel_batch, 0.05)  # minimo practico
            batch.append({
                "id":                 iid,
                "RadioVigaExterior":  rext,
                "RadioVigaInterior":  rint,
                "PasoCelda":          paso,
                "GrosorProtector":    grosor,
                "ResolucionVoxel":    voxel_batch,
                "DimensionesCaja":    caja,
                "DiametroBoquilla":   boquilla,
                "ExportarStl":        False,
                "Topologia":          topologia,
                "FormaMacro":         "caja",
            })

        batch_path = os.path.join(bridge, f"batch_g{self.gen:03d}.json")
        with open(batch_path, "w", encoding="utf-8") as f:
            json.dump(batch, f, ensure_ascii=False)

        # 2) graph-batch: C# puro, sin PicoGK, rapido (milisegundos toda la generacion)
        t_graph_start = time.time()
        try:
            run_cs(
                cs_cmd + ["graph-batch", batch_path, bridge],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=120,
            )
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            print(f"  [beams 1U gen {self.gen}] graph-batch fallo: {exc}")
            out["F"] = np.full((n, 2), _BIG, dtype=float)
            out["G"] = np.zeros((n, 4), dtype=float)
            self.gen += 1
            return
        t_graph = time.time() - t_graph_start

        # 3) Objetivos + restricciones por individuo
        F = np.full((n, 2), _BIG, dtype=float)
        G = np.zeros((n, 4), dtype=float)

        for k, iid in enumerate(ids):
            rext, rint, paso, grosor = (float(v) for v in X[k])

            # Restricciones geometricas (convencion pymoo: G<=0 factible)
            G[k, 0] = rext - rint                        # radioExt < radioInt
            G[k, 1] = boquilla - 2.0 * rext             # 2*radioExt >= boquilla (G12)
            G[k, 2] = 3.0 * voxel_print - rext          # radioExt >= 3*voxel (G3)

            rep_path   = os.path.join(bridge, f"geometry_report_{iid}.json")
            graph_path = os.path.join(bridge, f"lattice_graph_{iid}.json")

            ok_gen = False
            if os.path.exists(rep_path):
                with open(rep_path, encoding="utf-8") as f:
                    ok_gen = json.load(f).get("ok", False)

            if ok_gen and os.path.exists(graph_path):
                try:
                    g = cargar_grafo(graph_path)

                    # f1: masa (volumen analitico * densidad)
                    vol  = volumen_analitico_mm3(g)
                    masa = vol * TPU.densidad_g_mm3

                    # f2: desplazamiento peor caso (6 orientaciones, F_eq con D_p=1.10)
                    if acoplar_masa:
                        F_eq_N = F_eq_desde_grosor_mm(
                            grosor, D_p=D_p, masa_protector_kg=masa / 1000.0)
                    else:
                        F_eq_N = F_eq_desde_grosor_mm(grosor, D_p=D_p)
                    peor_desp, resultados, ori_peor = desplazamiento_max_mo(
                        g, F_eq_N, orientaciones
                    )

                    if umbral_desp is not None and not (peor_desp <= float(umbral_desp)):
                        G[k, 3] = 1.0
                        self.invalidos.append({"id": iid, "masa_g": masa,
                                               "desp_peor_mm": peor_desp})
                        print(f"  [b1U g{self.gen} i{k}] NO VALIDO: desp={peor_desp:.4g}mm "
                              f"> umbral {umbral_desp} mm -> penalizado")
                        continue
                    F[k, 0] = masa
                    F[k, 1] = peor_desp

                    n_nodos = len(g["nodos"])
                    n_vigas = len(g["vigas"])
                    print(f"  [b1U g{self.gen} i{k}] masa={masa:.3f}g "
                          f"desp={peor_desp:.4f}mm ori_peor={ori_peor} "
                          f"n_nodos={n_nodos} n_vigas={n_vigas} "
                          f"t_graph={t_graph:.2f}s")
                except Exception as exc:
                    print(f"  [b1U g{self.gen} i{k}] FEM fallo: {exc}")
            else:
                print(f"  [b1U g{self.gen} i{k}] grafo no encontrado o invalido "
                      f"(rext={rext:.2f} rint={rint:.2f})")

        out["F"] = F
        out["G"] = G
        self.gen += 1


def build_cfg_beams_1U(bridge_dir: str | None = None,
                       acoplar_masa: bool = False,
                       umbral_desp_mm: float | None = None) -> dict:
    """Configuracion del dominio 1U para ProtectorProblemBeams1U.

    Todos los parametros son iguales al gyroide 1U salvo las variables propias de beams.
    """
    if bridge_dir is None:
        bridge_dir = os.path.join(HERE, "bridge_beams_1U")
    return {
        "caja":         CAJA_1U,
        "boquilla":     BOQUILLA,
        "voxel_print":  VOXEL_PRINT,
        "radioExt":     RADIO_EXT_RANGE,
        "radioInt":     RADIO_INT_RANGE,
        "paso":         PASO_RANGE,
        "grosor":       GROSOR_RANGE,
        "bridge_dir":   bridge_dir,
        "cs_cmd":       ["dotnet", _CS_DLL],
        "orientaciones": None,       # None = 6 ortogonales (igual que gyroide)
        "topologia":    "ortogonal",
        "_D_p":         D_P_1U,      # D_p=1.10 m (igual que gyroide 1U)
        "_acoplar_masa": acoplar_masa,  # masa protector -> carga (default False)
        "_umbral_desp_mm": umbral_desp_mm,  # filtro opcional (default None = apagado)
    }
