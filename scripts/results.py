# Итоги расчёта по зонам (PSHELL): Мизес, главные, макс. сдвиг, мембранные; перемещения. python results.py <путь без расширения>
import sys, numpy as np
from pyNastran.bdf.bdf import read_bdf
from pyNastran.op2.op2 import read_op2
base = sys.argv[1]
bdf = read_bdf(base + '.dat', xref=False, debug=None)
op2 = read_op2(base + '.op2', debug=None, build_dataframe=False)
import os
ST = float(os.environ.get('SIGMA_T', '320'))
ALLOW = ST / 1.25
pid_t = {pid: p.t for pid, p in bdf.properties.items()}
import re
pid_name = {}
for line in open(base + '.dat', encoding='latin-1'):
    mm_ = re.match(r'\$\*\s+Property: (\S+)', line)
    if mm_: last = mm_.group(1)
    elif line.startswith('PSHELL') and 'last' in dir(): pid_name[int(line[8:16])] = last
def centroid(eid):
    ns = bdf.elements[eid].nodes
    return np.mean([bdf.nodes[n].xyz for n in ns], axis=0)
eid_pid = {eid: e.pid for eid, e in bdf.elements.items()}
st = list((op2.op2_results.stress.ctria3_stress or op2.op2_results.stress.ctria6_stress).values())[0]   # CTRIA6: центр + 3 угла, по 2 волокна
eids = st.element_node[:, 0]
d = st.data[0]                        # [строка, (fiber, oxx, oyy, txy, angle, omax, omin, vm)]
oxx, oyy, txy, omax, omin, vm = d[:, 1], d[:, 2], d[:, 3], d[:, 5], d[:, 6], d[:, 7]
tau = (omax - omin) / 2
# мембранные: среднее верх/низ (строки идут парами на элемент)
mvm = None
if len(eids) % 2 == 0 and np.all(eids[0::2] == eids[1::2]):
    mx, my, mt = (oxx[0::2] + oxx[1::2]) / 2, (oyy[0::2] + oyy[1::2]) / 2, (txy[0::2] + txy[1::2]) / 2
    mvm_e = np.sqrt(mx**2 - mx * my + my**2 + 3 * mt**2)
    mvm = {}
    for e_, v_ in zip(eids[0::2], mvm_e): mvm[e_] = max(v_, mvm.get(e_, 0))
pids = np.array([eid_pid[e] for e in eids])
disp = list(op2.displacements.values())[0].data[0][:, :3]
mag = np.linalg.norm(disp, axis=1)
units = 1.0                           # дека NX: мм, мН → напряжения в мН/мм² = кПа
vm_k, om, on, ta = vm / 1000, omax / 1000, omin / 1000, tau / 1000
print('Допускаемое напряжение %.0f МПа (σт %g / n 1,25)' % (ALLOW, ST))
print('%-16s %6s %9s %9s %9s %9s %9s  %s' % ('зона', 't, мм', 'Мизес', 'σ1 max', 'σ3 min', 'τ max', 'мембр.', 'где max (x, y, z)'))
for pid in sorted(set(pids), key=lambda p: pid_t[p]):
    m = pids == pid
    me = max(mvm[e] for e in set(eids[m])) / 1000 if mvm else float('nan')
    flag = '  <-- выше допускаемого' if vm_k[m].max() > ALLOW else ''
    c = centroid(int(eids[m][np.argmax(vm_k[m])]))
    print('%-16s %6g %9.1f %9.1f %9.1f %9.1f %9.1f  (%.0f, %.0f, %.0f)%s' % (pid_name.get(pid, pid), pid_t[pid], vm_k[m].max(), om[m].max(), on[m].min(), ta[m].max(), me, c[0], c[1], c[2], flag))
print('Мизес max по модели: %.1f МПа' % vm_k.max())
print('Перемещение max: %.2f мм; X %.2f..%.2f, Y %.2f..%.2f, Z %.2f..%.2f' % (mag.max(), disp[:, 0].min(), disp[:, 0].max(), disp[:, 1].min(), disp[:, 1].max(), disp[:, 2].min(), disp[:, 2].max()))
