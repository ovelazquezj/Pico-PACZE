# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Un EXPERIMENTO = una corrida NSGA-II para (forma, topologia, seed). RFC-002 §5.

Deja un PAQUETE DE EVIDENCIA inmutable y autodescrito, recuperable para analisis:
  optim/experimentos/<stamp>_<fase>_<forma>_<topo>_seed<N>/
    run_manifest.json   (proveniencia: config, seed, versiones, git commit, comando)
    frente_pareto.csv / .png / meta.json
    frente_imprimible.csv  (filtro de imprimibilidad + umbrales usados)
    log.txt   (stdout verbose de NSGA-II)
    bridge/   (intermedios; los grafos voluminosos se limpian al final)
Actualiza optim/experimentos/registro.csv e INDEX.md (registro navegable).
"""
import os
import sys
import io
import json
import csv
import time
import glob
import subprocess
import datetime
import contextlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np                                              # noqa: E402
from pymoo.algorithms.moo.nsga2 import NSGA2                    # noqa: E402
from pymoo.operators.crossover.sbx import SBX                   # noqa: E402
from pymoo.operators.mutation.pm import PM                      # noqa: E402
from pymoo.operators.sampling.rnd import FloatRandomSampling    # noqa: E402
from pymoo.optimize import minimize                             # noqa: E402
import matplotlib                                               # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                 # noqa: E402

from problem import ProtectorProblem                            # noqa: E402
from run_optimization import build_cfg, HERE                    # noqa: E402
from tpu_material import TPU                                    # noqa: E402

EXP = os.path.join(HERE, "experimentos")


def _git_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"],
                                       cwd=HERE, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "n/a"


def _versiones():
    import pymoo
    import Pynite
    import numpy
    dotnet = "?"
    try:
        dotnet = subprocess.check_output(["dotnet", "--version"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        pass
    return {"picogk": "2.2.0", "pymoo": pymoo.__version__,
            "pynite": getattr(Pynite, "__version__", "?"), "numpy": numpy.__version__,
            "dotnet": dotnet, "git_commit": _git_commit()}


def _filtrar(F, X, diam_min, paso_max, boquilla, edir):
    """Filtro de imprimibilidad: Ø viga >= diam_min Y paso <= paso_max. Escribe frente_imprimible.csv."""
    viables = []
    for i in range(len(F)):
        rext, _, paso = float(X[i, 0]), float(X[i, 1]), float(X[i, 2])
        if 2.0 * rext >= diam_min and paso <= paso_max:
            viables.append(i)
    with open(os.path.join(edir, "frente_imprimible.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["idx_pareto", "masa_g", "desplazamiento_mm", "RadioVigaExterior",
                    "RadioVigaInterior", "PasoCelda", "GrosorProtector", "diam_viga_min_mm"])
        for i in viables:
            w.writerow([i, f"{F[i,0]:.6g}", f"{F[i,1]:.6g}", *[f"{v:.4f}" for v in X[i]], round(2*float(X[i,0]), 4)])
    return len(viables)


def _actualizar_indice(nombre, man, n_imprimibles):
    os.makedirs(EXP, exist_ok=True)
    reg = os.path.join(EXP, "registro.csv")
    nuevo = not os.path.exists(reg)
    with open(reg, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(["id_experimento", "fase", "forma", "topologia", "seed",
                        "n_frente", "n_imprimibles", "tiempo_s", "fecha_utc"])
        c = man["config"]
        w.writerow([nombre, man["fase"], c["forma_macro"], c["topologia"], man["nsga2"]["seed"],
                    man["resultado"]["n_frente"], n_imprimibles, man["resultado"]["tiempo_s"],
                    man["fecha_utc"]])
    idx = os.path.join(EXP, "INDEX.md")
    if not os.path.exists(idx):
        with open(idx, "w", encoding="utf-8") as f:
            f.write("# Registro de experimentos RFC-002\n\n"
                    "| id | fase | forma | topología | seed | #frente | #imprimibles | t(s) |\n"
                    "|---|---|---|---|---|---|---|---|\n")
    with open(idx, "a", encoding="utf-8") as f:
        c = man["config"]
        f.write(f"| {nombre} | {man['fase']} | {c['forma_macro']} | {c['topologia']} | "
                f"{man['nsga2']['seed']} | {man['resultado']['n_frente']} | {n_imprimibles} | "
                f"{man['resultado']['tiempo_s']} |\n")


def correr(fase, forma, topo, seed=1, pop=14, gen=7, noff=7,
           caja=(22, 18, 14), paso=(5.0, 8.0), grosor=(8.0, 12.0),
           diam_min=1.0, paso_max=6.0, limpiar_bridge=True, ruta_malla="", lados=6):
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    # etiqueta que distingue prismas por N lados (prisma3/prisma5/...) sin romper el contrato C# (forma="prisma")
    etq = forma if forma != "prisma" else f"prisma{lados}"
    nombre = f"{stamp}_{fase}_{etq}_{topo}_seed{seed}"
    edir = os.path.join(EXP, nombre)
    bridge = os.path.join(edir, "bridge")
    os.makedirs(bridge, exist_ok=True)

    cfg = build_cfg({"forma": forma, "topologia": topo, "caja": list(caja),
                     "paso": list(paso), "grosor": list(grosor), "bridge_dir": bridge,
                     "ruta_malla": ruta_malla, "lados": lados})

    algorithm = NSGA2(pop_size=pop, n_offsprings=noff, sampling=FloatRandomSampling(),
                      crossover=SBX(prob=0.9, eta=15), mutation=PM(eta=20), eliminate_duplicates=True)

    log_buf = io.StringIO()
    t0 = time.time()
    with contextlib.redirect_stdout(log_buf):
        res = minimize(ProtectorProblem(cfg), algorithm, ("n_gen", gen), seed=seed, verbose=True)
    dt = time.time() - t0
    with open(os.path.join(edir, "log.txt"), "w", encoding="utf-8") as f:
        f.write(log_buf.getvalue())

    n_frente = 0 if res.F is None else len(np.atleast_2d(res.F))
    man = {
        "id_experimento": nombre,
        "fecha_utc": datetime.datetime.utcnow().isoformat() + "Z",
        "rfc": "RFC-002", "fase": fase,
        "config": {"forma_macro": forma, "topologia": topo, "lados_prisma": lados, "caja_mm": list(caja),
                   "voxel_print_mm": cfg["voxel_print"],
                   "rangos": {"radioExt": cfg["radioExt"], "radioInt": cfg["radioInt"],
                              "paso": list(paso), "grosor": list(grosor)}},
        "nsga2": {"pop": pop, "gen": gen, "n_offsprings": noff, "seed": seed},
        "filtro_imprimible": {"diam_min_mm": diam_min, "paso_max_mm": paso_max, "boquilla_mm": cfg["boquilla"]},
        "versiones": _versiones(),
        "material": TPU.fuente,
        "comando": f"experimento.correr('{fase}','{forma}','{topo}',seed={seed},pop={pop},gen={gen})",
        "limitacion_proxy": "FEM lineal-estatico: ORDENA rigidez relativa, NO predice colapso por impacto.",
        "resultado": {"n_frente": int(n_frente), "tiempo_s": round(dt, 1)},
    }
    with open(os.path.join(edir, "run_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, indent=2, ensure_ascii=False)

    n_imp = 0
    if n_frente > 0:
        F, X = np.atleast_2d(res.F), np.atleast_2d(res.X)
        order = np.argsort(F[:, 0]); F, X = F[order], X[order]
        with open(os.path.join(edir, "frente_pareto.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["masa_g", "desplazamiento_mm", "RadioVigaExterior",
                        "RadioVigaInterior", "PasoCelda", "GrosorProtector"])
            for i in range(len(F)):
                w.writerow([f"{F[i,0]:.6g}", f"{F[i,1]:.6g}", *[f"{v:.4f}" for v in X[i]]])
        with open(os.path.join(edir, "meta.json"), "w", encoding="utf-8") as f:
            json.dump({"n_frente": int(len(F)), "tiempo_s": round(dt, 1),
                       "forma": forma, "topologia": topo}, f, indent=2)
        plt.figure(figsize=(7, 5))
        plt.scatter(F[:, 0], F[:, 1], c="tab:blue", s=40)
        plt.xlabel("Masa [g]"); plt.ylabel("Desplazamiento max [mm]")
        plt.title(f"{forma}/{topo} — {len(F)} soluciones (seed={seed})")
        plt.grid(True, alpha=0.3)
        plt.savefig(os.path.join(edir, "frente_pareto.png"), dpi=120, bbox_inches="tight")
        plt.close()
        n_imp = _filtrar(F, X, diam_min, paso_max, cfg["boquilla"], edir)

    _actualizar_indice(nombre, man, n_imp)

    if limpiar_bridge:
        for g in glob.glob(os.path.join(bridge, "lattice_graph_*.json")) + \
                 glob.glob(os.path.join(bridge, "geometry_report_*.json")) + \
                 glob.glob(os.path.join(bridge, "batch_*.json")):
            try:
                os.remove(g)
            except OSError:
                pass

    print(f"[exp] {nombre}: frente={n_frente} imprimibles={n_imp} t={dt:.1f}s")
    return edir, man


if __name__ == "__main__":
    # uso: python experimento.py <fase> <forma> <topologia> [seed]
    fase = sys.argv[1] if len(sys.argv) > 1 else "A"
    forma = sys.argv[2] if len(sys.argv) > 2 else "caja"
    topo = sys.argv[3] if len(sys.argv) > 3 else "ortogonal"
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    correr(fase, forma, topo, seed=seed)
