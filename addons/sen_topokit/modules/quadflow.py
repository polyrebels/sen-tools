# SPDX-FileCopyrightText: 2026 PolyRebels
# SPDX-License-Identifier: GPL-3.0-or-later
"""
QuadFlow (SEN TopoKit module)  —  a smarter replacement for Blender's "Tris to Quads" (Alt+J).

Why it is better than the built-in operator
-------------------------------------------
Blender's built-in operator joins triangle pairs greedily: it takes the "best"
pair, joins it, and never looks back. That leaves many lonely triangles
scattered across the mesh, and it happily builds skewed / bow-tie quads.

This module treats the problem as a *matching* problem on the triangle graph:

1. Scoring      Every possible triangle pair is scored by real quad quality:
                corner angles close to 90°, flatness, diagonal balance.
                Concave / degenerate quads are rejected outright.
2. Greedy       Best pairs are taken first (like Blender, but with a better score).
3. Augmenting   Remaining single triangles are "rescued" by searching alternating
   paths     chains (re-pairing neighbours) so far more triangles end up in quads.
4. Refinement   Local swaps that raise the total quad quality without losing quads.
5. Lines        Edges that continue straight into a neighbour at both ends belong
                to an edge line. Pairs that keep these lines are preferred, so the
                original quad layout of a triangulated mesh comes back.
6. Symmetry     On mirror-symmetric meshes every decision is made on one side and
                mirrored, so both sides get the same quads.
7. Leftovers    Triangles that still have no partner are connected through a short
                strip of quads (like a partial loop cut) and re-meshed into quads.
                With "Force All Quads", slivers and pole triangles become
                triangle-shaped quads, so no triangle is left over.

Additional extras: delimit by seams, sharp edges, materials and UVs, works in
Edit Mode (selected faces) and Object Mode (all selected mesh objects), and can
optionally re-triangulate existing quads first to redo a bad quad layout.
"""

import math
from collections import deque

import bpy
import bmesh
from bpy.props import BoolProperty, FloatProperty, IntProperty

from . import flowrelax


# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------

def _quad_from_pair(f1, f2, edge):
    """Return the 4 BMVerts of the quad formed by joining f1 and f2 over edge,
    in cyclic order, or None if the topology is unusual."""
    loop = None
    for l in f1.loops:
        if l.edge == edge:
            loop = l
            break
    if loop is None:
        return None
    a = loop.vert
    b = loop.link_loop_next.vert
    c = loop.link_loop_prev.vert          # opposite vertex in f1
    d = None
    for v in f2.verts:
        if v != a and v != b:
            d = v
            break
    if d is None or d == c:
        return None
    # f1 winding: a -> b -> c ; f2 winding: b -> a -> d  => quad: a, d, b, c
    return (a, d, b, c)


def _score_pair(f1, f2, edge, max_face_angle, max_shape_angle):
    """Quality in (0, 1], or -1 if the pair must not be joined."""
    quad = _quad_from_pair(f1, f2, edge)
    if quad is None:
        return -1.0

    # Flatness: angle between the triangle normals
    n1, n2 = f1.normal, f2.normal
    if n1.length_squared < 1e-20 or n2.length_squared < 1e-20:
        return -1.0
    face_angle = n1.angle(n2, 0.0)
    if face_angle > max_face_angle:
        return -1.0

    p = [v.co for v in quad]
    normal = (n1 + n2)
    if normal.length_squared < 1e-20:
        return -1.0
    normal.normalize()

    # Corner angles + convexity
    dev_sum = 0.0
    dev_max = 0.0
    for i in range(4):
        prev = p[i - 1] - p[i]
        nxt = p[(i + 1) % 4] - p[i]
        if prev.length_squared < 1e-20 or nxt.length_squared < 1e-20:
            return -1.0
        # convexity: turning direction must agree with the face normal
        if (nxt.cross(prev)).dot(normal) <= 0.0:
            return -1.0
        ang = prev.angle(nxt, 0.0)
        dev = abs(ang - math.pi / 2.0)
        dev_sum += dev
        if dev > dev_max:
            dev_max = dev
    if dev_max > max_shape_angle:
        return -1.0

    shape_q = 1.0 - (dev_sum / 4.0) / (math.pi / 2.0)          # 1 = perfect rectangle
    worst_q = 1.0 - dev_max / (math.pi / 2.0)

    # Diagonal balance: in a good quad both diagonals have similar length
    d1 = (p[0] - p[2]).length
    d2 = (p[1] - p[3]).length
    diag_q = min(d1, d2) / max(d1, d2) if max(d1, d2) > 0 else 0.0

    flat_q = 1.0 - face_angle / math.pi

    q = (0.55 * shape_q + 0.25 * worst_q + 0.20 * diag_q) * (0.6 + 0.4 * flat_q)
    return max(q, 1e-6)


def _line_strength(edges, max_turn=math.radians(35.0)):
    """How clearly each edge is part of a continuous edge line (0..1).

    An edge is a line edge when it continues almost straight into another
    edge at both ends, and that edge continues straight back into it.
    Diagonals of triangulated quads usually stop at one end.
    """
    cache = {}

    def cont(e, v):
        key = (e, v)
        res = cache.get(key)
        if res is not None:
            return res
        n = v.normal
        d = v.co - e.other_vert(v).co
        d -= n * d.dot(n)
        res = (math.pi, None)
        if d.length_squared > 1e-24:
            for e2 in v.link_edges:
                if e2 is e:
                    continue
                d2 = e2.other_vert(v).co - v.co
                d2 -= n * d2.dot(n)
                if d2.length_squared < 1e-24:
                    continue
                a = d.angle(d2)
                if a < res[0]:
                    res = (a, e2)
        cache[key] = res
        return res

    out = {}
    for e in edges:
        if len(e.link_faces) != 2:
            out[e] = 1.0
            continue
        s = 1.0
        for v in e.verts:
            a, e2 = cont(e, v)
            if e2 is None or cont(e2, v)[1] is not e:
                s = 0.0
                break
            s = min(s, max(0.0, 1.0 - a / max_turn))
        out[e] = s
    return out


