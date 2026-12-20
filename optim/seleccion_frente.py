# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Seleccion de finalistas de un frente de Pareto (masa, desplazamiento).

Criterio de "rodilla": punto del frente mas cercano a la utopia en el espacio
de objetivos normalizado a [0, 1] por eje (min-max). Es el mismo criterio que
`_rodilla` en comparacion/analizar_comparacion.py. Sustituye al criterio
anterior (indice central n//2 del frente ordenado por masa).
"""
import numpy as np


def _norm(F: np.ndarray) -> np.ndarray:
    mn, mx = F.min(0), F.max(0)
    span = np.where(mx > mn, mx - mn, 1.0)
    return (F - mn) / span


def indice_rodilla(F) -> int:
    """Indice de la fila de F (n x 2, minimizar ambos) mas cercana a la utopia
    normalizada (distancia euclidiana a (0, 0) tras normalizacion min-max)."""
    F = np.atleast_2d(np.asarray(F, dtype=float))
    Fn = _norm(F)
    return int(np.argmin(np.hypot(Fn[:, 0], Fn[:, 1])))


def indices_finalistas(F) -> list[tuple[int, str]]:
    """(indice, etiqueta) de los finalistas de un frente ORDENADO por masa
    ascendente: mas ligero (0), rodilla (utopia normalizada), mas rigido (n-1).

    Si la rodilla coincide con un extremo se conserva igualmente (se reporta;
    no se sustituye por otro punto)."""
    n = len(F)
    if n >= 3:
        return [(0, "01_mas_ligero"), (indice_rodilla(F), "02_rodilla"),
                (n - 1, "03_mas_rigido")]
    if n == 2:
        return [(0, "01_mas_ligero"), (1, "02_mas_rigido")]
    return [(0, "01_unico")]
