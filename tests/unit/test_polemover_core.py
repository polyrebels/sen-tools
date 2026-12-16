"""Tests for the bpy-free PoleMover core."""
import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "polemover_core", ROOT / "addons" / "sen_topokit" / "modules" / "polemover_core.py")
core = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(core)


def vid(n, x, y):
    return y * (n + 1) + x


def grid(n, size=1.0, cx=0.0, cy=0.0):
    """n x n quad grid: faces (counter-clockwise) and positions."""
    faces = {}
    pos = {}
    for y in range(n + 1):
        for x in range(n + 1):
            pos[vid(n, x, y)] = (cx + (x - n / 2) * size, cy + (y - n / 2) * size, 0.0)
    for y in range(n):
        for x in range(n):
            faces[len(faces)] = (vid(n, x, y), vid(n, x + 1, y), vid(n, x + 1, y + 1), vid(n, x, y + 1))
    return faces, pos


def grid_state(n, locked=()):
    faces, pos = grid(n)
    border = frozenset(vid(n, x, y) for y in range(n + 1) for x in range(n + 1)
                       if x in (0, n) or y in (0, n))
    return core.QuadState.from_faces(faces, {}, border, frozenset(frozenset(e) for e in locked)), pos


def shared_edge(state, ids):
    a, b = (set(state.faces[i]) for i in ids)
    return tuple(a & b)


def test_rotation_creates_two_pairs():
    n = 12
    s, _ = grid_state(n)
    r = s.rotate(vid(n, 6, 6), vid(n, 7, 6), True)
    assert r is not None
    s2, _removed, _added = r
    sing = s2.singular()
    assert sorted(sing.values()) == [-1, -1, 1, 1]
    for v, q in sing.items():
        if q == 1:
            nb = {w for e in s2.edges_of(v) for w in e if w != v}
            assert any(sing.get(w) == -1 for w in nb)


def test_rotation_inverse():
    n = 12
    s, _ = grid_state(n)
    s2, _removed, added = s.rotate(vid(n, 6, 6), vid(n, 7, 6), True)
    c, d = shared_edge(s2, added)
    back = s2.rotate(c, d, False)
    assert back is not None
    assert back[0].key() == s.key()


def test_rotation_respects_locked_edges():
    n = 12
    e = (vid(n, 6, 6), vid(n, 7, 6))
    s, _ = grid_state(n, locked=[e])
    assert s.rotate(*e, True) is None
    assert s.rotate(*e, False) is None


def test_region_border_edges_pinned():
    n = 12
    s, _ = grid_state(n)
    assert s.rotate(vid(n, 0, 0), vid(n, 1, 0), True) is None
    # inner region: a 4x4 block, its boundary edges have one region face
    faces, _ = grid(n)
    block = {i: f for i, f in faces.items()
             if all(4 <= v % (n + 1) <= 8 and 4 <= v // (n + 1) <= 8 for v in f)}
    all_edges = {frozenset((f[i], f[(i + 1) % 4])) for f in faces.values() for i in range(4)}
    region_edges = {frozenset((f[i], f[(i + 1) % 4])) for f in block.values() for i in range(4)}
    fixed = {}
    for e in all_edges - region_edges:
        for v in e:
            fixed[v] = fixed.get(v, 0) + 1
    sub = core.QuadState.from_faces(block, fixed, frozenset(), frozenset())
    assert sub.rotate(vid(n, 4, 4), vid(n, 5, 4), True) is None
    assert sub.valence(vid(n, 4, 4)) == 4
    assert sub.rotate(vid(n, 6, 6), vid(n, 7, 6), True) is not None


def test_valence_limits():
    n = 12
    s, _ = grid_state(n)
    a, b = vid(n, 6, 6), vid(n, 7, 6)
    s2, _r, _a = s.rotate(a, b, True)
    assert s2.valence(a) == 3
    blocked = 0
    for e in list(s2.edges_of(a)):
        c, d = tuple(e)
        for ccw in (True, False):
            if s2.rotate(c, d, ccw) is None:
                blocked += 1
    # every rotation of an edge at a would leave a with 2 edges
    assert blocked == 2 * len(s2.edges_of(a))
