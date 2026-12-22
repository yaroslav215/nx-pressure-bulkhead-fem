# Гермошпангоут 32-9: файл расчёта (.sim) — SOL 101, симметрия (XY, XZ), торец фюзеляжа по X, давление Δp на обшивку.
# run_journal.exe build_sim.py -args <fem.fem> <sim.sim> <dp МПа> <цвета обшивки через запятую> [solve]
import sys, math, NXOpen, NXOpen.CAE, NXOpen.UF
s = NXOpen.Session.GetSession(); uf = NXOpen.UF.UFSession.GetUFSession()
FEM, SIM, DP = sys.argv[1], sys.argv[2], float(sys.argv[3])
SKIN = {int(c) for c in sys.argv[4].split(',')}
SOLVE = 'solve' in sys.argv[5:]
R_DOME = float(([a[2:] for a in sys.argv[5:] if a.startswith('R=')] or ['11400'])[0])
log = open(SIM[:-4] + '_log.txt', 'w', encoding='utf-8')
def w(*a): log.write(' '.join(str(x) for x in a) + '\n'); log.flush()

fem, st = s.Parts.OpenBaseDisplay(FEM)
fm = fem.BaseFEModel
ssm = fem.SmartSelectionMgr

def cae_objects(kind):
    res, t = [], uf.Obj.CycleAll(fem.Tag, 0)
    while t:
        try:
            o = NXOpen.TaggedObjectManager.GetTaggedObject(t)
            if type(o).__name__ == kind: res.append(o)
        except Exception: pass
        t = uf.Obj.CycleAll(fem.Tag, t)
    return res

def nodes_of(obj):
    m = ssm.CreateRelatedNodeMethod(obj, False)
    ns = m.GetNodes(); return ns

def elems_of(obj):
    m = ssm.CreateRelatedElemMethod(obj, False)
    return m.GetElements()

# габариты по узлам
pts = []
nm = fm.FenodeLabelMap
lab, N = 0, nm.NumNodes
while len(pts) < N and lab < 10 * N:
    lab += 1
    n = nm.GetNode(lab)
    if n: c = n.Coordinates; pts.append((c.X, c.Y, c.Z))
w('nodes', len(pts))
apex = [p for p in pts if math.hypot(p[1], p[2]) < 1.0]
xa = sum(p[0] for p in apex) / len(apex)
xs = [p[0] for p in pts]
xe = max(xs) if abs(max(xs) - xa) > abs(min(xs) - xa) else min(xs)
sg = 1.0 if xe > xa else -1.0           # направление от вершины днища к кабине
S = xa + sg * R_DOME                     # центр сферы днища (на стороне кабины)
w('apex x', xa, 'fuselage end x', xe, 'sphere centre x', S, 'y', min(p[1] for p in pts), max(p[1] for p in pts), 'z', min(p[2] for p in pts), max(p[2] for p in pts))

# грани обшивки: направление нормали элементов (наружу = от кабины)
faces = [f for f in cae_objects('CAEFace') if f.Color in SKIN]
pos, neg = [], []
for f in faces:
    el = elems_of(f)[0]
    p = [n.Coordinates for n in el.GetNodes()][:3]
    a = (p[1].X - p[0].X, p[1].Y - p[0].Y, p[1].Z - p[0].Z); b = (p[2].X - p[0].X, p[2].Y - p[0].Y, p[2].Z - p[0].Z)
    nrm = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    cx, cy, cz = [sum(getattr(q, k) for q in p) / 3 for k in 'XYZ']
    fus = (cx - 0.0) * sg > 1.0        # фюзеляж — за плоскостью YZ в сторону кабины
    out = (0.0, cy, cz) if fus else (cx - S, cy, cz)
    (pos if sum(nrm[i] * out[i] for i in range(3)) > 0 else neg).append(f)
w('skin faces', len(faces), 'normal outward', len(pos), 'inward', len(neg))

# рёбра на плоскостях симметрии и на торце фюзеляжа
sym_xy, sym_xz, end = [], [], []
for e in cae_objects('CAEEdge'):
    ns = nodes_of(e)
    if not ns: continue
    c = [n.Coordinates for n in ns]
    if all(abs(q.Z) < 0.01 for q in c): sym_xy.append(e)
    elif all(abs(q.Y) < 0.01 for q in c): sym_xz.append(e)
    elif all(abs(q.X - xe) < 0.01 for q in c): end.append(e)
w('edges XY', len(sym_xy), 'XZ', len(sym_xz), 'end', len(end))

# SIM
fn = s.Parts.FileNew()
fn.TemplateFileName = "SimNxNastranMetric.sim"; fn.ApplicationName = "CaeSimTemplate"
fn.Units = NXOpen.Part.Units.Millimeters; fn.TemplateType = NXOpen.FileNewTemplateType.Item
fn.NewFileName = SIM; fn.MasterFileName = ""; fn.UseBlankTemplate = False; fn.MakeDisplayedPart = True
fn.Commit(); fn.Destroy()
sim = s.Parts.BaseWork
sim.FinalizeCreation(fem, 0, [])
ss = sim.Simulation
sol = ss.CreateSolution("NX NASTRAN", "Structural", "SESTATIC 101 - Single Constraint", "Solution 1", NXOpen.CAE.SimSimulation.AxisymAbstractionType.NotSet)
ss.ActiveSolution = sol
# запросы вывода: перемещения, напряжения, реакции
mo = sim.ModelingObjectPropertyTables.CreateModelingObjectPropertyTable("Structural Output Requests", "NX NASTRAN - Structural", "NX NASTRAN", "Structural Output Requests1", 0)
for k in ("Displacement - Enable", "Stress - Enable", "SPC Forces - Enable", "Applied Load - Enable") + (("Strain - Enable",) if "strain" in sys.argv[5:] else ()):
    mo.PropertyTable.SetBooleanPropertyValue(k, True)
