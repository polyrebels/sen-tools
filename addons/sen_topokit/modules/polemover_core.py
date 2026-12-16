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

    __slots__ = ("faces", "fixed_valence", "border", "locked", "outer", "edge_faces", "vert_edges", "_next")

    @classmethod
    def from_faces(cls, faces, fixed_valence, border, locked, outer=frozenset()):
        """outer: edges outside the region between region vertices; never created twice."""
        s = cls()
        s.outer = outer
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
        s.outer = self.outer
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

    def preview(self, a, b, ccw):
        """Check a rotation without building it: (face ids, quad1, quad2, new edge) or None."""
        hx = self.hexagon(a, b)
        if hx is None:
            return None
        h, fids = hx
        i = 1 if ccw else 2
        c, d = h[i], h[(i + 3) % 6]
        if c == d or _edge(c, d) in self.edge_faces or _edge(c, d) in self.outer:
            return None
        for v in (a, b):
            if self.valence(v) - 1 < self._min_valence(v):
                return None
        q1 = (h[i], h[(i + 1) % 6], h[(i + 2) % 6], h[(i + 3) % 6])
        q2 = (h[(i + 3) % 6], h[(i + 4) % 6], h[(i + 5) % 6], h[i])
        if len(set(q1)) != 4 or len(set(q2)) != 4:
            return None
        return tuple(fids), q1, q2, (c, d)

    def rotate(self, a, b, ccw):
        """Rotate edge (a, b). Returns (new state, removed face ids, added face ids) or None."""
        pv = self.preview(a, b, ccw)
        if pv is None:
            return None
        fids, q1, q2, _cd = pv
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
        return s, fids, tuple(added)


# ---------------------------------------------------------------------------
# Geometry (plain tuples, no mathutils)
# ---------------------------------------------------------------------------

import math  # noqa: E402

MIN_ANGLE = math.radians(5.0)
MAX_FOLD = math.radians(60.0)
MAX_REFLEX = math.radians(10.0)  # straight corners on curved surfaces bend a little inward
_SIN_REFLEX = math.sin(MAX_REFLEX)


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
    """New quad: corners >= 5 deg, no corner bent inward by more than 10 deg,
    fold <= 60 deg over the better diagonal, same side as the old faces."""
    n = _normal(quad, pos)
    if _len(n) < 1e-12:
        return False
    for i in range(4):
        e1 = _sub(pos[quad[i - 1]], pos[quad[i]])
        e2 = _sub(pos[quad[(i + 1) % 4]], pos[quad[i]])
        a = _angle(e1, e2)
        if a is None or a < MIN_ANGLE:
            return False
        # concave corner: the turn goes against the quad normal by more than MAX_REFLEX
        if _dot(_cross(e2, e1), n) < -_SIN_REFLEX * _len(n) * _len(e1) * _len(e2):
            return False
    # fold over the better diagonal; the other one may cut off a sliver at a straight corner
    folds = []
    for i in range(2):
        a, b, c, d = (quad[(i + k) % 4] for k in range(4))
        n1, n2 = _tri_normal(pos, a, b, c), _tri_normal(pos, a, c, d)
        folds.append(0.0 if _len(n1) < 1e-12 or _len(n2) < 1e-12 else _angle(n1, n2))
    if min(folds) > MAX_FOLD:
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
    """Distances in mean edge lengths, start charges, border."""

    def __init__(self, start, pos, opts):
        self.start = start
        self.pos = pos
        self.opts = opts
        lens = [_len(_sub(pos[a], pos[b])) for a, b in (tuple(e) for e in start.edge_faces)]
        self.unit = (sum(lens) / len(lens)) if lens else 1.0
        self.q0 = {v: start.charge(v) for v in start.vert_edges}
        self.border = start.border
        self.border_pos = [pos[v] for v in start.border if v in start.vert_edges]
        self._bd = {}
        self._ok = {}
        self.sink_cache = {}

    def quad_ok(self, q1, q2, old):
        key = (_canon(q1), _canon(q2))
        r = self._ok.get(key)
        if r is None:
            r = quad_ok(q1, old, self.pos) and quad_ok(q2, old, self.pos)
            self._ok[key] = r
        return r

    def dist(self, a, b):
        return _len(_sub(self.pos[a], self.pos[b])) / self.unit

    def border_dist(self, v):
        d = self._bd.get(v)
        if d is None:
            p = self.pos[v]
            d = min((_len(_sub(p, b)) for b in self.border_pos), default=math.inf) / self.unit
            self._bd[v] = d
        return d

    def charge(self, node, v):
        return self.q0.get(v, 0) + node.chg.get(v, 0)

    def border_ok(self, node):
        return self.opts["use_border"] or not any(v in self.border for v in node.chg)

    def sink(self, v, sign, others):
        """Distance from v to the nearest place where a charge of this sign can vanish."""
        best = math.inf
        if self.opts["use_border"]:
            best = 0.5 if v in self.border else self.border_dist(v)
        for w, q in others.items():
            if w != v and q * sign < 0:
                best = min(best, self.dist(v, w))
        return best


