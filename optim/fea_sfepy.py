# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Solver elástico lineal 3D sobre malla HEXAÉDRICA — SfePy (RFC-001 rev2 §4.2).

UNIDADES: longitudes mm, fuerzas N, modulos MPa (= N/mm^2) -> desplazamientos mm.

API VERIFICADA contra firmas_verificadas.md ADDENDA §C y §D.
  - stiffness_from_youngpoisson(3, E, nu)  (no stiffness_from_lame)
  - Newton({}, lin_solver=ScipyDirect({}), status=IndexedStruct())  (N4: status obligatorio)
  - dw_surface_ltr con Material val shape (1, D, 1) para vector de traccion (D=3)
  - Regiones facet por coordenada: 'vertices in (coord < tol)' con kind='facet'
  - pb.solve() devuelve state; desp = np.abs(state()).max()

API DE SELECCION DE CARA:
  sel_fija  = ('x'|'y'|'z', 'min'|'max')  — cara empotrada
  sel_carga = ('x'|'y'|'z', 'min'|'max')  — cara de carga
  'min' selecciona la cara en la coordenada MINIMA del bounding box de la malla.
  'max' selecciona la cara en la coordenada MAXIMA del bounding box.
  Retro-compatible: si el segundo elemento es un float, se usa directamente
  como valor de coordenada con la convencion antigua (< val+tol).

NOTA LOCKING (documentada):
  Q1 hex (orden 1) presenta locking volumetrico para nu cercano a 0.5.
  Con nu=0.48 (TPU) y malla gruesa el error vs analitico puede ser 15-35%;
  el locking se reduce con refinamiento. Para nu=0.48 con malla 40x4x4
  (640 hexas sobre L=100mm) el error es ~15%. La funcion es valida para
  ORDENAR disenos (ranking relativo), no para prediccion absoluta.
  Ver calib_validacion.py para la tabla de errores por nu y refinamiento.

ADVERTENCIA SILENCIOSA (firmas_verificadas.md nota sobre AddBeam):
  Analogamente, aqui la forma de 'val' para dw_surface_ltr es (1, 3, 1)
  (vector de traccion en 3D). Usar (1, 1, 3) compila pero da forma incorrecta
  y un error de shapes al resolver. Se usa (1, 3, 1) = (n_qp, D, 1).