if 'err' in sys.argv[5:]:  # оценка ошибки сетки: нормы по напряжениям и по энергии деформации + энергия деформации элементов
    for k in ("Adaptive Meshing Error - Enable", "Strain Energy - Enable"):
        mo.PropertyTable.SetBooleanPropertyValue(k, True)
sol.PropertyTable.SetNamedPropertyTablePropertyValue("Output Requests", mo)
if 'p4' in sys.argv[5:]:  # CTRIA6 без жёсткости на поворот вокруг нормали: отношения пивотов до ~4e7, механизма нет -> MAXRATIO 1e9
    pp = sim.ModelingObjectPropertyTables.CreateModelingObjectPropertyTable("Solution Parameters", "NX NASTRAN - Structural", "NX NASTRAN", "Solution Parameters1", 0)
    pp.PropertyTable.SetBaseScalarWithDataPropertyValue("MAXRATIO", "1e9", NXOpen.Unit.Null)
    sol.PropertyTable.SetNamedPropertyTablePropertyValue("Parameters", pp)
step = None
try: step = sol.GetStepByIndex(0)
except Exception as ex:
    w('no step', ex, (type(sol).CreateStep.__doc__ or '').split('Signature')[1][:300] if 'Signature' in (type(sol).CreateStep.__doc__ or '') else '')
    step = sol.CreateStep(0, True, "Subcase - Static Loads 1")
sol.ActiveStep = step
w('step', step.Name)
comp = sim.ComponentAssembly.RootComponent.GetChildren()[0]
occ = lambda o: comp.FindOccurrence(o)
mmU = sim.UnitCollection.FindObject("MilliMeter")
degU = None
for un in ("Degrees", "Degree", "Radian", "Radians"):
    try:
        degU = sim.UnitCollection.FindObject(un)
        if degU: break
    except Exception: pass
w('angle unit', degU.Name if degU else None)

def targets(bcb, objs, ftype):
    so = []
    for o in objs:
        x = NXOpen.CAE.SetObject(); x.Obj = occ(o); x.SubType = NXOpen.CAE.CaeSetObjectSubType.NotSet; x.SubId = 0
        so.append(x)
    bcb.TargetSetManager.SetTargetSetMembers(0, ftype, so)

def spc(name, objs, fixed):
    bcb = ss.CreateBcBuilderForConstraintDescriptor("UserDefinedDisplacementConstraint", name, 0)
    pt = bcb.PropertyTable
    for d in range(1, 7):
        fe = pt.GetScalarFieldPropertyValue("DOF%d" % d)
        fe.EditFieldExpression("0" if d in fixed else "-777777", degU if d > 3 else mmU, [], False)
        pt.SetScalarFieldPropertyValue("DOF%d" % d, fe)
    targets(bcb, objs, NXOpen.CAE.CaeSetGroupFilterType.GeomEdge)
    bc = bcb.CommitAddBc(); bcb.Destroy(); w('spc', name, len(objs), fixed)
    return bc

spc("Symmetry XY", sym_xy, (3, 4, 5))
spc("Symmetry XZ", sym_xz, (2, 4, 6))
spc("Fuselage end X", end, (1, 5, 6))   # торец — как плоскость симметрии YZ: Tx, Ry, Rz

PDESC = None
for cand in (("2D3DFaceNormalPressure", "2DNormalPressure") if 'p4' in sys.argv[5:] else ("2DNormalPressure", "2D3DFaceNormalPressure")):   # p4: PLOAD4 (нужно для CTRIA6, PLOAD2 их не берёт)
    try:
        b = ss.CreateBcBuilderForLoadDescriptor(cand, "probe", 0); b.Destroy(); PDESC = cand; break
    except Exception as ex: w('pdesc', cand, ex)
w('pressure descriptor', PDESC)
def press(name, objs, val):
    if not objs: return
    bcb = ss.CreateBcBuilderForLoadDescriptor(PDESC, name, 0)
    pt = bcb.PropertyTable
    w('pressure props', [pt.GetPropertyNameByIndex(i) for i in range(pt.GetPropertyCount())][:12])
    key = [pt.GetPropertyNameByIndex(i) for i in range(pt.GetPropertyCount()) if 'ressure' in pt.GetPropertyNameByIndex(i)][0]
    u = sim.UnitCollection.FindObject("PressureNewtonPerSquareMilliMeter")   # Н/мм² = МПа
    ex = sim.Expressions.CreateSystemExpressionWithUnits(repr(val), u)
    wr = sim.FieldManager.CreateScalarFieldWrapperWithExpression(ex)
    pt.SetScalarFieldWrapperPropertyValue(key, wr)
    targets(bcb, objs, NXOpen.CAE.CaeSetGroupFilterType.GeomFace)
    bcb.CommitAddBc(); bcb.Destroy(); w('pressure', name, len(objs), val, 'step bcs', len(step.GetBcs()) if hasattr(step, 'GetBcs') else '?')
# в NX положительное давление действует против нормали элемента (в деке PLOAD2 со сменой знака) —
# проверено по OLOAD RESULTANT: внутреннее давление должно давать FX к вершине днища и FY, FZ наружу
press("dp outward normals", pos, -DP)
press("dp inward normals", neg, DP)

sim.Save(NXOpen.BasePart.SaveComponents.TrueValue, NXOpen.BasePart.CloseAfterSave.FalseValue)
w('saved', SIM)
if SOLVE:
    sol.Solve(NXOpen.CAE.SimSolution.SolveOption.Solve, NXOpen.CAE.SimSolution.SetupCheckOption.DoNotCheck)
    w('solve started (Nastran runs in background, wait for .op2/.f06)')