def _uvs_match(f1, f2, edge, uv_layers, eps=1e-5):
    if not uv_layers:
        return True
    l1 = next((l for l in f1.loops if l.edge == edge), None)
    l2 = next((l for l in f2.loops if l.edge == edge), None)
    if l1 is None or l2 is None:
        return False
    for uv in uv_layers:
        # l1: a->b, l2: b->a
        a1 = l1[uv].uv
        b1 = l1.link_loop_next[uv].uv
        b2 = l2[uv].uv
        a2 = l2.link_loop_next[uv].uv
        if (a1 - a2).length > eps or (b1 - b2).length > eps:
            return False
    return True


# ---------------------------------------------------------------------------
# Matching optimisation
# ---------------------------------------------------------------------------

class _Matcher:
    """Matching on the triangle adjacency graph.

    Objective (lexicographic-ish):
      1. as many pairs as possible            (augment)
      2. high quad quality                    (q per pair)
      3. regular topology: vertex valence 4   (lam * valence penalty)
    """

    def __init__(self, n, pairs, ends=None, val0=None, target=None, lam=0.0, relaxed=None):
        # pairs: list of (i, j, quality); ends[(i,j)] = (vert_u, vert_w)
        self.n = n
        self.mate = [-1] * n
        self.q = {}
        self.adj = [[] for _ in range(n)]
        for i, j, q in pairs:
            self.q[(i, j)] = q
            self.q[(j, i)] = q
            self.adj[i].append(j)
            self.adj[j].append(i)
        for i in range(n):
            self.adj[i].sort(key=lambda j, i=i: -self.q[(i, j)])
        self.pairs = sorted(pairs, key=lambda t: -t[2])
        self.ends = ends or {}
        self.val0 = val0 or []
        self.target = target or []
        self.lam = lam if (ends and val0) else 0.0
        self.rem = [0] * len(self.val0)
        self.relaxed = relaxed or set()
        self.mu = 0.0

    # -- valence bookkeeping -------------------------------------------------
    def _pen(self, v, r):
        t = self.target[v]
        if t is None:
            return 0.0
        d = self.val0[v] - r - t
        return d * d

    def _end(self, a, b):
        e = self.ends.get((a, b))
        return e if e is not None else self.ends.get((b, a))

    def _gain(self, a, b):
        """Objective gain of adding pair (a, b) given current state."""
        g = self.q[(a, b)]
        if self.lam:
            u, w = self._end(a, b)
            rem = self.rem
            g += self.lam * (self._pen(u, rem[u]) - self._pen(u, rem[u] + 1)
                             + self._pen(w, rem[w]) - self._pen(w, rem[w] + 1))
        return g

    def _unpair(self, a):
        b = self.mate[a]
        if b == -1:
            return
        if self.lam:
            u, w = self._end(a, b)
            self.rem[u] -= 1
            self.rem[w] -= 1
        self.mate[a] = -1
        self.mate[b] = -1

    def _link(self, a, b):
        if self.mate[a] == b:
            return
        self._unpair(a)
        self._unpair(b)
        self.mate[a] = b
        self.mate[b] = a
        if self.lam:
            u, w = self._end(a, b)
            self.rem[u] += 1
            self.rem[w] += 1

    def _local_obj(self, pairs_, verts):
        val = sum(self.q[p] for p in pairs_)
        if self.lam:
            val -= self.lam * sum(self._pen(v, self.rem[v]) for v in verts)
        return val

    def _verts_of(self, pairs_):
        vs = set()
        if self.lam:
            for a, b in pairs_:
                vs.update(self._end(a, b))
        return vs

    # -- stages --------------------------------------------------------------
    def greedy(self):
        mate = self.mate
        relaxed = self.relaxed
        if not self.lam:
            for i, j, _q in self.pairs:
                if (i, j) in relaxed:
                    continue
                if mate[i] == -1 and mate[j] == -1:
                    self._link(i, j)
            return
        import heapq
        heap = [(-self._gain(i, j), i, j) for i, j, _q in self.pairs if (i, j) not in relaxed]
        heapq.heapify(heap)
        while heap:
            neg, i, j = heapq.heappop(heap)
            if mate[i] != -1 or mate[j] != -1:
                continue
            g = self._gain(i, j)
            if g < -neg - 1e-9:
                heapq.heappush(heap, (-g, i, j))     # stale priority
                continue
            self._link(i, j)

    # -- edge flow ------------------------------------------------------------
    def setup_flow(self, mu, quadv, co, tri_nbrs):
        """quadv[(i,j)] = cyclic vertex ids of the quad of pair (i,j);
        tri_nbrs[i] = list of ('t', k) or ('f', cycle) across the edges of tri i."""
        self.mu = mu
        self.quadv = quadv
        self.co = co
        self.tri_nbrs = tri_nbrs

    def _continuity(self, Q, N):
        """How straight the edge lines continue from quad Q into neighbour N
        across their shared edge (0..1 per shared edge)."""
        common = [v for v in Q if v in N]
        if len(common) != 2:
            return 0.0
        co = self.co
        tot = 0.0
        nq = len(Q)
        nn = len(N)
        for a in common:
            b = common[1] if a == common[0] else common[0]
            ia = Q.index(a)
            xq = Q[(ia + 1) % nq] if Q[(ia - 1) % nq] == b else Q[(ia - 1) % nq]
            ja = N.index(a)
            xn = N[(ja + 1) % nn] if N[(ja - 1) % nn] == b else N[(ja - 1) % nn]
            d1 = co[xq] - co[a]
            d2 = co[xn] - co[a]
            l = d1.length * d2.length
            if l <= 0.0:
                continue
            tot += (1.0 - d1.dot(d2) / l) * 0.5        # 1 = perfectly straight
        return tot * 0.5

    def _flow_score(self, i, j):
        Q = self.quadv[(i, j)]
        mate = self.mate
        tot = 0.0
        for t in (i, j):
            for kind, x in self.tri_nbrs[t]:
                if kind == 't':
                    if x == i or x == j:
                        continue
                    m = mate[x]
                    if m == -1:
                        continue
                    N = self.quadv[(x, m)]
                else:
                    N = x
                c = self._continuity(Q, N)
                # straight continuation is rewarded, a kink is punished
                tot += c * c * 2.0 - 0.5
        return tot

    def grow(self):
        """Advancing-front matching: pairs are added next to already decided
        quads, preferring those that continue the existing edge lines."""
        import heapq
        mate, relaxed, mu = self.mate, self.relaxed, self.mu
        nbr_pairs = [[] for _ in range(self.n)]
        for i, j, _q in self.pairs:
            if (i, j) in relaxed:
                continue
            nbr_pairs[i].append(j)
            nbr_pairs[j].append(i)

        def prio(i, j):
            return self._gain(i, j) + mu * self._flow_score(i, j)

        heap = [(-prio(i, j), i, j) for i, j, _q in self.pairs if (i, j) not in relaxed]
        heapq.heapify(heap)
        while heap:
            neg, i, j = heapq.heappop(heap)
            if mate[i] != -1 or mate[j] != -1:
                continue
            p = prio(i, j)
            if p < -neg - 1e-9:
                heapq.heappush(heap, (-p, i, j))
                continue
            self._link(i, j)
            # neighbours' priorities changed: push fresh entries
            for t in (i, j):
                for kind, k in self.tri_nbrs[t]:
                    if kind != 't' or mate[k] != -1:
                        continue
                    for l in nbr_pairs[k]:
                        if mate[l] == -1:
                            heapq.heappush(heap, (-prio(k, l), k, l))

    def augment(self, max_depth, strict_only=True):
        """Rescue unmatched triangles by flipping alternating paths."""
        mate = self.mate
        improved = True
        rounds = 0
        while improved and rounds < 20:
            improved = False
            rounds += 1
            for u in range(self.n):
                if mate[u] != -1 or not self.adj[u]:
                    continue
                if self._augment_from(u, max_depth, strict_only):
                    improved = True

    def _augment_from(self, u, max_depth, strict_only=True):
        mate = self.mate
        relaxed = self.relaxed if strict_only else ()
        adj = self.adj
        visited = {u}
        parent = {}
        queue = deque([(u, 0)])
        while queue:
            x, depth = queue.popleft()
            if depth >= max_depth:
                continue
            for y in adj[x]:
                if y in visited or (x, y) in relaxed:
                    continue
                if mate[y] == -1:
                    while True:
                        prev_y = mate[x] if x != u else -1
                        self._link(x, y)
                        if x == u:
                            return True
                        y = prev_y
                        x = parent[y]
                z = mate[y]
                if z in visited:
                    continue
                visited.add(y)
                visited.add(z)
                parent[y] = x
                queue.append((z, depth + 1))
        return False

    def refine(self, rounds=6):
        """Local moves that raise quality + regularity without losing pairs."""
        mate, q, adj = self.mate, self.q, self.adj
        for _ in range(rounds):
            changed = 0
            for a in range(self.n):
                b = mate[a]
                if b == -1:
                    continue
                for c in adj[a]:
                    if c == b:
                        continue
                    d = mate[c]
                    if d == a:
                        continue
                    if d == -1:
                        old_p, new_p = [(a, b)], [(a, c)]
                    else:
                        if (b, d) not in q:
                            continue
                        old_p, new_p = [(a, b), (c, d)], [(a, c), (b, d)]
                    verts = self._verts_of(old_p + new_p)
                    before = self._local_obj(old_p, verts)
                    for x, y in new_p:
                        self._link(x, y)
                    after = self._local_obj(new_p, verts)
                    if after > before + 1e-6:
                        changed += 1
                        break
                    # revert
                    for x, y in new_p:
                        self._unpair(x)
                    for x, y in old_p:
                        self._link(x, y)
                b = mate[a]
            if not changed:
                break

    def result(self):
        out = []
        for i, j in enumerate(self.mate):
            if j > i:
                out.append((i, j))
        return out


