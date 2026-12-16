# SEN Tools – Wissen für Agents

## Allgemein
- Marke/Autor: **PolyRebels**. Alle Add-ons: GPL-3.0-or-later, © 2026 PolyRebels.
- Repository: https://github.com/polyrebels/SEN-Tools (öffentlich, Branch `main`, direkt pushen, keine Pull Requests).
- Unterstützte Blender-Versionen: ab 4.2 (`blender_version_min = "4.2.0"`), muss unter **5.2** laufen. Getestet mit 5.2.6 und 5.3.1.
- Texte (README usw.) ohne erklärende Zusätze in Klammern und ohne Begründungen. README nur für Nutzer: Add-on-Tabelle, Installation, Lizenz.

## Aufbau des Repos
```
addons/<addon_id>/        Quellcode, ein Ordner pro Add-on
    __init__.py           mit bl_info ("author": "PolyRebels")
    sen_hub.py            gemeinsamer Reiter "SEN Tools", in jedem Add-on identisch (nie einzeln ändern)
    blender_manifest.toml id = Ordnername, maintainer = "PolyRebels", website = Repo-URL
    README.md             Beschreibung und Optionen (nicht in der ZIP)
repo/                     gebaute ZIPs + index.json + index.html (wird committet)
tools/build.py            baut alle Add-ons nach repo/
tools/check.py            prüft, ob repo/ zum Quellcode passt (läuft als GitHub Action "Check build")
tools/blender_ext.py      Extension-Tool aus Blender (GPL-2.0-or-later)
```
- Kein GitHub Pages, keine Releases. Blender lädt direkt aus `repo/`.
- Extension-URL für Nutzer: `https://raw.githubusercontent.com/polyrebels/SEN-Tools/main/repo/index.json`
- Direkter Download: `https://github.com/polyrebels/SEN-Tools/raw/main/repo/<id>-<version>.zip`

## Gemeinsamer Reiter "SEN Tools"
- Alle SEN-Add-ons erscheinen in der Seitenleiste (N) im Reiter **SEN Tools**. Oben gibt es eine Tab-Leiste zum Wechseln zwischen den Add-ons.
- Im Rechtsklick-Menü gibt es ein gemeinsames Untermenü **SEN Tools**.
- Umgesetzt mit `sen_hub.py`, das jedes Add-on als identische Kopie mitbringt. Bei Änderungen `HUB_VERSION` erhöhen und die Datei in allen Add-ons ersetzen.
- Einbindung: `sen_hub.register_tool(id, label, icon=..., order=..., menu=draw_fn)` in `register()`, `sen_hub.unregister_tool(id)` in `unregister()`. Panels mit `bl_category = sen_hub.CATEGORY` und `poll` über `sen_hub.is_active(context, id)`.
- Benennung: Add-on-Name mit Präfix "SEN" (z. B. SEN TopoKit), technische ID `sen_<name>` darf sich nie ändern.

## Add-on anlegen oder aktualisieren
1. Neu: `addons/<addon_id>/` mit `__init__.py` und `blender_manifest.toml` anlegen.
   `sen_hub.py` aus einem bestehenden Add-on kopieren.
   Update: `version` in `blender_manifest.toml` und `bl_info` erhöhen.
2. `python tools/build.py` ausführen (Python 3.11+, kein Blender nötig).
3. `addons/` und `repo/` committen, auf `main` pushen.
4. Add-on-Tabelle und Download-Link in der Repo-README anpassen.
5. Vorher mit Blender 5.2 testen (z. B. `pip install bpy==5.2.*`).

## Add-ons
### SEN TopoKit (`sen_topokit`) – Version 1.4.0
- Topologie-Werkzeuge. Seitenleiste › SEN Tools › TopoKit. Ersetzt das frühere einzelne Add-on SEN QuadFlow (entfernt).
- Aufbau: `__init__.py` (Registrierung, Panels, Menüs, Tastenkürzel), `modules/` (ein Modul pro Werkzeug, jedes mit `classes = (...)`), `sen_hub.py`.
- Panels im Reiter: Convert (Tris to Quads, N-gons to Quads, Fix Triangles nur im Edit Mode, Relax Faces) und Inspect (MeshInspector, mit TriFix-Knopf neben Triangles).
- Geplante Module: SupportLoops, PoleMover, QuadDecimate, CleanUp. Gemeinsame Bausteine kommen später nach `core/`.

#### Modul QuadFlow (`modules/quadflow.py`)
- Besseres Tris to Quads: Qualitätsbewertung, Matching-Optimierung, Edge Flow, entfernt übrige Dreiecke durch kurze Schnitte.
- Operator `mesh.sen_quadflow` ("QuadFlow: Tris to Quads"). Zu finden in der Seitenleiste › Convert › Tris to Quads, im Rechtsklick-Menü › SEN Tools, unter Face › QuadFlow und mit Alt+Shift+J.
- Optionen: Max Face Angle, Max Corner Deviation, Regularity (0.6), Edge Flow (1.0), Line Detection (1.0), Symmetry X (an), Rescue Lone Triangles, Search Depth, Refine Quality (nur aktiv bei Edge Flow 0), Remove Leftover Triangles, Max Strip Length (4), Use Mesh Border, Force All Quads (aus), Redo Existing Quads, Relax (aus), Relax Iterations (10), Delimit Seams/Sharp/Materials/UVs.

