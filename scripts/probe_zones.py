# Какие цвета граней есть в модели и к какой зоне они относятся.
# run_journal.exe probe_zones.py -args <модель.prt> <out.txt>
# Для каждого цвета: число граней, диапазон X, диапазон радиуса r = sqrt(y²+z²), типы граней
# (1 – плоскость: стенки рёбер; 2 – цилиндр: фюзеляж/кольцо; 4 – сфера: днище; 5 – тор: скругление).
import sys, math, NXOpen
s = NXOpen.Session.GetSession()
out = open(sys.argv[2], 'w', encoding='utf-8')
p, st = s.Parts.OpenBaseDisplay(sys.argv[1])
col = {}
for b in p.Bodies:
    if b.IsBlanked: continue
    for f in b.GetFaces(): col.setdefault(f.Color, []).append(f)
for c, v in sorted(col.items()):
    xs, rs = [], []
    for f in v:
        for e in f.GetEdges():
            for q in e.GetVertices(): xs.append(q.X); rs.append(math.hypot(q.Y, q.Z))
    rgb = p.Colors.Find(c).GetRgb()
    out.write('цвет %d (%s, RGB %.0f %.0f %.0f): граней %d, x %.0f..%.0f, r %.0f..%.0f, типы %s\n' % (
        c, p.Colors.Find(c).Label, rgb.R * 255, rgb.G * 255, rgb.B * 255, len(v), min(xs), max(xs), min(rs), max(rs),
        sorted({str(x.SolidFaceType) for x in v})))
out.close()
