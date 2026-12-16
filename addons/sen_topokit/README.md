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

## Requirements
Blender 4.2 or newer.

## License
GPL-3.0-or-later © 2026 PolyRebels
