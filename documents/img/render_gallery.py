# Copyright (c) 2026 Omar Francisco Velazquez Juarez.
# SPDX-License-Identifier: Apache-2.0 (ver LICENSE y NOTICE).
"""Render documents/img/gallery_shapes.png from the lattice graphs of the examples.

Usage (from repo root, after generating the examples into salidas_prismas/):
    python documents/img/render_gallery.py salidas_prismas documents/img/gallery_shapes.png
"""
import json, sys, os
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Line3DCollection
src, out = sys.argv[1], sys.argv[2]
items = [("caja_ejemplo","Box"),("cilindro_ejemplo","Cylinder"),("esfera_ejemplo","Sphere"),
         ("prisma_triangulo_3","Triangular prism"),("prisma_hexagono_6","Hexagonal prism"),("prisma_octagono_8","Octagonal prism")]
graphs = [json.load(open(os.path.join(src, f"lattice_graph_{k}.json"), encoding='utf-8-sig')) for k,_ in items]
rmin = min(min(min(g['radioA']),min(g['radioB'])) for g in graphs)
rmax = max(max(max(g['radioA']),max(g['radioB'])) for g in graphs)
cmap = plt.get_cmap('viridis'); norm = plt.Normalize(rmin, rmax)
fig = plt.figure(figsize=(12, 7.6), dpi=110)
for i,((k,title),g) in enumerate(zip(items,graphs)):
    ax = fig.add_subplot(2,3,i+1, projection='3d')
    P = np.asarray(g['nodos'], float); E = np.asarray(g['vigas'], int)
    r = (np.asarray(g['radioA'])+np.asarray(g['radioB']))/2
    segs = P[E]
    ax.add_collection3d(Line3DCollection(segs, colors=cmap(norm(r)), linewidths=0.4+1.4*norm(r)))
    lo, hi = P.min(0), P.max(0); c=(lo+hi)/2; h=(hi-lo).max()/2
    ax.set_xlim(c[0]-h,c[0]+h); ax.set_ylim(c[1]-h,c[1]+h); ax.set_zlim(c[2]-h,c[2]+h)
    ax.view_init(elev=24, azim=-58); ax.set_axis_off(); ax.set_title(title, fontsize=11)
fig.subplots_adjust(left=0, right=0.9, top=0.93, bottom=0.02, wspace=0, hspace=0.05)
cax = fig.add_axes([0.92, 0.2, 0.015, 0.6])
cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax)
cb.set_label('Beam radius (mm): outer, collapsible → inner, rigid')
fig.suptitle('Pico-PACZE example gallery (examples/*.json): beam-lattice centerlines colored by beam radius', fontsize=12)
fig.savefig(out); print(out, os.path.getsize(out))
