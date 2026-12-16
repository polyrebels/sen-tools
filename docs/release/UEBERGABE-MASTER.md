# Übergabe SEN Tools an den SEN Master Agent

Stand: 2026-12-16. Lokaler Platz: `Repos\sen-tools`.

## 1. Zweck und Zielgruppe

- Öffentliches Repo `polyrebels/SEN-Tools` mit **kostenlosen Blender-Add-ons** von PolyRebels.
- Zielgruppe sind Blender-Nutzer, vor allem Leute, die Modelle von Dreiecken auf saubere Quads bringen müssen, zum Beispiel VRoid- oder Scan-Modelle.
- Das Repo ist zugleich das **Blender-Extension-Repository**. Blender liest `repo/index.json` direkt von raw.githubusercontent.com. Es gibt kein GitHub Pages und keine Releases.
- In Blender erscheinen alle SEN-Add-ons in der Seitenleiste (N) im gemeinsamen Reiter **SEN Tools**.

## 2. Add-ons

| Add-on | ID | Version | Status |
|---|---|---|---|
| SEN TopoKit | `sen_topokit` | 1.4.0 | stabil, veröffentlicht |

SEN TopoKit enthält diese Module (`addons/sen_topokit/modules/`):

| Modul | Operator | Funktion |
|---|---|---|
| QuadFlow | `mesh.sen_quadflow` | Tris to Quads, besser als Blenders eigenes Werkzeug. Bewertet mögliche Paare nach Qualität und optimiert die Paarung über das ganze Mesh. Berücksichtigt Edge Flow, erkennt Kantenlinien und arbeitet symmetrisch über X. Übrige Dreiecke werden durch kurze Schnitte entfernt, auf Wunsch folgt Relax. |
| NgonFix | `mesh.sen_ngonfix` | Wandelt N-Gons in Quads. Viereckige bekommen ein Gitter, runde ein Gitter mit Ring. Alle anderen werden trianguliert und mit QuadFlow gelöst. |
| TriFix | `mesh.sen_trifix` | Löst ausgewählte einzelne Dreiecke in Quad-Meshes, nur im Edit Mode. Entweder wird ohne neue Punkte neu zerlegt, oder ein Schnitt führt zum nächsten Dreieck oder zum Rand. Im Redo-Panel wählt man die Variante. |
| FlowRelax | `mesh.sen_flowrelax` | Entspannt Quads entlang der Originaloberfläche. Kanten, Seams, UV-Grenzen und Materialgrenzen bleiben fest, UVs und Weights werden übertragen. |
| MeshInspector | `mesh.sen_inspect`, `mesh.sen_inspect_select` | Zählt Dreiecke, N-Gons, Poles, offene Ränder, Non-manifold-Kanten, lose Geometrie, Flächen ohne Fläche und gedrehte Normalen, und wählt sie aus. |

Den Ablauf der Algorithmen im Detail beschreibt das Brain: `Brain/SEN/10 Produkte/SEN Tools/Wissen.md`.

Versionsgeschichte: 1.0.0 (nur QuadFlow) → 1.1.0 (+NgonFix, MeshInspector) → 1.2.0 (+FlowRelax) → 1.3.0 (Linien, Symmetrie) → 1.4.0 (+TriFix).
Vorgänger war das einzelne Add-on SEN QuadFlow. Es wurde entfernt und durch TopoKit ersetzt.

## 3. Ordnerstruktur

```
addons/<id>/              Quellcode, ein Ordner pro Add-on, Ordnername = Extension-ID
    __init__.py           bl_info, Registrierung, Panels, Menüs, Tastenkürzel
    blender_manifest.toml Version, maintainer = "PolyRebels", Lizenz
    sen_hub.py            gemeinsamer Reiter "SEN Tools", in allen Add-ons identisch
    modules/              ein Modul pro Werkzeug, jedes mit classes = (...)
    README.md             Nutzerdoku des Add-ons, kommt nicht in die Zip
repo/                     GEBAUTE Ausgabe: <id>-<version>.zip, index.json, index.html. Wird committet.
tools/build.py            baut alle Add-ons nach repo/ und erzeugt index.json/index.html
tools/check.py            prüft, ob repo/ genau zum Quellcode passt
tools/blender_ext.py      Extension-Werkzeug aus Blender, unverändert kopiert
tests/blender/topokit/    Test- und Bench-Skripte mit dem bpy-Modul
docs/release/             Übergabe, Release-Notizen
docs/…                    Ordner nach STANDARDS §4.4
.github/workflows/        CI (build.yml)
CLAUDE.md                 Kurzregeln für Agents
```

