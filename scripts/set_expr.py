# Меняет выражения модели и сохраняет копию: run_journal.exe set_expr.py -args <in.prt> <out.prt> p45=8940 p46=140 ...
# Пишет в <out>_log.txt число граней по цветам после обновления (проверка, что модель перестроилась).
import sys, NXOpen, NXOpen.UF
s = NXOpen.Session.GetSession(); uf = NXOpen.UF.UFSession.GetUFSession()
src, dst = sys.argv[1], sys.argv[2]
p, st = s.Parts.OpenBaseDisplay(src)
log = open(dst[:-4] + '_log.txt', 'w', encoding='utf-8')
for a in sys.argv[3:]:
    if a.startswith('recolor='): continue
    n, v = a.split('=', 1)
    e = p.Expressions.FindObject(n); old = e.RightHandSide
    p.Expressions.EditWithUnits(e, NXOpen.Unit.Null, v)
    log.write('%s %s -> %s\n' % (n, old, v))
mk = s.SetUndoMark(NXOpen.Session.MarkVisibility.Visible, 'upd')
nerr = s.UpdateManager.DoUpdate(mk)
log.write('update errors %s\n' % nerr)
RC = dict(kv.split(':') for kv in ([a[8:] for a in sys.argv[3:] if a.startswith('recolor=')] or [''])[0].split(',') if ':' in kv)
if RC:  # перекраска зон обшивки по геометрии: узкая (полка) грань на сфере/цилиндре -> strip, на торе -> filf; широкая -> dome/fus/fil
    import math
    RC = {k: int(v) for k, v in RC.items()}; zone = {v for k, v in RC.items() if k != 'step'}; kind = {}
    for b in p.Bodies:
        if b.IsBlanked: continue
        for f in b.GetFaces():
            if f.Color not in zone: continue
            t = str(f.SolidFaceType)
            an = [math.degrees(math.atan2(v.Y, v.Z)) for e in f.GetEdges() for v in e.GetVertices()]
            st_ = RC.get('step', 10)   # полоса под полкой начинается у ребра (рёбра на step/2 + step·k) и уже 5°
            narrow = (max(an) - min(an)) < 5.0 and abs((min(an) - st_ / 2) / st_ - round((min(an) - st_ / 2) / st_)) * st_ < 0.3
            key = {'4': ('strip', 'dome'), '2': ('strip', 'fus'), '5': ('filf', 'fil')}.get(t)   # 4 сфера, 2 цилиндр, 5 тор
            if key is None: continue
            c = RC[key[0] if narrow else key[1]]
            if c != f.Color: kind.setdefault(c, []).append(f)
    for c, fs in kind.items():
        dm = s.DisplayManager.NewDisplayModification(); dm.NewColor = c; dm.ApplyToAllFaces = False; dm.Apply(fs); dm.Dispose()
        log.write('recolor %d faces -> %d\n' % (len(fs), c))
cols = {}
for b in p.Bodies:
    if b.IsBlanked: continue
    for f in b.GetFaces(): cols[f.Color] = cols.get(f.Color, 0) + 1
log.write('faces by color %s\n' % dict(sorted(cols.items())))
p.SaveAs(dst)
log.write('saved\n'); log.close()
