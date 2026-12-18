# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Chequeo de reproducibilidad (criterio de aceptacion RFC §9): misma seed -> mismo frente.

Corre DOS veces una configuracion pequeña con la misma semilla y compara F.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np                                              # noqa: E402
from pymoo.algorithms.moo.nsga2 import NSGA2                    # noqa: E402
from pymoo.operators.crossover.sbx import SBX                   # noqa: E402
from pymoo.operators.mutation.pm import PM                      # noqa: E402
from pymoo.operators.sampling.rnd import FloatRandomSampling    # noqa: E402
from pymoo.optimize import minimize                             # noqa: E402
from problem import ProtectorProblem                            # noqa: E402
from run_optimization import build_cfg                          # noqa: E402


def corrida(seed):
    alg = NSGA2(pop_size=6, n_offsprings=6, sampling=FloatRandomSampling(),
                crossover=SBX(prob=0.9, eta=15), mutation=PM(eta=20),
                eliminate_duplicates=True)
    res = minimize(ProtectorProblem(build_cfg()), alg, ("n_gen", 2), seed=seed, verbose=False)
    return np.atleast_2d(res.F)


if __name__ == "__main__":
    a = corrida(1)
    b = corrida(1)
    iguales = a.shape == b.shape and np.allclose(np.sort(a, axis=0), np.sort(b, axis=0))
    print(f"repro: corrida1 {a.shape}  corrida2 {b.shape}  -> {'IGUALES (PASS)' if iguales else 'DISTINTAS (FAIL)'}")
