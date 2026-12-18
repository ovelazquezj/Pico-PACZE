# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""D4 (RFC R12): Verificacion de reproducibilidad seed->frente para ruta gyroide.

Corre la cadena COMPLETA (dotnet PicoGK + SfePy) dos veces con la misma seed
y config minima. Compara los frentes de Pareto resultantes.

Config usada (barata):
  POP=4, GEN=1, caja 30x30x30 mm, voxel=0.5 mm, paso_malla=4 mm, seed=1.
  Cada corrida usa un bridge_dir distinto para no sobrescribir archivos.

Criterio PASS: mismas filas en F (dentro de tolerancia 1e-6 absoluta y 1e-4
relativa), mismo numero de soluciones no dominadas.

Uso:
  conda run -n protector-opt python optim/repro_gyroide.py

Nota: ~1-2 min por corrida (dotnet + SfePy). Con GEN=1 y POP=4 son <=4
evaluaciones por corrida, lo que es suficiente para demostrar determinismo.
"""
import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PM
from pymoo.operators.sampling.rnd import FloatRandomSampling
from pymoo.optimize import minimize

from problem_gyroide import ProtectorProblemGyroide
from run_gyroide import build_cfg

# ---------------------------------------------------------------------------
# Configuracion minima (identica para ambas corridas)
# ---------------------------------------------------------------------------
SEED = 1
POP  = 4
GEN  = 1
NOFF = POP

_CS_DLL = os.path.join(HERE, "..", "ProtectorApp", "bin", "Release", "net9.0",
                       "ProtectorApp.dll")

BASE_CFG = {
    "caja":         [30.0, 30.0, 30.0],
    "boquilla":     0.4,
    "voxel":        0.5,
    "paso_malla":   4.0,
    "familia_tpms": "gyroid",
    "espExt":  [1.5,  3.0],
    "espInt":  [2.0,  5.0],
    "celda":   [4.0, 10.0],
    "grosor":  [6.0, 14.0],
    "cs_cmd":  ["dotnet", _CS_DLL],
    "orientaciones": None,
}


def construir_algoritmo():
    return NSGA2(
        pop_size=POP,
        n_offsprings=NOFF,
        sampling=FloatRandomSampling(),
        crossover=SBX(prob=0.9, eta=15),
        mutation=PM(eta=20),
        eliminate_duplicates=True,
    )


def correr_una_vez(run_id: int) -> np.ndarray:
    """Corre NSGA-II con seed fija; devuelve F (array (n_sol, 2)) ordenado por f1."""
    bridge_dir = os.path.join(HERE, f"repro_bridge_{run_id}")
    cfg = dict(BASE_CFG, bridge_dir=bridge_dir)

    print(f"\n[repro run {run_id}] bridge_dir={bridge_dir}")
    t0 = time.time()

    problem   = ProtectorProblemGyroide(cfg)
    algorithm = construir_algoritmo()

    res = minimize(
        problem, algorithm,
        ("n_gen", GEN),
        seed=SEED,
        verbose=True,
    )

    dt = time.time() - t0
    print(f"[repro run {run_id}] terminado en {dt:.1f} s")

    if res.F is None or len(res.F) == 0:
        print(f"[repro run {run_id}] ADVERTENCIA: frente vacio.")
        return np.empty((0, 2), dtype=float)

    F = np.atleast_2d(res.F)
    order = np.argsort(F[:, 0])
    return F[order]


def main():
    print("=" * 68)
    print(f"REPRO GYROIDE (D4 / RFC R12): seed={SEED}, pop={POP}, gen={GEN}")
    print(f"  caja={BASE_CFG['caja']} mm, voxel={BASE_CFG['voxel']} mm, "
          f"paso_malla={BASE_CFG['paso_malla']} mm")
    print("=" * 68)

    F1 = correr_una_vez(1)
    F2 = correr_una_vez(2)

    print("\n--- RESULTADO ---")
    print(f"  Run 1: {len(F1)} solucion(es)  F={F1}")
    print(f"  Run 2: {len(F2)} solucion(es)  F={F2}")

    if len(F1) == 0 or len(F2) == 0:
        print("\n  FAIL (frente vacio en al menos una corrida; verificar config)")
        return False

    if F1.shape != F2.shape:
        print(f"\n  FAIL: shapes distintos {F1.shape} vs {F2.shape}")
        return False

    # Tolerancia doble: absoluta 1e-6 (mm/g exactos) y relativa 1e-4
    cerca = np.allclose(F1, F2, rtol=1e-4, atol=1e-6)
    if cerca:
        print("\n  REPRODUCIBILIDAD: PASS --- ambos frentes son identicos (tol=1e-4 rel / 1e-6 abs)")
    else:
        diff = np.abs(F1 - F2)
        print(f"\n  REPRODUCIBILIDAD: FAIL --- diferencia maxima: {diff.max():.6g}")
        print(f"  Diff F:\n{diff}")

    return cerca


if __name__ == "__main__":
    ok = main()
    sys.exit(0 if ok else 1)
