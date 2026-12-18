# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Router evaluador DUAL — RFC-001 rev2 §4.

Lee un geometry_report.json y enruta al evaluador correcto segun TipoGeometria:
  "lattice_beams" (o campo "ruta_grafo" presente) -> evaluator_beams_mo (PyNite)
  "tpms_gyroid"                                   -> evaluator_gyroide    (SfePy)

Contrato de salida unificado:
  (masa_g, desp_max_mm, detalle)
  masa_g      : masa estimada en gramos.
  desp_max_mm : desplazamiento maximo en la PEOR orientacion de impacto.
  detalle     : dict con resultados por orientacion + limitacion §3.3.

LIMITACION (RFC §3.3, declarada y presente en el campo detalle['limitacion']):
  FEM lineal-cuasi-estatico. F_eq es proxy para ORDENAR disenos,
  NO para predecir colapso dinamico real, absorcion de impacto ni g del CubeSat.

NOTA: el geometry_report de la ruta beams NO incluye TipoGeometria en la version
      actual del generador C#. Se detecta por la presencia del campo 'ruta_grafo'.
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from impact_load import F_eq_desde_grosor_mm                              # noqa: E402
from evaluator_beams_mo import evaluar_beams_mo                            # noqa: E402
from evaluator_gyroide import evaluar_gyroide                              # noqa: E402
from evaluator import cargar_grafo                                         # noqa: E402

_LIMITACION = (
    "FEM lineal-cuasi-estatico (RFC §3.3): F_eq es proxy para ORDENAR disenos "
    "por rigidez relativa. NO predice colapso dinamico, absorcion de impacto "
    "real ni g que experimenta el CubeSat. Para prediccion absoluta se requiere "
    "FEA dinamico explicito o ensayo fisico de caida (Nivel 2, fuera del bucle)."
)


def evaluar_dual(
    geometry_report_path: str,
    grosor_mm: float | None = None,
    cfg: dict | None = None,
) -> tuple[float, float, dict]:
    """Evalua un diseno leyendo su geometry_report y enrutando al solver correcto.

    Args:
        geometry_report_path : ruta al geometry_report_*.json.
        grosor_mm            : grosor del protector en mm para calcular F_eq.
                               Si None, se intenta leer del report.
        cfg                  : configuracion opcional (orientaciones, etc.).

    Returns:
        (masa_g, desp_max_mm, detalle)
    """
    cfg = cfg or {}

    with open(geometry_report_path, "r", encoding="utf-8") as f:
        report = json.load(f)

    # --- Determinar tipo de geometria ---
    tipo = report.get("TipoGeometria", "")

    # Fallback: si no hay TipoGeometria pero hay ruta_grafo -> lattice_beams
    if not tipo and "ruta_grafo" in report:
        tipo = "lattice_beams"

    if not tipo:
        raise ValueError(
            f"No se puede determinar TipoGeometria del report: {geometry_report_path}\n"
            f"  Campos presentes: {list(report.keys())}"
        )

    # --- Resolver grosor ---
    if grosor_mm is None:
        grosor_mm = report.get("GrosorProtector_mm") or report.get("GrosorProtector")
    if grosor_mm is None:
        raise ValueError(
            "Se necesita grosor_mm para calcular F_eq. "
            "Pasa grosor_mm= o incluye 'GrosorProtector_mm' en el geometry_report."
        )
    grosor_mm = float(grosor_mm)

    # --- Enrutamiento ---
    if tipo == "lattice_beams":
        return _evaluar_beams(report, geometry_report_path, grosor_mm, cfg)
    elif tipo == "tpms_gyroid":
        return _evaluar_gyroide(report, geometry_report_path, grosor_mm, cfg)
    else:
        raise ValueError(
            f"TipoGeometria desconocido: '{tipo}'. "
            "Se esperaba 'lattice_beams' o 'tpms_gyroid'."
        )


def _evaluar_beams(
    report: dict,
    report_path: str,
    grosor_mm: float,
    cfg: dict,
) -> tuple[float, float, dict]:
    """Ruta beams: carga lattice_graph + evaluar_beams_mo."""
    if not report.get("ok", False):
        raise ValueError("geometry_report.ok = False; la generacion fallo.")

    report_dir = os.path.dirname(os.path.abspath(report_path))

    # Localizar lattice_graph
    ruta_grafo_raw = report.get("ruta_grafo", "")
    if not ruta_grafo_raw:
        raise ValueError("El report no tiene campo 'ruta_grafo'.")

    # Normalizar separadores Windows
    ruta_grafo_raw = ruta_grafo_raw.replace("\\", "/")

    if os.path.isabs(ruta_grafo_raw):
        graph_path = ruta_grafo_raw
    else:
        basename = os.path.basename(ruta_grafo_raw)
        cands = [
            os.path.normpath(os.path.join(report_dir, ruta_grafo_raw)),
            os.path.normpath(os.path.join(report_dir, basename)),
        ]
        graph_path = None
        for c in cands:
            if os.path.exists(c):
                graph_path = c
                break
        if graph_path is None:
            raise FileNotFoundError(
                f"No se encontro lattice_graph.\n"
                f"  ruta en report: {report['ruta_grafo']}\n"
                f"  intentados: {cands}"
            )

    g = cargar_grafo(graph_path)

    orientaciones = cfg.get("orientaciones", None)
    masa_g, peor_desp, detalle = evaluar_beams_mo(g, grosor_mm, orientaciones)

    detalle["tipo_geometria"] = "lattice_beams"
    detalle["solver"]         = "PyNite"
    detalle["graph_path"]     = graph_path
    detalle["limitacion"]     = _LIMITACION
    return masa_g, peor_desp, detalle


def _evaluar_gyroide(
    report: dict,
    report_path: str,
    grosor_mm: float,
    cfg: dict,
) -> tuple[float, float, dict]:
    """Ruta gyroide: delega a evaluator_gyroide.evaluar_gyroide."""
    orientaciones = cfg.get("orientaciones", None)
    F_eq_N = F_eq_desde_grosor_mm(grosor_mm)

    masa_g, peor_desp, detalle = evaluar_gyroide(
        geometry_report_path=report_path,
        F_eq_N=F_eq_N,
        grosor_protector_mm=grosor_mm,
        orientaciones=orientaciones,
    )

    detalle["tipo_geometria"] = "tpms_gyroid"
    detalle["solver"]         = "SfePy"
    detalle["limitacion"]     = _LIMITACION
    return masa_g, peor_desp, detalle


# ---------------------------------------------------------------------------
# CLI: smoke test del router
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import time

    if len(sys.argv) < 2:
        print("Uso: python evaluator_dual.py <geometry_report.json> [grosor_mm]")
        sys.exit(1)

    report_path = sys.argv[1]
    grosor_arg  = float(sys.argv[2]) if len(sys.argv) > 2 else None

    print(f"=== Evaluador DUAL — RFC-001 rev2 §4 ===")
    print(f"  Report: {report_path}")

    t0 = time.time()
    masa_g, desp, det = evaluar_dual(report_path, grosor_mm=grosor_arg)
    dt = time.time() - t0

    print(f"  Tipo   : {det.get('tipo_geometria')} -> solver {det.get('solver')}")
    print(f"  masa_g = {masa_g:.4f} g")
    print(f"  desp_peor = {desp:.6f} mm  (orientacion: {det.get('orientacion_peor', det.get('orientacion_worst'))})")
    print(f"  Tiempo : {dt:.2f} s")
    print(f"\n  LIMITACION: {det.get('limitacion', '')[:120]}...")