# ---------------------------------------------------------------------------
# Stage 2: eliminate leftover triangles by cutting quad strips
# ---------------------------------------------------------------------------
#
# Two leftover triangles T1, T2 connected by a straight strip of quads
# Q1..Qk are re-meshed without any triangle:
#   * a vertex is inserted in the middle of every edge between strip quads
#   * T1+Q1 (and Qk+T2) are merged and re-split from the triangle's tip to
#     the new mid vertex -> two clean quads, no 180° corners
#   * every inner strip quad is split mid-to-mid into two quads
# A single triangle can also be resolved by a strip that runs into the mesh
# border (the border edge receives the extra vertex).

def _loop_on(face, edge):
    for l in face.loops:
        if l.edge == edge:
            return l
    return None


def _tip(tri, edge):
    l = _loop_on(tri, edge)
    return l.link_loop_prev.vert if l else None


def _edge_allowed(e, opts, uv_layers):
    if opts["delimit_seam"] and e.seam:
        return False
    if opts["delimit_sharp"] and not e.smooth:
        return False
    lf = e.link_faces
    if len(lf) == 2:
        if opts["delimit_material"] and lf[0].material_index != lf[1].material_index:
            return False
        if uv_layers and not _uvs_match(lf[0], lf[1], e, uv_layers):
            return False
    return True


def _opposite_edge(quad, edge):
    l = _loop_on(quad, edge)
    return l.link_loop_next.link_loop_next.edge if l else None



def _newell(pts):
    from mathutils import Vector
    n = Vector((0.0, 0.0, 0.0))
    k = len(pts)
    for i in range(k):
        a, b = pts[i], pts[(i + 1) % k]
        n.x += (a.y - b.y) * (a.z + b.z)
        n.y += (a.z - b.z) * (a.x + b.x)
        n.z += (a.x - b.x) * (a.y + b.y)
    return n