class _Node:
    """A search state. `state` is built only for nodes that enter the beam."""
    __slots__ = ("state", "parent", "steps", "own", "sing", "chg", "h", "cost")


def _fhash(face):
    return hash(_canon(face))


def _apply_delta(ctx, sing, chg, verts_minus, verts_plus):
    """Charges after a rotation: valence -1 at verts_minus (charge +1), +1 at verts_plus."""
    sing = dict(sing)
    chg = dict(chg)
    for vs, dq in ((verts_minus, 1), (verts_plus, -1)):
        for v in vs:
            c = chg.get(v, 0) + dq
            if c:
                chg[v] = c
            else:
                chg.pop(v, None)
            if v not in ctx.border:
                q = ctx.q0.get(v, 0) + c
                if q:
                    sing[v] = q
                else:
                    sing.pop(v, None)
    return sing, chg


def _materialize(node):
    if node.state is None:
        st = _materialize(node.parent)
        for a, b, ccw in node.own:
            st = st.rotate(a, b, ccw)[0]
        node.state = st
    return node.state


def _expand(ctx, parent, a, b, ccw, mirror, seen):
    """Child node for rotating (a, b) (plus its mirror), or None."""
    st = parent.state
    pv = st.preview(a, b, ccw)
    if pv is None:
        return None
    fids, q1, q2, cd = pv
    old = [st.faces[i] for i in fids]
    h = parent.h ^ _fhash(old[0]) ^ _fhash(old[1]) ^ _fhash(q1) ^ _fhash(q2)
    if mirror is None and h in seen:
        return None
    if not ctx.quad_ok(q1, q2, old):
        return None
    sing, chg = _apply_delta(ctx, parent.sing, parent.chg, (a, b), cd)
    own = [(a, b, ccw)]
    if mirror is not None:
        ma, mb = mirror.get(a), mirror.get(b)
        if ma is None or mb is None or {ma, mb} == {a, b}:
            return None
        want = {mirror.get(cd[0]), mirror.get(cd[1])}
        touched = set(old[0]) | set(old[1])
        base = st
        mverts = {v for f in st.edge_faces.get(_edge(ma, mb), ()) for v in st.faces[f]}
        if touched & mverts:
            # the mirrored rotation overlaps the first one: check it on the rotated state
            base = st.rotate(a, b, ccw)[0]
        found = None
        for mccw in (True, False):
            mp = base.preview(ma, mb, mccw)
            if mp is not None and set(mp[3]) == want:
                found = (mccw, mp)
                break
        if found is None:
            return None
        mccw, (mfids, mq1, mq2, mcd) = found
        mold = [base.faces[i] for i in mfids]
        h ^= _fhash(mold[0]) ^ _fhash(mold[1]) ^ _fhash(mq1) ^ _fhash(mq2)
        if h in seen or not ctx.quad_ok(mq1, mq2, mold):
            return None
        sing, chg = _apply_delta(ctx, sing, chg, (ma, mb), mcd)
        own.append((ma, mb, mccw))
    n = _Node()
    n.state = None
    n.parent = parent
    n.own = own
    n.steps = parent.steps + own
    n.sing = sing
    n.chg = chg
    n.h = h
    return n


_EXTRA_DEPTH = 2  # after the first solution, look this many steps further for variants


