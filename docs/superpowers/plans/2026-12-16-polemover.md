# PoleMover Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Two Edit-Mode operators in SEN QuadFlow, "Move Pole" and "Cancel Pole Pairs", that move and remove poles in quad meshes by sequences of edge rotations.

**Architecture:** A bpy-free core (`polemover_core.py`: quad state, edge rotation, charges, beam search, plans) tested with pytest, and a Blender layer (`polemover.py`: region from BMesh, apply rotations, symmetry, relax, operators, UI) tested headless via `tools/blender_test.py`.

**Tech Stack:** Python 3.11+ (core, pytest), Blender 5.2 bpy/bmesh (layer), existing modules `quadflow._Mirror`, `flowrelax.relax`, `trifix._apply_resplit` approach.

**Spec:** `docs/superpowers/specs/2026-12-16-polemover-design.md`

## Global Constraints

- Code only under `addons/sen_topokit/modules/` plus registration in `addons/sen_topokit/__init__.py`. Extension id `sen_topokit` and all existing operator ids stay.
- SPDX header in every new file: `# SPDX-FileCopyrightText: 2026 PolyRebels` / `# SPDX-License-Identifier: GPL-3.0-or-later`.
- Only `bpy`, `bmesh`, `mathutils` in the Blender layer; core uses the standard library only.
- UI labels: "Move Pole", "Cancel Pole Pairs"; messages prefixed with the label (e.g. `"Move Pole: no solution found, try more steps"`).
- Defaults: Variant 0, Max Steps 12, Use Mesh Border on, Symmetry X on, Relax on (5 iterations). Beam width 40, at most 20 solutions, region radius `max_steps + 2` rings.
- Charge: interior `4 - valence`, border `3 - valence`.
- Rotation allowed only between two quads with equal material, edge not seam and not sharp; interior valence ≥ 3, border ≥ 2; new quads: corner angles ≥ 5°, fold ≤ 60°, normal dot with old faces > 0.
- Never push `main` and never bump the version in this plan: release 0.6.0 needs the author's approval. Work on branch `feat/polemover`.
- After any change in `addons/`: `python tools/build.py`, `python tools/check.py`. LF line endings.

## Review Focus

- Pole on the mesh border or selected vertex not a pole: operator cancels with the selection message, mesh unchanged.
- Closed mesh without other poles in reach (Move Pole): "no solution" message, mesh unchanged, no partial rotations left.
- Hidden faces, triangles or n-gons next to the pole: never touched by a rotation (pinned in `test_region_skips_non_quads_and_hidden`).
- Seam/sharp/material borders crossing the path: edge never rotated (pinned in `test_rotation_respects_locked_edges`).
- UVs after rotation: no stretched UVs on rotated faces (pinned in `test_uvs_kept` in Task 3).

---

### Task 1: Core quad state and edge rotation

**Files:**
- Create: `addons/sen_topokit/modules/polemover_core.py`
- Test: `tests/unit/test_polemover_core.py` (loads the module by file path with `importlib.util`, no bpy)

**Interfaces:**
- Produces:
  - `class QuadState`: `faces: dict[int, tuple[int,int,int,int]]`, `fixed_valence: dict[int,int]` (edges outside the region), `border: frozenset[int]` (mesh-border verts), `locked: frozenset[frozenset[int]]` (edges never rotated), `pinned_edges` = region boundary edges (computed).
  - `QuadState.from_faces(faces, fixed_valence, border, locked) -> QuadState`
  - `QuadState.valence(v) -> int`, `QuadState.charge(v) -> int`, `QuadState.singular() -> dict[int,int]` (vert → charge ≠ 0, interior only), `QuadState.key() -> frozenset`
  - `QuadState.rotate(a: int, b: int, ccw: bool) -> tuple[QuadState, tuple[int,int], tuple[int,int]] | None` → new state, removed faces' ids, added faces' ids; None when not allowed by topology (not two quads, locked/pinned, valence limits).
  - `grid(n: int) -> tuple[dict, dict]` test helper in the test file: faces and positions of an n×n quad grid (vertex id = y*(n+1)+x).

