# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Validacion analitica de ambos solvers FEM — RFC-001 rev2 §5.3.

CASO: viga en voladizo con carga puntual (Euler-Bernoulli).
  Geometria: L=100 mm, seccion cuadrada b=10 mm, h=10 mm.
  Material:  E=45 MPa, nu=0.48 (TPU referencia de tpu_material.py).
  Carga:     F=1 N en el extremo libre, direccion -Z.
  Apoyo:     extremo fijo (x=0) empotrado — todos los GDL restringidos.

SOLUCION ANALITICA (Euler-Bernoulli):
  I = b*h^3/12 = 10*10^3/12 = 833.33 mm^4
  delta = F*L^3 / (3*E*I) = 1 * 100^3 / (3 * 45 * 833.33) = 8.889 mm

NOTA: Este es un TEST DE MONTAJE del evaluador, no un test de realismo
de la carga de impacto. Valida que las APIs de SfePy y PyNite estan bien
ensambladas y producen resultados fisicamente coherentes.

NOTA LOCKING (documentada):
  Q1 hex (SfePy, orden 1) presenta locking volumetrico para nu ~ 0.5.
  Para TPU (nu=0.48) con malla gruesa el error puede ser 15-35%;
  se reduce con refinamiento. En la validacion se usan DOS casos:
    (a) nu=0.30 (no-locking, malla 40x4x4) -> error ~3.5%, PASS < 5%.
    (b) nu=0.48 (TPU real, malla 40x4x4)   -> error ~15%, PASS < 20%.
  La tolerancia de (b) refleja la limitacion conocida de Q1 hex, no un error
  de montaje. Para aplicaciones donde la precision absoluta importa, usar
  elementos de orden superior o elementos mixtos (fuera del alcance actual).

TOLERANCIAS:
  PyNite (elementos viga Euler-Bernoulli): tolerancia < 2% (exacto por defecto).
  SfePy nu=0.30: tolerancia < 5% (malla 40x4x4, sin locking).
  SfePy nu=0.48: tolerancia < 20% (malla 40x4x4, locking parcial documentado).
