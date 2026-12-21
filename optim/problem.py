# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Problema pymoo del RFC-001: puente C#<->Python por archivos JSON.

_evaluate recibe la poblacion completa (no elementwise) y por GENERACION:
  1) escribe batch_g###.json con los genotipos,
  2) lanza UNA vez el generador C# en modo `graph-batch` (C# puro, sin PicoGK),
  3) por individuo lee el grafo, calcula f1 (masa, volumen analitico) y f2
     (desplazamiento, frame-FEM PyNite), y aplica las restricciones como G.

Restricciones (convencion pymoo: G <= 0 es factible). NO se confia en que el
optimizador las respete solo (RFC §2): se calculan explicitamente.
"""
import os
import sys
import json
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np                                                  # noqa: E402
from pymoo.core.problem import Problem                              # noqa: E402
from evaluator import cargar_grafo, volumen_analitico_mm3, desplazamiento_max_mm   # noqa: E402
from tpu_material import TPU                                        # noqa: E402
from cs_run import run_cs                                           # noqa: E402

_BIG = 1.0e9   # penalizacion para individuos invalidos / FEM fallido


class ProtectorProblem(Problem):
    def __init__(self, cfg):
        self.cfg = cfg
        self.gen = 0
        super().__init__(
            n_var=4,
            n_obj=2,
            n_ieq_constr=3,
            xl=np.array([cfg["radioExt"][0], cfg["radioInt"][0], cfg["paso"][0], cfg["grosor"][0]]),
            xu=np.array([cfg["radioExt"][1], cfg["radioInt"][1], cfg["paso"][1], cfg["grosor"][1]]),
        )

    def _evaluate(self, X, out, *args, **kwargs):
        cfg = self.cfg
        n = X.shape[0]
        bridge = cfg["bridge_dir"]
        os.makedirs(bridge, exist_ok=True)

        # 1) batch de parametros para esta poblacion
        ids, batch = [], []
        for k in range(n):
            rext, rint, paso, grosor = (float(v) for v in X[k])
            iid = f"g{self.gen:03d}_i{k:03d}"
            ids.append(iid)
            batch.append({
                "id": iid,
                "RadioVigaExterior": rext,
                "RadioVigaInterior": rint,
                "PasoCelda": paso,
                "GrosorProtector": grosor,
                "ResolucionVoxel": cfg["voxel_print"],
                "DimensionesCaja": cfg["caja"],
                "DiametroBoquilla": cfg["boquilla"],
                "ExportarStl": False,
                "Topologia": cfg.get("topologia", "ortogonal"),   # RFC-002
                "FormaMacro": cfg.get("forma", "caja"),            # RFC-002
                "LadosPrisma": int(cfg.get("lados", 6)),           # RFC-002 (forma=prisma: 3,5,6,8...)
                "RutaMallaMacro": cfg.get("ruta_malla", ""),       # RFC-002 (forma=malla)
            })
        batch_path = os.path.join(bridge, f"batch_g{self.gen:03d}.json")
        with open(batch_path, "w", encoding="utf-8") as f:
            json.dump(batch, f)

        # 2) generador C# (un proceso por generacion). Malla usa PicoGK (graph-malla-batch);
        #    el resto es C# puro (graph-batch, sin ventana).
        modo = "graph-malla-batch" if cfg.get("forma") == "malla" else "graph-batch"
        run_cs(cfg["cs_cmd"] + [modo, batch_path, bridge],
               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # 3) objetivos + restricciones por individuo
        F = np.full((n, 2), _BIG, dtype=float)
        G = np.zeros((n, 3), dtype=float)
        for k, iid in enumerate(ids):
            rext, rint, paso, grosor = (float(v) for v in X[k])
            G[k, 0] = rext - rint                       # radioExt < radioInt
            G[k, 1] = cfg["boquilla"] - 2.0 * rext      # 2*radioExt >= boquilla (G12)
            G[k, 2] = 3.0 * cfg["voxel_print"] - rext   # G3: radioExt >= 3*voxel_impresion

            rep_path = os.path.join(bridge, f"geometry_report_{iid}.json")
            graph_path = os.path.join(bridge, f"lattice_graph_{iid}.json")
            ok = False
            if os.path.exists(rep_path):
                with open(rep_path, encoding="utf-8") as f:
                    ok = json.load(f).get("ok", False)
            if ok and os.path.exists(graph_path):
                try:
                    g = cargar_grafo(graph_path)
                    F[k, 0] = volumen_analitico_mm3(g) * TPU.densidad_g_mm3   # masa [g]
                    F[k, 1] = desplazamiento_max_mm(g)[0]                     # desplazamiento [mm]
                except Exception:
                    pass   # queda con penalizacion _BIG

        out["F"] = F
        out["G"] = G
        self.gen += 1
