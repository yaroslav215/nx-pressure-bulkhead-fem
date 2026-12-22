"""Гермошпангоут (поверхностная модель) в NX 12, по схеме «Мой гермошпангоут.prt».

run_journal.exe build2.py -args <путь.prt> <Dф> <R_гш> <число рёбер> <стиль>
стиль: df   - размеры через выражение Df (мой вариант)
       num  - числа, свои размеры профиля (вариант 2)
       num2 - числа, свои размеры профиля (вариант 3)
       num3 - числа, свои размеры и цвета (вариант 4)
"""
import math, sys
import NXOpen
import NXOpen.Features as F
import NXOpen.GeometricUtilities as G
import NXOpen.UF as UF

OUT = sys.argv[1]
D, Rs, N = float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4])
STYLE = sys.argv[5] if len(sys.argv) > 5 else "df"
# r - скругление, h - высота стенки, b - ширина полки у фюзеляжа, rh - центральное кольцо, rq - окружность полок
rf, h, b, rh, rq = {"df": (150.0, 50.0, 30.0, 300.0, 200.0),
                    "num": (200.0, 40.0, 25.0, 350.0, 230.0),
                    "num2": (120.0, 45.0, 35.0, 280.0, 180.0),
                    "num3": (300.0, 90.0, 90.0, 400.0, 260.0)}[STYLE]
