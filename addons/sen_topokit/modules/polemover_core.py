# SPDX-FileCopyrightText: 2026 PolyRebels
# SPDX-License-Identifier: GPL-3.0-or-later
"""PoleMover core without bpy: quad region, edge rotation, search for pole moves."""


def _edge(a, b):
    return frozenset((a, b))


def _canon(face):
    """Face tuple rotated so the smallest vertex comes first, orientation kept."""
    i = face.index(min(face))
    return face[i:] + face[:i]


class QuadState:
    """Quads of a region. Edges with one region face and locked edges never rotate."""

    __slots__ = ("faces", "fixed_valence", "border", "locked", "edge_faces", "vert_edges", "_next")

    @classmethod
    def from_faces(cls, faces, fixed_valence, border, locked):
        s = cls()
        s.faces = dict(faces)
        s.fixed_valence = fixed_valence
        s.border = border
        s.locked = locked
        s.edge_faces = {}
        s.vert_edges = {}
        for fid, f in s.faces.items():
            for i in range(4):
                e = _edge(f[i], f[(i + 1) % 4])
                s.edge_faces.setdefault(e, []).append(fid)
                for v in e:
                    s.vert_edges.setdefault(v, set()).add(e)
        s._next = max(s.faces, default=-1) + 1
        return s

    def _copy(self):
        s = QuadState()
        s.faces = dict(self.faces)
        s.fixed_valence = self.fixed_valence
        s.border = self.border
        s.locked = self.locked
        s.edge_faces = {e: list(f) for e, f in self.edge_faces.items()}
        s.vert_edges = {v: set(es) for v, es in self.vert_edges.items()}
        s._next = self._next
        return s

    def edges_of(self, v):
        return self.vert_edges.get(v, set())

    def valence(self, v):
        return len(self.vert_edges.get(v, ())) + self.fixed_valence.get(v, 0)

    def charge(self, v):
        return (3 if v in self.border else 4) - self.valence(v)

    def singular(self):
        """Interior vertices with a charge other than 0."""
        out = {}
        for v in self.vert_edges:
            if v in self.border:
                continue
            q = self.charge(v)
            if q:
                out[v] = q
        return out

    def key(self):
        return frozenset(_canon(f) for f in self.faces.values())

    def _min_valence(self, v):
        return 2 if v in self.border else 3

    def hexagon(self, a, b):
        """The six corners around edge (a, b) in face orientation, a/b at 0 and 3, or None."""
        e = _edge(a, b)
        fids = self.edge_faces.get(e)
        if fids is None or len(fids) != 2 or e in self.locked:
            return None
        f1, f2 = (self.faces[i] for i in fids)
        for u, v in ((a, b), (b, a)):
            i = f1.index(u)
            if f1[(i + 1) % 4] == v:
                break
        else:
            return None
        j = f1.index(v)
        k = f2.index(u)
        if f2[(k - 1) % 4] != v:
            return None
        h = (v, f1[(j + 1) % 4], f1[(j + 2) % 4], u, f2[(k + 1) % 4], f2[(k + 2) % 4])
        return h, fids

    def rotate(self, a, b, ccw):
        """Rotate edge (a, b). Returns (new state, removed face ids, added face ids) or None."""
        hx = self.hexagon(a, b)
        if hx is None:
            return None
        h, fids = hx
        i = 1 if ccw else 2
        c, d = h[i], h[(i + 3) % 6]
        if c == d or _edge(c, d) in self.edge_faces:
            return None
        for v in (a, b):
            if self.valence(v) - 1 < self._min_valence(v):
                return None
        q1 = (h[i], h[(i + 1) % 6], h[(i + 2) % 6], h[(i + 3) % 6])
        q2 = (h[(i + 3) % 6], h[(i + 4) % 6], h[(i + 5) % 6], h[i])
        if len(set(q1)) != 4 or len(set(q2)) != 4:
            return None
        s = self._copy()
        for fid in fids:
            f = s.faces.pop(fid)
            for k in range(4):
                e = _edge(f[k], f[(k + 1) % 4])
                lst = s.edge_faces[e]
                lst.remove(fid)
                if not lst:
                    del s.edge_faces[e]
                    for v in e:
                        s.vert_edges[v].discard(e)
        added = []
        for q in (q1, q2):
            fid = s._next
            s._next += 1
            s.faces[fid] = q
            added.append(fid)
            for k in range(4):
                e = _edge(q[k], q[(k + 1) % 4])
                s.edge_faces.setdefault(e, []).append(fid)
                for v in e:
                    s.vert_edges.setdefault(v, set()).add(e)
        return s, tuple(fids), tuple(added)


