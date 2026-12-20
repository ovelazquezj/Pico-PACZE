# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Barrido de sensibilidad RFC-001 rev2 §5.2.

Corre UN conjunto de disenos fijos bajo un rango de velocidades de impacto
(o F_eq equivalentes) y tabula como cambia f2 (desplazamiento max) y el
RANKING de los disenos. Si el orden relativo se mantiene, la eleccion exacta
de carga importa poco; si se invierte, es critica.

MODO DE OPERACION:
  - Lee una lista de geometry_reports (o los descubre automaticamente desde bridge/).
  - Para cada F_eq en el rango, evalua todos los disenos.
  - Tabula desplazamiento max por diseno y por F_eq.
  - Analiza si el ranking (orden) de los disenos se mantiene o se invierte.
  - Guarda CSV + PNG + veredicto.

USO:
  python calib_barrido.py [--bridge DIR] [--grosor-min MM] [--grosor-max MM]
                           [--n-puntos N] [--report REP1 REP2 ...]

  Si no se pasan --report, se buscan automaticamente en bridge/.

SALIDA (en optim/resultados_barrido/):
  barrido_sensibilidad.csv
  barrido_sensibilidad.png
  barrido_meta.json  (incluye veredicto de estabilidad de ranking)

LIMITACION (RFC §3.3): proxy cuasi-estatico; no predice colapso real.
"""
import os
import sys
import json
import csv
import time
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from evaluator_dual import evaluar_dual
from impact_load import F_eq_desde_grosor_mm

HERE = os.path.dirname(os.path.abspath(__file__))

_LIMITACION = (
    "FEM lineal-cuasi-estatico (RFC §3.3): F_eq es proxy para ORDENAR disenos. "
    "NO predice colapso dinamico real."
)


def descubrir_reports(bridge_dir: str) -> list[str]:
    """Descubre automaticamente geometry_reports de lattice_beams en bridge/."""
    reports = []
    if not os.path.isdir(bridge_dir):
        return reports
    for fname in sorted(os.listdir(bridge_dir)):
        if fname.startswith("geometry_report_") and fname.endswith(".json"):
            ruta = os.path.join(bridge_dir, fname)
            try:
                with open(ruta, "r", encoding="utf-8") as f:
                    rep = json.load(f)
                if rep.get("ok", False) and "ruta_grafo" in rep:
                    reports.append(ruta)
            except Exception:
                pass
    return reports


def evaluar_con_feq(report_path: str, F_eq_N: float) -> float | None:
    """Evalua un diseno con F_eq fijo. Devuelve desp_max o None si falla."""
    # Para beams: inyectamos grosor_mm como parametro para el calculo de F_eq,
    # pero luego lo sobreescribimos en evaluator_beams_mo con F_eq directo.
    # Aqui calculamos el grosor equivalente para que F_eq_desde_grosor_mm == F_eq_N.
    # Alternativamente, la API de evaluator_beams_mo acepta F_eq_N directamente.
    # Usamos ese camino para garantizar precision.
    try:
        with open(report_path, "r", encoding="utf-8") as f:
            rep = json.load(f)

        tipo = rep.get("TipoGeometria", "")
        if not tipo and "ruta_grafo" in rep:
            tipo = "lattice_beams"

        if tipo == "lattice_beams":
            from evaluator import cargar_grafo
            from evaluator_beams_mo import desplazamiento_max_mo

            report_dir  = os.path.dirname(os.path.abspath(report_path))
            ruta_grafo  = rep["ruta_grafo"].replace("\\", "/")
            if os.path.isabs(ruta_grafo):
                gpath = ruta_grafo
            else:
                basename = os.path.basename(ruta_grafo)
                cands = [
                    os.path.normpath(os.path.join(report_dir, ruta_grafo)),
                    os.path.normpath(os.path.join(report_dir, basename)),
                ]
                gpath = next((c for c in cands if os.path.exists(c)), None)
                if gpath is None:
                    return None

            g = cargar_grafo(gpath)
            peor_desp, _, _ = desplazamiento_max_mo(g, F_eq_N)
            return peor_desp
        else:
            # Para gyroide: soporta F_eq_N directamente
            from evaluator_gyroide import evaluar_gyroide
            _, desp, det = evaluar_gyroide(
                report_path, F_eq_N=F_eq_N,
            )
            if not det.get("valido", True):
                # Filtro de validez (mecanismo): se trata como fallo
                print(f"    NO VALIDO {os.path.basename(report_path)}: "
                      f"{det.get('motivo_invalido')}")
                return None
            return desp
    except Exception as exc:
        print(f"    WARN: evaluar_con_feq fallo para {os.path.basename(report_path)}: {exc}")
        return None


def analizar_ranking(tabla: np.ndarray) -> str:
    """Analiza si el ranking de columnas (disenos) se mantiene en todas las filas (F_eq).

    tabla: (n_puntos, n_disenos) — f2 para cada (F_eq, diseno).
    Devuelve 'ESTABLE', 'INVERSION' o 'PARCIAL'.
    """
    n_puntos, n_disenos = tabla.shape
    if n_disenos < 2 or n_puntos < 2:
        return "INSUFICIENTE"

    # Ranking de cada fila (de mejor a peor, menor desp = mejor)
    rankings = [np.argsort(tabla[i, :]) for i in range(n_puntos)]

    # Comparar si el ranking del primer punto se mantiene en todos los demas
    ref = list(rankings[0])
    inversiones = 0
    for r in rankings[1:]:
        if list(r) != ref:
            inversiones += 1

    if inversiones == 0:
        return "ESTABLE"
    elif inversiones == n_puntos - 1:
        return "INVERSION"
    else:
        return "PARCIAL"


def main():
    parser = argparse.ArgumentParser(
        description="Barrido de sensibilidad de carga — RFC-001 rev2 §5.2"
    )
    parser.add_argument("--bridge", default=os.path.join(HERE, "bridge"),
                        help="Directorio bridge con geometry_reports (default: optim/bridge)")
    parser.add_argument("--grosor-min", type=float, default=6.0,
                        help="Grosor minimo del protector en mm (default 6)")
    parser.add_argument("--grosor-max", type=float, default=18.0,
                        help="Grosor maximo del protector en mm (default 18)")
    parser.add_argument("--n-puntos", type=int, default=7,
                        help="Numero de puntos del barrido (default 7)")
    parser.add_argument("--report", nargs="*", default=None,
                        help="Lista de geometry_reports a evaluar. "
                             "Si no se dan, se descubren de bridge/.")
    args = parser.parse_args()

    out_dir = os.path.join(HERE, "resultados_barrido")
    os.makedirs(out_dir, exist_ok=True)

    # --- Descubrir/validar reports ---
    if args.report:
        reports = [os.path.abspath(r) for r in args.report]
    else:
        reports = descubrir_reports(args.bridge)

    if not reports:
        print(f"No se encontraron geometry_reports en {args.bridge}.")
        print("Usa --report para especificarlos o --bridge para cambiar el directorio.")
        sys.exit(1)

    # Limitar a 6 disenos para que la grafica sea legible
    reports = reports[:6]
    labels  = [os.path.basename(r).replace("geometry_report_", "").replace(".json", "")
               for r in reports]

    # --- Rango de F_eq ---
    grosores = np.linspace(args.grosor_min, args.grosor_max, args.n_puntos)
    feq_vals = [F_eq_desde_grosor_mm(g) for g in grosores]

    print("=" * 68)
    print("BARRIDO DE SENSIBILIDAD — RFC-001 rev2 §5.2")
    print(f"  Disenos  : {len(reports)}")
    print(f"  Barrido  : grosor {args.grosor_min}..{args.grosor_max} mm, "
          f"{args.n_puntos} puntos")
    print(f"  F_eq     : {feq_vals[0]:.1f}..{feq_vals[-1]:.1f} N")
    print("=" * 68)

    for i, lbl in enumerate(labels):
        print(f"  [{i+1}] {lbl}")

    # --- Tabla de resultados ---
    # tabla[i, j] = desp_max de diseno j bajo F_eq[i]
    tabla    = np.full((args.n_puntos, len(reports)), np.nan)
    t_global = time.time()

    for j, (rep_path, lbl) in enumerate(zip(reports, labels)):
        print(f"\n  Diseno [{j+1}/{len(reports)}]: {lbl}")
        for i, (grosor_mm, F_eq_N) in enumerate(zip(grosores, feq_vals)):
            desp = evaluar_con_feq(rep_path, F_eq_N)
            if desp is not None:
                tabla[i, j] = desp
                print(f"    grosor={grosor_mm:.1f}mm F_eq={F_eq_N:.1f}N -> desp={desp:.4f}mm")
            else:
                print(f"    grosor={grosor_mm:.1f}mm F_eq={F_eq_N:.1f}N -> FALLO")

    dt_global = time.time() - t_global

    # --- Analisis de ranking ---
    # Solo usar filas/columnas sin NaN para el ranking
    mask_ok = ~np.isnan(tabla)
    filas_ok = np.all(mask_ok, axis=1)
    tabla_ok = tabla[filas_ok, :]

    veredicto = analizar_ranking(tabla_ok) if tabla_ok.shape[0] >= 2 else "INSUFICIENTE"

    print(f"\n  Veredicto de ranking: {veredicto}")
    if veredicto == "ESTABLE":
        print("    -> El orden relativo de los disenos se MANTIENE en todo el rango de carga.")
        print("       La eleccion exacta de F_eq importa poco para el RANKING.")
    elif veredicto == "INVERSION":
        print("    -> El orden relativo de los disenos se INVIERTE en el rango de carga.")
        print("       CRITICO: la eleccion de F_eq afecta la seleccion del mejor diseno.")
    elif veredicto == "PARCIAL":
        print("    -> El orden se invierte en algunos puntos pero no en todos.")
        print("       Revisar a que carga ocurre la inversion.")
    else:
        print("    -> Datos insuficientes para analizar el ranking.")

    # --- CSV ---
    csv_path = os.path.join(out_dir, "barrido_sensibilidad.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as cf:
        w = csv.writer(cf)
        w.writerow(["grosor_mm", "F_eq_N"] + labels)
        for i in range(args.n_puntos):
            fila = [f"{grosores[i]:.2f}", f"{feq_vals[i]:.1f}"]
            for j in range(len(reports)):
                fila.append(f"{tabla[i, j]:.6g}" if not np.isnan(tabla[i, j]) else "NaN")
            w.writerow(fila)
    print(f"\n  CSV: {csv_path}")

    # --- PNG ---
    png_path = os.path.join(out_dir, "barrido_sensibilidad.png")
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # Subplot 1: desp vs F_eq por diseno
    ax1 = axes[0]
    for j, lbl in enumerate(labels):
        vals = tabla[:, j]
        ok   = ~np.isnan(vals)
        if ok.any():
            ax1.plot(np.array(feq_vals)[ok], vals[ok],
                     marker="o", label=lbl[:25], linewidth=1.5)
    ax1.set_xlabel("F_eq [N]  (fuerza de impacto equivalente)")
    ax1.set_ylabel("Desplazamiento max [mm]  (peor orientacion)")
    ax1.set_title("Sensibilidad a la carga")
    ax1.legend(fontsize=8)
    ax1.grid(True, alpha=0.3)

    # Subplot 2: ranking normalizado
    ax2 = axes[1]
    for i, F_eq_N in enumerate(feq_vals):
        fila = tabla[i, :]
        ok   = ~np.isnan(fila)
        if ok.sum() >= 2:
            # Ranking relativo (1=mejor)
            orden = np.argsort(fila[ok])
            for rank, j_ok in enumerate(np.where(ok)[0]):
                lbl = labels[j_ok][:15]
                ax2.scatter(F_eq_N, rank + 1, s=40, alpha=0.7)

    ax2.set_xlabel("F_eq [N]")
    ax2.set_ylabel("Ranking (1=mejor, menor desp)")
    ax2.set_title(f"Estabilidad de ranking: {veredicto}")
    ax2.grid(True, alpha=0.3)
    ax2.yaxis.set_major_locator(plt.MaxNLocator(integer=True))

    plt.suptitle(
        f"Barrido de sensibilidad RFC §5.2 — {len(reports)} disenos, "
        f"{args.n_puntos} puntos\n"
        f"grosor {args.grosor_min}-{args.grosor_max}mm | "
        f"F_eq {feq_vals[0]:.0f}-{feq_vals[-1]:.0f}N | Ranking: {veredicto}",
        fontsize=9,
    )
    plt.tight_layout()
    plt.savefig(png_path, dpi=130, bbox_inches="tight")
    plt.close()
    print(f"  PNG: {png_path}")

    # --- meta.json ---
    meta = {
        "reports":       labels,
        "n_disenos":     len(reports),
        "grosor_min_mm": args.grosor_min,
        "grosor_max_mm": args.grosor_max,
        "n_puntos":      args.n_puntos,
        "feq_N":         [round(f, 1) for f in feq_vals],
        "veredicto":     veredicto,
        "descripcion_veredicto": {
            "ESTABLE":       "El orden relativo se mantiene; F_eq poco critico.",
            "INVERSION":     "El orden se invierte; F_eq CRITICO para la seleccion.",
            "PARCIAL":       "Inversion parcial; revisar el punto de inversion.",
            "INSUFICIENTE":  "Datos insuficientes para analizar el ranking.",
        }.get(veredicto, ""),
        "tiempo_total_s":  round(dt_global, 1),
        "limitacion":      _LIMITACION,
        "csv":             csv_path,
        "png":             png_path,
    }
    meta_path = os.path.join(out_dir, "barrido_meta.json")
    with open(meta_path, "w", encoding="utf-8") as mf:
        json.dump(meta, mf, indent=2, ensure_ascii=False)
    print(f"  meta: {meta_path}")

    print(f"\n  Tiempo total: {dt_global:.1f} s")
    print(f"  VEREDICTO: ranking {veredicto}")
    print(f"  LIMITACION: {_LIMITACION}")
    return veredicto, csv_path, png_path


if __name__ == "__main__":
    main()
