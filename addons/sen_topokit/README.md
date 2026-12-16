# SEN TopoKit

Topology tools for Blender. Sidebar › **SEN Tools** › **TopoKit**.

## QuadFlow – Tris to Quads
Converts triangles to quads – better than Blender's built-in *Tris to Quads* (Alt+J).

- **Quality scoring** – corner angles, flatness and diagonal balance; concave quads are never built.
- **Matching optimization** – lone triangles are rescued by re-pairing neighbours.
- **Edge Flow** – quads continue the existing edge lines, no diamond patches on triangulated quad meshes.
- **No leftover triangles** – remaining triangles are resolved with short strip cuts.
- Delimit by seams, sharp edges, materials and UVs.
- Edit Mode: selected faces. Object Mode: all selected meshes.

**Open:** Sidebar › SEN Tools › TopoKit › **Tris to Quads**, Right-click › **SEN Tools**, **Face › QuadFlow: Tris to Quads** or **Alt+Shift+J**

| Option | Meaning |
|---|---|
| Max Face Angle | Max angle between the two triangle normals |
| Max Corner Deviation | Max deviation of a quad corner from 90° |
| Regularity | Prefer vertices with exactly 4 edges |
| Edge Flow | Continue existing edge lines (0 = off) |
| Rescue Lone Triangles | Re-pair neighbours so fewer triangles stay |
| Remove Leftover Triangles | Resolve the rest with short strip cuts |
| Force All Quads | Also convert slivers and pole triangles |
| Redo Existing Quads | Re-triangulate selected quads first and redo them |
| Relax | Even out the new quads with FlowRelax |
| Relax Iterations | How often the vertices are moved |

## NgonFix – N-gons to Quads
Fills n-gons with clean quads.

- **Four-sided n-gons** get a regular grid.
- **Round n-gons** such as cylinder caps get a grid in the middle and a ring of quads to the border.
- Other n-gons are triangulated and solved with QuadFlow.
- Edit Mode: selected faces. Object Mode: all selected meshes.

**Open:** Sidebar › SEN Tools › TopoKit › **N-gons to Quads**, Right-click › **SEN Tools** or **Face › NgonFix: N-gons to Quads**

| Option | Meaning |
|---|---|
| Max Face Angle | Max bend inside a new quad |
| Edge Flow | Continue existing edge lines (0 = off) |
| Fix Odd N-gons | Remove the triangle that odd n-gons leave with short cuts |
| Max Cut Length | How many quads a cut may run through |

## FlowRelax – Relax Faces
Evens out uneven quads by sliding vertices along the surface. The shape stays the same.

- Borders, UV seams, material borders, sharp edges and creases stay in place.
- UVs and vertex weights move along, so textures and rigs stay in place.
- Edit Mode: selected faces. Object Mode: all selected meshes.

**Open:** Sidebar › SEN Tools › TopoKit › **Relax Faces**, Right-click › **SEN Tools** or **Face › FlowRelax: Relax Faces**

| Option | Meaning |
|---|---|
| Iterations | How often the vertices are moved |
| Strength | How far a vertex moves per iteration |
| Keep Edges Above | Vertices on edges sharper than this angle stay in place |
| Keep Seams | Vertices on edges marked as seam stay in place |
| Keep UVs and Weights | Move UVs and vertex weights with the vertices. Vertices on UV island borders stay in place |

## MeshInspector
Checks the active mesh. Sidebar › SEN Tools › TopoKit › Inspect › **Analyze**.

| Group | Checks |
|---|---|
| Faces | Triangles, N-gons |
| Edges | Poles with 3 or 5+ edges, Open Borders |
| Problems | Non-manifold Edges, Loose Geometry, Zero-area Faces, Flipped Normals |

The select button next to each row selects these elements in Edit Mode.

## Requirements
Blender 4.2 or newer.

## License
GPL-3.0-or-later © 2026 PolyRebels
