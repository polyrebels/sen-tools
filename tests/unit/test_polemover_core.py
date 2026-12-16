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


# ---------------------------------------------------------------------------
# Task 2: geometry, search, plans
# ---------------------------------------------------------------------------

import time  # noqa: E402

OPTS = {"max_steps": 12, "use_border": True, "beam": 40, "max_solutions": 20}


def two_pairs(n=12):
    s, pos = grid_state(n)
    s2, _r, _a = s.rotate(vid(n, 6, 6), vid(n, 7, 6), True)
    return s2, pos


def border_pair(n=8):
    """A grid with exactly one interior 3/5 pair, made by one rotation near the border."""
    s, pos = grid_state(n)
    for e in sorted(s.edge_faces, key=sorted):
        a, b = sorted(e)
        for ccw in (True, False):
            r = s.rotate(a, b, ccw)
            if r and sorted(r[0].singular().values()) == [-1, 1]:
                return r[0], pos
    raise AssertionError("no border pair")


def timed(fn, *a, **k):
    t = time.perf_counter()
    out = fn(*a, **k)
    assert time.perf_counter() - t < 2.0
    return out


def test_quad_ok_rejects_folded():
    flat = {0: (0, 0, 0), 1: (1, 0, 0), 2: (1, 1, 0), 3: (0, 1, 0)}
    assert core.quad_ok((0, 1, 2, 3), [(0, 1, 2, 3)], flat)
    assert not core.quad_ok((0, 3, 2, 1), [(0, 1, 2, 3)], flat)  # flipped normal
    folded = {0: (0, 0, 0), 1: (1, 0, 0), 2: (1, 1, 0), 3: (1, 1, 1)}  # 90 degree fold
    assert not core.quad_ok((0, 1, 2, 3), [(0, 1, 2, 3)], folded)
    concave = {0: (0, 0, 0), 1: (2, 0, 0), 2: (0.5, 0.5, 0), 3: (0, 2, 0)}
    assert not core.quad_ok((0, 1, 2, 3), [(0, 1, 2, 3)], concave)


def test_quad_ok_accepts_straight_corner():
    # a quad with three points on a line (180 degree corner) comes from rotating in a flat grid
    straight = {0: (0, 0, 0), 1: (1, 0, 0), 2: (2, 0, 0), 3: (0, 1, 0)}
    assert core.quad_ok((0, 1, 2, 3), [(0, 1, 2, 3)], straight)


def test_cancel_two_pairs():
    s, pos = two_pairs()
    sing = list(s.singular())
    plans = timed(core.cancel_pairs, s, pos, sing, OPTS, None)
    assert plans
    assert plans[0].state.singular() == {}
    assert len(plans[0].steps) <= 2


def test_cancel_pushes_pair_to_border():
    s, pos = border_pair()
    sing = list(s.singular())
    plans = timed(core.cancel_pairs, s, pos, sing, OPTS, None)
    assert plans and plans[0].state.singular() == {}
    assert timed(core.cancel_pairs, s, pos, sing, dict(OPTS, use_border=False), None) == []


def test_move_pair_member():
    n = 12
    s, pos = two_pairs(n)
    sing = s.singular()
    pole = next(v for v, q in sing.items() if q == 1)
    px, py = pole % (n + 1), pole // (n + 1)
    target = next(vid(n, px + dx, py + dy) for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))
                  if vid(n, px + dx, py + dy) not in sing)
    plans = timed(core.move_pole, s, pos, pole, target, OPTS, None)
    assert plans
    end = plans[0].state
    assert end.charge(target) == 1
    assert end.charge(pole) == 0
    assert len(end.singular()) <= len(sing)


