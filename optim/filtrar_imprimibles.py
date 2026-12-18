# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Filtro de imprimibilidad sobre el frente de Pareto (RFC-001, post-proceso).

Criterio "TPU practico" (umbrales = juicio de ingenieria, reglas de pulgar FDM/TPU
a confirmar en slicer; NO inventados en silencio, declarados aqui y configurables):
  - Extrusion:  diametro de viga minimo = 2*RadioVigaExterior >= DIAM_MIN_MM (1.0 mm).
  - Voladizo:   PasoCelda <= PASO_MAX_MM (6.0 mm)  -> puente sin soporte razonable en TPU
                (en la rejilla ortogonal, las vigas horizontales son puentes de longitud
                 ~PasoCelda; el TPU tolera mal claros largos sin soporte, runbook §5).

Entrada:  resultados/frente_pareto.csv
Salida:   resultados/frente_imprimible.csv  (solo candidatos viables)
          resultados/frente_imprimible.png  (frente completo; viables resaltados)
"""
import os
import sys
import csv

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib                                  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt                    # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "resultados")

NOZZLE_MM = float(os.environ.get("NOZZLE", 0.4))
DIAM_MIN_MM = float(os.environ.get("DIAM_MIN", 1.0))   # diametro de viga minimo viable
PASO_MAX_MM = float(os.environ.get("PASO_MAX", 6.0))   # claro maximo sin soporte (TPU)


def main():
    src = os.path.join(RES, "frente_pareto.csv")
    if not os.path.exists(src):
        print("No hay frente_pareto.csv; corre run_optimization.py primero.")
        return
    with open(src, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    viables, descartados = [], []
    for idx, r in enumerate(rows):
        rext = float(r["RadioVigaExterior"])
        paso = float(r["PasoCelda"])
        diam_min = 2.0 * rext
        ok_ext = diam_min >= DIAM_MIN_MM
        ok_span = paso <= PASO_MAX_MM
        rec = {
            "idx_pareto": idx,
            "masa_g": float(r["masa_g"]),
            "desplazamiento_mm": float(r["desplazamiento_mm"]),
            "RadioVigaExterior": rext,
            "RadioVigaInterior": float(r["RadioVigaInterior"]),
            "PasoCelda": paso,
            "GrosorProtector": float(r["GrosorProtector"]),
            "diam_viga_min_mm": round(diam_min, 4),
            "motivo_descarte": "" if (ok_ext and ok_span) else
                               (("viga<%.1fmm " % DIAM_MIN_MM if not ok_ext else "") +
                                ("paso>%.1fmm" % PASO_MAX_MM if not ok_span else "")).strip(),
        }
        (viables if (ok_ext and ok_span) else descartados).append(rec)

    out = os.path.join(RES, "frente_imprimible.csv")
    campos = ["idx_pareto", "masa_g", "desplazamiento_mm", "RadioVigaExterior",
              "RadioVigaInterior", "PasoCelda", "GrosorProtector", "diam_viga_min_mm"]
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        for rec in viables:
            w.writerow({k: rec[k] for k in campos})

    # grafica: frente completo en gris, viables resaltados
    plt.figure(figsize=(7, 5))
    if descartados:
        plt.scatter([d["masa_g"] for d in descartados], [d["desplazamiento_mm"] for d in descartados],
                    c="lightgray", s=35, label=f"descartados ({len(descartados)})", zorder=2)
    plt.scatter([v["masa_g"] for v in viables], [v["desplazamiento_mm"] for v in viables],
                c="tab:green", s=45, label=f"imprimibles ({len(viables)})", zorder=3)
    plt.xlabel("Masa [g]  -> menos material")
    plt.ylabel("Desplazamiento max [mm]  -> mas rigido")
    plt.title(f"Frente de Pareto — filtro TPU (Ø>={DIAM_MIN_MM}mm, paso<={PASO_MAX_MM}mm)")
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.savefig(os.path.join(RES, "frente_imprimible.png"), dpi=130, bbox_inches="tight")

    print(f"Criterio TPU practico: diametro viga >= {DIAM_MIN_MM} mm  Y  PasoCelda <= {PASO_MAX_MM} mm "
          f"(boquilla {NOZZLE_MM} mm)")
    print(f"VIABLES: {len(viables)} / {len(rows)}")
    print("  idx  masa_g   despl_mm    Ø_min_mm  paso_mm")
    for v in viables:
        print(f"  {v['idx_pareto']:>3}  {v['masa_g']:>7.2f}  {v['desplazamiento_mm']:>9.5f}  "
              f"{v['diam_viga_min_mm']:>7.3f}  {v['PasoCelda']:>6.2f}")
    print(f"DESCARTADOS: {len(descartados)}")
    for d in descartados:
        print(f"  {d['idx_pareto']:>3}  ({d['motivo_descarte']})")
    print(f"\n-> {out}\n-> {os.path.join(RES, 'frente_imprimible.png')}")


if __name__ == "__main__":
    main()
