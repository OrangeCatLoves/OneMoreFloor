"""Prints where the neck and lower-head rings sit (front, left, back, right vertex of each), to find crossings."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402

from mq import body as mqbody  # noqa: E402
from mq import topo  # noqa: E402

b = mqbody.Body("Athletic")
m = topo.build(b)
P = m.positions()
part = np.array(m.part)
u = np.array(m.u)
for name in ("torso", "shoulder", "neck", "head"):
    sel = np.where(part == name)[0]
    for val in sorted(set(u[sel]))[-3:] if name == "torso" else sorted(set(u[sel]))[:7]:
        ring = sel[u[sel] == val]
        if len(ring) not in (32, 48):
            continue
        n = len(ring)
        pts = P[ring]
        cells = []
        for q in (0, n // 4, n // 2, 3 * n // 4):
            x, y, z = pts[q]
            cells.append(f"({x:+.3f},{y:+.3f},{z:.3f})")
        print(f"MQDEBUG {name:8s} u={val:+.4f} n={n}: front {cells[0]} left {cells[1]} back {cells[2]} right {cells[3]}", flush=True)
print("MQDEBUG eye", b.L.eye, "neck_base", b.L.neck_base, "head_base", b.L.head_base, flush=True)