def _quad_ok(pts, min_angle, max_fold, allow_flat=False):
    """Convex (w.r.t. its own normal), not degenerate, not folded.
    allow_flat permits 180° corners (a vertex lying on a straight edge)."""
    n = _newell(pts)
    if n.length_squared < 1e-24:
        return False
    for i in range(4):
        a = pts[i - 1] - pts[i]
        b = pts[(i + 1) % 4] - pts[i]
        if a.length_squared < 1e-20 or b.length_squared < 1e-20:
            return False
        turn = b.cross(a).dot(n)
        if allow_flat:
            if turn < -1e-4 * a.length * b.length * n.length:
                return False
        elif turn <= 0.0:
            return False
        if a.angle(b, 0.0) < min_angle:
            return False
    for d in (0, 1):
        p0, p1, p2, p3 = pts[d], pts[d + 1], pts[(d + 2) % 4], pts[(d + 3) % 4]
        n1 = (p1 - p0).cross(p2 - p0)
        n2 = (p2 - p0).cross(p3 - p0)
        if n1.length_squared < 1e-24 or n2.length_squared < 1e-24:
            if allow_flat:
                continue
            return False
        if n1.angle(n2, 0.0) > max_fold:
            return False
    return True


def _mid_co(e):
    return (e.verts[0].co + e.verts[1].co) * 0.5


def _cap_coords(tri, quad, edge, m):
    """Merged cap: tri + quad joined over `edge`, split from tri tip to m."""
    lt = _loop_on(tri, edge)
    lq = _loop_on(quad, edge)
    a, b, c = lt.vert.co, lt.link_loop_next.vert.co, lt.link_loop_prev.vert.co
    y = lq.link_loop_next.link_loop_next.vert.co
    x = lq.link_loop_prev.vert.co
    return [[c, a, y, m], [m, x, b, c]]


def _middle_coords(q, e_in, e_out):
    m_in, m_out = _mid_co(e_in), _mid_co(e_out)
    l = _loop_on(q, e_in)
    A = l.vert
    B = l.link_loop_next.vert
    C = l.link_loop_next.link_loop_next.vert
    D = l.link_loop_prev.vert
    if _opposite_edge(q, e_in) is e_out:
        return [[A.co, m_in, m_out, D.co], [m_in, B.co, C.co, m_out]]
    c = (A.co + B.co + C.co + D.co) / 4.0
    if B in e_out.verts:              # exit B-C, corner B, far D
        return [[m_in, B.co, m_out, c], [m_out, C.co, D.co, c], [D.co, A.co, m_in, c]]
    return [[A.co, m_in, c, m_out], [m_in, B.co, C.co, c], [c, C.co, D.co, m_out]]


def _predict_path_quads(t1, kind, faces, edges, t2, sm, em):
    """Coordinates of every regular quad the path operation would create
    (flat-capped triangles are not included)."""
    k = len(faces)
    out = []
    for i in range(k):
        q, e_in, e_out = faces[i], edges[i], edges[i + 1]
        if i == 0 and sm:
            other = _tip(t2, edges[-1]).co if (k == 1 and em) else _mid_co(e_out)
            out += _cap_coords(t1, q, e_in, other)
        elif i == k - 1 and em:
            out += _cap_coords(t2, q, e_out, _mid_co(e_in))
        else:
            out += _middle_coords(q, e_in, e_out)
    return out


def _find_paths(t, leftover, in_region, max_cost, turn_cost, max_results=40):
    """Dijkstra over quads from triangle t. Returns list of
    (cost, kind, faces, edges, t2)."""
    import heapq
    results = []
    heap = []
    counter = 0
    for e0 in t.edges:
        lf = e0.link_faces
        if len(lf) == 1:
            results.append((0.0, 'B', None, e0, None))
            continue
        if len(lf) != 2:
            continue
        nf = lf[0] if lf[1] is t else lf[1]
        if not in_region(nf):
            continue
        if nf in leftover:
            results.append((0.0, 'T', None, e0, nf))
            continue
        if len(nf.verts) != 4:
            continue
        counter += 1
        heapq.heappush(heap, (1.0, counter, nf, e0, None))
    visited = {}
    while heap and len(results) < max_results:
        cost, _c, f, e_in, parent = heapq.heappop(heap)
        if f in visited:
            continue
        visited[f] = (e_in, parent)
        opp = _opposite_edge(f, e_in)
        for e_out in f.edges:
            if e_out is e_in:
                continue
            step = 0.0 if e_out is opp else turn_cost
            lf = e_out.link_faces
            if len(lf) == 1:
                results.append((cost + step, 'B', f, e_out, None))
                continue
            if len(lf) != 2:
                continue
            nf = lf[0] if lf[1] is f else lf[1]
            if nf is t or not in_region(nf):
                continue
            if nf in leftover:
                results.append((cost + step, 'T', f, e_out, nf))
                continue
            if len(nf.verts) != 4 or nf in visited:
                continue
            nc = cost + 1.0 + step
            if nc > max_cost:
                continue
            counter += 1
            heapq.heappush(heap, (nc, counter, nf, e_out, f))

    out = []
    for cost, kind, last, e_end, t2 in results:
        faces = []
        edges = [e_end]
        f = last
        while f is not None:
            e_in, parent = visited[f]
            faces.append(f)
            edges.append(e_in)
            f = parent
        faces.reverse()
        edges.reverse()
        out.append((cost, kind, faces, edges, t2))
    return out


def _split_mid(edge):
    _e, v = bmesh.utils.edge_split(edge, edge.verts[0], 0.5)
    return v