- `repo/` nie von Hand ändern, nur mit `tools/build.py`. `build.py` löscht `repo/` und baut es neu, deshalb liegt dort immer nur die aktuelle Version jedes Add-ons.
- `sen_hub.py`: Bei einer Änderung `HUB_VERSION` erhöhen und die Datei in **allen** Add-ons ersetzen.
- Ein neues Add-on bekommt einen eigenen Ordner unter `addons/`. `build.py` findet es automatisch über `blender_manifest.toml`.

## 4. Release-Ablauf

1. Version erhöhen, an **zwei** Stellen gleich:
   - `addons/<id>/blender_manifest.toml` → `version = "X.Y.Z"`
   - `addons/<id>/__init__.py` → `bl_info["version"] = (X, Y, Z)`
2. Nutzerdoku anpassen:
   - `addons/<id>/README.md`
   - Repo-`README.md`: Tabelle (Version) und Download-Link `repo/<id>-X.Y.Z.zip`
3. Zip und Index bauen. Dafür reicht Python 3.11 oder neuer, Blender ist nicht nötig:
   ```
   python tools/build.py
   ```
   Der Befehl validiert das Manifest, baut die Zip und erzeugt `repo/index.json` und `repo/index.html`.
4. Prüfen:
   ```
   python tools/check.py
   python tests/blender/topokit/run.py
   ```
   `check.py` muss "OK" melden, `run.py` "RESULT OK". Den Test mit Blender 5.2 laufen lassen, siehe Abschnitt 5.
5. Committen und pushen:
   - `addons/`, `repo/` und `README.md` in **einem** Commit, zum Beispiel `feat(topokit): add PoleMover` oder `fix(quadflow): ...`.
   - Push direkt auf `main`, ohne Pull Request.
6. Die Action "Check build" muss grün sein.
7. Danach live prüfen: `https://raw.githubusercontent.com/polyrebels/SEN-Tools/main/repo/index.json` zeigt die neue Version. Der CDN-Cache braucht einige Minuten.
8. Nutzer bekommen das Update in Blender über **Get Extensions › Check for Updates**, oder beim Start, wenn "Check for Updates on Startup" an ist.

Tags und GitHub-Releases werden nicht verwendet. Aus dieser Arbeitsumgebung waren sie auch gesperrt.

## 5. Getestete Blender-Versionen und Tests

- `blender_version_min = "4.2.0"`. **Pflicht ist Blender 5.2.**
- Getestet mit dem bpy-Modul **5.2.6 LTS** und **5.3.1** (pip-Wheels, Linux). Eine echte Blender-Oberfläche unter Windows wurde vom Autor genutzt, nicht automatisiert.

Einrichtung, einmalig in einer eigenen venv. Das bpy-Wheel braucht die passende Python-Version, getestet wurde mit Python 3.13.

```
python -m venv .venv52
.venv52\Scripts\pip install -r tests\requirements.txt
```

Für 5.3 `pip install bpy==5.3.*` in einer zweiten venv.

Tests. `run.py` startet jedes Skript mit einem leeren, temporären Blender-Benutzerordner, damit die eigene Blender-Konfiguration unberührt bleibt.

| Befehl | Was |
|---|---|
| `python tests/blender/topokit/run.py` | Smoke-Test: installiert die gebaute Extension aus `repo/` über ein lokales Extension-Repo. Ruft jeden Operator auf Suzanne bzw. einem N-Gon auf, prüft Zeichnen der Panels und sauberes Deaktivieren. Muss mit `RESULT OK` enden. |
| `python tests/blender/topokit/run.py bench_quadflow.py` | QuadFlow gegen Blenders Tris to Quads auf vier synthetischen Meshes. Optional Varianten: `"[('a', {'lines': 0.0}), ('b', {})]"` |
| `python tests/blender/topokit/run.py run_model.py in.obj out.blend "{'relax': True}"` | QuadFlow auf einem OBJ, gibt Dreiecke, irreguläre Punkte, schlechte Quads und Symmetrie aus |
| `python tests/blender/topokit/run.py trifix_all.py in.blend out.blend` | TriFix auf alle Dreiecke von Objekt "after" |
| `python tests/blender/topokit/run.py render_compare.py in.blend after front 0 1.2 0.8 out.png` | Cycles-Render mit Wireframe, Restdreiecke rot |