def test_mirror_plans_symmetric():
    n = 12
    s, pos = grid_state(n)
    mirror = {vid(n, x, y): vid(n, n - x, y) for y in range(n + 1) for x in range(n + 1)}
    s1, _r, add = s.rotate(vid(n, 2, 6), vid(n, 3, 6), True)
    c, d = shared_edge(s1, add)
    for ccw in (True, False):
        r = s1.rotate(mirror[vid(n, 2, 6)], mirror[vid(n, 3, 6)], ccw)
        if r and set(shared_edge(r[0], r[2])) == {mirror[c], mirror[d]}:
            s2 = r[0]
            break
    sing = s2.singular()
    assert {mirror[v]: q for v, q in sing.items()} == sing
    plans = timed(core.cancel_pairs, s2, pos, list(sing), OPTS, mirror)
    assert plans
    end = plans[0].state.singular()
    assert {mirror[v]: q for v, q in end.items()} == end
    assert len(end) < len(sing)
    assert len(plans[0].steps) % 2 == 0


def test_mirror_ignored_for_asymmetric_poles():
    # symmetric grid, but the poles are not mirrored: plan without the mirror
    n = 12
    s, pos = two_pairs(n)
    mirror = {vid(n, x, y): vid(n, n - x, y) for y in range(n + 1) for x in range(n + 1)}
    plans = core.cancel_pairs(s, pos, list(s.singular()), OPTS, mirror)
    assert plans and plans[0].state.singular() == {}


def test_quad_ok_accepts_nearly_straight_reflex_corner():
    # on curved surfaces a straight corner bends a few degrees inward
    bent = {0: (0, 0, 0), 1: (1, 0.03, 0), 2: (2, 0, 0), 3: (0, 1, 0)}
    assert core.quad_ok((0, 1, 2, 3), [(0, 1, 2, 3)], bent)
    reflex = {0: (0, 0, 0), 1: (1, 0.5, 0), 2: (2, 0, 0), 3: (0, 1, 0)}
    assert not core.quad_ok((0, 1, 2, 3), [(0, 1, 2, 3)], reflex)


def test_quad_ok_fold_uses_better_diagonal():
    # straight corner at 1 on a curved surface: the diagonal through it splits off a sliver
    q = {0: (0, 0, 0), 1: (1, 0.02, 0.05), 2: (2, 0, 0), 3: (0, 1, 0.05)}
    assert core.quad_ok((0, 1, 2, 3), [(0, 1, 2, 3)], q)


def single_pole(n=12):
    """Grid with one interior pole (its partner sits on the border)."""
    s, pos = grid_state(n)
    found = []
    for e in sorted(s.edge_faces, key=sorted):
        a, b = sorted(e)
        for ccw in (True, False):
            r = s.rotate(a, b, ccw)
            if r and len(r[0].singular()) == 1:
                found.append(r[0])
    return found[len(found) // 2], pos


def test_move_single_pole_near_border():
    n = 12
    s, pos = single_pole(n)
    (pole, q), = s.singular().items()
    px, py = pole % (n + 1), pole // (n + 1)
    for dx, dy in ((0, -4), (2, -2)):
        target = vid(n, px + dx, py + dy)
        plans = timed(core.move_pole, s, pos, pole, target, OPTS, None)
        assert plans, (dx, dy)
        end = plans[0].state
        assert end.charge(target) == q and end.charge(pole) == 0 and len(end.singular()) == 1


def test_rotation_rejects_diagonal_existing_outside_region():
    # the new diagonal already exists as an edge outside the region (e.g. through a hidden face)
    n = 12
    s, _ = grid_state(n)
    pv = s.preview(vid(n, 6, 6), vid(n, 7, 6), True)
    c, d = pv[3]
    faces, _pos = grid(n)
    border = frozenset(vid(n, x, y) for y in range(n + 1) for x in range(n + 1) if x in (0, n) or y in (0, n))
    s2 = core.QuadState.from_faces(faces, {}, border, frozenset(), outer=frozenset({frozenset((c, d))}))
    assert s2.preview(vid(n, 6, 6), vid(n, 7, 6), True) is None
    assert s2.rotate(vid(n, 6, 6), vid(n, 7, 6), True) is None