def _apply_path(t1, kind, faces, edges, t2, sm, em, new_faces):
    k = len(faces)
    c1 = _tip(t1, edges[0])
    c2 = _tip(t2, edges[-1]) if kind == 'T' else None

    turns = {}
    for i in range(k):
        q, e_in, e_out = faces[i], edges[i], edges[i + 1]
        if _opposite_edge(q, e_in) is e_out:
            continue
        far = next(v for v in q.verts if v not in e_in.verts and v not in e_out.verts)
        center = (q.verts[0].co + q.verts[1].co + q.verts[2].co + q.verts[3].co) / 4.0
        turns[i] = (far, center)

    mids = {}
    for j, e in enumerate(edges):
        if j == 0 and sm:
            continue
        if j == k and em:
            continue
        mids[j] = _split_mid(e)

    new_faces.append(t1)
    if t2 is not None:
        new_faces.append(t2)
    if k == 0:
        return True

    seq = list(faces)
    if sm and em and k == 1:
        f = bmesh.utils.face_join([t1, faces[0], t2])
        if f is None:
            return False
        seq[0] = f
    else:
        if sm:
            f = bmesh.utils.face_join([t1, faces[0]])
            if f is None:
                return False
            seq[0] = f
        if em:
            f = bmesh.utils.face_join([seq[-1], t2])
            if f is None:
                return False
            seq[-1] = f

    for i, f in enumerate(seq):
        a = c1 if (i == 0 and sm) else mids[i]
        b = c2 if (i == k - 1 and em) else mids[i + 1]
        new_faces.append(f)
        if i in turns:
            far, center = turns[i]
            res = bmesh.utils.face_split(f, a, far)
            if not res or res[0] is None:
                return False
            nf, nl = res
            _e, c = bmesh.utils.edge_split(nl.edge, a, 0.5)
            c.co = center
            host = f if (b in f.verts and c in f.verts) else nf
            res2 = bmesh.utils.face_split(host, c, b)
            new_faces.append(nf)
            if res2 and res2[0] is not None:
                new_faces.append(res2[0])
        else:
            res = bmesh.utils.face_split(f, a, b)
            if res and res[0] is not None:
                new_faces.append(res[0])
    return True


def _choose_caps(t, kind, faces, edges, t2, strict, min_angle, max_fold):
    """Pick end-cap modes (merge = clean, flat = triangle-shaped quad).
    Returns (sm, em, extra_cost) or None."""
    k = len(faces)
    straight_start = k >= 1 and _opposite_edge(faces[0], edges[0]) is edges[1]
    straight_end = kind == 'T' and k >= 1 and _opposite_edge(faces[-1], edges[-1]) is edges[-2]
    if strict:
        if k == 0:
            return (False, False, 0.0) if kind == 'B' else None
        if not straight_start or (kind == 'T' and not straight_end):
            return None
        options = [(True, kind == 'T')]
    else:
        options = []
        for sm in ((True, False) if straight_start else (False,)):
            for em in ((True, False) if straight_end else (False,)):
                options.append((sm, em))
        options.sort(key=lambda o: -(o[0] + o[1]))
    for sm, em in options:
        quads = _predict_path_quads(t, kind, faces, edges, t2, sm, em)
        if all(_quad_ok(q, min_angle, max_fold, allow_flat=not strict) for q in quads):
            flats = (0 if sm or (kind == 'B' and k == 0) else 1) + (0 if em or kind == 'B' else 1)
            return sm, em, 3.0 * flats
    return None


def _mirror_cand(mirror, c):
    cost, n, t, kind, faces, edges, t2, sm, em = c
    mt = mirror.face(t)
    mf = [mirror.face(f) for f in faces]
    me = [mirror.edge(e) for e in edges]
    mt2 = mirror.face(t2) if t2 is not None else None
    if mt is None or any(f is None for f in mf) or any(e is None for e in me):
        return None
    if t2 is not None and mt2 is None:
        return None
    return (cost, n, mt, kind, mf, me, mt2, sm, em)


def fix_leftover_triangles(bm, in_region, opts, path_region=None):
    """Resolve remaining triangles with strip cuts. Returns number fixed."""
    uv_layers = list(bm.loops.layers.uv) if opts["delimit_uv"] else []
    max_cost = float(opts["strip_length"])
    allow_border = opts["use_border"]
    tiers = [(True, math.radians(10.0), opts["max_face_angle"])]
    if opts.get("force_quads"):
        tiers.append((False, math.radians(0.5), math.radians(135.0)))
    fixed = 0

    for tier_i, (strict, min_angle, max_fold) in enumerate(tiers):
        limit = max_cost
        last_tier = tier_i == len(tiers) - 1
        for _round in range(40):
            bm.normal_update()
            leftover = {f for f in bm.faces if len(f.verts) == 3 and in_region(f)}
            if not leftover:
                return fixed
            cands = []
            bm.faces.index_update()
            for t in sorted(leftover, key=lambda f: f.index):
                for cost, kind, faces, edges, t2 in _find_paths(t, leftover, path_region or in_region, limit, 1.5):
                    if kind == 'B' and not allow_border:
                        continue
                    caps = _choose_caps(t, kind, faces, edges, t2, strict, min_angle, max_fold)
                    if caps is None:
                        continue
                    sm, em, extra = caps
                    if sm and not _edge_allowed(edges[0], opts, uv_layers):
                        continue
                    if em and not _edge_allowed(edges[-1], opts, uv_layers):
                        continue
                    cost += extra + (0.75 if kind == 'B' else 0.0)
                    cands.append((cost, len(cands), t, kind, faces, edges, t2, sm, em))
            if not cands:
                if last_tier and opts.get("force_quads") and limit < max_cost * 32:
                    limit *= 2          # last resort: allow longer cuts
                    continue
                break
            cands.sort(key=lambda c: (c[0], c[1]))
            used = set()
            plan = []
            mirror = _Mirror(bm) if opts.get("mirror") else None
            if mirror is not None and not mirror.ok:
                mirror = None
            for c in cands:
                t, kind, faces, t2 = c[2], c[3], c[4], c[6]
                group = [t] + faces + ([t2] if t2 is not None else [])
                if any(f in used for f in group):
                    continue
                if mirror is None:
                    used.update(group)
                    plan.append(c)
                    continue
                mc = _mirror_cand(mirror, c)
                if mc is None:
                    if mirror.face(t) is None:
                        used.update(group)
                        plan.append(c)
                    continue
                if mirror.side(t) < 0:
                    continue
                mgroup = [mc[2]] + mc[4] + ([mc[6]] if mc[6] is not None else [])
                if set(mgroup) == set(group):
                    used.update(group)
                    plan.append(c)
                elif not any(f in used or f in group for f in mgroup):
                    used.update(group)
                    used.update(mgroup)
                    plan.append(c)
                    plan.append(mc)
            if not plan:
                if last_tier and opts.get("force_quads") and limit < max_cost * 32:
                    limit *= 2
                    continue
                break
            new_faces = []
            for _cost, _n, t, kind, faces, edges, t2, sm, em in plan:
                if _apply_path(t, kind, faces, edges, t2, sm, em, new_faces):
                    fixed += 2 if kind == 'T' else 1
            if opts.get("select_new", False):
                for f in new_faces:
                    if f.is_valid:
                        f.select = True
    return fixed

