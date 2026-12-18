# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Analisis comparativo entre experimentos (RFC-002 §8).

Lee todos los paquetes en optim/experimentos/, y produce en optim/comparacion/<stamp>/:
  - frentes_superpuestos.png : todos los frentes en un eje masa-desplazamiento
  - hipervolumen.csv         : indicador de calidad por configuracion (objetivos normalizados)
  - dominancia.csv           : frente combinado no dominado y que config aporta cada punto
"""
import os
import sys
import glob
import json
import csv
import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np                                              # noqa: E402
import matplotlib                                               # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                 # noqa: E402
from pymoo.indicators.hv import HV                              # noqa: E402

from run_optimization import HERE                               # noqa: E402


def _no_dominados(F):
    """Indices del frente no dominado (minimizacion, 2 objetivos)."""
    n = len(F)
    keep = []
    for i in range(n):
        dom = False
        for j in range(n):
            if j != i and F[j, 0] <= F[i, 0] and F[j, 1] <= F[i, 1] and \
               (F[j, 0] < F[i, 0] or F[j, 1] < F[i, 1]):
                dom = True
                break
        if not dom:
            keep.append(i)
    return keep

EXP = os.path.join(HERE, "experimentos")
COMP = os.path.join(HERE, "comparacion")


def cargar():
    exps = []
    for mf in sorted(glob.glob(os.path.join(EXP, "*", "run_manifest.json"))):
        d = os.path.dirname(mf)
        fp = os.path.join(d, "frente_pareto.csv")
        if not os.path.exists(fp):
            continue
        man = json.load(open(mf, encoding="utf-8"))
        with open(fp, encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        if not rows:
            continue
        F = np.array([[float(r["masa_g"]), float(r["desplazamiento_mm"])] for r in rows])
        c = man["config"]
        forma_lab = c["forma_macro"]
        if forma_lab == "prisma" and c.get("lados_prisma"):
            forma_lab = f"prisma{c['lados_prisma']}"   # distingue triangulo/pentagono/... en la comparacion
        exps.append({"label": f"{forma_lab}/{c['topologia']}", "F": F, "id": man["id_experimento"]})
    return exps


def main():
    exps = cargar()
    if not exps:
        print("No hay experimentos con frente en optim/experimentos/.")
        return
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = os.path.join(COMP, stamp)
    os.makedirs(out, exist_ok=True)

    allF = np.vstack([e["F"] for e in exps])
    mn, mx = allF.min(0), allF.max(0)
    span = np.where(mx > mn, mx - mn, 1.0)
    hv = HV(ref_point=np.array([1.1, 1.1]))   # objetivos normalizados a [0,1]

    # --- hipervolumen por configuracion ---
    filas = []
    for e in exps:
        Fn = (e["F"] - mn) / span
        filas.append((e["label"], float(hv(Fn)), len(e["F"])))
    filas.sort(key=lambda x: -x[1])
    with open(os.path.join(out, "hipervolumen.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["configuracion", "hipervolumen_norm", "n_frente"])
        for r in filas:
            w.writerow([r[0], f"{r[1]:.5f}", r[2]])

    # --- frente combinado no dominado ---
    labels = np.concatenate([[e["label"]] * len(e["F"]) for e in exps])
    nd = _no_dominados(allF)
    comb = sorted([(allF[i, 0], allF[i, 1], labels[i]) for i in nd], key=lambda x: x[0])
    with open(os.path.join(out, "dominancia.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["masa_g", "desplazamiento_mm", "configuracion"])
        for r in comb:
            w.writerow([f"{r[0]:.6g}", f"{r[1]:.6g}", r[2]])
    aporte = {}
    for _, _, lab in comb:
        aporte[lab] = aporte.get(lab, 0) + 1

    # --- grafica superpuesta ---
    plt.figure(figsize=(8, 6))
    for e in exps:
        plt.scatter(e["F"][:, 0], e["F"][:, 1], s=30, alpha=0.7, label=e["label"])
    cx = [r[0] for r in comb]; cy = [r[1] for r in comb]
    plt.plot(cx, cy, "k--", lw=1.2, alpha=0.7, label="frente combinado")
    plt.xlabel("Masa [g]  -> menos material"); plt.ylabel("Desplazamiento max [mm]  -> mas rigido")
    plt.title("RFC-002 — frentes de Pareto por configuracion (forma/topologia)")
    plt.legend(fontsize=8); plt.grid(True, alpha=0.3)
    plt.savefig(os.path.join(out, "frentes_superpuestos.png"), dpi=130, bbox_inches="tight")
    plt.close()

    print(f"Comparacion de {len(exps)} experimentos -> {out}")
    print("Hipervolumen (mayor = mejor frente):")
    for lab, h, n in filas:
        print(f"  {lab:>22}  HV={h:.5f}  (n={n})")
    print("Aporte al frente combinado no dominado:")
    for lab, n in sorted(aporte.items(), key=lambda x: -x[1]):
        print(f"  {lab:>22}  {n} puntos")


if __name__ == "__main__":
    main()
