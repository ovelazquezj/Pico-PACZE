# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Introspeccion de la API real de PyNite 3.0 instalada (no inventar firmas)."""
import inspect
from Pynite import FEModel3D

for nm in ['add_node', 'add_material', 'add_section', 'add_member',
           'def_support', 'add_node_load', 'analyze_linear', 'analyze']:
    try:
        print(nm, inspect.signature(getattr(FEModel3D, nm)))
    except Exception as e:
        print(nm, 'ERR', e)

m = FEModel3D()
m.add_node('N1', 0, 0, 0)
n = m.nodes['N1']
print('NODE_ATTRS', [a for a in dir(n) if not a.startswith('_')])