# ---------------------------------------------------------------------------
# Symmetry
# ---------------------------------------------------------------------------

class _Mirror:
    """Mirror map across the local X axis."""

    def __init__(self, bm):
        from mathutils.kdtree import KDTree
        verts = list(bm.verts)
        if not verts:
            self.ok = False
            return
        lo = [min(v.co[i] for v in verts) for i in range(3)]
        hi = [max(v.co[i] for v in verts) for i in range(3)]
        size = max(hi[i] - lo[i] for i in range(3)) or 1.0
        self.eps = size * 1e-4
        kd = KDTree(len(verts))
        for i, v in enumerate(verts):
            kd.insert(v.co, i)
        kd.balance()
        self.vmap = {}
        for v in verts:
            co = v.co.copy()
            co.x = -co.x
            _c, i, d = kd.find(co)
            if i is not None and d <= self.eps:
                self.vmap[v] = verts[i]
        self.ratio = len(self.vmap) / len(verts)
        self.ok = self.ratio >= 0.9

    def side(self, face):
        x = sum(v.co.x for v in face.verts) / len(face.verts)
        if x > self.eps:
            return 1
        if x < -self.eps:
            return -1
        return 0

    def vert(self, v):
        return self.vmap.get(v)

    def edge(self, e):
        a, b = self.vmap.get(e.verts[0]), self.vmap.get(e.verts[1])
        if a is None or b is None:
            return None
        for x in a.link_edges:
            if x.other_vert(a) is b:
                return x
        return None

    def face(self, f):
        mv = [self.vmap.get(v) for v in f.verts]
        if any(v is None for v in mv):
            return None
        target = set(mv)
        for g in mv[0].link_faces:
            if len(g.verts) == len(mv) and set(g.verts) == target:
                return g
        return None


def _shared_edge(f1, f2):
    for e in f1.edges:
        if f2 in e.link_faces:
            return e
    return None


# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------