Bei allen Befehlen das Python der venv verwenden.

Referenzwerte vom Übergabetag, Blender 5.2.6:

| Test | Ergebnis |
|---|---|
| bench shear_grid | QuadFlow 0 Dreiecke, 0 irregulär; Blender 112 / 50 |
| bench blade | QuadFlow 156 / 326; Blender 4176 / 2506 |
| bench suzanne_sub | QuadFlow 155 / 344; Blender 1486 / 1235 |
| bench knee | QuadFlow 10 / 19; Blender 16 / 16 |
| VRoid-Körper, 15.166 Dreiecke, `run_model.py` | 280 Dreiecke, 1025 irregulär, 120 schlechte Quads, 100 % symmetrisch |
| danach `trifix_all.py` | 14 Dreiecke, 242 schlechte Quads, 100 % symmetrisch |

Das VRoid-Testmodell gehört dem Autor und liegt **nicht** im Repo.

## 6. CI / GitHub Actions

- Einziger Workflow: `.github/workflows/build.yml`, Name **Check build**.
- Er läuft bei jedem Push auf `main` und bei jedem Pull Request.
- Er führt `python tools/check.py` mit Python 3.12 aus, ohne Blender. Geprüft wird:
  - zu jeder Manifest-Version gibt es eine Zip in `repo/`;
  - die Zip enthält genau die aktuellen Quelldateien;
  - Version und SHA-256 in `index.json` passen zur Zip.
- Er baut nichts und veröffentlicht nichts. Wer vergisst, `build.py` laufen zu lassen, bekommt einen roten Build.
- Es gibt keine Deployments, kein Pages, keine Releases. Ältere Deployments wurden auf Wunsch des Autors gelöscht.

## 7. Lizenz und Fremdcode

- Alle Add-ons: **GPL-3.0-or-later**, © 2026 PolyRebels. Der volle Text steht in `LICENSE`. Blender verlangt eine GPL-kompatible Lizenz.
- Fremdcode: `tools/blender_ext.py` stammt unverändert aus Blender, © Blender Foundation, GPL-2.0-or-later. Er wird nur zum Bauen genutzt und landet nicht in den Add-on-Zips.
- Die Add-ons haben keine weiteren Abhängigkeiten. Sie nutzen nur `bpy`, `bmesh` und `mathutils`.

## 8. Offene Arbeit, Ideen, bekannte Fehler

Es gibt **keine unfertige Arbeit und keine `wip/`-Branches**. Alles ist auf `main`.

Ideen, nach Priorität. Mit dem Autor besprochen, noch nicht begonnen:

1. **PoleMover**: Poles mit 3 oder 5+ Kanten an bessere Stellen schieben. Passt als Nächstes zu TriFix.
2. **SupportLoops**: Stützkanten an harten Kanten für Subdivision.
3. **QuadDecimate**: Reduzieren und dabei Quads erhalten.
4. **MeshInspector-Overlay**: Probleme farbig im Viewport anzeigen.
5. **CleanUp**: Doppelte Punkte, lose Geometrie und Normalen in einem Schritt bereinigen.

Bekannte Schwächen:

- **TriFix im Sammelbetrieb**: Schnitte, die um die Ecke laufen, erzeugen kleine Knoten. Bei VRoid stieg die Zahl der schlechten Quads von 120 auf 242. Abhilfe ist, Dreiecke einzeln zu lösen und die Variante zu wählen. Verbesserung wäre eine globale Planung oder höhere Kosten für Bögen.
- **QuadFlow auf stark verzerrten Meshes**: Beim bench "blade" bleiben mit den Standardwerten 156 Dreiecke. Mit Force All Quads werden es 0, dafür entstehen 350 irreguläre Punkte. Diese Abwägung ist bewusst so getroffen, siehe Abschnitt 9.
- **VRoid-Modell**: An Dichteübergängen, etwa Hüfte und Knie, bleiben einige Dreiecke, die echt einzeln sind. Der Autor findet das Ergebnis gut, mit ein paar Stellen zum Nacharbeiten.
- **Update-Prüfung**: Bei eigenen Extension-Repos ist in Blender "Check for Updates on Startup" standardmäßig **aus**. Die README sagt deshalb, man soll es einschalten.
- Ein häufiger Nutzerfehler: Index-URL und Zip-URL wurden zusammen in das URL-Feld kopiert, Folge ist HTTP 404.