# ---------------------------------------------------------------------------
# Geometry (plain tuples, no mathutils)
# ---------------------------------------------------------------------------

import math  # noqa: E402

MIN_ANGLE = math.radians(5.0)
MAX_FOLD = math.radians(60.0)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _len(a):
    return math.sqrt(_dot(a, a))


def _angle(a, b):
    la, lb = _len(a), _len(b)
    if la < 1e-12 or lb < 1e-12:
        return None
    return math.acos(max(-1.0, min(1.0, _dot(a, b) / (la * lb))))


def _tri_normal(p, a, b, c):
    return _cross(_sub(p[b], p[a]), _sub(p[c], p[a]))


def _normal(face, pos):
    n = (0.0, 0.0, 0.0)
    k = len(face)
    for i in range(k):
        c = _cross(pos[face[i]], pos[face[(i + 1) % k]])
        n = (n[0] + c[0], n[1] + c[1], n[2] + c[2])
    return n


def quad_ok(quad, old_quads, pos):
    """New quad: corners >= 5 deg and not concave (straight 180 deg corners are fine),
    fold <= 60 deg over the diagonals with two real triangles, same side as the old faces."""
    n = _normal(quad, pos)
    if _len(n) < 1e-12:
        return False
    for i in range(4):
        e1 = _sub(pos[quad[i - 1]], pos[quad[i]])
        e2 = _sub(pos[quad[(i + 1) % 4]], pos[quad[i]])
        a = _angle(e1, e2)
        if a is None or a < MIN_ANGLE:
            return False
        # concave corner: the turn goes against the quad normal
        if _dot(_cross(e2, e1), n) < -1e-6 * _len(n) * _len(e1) * _len(e2):
            return False
    for i in range(2):
        a, b, c, d = (quad[(i + k) % 4] for k in range(4))
        n1, n2 = _tri_normal(pos, a, b, c), _tri_normal(pos, a, c, d)
        if _len(n1) < 1e-12 or _len(n2) < 1e-12:
            continue
        if _angle(n1, n2) > MAX_FOLD:
            return False
    ref = (0.0, 0.0, 0.0)
    for q in old_quads:
        m = _normal(q, pos)
        ref = (ref[0] + m[0], ref[1] + m[1], ref[2] + m[2])
    return _dot(n, ref) > 0.0


def quality(quads, pos):
    """Mean deviation of the quad corners from 90 degrees, 0 = perfect."""
    total = 0.0
    count = 0
    for q in quads:
        for i in range(4):
            a = _angle(_sub(pos[q[i - 1]], pos[q[i]]), _sub(pos[q[(i + 1) % 4]], pos[q[i]]))
            if a is None:
                return 1.0
            total += abs(a - math.pi / 2)
            count += 1
    return total / count / (math.pi / 2) if count else 0.0


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

class Plan:
    __slots__ = ("steps", "state", "cost")

    def __init__(self, steps, state, cost):
        self.steps = steps
        self.state = state
        self.cost = cost


class _Ctx:
    """Distances in mean edge lengths, start charges, sinks."""

    def __init__(self, start, pos, opts):
        self.start = start
        self.pos = pos
        self.opts = opts
        lens = [_len(_sub(pos[a], pos[b])) for a, b in (tuple(e) for e in start.edge_faces)]
        self.unit = (sum(lens) / len(lens)) if lens else 1.0
        self.q0 = {v: start.charge(v) for v in start.vert_edges}
        self.border_pos = [pos[v] for v in start.border if v in start.vert_edges]
        self._bd = {}

    def dist(self, a, b):
        return _len(_sub(self.pos[a], self.pos[b])) / self.unit

    def border_dist(self, v):
        d = self._bd.get(v)
        if d is None:
            p = self.pos[v]
            d = min((_len(_sub(p, b)) for b in self.border_pos), default=math.inf) / self.unit
            self._bd[v] = d
        return d

    def changed(self, st):
        return {v: st.charge(v) - self.q0.get(v, 0) for v in st.vert_edges
                if st.charge(v) != self.q0.get(v, 0)}

    def border_ok(self, st):
        if self.opts["use_border"]:
            return True
        return all(st.charge(v) == self.q0.get(v, 0) for v in st.border if v in st.vert_edges)

    def sink(self, st, v, sign, others):
        """Distance from v to the nearest place where a charge of this sign can vanish."""
        best = math.inf
        if self.opts["use_border"]:
            best = 0.5 if v in st.border else self.border_dist(v)
        for w, q in others.items():
            if w != v and q * sign < 0:
                best = min(best, self.dist(v, w))
        return best