def tris_to_quads_bmesh(bm, faces, opts, use_select=False):
    """Join triangles in `faces` into quads. Returns (quads_created, remaining_tris)."""
    if opts["retriangulate"]:
        quads = [f for f in faces if len(f.verts) == 4]
        if quads:
            res = bmesh.ops.triangulate(bm, faces=quads, quad_method='BEAUTY', ngon_method='BEAUTY')
            new = set(res["faces"])
            faces = [f for f in faces if f.is_valid] + list(new)
            for f in new:
                f.select = True

    tris = list(dict.fromkeys(f for f in faces if f.is_valid and len(f.verts) == 3))
    if not tris:
        if not opts.get("fix_leftovers"):
            return 0, 0

    bm.normal_update()
    index = {f: i for i, f in enumerate(tris)}
    uv_layers = list(bm.loops.layers.uv) if opts["delimit_uv"] else []

    max_face = opts["max_face_angle"]
    max_shape = opts["max_shape_angle"]

    relax_ok = bool(opts.get("relaxed_pairs", True)) and bool(opts.get("fix_leftovers"))
    relax_face = max(max_face, math.radians(60.0))
    relax_shape = math.radians(88.0)
    relaxed = set()
    seen = set()
    pairs = []
    edges = []
    lines = opts.get("lines", 0.0)
    if lines > 0.0:
        strength = _line_strength({e for f in tris for e in f.edges})
    for f in tris:
        for e in f.edges:
            if e in seen:
                continue
            seen.add(e)
            lf = e.link_faces
            if len(lf) != 2:
                continue
            f1, f2 = lf[0], lf[1]
            if f1 not in index or f2 not in index:
                continue
            if opts["delimit_seam"] and e.seam:
                continue
            if opts["delimit_sharp"] and not e.smooth:
                continue
            if opts["delimit_material"] and f1.material_index != f2.material_index:
                continue
            if uv_layers and not _uvs_match(f1, f2, e, uv_layers):
                continue
            q = _score_pair(f1, f2, e, max_face, max_shape)
            if lines > 0.0:
                outer = [x for x in f1.edges if x is not e] + [x for x in f2.edges if x is not e]
                line_q = (sum(strength[x] for x in outer) / 4.0 - strength[e] + 1.0) * 0.5
                if q <= 0.0 and line_q >= 0.75:
                    # the triangles clearly form a quad of the existing edge lines
                    q = _score_pair(f1, f2, e, relax_face, relax_shape)
                if q > 0.0:
                    q = q * (1.0 - 0.7 * lines) + line_q * 0.7 * lines
            if q <= 0.0:
                if not relax_ok:
                    continue
                if lines > 0.0 and line_q < 0.5:
                    continue
                # imperfect but still convex quad: only used to rescue leftovers
                q = _score_pair(f1, f2, e, relax_face, relax_shape)
                if q <= 0.0:
                    continue
                q *= 0.05
                relaxed.add((index[f1], index[f2]))
                relaxed.add((index[f2], index[f1]))
            pairs.append((index[f1], index[f2], q))
            edges.append(e)

    mirror = None
    mt = side = None
    if opts.get("symmetry"):
        mirror = _Mirror(bm)
        if not mirror.ok:
            mirror = None
    if mirror is not None:
        eps = mirror.eps
        by_key = {}
        keys = []
        for n, (i, j, _q) in enumerate(pairs):
            key = frozenset(tris[i].verts) | frozenset(tris[j].verts)
            keys.append(key)
            by_key[key] = n
        partner = []
        keep = []
        for n, key in enumerate(keys):
            mk = [mirror.vert(v) for v in key]
            p = by_key.get(frozenset(mk)) if all(v is not None for v in mk) else None
            cx = sum(v.co.x for v in key) / 4.0
            if p is None:
                ok = True
            elif p == n:
                ok = True
            else:
                ok = cx > eps
            partner.append(p)
            keep.append(ok)
        mirror_of = {}
        new_pairs, new_edges = [], []
        for n, ok in enumerate(keep):
            if not ok:
                continue
            i, j, _q = pairs[n]
            p = partner[n]
            if p is not None and p != n:
                mirror_of[(i, j)] = (pairs[p][0], pairs[p][1], edges[p])
                mirror_of[(j, i)] = mirror_of[(i, j)]
            new_pairs.append(pairs[n])
            new_edges.append(edges[n])
        pairs, edges = new_pairs, new_edges
        m_left = {v for f in tris for v in f.verts if v.co.x < -eps}
    else:
        m_left = ()

    edge_of = {}
    for (i, j, _q), e in zip(pairs, edges):
        edge_of[(i, j)] = e
        edge_of[(j, i)] = e

    # vertex valence model for regular topology
    lam = opts.get("regularity", 0.0)
    ends = val0 = target = None
    if lam > 0.0:
        vidx = {}
        ends = {}
        for (i, j, _q), e in zip(pairs, edges):
            u, w = e.verts
            for v in (u, w):
                if v not in vidx:
                    vidx[v] = len(vidx)
            ends[(i, j)] = (vidx[u], vidx[w])
        val0 = [0] * len(vidx)
        target = [None] * len(vidx)
        for v, k in vidx.items():
            val0[k] = len(v.link_edges)
            # only judge vertices whose whole fan is being converted
            if v in m_left:
                continue
            if all(f in index for f in v.link_faces):
                target[k] = 3 if v.is_boundary else 4
    m = _Matcher(len(tris), pairs, ends, val0, target, lam, relaxed)
    mu = opts.get("flow", 0.0)
    if mu > 0.0:
        bm.verts.index_update()
        co = [v.co.copy() for v in bm.verts]
        quadv = {}
        for (i, j, _q), e in zip(pairs, edges):
            qv = _quad_from_pair(tris[i], tris[j], e)
            cyc = tuple(v.index for v in qv) if qv else ()
            quadv[(i, j)] = cyc
            quadv[(j, i)] = cyc
        tri_nbrs = []
        for f in tris:
            lst = []
            for e in f.edges:
                for g in e.link_faces:
                    if g is f:
                        continue
                    k = index.get(g)
                    if k is not None:
                        lst.append(('t', k))
                    elif len(g.verts) == 4:
                        # existing quads guide the flow
                        lst.append(('f', tuple(v.index for v in g.verts)))
            tri_nbrs.append(lst)
        m.setup_flow(mu, quadv, co, tri_nbrs)
        m.grow()
    else:
        m.greedy()
    if opts["augment"]:
        m.augment(opts["max_depth"])
    if opts["refine"] and mu <= 0.0:
        m.refine()
        if opts["augment"]:
            m.augment(opts["max_depth"])
    if relaxed:
        # rescue the rest with imperfect (still convex) pairs - far less
        # disruptive than cutting strips through the mesh
        m.augment(opts["max_depth"], strict_only=False)
        if opts["refine"] and mu <= 0.0:
            m.refine()
            m.augment(opts["max_depth"], strict_only=False)

    result = m.result()
    dissolve = [edge_of[(i, j)] for i, j in result]
    if mirror is not None:
        used = set()
        for i, j in result:
            used.add(i)
            used.add(j)
        extra = 0
        for i, j in list(result):
            mp = mirror_of.get((i, j))
            if mp is None:
                continue
            a, b, e = mp
            if a in used or b in used:
                continue
            used.add(a)
            used.add(b)
            dissolve.append(e)
            extra += 1
        result = list(result) + [None] * extra
    if dissolve:
        bmesh.ops.dissolve_edges(bm, edges=dissolve, use_verts=False, use_face_split=False)

    created = len(result)
    remaining = len(tris) - 2 * len(result)
    if opts.get("fix_leftovers") and remaining > 0:
        if use_select:
            in_region = lambda f: f.select
        else:
            in_region = lambda f: True
        path_region = (lambda f: True) if opts.get("cut_outside") else None
        fixed = fix_leftover_triangles(bm, in_region, dict(opts, select_new=use_select,
                                                            mirror=mirror is not None), path_region)
        remaining = sum(1 for f in bm.faces if len(f.verts) == 3 and in_region(f))
        created += fixed
    return created, remaining


# ---------------------------------------------------------------------------
# Operator
# ---------------------------------------------------------------------------

