# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Driver NSGA-II (RFC-001 §7). Headless. Guarda y grafica el frente de Pareto.

Config por variables de entorno (calibrables): POP, GEN, SEED, CAJA, PASO_MIN.
Reproducibilidad: misma SEED -> mismo frente (pymoo determinista + C#/PyNite deterministas).
"""
import os
import sys
import json
import csv
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np                                              # noqa: E402
from pymoo.algorithms.moo.nsga2 import NSGA2                    # noqa: E402
from pymoo.operators.crossover.sbx import SBX                   # noqa: E402
from pymoo.operators.mutation.pm import PM                      # noqa: E402
from pymoo.operators.sampling.rnd import FloatRandomSampling    # noqa: E402
from pymoo.optimize import minimize                             # noqa: E402
import matplotlib                                               # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                 # noqa: E402

from problem import ProtectorProblem                            # noqa: E402
from tpu_material import TPU                                    # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def build_cfg(overrides=None):
    cfg = {
        "forma": "caja",            # RFC-002: caja|cilindro|esfera
        "topologia": "ortogonal",   # RFC-002: ortogonal|diag_cara|diag_cuerpo|octet
        "caja": [float(x) for x in os.environ.get("CAJA", "30,24,18").split(",")],
        "boquilla": 0.4,
        "voxel_print": 0.13,                 # resolucion de impresion (chequeo G3)
        "radioExt": [0.4, 1.5],
        "radioInt": [1.0, 3.0],
        "paso": [float(os.environ.get("PASO_MIN", 4.0)), 8.0],
        "grosor": [8.0, 14.0],
        "ruta_malla": os.environ.get("RUTA_MALLA", ""),   # RFC-002 (forma=malla)
        "bridge_dir": os.path.join(HERE, "bridge"),
        "cs_cmd": ["dotnet", os.path.join(HERE, "..", "ProtectorApp", "bin", "Release", "net9.0", "ProtectorApp.dll")],
    }
    if overrides:
        cfg.update(overrides)
    return cfg


def main():
    pop = int(os.environ.get("POP", 20))
    gen = int(os.environ.get("GEN", 10))
    seed = int(os.environ.get("SEED", 1))
    n_off = int(os.environ.get("NOFF", 10))

    problem = ProtectorProblem(build_cfg())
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

    out_dir = os.path.join(HERE, "resultados")
    os.makedirs(out_dir, exist_ok=True)

    if res.F is None or len(res.F) == 0:
        print("ADVERTENCIA: frente vacio (sin soluciones factibles).")
        return

    F, X = np.atleast_2d(res.F), np.atleast_2d(res.X)
    order = np.argsort(F[:, 0])
    F, X = F[order], X[order]

    with open(os.path.join(out_dir, "frente_pareto.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["masa_g", "desplazamiento_mm", "RadioVigaExterior", "RadioVigaInterior", "PasoCelda", "GrosorProtector"])
        for i in range(len(F)):
            w.writerow([f"{F[i,0]:.6g}", f"{F[i,1]:.6g}", *[f"{v:.4f}" for v in X[i]]])

    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({
            "n_frente": int(len(F)),
            "seed": seed, "pop": pop, "gen": gen, "n_offsprings": n_off,
            "tiempo_s": round(dt, 1),
            "caja_mm": build_cfg()["caja"],
            "material_fuente": TPU.fuente,
            "limitacion_proxy": ("FEM lineal-elastico y cuasi-estatico: ORDENA rigidez "
                                 "relativa, NO predice colapso por impacto (no-lineal/dinamico). RFC §5."),
            "f1": "masa_g = volumen ANALITICO de la lattice x densidad TPU (proxy; sobreestima solapes). "
                  "El volumen PicoGK exacto se recalcula en finalize.py.",
            "f2": "desplazamiento_max_mm bajo carga vertical unitaria; base inferior empotrada.",
        }, f, indent=2, ensure_ascii=False)

    plt.figure(figsize=(7, 5))
    plt.scatter(F[:, 0], F[:, 1], c="tab:blue", s=40, zorder=3)
    plt.plot(F[:, 0], F[:, 1], c="tab:blue", alpha=0.4, zorder=2)
    plt.xlabel("Masa [g]  (volumen analitico x densidad)  -> menos material")
    plt.ylabel("Desplazamiento max [mm]  (inverso de rigidez)  -> mas rigido")
    plt.title(f"Frente de Pareto NSGA-II — {len(F)} soluciones (seed={seed}, pop={pop}, gen={gen})")
    plt.grid(True, alpha=0.3)
    plt.savefig(os.path.join(out_dir, "frente_pareto.png"), dpi=130, bbox_inches="tight")

    print(f"\nFRENTE DE PARETO: {len(F)} soluciones no dominadas  (tiempo {dt:.1f}s)")
    print(f"  guardado: {out_dir}\\frente_pareto.csv / .png / meta.json")
    print("  LIMITACION (RFC §5): proxy lineal -> ranking de rigidez, NO colapso por impacto.")


if __name__ == "__main__":
    main()