_o = dict(a.split("=", 1) for a in sys.argv[6:] if "=" in a)   # свои размеры поверх стиля: rf=250 h=140 b=140
rf, h, b, rh, rq = [float(_o.get(k, v)) for k, v in zip(("rf", "h", "b", "rh", "rq"), (rf, h, b, rh, rq))]
assert h < rf, "высота стенки должна быть меньше радиуса скругления"
BAND = float(_o.get("band", 0))   # пояс обшивки фюзеляжа у скругления с толщиной скругления, мм (0 — без пояса)
DBAND = float(_o.get("dband", 0))  # такой же пояс на днище: на столько мм по радиусу от начала скругления (0 — без пояса)
Rf, L = D / 2, 0.45 * D
STEP = 360.0 / N
PHI = [STEP / 2 + STEP * i for i in range(N // 4)]
DLT = math.degrees(2 * math.asin(b / (2 * Rf)))            # угол полки: хорда b у фюзеляжа

# геометрия образующей: днище и фюзеляж сходятся на плоскости YZ в точке (0, Rf)
XC = math.sqrt(Rs ** 2 - Rf ** 2)                           # центр сферы
XA = XC - Rs                                                # вершина днища
XF = XC - math.sqrt((Rs - rf) ** 2 - (Rf - rf) ** 2)        # центр скругления = начало прямой фюзеляжа
UA = math.atan2(Rf - rf, XF - XC)
XT, YT = XC + Rs * math.cos(UA), Rs * math.sin(UA)          # касание сферы и скругления


def fx(formula, value):
    return formula if STYLE == "df" else ("%.4f" % value).rstrip("0").rstrip(".")


def dome_x(r, off=0.0):
    return XC - math.sqrt((Rs - off) ** 2 - r ** 2)


s = NXOpen.Session.GetSession()
uf = UF.UFSession.GetUFSession()
P3 = lambda x, y, z: NXOpen.Point3d(float(x), float(y), float(z))
V3 = lambda x, y, z: NXOpen.Vector3d(float(x), float(y), float(z))
WM = NXOpen.SmartObject.UpdateOption.WithinModeling
CPT, AT, CT = NXOpen.Sketch.ConstraintPointType, NXOpen.Sketch.AssocType, NXOpen.Sketch.ConstraintType

fn = s.Parts.FileNew()
fn.TemplateFileName = "model-plain-1-mm-template.prt"
fn.UseBlankTemplate = False
fn.ApplicationName = "ModelTemplate"
fn.Units = NXOpen.Part.Units.Millimeters
fn.TemplateType = NXOpen.FileNewTemplateType.Item
fn.NewFileName = OUT
fn.MasterFileName = ""
fn.MakeDisplayedPart = True
fn.Commit()
fn.Destroy()
wp = s.Parts.Work
try:
    s.Preferences.Sketch.ContinuousAutoDimensioning = False
except Exception as ex:
    print("pref:", ex)

planes, axes, origin = {}, {}, None
for d in wp.Datums:
    if isinstance(d, NXOpen.DatumPlane):
        n = d.Normal
        planes["XY" if abs(n.Z) > .9 else "YZ" if abs(n.X) > .9 else "XZ"] = d
    elif isinstance(d, NXOpen.DatumAxis):
        v = d.Direction
        axes["X" if abs(v.X) > .9 else "Y" if abs(v.Y) > .9 else "Z"] = d
for ft in wp.Features:
    if isinstance(ft, F.DatumCsys):
        for e in ft.GetEntities():
            if isinstance(e, NXOpen.Point):
                origin = e
        break
if STYLE == "df":
    wp.Expressions.CreateWithUnits("Df=%g" % D, wp.UnitCollection.FindObject("MilliMeter"))


# ---------- помощники ----------
def new_sketch(dp, hax):
    bld = wp.Sketches.CreateSketchInPlaceBuilder2(NXOpen.Sketch.Null)
    bld.PlaneOption = NXOpen.Sketch.PlaneOption.ExistingPlane
    bld.PlaneOrFace.Value = dp
    bld.Axis.Value = hax
    sk = bld.Commit()
    bld.Destroy()
    sk.Activate(NXOpen.Sketch.ViewReorient.FalseValue)
    return sk


def add(sk, c):
    sk.AddGeometry(c, NXOpen.Sketch.InferConstraintsOption.InferCoincidentConstraints)
    return c


def line(sk, a, e):
    return add(sk, wp.Curves.CreateLine(a, e))


def arc(sk, c, xd, yd, r, a0, a1):
    return add(sk, wp.Curves.CreateArc(c, xd, yd, r, a0, a1))


def to_ref(objs):
    b_ = wp.Sketches.CreateConvertToFromReferenceBuilder()
    b_.InputObjects.Add(objs)
    b_.OutputState = NXOpen.ConvertToFromReferenceBuilder.OutputType.Reference
    b_.Commit()
    b_.Destroy()


def cg(obj, pt=CPT.NotSet):
    g = NXOpen.Sketch.ConstraintGeometry()
    g.Geometry = obj
    g.PointType = pt
    g.SplineDefiningPointIndex = 0
    return g


def hlp(p):
    x = NXOpen.Sketch.ConstraintGeometryHelp()
    x.Type = NXOpen.Sketch.ConstraintGeometryHelpType.Point
    x.Point = p
    x.Parameter = 0.0
    return x


def con(fn_, *a):
    try:
        return fn_(*a)
    except Exception as ex:
        print("con:", fn_.__name__, ex)


def dg(obj, at=AT.NotSet, hp=None):
    g = NXOpen.Sketch.DimensionGeometry()
    g.Geometry = obj
    g.AssocType = at
    g.AssocValue = 0
    g.HelpPoint = hp or P3(0, 0, 0)
    g.View = NXOpen.NXObject.Null
    return g


def dim(sk, kind, a, b2, pt, expr):
    try:
        opt = NXOpen.Sketch.DimensionOption.CreateAsDriving
        if kind == "R":
            c = sk.CreateRadialDimension(a, pt, NXOpen.Expression.Null, opt)
        elif kind == "D":
            c = sk.CreateDiameterDimension(a, pt, NXOpen.Expression.Null, opt)
        else:
            c = sk.CreateDimension(kind, a, b2, pt, NXOpen.Expression.Null, opt)
        wp.Expressions.Edit(c.AssociatedExpression, expr)
        return c
    except Exception as ex:
        print("dim:", kind, expr, ex)


def angle_dim(sk, ref, ref_pt, ln, ln_pt, pt, target, expr):
    for swap, flip in ((False, 1), (True, 1), (False, -1), (True, -1)):
        ga, gb = dg(ln, hp=ln_pt), dg(ref, hp=ref_pt if flip > 0 else P3(-ref_pt.X, -ref_pt.Y, -ref_pt.Z))
        g1, g2 = (ga, gb) if swap else (gb, ga)
        c = sk.CreateDimension(CT.AngularDim, g1, g2, pt, NXOpen.Expression.Null,
                               NXOpen.Sketch.DimensionOption.CreateAsDriving)
        if abs(c.AssociatedExpression.Value - target) < 0.01:
            wp.Expressions.Edit(c.AssociatedExpression, expr)
            return
        sk.DeleteObjects([c])
    print("angle dim failed", target)


def close(sk):
    sk.Update()
    st = sk.GetStatus()
    print("sketch", sk.Name, "dof", st[1])
    sk.Deactivate(NXOpen.Sketch.ViewReorient.FalseValue, NXOpen.Sketch.UpdateLevel.Model)


def section(objs, edges=False):
    sec = wp.Sections.CreateSection(0.0095, 0.01, 0.5)
    sec.SetAllowedEntityTypes(NXOpen.Section.AllowTypes.OnlyCurves)
    rule = wp.ScRuleFactory.CreateRuleEdgeDumb(objs) if edges else wp.ScRuleFactory.CreateRuleCurveDumb(objs)
    sec.AddToSection([rule], objs[0], NXOpen.NXObject.Null, NXOpen.NXObject.Null, P3(0, 0, 0),
                     NXOpen.Section.Mode.Create, False)
    return sec


def direction(ax, sense=NXOpen.Sense.Forward):
    return wp.Directions.CreateDirection(axes[ax], sense, WM)


def revolve(curves, sense=NXOpen.Sense.Forward):
    rb = wp.Features.CreateRevolveBuilder(F.Feature.Null)
    rb.Section = section(curves)
    rb.Tolerance = 0.01
    rb.BooleanOperation.Type = G.BooleanOperation.BooleanType.Create
    rb.FeatureOptions.BodyType = G.FeatureOptions.BodyStyle.Sheet
    rb.Limits.StartExtend.Value.RightHandSide = "0"
    rb.Limits.EndExtend.Value.RightHandSide = "90"
    rb.Axis = wp.Axes.CreateAxis(wp.Points.CreatePoint(P3(0, 0, 0)), direction("X", sense), WM)
    f = rb.CommitFeature()
    rb.Destroy()
    return f


def extrude(objs, a, e, ax="X", edges=False):
    eb = wp.Features.CreateExtrudeBuilder(F.Feature.Null)
    eb.Section = section(objs, edges)
    eb.AllowSelfIntersectingSection(True)
    eb.DistanceTolerance = 0.01
    eb.BooleanOperation.Type = G.BooleanOperation.BooleanType.Create
    eb.FeatureOptions.BodyType = G.FeatureOptions.BodyStyle.Sheet
    eb.Limits.StartExtend.Value.RightHandSide = a
    eb.Limits.EndExtend.Value.RightHandSide = e
    eb.Direction = direction(ax)
    f = eb.CommitFeature()
    eb.Destroy()
    return f


def coll_bodies(bodies):
    c = wp.ScCollectors.CreateCollector()
    c.ReplaceRules([wp.ScRuleFactory.CreateRuleBodyDumb(bodies, True)], False)
    return c


def tool_faces(builder, bodies):
    builder.BooleanTool.ToolOption = G.BooleanToolBuilder.BooleanToolType.FaceOrPlane
    builder.BooleanTool.FacePlaneTool.ToolFaces.FaceCollector.ReplaceRules(
        [wp.ScRuleFactory.CreateRuleFaceBody(x) for x in bodies], False)


def trim(targets, tool, rev):
    tb = wp.Features.CreateTrimBody2Builder(F.TrimBody2.Null)
    tb.Tolerance = 0.01
    tb.TargetBodyCollector = coll_bodies(targets)
    tool_faces(tb, [tool])
    tb.BooleanTool.ReverseDirection = rev
    tb.CommitFeature()
    tb.Destroy()


def split(targets, tool):
    sb = wp.Features.CreateSplitBodyBuilderUsingCollector(F.SplitBody.Null)
    sb.Tolerance = 0.01
    sb.TargetBodyCollector = coll_bodies(targets)
    tool_faces(sb, [tool])
    sb.CommitFeature()
    sb.Destroy()


def bbox(bd):
    return uf.ModlGeneral.AskBoundingBox(bd.Tag)


def rpt(phi, r):
    p = math.radians(phi)
    return P3(0, r * math.cos(p), r * math.sin(p))


def r10(v, up):
    return "%d" % (math.ceil(v / 10.0) * 10 if up else math.floor(v / 10.0) * 10)


# ---------- 1. Эскиз образующей (XY) ----------
sk1 = new_sketch(planes["XY"], axes["X"])
fl = arc(sk1, P3(XF, Rf - rf, 0), V3(1, 0, 0), V3(0, 1, 0), rf, math.pi / 2, UA)
ln = line(sk1, P3(XF, Rf, 0), P3(L, Rf, 0))
pk = add(sk1, wp.Points.CreatePoint(P3(0, Rf, 0)))
sp = arc(sk1, P3(XC, 0, 0), V3(1, 0, 0), V3(0, 1, 0), Rs, UA, math.pi)
con(sk1.CreateTangentConstraint, cg(ln), hlp(P3(XF, Rf, 0)), cg(fl), hlp(P3(XF, Rf, 0)))
con(sk1.CreateTangentConstraint, cg(sp), hlp(P3(XT, YT, 0)), cg(fl), hlp(P3(XT, YT, 0)))
con(sk1.CreatePointOnCurveConstraint, cg(pk), cg(ln), hlp(P3(0, Rf, 0)))
con(sk1.CreatePointOnCurveConstraint, cg(pk), cg(sp), hlp(P3(0, Rf, 0)))
con(sk1.CreatePointOnCurveConstraint, cg(pk), cg(axes["Y"]), hlp(P3(0, Rf, 0)))
con(sk1.CreatePointOnCurveConstraint, cg(sp, CPT.ArcCenter), cg(axes["X"]), hlp(P3(XC, 0, 0)))
con(sk1.CreatePointOnCurveConstraint, cg(sp, CPT.EndVertex), cg(axes["X"]), hlp(P3(XA, 0, 0)))
con(sk1.CreateHorizontalConstraint, cg(ln))
dim(sk1, CT.PerpendicularDim, dg(ln), dg(origin), P3(-500, Rf / 2, 0), fx("Df/2", Rf))
for at in (AT.NotSet, AT.StartPoint, AT.AnchorPoint, AT.CurvePoint, AT.EndPoint):
    try:
        c = sk1.CreateDimension(CT.HorizontalDim, dg(ln, AT.EndPoint, P3(L, Rf, 0)), dg(pk, at, P3(0, Rf, 0)),
                                P3(L / 2, Rf + 500, 0), NXOpen.Expression.Null,
                                NXOpen.Sketch.DimensionOption.CreateAsDriving)
        wp.Expressions.Edit(c.AssociatedExpression, "Df*0.45" if STYLE == "df" else "%g*0.45" % D)
        break
    except Exception as ex:
        print("len dim", at, ex)
dim(sk1, "R", dg(fl), None, P3(XF, Rf + 300, 0), "%g" % rf)
dim(sk1, "R", dg(sp), None, P3(XA / 2, Rf / 3, 0), "%g" % Rs)
close(sk1)

# ---------- 2. Вращение 90° ----------
skin = revolve([fl, ln, sp]).GetBodies()[0]

# ---------- 3. Эскиз линий стрингеров (YZ) ----------
sk2 = new_sketch(planes["YZ"], axes["Y"])
zr = line(sk2, P3(0, 0, 0), P3(0, 0, Rf + 700))
cr = add(sk2, wp.Curves.CreateArc(P3(0, 0, 0), sk2.Orientation, rh, 0.0, 2 * math.pi))
con(sk2.CreatePointOnCurveConstraint, cg(cr, CPT.ArcCenter), cg(axes["Y"]), hlp(P3(0, 0, 0)))
con(sk2.CreatePointOnCurveConstraint, cg(cr, CPT.ArcCenter), cg(axes["Z"]), hlp(P3(0, 0, 0)))
con(sk2.CreateCoincidentConstraint, cg(zr, CPT.StartVertex), cg(cr, CPT.ArcCenter))
con(sk2.CreatePointOnCurveConstraint, cg(zr, CPT.EndVertex), cg(axes["Z"]), hlp(P3(0, 0, Rf + 700)))
dim(sk2, CT.ParallelDim, dg(zr, AT.StartPoint), dg(zr, AT.EndPoint), P3(0, -300, Rf / 2), "%g" % (Rf + 700))
dim(sk2, "D", dg(cr), None, rpt(-15, rh + 200), "%g" % (2 * rh))
webl = []
for i, f in enumerate(PHI):
    w = line(sk2, rpt(f, rh), rpt(f, Rf))
    con(sk2.CreatePointOnCurveConstraint, cg(w, CPT.StartVertex), cg(cr), hlp(rpt(f, rh)))
    con(sk2.CreatePointOnCurveConstraint, cg(cr, CPT.ArcCenter), cg(w), hlp(P3(0, 0, 0)))
    dim(sk2, CT.ParallelDim, dg(w, AT.StartPoint), dg(w, AT.EndPoint), rpt(f + 2, (rh + Rf) / 2),
        fx("Df/2-%g" % rh, Rf - rh))
    if i == 0:
        angle_dim(sk2, zr, P3(0, 0, 1000), w, rpt(f, 1000), rpt(90 - f / 2, 1400), 90 - f,
                  fx("90-360/%d/2" % N, 90 - f))
    else:
        angle_dim(sk2, webl[-1], rpt(PHI[i - 1], 1000), w, rpt(f, 1000), rpt(f - STEP / 2, 1400), STEP,
                  fx("360/%d" % N, STEP))
    webl.append(w)
to_ref([zr, cr])
close(sk2)

# ---------- 4. Вытягивание стенок по днищу ----------
webs = list(extrude(webl, r10(XA - 30, False), "%.4f" % XF).GetBodies())

# ---------- 5. Эскиз центрального кольца (YZ) ----------
sk3 = new_sketch(planes["YZ"], axes["Y"])
ry = line(sk3, P3(0, 0, 0), P3(0, rh + 200, 0))
rz = line(sk3, P3(0, 0, 0), P3(0, 0, rh + 200))
ra = add(sk3, wp.Curves.CreateArc(P3(0, 0, 0), sk3.Orientation, rh, 0.0, math.pi / 2))
for q in (ry, rz):
    con(sk3.CreateCoincidentConstraint, cg(q, CPT.StartVertex), cg(ra, CPT.ArcCenter))
con(sk3.CreatePointOnCurveConstraint, cg(ra, CPT.ArcCenter), cg(axes["Y"]), hlp(P3(0, 0, 0)))
con(sk3.CreatePointOnCurveConstraint, cg(ra, CPT.ArcCenter), cg(axes["Z"]), hlp(P3(0, 0, 0)))
con(sk3.CreatePointOnCurveConstraint, cg(ry, CPT.EndVertex), cg(axes["Y"]), hlp(P3(0, rh + 200, 0)))
con(sk3.CreatePointOnCurveConstraint, cg(rz, CPT.EndVertex), cg(axes["Z"]), hlp(P3(0, 0, rh + 200)))
for q, p in ((ry, P3(0, rh / 2, -150)), (rz, P3(0, -150, rh / 2))):
    dim(sk3, CT.ParallelDim, dg(q, AT.StartPoint), dg(q, AT.EndPoint), p, "%g" % (rh + 200))
for v, q in ((CPT.StartVertex, ry), (CPT.EndVertex, rz)):
    con(sk3.CreatePointOnCurveConstraint, cg(ra, v), cg(q), hlp(P3(0, 0, 0)))
dim(sk3, "R", dg(ra), None, rpt(45, rh + 150), "%g" % rh)
to_ref([ry, rz])
close(sk3)

# ---------- 6. Вытягивание кольца, обрезка стенок и кольца по обшивке ----------
ring = extrude([ra], r10(dome_x(rh) - 15, False), r10(dome_x(rh, h) + 30, True)).GetBodies()[0]
trim(webs, skin, True)
trim([ring], skin, True)

# ---------- 7. Эскиз внутренней образующей (XZ), смещение на высоту стрингера ----------
sk4 = new_sketch(planes["XZ"], axes["X"])
UB = math.atan2(Rf - rf, XF - XC)
fl2 = add(sk4, wp.Curves.CreateArc(P3(XF, 0, Rf - rf), V3(1, 0, 0), V3(0, 0, 1), rf - h, math.pi / 2, UB))
ln2 = line(sk4, P3(XF, 0, Rf - h), P3(L, 0, Rf - h))
sp2 = add(sk4, wp.Curves.CreateArc(P3(XC, 0, 0), V3(1, 0, 0), V3(0, 0, 1), Rs - h, UB, math.pi))
t2 = P3(XC + (Rs - h) * math.cos(UB), 0, (Rs - h) * math.sin(UB))
con(sk4.CreateTangentConstraint, cg(ln2), hlp(P3(XF, 0, Rf - h)), cg(fl2), hlp(P3(XF, 0, Rf - h)))
con(sk4.CreateTangentConstraint, cg(sp2), hlp(t2), cg(fl2), hlp(t2))
con(sk4.CreateHorizontalConstraint, cg(ln2))
con(sk4.CreatePointOnCurveConstraint, cg(sp2, CPT.ArcCenter), cg(axes["X"]), hlp(P3(XC, 0, 0)))
con(sk4.CreatePointOnCurveConstraint, cg(sp2, CPT.EndVertex), cg(axes["X"]), hlp(P3(XA + h, 0, 0)))
dim(sk4, "R", dg(sp2), None, P3(XA / 2, 0, Rf / 3), "%g" % (Rs - h))
dim(sk4, "R", dg(fl2), None, P3(XF, 0, Rf + 300), "%g" % (rf - h))
dim(sk4, CT.PerpendicularDim, dg(ln2), dg(origin), P3(-500, 0, Rf / 2), fx("Df/2-%g" % h, Rf - h))
dim(sk4, CT.HorizontalDim, dg(origin), dg(ln2, AT.EndPoint), P3(L / 2, 0, Rf + 500),
    "Df*0.45" if STYLE == "df" else "%g*0.45" % D)
dim(sk4, CT.HorizontalDim, dg(origin), dg(sp2, AT.ArcCenter), P3(XC / 2, 0, -400),
    "sqrt(%g^2-(Df/2)^2)" % Rs if STYLE == "df" else "sqrt(%g^2-%g^2)" % (Rs, Rf))
close(sk4)
offs = revolve([fl2, ln2, sp2], NXOpen.Sense.Reverse).GetBodies()[0]
trim(webs + [ring], offs, True)

# ---------- 8. Продолжение стенок на фюзеляж ----------
edges = []
for w in webs:
    for e in w.GetEdges():
        v1, v2 = e.GetVertices()
        if abs(v1.X - XF) < 0.01 and abs(v2.X - XF) < 0.01:
            edges.append(e)
fwebs = list(extrude(edges, "0", "%.4f" % (L - XF), edges=True).GetBodies())

# ---------- 9. Разделение обшивки: по кольцу, по каждой стенке ----------
def skin_bodies():
    skip = set(x.Tag for x in webs + fwebs + [ring, offs] + tools)
    return [x for x in wp.Bodies if x.Tag not in skip]


def not_hub(bodies):
    return [x for x in bodies if max(bbox(x)[4], bbox(x)[5]) > rh + 1]


tools = []
split([skin], ring)
for w in webs:
    split(not_hub(skin_bodies()), w)

# ---------- 10. Эскиз линий полок (YZ), вытягивание и разделение ----------
sk5 = new_sketch(planes["YZ"], axes["Y"])
cq = add(sk5, wp.Curves.CreateArc(P3(0, 0, 0), sk5.Orientation, rq, 0.0, 2 * math.pi))
con(sk5.CreatePointOnCurveConstraint, cg(cq, CPT.ArcCenter), cg(axes["Y"]), hlp(P3(0, 0, 0)))
con(sk5.CreatePointOnCurveConstraint, cg(cq, CPT.ArcCenter), cg(axes["Z"]), hlp(P3(0, 0, 0)))
dim(sk5, "D", dg(cq), None, rpt(-15, rq + 200), "%g" % (2 * rq))
flgl = []
for f, w in zip(PHI, webl):
    q = line(sk5, rpt(f - DLT, rq), rpt(f - DLT, Rf))
    con(sk5.CreatePointOnCurveConstraint, cg(q, CPT.StartVertex), cg(cq), hlp(rpt(f - DLT, rq)))
    con(sk5.CreatePointOnCurveConstraint, cg(cq, CPT.ArcCenter), cg(q), hlp(P3(0, 0, 0)))
    dim(sk5, CT.ParallelDim, dg(q, AT.StartPoint), dg(q, AT.EndPoint), rpt(f - DLT - 2, (rq + Rf) / 2),
        fx("Df/2-%g" % rq, Rf - rq))
    if dim(sk5, CT.ParallelDim, dg(w, AT.EndPoint), dg(q, AT.EndPoint), rpt(f, Rf + 250), "%g" % b) is None:
        angle_dim(sk5, q, rpt(f - DLT, 1000), q, rpt(f, 1000), rpt(f, 1400), DLT, "%.4f" % DLT)
    flgl.append(q)
to_ref([cq])
close(sk5)
ftools = list(extrude(flgl, "-%d" % (math.ceil(Rf / 50.0) * 50 - 50), r10(L + 1600, True)).GetBodies())
tools += ftools
for t in ftools:
    split(not_hub(skin_bodies()), t)

# ---------- 11. Разделение на зоны: днище / скругление / фюзеляж ----------
def skin_edge(x0):
    out = []
    for bd in skin_bodies():
        for e in bd.GetEdges():
            v1, v2 = e.GetVertices()
            if abs(v1.X - x0) < 0.05 and abs(v2.X - x0) < 0.05 and math.hypot(v1.Y - v2.Y, v1.Z - v2.Z) > 1:
                out.append(e)
    return out


z1 = extrude(skin_edge(XT), "-3550", "2050", edges=True).GetBodies()[0]
tools.append(z1)
split(not_hub(skin_bodies()), z1)
z2 = extrude(skin_edge(XF), "-2050", "3550", ax="Y", edges=True).GetBodies()[0]
tools.append(z2)
split(not_hub(skin_bodies()), z2)
if BAND > 0:   # граница пояса: плоский диск x = XF + BAND (вращение отрезка вокруг X)
    skb = new_sketch(planes["XY"], axes["X"])
    lb = line(skb, P3(XF + BAND, rh, 0), P3(XF + BAND, Rf + 300, 0))
    close(skb)
    zb = revolve([lb]).GetBodies()[0]
    tools.append(zb)
    split(not_hub(skin_bodies()), zb)
XD = XT
if DBAND > 0:  # граница пояса на днище: плоский диск x = dome_x(YT - DBAND)
    XD = dome_x(YT - DBAND)
    skd = new_sketch(planes["XY"], axes["X"])
    ld = line(skd, P3(XD, rh + 1, 0), P3(XD, Rf + 300, 0))
    close(skd)
    zd = revolve([ld]).GetBodies()[0]
    tools.append(zd)
    split(not_hub(skin_bodies()), zd)

# ---------- 12. Цвета по толщинам ----------
def rgb(c):
    return uf.Disp.AskClosestColor(UF.UFConstants.UF_DISP_rgb_model, c, UF.UFConstants.UF_DISP_CCM_EUCLIDEAN_DISTANCE)


if STYLE == "df":
    C = dict(hub=14, dome=31, dome_f=44, fil=4, fil_f=91, fus=14, fus_f=91, web=171, ring=211)
elif STYLE == "num":
    C = dict(hub=rgb([0.75, 0.75, 0.80]), dome=rgb([0.95, 0.85, 0.70]), dome_f=rgb([0.75, 0.45, 0.45]),
             fil=rgb([0.60, 0.80, 0.95]), fil_f=rgb([0.45, 0.70, 0.45]), fus=rgb([0.85, 0.85, 0.60]),
             fus_f=rgb([0.75, 0.45, 0.45]), web=rgb([0.60, 0.55, 0.65]), ring=rgb([0.40, 0.40, 0.55]))
elif STYLE == "num3":
    C = dict(hub=rgb([0.80, 0.80, 0.65]), dome=rgb([0.85, 0.70, 0.95]), dome_f=rgb([0.30, 0.20, 0.50]),
             fil=rgb([1.00, 0.65, 0.40]), fil_f=rgb([0.75, 0.40, 0.20]), fus=rgb([0.85, 0.95, 0.70]),
             fus_f=rgb([0.45, 0.60, 0.30]), web=rgb([0.40, 0.55, 0.75]), ring=rgb([0.85, 0.30, 0.35]))
else:
    C = dict(hub=rgb([0.70, 0.70, 0.70]), dome=rgb([0.80, 0.95, 0.80]), dome_f=rgb([0.40, 0.65, 0.65]),
             fil=rgb([0.95, 0.75, 0.85]), fil_f=rgb([0.85, 0.50, 0.70]), fus=rgb([0.75, 0.80, 0.95]),
             fus_f=rgb([0.40, 0.65, 0.65]), web=rgb([0.50, 0.50, 0.60]), ring=rgb([0.65, 0.40, 0.40]))

groups = {"web": webs + fwebs, "ring": [ring]}
for bd in skin_bodies():
    bb = bbox(bd)
    cx, cy, cz = [(bb[i] + bb[i + 3]) / 2 for i in range(3)]
    th = math.degrees(math.atan2(cz, cy))
    if max(bb[4], bb[5]) < rh + 1:
        zone = "hub"
    else:
        zone = "fus" if cx > XF + BAND + 0.5 else "fil" if cx > XD + 0.5 else "dome"
        if any(f - DLT - 0.3 < th < f + 0.3 for f in PHI):
            zone += "_f"
    groups.setdefault(zone, []).append(bd)
print({k: len(v) for k, v in groups.items()})
for k, v in groups.items():
    dm = s.DisplayManager.NewDisplayModification()
    dm.ApplyToAllFaces = True
    dm.NewColor = C[k]
    dm.Apply(v)
    dm.Dispose()

s.DisplayManager.BlankObjects([offs] + tools + [sk1, sk2, sk3, sk4, sk5])
try:
    wp.ModelingViews.WorkView.Orient(NXOpen.View.Canned.Isometric, NXOpen.View.ScaleAdjustment.Fit)
except Exception as ex:
    print("view:", ex)
wp.Save(NXOpen.BasePart.SaveComponents.TrueValue, NXOpen.BasePart.CloseAfterSave.FalseValue)
print("saved", OUT, "features", len(list(wp.Features)), "bodies", len(list(wp.Bodies)))
