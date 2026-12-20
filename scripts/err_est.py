# Оценка ошибки дискретизации для оболочек CTRIA6 (по Зенкевичу–Жу, как «ошибки» в постпроцессоре NX):
#  абсолютная ошибка напряжений — |σ в узле элемента − σ, осреднённое по узлу| (в пределах зоны, по каждой поверхности оболочки);
#  ошибка энергии деформации — энергия разности этих полей, относительная η = sqrt(Σe² / (U + Σe²)).
# python err_est.py <путь без расширения> <E МПа> <μ>
import sys, re, numpy as np
from collections import defaultdict
from pyNastran.bdf.bdf import BDF
from pyNastran.op2.op2 import OP2
base, E, nu = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
m = BDF(debug=False); m.read_bdf(base + '.dat', xref=False, punch=False)
txt = open(base + '.dat', encoding='latin-1').read()
pid_name = {int(g.group(2)): g.group(1) for g in re.finditer(r'Property: (\S+)\s*\n(?:\$.*\n)*PSHELL\*?\s+(\d+)', txt)}
pid_t = {p: pr.t for p, pr in m.properties.items()}
o = OP2(debug=False); o.read_op2(base + '.op2', build_dataframe=False)
s = list(o.op2_results.stress.ctria6_stress.values())[0]
en, d = s.element_node, s.data[0] / 1000.0          # кПа -> МПа
xyz = {n: np.array(g.xyz) for n, g in m.nodes.items()}

R = {}   # оси элемента: x по G1->G2, z — нормаль (как у CTRIA3/CTRIA6 без MCID/THETA)
for eid, e in m.elements.items():
    g = e.node_ids
    a, b, c = xyz[g[0]], xyz[g[1]], xyz[g[2]]
    x = b - a; x /= np.linalg.norm(x)
    z = np.cross(b - a, c - a); A2 = np.linalg.norm(z); z /= A2
    R[eid] = (np.column_stack([x, np.cross(z, x), z]), A2 / 2)

def glob(eid, sx, sy, txy):
    Q = R[eid][0]; S = np.array([[sx, txy, 0], [txy, sy, 0], [0, 0, 0]])
    return Q @ S @ Q.T

# угловые значения: (eid, узел, поверхность) -> тензор в глобальных осях
corner = {}
for i, (eid, nid) in enumerate(en):
    if nid == 0: continue
    f = 0 if d[i, 0] < 0 else 1
    corner[(eid, nid, f)] = glob(eid, d[i, 1], d[i, 2], d[i, 3])
acc = defaultdict(list)
for (eid, nid, f), S in corner.items(): acc[(m.elements[eid].pid, nid, f)].append(S)
avg = {k: np.mean(v, axis=0) for k, v in acc.items()}

def vm(S):  # Мизес плоского тензора в осях элемента
    sx, sy, t = S[0, 0], S[1, 1], S[0, 1]
    return np.sqrt(sx * sx - sx * sy + sy * sy + 3 * t * t)
def b(S, T):   # билинейная форма удельной энергии плоского напряжённого состояния, Н·мм/мм³
    S2, T2 = S[:2, :2], T[:2, :2]
    return ((1 + nu) * np.sum(S2 * T2) - nu * np.trace(S2) * np.trace(T2)) / (2 * E)
def wt(S1, S2):   # среднее по толщине при линейном изменении напряжений между поверхностями
    return (b(S1, S1) + b(S2, S2) + b(S1, S2)) / 3

U, e2 = defaultdict(float), defaultdict(float)
abs_err = defaultdict(float); where = {}
el_eta = {}
for eid, e in m.elements.items():
    Q, A = R[eid]; p = e.pid; t = pid_t[p]
    ue = ee = 0.0
    for nid in e.node_ids[:3]:
        Sl = [Q.T @ corner[(eid, nid, f)] @ Q for f in (0, 1)]
        Sa = [Q.T @ avg[(p, nid, f)] @ Q for f in (0, 1)]
        ue += wt(*Sl); ee += wt(Sa[0] - Sl[0], Sa[1] - Sl[1])
        for f in (0, 1):
            de = abs(vm(Sa[f]) - vm(Sl[f]))
            if de > abs_err[p]: abs_err[p] = de; where[p] = xyz[nid]
    ue *= A * t / 3; ee *= A * t / 3     # среднее по 3 углам × объём
    U[p] += ue; e2[p] += ee
    el_eta[eid] = np.sqrt(ee / (ue + ee)) if ue + ee > 0 else 0.0

ese = list(o.op2_results.strain_energy.ctria6_strain_energy.values())[0].data[0][:, 0].sum() / 1000.0
Ut, Et = sum(U.values()), sum(e2.values())
print('элементов %d, узлов %d' % (len(m.elements), len(m.nodes)))
wk = float(re.search(r'EPSILON\s+EXTERNAL WORK.*?\n\s+1\s+\S+\s+(\S+)', open(base + '.f06', encoding='latin-1').read(), re.S).group(1)) / 1000
print('энергия деформации: по напряжениям %.4g Н·мм, внешняя работа Nastran %.4g Н·мм (ESE %.4g)' % (Ut, wk, ese))
print('%-16s %6s %10s %12s %12s  %s' % ('зона', 't, мм', 'η, %', 'Δσ abs, МПа', 'U, Н·мм', 'где Δσ max (x, y, z)'))
for p in sorted(U, key=lambda p: pid_t[p]):
    print('%-16s %6g %10.2f %12.1f %12.4g  (%.0f, %.0f, %.0f)' % (pid_name.get(p, p), pid_t[p], 100 * np.sqrt(e2[p] / (U[p] + e2[p])), abs_err[p], U[p], *where[p]))
print('ОШИБКА ЭНЕРГИИ ДЕФОРМАЦИИ по модели η = %.2f %%' % (100 * np.sqrt(Et / (Ut + Et))))
print('АБСОЛЮТНАЯ ОШИБКА НАПРЯЖЕНИЙ (Мизес) max = %.1f МПа' % max(abs_err.values()))
q = np.array(list(el_eta.values())) * 100
print('элементов с η > 5 %%: %.2f %%, > 10 %%: %.2f %%' % ((q > 5).mean() * 100, (q > 10).mean() * 100))
