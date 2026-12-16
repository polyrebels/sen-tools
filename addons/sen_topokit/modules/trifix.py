# SPDX-FileCopyrightText: 2026 PolyRebels
# SPDX-License-Identifier: GPL-3.0-or-later
"""TriFix: resolve single triangles in a quad mesh, with variants to choose from."""

import math

import bpy
import bmesh
from bpy.props import BoolProperty, IntProperty

from . import flowrelax, quadflow as qf

_TURN_COST = 3.0
_MIN_ANGLE = math.radians(5.0)
_MAX_FOLD = math.radians(60.0)
_MAX_FAN = 4
_RESPLIT_MIN_ANGLE = math.radians(25.0)
_RESPLIT_MAX_FOLD = math.radians(40.0)


def _quality_penalty(quads):
    """Average corner deviation from 90 degrees, 0 = perfect."""
    total = 0.0
    count = 0
    for q in quads:
        for i in range(4):
            a = q[i - 1] - q[i]
            b = q[(i + 1) % 4] - q[i]
            if a.length_squared < 1e-20 or b.length_squared < 1e-20:
                return None
            total += abs(a.angle(b) - math.pi / 2)
            count += 1
    return total / count / (math.pi / 2) if count else 0.0


# ---------------------------------------------------------------------------
# Fan: two triangles around a shared vertex
# ---------------------------------------------------------------------------

def _fan_walks(t, targets):
    """Walk around each vertex of t through quads until another triangle.
    Yields (v, quads, t2)."""
    for v in t.verts:
        for e in t.edges:
            if v not in e.verts:
                continue
            f, edge = t, e
            quads = []
            for _step in range(_MAX_FAN + 1):
                lf = edge.link_faces
                if len(lf) != 2:
                    break
                nf = lf[0] if lf[1] is f else lf[1]
                if nf is t or nf.hide:
                    break
                if nf in targets:
                    if quads:
                        yield v, quads, nf
                    break
                if len(nf.verts) != 4:
                    break
                quads.append(nf)
                nxt = next((x for x in nf.edges if x is not edge and v in x.verts), None)
                if nxt is None:
                    break
                f, edge = nf, nxt


def _union_polygon(faces):
    """Boundary of the union of faces as an ordered vertex list, or None
    if the union is not a simple disk without inner vertices."""
    count = {}
    for f in faces:
        for e in f.edges:
            count[e] = count.get(e, 0) + 1
    border = [e for e, c in count.items() if c == 1]
    nbr = {}
    for e in border:
        a, b = e.verts
        nbr.setdefault(a, []).append(b)
        nbr.setdefault(b, []).append(a)
    if not nbr or any(len(x) != 2 for x in nbr.values()):
        return None
    if any(v not in nbr for f in faces for v in f.verts):
        return None
    start = next(iter(nbr))
    poly = [start]
    prev, cur = None, start
    while True:
        a, b = nbr[cur]
        nxt = a if a is not prev else b
        if nxt is start:
            break
        poly.append(nxt)
        prev, cur = cur, nxt
        if len(poly) > len(nbr):
            return None
    if len(poly) != len(nbr) or len(poly) % 2:
        return None
    return poly


def _quadrangulations(idx):
    """Every split of the polygon (list of indices) into quads without new vertices."""
    n = len(idx)
    if n == 4:
        yield [tuple(idx)]
        return
    if n < 4 or n % 2:
        return
    p0, p1 = idx[0], idx[1]
    for a in range(2, n - 1):
        s1 = idx[1:a + 1]
        if len(s1) != 2 and len(s1) % 2:
            continue
        for b in range(a + 1, n):
            s2 = idx[a:b + 1]
            s3 = idx[b:] + [p0]
            if len(s2) != 2 and len(s2) % 2:
                continue
            if len(s3) != 2 and len(s3) % 2:
                continue
            subs = [s for s in (s1, s2, s3) if len(s) > 2]
            quad = (p0, p1, idx[a], idx[b])

            def combine(i):
                if i == len(subs):
                    yield []
                    return
                for q1 in _quadrangulations(subs[i]):
                    for rest in combine(i + 1):
                        yield q1 + rest
            for rest in combine(0):
                yield [quad] + rest


def _resplit_options(faces):
    """Valid quad layouts for the union of faces: list of (penalty, quads as vertex lists)."""
    poly = _union_polygon(faces)
    if poly is None or len(poly) > 10:
        return []
    out = []
    for layout in _quadrangulations(list(range(len(poly)))):
        quads = [[poly[i] for i in q] for q in layout]
        pts = [[v.co for v in q] for q in quads]
        if not all(qf._quad_ok(q, _RESPLIT_MIN_ANGLE, _RESPLIT_MAX_FOLD) for q in pts):
            continue
        # skip layouts that rebuild an existing edge set unchanged
        pen = _quality_penalty(pts)
        if pen is not None:
            out.append((pen, quads))
    return out


