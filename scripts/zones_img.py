# Рисунок КЭ-модели: зоны толщин цветом палитры NX (по .dat итоговой итерации)
import sys, re
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from matplotlib.patches import Patch
from pyNastran.bdf.bdf import BDF

DAT, OUT = sys.argv[1], sys.argv[2]
RGB = {14: (153, 255, 202), 31: (0, 255, 255), 44: (204, 204, 204), 4: (255, 242, 131),
       91: (137, 182, 255), 171: (128, 162, 180), 211: (0, 0, 255)}
NAME = {14: 'обшивка фюзеляжа', 31: 'полотно днища', 44: 'днище под полками', 4: 'скругление',
        91: 'полосы под полками', 171: 'стенки рёбер', 211: 'кольцо'}
if len(sys.argv) > 4:  # конфиг варианта: {цвет: [R, G, B, название зоны]}
    import json
    cfg = json.load(open(sys.argv[4], encoding='utf-8-sig'))
    RGB = {int(k): tuple(v[:3]) for k, v in cfg.items()}; NAME = {int(k): v[3] for k, v in cfg.items()}
pid_col = {}
txt = open(DAT, encoding='latin-1').read()
for m in re.finditer(r'Property: PSHELL_([\d.]+)_c(\d+)\s*\n(?:\$.*\n)*PSHELL\*?\s+(\d+)', txt):
    pid_col[int(m.group(3))] = (int(m.group(2)), m.group(1))
m = BDF(debug=False); m.read_bdf(DAT, xref=False, punch=False)
nid = np.array(sorted(m.nodes)); idx = {n: i for i, n in enumerate(nid)}
xyz = np.array([m.nodes[n].xyz for n in nid])
tris, cols = [], []
for e in m.elements.values():
    c, t = pid_col[e.pid]
    tris.append([idx[n] for n in e.node_ids]); cols.append(np.array(RGB[c]) / 255)
tris = np.array(tris); cols = np.array(cols)
# одинаковая «заливка» с лёгким затенением по нормали, чтобы читалась форма
p = xyz[tris]; n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); n /= np.linalg.norm(n, axis=1)[:, None] + 1e-12
light = np.array([-0.5, 0.6, 0.62]); light /= np.linalg.norm(light)
sh = 0.75 + 0.25 * np.abs(n @ light)
# своя проекция и отрисовка от дальних треугольников к ближним (у mplot3d перекрытия неверные)
eye = np.array([float(v) for v in (sys.argv[3] if len(sys.argv) > 3 else '0.8,-0.25,-0.55').split(',')]); eye /= np.linalg.norm(eye)
up = np.array([0, 1.0, 0])  # ось Y модели — вверх
r = np.cross(up, eye); r /= np.linalg.norm(r); u = np.cross(eye, r)
P2 = np.stack([p @ r, p @ u], axis=-1); depth = (p @ eye).mean(axis=1)
order = np.argsort(depth)
from matplotlib.collections import PolyCollection
fig, ax = plt.subplots(figsize=(10, 7.5), dpi=150)
ax.add_collection(PolyCollection(P2[order], facecolors=np.clip(cols * sh[:, None], 0, 1)[order], edgecolors='none', linewidths=0, antialiased=False))
ax.autoscale(); ax.set_aspect('equal'); ax.set_axis_off()
used = sorted({pid_col[e.pid] for e in m.elements.values()}, key=lambda x: float(x[1]))
ax.legend(handles=[Patch(facecolor=np.array(RGB[c]) / 255, edgecolor='k', label='%s мм — %s (%d)' % (t, NAME[c], c)) for c, t in used],
          loc='center left', bbox_to_anchor=(1.0, 0.5), fontsize=11, frameon=False)
plt.savefig(OUT, bbox_inches='tight', facecolor='white'); print('saved', OUT, len(tris))