- [ ] **Step 1: Write failing tests** `test_rotation_creates_two_pairs` (grid 12: rotate centre edge → `singular()` has two +1 and two −1, each +1 adjacent to a −1), `test_rotation_inverse` (rotate ccw then the new edge cw → `key()` equals start), `test_rotation_respects_locked_edges` (locked edge → `rotate` returns None), `test_region_border_edges_pinned` (edge on region boundary → None), `test_valence_limits` (rotation that would leave an interior vertex with 2 edges → None).
- [ ] **Step 2:** `python -m pytest tests/unit/test_polemover_core.py -q` → fails (module missing).
- [ ] **Step 3: Implement** `QuadState` with the hexagon rule: join the two quads at edge (a,b) into a hexagon in face orientation, a and b sit at positions i and i+3; ccw picks diagonal (i+1, i+4), cw (i+2, i+5). New quad ids from a counter.
- [ ] **Step 4:** pytest → pass.
- [ ] **Step 5: Commit** `feat(polemover): add quad state and edge rotation core`

### Task 2: Geometry check, beam search and plans

**Files:**
- Modify: `addons/sen_topokit/modules/polemover_core.py`
- Test: `tests/unit/test_polemover_core.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `quad_ok(quad, old_quads, pos) -> bool` with `pos: dict[int, tuple[float,float,float]]` (5° / 60° / normal dot > 0, plain tuples).
  - `quality(quads, pos) -> float` (mean corner deviation from 90°, 0 = perfect).
  - `Plan`: `steps: list[tuple[int,int,bool]]` (a, b, ccw; mirrored steps already included), `state: QuadState`, `cost: float`.
  - `move_pole(state, pos, pole: int, target: int, opts: dict, mirror: dict[int,int] | None) -> list[Plan]` best first.
  - `cancel_pairs(state, pos, poles: list[int], opts: dict, mirror: dict[int,int] | None) -> list[Plan]` best first.
  - `opts` keys: `max_steps`, `use_border`, `beam` (40), `max_solutions` (20).
- Costs and goals exactly as in the spec section "Bewertung und Ziel"; distance = Euclid / mean edge length of the region. With `mirror`, each action is the rotation plus its mirrored rotation; a rotation whose edge maps to itself is rejected.

- [ ] **Step 1: Write failing tests** `test_cancel_two_pairs` (grid 12, one centre rotation → `cancel_pairs` best plan has 0 singular, ≤ 2 steps), `test_cancel_pushes_pair_to_border` (grid 8, a pair one ring from the border, `use_border=True` → 0 interior singular; with `use_border=False` → no plan), `test_move_pair_member` (grid 12, two pairs; `move_pole` of the +1 vertex to a vertex 2 rings away → target has +1, source 0, singular count ≤ start), `test_mirror_plans_symmetric` (grid 12 centred on x=0 with mirrored pairs → plan steps come in mirrored pairs and final singular set is mirror-invariant), `test_quad_ok_rejects_folded` (fold 90° → False), `test_search_time` (each case above < 2 s).
- [ ] **Step 2:** pytest → fail.
- [ ] **Step 3: Implement** `quad_ok`, `quality`, beam search (frontier sorted by cost, width `beam`, depth `max_steps`, visited by `key()`, candidate edges: edges at vertices whose charge changed vs. start or at the moving pole, both directions), `move_pole`, `cancel_pairs`. Solutions sorted by step count, then `quality`.
- [ ] **Step 4:** pytest → pass.
- [ ] **Step 5: Commit** `feat(polemover): add beam search for moving and cancelling poles`

### Task 3: Blender layer and operators

**Files:**
- Create: `addons/sen_topokit/modules/polemover.py`
- Modify: `addons/sen_topokit/__init__.py` (import, `classes`, Convert panel under Fix Triangles in Edit Mode, context menu, Face menu), `addons/sen_topokit/modules/inspector.py` (button next to POLES3/POLES5 rows → `mesh.sen_polepairs`)
- Test: `tests/blender/topokit/test_polemover.py`

**Interfaces:**
- Consumes: Task 2 (`move_pole`, `cancel_pairs`, `Plan`), `quadflow._Mirror`, `flowrelax.relax`, `flowrelax.default_opts`.
- Produces:
  - `build_state(bm, centre_verts, rings) -> tuple[QuadState, dict, dict]` (state, pos, bmesh vert by id); skips hidden faces and non-quads.
  - `apply_plan(bm, plan, verts) -> list[bmesh.types.BMFace]` per step: find edge (a,b), `bmesh.utils.face_join` of its two faces, split by the new diagonal, `copy_from_face_interp`.
  - Operators `MESH_OT_sen_polemove` (`mesh.sen_polemove`, "Move Pole") and `MESH_OT_sen_polepairs` (`mesh.sen_polepairs`, "Cancel Pole Pairs"), properties `variant`, `max_steps`, `use_border`, `symmetry`, `relax`, `bl_options = {'REGISTER', 'UNDO'}`, poll Edit Mode; Move Pole: exactly 2 selected verts, active = target, other an interior pole.
  - `classes = (MESH_OT_sen_polemove, MESH_OT_sen_polepairs)`.

- [ ] **Step 1: Write failing test script** cases from the spec "Tests": grid cancel → 0 poles; pair at border → 0; subdivided cube (`create_cube` + `subdivide_edges(cuts=7, use_grid_fill=True)`) Move Pole corner 3-pole two rings inward → target 3 edges, source 4, pole count same, only quads, `inspector` FLIPPED 0; symmetric mesh → `common.symmetry` ratio 1.0 after; `test_uvs_kept` (grid with UV unwrap, after cancel no UV of a rotated face outside the bounding box of the original faces' UVs); `test_region_skips_non_quads_and_hidden` (triangle/hidden face next to pole unchanged); selection errors return `{'CANCELLED'}` and leave face count unchanged; time per case < 2 s. Ends with `RESULT OK`/`FAIL` and exit code like `smoke_addon.py`.
- [ ] **Step 2:** `python tools/blender_test.py --blender <5.2> test_polemover.py` → fails.
- [ ] **Step 3: Implement** `polemover.py` and the registration/UI changes. Mirror map from `quadflow._Mirror(bm).vmap` translated to ids, only when `.ok` and option on. Relax as in `trifix.MESH_OT_sen_trifix.execute` (changed faces + 1 ring, `iterations=5`). Messages as in the spec.
- [ ] **Step 4:** run the script in 5.2.4 and 5.3 → `RESULT OK`; `python -m pytest tests/unit -q` → pass.
- [ ] **Step 5: Commit** `feat(polemover): add Move Pole and Cancel Pole Pairs operators`

### Task 4: Smoke test, docs, build

**Files:**
- Modify: `tests/blender/topokit/smoke_addon.py` (operators exist; one Cancel Pole Pairs call on Suzanne after Tris to Quads; draw), `addons/sen_topokit/README.md` (sections "Move Pole" and "Cancel Pole Pairs" with Open line and option table from the spec), `CHANGELOG.md` (section `### [Unreleased]` under SEN QuadFlow), Brain `SEN/10 Produkte/SEN Tools/Wissen.md` (module description), `addons/sen_topokit/blender_manifest.toml` and `__init__.py` links `SEN-Tools` → `sen-tools`.

- [ ] **Step 1:** update smoke test; run in 5.2.4 → must still fail only if operators are missing (sanity), then pass.
- [ ] **Step 2:** `python tools/build.py`; `python tools/check.py` → "repo/ is up to date". Version stays 0.5.0 on the branch; the release task (0.6.0) waits for approval.
- [ ] **Step 3:** smoke test in 5.2.4 and 5.3 → `RESULT OK`.
- [ ] **Step 4: Commit** `docs(polemover): document Move Pole and Cancel Pole Pairs` (repo) and path-limited Brain commit.
