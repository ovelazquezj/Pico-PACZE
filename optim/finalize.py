# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Finalizacion (Nivel 2 parcial, RFC §5): para representativos del frente, recalcula
el VOLUMEN EXACTO con PicoGK y exporta su STL.

Fuente preferida: frente_imprimible.csv (candidatos VIABLES tras el filtro de
imprimibilidad). Si no existe, usa frente_pareto.csv completo.

Representativos: mas ligero, rodilla (punto mas cercano a la "utopia" = min masa y
min desplazamiento, normalizados) y mas rigido. Los STL se nombran por su INDICE de
Pareto (finalista_<idx>.stl) para trazarlos a frente_pareto.csv. Voxel por finalista
= radioExt/3 (el mas grueso que respeta G3 -> STL manejable).
"""
import os
import sys
import json
import csv
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_optimization import build_cfg, HERE   # noqa: E402
from cs_run import run_cs                       # noqa: E402

RES = os.path.join(HERE, "resultados")


def cargar_fuente():
    imp = os.path.join(RES, "frente_imprimible.csv")
    full = os.path.join(RES, "frente_pareto.csv")
    path = imp if os.path.exists(imp) else full
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return path, rows


def main():
    path, rows = cargar_fuente()
    if not rows:
        print("Frente vacio o inexistente; corre run_optimization.py (y filtrar_imprimibles.py).")
        return

    data = []
    for pos, r in enumerate(rows):
        data.append({
            "idx": int(float(r["idx_pareto"])) if "idx_pareto" in r else pos,
            "masa": float(r["masa_g"]),
            "despl": float(r["desplazamiento_mm"]),
            "rext": float(r["RadioVigaExterior"]),
            "rint": float(r["RadioVigaInterior"]),
            "paso": float(r["PasoCelda"]),
            "grosor": float(r["GrosorProtector"]),
        })
    data.sort(key=lambda d: d["masa"])

    masas = [d["masa"] for d in data]
    despls = [d["despl"] for d in data]
    m0, m1 = min(masas), max(masas)
    d0, d1 = min(despls), max(despls)

    def dist_utopia(d):
        mn = (d["masa"] - m0) / (m1 - m0) if m1 > m0 else 0.0
        dn = (d["despl"] - d0) / (d1 - d0) if d1 > d0 else 0.0
        return (mn * mn + dn * dn) ** 0.5

    # etiqueta -> individuo (sin duplicar idx)
    candidatos = [("mas_ligero", data[0]), ("rodilla", min(data, key=dist_utopia)), ("mas_rigido", data[-1])]
    elegidos = {}
    for etq, d in candidatos:
        if d["idx"] not in elegidos:
            elegidos[d["idx"]] = etq

    cfg = build_cfg()
    fin_dir = os.path.join(RES, "finalistas")
    os.makedirs(fin_dir, exist_ok=True)

    print(f"Fuente: {os.path.basename(path)} ({len(data)} candidatos). "
          f"Voxelizando {len(elegidos)} representativos (voxel = radioExt/3, G3-valido)...")

    resumen = []
    for idx, etq in elegidos.items():
        d = next(x for x in data if x["idx"] == idx)
        voxel = round(d["rext"] / 3.05, 4)   # coarsest G3-valido
        dto = {
            "id": f"finalista_{idx}",
            "RadioVigaExterior": d["rext"],
            "RadioVigaInterior": d["rint"],
            "PasoCelda": d["paso"],
            "GrosorProtector": d["grosor"],
            "ResolucionVoxel": voxel,
            "DimensionesCaja": cfg["caja"],
            "DiametroBoquilla": cfg["boquilla"],
            "ExportarStl": True,
        }
        pth = os.path.join(fin_dir, f"finalista_{idx}_params.json")
        with open(pth, "w", encoding="utf-8") as f:
            json.dump(dto, f, indent=2)
        run_cs(cfg["cs_cmd"] + ["generate", pth, fin_dir], check=True)
        resumen.append((idx, etq, d, voxel))

    print("\nFINALISTAS VIABLES — volumen PicoGK exacto + STL:")
    for idx, etq, d, voxel in resumen:
        rep_path = os.path.join(fin_dir, f"geometry_report_finalista_{idx}.json")
        vol = "?"
        if os.path.exists(rep_path):
            with open(rep_path, encoding="utf-8") as f:
                rep = json.load(f)
            vol = f"{rep.get('volumen_mm3', 0):.1f}" if rep.get("ok") else f"INVALIDO({rep.get('error')})"
        print(f"  [{etq:>11}] idx={idx:>2}  masa={d['masa']:.1f}g  despl={d['despl']:.5f}mm  "
              f"vol_PicoGK={vol}mm3  voxel={voxel}mm  -> finalista_{idx}.stl")
    print(f"\nSTL en: {fin_dir}")


if __name__ == "__main__":
    main()