## 9. Entscheidungen mit Begründung

| Entscheidung | Begründung |
|---|---|
| Zips und Index in `repo/` committen, kein Pages, keine Releases | Der Autor wollte keine Builds über GitHub und keine Deployments. Blender liest raw.githubusercontent direkt, das ist am einfachsten und braucht keine Rechte für Actions. |
| CI prüft nur, baut nicht | Gebaut wird lokal. CI stellt nur sicher, dass `repo/` zum Quellcode passt. |
| Direkt auf `main`, ohne Pull Request | Wunsch des Autors, es gibt nur einen Maintainer. |
| Ein Add-on **SEN TopoKit** statt vieler kleiner | Weniger Installationen, gemeinsame Bausteine, ein Panel. Der Dachname "SEN Tools" ist das Repo und der Reiter. |
| Gemeinsamer Reiter "SEN Tools" über `sen_hub.py` | Alle SEN-Add-ons teilen einen Sidebar-Reiter mit Tabs zum Umschalten und funktionieren trotzdem einzeln. |
| Technische IDs (`sen_topokit`, Operator-Namen) ändern sich nie | Updates und Tastenkürzel der Nutzer hängen daran. |
| Force All Quads standardmäßig aus (seit 1.3.0) | Erzwungene Schnitte haben auf dem VRoid-Modell Zickzack-Sterne erzeugt. Lieber ein paar Dreiecke stehen lassen und mit TriFix gezielt lösen. |
| Symmetrie auf Quad-Ebene, nicht auf Dreiecks-Ebene | Die Diagonalen in der Mittelspalte sind oft asymmetrisch. Auf Dreiecks-Ebene wären die Mittel-Quads verboten. |
| Line Detection | Symmetrische Körper zeigten auf beiden Seiten unterschiedliche Quads, obwohl das Mesh klare Linien hat. |
| FlowRelax projiziert auf die Originalfläche, Knicke werden an der Originalfläche gemessen | Schiefe Quads nach dem Pairing würden sonst falsche Knicke melden, und die Form darf sich nicht ändern. |
| TriFix-Neuzerlegung mit Ecken ≥ 25° und Knick ≤ 40° | Schmale Quads haben an der Taille einen Knick erzeugt. |
| Mindestens Blender 4.2, Pflicht 5.2 | 4.2 ist die erste Version mit Extensions. 5.2 ist die Version, die der Autor nutzt. |
| README nur für Nutzer, Englisch, ohne erklärende Zusätze in Klammern | Wunsch des Autors. Wissen für Maintainer steht im Brain. |
| Lizenz GPL-3.0-or-later | Blender verlangt eine GPL-kompatible Lizenz, der Autor hat sich für 3.0-or-later entschieden. |

## 10. Was über die Nutzer bekannt ist

- Das Repo wurde am **2026-12-16** angelegt und öffentlich gemacht. Alle Versionen von 1.0.0 bis 1.4.0 kamen am selben Tag.
- Die Extension-URL `https://raw.githubusercontent.com/polyrebels/SEN-Tools/main/repo/index.json` wird **nachweislich vom Autor selbst** genutzt, seit 2026-12-16. Das Update von 1.3.0 hat über diese URL funktioniert.
- Über fremde Nutzer ist **nichts bekannt**. Am Übergabetag zeigte GitHub:
  - 0 Sterne, 0 Forks, 0 Watcher;
  - Traffic-Views und Clones 0.
- Zugriffe auf raw.githubusercontent.com tauchen in der GitHub-Statistik **nicht** auf. Ob Fremde die URL schon eingetragen haben, ist also nicht messbar.
- **Umbenennen bricht die URL**: GitHub leitet raw-URLs nach einer Umbenennung nicht zuverlässig weiter. Darum nicht umbenennen. Wenn es doch sein muss, das alte Repo mit `repo/` als Weiterleitung oder Spiegel stehen lassen.

## 11. Stand am Übergabetag

- Branches auf GitHub: nur `main`.
- Tags: keine. Releases: keine.
- Letzter Commit vor der Übergabe: `10670ec` "SEN TopoKit 1.4.0: add TriFix".
- Der Übergabe-Commit selbst fügt `tests/`, `docs/` und `CLAUDE.md` hinzu. Seinen Hash nennt `git log -1 main`. Am Code der Add-ons und an `repo/` ändert er nichts.
