"""Low-poly cast: frozen, faceted people for 3D documentaries, built in Blender from Python.

Every figure is one mesh of flat-shaded facets coloured per face (a "Col" colour attribute), so it renders the
same in Eevee and Cycles with no textures. Drawn for a figure 1 unit tall and scaled by h. The figure faces -y,
with x to its left and z up. Use inside Blender (blender -b -P your_script.py, or the Blender MCP):

    import sys; sys.path.insert(0, "path/to/low-poly-cast/scripts")
    import lowpoly_cast as lc
    lc.make("suit", x=0, y=0, h=1.75)                       # a preset
    lc.figure("me", 1.0, 0, h=1.75, pose="walk", coat=(0.1, 0.2, 0.4), hair_style="swept")   # or your own

From the Lamborghini film (FreshStack, Dec 2026). MIT licence.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

rnd = random.Random(11)

def B_smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ materials
def _nodes(mat):
    try:
        mat.use_nodes = True
    except Exception:
        pass
    return mat.node_tree.nodes, mat.node_tree.links


def _bsdf(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def mat_basic(name, color=None, rough=0.8, metal=0.0, emit=None, emit_strength=0.0, attr=None, obj_color=False,
              coat=0.0, spec=0.35):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    nodes, links = _nodes(m)
    b = _bsdf(m)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = spec
    if coat and "Coat Weight" in b.inputs:
        b.inputs["Coat Weight"].default_value = coat
    if color:
        b.inputs["Base Color"].default_value = (*color, 1)
    if obj_color:
        oi = nodes.new("ShaderNodeObjectInfo")
        links.new(oi.outputs["Color"], b.inputs["Base Color"])
    if attr:
        a = nodes.new("ShaderNodeVertexColor")
        a.layer_name = attr
        links.new(a.outputs["Color"], b.inputs["Base Color"])
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = emit_strength
    return m


# ------------------------------------------------------------------ geometry with colours per part
class Kit:
    """One low-poly mesh built from coloured solids (a 'Col' colour per face, flat shaded)."""

    def __init__(self):
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.float_color.new("Col")

    def _paint(self, verts, color, jitter=0.0, seed=None):
        r = random.Random(seed) if seed is not None else rnd
        faces = {f for v in verts for f in v.link_faces}
        for f in faces:
            k = 1.0 + (r.uniform(-jitter, jitter) if jitter else 0.0)
            c = (min(1, color[0] * k), min(1, color[1] * k), min(1, color[2] * k), 1.0)
            for lp in f.loops:
                lp[self.col] = c
        return verts

    def box(self, c, size, color, rot=None, jitter=0.0):
        m = Matrix.Translation(c) @ (rot.to_matrix().to_4x4() if rot else Matrix.Identity(4)) @ Matrix.Diagonal((*size, 1))
        v = bmesh.ops.create_cube(self.bm, size=1.0, matrix=m)["verts"]
        return self._paint(v, color, jitter)

    def cyl(self, c, r, depth, color, axis="z", seg=8, r2=None, rot=None, jitter=0.0, scale=(1, 1, 1)):
        base = {"z": Matrix.Identity(4), "x": Matrix.Rotation(math.pi / 2, 4, "Y"),
                "y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
        m = (Matrix.Translation(c) @ (rot.to_matrix().to_4x4() if rot else Matrix.Identity(4))
             @ Matrix.Diagonal((*scale, 1)) @ base)
        v = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2,
                                  depth=depth, matrix=m)["verts"]
        return self._paint(v, color, jitter)

    def seg(self, a, b, r, color, seg=6, r2=None):
        """A tapered limb from point a to point b."""
        a, b = Vector(a), Vector(b)
        d = b - a
        q = d.to_track_quat("Z", "Y")
        m = Matrix.Translation((a + b) / 2) @ q.to_matrix().to_4x4()
        v = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2,
                                  depth=d.length, matrix=m)["verts"]
        return self._paint(v, color)

    def ico(self, c, r, color, sub=1, scale=(1, 1, 1), jitter=0.0, shade=0.0, seed=None):
        m = Matrix.Translation(c) @ Matrix.Diagonal((*scale, 1))
        v = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=r, matrix=m)["verts"]
        if jitter:
            r_ = random.Random(seed) if seed is not None else rnd
            for vv in v:
                vv.co += Vector((r_.uniform(-1, 1), r_.uniform(-1, 1), r_.uniform(-1, 1))) * r * jitter
        return self._paint(v, color, shade, seed)

    def poly(self, pts, z0, z1, color):
        """A prism from a 2D outline (x, y points, counter-clockwise) between z0 and z1."""
        bot = [self.bm.verts.new((x, y, z0)) for x, y in pts]
        top = [self.bm.verts.new((x, y, z1)) for x, y in pts]
        self.bm.faces.new(list(reversed(bot)))
        self.bm.faces.new(top)
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            self.bm.faces.new((bot[i], bot[j], top[j], top[i]))
        return self._paint(bot + top, color)
    def obj(self, name, loc=(0, 0, 0), rot_z=0.0, parent=None, mat=None):
        me = bpy.data.meshes.new(name)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (0, 0, rot_z)
        ob.data.materials.append(mat or bpy.data.materials["vcol"])
        if parent:
            ob.parent = parent
        return ob


# ------------------------------------------------------------------ the cast

SKIN = (0.56, 0.35, 0.25)
DARK = (0.025, 0.02, 0.02)
SHIRT = (0.80, 0.78, 0.72)
LENS_CX, LENS_W, LENS_H = 0.0235, 0.040, 0.027     # the dark glasses, in figure heights
S_JOINT = 0.118                                    # shoulder joints at x = +-0.14, z 0.775
POSES = {   # (elbow, wrist, palm axis or None) of the right then the left arm, standing, figure 1 tall
    "stand": (((0.158, 0.012, 0.615), (0.165, -0.004, 0.462), None),
              ((-0.158, 0.012, 0.615), (-0.165, -0.004, 0.462), None)),
    "walk": (((0.156, -0.048, 0.615), (0.150, -0.105, 0.472), None),
             ((-0.156, 0.048, 0.615), (-0.150, 0.092, 0.476), None)),
    "bag": (((0.205, 0.010, 0.700), (0.128, 0.030, 0.830), (1, 0, 0)),
            ((-0.156, 0.048, 0.615), (-0.150, 0.092, 0.476), None)),
    "gesture": (((0.178, -0.060, 0.620), (0.168, -0.205, 0.655), (0, 0, 1)),
                ((-0.178, -0.060, 0.620), (-0.168, -0.205, 0.655), (0, 0, 1))),
    "brush": (((0.215, -0.030, 0.640), (0.205, -0.075, 0.800), (0, 1, 0)),
              ((-0.170, -0.085, 0.600), (-0.120, -0.215, 0.560), (0, 0, 1))),
    "lean": (((0.162, -0.100, 0.620), (0.130, -0.225, 0.500), (0, 0, 1)),
             ((-0.162, -0.100, 0.620), (-0.130, -0.225, 0.500), (0, 0, 1))),
    "work": (((0.170, -0.100, 0.620), (0.090, -0.230, 0.550), (0, 0, 1)),
             ((-0.170, -0.090, 0.620), (-0.080, -0.230, 0.530), (0, 0, 1))),
}


def _hull(k, pts, color, shade=0.04, seed=0):
    """A faceted solid: the convex hull of the points, every face a flat facet a shade lighter or darker."""
    bm = k.bm
    vs = [bm.verts.new(p) for p in pts]
    res = bmesh.ops.convex_hull(bm, input=vs)
    kill = list({g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)})
    if kill:
        bmesh.ops.delete(bm, geom=kill, context="VERTS")
    faces = [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace) and g.is_valid]
    r = random.Random(seed)
    for f in faces:
        m = 1.0 + r.uniform(-shade, shade)
        c = (min(1, color[0] * m), min(1, color[1] * m), min(1, color[2] * m), 1.0)
        for lp in f.loops:
            lp[k.col] = c
    return faces


def _loft(k, rings, color, shade=0.035, seed=0):
    """Rings of points joined into one closed faceted tube (capped at both ends)."""
    bm = k.bm
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    faces = []
    for a, b in zip(vr, vr[1:]):
        for i in range(n):
            j = (i + 1) % n
            faces.append(bm.faces.new((a[i], a[j], b[j], b[i])))
    faces.append(bm.faces.new(list(reversed(vr[0]))))
    faces.append(bm.faces.new(vr[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    tri = bmesh.ops.triangulate(bm, faces=faces, quad_method="BEAUTY")["faces"]
    r = random.Random(seed)
    for f in tri:
        m = 1.0 + r.uniform(-shade, shade)
        c = (min(1, color[0] * m), min(1, color[1] * m), min(1, color[2] * m), 1.0)
        for lp in f.loops:
            lp[k.col] = c
    return tri


def _ring(c, right, fwd, hw, front, back, n, jit=0.0, r=None):
    """n points round c: half-width hw along right, reaching `front` along fwd and `back` behind."""
    pts = []
    for i in range(n):
        a = math.radians(90 + 360 * i / n)          # the first point is straight ahead
        f = math.sin(a)
        p = c + right * (math.cos(a) * hw) + fwd * (f * (front if f > 0 else back))
        if jit and r:
            p = p + Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1))) * jit
        pts.append(p)
    return pts


def _limb(k, pts, radii, color, n=7, ref=(0, -1, 0), seed=0):
    """A faceted limb through the joints pts, each ring (half-width, half-depth) facing ref."""
    ref = Vector(ref)
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            d = pts[1] - pts[0]
        elif i == len(pts) - 1:
            d = pts[-1] - pts[-2]
        else:
            d = (pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()
        d = d.normalized()
        f = ref - d * ref.dot(d)
        if f.length < 1e-6:
            f = Vector((0, 0, 1)) - d * d.z
        f.normalize()
        rt = f.cross(d)
        rw, rd = radii[i]
        rings.append(_ring(p, rt, f, rw, rd, rd, n))
    return _loft(k, rings, color, seed=seed)


def _hand(k, w, d, palm, inner, u_):
    """A mitten hand at wrist w pointing along d: a tapered faceted palm and a thumb on the inner side."""
    d = d.normalized()
    t = Vector(palm) if palm else (Vector((1, 0, 0)) if abs(d.z) > 0.7 else Vector((0, 0, 1)))
    t = (t - d * t.dot(d)).normalized()          # thickness
    wv = d.cross(t).normalized()                   # width
    if wv.dot(inner) < 0:
        wv = -wv
    pts = []
    for along, hw, ht in ((0.004, 0.019, 0.011), (0.026, 0.024, 0.012), (0.050, 0.0235, 0.0105)):
        for sw in (-1, 1):
            for st in (-1, 1):
                pts.append(u_(w + d * along + wv * (sw * hw) + t * (st * ht)))
    _hull(k, pts, SKIN, shade=0.05)
    # four fingers, a little splayed, the little finger shortest
    for j, (off, ln) in enumerate(((0.0170, 0.034), (0.0058, 0.040), (-0.0056, 0.037), (-0.0166, 0.029))):
        dj = (d + wv * (off * 4.0)).normalized()
        b0 = w + d * 0.048 + wv * off
        fp = []
        for along, hw, ht in ((0.0, 0.0052, 0.0085), (ln * 0.55, 0.0048, 0.0072), (ln, 0.0036, 0.0050)):
            for sw in (-1, 1):
                for st in (-1, 1):
                    fp.append(u_(b0 + dj * along + wv * (sw * hw) + t * (st * ht)))
        _hull(k, fp, SKIN, shade=0.07, seed=j)
    th = []
    for along, off, rr in ((0.012, 0.016, 0.008), (0.040, 0.030, 0.007), (0.058, 0.034, 0.005)):
        c = w + d * along + wv * off - t * 0.004
        for sw in (-1, 1):
            for st in (-1, 1):
                th.append(u_(c + wv * (sw * rr * 0.7) + t * (st * rr)))
    _hull(k, th, SKIN, shade=0.05)


def figure(name, x, y, z=0.0, h=1.0, face=0.0, pose="stand", seated=False, coat=(0.45, 0.42, 0.38),
           legs=None, shirt=None, tie=None, hair=(0.06, 0.04, 0.03), hair_style="short", cap=None, glasses=False,
           bag=None, shoes=(0.05, 0.035, 0.03), lean=0.0, seed=1, long_coat=False, skin=None):
    """One frozen faceted person. Returns (figure, lens), lens being None without glasses."""
    vcol()
    global SKIN
    keep_skin = SKIN
    if skin:
        SKIN = skin
    r = random.Random(seed)
    k = Kit()
    u = h
    legs = legs or tuple(c * 0.8 for c in coat)
    dz = -0.205 if seated else 0.0          # the upper body drops onto a seat
    hip = Vector((0, 0, 0.47 + dz))
    tilt = Matrix.Rotation(lean, 3, "X")    # leaning forward over a table (positive tips toward -y)

    def up(p):
        p = Vector(p) + Vector((0, 0, dz))
        return (hip + tilt @ (p - hip)) * u

    def lo(p):
        return Vector(p) * u

    X, Yb, Z = Vector((1, 0, 0)), Vector((0, -1, 0)), Vector((0, 0, 1))
    # legs, trousers and shoes
    for s in (1, -1):
        if seated:
            hj, kn, an = (s * 0.064, 0, 0.29), (s * 0.068, -0.215, 0.285), (s * 0.068, -0.232, 0.058)
        else:
            st = {"walk": 1, "bag": 1}.get(pose, 0) * s
            hj = (s * 0.064, 0, 0.49)
            kn = (s * 0.068, -0.055 * st - 0.004, 0.272)
            an = (s * 0.068, -0.095 * st, 0.058)
        _limb(k, [lo(hj), lo(kn), lo(an)], [(0.074 * u, 0.080 * u), (0.050 * u, 0.054 * u), (0.044 * u, 0.047 * u)],
              legs, n=7, seed=seed + s)
        ax, ay = an[0], an[1]
        sp = []
        for py, hw, hz in ((ay + 0.032, 0.030, 0.050), (ay + 0.010, 0.035, 0.066), (ay - 0.050, 0.036, 0.040),
                           (ay - 0.098, 0.031, 0.030), (ay - 0.118, 0.020, 0.022)):
            for sx in (-1, 1):
                sp.append(lo((ax + sx * hw, py, 0.0)))
                sp.append(lo((ax + sx * hw * 0.92, py, hz)))
        _hull(k, sp, shoes, shade=0.06, seed=seed + 5)
    # the jacket (or a lab coat to the knee): one faceted loft from the hem to the collar
    rings = [(0.465, 0.150, 0.086, 0.090), (0.52, 0.146, 0.084, 0.090), (0.60, 0.130, 0.080, 0.082),
             (0.70, 0.146, 0.096, 0.086), (0.760, 0.150, 0.088, 0.082), (0.800, 0.122, 0.064, 0.066),
             (0.828, 0.085, 0.050, 0.054), (0.848, 0.058, 0.042, 0.046)]
    if long_coat:
        rings = [(0.29, 0.158, 0.094, 0.098), (0.39, 0.154, 0.090, 0.095)] + rings[1:]
    if seated:
        rings = [(0.48, 0.152, 0.093, 0.091)] + rings[1:]      # the hem rests on the seat
    _loft(k, [[up(p) for p in _ring(Vector((0, 0.004, zz)), X, Yb, hw, f, b, 10, 0.003, r)]
              for zz, hw, f, b in rings], coat, seed=seed + 11)
    # the suit front: lapels, shirt, tie, a button
    lap = tuple(c * 0.82 for c in coat)
    if shirt:
        _hull(k, [up(p) for p in ((-0.036, -0.088, 0.812), (0.036, -0.088, 0.812), (0, -0.100, 0.665),
                                 (-0.036, -0.080, 0.812), (0.036, -0.080, 0.812), (0, -0.092, 0.665))], shirt)
        _limb(k, [up((0, 0.004, 0.830)), up((0, 0.004, 0.858))], [(0.039 * u, 0.037 * u)] * 2, shirt, n=8)
    for s in (1, -1):
        _hull(k, [up(p) for p in ((s * 0.036, -0.094, 0.815), (s * 0.080, -0.090, 0.778), (s * 0.004, -0.107, 0.640),
                                 (s * 0.036, -0.086, 0.815), (s * 0.080, -0.083, 0.778), (s * 0.004, -0.099, 0.640),
                                 (s * 0.050, -0.104, 0.700))], lap, seed=seed + 20 + s)
    if tie:
        _hull(k, [up(p) for p in ((-0.008, -0.102, 0.800), (0.008, -0.102, 0.800), (-0.012, -0.106, 0.640),
                                 (0.012, -0.106, 0.640), (0, -0.108, 0.625), (0, -0.097, 0.700))], tie)
    else:
        _hull(k, [up(p) for p in ((-0.004, -0.104, 0.618), (0.004, -0.104, 0.618), (-0.004, -0.104, 0.610),
                                 (0.004, -0.104, 0.610), (0, -0.109, 0.614))], DARK)
    # neck
    _limb(k, [up((0, 0.006, 0.820)), up((0, 0.000, 0.890))], [(0.034 * u, 0.035 * u)] * 2, SKIN, n=6)
    # arms: sleeve, a shirt cuff, the hand
    for s, (el, wr, palm) in ((1, POSES[pose][0]), (-1, POSES[pose][1])):
        sh, el, wr = Vector((s * S_JOINT, 0.0, 0.775)), Vector(el), Vector(wr)
        _limb(k, [up(sh), up(el), up(wr)], [(0.046 * u, 0.049 * u), (0.038 * u, 0.040 * u), (0.033 * u, 0.033 * u)],
              coat, n=7, seed=seed + 30 + s)
        d = (wr - el).normalized()
        if shirt:
            _limb(k, [up(wr - d * 0.002), up(wr + d * 0.006)], [(0.028 * u, 0.028 * u)] * 2, shirt, n=7)
        _hand(k, wr + d * 0.006, d, palm, Vector((-s, 0, 0)), up)
    # the head: a faceted loft of 13 rings with the points packed at the front of the face (a convex hull can't
    # have eye sockets): sockets under a brow ridge, a nose that grows out of the face, cheekbones, lips, a chin,
    # a jaw corner, and hair as part of the skull (raised and coloured), with a hairline per style.
    H, W2, DF, DB, C0, CY = 0.142, 0.055, 0.067, 0.063, 0.862, -0.004
    hz = lambda zf: C0 + zf * H
    HALF = (0, 11, 24, 40, 58, 78, 100, 125, 152, 180)
    HR = [(0.00, .30, .70, .10), (0.06, .50, .88, .36), (0.14, .70, .91, .62), (0.20, .78, .93, .74),
          (0.25, .83, .92, .82), (0.33, .89, .91, .90), (0.42, .95, .91, .96), (0.50, .98, .89, 1.0),
          (0.58, 1.0, .96, 1.0), (0.68, .99, .94, 1.0), (0.80, .95, .87, 1.0), (0.91, .78, .66, .86),
          (1.00, .40, .30, .45)]
    FEAT = {(1, 0): .07, (1, 1): .06, (1, 2): .02, (2, 0): -.01, (3, 0): .05, (3, 1): .035, (4, 0): .02,
            (5, 0): .30, (5, 1): .10, (6, 0): .19, (6, 1): .03, (6, 2): -.03, (6, 3): .03, (6, 4): .03,
            (7, 0): .07, (7, 1): -.06, (7, 2): -.17, (7, 3): -.12, (7, 4): -.02,
            (8, 0): .02, (8, 1): .05, (8, 2): .06, (8, 3): .04}
    WIDE = {(2, 5): 1.10, (2, 6): 1.10, (3, 5): 1.05, (3, 6): 1.05}
    HL = {"short": ((0, .80), (40, .80), (58, .70), (78, .56), (100, .42), (180, .20)),
          "swept": ((0, .89), (40, .85), (58, .72), (78, .56), (100, .42), (180, .22))}.get(hair_style)

    def hairline(ang):
        for (a0, h0), (a1, h1) in zip(HL, HL[1:]):
            if a0 <= ang <= a1:
                return h0 + (h1 - h0) * (ang - a0) / (a1 - a0)
        return 9.0

    bm = k.bm
    grid, flag = [], []
    for ri, (zf, hw, f, b) in enumerate(HR):
        row, frow = [], []
        for side, js in ((1, range(10)), (-1, range(8, 0, -1))):
            for j in js:
                ang = math.radians(HALF[j])
                cs, sn = math.cos(ang), math.sin(ang)
                hx = side * sn * W2 * hw * WIDE.get((ri, j), 1.0)
                hy = CY - cs * (DF * f if cs > 0 else DB * b) - DF * FEAT.get((ri, j), 0.0)
                hz_ = hz(zf)
                is_hair = bool(HL) and zf >= hairline(HALF[j]) - 1e-6
                if is_hair:
                    hx, hy = hx * 1.07, CY + (hy - CY) * 1.07
                    hz_ += H * 0.035 * B_smooth((zf - 0.5) / 0.4)
                    if hair_style == "short" and HALF[j] <= 40 and zf >= 0.80:      # a brushed-up front
                        hy -= DF * 0.09
                        hz_ += H * 0.035
                p = Vector((hx + r.uniform(-1, 1) * 0.0006, hy + r.uniform(-1, 1) * 0.0006, hz_))
                row.append(bm.verts.new(up(p)))
                frow.append(is_hair)
        grid.append(row)
        flag.append(frow)
    nseg = len(grid[0])
    hfaces = []
    for ri in range(len(grid) - 1):
        for i in range(nseg):
            j = (i + 1) % nseg
            q = (grid[ri][i], grid[ri][j], grid[ri + 1][j], grid[ri + 1][i])
            fl = (flag[ri][i], flag[ri][j], flag[ri + 1][j], flag[ri + 1][i])
            # split each quad so the diagonal follows the face's creases
            qh = fl[2] and fl[3]          # hair by the quad (its upper edge), so the hairline is a clean step
            for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                hfaces.append((bm.faces.new(tri), qh))
    hfaces.append((bm.faces.new(list(reversed(grid[0]))), False))
    hfaces.append((bm.faces.new(grid[-1]), bool(HL)))
    bmesh.ops.recalc_face_normals(bm, faces=[f for f, _ in hfaces])
    rs = random.Random(seed + 40)
    for f, is_hair in hfaces:
        base, sh = (hair, 0.09) if is_hair else (SKIN, 0.035)
        m_ = 1.0 + rs.uniform(-sh, sh)
        for lp in f.loops:
            lp[k.col] = (min(1, base[0] * m_), min(1, base[1] * m_), min(1, base[2] * m_), 1.0)

    def P(ri, j, s=1):
        zf, hw, f, b = HR[ri]
        ang = math.radians(HALF[j])
        return Vector((s * math.sin(ang) * W2 * hw, CY - math.cos(ang) * DF * f - DF * FEAT.get((ri, j), 0.0), hz(zf)))

    def face_y(zf, xx=0.0, extra=0.0):     # the front of the face (the middle line) at height zf
        for (z0, *_), (z1, *_), i in zip(HR, HR[1:], range(len(HR))):
            if z0 <= zf <= z1:
                a_, b_ = P(i, 0).y, P(i + 1, 0).y
                return a_ + (b_ - a_) * (zf - z0) / (z1 - z0) - extra
        return CY - DF

    brow = hair if hair_style != "bald" else tuple(cc * 0.6 for cc in SKIN)
    for s in (1, -1):
        # the eye: a dark almond set back in the socket, under the brow
        e0, e1 = P(7, 1, s), P(7, 3, s)
        ec = (e0 + e1) / 2 + Vector((s * 0.001, -0.0016, -0.0012))
        _hull(k, [up(ec + Vector((a, bb, c))) for a, c in ((-0.0078, 0.0), (0.0078, 0.0), (0.0, 0.0030), (0.0, -0.0026))
                  for bb in (0.004, -0.0006)], DARK, shade=0.0)
        # the brow: a wedge along the ridge
        bp = []
        for j_, th_ in ((1, 0.0020), (2, 0.0028), (3, 0.0016)):
            q = P(8, j_, s) + Vector((0, 0, -0.0015))
            bp += [q + Vector((0, 0.003, -th_)), q + Vector((0, -0.0022, -th_)), q + Vector((0, -0.0022, th_)),
                   q + Vector((0, 0.003, th_))]
        _hull(k, [up(p) for p in bp], brow, shade=0.0)
        ear = [up((s * W2 * 0.96 + a, CY + 0.006 + bb, hz(c))) for a, bb, c in
               ((0.0, -0.008, 0.36), (0.0, 0.008, 0.40), (0.0, -0.010, 0.56), (0.0, 0.010, 0.58),
                (s * 0.011, 0.004, 0.40), (s * 0.014, 0.012, 0.55), (s * 0.010, -0.002, 0.50))]
        _hull(k, ear, tuple(cc * 0.93 for cc in SKIN), shade=0.05, seed=seed + 42 + s)
    # the mouth: a darker line between the lips
    my = P(3, 0).y
    _hull(k, [up((a, my + bb - (0.0 if abs(a) < 0.005 else -0.0022), hz(0.212) + c)) for a in (-0.0125, 0.0, 0.0125)
              for bb in (0.003, -0.0007) for c in (-0.0010, 0.0010)], tuple(cc * 0.50 for cc in SKIN), shade=0.0)
    if cap:     # an army side cap with a peak
        cp = []
        for zf, hw, f, b in ((0.70, 1.08, 1.02, 1.10), (0.86, 1.06, 1.00, 1.08), (1.02, 0.90, 0.84, 0.92),
                             (1.10, 0.60, 0.50, 0.62)):
            cp += _ring(Vector((0, CY, C0 + zf * H)), X, Yb, W2 * hw, DF * f, DB * b, 10, 0.0, r)
        _hull(k, [up(p) for p in cp], cap, shade=0.05, seed=seed + 51)
        _hull(k, [up((a, CY - DF * 1.0 - bb, hz(0.72) + c)) for a in (-0.040, 0.040) for bb in (0.0, 0.030)
                  for c in (0.0, 0.004)], tuple(cc * 0.7 for cc in cap), shade=0.0)
        _hull(k, [up(p) for p in _ring(Vector((0, CY + 0.006, C0 + 0.62 * H)), X, Yb, W2 * 1.02, DF * -0.2,
                                       DB * 1.04, 10)] + [up(p) for p in _ring(Vector((0, CY, C0 + 0.40 * H)), X, Yb,
                                                                                  W2 * 1.02, DF * -0.3, DB * 1.02, 10)],
              hair, shade=0.06)
    if bag:     # a kitbag on the shoulder
        bp = [Vector((0.075, 0.105, 0.745)) + Vector((r.uniform(-1, 1) * 0.075, r.uniform(-1, 1) * 0.075,
                                                       r.uniform(-1, 1) * 0.125)) for _ in range(40)]
        _hull(k, [up(p) for p in bp], bag, shade=0.08, seed=seed + 60)
    ob = k.obj(name, (x, y, z), face)       # z: the ground (or table top) the feet stand on
    ob["figure"] = 1
    lens = None
    if glasses:     # heavy dark frames; the lenses are their own object (so they can take another material)
        kg = Kit()
        gy = face_y(0.53) - 0.0045
        zc = hz(0.53)
        # heavy frames: a browline, a rim round each lens, a bridge, temples to the ears
        for s in (1, -1):
            x0, x1 = s * (LENS_CX - LENS_W / 2 - 0.002), s * (LENS_CX + LENS_W / 2 + 0.002)
            zt, zb = zc + LENS_H / 2, zc - LENS_H / 2
            for (xa, xb, za, zb_) in ((x0, x1, zt - 0.001, zt + 0.0045), (x0, x1, zb - 0.0022, zb + 0.0008),
                                      (x0, x0 + s * 0.0028, zb, zt), (x1 - s * 0.0028, x1, zb, zt)):
                _hull(kg, [up((xx, gy + bb, zz)) for xx in (xa, xb) for bb in (0.0015, -0.0042) for zz in (za, zb_)],
                      DARK, shade=0.0)
            _hull(kg, [up((s * 0.0455 + a, yy, zc + c)) for a in (-0.0015, 0.0015) for yy in (gy, CY + 0.012)
                       for c in (0.006, 0.0105)], DARK, shade=0.0)
        _hull(kg, [up((xx, gy + bb, zc + zz)) for xx in (-0.006, 0.006) for bb in (0.0, -0.004)
                   for zz in (0.003, 0.0075)], DARK, shade=0.0)
        kg.obj(name + "_glassframe", parent=ob)["figure"] = 1
        kl = Kit()
        for s in (1, -1):
            kl.box(Vector((s * LENS_CX * u, 0, 0)), (LENS_W * u, 0.004 * u, LENS_H * u), DARK)
        lens = kl.obj(name + "_lens", loc=up((0, gy - 0.001, hz(0.53))), parent=ob, mat=mat_glass())
    SKIN = keep_skin
    return ob, lens


def vcol():
    """The one material every figure shares: the per-face colours, a little rough."""
    return mat_basic("vcol", rough=0.78, attr="Col")


def mat_glass():
    """Dark glossy lenses for the glasses."""
    return mat_basic("lens_glass", (0.004, 0.004, 0.005), rough=0.06, spec=0.8)


WHITE = (0.80, 0.78, 0.72)
# The six from the film, by role. Colours are linear RGB (Blender's), 0-1.
PRESETS = {
    "suit": dict(about="A standing man in a brown suit, arguing with both hands out (Ferruccio in the film)",
                 pose="gesture", coat=(0.40, 0.34, 0.26), legs=(0.25, 0.22, 0.18), shirt=WHITE,
                 tie=(0.25, 0.04, 0.03), hair=(0.04, 0.025, 0.02), seed=13),
    "boss": dict(about="A seated man in a black suit and dark glasses, brushing you off with one hand",
                 seated=True, pose="brush", coat=(0.035, 0.035, 0.04), legs=(0.03, 0.03, 0.035), shirt=WHITE,
                 tie=(0.05, 0.02, 0.02), hair=(0.55, 0.54, 0.52), hair_style="swept", glasses=True, seed=11),
    "mechanic": dict(about="A mechanic in navy overalls, both hands on the job",
                     pose="work", coat=(0.12, 0.16, 0.24), legs=(0.10, 0.13, 0.20), hair=(0.03, 0.02, 0.015), seed=7),
    "soldier": dict(about="A soldier walking home in olive, side cap on, kitbag on the shoulder",
                    pose="bag", coat=(0.20, 0.22, 0.10), legs=(0.12, 0.13, 0.06), cap=(0.12, 0.14, 0.06),
                    bag=(0.30, 0.27, 0.16), shoes=(0.04, 0.03, 0.02), seed=3),
    "engineer": dict(about="An engineer in a white lab coat, leaning over a drawing table",
                     pose="lean", lean=0.30, coat=WHITE, long_coat=True, legs=(0.18, 0.18, 0.20),
                     hair=(0.05, 0.03, 0.02), seed=21),
    "designer": dict(about="A designer in a brown jacket and tie, leaning in to look",
                     pose="lean", lean=0.30, coat=(0.30, 0.26, 0.20), shirt=WHITE, tie=(0.10, 0.04, 0.03),
                     legs=(0.20, 0.18, 0.15), hair=(0.03, 0.02, 0.02), seed=23),
}


def seat(name, h=1.0, color=(0.16, 0.08, 0.04)):
    """A plain low-poly stool for a seated figure standing on the ground (seat top 0.27 h, where the hem rests)."""
    vcol()
    k = Kit()
    k.box(Vector((0, -0.01 * h, 0.255 * h)), (0.34 * h, 0.30 * h, 0.03 * h), color, jitter=0.04)
    for sx in (-1, 1):
        for sy in (-1, 1):
            k.box(Vector((sx * 0.14 * h, -0.01 * h + sy * 0.11 * h, 0.12 * h)), (0.03 * h, 0.03 * h, 0.24 * h),
                  tuple(c * 0.8 for c in color))
    return k.obj(name)


def make(preset, name=None, x=0.0, y=0.0, z=0.0, h=1.0, face=0.0, **overrides):
    """A figure from PRESETS by name; any figure() argument overrides the preset (coat=..., pose=..., seed=...).
    A seated preset gets a stool under it, parented to the figure. Returns (figure, lens)."""
    args = {kk: v for kk, v in PRESETS[preset].items() if kk != "about"}
    args.update(overrides)
    ob, lens = figure(name or preset, x, y, z=z, h=h, face=face, **args)
    if args.get("seated"):
        st = seat((name or preset) + "_seat", h)
        st.parent = ob
        st.location = (0, 0, -z)
    return ob, lens
