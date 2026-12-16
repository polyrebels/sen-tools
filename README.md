# SEN Tools

Free Blender add-ons by **PolyRebels**.

| Add-on | Description | Version |
|---|---|---|
| [SEN QuadFlow](addons/sen_quadflow) | Better tris to quads: quality scoring, edge flow, no leftover triangles | 1.0.0 |

## Installation

### Option A – Extension repository (recommended, automatic updates)
1. Blender 4.2+ › **Edit › Preferences › Get Extensions**
2. Top right **Repositories ▾ › + › Add Remote Repository**
3. URL: `https://polyrebels.github.io/SEN-Tools/index.json`
4. Install the add-ons from the list. Blender notifies you about updates.

### Option B – Download the zip
1. Download a zip from [Releases](../../releases)
2. **Edit › Preferences › Add-ons › ▾ › Install from Disk…**

## Repository layout
```
addons/<addon_id>/        one folder per add-on
    __init__.py
    blender_manifest.toml
    README.md
tools/build.py            builds all add-ons + extension listing into dist/
tools/blender_ext.py      Blender's stand-alone extension tool (GPL-2.0-or-later)
.github/workflows/        CI: builds, publishes GitHub Pages and releases
```

## Adding a new add-on
1. Create `addons/<addon_id>/` with `__init__.py` and `blender_manifest.toml`
   (`id` = folder name, `maintainer = "PolyRebels"`).
2. Test locally: `python tools/build.py`
3. Push to `main` – the extension repository updates automatically.
4. Release zip: on GitHub › **Releases › Draft a new release**, new tag `<addon_id>-v<version>`
   (e.g. `sen_quadflow-v1.0.0`) › **Publish**. The zip is attached automatically.

## License
All add-ons: GPL-3.0-or-later © 2026 PolyRebels (required for Blender add-ons).
