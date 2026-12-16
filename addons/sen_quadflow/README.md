# SEN QuadFlow

Converts triangles to quads – better than Blender's built-in *Tris to Quads* (Alt+J).

## Features
- **Quality scoring** – corner angles, flatness and diagonal balance; concave quads are never built.
- **Matching optimization** – lone triangles are rescued by re-pairing neighbours, so far fewer triangles are left.
- **Edge Flow** – quads grow from clean areas and continue the existing edge lines (no diamond patches on triangulated quad meshes).
- **No leftover triangles** – remaining triangles are resolved with short strip cuts (like a partial loop cut).
- Delimit by seams, sharp edges, materials and UVs.
- Works in Edit Mode (selected faces) and Object Mode (all selected meshes).

## Usage
- Edit Mode: **Right-click › SEN QuadFlow**, **Face › SEN QuadFlow** or **Alt+Shift+J**
- Object Mode: **Right-click › SEN QuadFlow** or **Object › SEN QuadFlow**

Options in the redo panel (bottom left):

| Option | Meaning |
|---|---|
| Max Face Angle | Max angle between the two triangle normals |
| Max Corner Deviation | Max deviation of a quad corner from 90° |
| Regularity | Prefer vertices with exactly 4 edges |
| Edge Flow | Continue existing edge lines (0 = off) |
| Rescue Lone Triangles | Re-pair neighbours so fewer triangles stay |
| Remove Leftover Triangles | Resolve the rest with short strip cuts |
| Force All Quads | Also convert slivers / pole triangles (triangle-shaped quads) |
| Redo Existing Quads | Re-triangulate selected quads first and redo them |

## Requirements
Blender 4.2 or newer.

## License
GPL-3.0-or-later © 2026 PolyRebels
