# SEN Tools

Free Blender add-ons by **PolyRebels**.

| Add-on | Description | Version |
|---|---|---|
| [SEN QuadFlow](addons/sen_quadflow) | Better tris to quads: quality scoring, edge flow, no leftover triangles | 1.0.0 |

## Installation

### Option A – Extension repository (recommended, automatic updates)
1. Blender 4.2+ › **Edit › Preferences › Get Extensions**
2. Top right **Repositories ▾ › + › Add Remote Repository**
3. URL: `https://raw.githubusercontent.com/polyrebels/SEN-Tools/main/repo/index.json`
4. Install the add-ons from the list. Blender notifies you about updates.

### Option B – Download the zip
1. Download: [SEN QuadFlow 1.0.0](https://github.com/polyrebels/SEN-Tools/raw/main/repo/sen_quadflow-1.0.0.zip)
   (all zips are in the [repo](repo) folder)
2. Blender › **Edit › Preferences › Add-ons › ▾ › Install from Disk…**

## Repository layout
```
addons/<addon_id>/        one folder per add-on (source)
    __init__.py
    blender_manifest.toml
    README.md
repo/                     built zips + index.json (Blender reads this directly)
tools/build.py            builds all add-ons into repo/
tools/check.py            checks that repo/ matches the sources (also run by CI)
tools/blender_ext.py      Blender's stand-alone extension tool (GPL-2.0-or-later)
```

## Adding or updating an add-on
1. New add-on: create `addons/<addon_id>/` with `__init__.py` and `blender_manifest.toml`
   (`id` = folder name, `maintainer = "PolyRebels"`).
   Update: raise `version` in its `blender_manifest.toml` (and `bl_info`).
2. Run `python tools/build.py` (Python 3.11+, no Blender needed).
3. Commit `addons/` **and** `repo/` and push to `main` – users get the update in Blender.

## License
All add-ons: GPL-3.0-or-later © 2026 PolyRebels (required for Blender add-ons).
