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