def _search(start, pos, seeds, opts, mirror, cost_fn, goal_fn, rank_fn):
    ctx = _Ctx(start, pos, opts)
    root = _Node()
    root.state = start
    root.parent = None
    root.own = []
    root.steps = []
    root.sing = start.singular()
    root.chg = {}
    root.h = 0
    for f in start.faces.values():
        root.h ^= _fhash(f)
    frontier = [root]
    seen = {root.h}
    solutions = []
    first = None
    for depth in range(opts["max_steps"]):
        children = []
        for node in frontier:
            st = _materialize(node)
            active = set(seeds) | set(node.chg)
            edges = set()
            for v in active:
                edges.update(st.edges_of(v))
            for e in edges:
                a, b = sorted(e)
                for ccw in (True, False):
                    child = _expand(ctx, node, a, b, ccw, mirror, seen)
                    if child is None or child.h in seen:
                        continue
                    seen.add(child.h)
                    child.cost = cost_fn(ctx, child)
                    if goal_fn(ctx, child) and ctx.border_ok(child):
                        solutions.append(child)
                    else:
                        children.append(child)
        if solutions and first is None:
            first = depth
        if (len(solutions) >= opts["max_solutions"] or not children
                or (first is not None and depth >= first + _EXTRA_DEPTH)):
            break
        children.sort(key=lambda c: c.cost)
        frontier = children[:opts["beam"]]
    plans = [Plan(n.steps, _materialize(n), n.cost) for n in solutions]
    plans.sort(key=lambda p: rank_fn(ctx, p))
    return plans[:opts["max_solutions"]]


def _changed_quads(start, plan):
    keys = start.key()
    return [f for f in plan.state.faces.values() if _canon(f) not in keys]


def _mirror_ok(state, mirror):
    if mirror is None:
        return None
    sing = state.singular()
    if any(mirror.get(v) is None or sing.get(mirror[v]) != q for v, q in sing.items()):
        return None
    return mirror


def _pole_sink(ctx, v, others):
    best = ctx.sink_cache.get(v)
    if best is None:
        best = (0.5 if v in ctx.border else ctx.border_dist(v)) if ctx.opts["use_border"] else math.inf
        for w in others:
            best = min(best, ctx.dist(v, w))
        ctx.sink_cache[v] = best
    return best


def move_pole(state, pos, pole, target, opts, mirror):
    """Plans that put the charge of pole onto target, best first."""
    q = state.charge(pole)
    if q == 0 or pole in state.border or target in state.border or target not in state.vert_edges:
        return []
    count0 = len(state.singular())
    mirror = _mirror_ok(state, mirror)
    others = [v for v in state.singular() if v != pole]

    def cost(ctx, n):
        c = 0.0
        if ctx.charge(n, target) != q:
            cands = [v for v, x in n.sing.items() if x == q]
            c += 4.0 * min((ctx.dist(target, v) for v in cands), default=10.0)
        for v, dq in n.chg.items():
            if (v == pole and ctx.charge(n, v) == 0) or (v == target and ctx.charge(n, v) == q):
                continue
            # a new pair is pushed to the border or into one of the other poles
            c += abs(dq) * min(_pole_sink(ctx, v, others), 10.0)
        return c + 0.1 * len(n.steps)

    def goal(ctx, n):
        return ctx.charge(n, target) == q and ctx.charge(n, pole) == 0 and len(n.sing) <= count0

    def rank(ctx, p):
        return (len(p.steps), quality(_changed_quads(state, p), pos))

    return _search(state, pos, [pole, target], opts, mirror, cost, goal, rank)


def cancel_pairs(state, pos, poles, opts, mirror):
    """Plans that remove poles (pairs cancel each other or leave over the border), best first."""
    count0 = len(state.singular())
    if not poles or count0 == 0:
        return []
    mirror = _mirror_ok(state, mirror)

    def cost(ctx, n):
        c = 2.0 * len(n.sing)
        for v, q in n.sing.items():
            c += 0.5 * abs(q) * min(ctx.sink(v, q, n.sing), 10.0)
        return c + 0.1 * len(n.steps)

    def goal(ctx, n):
        return len(n.sing) < count0

    def rank(ctx, p):
        return (len(p.state.singular()), len(p.steps), quality(_changed_quads(state, p), pos))

    return _search(state, pos, list(poles), opts, mirror, cost, goal, rank)