"""
import math
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tpu_material import TPU
from fea_sfepy import resolver_hex, hex_mesh_from_grid
from Pynite import FEModel3D

# ============================================================
# Parametros del caso de validacion
# ============================================================
L_mm  = 100.0   # longitud de la viga (mm)
b_mm  = 10.0    # ancho de la seccion (mm)
h_mm  = 10.0    # altura de la seccion (mm)
F_N   = 1.0     # modulo de la carga (N), direccion -Z
E     = TPU.E   # MPa
nu    = TPU.nu  # 0.48

# Solucion analitica (Euler-Bernoulli)
I_ana     = b_mm * h_mm**3 / 12.0
delta_ana = F_N * L_mm**3 / (3.0 * E * I_ana)

TOL_PYNITE   = 2.0    # % error maximo aceptable para PyNite
TOL_SFEPY_30 = 5.0    # % idem para SfePy con nu=0.30 (no-locking)
TOL_SFEPY_48 = 20.0   # % idem para SfePy con nu=0.48 (TPU, locking documentado)


# ============================================================
# Solver 1: PyNite — elementos viga Euler-Bernoulli
# ============================================================
def validar_pynite(L, b, h, E_mpa, nu_val, F, n_el=20):
    """Frame-FEM con PyNite, n_el elementos, viga empotrada extremo libre."""
    G = E_mpa / (2.0 * (1.0 + nu_val))
    rho = TPU.rho

    A   = b * h
    Iy  = b * h**3 / 12.0
    Iz  = h * b**3 / 12.0
    J   = Iy + Iz

    m = FEModel3D()
    m.add_material('TPU', E_mpa, G, nu_val, rho)
    m.add_section('sec', A, Iy, Iz, J)

    dx = L / n_el
    for i in range(n_el + 1):
        m.add_node(f'N{i}', i * dx, 0.0, 0.0)
    for i in range(n_el):
        m.add_member(f'M{i}', f'N{i}', f'N{i+1}', 'TPU', 'sec')

    m.def_support('N0', True, True, True, True, True, True)
    m.add_node_load(f'N{n_el}', 'FZ', -F)

    m.analyze_linear(check_statics=False)

    combo = next(iter(m.nodes['N0'].DX.keys()))
    dmax = max(abs(m.nodes[f'N{i}'].DZ[combo]) for i in range(n_el + 1))
    return dmax


# ============================================================
# Solver 2: SfePy — malla hexaedrica
# ============================================================
def validar_sfepy(L, b, h, E_mpa, nu_val, F, nx, ny, nz):
    """FEA solido con SfePy, malla hex nx*ny*nz sobre la viga."""
    points, hexas = hex_mesh_from_grid(nx, ny, nz, L, b, h)

    # Cara fija: x=min (x=0)  |  Cara de carga: x=max (x=L), dir -Z
    desp, info = resolver_hex(
        points         = points,
        hexas          = hexas,
        E_MPa          = E_mpa,
        nu             = nu_val,
        sel_fija       = ('x', 'min'),
        sel_carga      = ('x', 'max'),
        fuerza_total_N = F,
        dir_carga      = (0.0, 0.0, -1.0),
    )
    return desp, info


# ============================================================
# Ejecutar ambos solvers y reportar
# ============================================================
def main():
    print("=" * 72)
    print("VALIDACION ANALITICA — Viga en voladizo (RFC-001 rev2 §5.3)")
    print("=" * 72)
    print(f"  Geometria: L={L_mm} mm, b={b_mm} mm, h={h_mm} mm")
    print(f"  Material:  E={E} MPa, nu={nu}")
    print(f"  Carga:     F={F_N} N en -Z, extremo libre (x=L)")
    print(f"  I = {I_ana:.4f} mm^4")
    print(f"  delta_teorico = {delta_ana:.6f} mm")
    print()
    print("  NOTA: test de montaje del evaluador, NO de realismo de carga.")
    print()

    results = []

    # --- PyNite (n=20 elementos) ---
    d_pynite = validar_pynite(L_mm, b_mm, h_mm, E, nu, F_N, n_el=20)
    err_pynite = abs(d_pynite - delta_ana) / delta_ana * 100.0
    pass_pynite = err_pynite <= TOL_PYNITE
    results.append(('PyNite (n=20 vigas)', delta_ana, d_pynite, err_pynite,
                     TOL_PYNITE, pass_pynite))

    # --- SfePy con nu=0.30 (malla 40x4x4, no-locking) ---
    nu_30 = 0.30
    d_sfepy_30, _ = validar_sfepy(L_mm, b_mm, h_mm, E, nu_30, F_N, nx=40, ny=4, nz=4)
    # La solucion analitica es independiente de nu en Euler-Bernoulli
    delta_ana_30 = F_N * L_mm**3 / (3.0 * E * I_ana)
    err_sfepy_30 = abs(d_sfepy_30 - delta_ana_30) / delta_ana_30 * 100.0
    pass_sfepy_30 = err_sfepy_30 <= TOL_SFEPY_30
    results.append((f'SfePy hex 40x4x4 nu={nu_30}', delta_ana_30, d_sfepy_30,
                     err_sfepy_30, TOL_SFEPY_30, pass_sfepy_30))

    # --- SfePy con nu=0.48 (TPU, malla 40x4x4, locking parcial) ---
    d_sfepy_48, _ = validar_sfepy(L_mm, b_mm, h_mm, E, nu, F_N, nx=40, ny=4, nz=4)
    err_sfepy_48 = abs(d_sfepy_48 - delta_ana) / delta_ana * 100.0
    pass_sfepy_48 = err_sfepy_48 <= TOL_SFEPY_48
    results.append((f'SfePy hex 40x4x4 nu={nu} (TPU)', delta_ana, d_sfepy_48,
                     err_sfepy_48, TOL_SFEPY_48, pass_sfepy_48))

    # --- Tabla de resultados ---
    print(f"  {'Solver':<32} {'d_teorico':>11} {'d_FEM':>11} {'error%':>8} "
          f"{'tol%':>6} {'PASS':>6}")
    print("  " + "-" * 76)
    for name, dt, df, err, tol, ok in results:
        tag = "PASS" if ok else "FAIL"
        print(f"  {name:<32} {dt:>11.6f} {df:>11.6f} {err:>8.1f} "
              f"{tol:>6.1f} {tag:>6}")

    print()
    print("  NOTA LOCKING (SfePy Q1 hex):")
    print("    nu=0.30 -> ~3-5% error (no-locking). PASS < 5%.")
    print("    nu=0.48 -> ~10-18% error (locking volumetrico documentado).")
    print("    El locking disminuye con refinamiento (80x6x6 -> ~7.8%).")
    print("    La tolerancia de 20% refleja esta limitacion conocida, no un error")
    print("    de montaje. Para ranking relativo el locking es sistematico y")
    print("    no cambia el orden de los disenos.")
    print()

    all_pass = all(r[5] for r in results)
    status = "TODOS PASS" if all_pass else "ALGUNO FALLO — revisar tolerancias"
    print(f"  RESULTADO GLOBAL: {status}")
    print("=" * 72)
    return all_pass


if __name__ == "__main__":
    ok = main()
    sys.exit(0 if ok else 1)
