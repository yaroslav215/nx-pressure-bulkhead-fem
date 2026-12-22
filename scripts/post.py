# Картинки результатов в постпроцессоре NX (по конспекту): белый фон, без рёбер сетки, одинаковые шкалы для всех итераций,
# спектр «серый» инверсный, пользовательские целые значения шкалы (max = допускаемое), заголовок: ФИО+группа, итерация, вариант, результат.
# Запуск в окне NX (Alt+F8): аргументы берутся из post_args.txt — строки "sim|out_dir|номер итерации", последняя строка "images" или "dry".
import sys, os, traceback, NXOpen, NXOpen.CAE, NXOpen.UF
s = NXOpen.Session.GetSession(); uf = NXOpen.UF.UFSession.GetUFSession()
lines = [l.strip() for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'post_args.txt'), encoding='utf-8-sig') if l.strip()]
IMAGES = lines[-1] == 'images'
META = lines.pop(0).split('|') if lines[0].startswith('meta|') else ['meta', 'Фамилия И.О., группа', 'Вариант N', '256', '60', 'Trimetric']
JOBS = [l.split('|') for l in lines[:-1]]
log = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'post_log.txt'), 'w', encoding='utf-8')
def w(*a): log.write(' '.join(str(x) for x in a) + '\n'); log.flush()
def en(cls, *names):
    for n in names:
        if hasattr(cls, n): return getattr(cls, n)
    raise AttributeError('%s: none of %s in %s' % (cls.__name__, names, [x for x in dir(cls) if not x.startswith('_')]))
