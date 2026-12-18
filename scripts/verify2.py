# Проверки для отчёта (любой вариант): свободные рёбра, мембранные напряжения вдали от стыков, число элементов и узлов.
# python verify2.py <путь без расширения> <цвет днища> <цвет обшивки фюзеляжа> <цвета стенок,кольца> <r1,r2 днища> <x1,x2 обшивки>
import sys, re
import numpy as np
from collections import Counter
from pyNastran.bdf.bdf import BDF
from pyNastran.op2.op2 import OP2
base, cd, cf = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
cw = {int(c) for c in sys.argv[4].split(',')}
r1, r2 = map(float, sys.argv[5].split(',')); x1, x2 = map(float, sys.argv[6].split(','))
txt = open(base + '.dat', encoding='latin-1').read()
pid_col = {int(m.group(3)): int(m.group(2)) for m in re.finditer(r'Property: PSHELL_([\d.]+)_c(\d+)\s*\n(?:\$.*\n)*PSHELL\*?\s+(\d+)', txt)}
m = BDF(debug=False); m.read_bdf(base + '.dat', xref=False, punch=False)
print('элементов', len(m.elements), 'узлов', len(m.nodes))
xyz = {n: np.array(g.xyz) for n, g in m.nodes.items()}
xe = max(p[0] for p in xyz.values())
cnt = Counter(); owner = {}
for eid, e in m.elements.items():
    n = e.node_ids
    for a, b in ((n[0], n[1]), (n[1], n[2]), (n[2], n[0])):
        k = (min(a, b), max(a, b)); cnt[k] += 1; owner[k] = pid_col[e.pid]
free = [k for k, c in cnt.items() if c == 1]
cls = Counter()
for k in free:
    p = (xyz[k[0]] + xyz[k[1]]) / 2
    if abs(p[2]) < 0.01: cls['XY'] += 1
    elif abs(p[1]) < 0.01: cls['XZ'] += 1
    elif abs(p[0] - xe) < 0.01: cls['torec'] += 1
    elif owner[k] in cw: cls['kromki stenok/kolca'] += 1
    else: cls['ZAZOR'] += 1
print('свободных рёбер', len(free), dict(cls), 'торец x =', round(xe, 1))
o = OP2(debug=False); o.read_op2(base + '.op2')
s = list(o.op2_results.stress.ctria3_stress.values())[0]
eids = s.element_node[:, 0]; data = s.data[0]
mem = {}
for i in range(0, len(eids), 2):
    sx, sy, txy = (data[i, 1:4] + data[i + 1, 1:4]) / 2 / 1000.0
    mem[int(eids[i])] = np.sqrt(sx * sx - sx * sy + sy * sy + 3 * txy * txy)
def zone(col, cond):
    v = [mem[eid] for eid, e in m.elements.items() if pid_col[e.pid] == col and cond(np.mean([xyz[n] for n in e.node_ids], axis=0))]
    return len(v), round(float(np.median(v)), 1) if v else None
r = lambda c: np.hypot(c[1], c[2])
print('днище r %g..%g, медиана мембр.' % (r1, r2), zone(cd, lambda c: r1 < r(c) < r2))
print('обшивка x %g..%g, медиана мембр.' % (x1, x2), zone(cf, lambda c: x1 < c[0] < x2))
for c in sorted(cw): print('цвет', c, 'медиана мембр.', zone(c, lambda q: True))
