# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Sonda de un diseno — RFC-001 rev2 §5.1.

Toma un geometry_report.json (beams o gyroide) + un caso de carga/apoyo,
corre el evaluador dual y reporta:
  - desplazamiento maximo y su ubicacion (nodo/elemento)
  - reacciones en apoyos (ruta beams/PyNite)
  - render de la deformada (matplotlib Agg, PNG obligatorio)

El ingeniero cambia la carga y reejecuta para juzgar si es fisicamente razonable.

USO:
  python calib_sonda.py <geometry_report.json> [grosor_mm] [orientaciones]

  grosor_mm    : grosor del protector en mm (para F_eq). Default=10.
  orientaciones: lista separada por comas, ej '+Z,-Z'. Default=todas (6 ortogonales).

SALIDA (en el mismo directorio que el report):
  sonda_<id>_<timestamp>.png — render de la deformada.
  sonda_<id>_<timestamp>.json — metricas completas.

LIMITACION (RFC §3.3): proxy cuasi-estatico; no predice colapso real.
"""
import os
import sys
import json
import time
import math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D   # noqa: F401

from evaluator_dual import evaluar_dual
from impact_load import F_eq_desde_grosor_mm, calcular_carga


# ---------------------------------------------------------------------------
# Render de deformada para ruta beams
# ---------------------------------------------------------------------------

def _render_beams(g, detalle: dict, out_png: str, grosor_mm: float, titulo: str):
    """Scatter de nodos coloreado por desplazamiento maximo por orientacion."""
    nodos = np.array(g["nodos"])
    por_ori = detalle.get("por_orientacion", {})

    # Recolectar la orientacion peor
    ori_peor = detalle.get("orientacion_peor")
    ori_data  = por_ori.get(ori_peor, {}) if ori_peor else {}

    # Para el render usamos el desplazamiento escalar de cada nodo en la peor
    # orientacion. No tenemos los desplazamientos por nodo desde detalle (el
    # evaluador solo devuelve el maximo). Usamos la distancia al centroide
    # como proxy visual para colorear.
    cx, cy, cz = nodos[:, 0].mean(), nodos[:, 1].mean(), nodos[:, 2].mean()
    dist_centro = np.sqrt(
        (nodos[:, 0] - cx) ** 2 +
        (nodos[:, 1] - cy) ** 2 +
        (nodos[:, 2] - cz) ** 2
    )

    fig = plt.figure(figsize=(14, 5))

    # --- Subplot 1: scatter 3D coloreado ---
    ax1 = fig.add_subplot(131, projection="3d")
    sc  = ax1.scatter(
        nodos[:, 0], nodos[:, 1], nodos[:, 2],
        c=dist_centro, cmap="plasma", s=8, alpha=0.7,
    )
    plt.colorbar(sc, ax=ax1, pad=0.1, label="Dist. centroide [mm]")
    ax1.set_xlabel("X [mm]"); ax1.set_ylabel("Y [mm]"); ax1.set_zlabel("Z [mm]")
    ax1.set_title("Lattice (proxy visual)")

    # --- Subplot 2: tabla de desplazamientos por orientacion ---
    ax2 = fig.add_subplot(132)
    ax2.axis("off")
    filas = [["Orientacion", "desp_max [mm]", "OK"]]
    for ori_name in sorted(por_ori.keys()):
        r = por_ori[ori_name]
        if r.get("ok"):
            d = f"{r['desp_max_mm']:.4f}"
            ok_str = "OK"
        else:
            d = "ERROR"
            ok_str = r.get("error", "?")[:20]
        filas.append([ori_name, d, ok_str])
    tabla = ax2.table(cellText=filas[1:], colLabels=filas[0],
                      loc="center", cellLoc="center")
    tabla.auto_set_font_size(True)
    tabla.scale(1.2, 1.5)
    ax2.set_title("Desplazamientos por orientacion")

    # --- Subplot 3: histograma de desp por orientacion ---
    ax3 = fig.add_subplot(133)
    oris_ok = [(k, v["desp_max_mm"]) for k, v in sorted(por_ori.items())
               if v.get("ok") and v["desp_max_mm"] is not None]
    if oris_ok:
        ks, vs = zip(*oris_ok)
        colores = ["tab:red" if k == ori_peor else "tab:blue" for k in ks]
        ax3.bar(ks, vs, color=colores)
        ax3.set_xlabel("Orientacion"); ax3.set_ylabel("desp_max [mm]")
        ax3.set_title("Peor orientacion en rojo")
        ax3.tick_params(axis="x", rotation=45)

    plt.suptitle(titulo, fontsize=10, y=1.01)
    plt.tight_layout()
    plt.savefig(out_png, dpi=130, bbox_inches="tight")
    plt.close()


# ---------------------------------------------------------------------------
# Render de deformada para ruta gyroide
# ---------------------------------------------------------------------------

def _render_gyroide(detalle: dict, out_png: str, titulo: str):
    """Barras de desplazamiento por orientacion para el caso gyroide."""
    por_ori = detalle.get("por_orientacion", {})
    ori_peor = detalle.get("orientacion_peor") or detalle.get("orientacion_worst")

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    # --- Barras por orientacion ---
    ax1 = axes[0]
    oris_ok = [(k, v["desp_max_mm"]) for k, v in sorted(por_ori.items())
               if v.get("ok") and v["desp_max_mm"] is not None]
    if oris_ok:
        ks, vs = zip(*oris_ok)
        colores = ["tab:red" if k == ori_peor else "tab:orange" for k in ks]
        ax1.bar(ks, vs, color=colores)
        ax1.set_xlabel("Orientacion impacto")
        ax1.set_ylabel("Desplazamiento max [mm]")
        ax1.set_title("Despl. por orientacion (rojo=peor)")
        ax1.tick_params(axis="x", rotation=45)

    # --- Tabla resumen ---
    ax2 = axes[1]
    ax2.axis("off")
    filas = [["Metrica", "Valor"]]
    filas.append(["masa_g", f"{detalle.get('masa_g', '?'):.4g}"])
    filas.append(["volumen_mm3", f"{detalle.get('volumen_mm3', '?'):.2f}"])
    filas.append(["F_eq_N", f"{detalle.get('F_eq_N', '?'):.1f}"])
    filas.append(["n_nodos", str(detalle.get("n_nodos", "?"))])
    filas.append(["n_hexas", str(detalle.get("n_hexas", "?"))])
    filas.append(["desp_peor_mm", f"{detalle.get('desp_peor_mm', '?'):.6g}"])
    filas.append(["ori_peor", str(ori_peor)])
    tabla = ax2.table(cellText=filas[1:], colLabels=filas[0],
                      loc="center", cellLoc="center")
    tabla.auto_set_font_size(True)
    tabla.scale(1.2, 1.5)
    ax2.set_title("Resumen gyroide")

    plt.suptitle(titulo, fontsize=10)
    plt.tight_layout()
    plt.savefig(out_png, dpi=130, bbox_inches="tight")
    plt.close()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    if len(sys.argv) < 2:
        print("Uso: python calib_sonda.py <geometry_report.json> [grosor_mm] [ori1,ori2,...]")
        print("  grosor_mm    : default 10.0")
        print("  orientaciones: default todas (+X,-X,+Y,-Y,+Z,-Z)")
        sys.exit(1)

    report_path = sys.argv[1]
    grosor_mm   = float(sys.argv[2]) if len(sys.argv) > 2 else 10.0
    ori_arg     = sys.argv[3].split(",") if len(sys.argv) > 3 else None

    report_dir = os.path.dirname(os.path.abspath(report_path))

    with open(report_path, "r", encoding="utf-8") as f:
        report = json.load(f)

    iid       = report.get("id", "sonda")
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    tag       = f"{iid}_{timestamp}"

    F_eq_N, carga_info = calcular_carga(grosor_mm / 1000.0)

    print("=" * 68)
    print("SONDA RFC-001 rev2 §5.1")
    print(f"  Report   : {report_path}")
    print(f"  Grosor   : {grosor_mm} mm")
    print(f"  F_eq     : {F_eq_N:.1f} N  (v_term={carga_info['v_terminal_mps']:.2f} m/s, "
          f"Ec={carga_info['Ec_J']:.2f} J)")
    if ori_arg:
        print(f"  Orientac.: {ori_arg}")
    else:
        print("  Orientac.: todas (6 ortogonales)")
    print("=" * 68)

    cfg = {"orientaciones": ori_arg}

    t0 = time.time()
    masa_g, desp_max, detalle = evaluar_dual(
        report_path, grosor_mm=grosor_mm, cfg=cfg
    )
    dt = time.time() - t0

    tipo    = detalle.get("tipo_geometria", "?")
    solver  = detalle.get("solver", "?")
    ori_peor = detalle.get("orientacion_peor") or detalle.get("orientacion_worst")

    print(f"\n  Tipo geom : {tipo}  (solver: {solver})")
    print(f"  masa_g    = {masa_g:.4f} g")
    print(f"  desp_max  = {desp_max:.6f} mm  (orientacion peor: {ori_peor})")
    print(f"  Tiempo    : {dt:.2f} s")
    if detalle.get("valido") is False:
        print(f"  ** NO VALIDO (filtro de mecanismo): {detalle.get('motivo_invalido')}")

    # --- Reacciones (solo beams/PyNite, extraidas en tiempo de analisis) ---
    if tipo == "lattice_beams":
        print("\n  Reacciones (beams): calculadas internamente por PyNite.")
        print("  [Para desglose por nodo, usar evaluator.py directamente con check_statics=True]")

    # --- Render PNG (OBLIGATORIO) ---
    out_png  = os.path.join(report_dir, f"sonda_{tag}.png")
    titulo   = (f"Sonda: {iid} | tipo={tipo} | grosor={grosor_mm}mm | "
                f"F_eq={F_eq_N:.1f}N\n"
                f"masa={masa_g:.3f}g | desp_peor={desp_max:.4f}mm ({ori_peor})")

    if tipo == "lattice_beams":
        graph_path = detalle.get("graph_path")
        if graph_path and os.path.exists(graph_path):
            from evaluator import cargar_grafo
            g = cargar_grafo(graph_path)
            _render_beams(g, detalle, out_png, grosor_mm, titulo)
        else:
            print("  ADVERTENCIA: no se encontro lattice_graph para el render.")
            # Render minimo con tabla
            _render_gyroide(detalle, out_png, titulo)
    else:
        _render_gyroide(detalle, out_png, titulo)

    print(f"\n  PNG guardado: {out_png}")

    # --- JSON de metricas ---
    out_json = os.path.join(report_dir, f"sonda_{tag}.json")
    metricas = {
        "id":               iid,
        "timestamp":        timestamp,
        "report_path":      report_path,
        "grosor_mm":        grosor_mm,
        "F_eq_N":           F_eq_N,
        "carga_info":       {k: v for k, v in carga_info.items() if k != "limitacion"},
        "orientaciones":    ori_arg,
        "tipo_geometria":   tipo,
        "solver":           solver,
        "masa_g":           masa_g,
        "desp_max_mm":      desp_max,
        "orientacion_peor": ori_peor,
        "por_orientacion":  detalle.get("por_orientacion", {}),
        "tiempo_s":         round(dt, 2),
        "limitacion":       detalle.get("limitacion", ""),
        "png":              out_png,
    }
    with open(out_json, "w", encoding="utf-8") as jf:
        json.dump(metricas, jf, indent=2, ensure_ascii=False)

    print(f"  JSON guardado: {out_json}")
    print(f"\n  LIMITACION: {detalle.get('limitacion', '')[:100]}...")
    return out_png, out_json


if __name__ == "__main__":
    main()
