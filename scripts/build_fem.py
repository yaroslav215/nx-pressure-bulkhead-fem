# Гермошпангоут 32-9: КЭ-модель (.fem) — материал, толщины по цветам зон, сшивка, сетка CTRIA3 10 мм.
# run_journal.exe build_fem.py -args <master.prt> <fem.fem> <iter-tag> c:t c:t ...   (c — цвет зоны NX, t — толщина мм)
import sys, NXOpen, NXOpen.CAE, NXOpen.UF
s = NXOpen.Session.GetSession(); uf = NXOpen.UF.UFSession.GetUFSession()
MASTER, FEM, TAG = sys.argv[1], sys.argv[2], sys.argv[3]
TH = {int(a.split(':')[0]): float(a.split(':')[1]) for a in sys.argv[4:] if ':' in a and '=' not in a}   # цвет:толщина; параметры вида key=... пропускаем
WHO = ([a[4:] for a in sys.argv[4:] if a.startswith('who=')] or [''])[0]   # фамилия в имени коллектора
OFF = 'offset' in sys.argv[4:]   # смещение оболочки обшивки на t/2 наружу
SKIN = {14, 31, 44, 4, 91}
ARG = dict(a.split('=', 1) for a in sys.argv[4:] if '=' in a)
if 'skin' in ARG: SKIN = {int(c) for c in ARG['skin'].split(',')}
MAT = (ARG.get('mat') or 'AK4,72000,0.33,2770').split(',')   # имя, E МПа, μ, ρ кг/м3
SIZE = ARG.get('size', '10')   # размер элемента, мм
ZSIZE = {int(a.split(':')[0]): a.split(':')[1] for a in ARG.get('zsize', '').split(',') if ':' in a}   # свой размер для зон: цвет:мм,...
ETYPE = ARG.get('etype', 'CTRIA3')   # CTRIA3 или CTRIA6
log = open(FEM[:-4] + '_log.txt', 'w', encoding='utf-8')
def w(*a): log.write(' '.join(str(x) for x in a) + '\n'); log.flush()

prt, st = s.Parts.OpenBaseDisplay(MASTER)
fn = s.Parts.FileNew()
fn.TemplateFileName = "FemNxNastranMetric.fem"; fn.ApplicationName = "CaeFemTemplate"
fn.Units = NXOpen.Part.Units.Millimeters; fn.TemplateType = NXOpen.FileNewTemplateType.Item
fn.NewFileName = FEM; fn.MasterFileName = ""; fn.UseBlankTemplate = False; fn.MakeDisplayedPart = True
fn.Commit(); fn.Destroy()
fem = s.Parts.BaseWork
co = fem.NewFemCreationOptions(); so = fem.NewFemSynchronizeOptions()
co.SetCadData(prt, FEM[:-4] + '_i.prt')
co.SetGeometryOptions(NXOpen.CAE.FemCreationOptions.UseBodiesOption.VisibleBodies, [], so)
co.SetSolverOptions("NX NASTRAN", "Structural", NXOpen.CAE.BaseFemPart.AxisymAbstractionType.NotSet)
fem.FinalizeCreation(co); co.Dispose()
mmU = fem.UnitCollection.FindObject("MilliMeter")

# CAE-грани по цветам
faces, bodies = {}, []
t = uf.Obj.CycleAll(fem.Tag, 0)
while t:
    try:
        o = NXOpen.TaggedObjectManager.GetTaggedObject(t)
        k = type(o).__name__
        if k == 'CAEFace': faces.setdefault(o.Color, []).append(o)
        elif k == 'CAEBody': bodies.append(o)
    except Exception: pass
    t = uf.Obj.CycleAll(fem.Tag, t)
w('faces by color', {c: len(v) for c, v in faces.items()}, 'bodies', len(bodies))
assert set(faces) == set(TH), ('цвета зон не совпадают с таблицей толщин', set(faces), set(TH))

# Материал: Ак4 (E = 72 000 МПа, μ = 0,33, ρ = 2,77 г/см³) на основе библиотечного алюминия
mat = fem.MaterialManager.PhysicalMaterials.LoadFromNxlibrary("Aluminum_2014")
try:
    mat.SetName(MAT[0])
    mpt = mat.GetPropTable()
    for key, val in (("YoungsModulus", MAT[1]), ("PoissonsRatio", MAT[2]), ("MassDensity", MAT[3])):
        before = mpt.GetBaseScalarWithDataPropertyValue(key)
        u = [x for x in before if isinstance(x, NXOpen.Unit)]
        u = u[0] if u else None
        if key == "YoungsModulus": u = fem.UnitCollection.FindObject("NewtonPerSquareMilliMeter")
        if key == "MassDensity": u = fem.UnitCollection.FindObject("KilogramPerCubicMeter")
        mpt.SetBaseScalarWithDataPropertyValue(key, val, u if u is not None else NXOpen.Unit.Null)
        w('mat', key, before, '->', mpt.GetBaseScalarWithDataPropertyValue(key))
except Exception as ex:
    w('mat edit ERR', ex)

