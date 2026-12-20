"""Compara frentes 1U con masa acoplada vs v1.0.0. Uso: python comparar_v1.py <raiz_proyecto>"""
import sys, os, csv, json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = sys.argv[1]
sys.path.insert(0, os.path.join(ROOT, "optim"))
from impact_load import F_eq_desde_grosor_mm
from seleccion_frente import indice_rodilla

OUT = os.path.join(ROOT, "resultados_1U_masa_acoplada")
M_CS = 1.33
RUTAS = {
    "beams":   (os.path.join(ROOT, "resultados_beams_1U", "frente_pareto_beams_1U.csv"),
                os.path.join(OUT, "beams", "frente_pareto_beams_1U.csv")),
    "gyroide": (os.path.join(ROOT, "optim", "resultados_gyroide_1U", "frente_pareto_gyroide_1U.csv"),
                os.path.join(OUT, "gyroide", "frente_pareto_gyroide_1U.csv")),
}


def leer(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def no_dominados(F):
    n = len(F); keep = np.ones(n, bool)
    for i in range(n):
        for j in range(n):
            if i != j and np.all(F[j] <= F[i]) and np.any(F[j] < F[i]):
                keep[i] = False; break
    return keep


resumen = {}
fig, axs = plt.subplots(1, 2, figsize=(14, 6))
for ax, (ruta, (p_old, p_new)) in zip(axs, RUTAS.items()):
    old, new = leer(p_old), leer(p_new)
    Fo = np.array([[float(r["masa_g"]), float(r["desplazamiento_mm"])] for r in old])
    Fn = np.array([[float(r["masa_g"]), float(r["desplazamiento_mm"])] for r in new])
    go = np.array([float(r["GrosorProtector"]) for r in old])
    gn = np.array([float(r["GrosorProtector"]) for r in new])
    feq_old = np.array([F_eq_desde_grosor_mm(g, D_p=1.10) for g in go])
    feq_new = np.array([float(r["F_eq_N"]) for r in new])
    # masa usada en la carga (beams: analitica del bucle; gyroide: = masa_g)
    m_carga_new = np.array([float(r.get("masa_carga_g", r["masa_g"])) for r in new])
    # Re-escalado post-hoc del frente v1.0.0 (FEM lineal: desp ~ F ~ m_total^2)
    fac = ((M_CS + Fo[:, 0] / 1000.0) / M_CS) ** 2
    Fo_res = np.column_stack([Fo[:, 0], Fo[:, 1] * fac])
    nd = no_dominados(Fo_res)
    ir_o, ir_n = indice_rodilla(Fo), indice_rodilla(Fn)
    resumen[ruta] = {
        "v1": {"n": len(Fo), "masa_g": [Fo[:, 0].min(), Fo[:, 0].max()],
               "desp_mm": [Fo[:, 1].min(), Fo[:, 1].max()],
               "F_eq_N": [feq_old.min(), feq_old.max()],
               "grosor_mm": [go.min(), go.max()],
               "rodilla_utopia": {"masa_g": Fo[ir_o, 0], "desp_mm": Fo[ir_o, 1]},
               "rodilla_n_medios": {"masa_g": Fo[len(Fo)//2, 0], "desp_mm": Fo[len(Fo)//2, 1]}},
        "acoplada": {"n": len(Fn), "masa_g": [Fn[:, 0].min(), Fn[:, 0].max()],
                     "desp_mm": [Fn[:, 1].min(), Fn[:, 1].max()],
                     "F_eq_N": [feq_new.min(), feq_new.max()],
                     "m_total_kg": [M_CS + m_carga_new.min()/1000, M_CS + m_carga_new.max()/1000],
                     "grosor_mm": [gn.min(), gn.max()],
                     "n_desp_mayor_1e3": int((Fn[:, 1] > 1e3).sum()),
                     "rodilla_utopia": {"masa_g": Fn[ir_n, 0], "desp_mm": Fn[ir_n, 1],
                                        "x": {k: new[ir_n][k] for k in list(new[ir_n].keys())[2:6]}}},
        "v1_reescalado_posthoc": {
            "factor_desp": [fac.min(), fac.max()],
            "desp_mm": [Fo_res[:, 1].min(), Fo_res[:, 1].max()],
            "n_siguen_no_dominados": int(nd.sum()),
            "dominados_masa_g": Fo[~nd, 0].round(1).tolist(),
        },
    }
    ax.plot(Fo[:, 0], Fo[:, 1], "o-", c="gray", alpha=.7, label="v1.0.0 (m=1.33 kg)")
    ax.plot(Fo_res[:, 0], Fo_res[:, 1], "x--", c="tab:red", alpha=.7,
            label="v1.0.0 re-escalado post-hoc (x (m_tot/1.33)^2)")
    ax.plot(Fn[:, 0], Fn[:, 1], "s-", c="tab:blue", label="masa acoplada (re-optimizado)")
    ax.scatter([Fn[ir_n, 0]], [Fn[ir_n, 1]], s=200, facecolors="none", edgecolors="k",
               label="rodilla (utopia norm.) acoplada")
    ax.set_yscale("log"); ax.set_xlabel("Masa [g]"); ax.set_ylabel("Desplazamiento max [mm] (log)")
    ax.set_title(f"{ruta} 1U: v1.0.0 vs masa acoplada"); ax.grid(True, alpha=.3, which="both")
    ax.legend(fontsize=8)
plt.tight_layout()
plt.savefig(os.path.join(OUT, "comparacion_v1_vs_acoplada.png"), dpi=150)


def conv(o):
    if isinstance(o, (np.floating, np.integer)): return o.item()
    raise TypeError(type(o))


with open(os.path.join(OUT, "comparacion_v1_vs_acoplada.json"), "w", encoding="utf-8") as f:
    json.dump(resumen, f, indent=2, ensure_ascii=False, default=conv)
print(json.dumps(resumen, indent=1, default=conv))