class MESH_OT_sen_quadflow(bpy.types.Operator):
    """Join triangles into quads using quality scoring and matching optimization"""
    bl_idname = "mesh.sen_quadflow"
    bl_label = "QuadFlow: Tris to Quads"
    bl_options = {'REGISTER', 'UNDO'}

    max_face_angle: FloatProperty(
        name="Max Face Angle", subtype='ANGLE',
        description="Maximum angle between the two triangle normals",
        default=math.radians(40.0), min=0.0, max=math.pi)
    max_shape_angle: FloatProperty(
        name="Max Corner Deviation", subtype='ANGLE',
        description="Maximum deviation of any quad corner from 90°",
        default=math.radians(60.0), min=0.0, max=math.pi / 2.0)
    regularity: FloatProperty(
        name="Regularity",
        description="Prefer pairings that give every vertex 4 edges (clean edge flow, fewer poles). "
                    "0 = only judge single quad shape",
        default=0.6, min=0.0, max=3.0)
    flow: FloatProperty(
        name="Edge Flow",
        description="Grow quads from clean areas and prefer pairs that continue the existing edge lines "
                    "(fixes diamond patches on triangulated quad meshes). 0 = off",
        default=1.0, min=0.0, max=5.0)
    lines: FloatProperty(
        name="Line Detection",
        description="Find the edge lines that already run through the triangles and keep them. 0 = off",
        default=1.0, min=0.0, max=1.0)
    symmetry: BoolProperty(
        name="Symmetry X",
        description="Mirror every decision across the local X axis, when the mesh is symmetric",
        default=True)
    augment: BoolProperty(
        name="Rescue Lone Triangles",
        description="Re-pair neighbouring triangles so fewer triangles are left over",
        default=True)
    max_depth: IntProperty(
        name="Search Depth",
        description="How far the rescue search may re-pair neighbours",
        default=12, min=1, max=200)
    refine: BoolProperty(
        name="Refine Quality",
        description="Swap pairings locally to improve overall quad quality",
        default=True)
    fix_leftovers: BoolProperty(
        name="Remove Leftover Triangles",
        description="Turn remaining triangles into quads by cutting short quad strips between them "
                    "(adds a few edges, like a partial loop cut)",
        default=True)
    strip_length: IntProperty(
        name="Max Strip Length",
        description="How many quads a cut may run through to connect two leftover triangles",
        default=4, min=0, max=1000)
    force_quads: BoolProperty(
        name="Force All Quads",
        description="Remove every triangle, also with long cuts and triangle-shaped quads. "
                    "Can disturb clean edge lines",
        default=False)
    use_border: BoolProperty(
        name="Use Mesh Border",
        description="A single leftover triangle may be resolved by a cut that ends at the mesh border",
        default=True)
    retriangulate: BoolProperty(
        name="Redo Existing Quads",
        description="Triangulate selected quads first, so the whole selection is re-paired optimally",
        default=False)
    relax: BoolProperty(
        name="Relax",
        description="Even out the new quads afterwards with FlowRelax. "
                    "The shape stays the same, UVs and weights move along",
        default=False)
    relax_iterations: IntProperty(
        name="Relax Iterations",
        description="How often the vertices are moved",
        default=10, min=1, max=200)
    delimit_seam: BoolProperty(name="Seams", default=False)
    delimit_sharp: BoolProperty(name="Sharp", default=False)
    delimit_material: BoolProperty(name="Materials", default=False)
    delimit_uv: BoolProperty(name="UVs", default=False)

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
        col.prop(self, "max_shape_angle")
        col.prop(self, "regularity")
        col.prop(self, "flow")
        col.prop(self, "lines")
        col.prop(self, "symmetry")
        col.separator()
        col.prop(self, "augment")
        sub = col.column()
        sub.active = self.augment
        sub.prop(self, "max_depth")
        col.prop(self, "refine")
        col.separator()
        col.prop(self, "fix_leftovers")
        sub = col.column()
        sub.active = self.fix_leftovers
        sub.prop(self, "strip_length")
        sub.prop(self, "use_border")
        sub.prop(self, "force_quads")
        col.separator()
        col.prop(self, "retriangulate")
        col.separator()
        col.prop(self, "relax")
        sub = col.column()
        sub.active = self.relax
        sub.prop(self, "relax_iterations")
        col.separator()
        col.label(text="Delimit:")
        row = col.row(align=True)
        row.prop(self, "delimit_seam", toggle=True)
        row.prop(self, "delimit_sharp", toggle=True)
        row = col.row(align=True)
        row.prop(self, "delimit_material", toggle=True)
        row.prop(self, "delimit_uv", toggle=True)

    def _opts(self):
        return {
            "max_face_angle": self.max_face_angle,
            "max_shape_angle": self.max_shape_angle,
            "regularity": self.regularity,
            "flow": self.flow,
            "lines": self.lines,
            "symmetry": self.symmetry,
            "augment": self.augment,
            "max_depth": self.max_depth,
            "refine": self.refine,
            "retriangulate": self.retriangulate,
            "fix_leftovers": self.fix_leftovers,
            "strip_length": self.strip_length,
            "use_border": self.use_border,
            "force_quads": self.force_quads,
            "delimit_seam": self.delimit_seam,
            "delimit_sharp": self.delimit_sharp,
            "delimit_material": self.delimit_material,
            "delimit_uv": self.delimit_uv,
        }

    def _relax_opts(self):
        return flowrelax.default_opts(iterations=self.relax_iterations)

    def execute(self, context):
        opts = self._opts()
        total_q = total_t = 0
        if context.mode == 'EDIT_MESH':
            objs = [o for o in context.objects_in_mode_unique_data if o.type == 'MESH']
            for ob in objs:
                me = ob.data
                bm = bmesh.from_edit_mesh(me)
                faces = [f for f in bm.faces if f.select]
                ref = flowrelax.Reference(bm) if self.relax else None
                q, t = tris_to_quads_bmesh(bm, faces, opts, use_select=True)
                if ref is not None:
                    flowrelax.relax(bm, [f for f in bm.faces if f.select], self._relax_opts(), ref)
                    ref.free()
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
                ref = flowrelax.Reference(bm) if self.relax else None
                q, t = tris_to_quads_bmesh(bm, list(bm.faces), opts)
                if ref is not None:
                    flowrelax.relax(bm, list(bm.faces), self._relax_opts(), ref)
                    ref.free()
                bm.to_mesh(ob.data)
                bm.free()
                ob.data.update()
                total_q += q
                total_t += t
        self.report({'INFO'}, f"QuadFlow: {total_q} triangle pairs resolved, {total_t} triangles left")
        return {'FINISHED'}


classes = (MESH_OT_sen_quadflow,)
