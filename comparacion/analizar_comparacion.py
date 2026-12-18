# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Comparacion APPLES-TO-APPLES: beams 1U vs gyroide 1U.

Ambas corridas comparten dominio (cavidad 105x105x118.5), carga (F_eq de impacto,
v=6.0 via D_p=1.10, 6 orientaciones peor-caso), rango de grosor [8,16], seed=1 y
base de masa (volumen EXACTO PicoGK x densidad TPU). Por eso la MASA es directamente
comparable.

CAVEAT INTRINSECO (no removible): el FEM es especifico de la ruta —beams=PyNite frame
3D, gyroide=SfePy hexaedrico continuo—, asi que los DESPLAZAMIENTOS absolutos NO son
directamente comparables entre rutas. El desplazamiento se grafica en LOG con esa
advertencia; la masa es el eje limpio.

(Se incluyen los frentes de prismas como contexto HISTORICO no comparable en el CSV
detalle, marcados comparable_AA=False; quedaron de la corrida RFC-002 con caja 22mm y
carga unitaria.)

Salida: todo en la carpeta de este script (raiz/comparacion/).
"""
import os
import csv
import glob

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OPTIM = os.path.join(ROOT, "optim")

META = {
    "beams_1U": {"ruta": "beams (ruta A)", "fem": "PyNite frame 3D",
                 "dominio_mm": "cavidad 105x105x118.5", "comparable_AA": True},
    "gyroide_1U": {"ruta": "gyroide TPMS (ruta B)", "fem": "SfePy hex (locking ~15-35%)",
                   "dominio_mm": "cavidad 105x105x118.5", "comparable_AA": True},
    "prismas": {"ruta": "beams (ruta A)", "fem": "PyNite frame 3D, carga 1 N (1 orient.)",
                "dominio_mm": "caja 22x18x14 (HISTORICO)", "comparable_AA": False},
}


def _leer(path):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return np.array([[float(r["masa_g"]), float(r["desplazamiento_mm"])] for r in rows])


def cargar():
    fuentes = []
    b = os.path.join(ROOT, "resultados_beams_1U", "frente_pareto_beams_1U.csv")
    if os.path.exists(b):
        fuentes.append({"corrida": "beams_1U", "label": "beams 1U", "F": _leer(b)})
    g = os.path.join(OPTIM, "resultados_gyroide_1U", "frente_pareto_gyroide_1U.csv")
    if os.path.exists(g):
        fuentes.append({"corrida": "gyroide_1U", "label": "gyroide 1U", "F": _leer(g)})
    # prismas (historico, no comparable)
    for fp in sorted(glob.glob(os.path.join(OPTIM, "experimentos", "*_C_prisma*_ortogonal_seed1", "frente_pareto.csv"))):
        nom = os.path.basename(os.path.dirname(fp))
        lados = "".join(c for c in nom.split("_C_prisma")[1].split("_")[0] if c.isdigit())
        fuentes.append({"corrida": "prismas", "label": f"prisma{lados} (hist.)", "F": _leer(fp)})
    return fuentes


def _norm(F):
    mn, mx = F.min(0), F.max(0)
    span = np.where(mx > mn, mx - mn, 1.0)
    return (F - mn) / span


def _rodilla(F):
    Fn = _norm(F)
    return F[int(np.argmin(np.hypot(Fn[:, 0], Fn[:, 1])))]


def main():
    fuentes = cargar()
    aa = [s for s in fuentes if META[s["corrida"]]["comparable_AA"]]
    if len(aa) < 2:
        print("Faltan los frentes 1U (beams y/o gyroide). Corre los barridos 1U primero.")
        return

    # ---- CSV detalle ----
    with open(os.path.join(HERE, "comparacion_detalle.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["corrida", "label", "ruta", "fem", "dominio_mm", "comparable_AA",
                    "masa_g", "desplazamiento_mm", "masa_norm", "desp_norm"])
        for s in fuentes:
            m = META[s["corrida"]]; Fn = _norm(s["F"])
            for k in range(len(s["F"])):
                w.writerow([s["corrida"], s["label"], m["ruta"], m["fem"], m["dominio_mm"],
                            m["comparable_AA"], f"{s['F'][k,0]:.6g}", f"{s['F'][k,1]:.6g}",
                            f"{Fn[k,0]:.4f}", f"{Fn[k,1]:.4f}"])

    # ---- CSV resumen ----
    with open(os.path.join(HERE, "comparacion_resumen.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["corrida", "label", "ruta", "fem", "comparable_AA", "n_sol",
                    "masa_min_g", "masa_max_g", "desp_min_mm", "desp_max_mm",
                    "rodilla_masa_g", "rodilla_desp_mm"])
        for s in fuentes:
            m = META[s["corrida"]]; F = s["F"]; rk = _rodilla(F)
            w.writerow([s["corrida"], s["label"], m["ruta"], m["fem"], m["comparable_AA"], len(F),
                        f"{F[:,0].min():.6g}", f"{F[:,0].max():.6g}",
                        f"{F[:,1].min():.6g}", f"{F[:,1].max():.6g}",
                        f"{rk[0]:.6g}", f"{rk[1]:.6g}"])

    beams = next(s for s in aa if s["corrida"] == "beams_1U")
    gyro = next(s for s in aa if s["corrida"] == "gyroide_1U")
    COL = {"beams_1U": "tab:blue", "gyroide_1U": "tab:red"}

    # ---- Grafico 1: MASA (la comparacion VALIDA) ----
    plt.figure(figsize=(9, 3.4))
    for y, s in enumerate([beams, gyro]):
        M = s["F"][:, 0]; rk = _rodilla(s["F"])[0]
        plt.scatter(M, np.full_like(M, y), s=45, color=COL[s["corrida"]], alpha=0.7, zorder=3)
        plt.plot([M.min(), M.max()], [y, y], color=COL[s["corrida"]], alpha=0.4, lw=2, zorder=2)
        plt.scatter([rk], [y], s=160, facecolors="none", edgecolors="k", lw=1.8, zorder=4)
        plt.text(M.max(), y + 0.12, f"  max {M.max():.0f} g", va="bottom", fontsize=9)
        plt.text(M.min(), y - 0.12, f"min {M.min():.0f} g  ", va="top", ha="right", fontsize=9)
    plt.yticks([0, 1], ["beams 1U", "gyroide 1U"])
    plt.ylim(-0.6, 1.6); plt.xlabel("Masa [g]  (volumen EXACTO PicoGK x densidad TPU)")
    plt.title("Comparacion de MASA — apples-to-apples (mismo dominio 1U, misma carga, mismo volumen)\n"
              "o = rodilla.  Rangos SE SOLAPAN (~598-836 g): rutas COMPARABLES en masa "
              "(beams llega mas ligero; gyroide abarca mas pesado).")
    plt.grid(True, axis="x", alpha=0.3)
    plt.savefig(os.path.join(HERE, "comparacion_AA_masa.png"), dpi=130, bbox_inches="tight")
    plt.close()

    # ---- Grafico 2: frentes masa-vs-desplazamiento, LOG-y (con caveat) ----
    plt.figure(figsize=(8.5, 6))
    for s in [beams, gyro]:
        o = np.argsort(s["F"][:, 0]); Fo = s["F"][o]
        plt.plot(Fo[:, 0], Fo[:, 1], "-o", ms=5, color=COL[s["corrida"]], label=s["label"])
    plt.yscale("log")
    plt.xlabel("Masa [g]  -> menos material")
    plt.ylabel("Desplazamiento max [mm], escala LOG  -> mas rigido (abajo)")
    plt.title("Frentes 1U masa-vs-rigidez (LOG-y)\n"
              "CAVEAT: el desplazamiento NO es comparable entre rutas (PyNite frame vs SfePy hex).\n"
              "La MASA si lo es; ver comparacion_AA_masa.png")
    plt.legend(); plt.grid(True, which="both", alpha=0.3)
    plt.savefig(os.path.join(HERE, "comparacion_AA_fronts_logy.png"), dpi=130, bbox_inches="tight")
    plt.close()

    # ---- Grafico 3: forma normalizada (compara curvatura de cada frente) ----
    plt.figure(figsize=(8, 6))
    for s in [beams, gyro]:
        Fn = _norm(s["F"]); o = np.argsort(Fn[:, 0]); Fn = Fn[o]
        plt.plot(Fn[:, 0], Fn[:, 1], "-o", ms=5, color=COL[s["corrida"]], lw=2, label=s["label"])
    plt.xlabel("Masa normalizada [0=mas ligero, 1=mas pesado]")
    plt.ylabel("Desplazamiento normalizado [0=mas rigido, 1=mas flexible]")
    plt.title("Forma del trade-off masa-rigidez (NORMALIZADO por frente)")
    plt.legend(); plt.grid(True, alpha=0.3)
    plt.savefig(os.path.join(HERE, "comparacion_AA_normalizada.png"), dpi=130, bbox_inches="tight")
    plt.close()

    print("Comparacion apples-to-apples escrita en", HERE)
    for s in aa:
        F = s["F"]; rk = _rodilla(F)
        print(f"  [{s['label']:>12}] n={len(F):2d}  masa[{F[:,0].min():.4g}-{F[:,0].max():.4g}]g  "
              f"desp[{F[:,1].min():.4g}-{F[:,1].max():.4g}]mm  rodilla=({rk[0]:.4g}g,{rk[1]:.4g}mm)")
    print("Archivos: comparacion_detalle.csv, comparacion_resumen.csv, "
          "comparacion_AA_masa.png, comparacion_AA_fronts_logy.png, comparacion_AA_normalizada.png")


if __name__ == "__main__":
    main()