def _apply_resplit(bm, faces, quads, new_faces):
    f = bmesh.utils.face_join(list(faces))
    if f is None:
        return False
    order = {v: i for i, v in enumerate(f.verts)}
    if any(v not in order for q in quads for v in q):
        return False
    built = []
    for q in quads:
        nf = bm.faces.new(sorted(q, key=lambda v: order[v]), f)
        nf.copy_from_face_interp(f)
        built.append(nf)
    bm.faces.remove(f)
    new_faces.extend(built)
    return True


# ---------------------------------------------------------------------------
# Candidates
# ---------------------------------------------------------------------------

def candidates(t, targets, opts, preferred=()):
    """All ways to resolve triangle t, best first."""
    found = []
    seen = set()

    def add_resplit(region, t2, base):
        key = ('R', frozenset(region))
        if key in seen:
            return
        seen.add(key)
        old = {frozenset(f.verts) for f in region}
        for pen, quads in _resplit_options(region):
            if any(frozenset(q) in old for q in quads):
                continue
            score = base + 6.0 * pen - 1.0
            if t2 in preferred:
                score -= 3.0
            found.append({"score": score, "kind": 'R', "t": t, "faces": region[1:-1], "edges": [],
                          "t2": t2, "sm": False, "em": False, "v": None, "quads": quads,
                          "n": len(found)})

    for _v, quads, t2 in _fan_walks(t, targets):
        add_resplit([t] + quads + [t2], t2, 0.8 * len(quads))

    for cost, kind, faces, edges, t2 in qf._find_paths(
            t, targets, lambda f: not f.hide, float(opts["max_length"]), _TURN_COST, max_results=80):
        if kind == 'B' and not opts["use_border"]:
            continue
        k = len(faces)
        if kind == 'T' and 1 <= k <= 3:
            add_resplit([t] + list(faces) + [t2], t2, 0.8 * k)
        straight_start = k >= 1 and qf._opposite_edge(faces[0], edges[0]) is edges[1]
        straight_end = kind == 'T' and k >= 1 and qf._opposite_edge(faces[-1], edges[-1]) is edges[-2]
        for sm in ((True, False) if straight_start else (False,)):
            for em in ((True, False) if straight_end else (False,)):
                if k == 0 and kind == 'T':
                    continue
                quads = qf._predict_path_quads(t, kind, faces, edges, t2, sm, em)
                if not all(qf._quad_ok(q, _MIN_ANGLE, _MAX_FOLD, allow_flat=True) for q in quads):
                    continue
                pen = _quality_penalty(quads)
                if pen is None:
                    continue
                key = (tuple(faces), tuple(edges), t2, sm, em)
                if key in seen:
                    continue
                seen.add(key)
                flats = (0 if sm or (kind == 'B' and k == 0) else 1) + (0 if em or kind == 'B' else 1)
                score = cost + 2.0 * flats + 6.0 * pen + (0.75 if kind == 'B' else 0.0)
                if t2 is not None and t2 in preferred:
                    score -= 3.0
                found.append({"score": score, "kind": kind, "t": t, "faces": faces, "edges": edges,
                              "t2": t2, "sm": sm, "em": em, "v": None, "n": len(found)})
    found.sort(key=lambda c: (c["score"], c["n"]))
    return found


def _group(p):
    return [p["t"]] + list(p["faces"]) + ([p["t2"]] if p["t2"] is not None else [])


def _mirror_plan(mirror, p):
    mt = mirror.face(p["t"])
    mf = [mirror.face(f) for f in p["faces"]]
    me = [mirror.edge(e) for e in p["edges"]]
    mt2 = mirror.face(p["t2"]) if p["t2"] is not None else None
    mv = mirror.vert(p["v"]) if p["v"] is not None else None
    if mt is None or any(f is None for f in mf) or any(e is None for e in me):
        return None
    if p["t2"] is not None and mt2 is None:
        return None
    if p["v"] is not None and mv is None:
        return None
    mq = None
    if p.get("quads") is not None:
        mq = [[mirror.vert(v) for v in q] for q in p["quads"]]
        if any(v is None for q in mq for v in q):
            return None
    return dict(p, t=mt, faces=mf, edges=me, t2=mt2, v=mv, quads=mq)


def _symmetric(mirror, p):
    """Mirrored plan, True if the plan is its own mirror, False if they clash."""
    if mirror.face(p["t"]) is None:
        return True
    mp = _mirror_plan(mirror, p)
    if mp is None:
        return False
    g, mg = set(_group(p)), set(_group(mp))
    if g == mg:
        return True
    if g & mg or set(p["edges"]) & set(mp["edges"]):
        return False
    return mp


