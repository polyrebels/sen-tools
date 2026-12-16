# SPDX-FileCopyrightText: 2026 PolyRebels
# SPDX-License-Identifier: GPL-3.0-or-later
"""NgonFix (SEN QuadFlow module): turn n-gons into quads.

Strategies, tried in this order for every n-gon:
1. Grid patch    the n-gon has 4 corners and opposite sides with the same
                 number of edges: filled with a regular grid that continues
                 the surrounding edge lines.
2. Ring + grid   larger n-gons (e.g. cylinder caps): a rectangular grid in the
                 middle and one ring of quads out to the border.
3. Pairing       small or awkward n-gons: triangulated and re-paired into
                 quads with QuadFlow.
An n-gon with an odd number of corners always leaves one triangle; these are
connected to each other with short strip cuts.
"""

import math

import bpy
import bmesh
from bpy.props import BoolProperty, FloatProperty, IntProperty
from mathutils import Vector

from . import quadflow

_MIN_ANGLE = math.radians(3.0)
_MAX_FOLD = math.radians(80.0)


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def _frame(face):
    """Center, axes u, v (principal directions) and normal of the face."""
    c = face.calc_center_median()
    n = face.normal.copy()
    if n.length_squared < 1e-20:
        return None
    n.normalize()
    t1 = n.orthogonal().normalized()
    t2 = n.cross(t1)
    sxx = syy = sxy = 0.0
    for v in face.verts:
        d = v.co - c
        x, y = d.dot(t1), d.dot(t2)
        sxx += x * x
        syy += y * y
        sxy += x * y
    th = 0.5 * math.atan2(2.0 * sxy, sxx - syy)
    # prefer the dominant edge direction (mod 90 deg) when the border has one
    c4 = s4 = total = 0.0
    loop = face.verts
    for i in range(len(loop)):
        d = loop[(i + 1) % len(loop)].co - loop[i].co
        x, y = d.dot(t1), d.dot(t2)
        ln = math.hypot(x, y)
        if ln < 1e-12:
            continue
        a4 = 4.0 * math.atan2(y, x)
        c4 += ln * math.cos(a4)
        s4 += ln * math.sin(a4)
        total += ln
    if total > 0 and math.hypot(c4, s4) > 0.3 * total:
        th = 0.25 * math.atan2(s4, c4)
    u = (t1 * math.cos(th) + t2 * math.sin(th)).normalized()
    v = n.cross(u)
    return c, u, v, n


def _corners(pts2):
    n = len(pts2)
    out = []
    for i in range(n):
        a = pts2[i] - pts2[i - 1]
        b = pts2[(i + 1) % n] - pts2[i]
        if a.length_squared < 1e-20 or b.length_squared < 1e-20:
            continue
        if a.angle(b, 0.0) > math.radians(30.0):
            out.append(i)
    return out


