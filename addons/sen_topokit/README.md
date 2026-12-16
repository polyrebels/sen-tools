# SEN QuadFlow

Topology tools for Blender. Sidebar › **SEN Tools** › **QuadFlow**.

## Tris to Quads
Converts triangles to quads – better than Blender's built-in *Tris to Quads* (Alt+J).

- **Quality scoring** – corner angles, flatness and diagonal balance; concave quads are never built.
- **Matching optimization** – lone triangles are rescued by re-pairing neighbours.
- **Edge Flow** – quads continue the existing edge lines, no diamond patches on triangulated quad meshes.
- **Line Detection** – finds the edge lines that already run through the triangles and keeps them.
- **Symmetry** – on symmetric meshes both sides get the same quads.
- **Leftover triangles** – resolved with short strip cuts where clean quads are possible. With *Force All Quads* no triangle is left.
- Delimit by seams, sharp edges, materials and UVs.
- Edit Mode: selected faces. Object Mode: all selected meshes.

**Open:** Sidebar › SEN Tools › QuadFlow › **Tris to Quads**, Right-click › **SEN Tools**, **Face › Tris to Quads** or **Alt+Shift+J**

| Option | Meaning |
|---|---|
| Max Face Angle | Max angle between the two triangle normals |
| Max Corner Deviation | Max deviation of a quad corner from 90° |
| Regularity | Prefer vertices with exactly 4 edges |
| Edge Flow | Continue existing edge lines (0 = off) |
| Line Detection | Keep the edge lines that run through the triangles (0 = off) |
| Symmetry X | Mirror every decision across the local X axis on symmetric meshes |
| Rescue Lone Triangles | Re-pair neighbours so fewer triangles stay |
| Remove Leftover Triangles | Resolve the rest with short strip cuts |
| Max Strip Length | How many quads a cut may run through |
| Force All Quads | Remove every triangle, also with long cuts and triangle-shaped quads |
| Redo Existing Quads | Re-triangulate selected quads first and redo them |
| Relax | Even out the new quads with Relax Faces |
| Relax Iterations | How often the vertices are moved |

## N-gons to Quads
Fills n-gons with clean quads.

- **Four-sided n-gons** get a regular grid.
- **Round n-gons** such as cylinder caps get a grid in the middle and a ring of quads to the border.
- Other n-gons are triangulated and solved with Tris to Quads.
- Edit Mode: selected faces. Object Mode: all selected meshes.

**Open:** Sidebar › SEN Tools › QuadFlow › **N-gons to Quads**, Right-click › **SEN Tools** or **Face › N-gons to Quads**

| Option | Meaning |
|---|---|
| Max Face Angle | Max bend inside a new quad |
| Edge Flow | Continue existing edge lines (0 = off) |
| Fix Odd N-gons | Remove the triangle that odd n-gons leave with short cuts |
| Max Cut Length | How many quads a cut may run through |

## Fix Triangles
Resolves single triangles in a quad mesh, the way you would by hand. Select one or more triangles in Edit Mode.

- Two triangles close to each other are merged with the quads between them into new quads, without new vertices, where possible.
- Otherwise a short cut through the quads connects them, or runs to the mesh border.
- **Variant** in the operator panel switches between all solutions found, sorted from best to worst.
- On symmetric meshes the mirrored side is fixed the same way.

**Open:** Sidebar › SEN Tools › QuadFlow › **Fix Triangles**, Right-click › **SEN Tools**, **Face › Fix Triangles** or in Inspect next to *Triangles*

| Option | Meaning |
|---|---|
| Variant | Which solution to use, 0 = best |
| Max Cut Length | How many quads a cut may run through |
| Use Mesh Border | A cut may end at the mesh border |
| Symmetry X | Do the same on the mirrored side |
| Relax | Even out the new quads afterwards |

## Move Pole
Moves a pole (a vertex with 3 or 5+ edges) to another vertex. The mesh stays all quads, no new vertices.
Select the pole, then Shift-select the target vertex in Edit Mode.

- A single pole cannot move on its own: one edge loop between the pole and the mesh border or the next pole changes with it.
- **Variant** in the operator panel switches between the solutions found.
- On closed meshes the target needs another pole within reach. Otherwise raise *Max Steps*.

**Open:** Sidebar › SEN Tools › QuadFlow › **Move Pole**, Right-click › **SEN Tools** or **Face › Move Pole**

| Option | Meaning |
|---|---|
| Variant | Which solution to use, 0 = best |
| Max Steps | How many edges may be rotated |
| Use Mesh Border | Pole pairs may leave the mesh over its border |
| Symmetry X | Do the same on the mirrored side |
| Relax | Even out the changed quads afterwards |

## Cancel Pole Pairs
Removes the selected poles. A pole with 3 edges and a pole with 5 edges cancel each other, or leave over the mesh border.

**Open:** Sidebar › SEN Tools › QuadFlow › **Cancel Pole Pairs**, Right-click › **SEN Tools**, **Face › Cancel Pole Pairs** or in Inspect next to *Poles*

Options as in Move Pole.

## Relax Faces
Evens out uneven quads by sliding vertices along the surface. The shape stays the same.

- Borders, UV seams, material borders, sharp edges and creases stay in place.
- UVs and vertex weights move along, so textures and rigs stay in place.
- Edit Mode: selected faces. Object Mode: all selected meshes.

**Open:** Sidebar › SEN Tools › QuadFlow › **Relax Faces**, Right-click › **SEN Tools** or **Face › Relax Faces**

| Option | Meaning |
|---|---|
| Iterations | How often the vertices are moved |
| Strength | How far a vertex moves per iteration |
| Keep Edges Above | Vertices on edges sharper than this angle stay in place |
| Keep Seams | Vertices on edges marked as seam stay in place |
| Symmetry X | Keep the result mirror-symmetric on symmetric meshes |
| Keep UVs and Weights | Move UVs and vertex weights with the vertices. Vertices on UV island borders stay in place |

## Inspect
Checks the active mesh. Sidebar › SEN Tools › QuadFlow › Inspect › **Analyze**.

| Group | Checks |
|---|---|
| Faces | Triangles, N-gons |
| Edges | Poles with 3 or 5+ edges, Open Borders |
| Problems | Non-manifold Edges, Loose Geometry, Zero-area Faces, Flipped Normals |

The select button next to each row selects these elements in Edit Mode. Next to *Triangles* a button runs Fix Triangles on the selected triangles, next to *Poles* a button runs Cancel Pole Pairs.

## Requirements
Blender 4.2 or newer.

## License
GPL-3.0-or-later © 2026 PolyRebels
