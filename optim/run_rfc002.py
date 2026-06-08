"""Driver de la matriz RFC-002: corre los experimentos y la comparacion.

Fase A (topologias, forma=caja): ortogonal, diag_cara, diag_cuerpo, octet.
Fase B (formas, topologia=ortogonal): cilindro, esfera.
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

MATRIZ = [
    ("A", "caja", "ortogonal"),
    ("A", "caja", "diag_cara"),
    ("A", "caja", "diag_cuerpo"),
    ("A", "caja", "octet"),
    ("B", "cilindro", "ortogonal"),
    ("B", "esfera", "ortogonal"),
]


def main():
    print(f"RFC-002 matriz: {len(MATRIZ)} experimentos  (pop={POP} gen={GEN} seed={SEED} caja={CAJA})")
    for i, (fase, forma, topo) in enumerate(MATRIZ, 1):
        print(f"\n=== [{i}/{len(MATRIZ)}] Fase {fase}: {forma} / {topo} ===")
        experimento.correr(fase, forma, topo, seed=SEED, pop=POP, gen=GEN, noff=NOFF,
                           caja=CAJA, paso=PASO, grosor=GROSOR)
    print("\n=== Comparacion ===")
    comparar.main()


if __name__ == "__main__":
    main()