"""
import os
import tempfile
import numpy as np
import meshio

from sfepy.discrete import (FieldVariable, Material, Integral, Equation,
                             Equations, Problem)
from sfepy.discrete.fem import Mesh, FEDomain, Field
from sfepy.terms import Term
from sfepy.discrete.conditions import Conditions, EssentialBC
from sfepy.solvers.ls import ScipyDirect
from sfepy.solvers.nls import Newton
from sfepy.mechanics.matcoefs import stiffness_from_youngpoisson
from sfepy.base.base import IndexedStruct

_AXIS_IDX = {'x': 0, 'y': 1, 'z': 2}


def _cara_expr(axis: str, side: str, bb_min: np.ndarray, bb_max: np.ndarray, tol: float) -> str:
    """Genera expresion SfePy para seleccionar una cara del bounding box.

    side='min' -> cara en el extremo inferior del eje dado.
    side='max' -> cara en el extremo superior.
    """
    idx = _AXIS_IDX[axis]
    if side == 'min':
        val = bb_min[idx]
        return f'vertices in ({axis} < {val + tol})'
    elif side == 'max':
        val = bb_max[idx]
        return f'vertices in ({axis} > {val - tol})'
    else:
        raise ValueError(f"side debe ser 'min' o 'max', got '{side}'")


def resolver_hex(
    points:         np.ndarray,
    hexas:          np.ndarray,
    E_MPa:          float,
    nu:             float,
    sel_fija:       tuple,
    sel_carga:      tuple,
    fuerza_total_N: float,
    dir_carga:      tuple[float, float, float],
    vtk_tmp:        str | None = None,
) -> tuple[float, dict]:
    """Resuelve elasticidad lineal 3D sobre malla hexaedrica.

    Args:
        points          : (N, 3) float64 — coordenadas de nodos en mm.
        hexas           : (M, 8) int32   — indices de nodos por hexaedro (orden VTK).
        E_MPa           : Modulo de Young en MPa (= N/mm^2).
        nu              : Coeficiente de Poisson.
        sel_fija        : ('eje', 'min'|'max') — cara empotrada.
                          'min' = cara en el extremo inferior del eje (p.ej. x=0).
                          'max' = cara en el extremo superior del eje (p.ej. x=L).
                          Retro-compatible: ('eje', float) usa el valor float directamente
                          con la convencion antigua (vertices con coord < float+tol).
        sel_carga       : Idem para la cara de carga.
        fuerza_total_N  : Modulo de la fuerza total en N.
                          El signo y la direccion se dan en dir_carga.
        dir_carga       : Vector unitario de la fuerza, ej (0, 0, -1) para -Z.
        vtk_tmp         : Ruta opcional del .vtk temporal. Si None, usa tempfile.

    Returns:
        (desp_max_mm, info)  donde info contiene detalles del problema.
    """
    # --- Validacion de entrada ---
    if len(hexas) == 0:
        raise ValueError("resolver_hex: malla vacia (0 hexaedros)")
    if E_MPa <= 0:
        raise ValueError(f"resolver_hex: E_MPa debe ser > 0, got {E_MPa}")
    if nu <= 0 or nu >= 0.5:
        raise ValueError(f"resolver_hex: nu debe estar en (0, 0.5), got {nu}")

    points = np.asarray(points, dtype=np.float64)
    hexas  = np.asarray(hexas,  dtype=np.int32)

    # Bounding box para generacion de regiones
    bb_min = points.min(axis=0)
    bb_max = points.max(axis=0)
    bb_span = bb_max - bb_min
    tol = 1e-4 * float(bb_span.max())

    # --- Escribir malla VTK temporal ---
    if vtk_tmp is None:
        fd, vtk_tmp = tempfile.mkstemp(suffix='.vtk', prefix='sfepy_hex_')
        os.close(fd)
        _rm_vtk = True
    else:
        _rm_vtk = False

    m_io = meshio.Mesh(points, [('hexahedron', hexas)])
    meshio.write(vtk_tmp, m_io)

    try:
        # --- Dominio SfePy ---
        mesh   = Mesh.from_file(vtk_tmp)
        domain = FEDomain('domain', mesh)
        omega  = domain.create_region('Omega', 'all')

        # --- Expresiones de region ---
        def _region_expr(sel):
            axis, side = sel[0], sel[1]
            if isinstance(side, str):
                return _cara_expr(axis, side, bb_min, bb_max, tol)
            else:
                # Retro-compatibilidad: side es un float -> cara < float+tol
                return f'vertices in ({axis} < {float(side) + tol})'

        def _region_expr_carga(sel):
            axis, side = sel[0], sel[1]
            if isinstance(side, str):
                return _cara_expr(axis, side, bb_min, bb_max, tol)
            else:
                # Retro-compatibilidad: side es un float -> cara > float-tol
                return f'vertices in ({axis} > {float(side) - tol})'

        expr_fix  = _region_expr(sel_fija)
        expr_load = _region_expr_carga(sel_carga)

        r_fix  = domain.create_region('Fix',  expr_fix,  kind='facet')
        r_load = domain.create_region('Load', expr_load, kind='facet')

        n_fix  = len(r_fix.vertices)
        n_load = len(r_load.vertices)
        if n_fix == 0:
            raise ValueError(f"Ningún nodo hallado en region fija: {expr_fix}")
        if n_load == 0:
            raise ValueError(f"Ningún nodo hallado en region de carga: {expr_load}")

        # --- Campo y variables ---
        field = Field.from_args('fu', np.float64, 'vector', omega, approx_order=1)
        u = FieldVariable('u', 'unknown', field)
        v = FieldVariable('v', 'test',    field, primary_var_name='u')

        # --- Material elastico ---
        D   = stiffness_from_youngpoisson(3, E_MPa, nu)
        mat = Material('solid', D=D)

        # --- Traccion de superficie ---
        # Area de la cara de carga: bounding box de los nodos de la region
        pts_load = points[r_load.vertices]
        axis_load = sel_carga[0]
        axes_perp = {'x': (1, 2), 'y': (0, 2), 'z': (0, 1)}
        ax1, ax2  = axes_perp[axis_load]
        span1 = pts_load[:, ax1].max() - pts_load[:, ax1].min()
        span2 = pts_load[:, ax2].max() - pts_load[:, ax2].min()
        area_load = span1 * span2
        if area_load <= 0:
            area_load = 1.0  # fallback degenerado

        # Traccion = F / A en la direccion dir_carga
        d = np.asarray(dir_carga, dtype=np.float64)
        d = d / np.linalg.norm(d)
        t = fuerza_total_N / area_load * d  # N/mm^2

        # Shape (1, 3, 1) = (n_qp, D, 1) — vector de traccion para dw_surface_ltr
        trac_val = np.array([[[ t[0]], [t[1]], [t[2]] ]])
        traction = Material('traction', val=trac_val)

        # --- Terminos e integrales ---
        integral   = Integral('i',  order=2)
        integral_s = Integral('is', order=2)

        t1 = Term.new('dw_lin_elastic(solid.D, v, u)',
                      integral, omega, solid=mat, v=v, u=u)
        t2 = Term.new('dw_surface_ltr(traction.val, v)',
                      integral_s, r_load, traction=traction, v=v)

        eq  = Equation('balance', t1 + t2)
        eqs = Equations([eq])

        # --- Problema + BCs + solver ---
        pb = Problem('elast', equations=eqs)
        pb.set_bcs(ebcs=Conditions([
            EssentialBC('fix', r_fix, {'u.all': 0.0})
        ]))
        status = IndexedStruct()
        pb.set_solver(Newton({}, lin_solver=ScipyDirect({}), status=status))

        # --- Resolver ---
        state    = pb.solve()
        u_vec    = state()
        desp_max = float(np.abs(u_vec).max())

        info = {
            'desp_max_mm':     desp_max,
            'n_nodos':         len(points),
            'n_hexas':         len(hexas),
            'n_fix_vertices':  n_fix,
            'n_load_vertices': n_load,
            'area_load_mm2':   area_load,
            'trac_N_mm2':      float(np.linalg.norm(t)),
            'fuerza_total_N':  fuerza_total_N,
            'dir_carga':       tuple(d.tolist()),
            'E_MPa':           E_MPa,
            'nu':              nu,
            'expr_fix':        expr_fix,
            'expr_load':       expr_load,
        }

    finally:
        if _rm_vtk and os.path.exists(vtk_tmp):
            os.remove(vtk_tmp)

    return desp_max, info


# ---------------------------------------------------------------------------
# Utilidad: construir malla hexaedrica regular desde numpy grid
# ---------------------------------------------------------------------------
def hex_mesh_from_grid(nx, ny, nz, Lx, Ly, Lz):
    """Malla hexaedrica uniforme en [0,Lx]x[0,Ly]x[0,Lz] con nx*ny*nz elementos.

    Retorna (points:(N,3), hexas:(M,8)) con orden VTK de nodos por elemento.
    """
    xs = np.linspace(0, Lx, nx + 1)
    ys = np.linspace(0, Ly, ny + 1)
    zs = np.linspace(0, Lz, nz + 1)

    node_idx = {}
    points   = []
    for k, z in enumerate(zs):
        for j, y in enumerate(ys):
            for i, x in enumerate(xs):
                node_idx[(i, j, k)] = len(points)
                points.append([x, y, z])

    hexas = []
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                n000 = node_idx[(i,   j,   k  )]
                n100 = node_idx[(i+1, j,   k  )]
                n110 = node_idx[(i+1, j+1, k  )]
                n010 = node_idx[(i,   j+1, k  )]
                n001 = node_idx[(i,   j,   k+1)]
                n101 = node_idx[(i+1, j,   k+1)]
                n111 = node_idx[(i+1, j+1, k+1)]
                n011 = node_idx[(i,   j+1, k+1)]
                hexas.append([n000, n100, n110, n010, n001, n101, n111, n011])

    return np.array(points, dtype=np.float64), np.array(hexas, dtype=np.int32)