def _mirror_step(st, mirror, a, b, new_edge):
    """The mirrored rotation on st: the one whose new edge is the mirror of new_edge."""
    ma, mb = mirror.get(a), mirror.get(b)
    if ma is None or mb is None or {ma, mb} == {a, b}:
        return None
    want = {mirror.get(v) for v in new_edge}
    for ccw in (True, False):
        r = st.rotate(ma, mb, ccw)
        if r is not None and set(_new_edge(r[0], r[2])) == want:
            return (ma, mb, ccw), r
    return None


def _new_edge(st, added):
    a, b = (set(st.faces[i]) for i in added)
    return tuple(a & b)


_EXTRA_DEPTH = 2  # after the first solution, look this many steps further for variants


def _search(start, pos, seeds, opts, mirror, cost_fn, goal_fn, rank_fn):
    ctx = _Ctx(start, pos, opts)
    frontier = [(cost_fn(ctx, start, 0), [], start)]
    seen = {start.key()}
    solutions = []
    first = None
    for depth in range(opts["max_steps"]):
        children = []
        for _c, steps, st in frontier:
            active = set(seeds) | set(ctx.changed(st))
            edges = set()
            for v in active:
                edges.update(st.edges_of(v))
            for e in edges:
                a, b = sorted(e)
                for ccw in (True, False):
                    r = st.rotate(a, b, ccw)
                    if r is None:
                        continue
                    nst, removed, added = r
                    old = [st.faces[i] for i in removed]
                    if not all(quad_ok(nst.faces[i], old, pos) for i in added):
                        continue
                    new_steps = steps + [(a, b, ccw)]
                    if mirror is not None:
                        m = _mirror_step(nst, mirror, a, b, _new_edge(nst, added))
                        if m is None:
                            continue
                        mstep, (mst, mremoved, madded) = m
                        mold = [nst.faces[i] for i in mremoved]
                        if not all(quad_ok(mst.faces[i], mold, pos) for i in madded):
                            continue
                        nst = mst
                        new_steps.append(mstep)
                    k = nst.key()
                    if k in seen:
                        continue
                    seen.add(k)
                    if goal_fn(ctx, nst) and ctx.border_ok(nst):
                        solutions.append(Plan(new_steps, nst, cost_fn(ctx, nst, len(new_steps))))
                        continue
                    children.append((cost_fn(ctx, nst, len(new_steps)), new_steps, nst))
        if solutions and first is None:
            first = depth
        if (len(solutions) >= opts["max_solutions"] or not children
                or (first is not None and depth >= first + _EXTRA_DEPTH)):
            break
        children.sort(key=lambda c: c[0])
        frontier = children[:opts["beam"]]
    solutions.sort(key=lambda p: rank_fn(ctx, p))
    return solutions[:opts["max_solutions"]]


def _changed_quads(start, plan):
    keys = start.key()
    return [f for f in plan.state.faces.values() if _canon(f) not in keys]


def move_pole(state, pos, pole, target, opts, mirror):
    """Plans that put the charge of pole onto target, best first."""
    q = state.charge(pole)
    if q == 0 or pole in state.border or target in state.border or target not in state.vert_edges:
        return []
    count0 = len(state.singular())

    def cost(ctx, st, n):
        c = 0.0
        if st.charge(target) != q:
            cands = [v for v in st.vert_edges if st.charge(v) == q and v not in st.border]
            c += 4.0 * min((ctx.dist(target, v) for v in cands), default=10.0)
        changed = ctx.changed(st)
        for v, dq in changed.items():
            if (v == pole and st.charge(v) == 0) or (v == target and st.charge(v) == q):
                continue
            c += abs(dq) * ctx.sink(st, v, dq, changed)
        return c + 0.1 * n

    def goal(ctx, st):
        return st.charge(target) == q and st.charge(pole) == 0 and len(st.singular()) <= count0

    def rank(ctx, p):
        return (len(p.steps), quality(_changed_quads(state, p), pos))

    return _search(state, pos, [pole, target], opts, mirror, cost, goal, rank)


def cancel_pairs(state, pos, poles, opts, mirror):
    """Plans that remove poles (pairs cancel each other or leave over the border), best first."""
    count0 = len(state.singular())
    if not poles or count0 == 0:
        return []

    def cost(ctx, st, n):
        sing = st.singular()
        c = 2.0 * len(sing)
        for v, q in sing.items():
            c += 0.5 * abs(q) * min(ctx.sink(st, v, q, sing), 10.0)
        return c + 0.1 * n

    def goal(ctx, st):
        return len(st.singular()) < count0

    def rank(ctx, p):
        return (len(p.state.singular()), len(p.steps), quality(_changed_quads(state, p), pos))

    return _search(state, pos, list(poles), opts, mirror, cost, goal, rank)