def _apply(bm, p, new_faces):
    if p["kind"] == 'R':
        return _apply_resplit(bm, _group(p), p["quads"], new_faces)
    return qf._apply_path(p["t"], p["kind"], p["faces"], p["edges"], p["t2"], p["sm"], p["em"], new_faces)


def fix_triangles(bm, tris, opts):
    """Resolve the given triangles. Returns (fixed, variants of the first, new faces)."""
    use_mirror = opts["symmetry"]
    selected = set(tris)
    done = 0
    variants = 0
    new_faces = []
    for idx, t in enumerate(tris):
        if not t.is_valid or len(t.verts) != 3:
            continue
        bm.normal_update()
        mirror = None
        if use_mirror:
            mirror = qf._Mirror(bm)
            if not mirror.ok:
                mirror = None
        targets = {f for f in bm.faces if len(f.verts) == 3 and not f.hide and f is not t}
        valid = []
        for p in candidates(t, targets, opts, preferred=selected):
            mp = True if mirror is None else _symmetric(mirror, p)
            if mp is not False:
                valid.append((p, mp))
        if not valid:
            continue
        if idx == 0:
            variants = len(valid)
            p, mp = valid[min(opts["variant"], len(valid) - 1)]
        else:
            p, mp = valid[0]
        for plan in ([p] if mp is True else [p, mp]):
            if _apply(bm, plan, new_faces):
                done += 2 if plan["kind"] in {'T', 'R'} else 1
    return done, variants, [f for f in dict.fromkeys(new_faces) if f.is_valid]


class MESH_OT_sen_trifix(bpy.types.Operator):
    """Resolve the selected triangles. Choose between several variants"""
    bl_idname = "mesh.sen_trifix"
    bl_label = "Fix Triangles"
    bl_options = {'REGISTER', 'UNDO'}

    variant: IntProperty(
        name="Variant",
        description="Which solution to use. 0 = best",
        default=0, min=0, max=200)
    max_length: IntProperty(
        name="Max Cut Length",
        description="How many quads a cut may run through",
        default=12, min=0, max=200)
    use_border: BoolProperty(
        name="Use Mesh Border",
        description="A triangle may be resolved by a cut that ends at the mesh border",
        default=True)
    symmetry: BoolProperty(
        name="Symmetry X",
        description="Do the same on the mirrored side, when the mesh is symmetric",
        default=True)
    relax: BoolProperty(
        name="Relax",
        description="Even out the new quads and their neighbours with Relax Faces",
        default=True)

    _variants = 0

    @classmethod
    def poll(cls, context):
        return context.mode == 'EDIT_MESH'

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        col = layout.column()
        col.prop(self, "variant")
        if self._variants:
            col.label(text=f"{self._variants} variants found")
        col.separator()
        col.prop(self, "max_length")
        col.prop(self, "use_border")
        col.prop(self, "symmetry")
        col.prop(self, "relax")

    def execute(self, context):
        opts = {
            "variant": self.variant,
            "max_length": self.max_length,
            "use_border": self.use_border,
            "symmetry": self.symmetry,
        }
        ob = context.edit_object
        if ob is None or ob.type != 'MESH':
            return {'CANCELLED'}
        me = ob.data
        bm = bmesh.from_edit_mesh(me)
        tris = [f for f in bm.faces if f.select and len(f.verts) == 3]
        if not tris:
            self.report({'WARNING'}, "Fix Triangles: select one or more triangles")
            return {'CANCELLED'}
        active = bm.faces.active
        if active in tris:
            tris.remove(active)
            tris.insert(0, active)
        fixed, variants, new_faces = fix_triangles(bm, tris, opts)
        type(self)._variants = variants
        for seq in (bm.faces, bm.edges, bm.verts):
            for elem in seq:
                elem.select = False
        for f in new_faces:
            f.select_set(True)
        if self.relax and new_faces:
            region = set(new_faces)
            for f in new_faces:
                for v in f.verts:
                    region.update(v.link_faces)
            flowrelax.relax(bm, list(region), flowrelax.default_opts(iterations=5, symmetry=self.symmetry))
        bmesh.update_edit_mesh(me, loop_triangles=True, destructive=True)
        left = sum(1 for f in bm.faces if len(f.verts) == 3)
        if fixed == 0:
            self.report({'WARNING'}, "Fix Triangles: no solution found, try a longer cut")
        else:
            shown = min(self.variant, max(variants - 1, 0))
            self.report({'INFO'}, f"Fix Triangles: variant {shown} of {variants}, "
                                  f"{fixed} triangles fixed, {left} left in the mesh")
        return {'FINISHED'}


classes = (MESH_OT_sen_trifix,)