- Line Detection: Eine Kante gehört zu einer Linie, wenn sie an beiden Enden fast gerade (unter 35°) in eine Nachbarkante weiterläuft und diese gegenseitig zurück. Paare, deren vier Außenkanten Linien sind und deren aufgelöste Kante keine ist, werden bevorzugt und dürfen schiefer sein. Schiefe Rettungspaare sind nur erlaubt, wenn die Linien sie stützen.
- Symmetry X: Spiegelung über die lokale X-Achse, wenn mindestens 90 % der Punkte einen Spiegelpartner haben. Gespiegelt wird auf Quad-Ebene (gleiche Quad-Ecken), nicht auf Dreiecks-Ebene, weil Diagonalen in der Mitte oft nicht symmetrisch sind. Schnitte werden ebenfalls gespiegelt.
- Seit 1.3.0 ist Force All Quads standardmäßig aus: Erzwungene Schnitte zerstören bei Meshes mit echten Einzeldreiecken (z. B. VRoid an Dichteübergängen) die Linien. Übrige Dreiecke bleiben dort stehen.
- Ergebnis VRoid-Frauenkörper (15.166 Dreiecke): 7.445 Quads, 280 Dreiecke an Übergängen, 100 % symmetrisch.

#### Modul NgonFix (`modules/ngonfix.py`)
- Wandelt N-Gons in Quads. Operator `mesh.sen_ngonfix` ("NgonFix: N-gons to Quads"). Zu finden in der Seitenleiste › Convert › N-gons to Quads, im Rechtsklick-Menü › SEN Tools und unter Face.
- Füllmuster: N-Gons mit vier Ecken bekommen ein Gitter. Runde N-Gons bekommen ein Gitter in der Mitte und einen Ring aus Quads zum Rand, ausgerichtet an der Hauptrichtung der Randkanten. Alles andere wird trianguliert und mit QuadFlow gelöst.
- Optionen: Max Face Angle, Edge Flow (1.0), Fix Odd N-gons, Max Cut Length (16).
- Nutzt `quadflow.tris_to_quads_bmesh` mit `cut_outside`, damit Schnitte bei ungeraden N-Gons auch durch umliegende Quads laufen dürfen.

#### Modul MeshInspector (`modules/inspector.py`)
- Prüft das aktive Mesh. Operator `mesh.sen_inspect` (Analyze) und `mesh.sen_inspect_select(kind)` (wählt die Elemente im Edit Mode aus).
- Prüfungen: Triangles, N-gons, Poles mit 3 und mit 5+ Kanten, Open Borders, Non-manifold Edges (mehr als 2 Flächen), Loose Geometry, Zero-area Faces, Flipped Normals.
- Ergebnisse werden pro Objekt zwischengespeichert. Ändert sich das Mesh, erscheint der Hinweis "Mesh changed, analyze again".
- Noch offen: farbige Anzeige im Viewport.

#### Modul FlowRelax (`modules/flowrelax.py`)
- Entspannt Quads entlang der Oberfläche, die Form bleibt gleich: Jeder Punkt wird nach jedem Schritt auf die Originaloberfläche zurückgesetzt (BVH). Operator `mesh.sen_flowrelax` ("FlowRelax: Relax Faces"). Zu finden in der Seitenleiste › Convert › Relax Faces, im Rechtsklick-Menü › SEN Tools und unter Face.
- Fest bleiben: Ränder, Materialgrenzen, als Seam oder Sharp markierte Kanten, Kanten über dem Winkel "Keep Edges Above" (40°, gemessen an der Originalfläche) und mit "Keep UVs and Weights" die Ränder von UV-Inseln.
- UVs und Vertex Weights werden an der neuen Position aus der Originalfläche übernommen.
- QuadFlow hat die Option "Relax": Die Originalfläche wird vor der Umwandlung gemerkt und danach entspannt.
- Symmetry X (an): Bei symmetrischen Meshes werden gespiegelte Punkte nach jedem Schritt exakt gespiegelt gesetzt.
- Testmodell: VRoid-Frauenkörper (SEN_Base_Skin_female). Hüfte, Innenseite der Oberschenkel und Knie sind dort unregelmäßige Dreiecksnetze; Pairing allein ergibt Rauten, mit Relax werden die Quads gleichmäßig.

#### Modul TriFix (`modules/trifix.py`)
- Löst einzelne Dreiecke in einem Quad-Mesh. Operator `mesh.sen_trifix` ("TriFix: Fix Triangles"), nur Edit Mode, wirkt auf die ausgewählten Dreiecke. Die aktive Fläche wird zuerst bearbeitet.
- Lösungstypen: (1) Re-Split: zwei Dreiecke und bis zu 3 Quads dazwischen (um eine gemeinsame Ecke oder in einer Reihe) werden zu einem Polygon zusammengefasst und ohne neue Punkte in Quads zerlegt; alle Zerlegungen werden durchprobiert (Ecken mindestens 25°, Knick höchstens 40°). (2) Schnitt wie in QuadFlow zu einem anderen Dreieck oder zum Rand (Bögen kosten 3).
- Option "Variant" wählt im Redo-Panel zwischen allen Lösungen, sortiert nach Bewertung (Länge, flache Enden, Abweichung von 90°). Symmetry X wendet die gespiegelte Lösung mit an; kollidieren beide Seiten, wird die Lösung verworfen. Danach Relax mit 5 Durchgängen um die neuen Flächen.
- Ergebnis VRoid-Frauenkörper: alle 280 Restdreiecke ausgewählt, 266 gelöst, symmetrisch, keine gedrehten Normalen.
