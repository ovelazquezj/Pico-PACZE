# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Driver de la matriz RFC-002: corre los experimentos y la comparacion.

Fase A (topologias, forma=caja): ortogonal, diag_cara, diag_cuerpo, octet.
Fase B (formas, topologia=ortogonal): cilindro, esfera.
Fase C (prismas N lados, topologia=ortogonal): triangulo(3), pentagono(5), hexagono(6), octagono(8).
Cada experimento deja su paquete de evidencia (experimento.py); al final, comparar.py.

Config por entorno: POP, GEN, NOFF, SEED, CAJA (ej. "22,18,14"), PASO_MIN.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import experimento                                              # noqa: E402
import comparar                                                 # noqa: E402

POP = int(os.environ.get("POP", 14))
GEN = int(os.environ.get("GEN", 7))
NOFF = int(os.environ.get("NOFF", 7))
SEED = int(os.environ.get("SEED", 1))
CAJA = tuple(float(x) for x in os.environ.get("CAJA", "22,18,14").split(","))
PASO = (float(os.environ.get("PASO_MIN", 5.0)), 8.0)
GROSOR = (8.0, 12.0)

# (fase, forma, topologia, lados)  -- lados solo aplica a forma="prisma"
MATRIZ = [
    ("A", "caja", "ortogonal", 6),
    ("A", "caja", "diag_cara", 6),
    ("A", "caja", "diag_cuerpo", 6),
    ("A", "caja", "octet", 6),
    ("B", "cilindro", "ortogonal", 6),
    ("B", "esfera", "ortogonal", 6),
    ("C", "prisma", "ortogonal", 3),
    ("C", "prisma", "ortogonal", 5),
    ("C", "prisma", "ortogonal", 6),
    ("C", "prisma", "ortogonal", 8),
]


def main():
    print(f"RFC-002 matriz: {len(MATRIZ)} experimentos  (pop={POP} gen={GEN} seed={SEED} caja={CAJA})")
    for i, (fase, forma, topo, lados) in enumerate(MATRIZ, 1):
        etq = forma if forma != "prisma" else f"prisma{lados}"
        print(f"\n=== [{i}/{len(MATRIZ)}] Fase {fase}: {etq} / {topo} ===")
        experimento.correr(fase, forma, topo, seed=SEED, pop=POP, gen=GEN, noff=NOFF,
                           caja=CAJA, paso=PASO, grosor=GROSOR, lados=lados)
    print("\n=== Comparacion ===")
    comparar.main()


if __name__ == "__main__":
    main()