def _point_in_poly(p, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[i - 1]
        if (a.y > p.y) != (b.y > p.y):
            x = a.x + (p.y - a.y) * (b.x - a.x) / (b.y - a.y)
            if x > p.x:
                inside = not inside
    return inside


def _quads_ok(quads):
    return all(quadflow._quad_ok(q, _MIN_ANGLE, _MAX_FOLD, allow_flat=True) for q in quads)


def _distortion(quads):
    """Corner angles away from 90 degrees plus uneven quad sizes."""
    total = 0.0
    count = 0
    for q in quads:
        for i in range(4):
            e1 = q[i - 1] - q[i]
            e2 = q[(i + 1) % 4] - q[i]
            if e1.length_squared < 1e-20 or e2.length_squared < 1e-20:
                return float("inf")
            total += abs(e1.angle(e2) - math.pi / 2)
            count += 1
    logs = []
    for q in quads:
        area = ((q[2] - q[0]).cross(q[3] - q[1])).length * 0.5
        if area < 1e-20:
            return float("inf")
        logs.append(math.log(area))
    mean = sum(logs) / len(logs)
    spread = math.sqrt(sum((x - mean) ** 2 for x in logs) / len(logs))
    return total / max(count, 1) + 0.5 * spread


# ---------------------------------------------------------------------------
# Plans: lists of new vertex positions and faces (indices into boundary/new)
# ---------------------------------------------------------------------------

def _plan_grid(face, bverts):
    """4 corners with matching opposite sides -> Coons grid patch."""
    fr = _frame(face)
    if fr is None:
        return None
    c, u, v, n = fr
    pts2 = [Vector(((p.co - c).dot(u), (p.co - c).dot(v))) for p in bverts]
    cs = _corners(pts2)
    if len(cs) != 4:
        return None
    nb = len(bverts)
    lens = [(cs[(k + 1) % 4] - cs[k]) % nb for k in range(4)]
    if lens[0] != lens[2] or lens[1] != lens[3]:
        return None
    A, B = lens[0], lens[1]

    def side(k):
        return [(cs[k] + t) % nb for t in range(lens[k] + 1)]

    s0, s1, s2, s3 = side(0), side(1), side(2), side(3)
    grid = {}
    for i in range(A + 1):
        grid[(i, 0)] = ('b', s0[i])
        grid[(i, B)] = ('b', s2[A - i])
    for j in range(B + 1):
        grid[(A, j)] = ('b', s1[j])
        grid[(0, j)] = ('b', s3[B - j])

    def co(key):
        kind, idx = grid[key]
        return bverts[idx].co if kind == 'b' else new_co[idx]

    new_co = []
    for i in range(1, A):
        for j in range(1, B):
            s_, t_ = i / A, j / B
            p = ((1 - t_) * co((i, 0)) + t_ * co((i, B))
                 + (1 - s_) * co((0, j)) + s_ * co((A, j))
                 - ((1 - s_) * (1 - t_) * co((0, 0)) + s_ * (1 - t_) * co((A, 0))
                    + (1 - s_) * t_ * co((0, B)) + s_ * t_ * co((A, B))))
            grid[(i, j)] = ('n', len(new_co))
            new_co.append(p)
    faces = []
    for i in range(A):
        for j in range(B):
            faces.append([grid[(i, j)], grid[(i + 1, j)], grid[(i + 1, j + 1)], grid[(i, j + 1)]])
    return new_co, faces


def _plan_ring(face, bverts):
    """Rectangular grid in the middle + one ring of quads to the border."""
    fr = _frame(face)
    if fr is None:
        return None
    c, u, v, n = fr
    nb = len(bverts)
    m = nb if nb % 2 == 0 else nb - 1
    half = m // 2
    if half < 2:
        return None
    pts2 = [Vector(((p.co - c).dot(u), (p.co - c).dot(v))) for p in bverts]
    hts = [(p.co - c).dot(n) for p in bverts]
    xs = [p.x for p in pts2]
    ys = [p.y for p in pts2]
    cx, cy = (max(xs) + min(xs)) * 0.5, (max(ys) + min(ys)) * 0.5
    ex, ey = (max(xs) - min(xs)) * 0.5, (max(ys) - min(ys)) * 0.5
    if ex <= 0 or ey <= 0:
        return None
    a = min(max(1, round(half * ex / (ex + ey))), half - 1)
    b = half - a

    result = None
    for scale in (0.8, 0.7, 0.6, 0.5, 0.4, 0.3):
        rx, ry = ex * scale, ey * scale
        # rectangle grid points (2D), boundary in CCW order from bottom-left
        g2 = {}
        for i in range(a + 1):
            for j in range(b + 1):
                g2[(i, j)] = Vector((cx - rx + 2 * rx * i / a, cy - ry + 2 * ry * j / b))
        ring_keys = ([(i, 0) for i in range(a)] + [(a, j) for j in range(b)]
                     + [(i, b) for i in range(a, 0, -1)] + [(0, j) for j in range(b, 0, -1)])
        if any(not _point_in_poly(p, pts2) for p in g2.values()):
            continue

        # height of inner points: inverse-distance weighting of the border
        def height(p):
            wsum = hsum = 0.0
            for q, h in zip(pts2, hts):
                d2 = (p - q).length_squared
                if d2 < 1e-24:
                    return h
                w = 1.0 / (d2 * d2)
                wsum += w
                hsum += w * h
            return hsum / wsum

        g3 = {k: c + u * p.x + v * p.y + n * height(p) for k, p in g2.items()}
        rpos = [g2[k] for k in ring_keys]

        # best assignment of border vertices to ring points
        best = None
        if nb == m:
            for k in range(m):
                cost = sum((pts2[i] - rpos[(i + k) % m]).length_squared for i in range(nb))
                if best is None or cost < best[0]:
                    best = (cost, [(i + k) % m for i in range(nb)])
        else:
            for k in range(m):
                for d in range(nb - 1):
                    r = [(i + k - (1 if i > d else 0)) % m for i in range(nb)]
                    cost = sum((pts2[i] - rpos[r[i]]).length_squared for i in range(nb))
                    if best is None or cost < best[0]:
                        best = (cost, r)
        rmap = best[1]

        keys = list(g3)
        new_index = {k: i for i, k in enumerate(keys)}
        new_co = [g3[k] for k in keys]
        faces = []
        for i in range(a):
            for j in range(b):
                faces.append([('n', new_index[(i, j)]), ('n', new_index[(i + 1, j)]),
                              ('n', new_index[(i + 1, j + 1)]), ('n', new_index[(i, j + 1)])])
        for i in range(nb):
            i2 = (i + 1) % nb
            r1, r2 = rmap[i], rmap[i2]
            f = [('b', i), ('b', i2), ('n', new_index[ring_keys[r2]])]
            if r1 != r2:
                f.append(('n', new_index[ring_keys[r1]]))
            faces.append(f)

        def pos(ref):
            return bverts[ref[1]].co if ref[0] == 'b' else new_co[ref[1]]

        quads = [[pos(r) for r in f] for f in faces if len(f) == 4]
        if _quads_ok(quads):
            cost = _distortion(quads)
            if result is None or cost < result[0]:
                result = (cost, new_co, faces)
    return None if result is None else result[1:]


def _build(bm, face, bverts, plan):
    new_co, faces = plan
    nv = [bm.verts.new(co) for co in new_co]
    created = []
    for f in faces:
        vs = [bverts[i] if k == 'b' else nv[i] for k, i in f]
        nf = bm.faces.new(vs)
        nf.copy_from_face_interp(face)
        nf.material_index = face.material_index
        nf.smooth = face.smooth
        created.append(nf)
    bmesh.ops.delete(bm, geom=[face], context='FACES_ONLY')
    return created


# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------

def fix_ngons(bm, faces, opts):
    """Convert the n-gons in `faces`. Only these n-gons are changed (plus the
    quads a cut for odd n-gons runs through). The new faces end up selected.
    Returns (ngons, quads, tris_left)."""
    ngons = [f for f in faces if f.is_valid and len(f.verts) > 4]
    if not ngons:
        return 0, 0, 0
    n_ngons = len(ngons)
    bm.normal_update()
    for f in bm.faces:
        f.select_set(False)

    new_faces = []
    fallback = []
    for f in ngons:
        bverts = list(f.verts)
        plan = None
        if opts.get("patterns", True) and len(bverts) > 6:
            plan = _plan_grid(f, bverts) or _plan_ring(f, bverts)
        elif opts.get("patterns", True):
            plan = _plan_grid(f, bverts)
        if plan is None:
            fallback.append(f)
            continue
        new_faces += _build(bm, f, bverts, plan)

    tris = [f for f in new_faces if len(f.verts) == 3]
    if fallback:
        res = bmesh.ops.triangulate(bm, faces=fallback, quad_method='BEAUTY', ngon_method='BEAUTY')
        tris += list(res["faces"])
        new_faces += list(res["faces"])
    for f in new_faces:
        if f.is_valid:
            f.select_set(True)

    remaining = 0
    if tris:
        qopts = {
            "max_face_angle": opts["max_face_angle"],
            "max_shape_angle": math.radians(89.0),
            "regularity": 0.6,
            "flow": opts["flow"],
            "augment": True,
            "max_depth": 12,
            "refine": True,
            "retriangulate": False,
            "fix_leftovers": opts["fix_odd"],
            "strip_length": opts["strip_length"],
            "use_border": True,
            "force_quads": opts["fix_odd"],
            "cut_outside": opts["fix_odd"],
            "delimit_seam": False,
            "delimit_sharp": False,
            "delimit_material": False,
            "delimit_uv": False,
        }
        _created, remaining = quadflow.tris_to_quads_bmesh(bm, tris, qopts, use_select=True)
    quads = sum(1 for f in bm.faces if f.select and len(f.verts) == 4)
    return n_ngons, quads, remaining


class MESH_OT_sen_ngonfix(bpy.types.Operator):
    """Turn n-gons into quads that follow the surrounding edge flow"""
    bl_idname = "mesh.sen_ngonfix"
    bl_label = "N-gons to Quads"
    bl_options = {'REGISTER', 'UNDO'}

    max_face_angle: FloatProperty(
        name="Max Face Angle", subtype='ANGLE',
        description="Maximum bend inside a new quad",
        default=math.radians(40.0), min=0.0, max=math.pi)
    flow: FloatProperty(
        name="Edge Flow",
        description="Continue the edge lines of the surrounding quads. 0 = off",
        default=1.0, min=0.0, max=5.0)
    fix_odd: BoolProperty(
        name="Fix Odd N-gons",
        description="N-gons with an odd number of corners leave one triangle. "
                    "Connect those triangles with short cuts so only quads remain",
        default=True)
    strip_length: IntProperty(
        name="Max Cut Length",
        description="How many quads a cut may run through",
        default=16, min=0, max=1000)

    @classmethod
    def poll(cls, context):
        if context.mode == 'EDIT_MESH':
            return True
        return any(o.type == 'MESH' for o in context.selected_objects)

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        col = layout.column()
        col.prop(self, "max_face_angle")
        col.prop(self, "flow")
        col.separator()
        col.prop(self, "fix_odd")
        sub = col.column()
        sub.active = self.fix_odd
        sub.prop(self, "strip_length")

    def execute(self, context):
        opts = {
            "max_face_angle": self.max_face_angle,
            "flow": self.flow,
            "fix_odd": self.fix_odd,
            "strip_length": self.strip_length,
        }
        total_n = total_q = total_t = 0
        if context.mode == 'EDIT_MESH':
            for ob in context.objects_in_mode_unique_data:
                if ob.type != 'MESH':
                    continue
                me = ob.data
                bm = bmesh.from_edit_mesh(me)
                faces = [f for f in bm.faces if f.select]
                n, q, t = fix_ngons(bm, faces, opts)
                total_n += n
                total_q += q
                total_t += t
                bmesh.update_edit_mesh(me, loop_triangles=True, destructive=True)
        else:
            done = set()
            for ob in context.selected_objects:
                if ob.type != 'MESH' or ob.data in done:
                    continue
                done.add(ob.data)
                bm = bmesh.new()
                bm.from_mesh(ob.data)
                n, q, t = fix_ngons(bm, list(bm.faces), opts)
                bm.to_mesh(ob.data)
                bm.free()
                ob.data.update()
                total_n += n
                total_q += q
                total_t += t
        if total_n == 0:
            self.report({'INFO'}, "N-gons to Quads: no n-gons found")
        else:
            self.report({'INFO'}, f"N-gons to Quads: {total_n} n-gons converted, {total_t} triangles left")
        return {'FINISHED'}


classes = (MESH_OT_sen_ngonfix,)