# Сшивка рёбер (как в видео: автоматически, всё тело, 0,1 мм)
try:
    eb = fem.CreateEdgeSticherBuilder()
    w('stitch enums', [x for x in dir(eb.Types) if not x.startswith('_')], [x for x in dir(eb.StitchMethods) if not x.startswith('_')], [x for x in dir(eb.StitchOptions) if not x.startswith('_')])
    eb.Type = NXOpen.CAE.EdgeSticherBuilder.Types.AutomaticFreeEdgeToAllEdges
    eb.StitchMethod = NXOpen.CAE.EdgeSticherBuilder.StitchMethods.Automatic
    eb.StitchOption = NXOpen.CAE.EdgeSticherBuilder.StitchOptions.Both
    eb.BodySelection.Add(bodies)
    for k in ('SearchDistance', 'SnapEnds'):
        v = getattr(eb, k)
        if hasattr(v, 'RightHandSide'): v.RightHandSide = "0.1"
        else: w(k, type(v), v)
    eb.Commit(); eb.Destroy()
    w('stitched')
except Exception as ex:
    w('stitch ERR', ex)

faces = {}  # после сшивки NX пересоздаёт CAE-грани — собрать заново
t = uf.Obj.CycleAll(fem.Tag, 0)
while t:
    try:
        o = NXOpen.TaggedObjectManager.GetTaggedObject(t)
        if type(o).__name__ == 'CAEFace': faces.setdefault(o.Color, []).append(o)
    except Exception: pass
    t = uf.Obj.CycleAll(fem.Tag, t)
w('faces after stitch', {c: len(v) for c, v in faces.items()})
mm = fem.BaseFEModel.MeshManager
for c in sorted(TH, key=lambda c: (float(ZSIZE.get(c, SIZE)), TH[c])):   # мелкие зоны первыми: их узлы на общих кромках берут соседи
    tt = TH[c]; ts = ('%g' % tt)
    name = ('%s -%s' % (ts, WHO)) if WHO else '%s mm (col %d)' % (ts, c)   # как у преподавателя: «2 -Фамилия»
    pt = fem.PhysicalPropertyTables.CreatePhysicalPropertyTable("PSHELL", "NX NASTRAN - Structural", "NX NASTRAN", 'PSHELL_%s_c%d' % (ts, c), 0)
    pt.PropertyTable.SetMaterialPropertyValue("material", False, mat)
    pt.PropertyTable.SetBaseScalarWithDataPropertyValue("element thickness", ts, mmU)
    cb = mm.CreateCollectorBuilder(NXOpen.CAE.MeshCollector.Null, "ThinShell")
    cb.CollectorName = name
    cb.PropertyTable.SetNamedPropertyTablePropertyValue("Shell Property", pt)
    coll = cb.Commit(); cb.Destroy()
    mb = mm.CreateMesh2dBuilder(NXOpen.CAE.Mesh2d.Null)
    mb.ElementType.ElementTypeName = ETYPE
    mb.ElementType.DestinationCollector.ElementContainer = coll
    mb.ElementType.DestinationCollector.AutomaticMode = False
    mb.PropertyTable.SetBaseScalarWithDataPropertyValue("quad mesh overall edge size", ZSIZE.get(c, SIZE), mmU)
    mb.PropertyTable.SetBooleanPropertyValue("mapped mesh option bool", True)
    if OFF and c in SKIN:  # обшивка смещается толщиной наружу; нормали элементов обшивки смотрят внутрь кабины -> знак минус
        ep = mb.ElementType.PropertyTable
        try: ep.SetBaseScalarWithDataPropertyValue("Shell Offset", '%g' % (-tt / 2), mmU)
        except Exception as ex:
            w('offset scalar ERR', ex)
            ex_ = fem.Expressions.CreateSystemExpressionWithUnits('%g' % (-tt / 2), mmU)
            ep.SetScalarFieldWrapperPropertyValue("Shell Offset", fem.FieldManager.CreateScalarFieldWrapperWithExpression(ex_))
        w('offset', c, -tt / 2)
    mb.SelectionList.Add(faces[c])
    res = mb.CommitMesh(); mb.Destroy()
    w('mesh', name, 'faces', len(faces[c]), 'meshes', len(res))
    try:  # коллектор и сетка — того же цвета, что зона модели
        dd = coll.GetMeshDisplayDefaults(); dd.Color = fem.Colors.Find(c) if False else c
    except Exception as ex: w('coll color', ex)
    for m in res:
        try: m.Color = c; m.RedisplayObject()
        except Exception as ex: w('mesh color', ex)

ne = fem.BaseFEModel.FeelementLabelMap.NumElements if hasattr(fem.BaseFEModel.FeelementLabelMap, 'NumElements') else '?'
w('elements', ne, 'nodes', getattr(fem.BaseFEModel.FenodeLabelMap, 'NumNodes', '?'))
fem.Save(NXOpen.BasePart.SaveComponents.TrueValue, NXOpen.BasePart.CloseAfterSave.FalseValue)
w('saved', FEM)