C = NXOpen.CAE
W = META[1]; VAR = META[2]; ALLOW = float(META[3]); DMAX = int(META[4]); VIEW = META[5]
EMOD = float(([m[2:] for m in META if m.startswith('E:')] or ['0'])[0])   # модуль упругости: шкала деформаций до [σ]/E
# (имя файла, название, тип, компонент, сечение оболочки, шкала min, max, деформированный вид)
RESULTS = [
    ('1_displacement', 'Перемещение - узловое, величина, мм', 'Displacement', 'Magnitude', None, 0, DMAX, True),
    ('2_von_mises', 'Напряжение по Мизесу, МПа', 'Stress', 'VonMises', 'Maximum', 0, ALLOW, False),
    ('3_worst_principal', 'Напряжение - наихудшее главное, МПа', 'Stress', 'WorstPrincipal', 'Maximum', -ALLOW, ALLOW, False),
    ('4_max_shear', 'Напряжение - максимальное касательное, МПа', 'Stress', 'MaximumShear', 'Maximum', 0, ALLOW // 2, False),
    ('5_membrane_von_mises', 'Мембранные напряжения по Мизесу, МПа', 'Stress', 'VonMises', 'Middle', 0, ALLOW, False),
]
if EMOD:
    RESULTS += [('6_strain_von_mises', 'Деформация по Мизесу, мм/мм', 'Strain', 'VonMises', 'Maximum', 0, ALLOW / EMOD, False),
                ('7_strain_worst_principal', 'Деформация - наихудшая главная, мм/мм', 'Strain', 'WorstPrincipal', 'Maximum', -ALLOW / EMOD, ALLOW / EMOD, False)]
post = s.Post; rm = s.ResultManager
w('enums: Spectrum', [x for x in dir(C.PostSpectrum) if not x.startswith('_')])
w('Scale', [x for x in dir(C.PostScale) if not x.startswith('_')], 'Threshold', [x for x in dir(C.PostThreshold) if not x.startswith('_')])
w('LimitDisplay', [x for x in dir(C.PostLimitDisplay) if not x.startswith('_')], 'EdgeStyle', [x for x in dir(C.PostEdgeStyle) if not x.startswith('_')])
w('FaceFill', [x for x in dir(C.PostFaceFillStyle) if not x.startswith('_')], 'Section', [x for x in dir(C.ResultSection) if not x.startswith('_')])
w('Location', [x for x in dir(C.ResultLocation) if not x.startswith('_')], 'Legend', [x for x in dir(C.PostLegend) if not x.startswith('_')])
w('UFDisp', [x for x in dir(uf.Disp) if 'mage' in x])
BEFORE = {p.Tag for p in s.Parts}   # детали, открытые пользователем, не закрывать
def close_mine():
    for p in list(s.Parts):
        if p.Tag not in BEFORE:
            try: p.Close(NXOpen.BasePart.CloseWholeTree.TrueValue, NXOpen.BasePart.CloseModified.CloseModified, None)
            except Exception: pass
for job in JOBS:
    SIM, OUT, IT = job[:3]; ONLY = job[3].split(',') if len(job) > 3 else None   # 4-е поле: номера картинок, напр. 1,2
    try:
        os.makedirs(OUT, exist_ok=True)
        sim, st = s.Parts.OpenBaseDisplay(SIM)
        sol = list(sim.Simulation.Solutions)[0]
        res = rm.CreateReferenceResult(sol.Find("Structural")); it1 = res.Find('Loadcase[1]').Find('Iteration[1]'); w('rtypes', [(x.Name, x.UserName) for x in it1.GetResultTypes()] if hasattr(it1, 'GetResultTypes') else [m for m in dir(it1) if not m.startswith('_')])
        for fname, title, rtype, comp, sect, lo, hi, deformed in RESULTS:
            if ONLY and fname.split('_')[0] not in ONLY: continue
            rp = rm.CreateResultParameters()
            # имена типов результата зависят от языка NX (здесь русский интерфейс)
            want_ = {'Displacement': 'Перемещение - По узлам', 'Stress': 'Напряжение - По элементам/узлам', 'Strain': 'Деформация - По элементам/узлам'}[rtype]
            rts = [x for x in it1.GetResultTypes() if x.Name == want_]
            if not rts: w('no result type', want_); continue
            rp.SetGenericResultType(rts[0])
            rp.SetResultComponent(en(C.Result.Component, comp))
            if sect: rp.SetResultShellSection(en(C.ResultSection, sect))
            ra = rm.CreateResultAccess(res, rp); k = 1000.0 if rtype == 'Stress' else 1.0  # напряжения в решателе в кПа (мН/мм2)
            line5 = ('Мин. : %.2e, Макс. : %.2e, Единицы = мм/мм' % (ra.AskMinimum(), ra.AskMaximum())) if rtype == 'Strain' else \
                    'Мин. : %.2f, Макс. : %.2f, Единицы = %s' % (ra.AskMinimum() / k, ra.AskMaximum() / k, 'МПа' if k > 1 else 'мм')
            w('mm', IT, fname, line5)
            pv = post.CreatePostviewForResult(0, res, False, rp)
            cb, _ = post.PostviewGetColorbar(pv)
            cb.Spectrum = C.PostSpectrum.Structural
            cb.InvertSpectrum = False
            cb.AutomaticLevel = False; cb.NumberOfLevels = 8
            cb.Threshold = en(C.PostThreshold, 'Specified', 'UserSpecified', 'User')
            cb.ThresholdMinimum = float(lo); cb.ThresholdMaximum = float(hi)
            cb.ShowOverflowAbove = True; cb.ShowOverflowBelow = True
            post.PostviewSetColorbar(pv, cb)
            # рёбра сетки не показывать (NotSet), заливка сплошная; 3-аргументный вариант — единственный, что принимает NX 12
            black = sim.Colors.Find('Black')
            e2 = C.PostPrimaryEdgeFace_Struct(); e2.EdgeStyle = C.PostEdgeStyle.NotSet; e2.FaceStyle = C.PostFaceFillStyle.Fill; e2.EdgeColor = black; e2.FaceColor = black
            u2 = C.PostEdgeFace_Struct(); u2.EdgeStyle = C.PostEdgeStyle.NotSet; u2.EdgeColor = black; u2.FaceColor = black; u2.FaceStyle = C.PostFaceStyle.Opaque
            post.PostviewSetEdgeFace(pv, e2, u2)
            old = []
            try: pt_ = post.PostviewGetText(pv); w('PostText', {k: getattr(pt_, k) for k in dir(pt_) if not k.startswith('_')})
            except Exception as ex: w('gettext', ex)
            w('default header', old)
            hl = []
            for i, txt in enumerate([W, 'Итерация %s' % IT, VAR, title, 'KEEP', None, None]):
                h = C.PostHeaderlines_Struct()
                if txt == 'KEEP':  # строку 5 не менять
                    h.Line = line5; h.Show = True
                else:
                    h.Line = txt or ''; h.Show = txt is not None
                hl.append(h)
            w('ShowHeader', [x for x in dir(C.PostShowHeader) if not x.startswith('_')], post.PostviewGetShowHeader(pv))
            try: post.PostviewSetShowHeader(pv, C.PostShowHeader.Customized)
            except Exception as ex: w('showheader', ex)
            try: post.PostviewSetHeaderlines(pv, hl)
            except Exception as ex: w('header', ex)
            post.PostviewSetDeformed(pv, bool(deformed))
            post.PostviewUpdate(pv)
            try:
                wv = sim.Views.WorkView
                if VIEW.startswith('eye:'):  # свой ракурс: направление на наблюдателя, вверх — ось Y
                    import math
                    e = [float(v) for v in VIEW[4:].split(',')]; n = math.sqrt(sum(v * v for v in e)); e = [v / n for v in e]
                    r = [e[2], 0.0, -e[0]]; n = math.sqrt(sum(v * v for v in r)); r = [v / n for v in r]   # Y x e
                    u = [e[1] * r[2] - e[2] * r[1], e[2] * r[0] - e[0] * r[2], e[0] * r[1] - e[1] * r[0]]
                    m = NXOpen.Matrix3x3(); m.Xx, m.Xy, m.Xz = r; m.Yx, m.Yy, m.Yz = u; m.Zx, m.Zy, m.Zz = e
                    wv.Orient(m); wv.Fit()
                else:
                    wv.Orient(getattr(NXOpen.View.Canned, VIEW), NXOpen.View.ScaleAdjustment.Fit)
            except Exception as ex: w('view', ex)
            if IMAGES:
                path = os.path.join(OUT, 'it%s_%s.png' % (IT, fname))
                uf.Disp.CreateImage(path, en(NXOpen.UF.Disp.ImageFormat, 'Png', 'PNG'), en(NXOpen.UF.Disp.BackgroundColor, 'White', 'WHITE'))
                w('image', path)
            else:
                w('postview ok', IT, fname, pv)
            post.PostviewDelete(pv)
    except Exception:
        w('ERR', IT, traceback.format_exc())
    close_mine()  # у итераций одинаковые имена файлов
w('done')
