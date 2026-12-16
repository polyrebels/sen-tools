# PolyRebels – Standards für Metadaten, Benennung und Ablage

Stand: 16.12.2026 · Version 1.6
Einzige Quelle: `PolyRebels/Brain/PolyRebels/Standards/STANDARDS.md`. Die Kopien in den Repositories (`docs/STANDARDS.md`) werden nur mit `Brain/tools/sync_standards.py` geändert.
Verbindlich für alle Repositories, Agents und Dokumente von PolyRebels.

> **Für Coding Agents:** Lies diese Datei vollständig, bevor du etwas anlegst, benennst oder beschreibst. Wenn etwas hier nicht geregelt ist, **frag nach, statt zu raten**, und schlage eine Ergänzung dieser Datei vor.

---

## 1. Firma und Marke

| Feld | Wert |
|---|---|
| Firmenname | `PolyRebels` (ein Wort, großes R, in Texten immer so) |
| Kleinschreibung (Domains, Handles, IDs) | `polyrebels` |
| Domain | `polyrebels.com` |
| E-Mail Support | `support@polyrebels.com` |
| E-Mail allgemein | `hello@polyrebels.com` |
| Copyright-Inhaber | **PolyRebels**, für alle Dateien, Produkte, Medien und Dokumente |
| Copyright-Zeile | `© 2026 PolyRebels` (Jahr der Erstveröffentlichung, bei Änderungen `2026–<Jahr>`) |
| Autor / Benutzername | **`PolyRebels`**, überall wo ein Autor, Benutzer oder Ersteller verlangt wird (Git, Manifeste, Metadaten, Frontmatter, Tools) |
| Autor-E-Mail | `dev@polyrebels.com` |
| Maintainer-Angabe | `PolyRebels <support@polyrebels.com>` |
| GitHub | Benutzername `polyrebels`, Repositories unter `github.com/polyrebels/<repo>` |
| Produktfamilie | `SEN` (immer Großbuchstaben, japanisch 線 = „Linie“) |
| Claim | „Rebels against photorealism.“ |

---

## 2. Produkt-Register

Jedes Produkt hat **feste IDs**, die überall gleich verwendet werden. Neue Produkte werden nur hier eingetragen.

| Produkt | Anzeigename | Slug (Repos, URLs, Dateien) | Python-/Add-on-ID | Kürzel (Klassen, Pässe) | Status |
|---|---|---|---|---|---|
| SEN Studio | `SEN Studio` | `sen-studio` | `sen_studio` | `SEN_STUDIO` | In Entwicklung |
| SEN Line | `SEN Line` | `sen-line` | `sen_line` | `SEN_LINE` | In Entwicklung |
| SEN Persona | `SEN Persona` | `sen-persona` | `sen_persona` | `SEN_PERSONA` | Geplant |
| SEN Physics | `SEN Physics` | `sen-physics` | `sen_physics` | `SEN_PHYSICS` | Geplant |
| SEN FX | `SEN FX` | `sen-fx` | `sen_fx` | `SEN_FX` | Geplant |
| Gemeinsame Daten | – | `sen-common` | `sen_common` | `SEN` | Wird mitgeliefert (siehe 6.3) |

**Regeln:**
- Anzeigename immer mit Leerzeichen: „SEN Line“, nie „SENLine“, „Sen Line“ oder „SEN-Line“.
- Editionen: `Free`, `Pro`. Lizenzarten: `Free`, `Trial`, `Indie`, `Studio`, `Floating`, `Render-Node`, `Education`.
- Die drei Basis-Stile heißen im Code `classic_cel`, `painterly`, `cinematic` und in der UI „Classic Cel“, „Painterly“, „Cinematic“.

---

## 3. Sprache

| Bereich | Sprache |
|---|---|
| Code, Bezeichner, Kommentare | Englisch |
| Commit-Nachrichten, Branch-Namen, Pull Requests | Englisch |
| UI-Texte in Blender und auf der Website | Englisch als Quelle, übersetzbar (Deutsch, später Japanisch) |
| Nutzer-Dokumentation | Englisch und Deutsch |
| Interne Planungsdokumente | Deutsch erlaubt |
| Metadaten-Felder (Schlüssel) | Englisch |

---

## 4. Repositories

### 4.1 Namen

Alle Repositories liegen unter dem GitHub-Konto **`polyrebels`**: `https://github.com/polyrebels/<repo>`. Privat, außer `polyrebels-docs` (öffentlich) und später den Add-on-Repositories, falls deren GPL-Code veröffentlicht wird.

| Repository | Inhalt |
|---|---|
| `sen-line` | SEN Line (Blender-Add-on) |
| `sen-studio` | SEN Studio: nativer Kern und Blender-Add-on |
| `sen-persona`, `sen-physics`, `sen-fx` | Weitere Produkte |
| `polyrebels-website` | Website, Shop, Portal |
| `polyrebels-docs` | Dokumentation (`docs.polyrebels.com`), öffentlich |
| `polyrebels-brand` | Design System, Logos, Markenmaterial (optional) |

### 4.2 Pflichtdateien in jedem Repository

| Datei | Inhalt |
|---|---|
| `CLAUDE.md` | Einstieg für Agents (Vorlage in Anhang A) |
| `polyrebels.meta.json` | Maschinenlesbare Projekt-Metadaten (Anhang B) |
| `README.md` | Kurzbeschreibung, Build, Test, Links |
| `CHANGELOG.md` | Änderungen nach Abschnitt 9 |
| `LICENSE` | Lizenztext des Repositories |
| `docs/STANDARDS.md` | Kopie dieser Datei |
| `docs/decisions/` | Entscheidungsprotokolle (Abschnitt 11) |

### 4.3 Ordnerstruktur auf dem Entwicklungsrechner

```
PolyRebels/
├─ Brain/                     # Obsidian-Vault, zentrales Wissen (polyrebels/brain)
│  ├─ PolyRebels/             # firmenweit: Standards/, Entscheidungen/, Marke, Website
│  └─ SEN/                    # SEN-Produkte: 10 Produkte/, 20 Gemeinsam/, 40 Entscheidungen/, 50 Austausch/
├─ Repos/                     # nur Git-Repositories, alle auf dieser Ebene
│  ├─ sen-line/ · sen-studio/ · sen-persona/
│  └─ polyrebels-website/ · polyrebels-docs/
├─ Arbeit/<slug>/             # .blend-Arbeitsdateien, FBX, Referenzen; nicht in Git
├─ Tools/                     # Blender-Versionen, Fremdsoftware, Installer
└─ Archiv/                    # alte Kopien, abgeschlossene Versuche
```

Der Ordnername eines Repositories ist sein Slug (Abschnitt 4.1).

### 4.4 Ordnerstruktur in jedem Produkt-Repository

Alle Produkt-Repositories haben denselben Aufbau, so weit wie möglich. **Pflicht** (auch leer, dann mit `.gitkeep`) sind alle Ordner ohne Vermerk „optional“. Optional sind nur `core/`, `protocol/`, `cmake/`, `LICENSES/` (nativer Kern, SEN Studio), `assets/` sowie `dist/` und `build/` (Build-Ausgabe).

```
<slug>/
├─ CLAUDE.md · README.md · CHANGELOG.md · LICENSE · polyrebels.meta.json
├─ addon/<addon_id>/          # Python-Add-on (GPL)
│  ├─ blender_manifest.toml
│  ├─ __init__.py
│  ├─ operators/ · panels/ · properties/ · shaders/ · utils/
│  └─ sen_common/             # gemeinsames Datenmodell (siehe 6.3)
├─ core/                      # optional, nur nativer Kern (C++20, proprietär): src/ · include/sen/ · shaders/ (Slang) · tests/
├─ protocol/                  # optional, nur nativer Kern: Schnittstelle Add-on ↔ Kern
├─ cmake/ · LICENSES/         # optional, nur nativer Kern
├─ assets/                    # optional: Quell- und Baudaten für ausgelieferte Daten (Meshes, Bibliotheken)
├─ tests/
│  ├─ unit/                   # reines Python, pytest, ohne Blender
│  ├─ blender/<bereich>/      # Tests, die Blender headless startet
│  └─ reference/              # Referenzbilder (Abschnitt 13)
├─ test-scenes/               # .blend-Testszenen
├─ tools/                     # Skripte für Build, Release, Analyse, Starter
├─ dist/ · build/             # optional: Build-Ausgabe, gitignored
└─ docs/
   ├─ STANDARDS.md            # Kopie, nur per sync_standards.py; die einzige Datei direkt in docs/
   ├─ architecture/           # technische Beschreibungen (Pipeline, G-Buffer, Render-Ablauf)
   ├─ decisions/              # Entscheidungsprotokolle (Abschnitt 11)
   ├─ data-model/             # Schema der gespeicherten Daten
   ├─ manual/<version>/       # Anleitungen (de/en)
   ├─ release/                # Release-Ablauf, Shop, Handoff, Abnahmen
   ├─ roadmap/                # Roadmap, Meilensteine, Tickets, Phasenpläne
   ├─ feedback/               # Vorschläge an Autor, andere Produkte, Upstream
   ├─ research/ · benchmarks/
   └─ superpowers/
      ├─ specs/               # Designs
      └─ plans/               # Umsetzungspläne
```

Daten, die ins Extension-Zip gehören, liegen unter `addon/<addon_id>/assets/`.

Erlaubte Ordner in der Wurzel: `addon core protocol assets tests test-scenes tools dist docs build cmake LICENSES` und Punkt-Ordner. In `docs/` nur die oben genannten Unterordner und `STANDARDS.md`; keine losen Dateien. In `tests/` nur `unit/`, `blender/`, `reference/` und Dateien wie `conftest.py`.

**Nicht in der Repo-Wurzel:** `.blend`, `.fbx`, `.exe`, `.zip`, `.7z`, `.msi`, `.cmd`, `.bat` und `.json` außer `polyrebels.meta.json` und `CMakePresets.json`. Arbeitsdateien gehören nach `PolyRebels/Arbeit/<slug>/`, Fremdsoftware nach `PolyRebels/Tools/`, Starter-Skripte nach `tools/`.

**Ausnahme Sammel-Repo für freie Add-ons** (SEN Tools, GitHub `polyrebels/sen-tools`): Statt `addon/<addon_id>/` liegt jedes Add-on unter `addons/<addon_id>/`, und `repo/` enthält die gebauten Zips mit `index.json` und `index.html`, die Blender als Extension-Repository direkt von GitHub liest. Beide Ordner sind dort Pflicht; `addon/` entfällt. Alles andere aus diesem Abschnitt gilt unverändert. `repo/` nie verschieben und den Repo-Namen nicht ändern: Die Extension-URL der Nutzer hängt daran (die Umbenennung `SEN-Tools` → `sen-tools` am 2026-12-16 war nur Groß-/Kleinschreibung, beide raw-URLs funktionieren).

Prüfung: `python "Brain/tools/check_struktur.py"`.

---

## 5. Lizenz-Kennzeichnung

Jede Quelldatei beginnt mit einem SPDX-Header.

| Bereich | SPDX-Kennung |
|---|---|
| Python-Add-ons | `GPL-3.0-or-later` |
| Nativer Kern, Server, Website-Backend | `LicenseRef-PolyRebels-Proprietary` |
| Dokumentation | `CC-BY-4.0` (Vorschlag, bestätigen lassen) |

**Python:**
```python
# SPDX-FileCopyrightText: 2026 PolyRebels
# SPDX-License-Identifier: GPL-3.0-or-later
```

**C++ / Slang:**
```cpp
// SPDX-FileCopyrightText: 2026 PolyRebels
// SPDX-License-Identifier: LicenseRef-PolyRebels-Proprietary
```

**TypeScript (Website):**
```ts
// SPDX-FileCopyrightText: 2026 PolyRebels
// SPDX-License-Identifier: LicenseRef-PolyRebels-Proprietary
```

**Verboten:** Code aus dem Blender-Quellcode in proprietäre Teile kopieren.

---

## 6. Blender: Benennung und Metadaten

### 6.1 `blender_manifest.toml` (Vorlage)

```toml
schema_version = "1.0.0"

id = "sen_line"
version = "0.1.0"
name = "SEN Line"
tagline = "Real-time anime line art for Blender"
maintainer = "PolyRebels <support@polyrebels.com>"
type = "add-on"
website = "https://polyrebels.com/sen/line"
tags = ["Render", "Lighting"]

blender_version_min = "5.2.0"

license = ["SPDX:GPL-3.0-or-later"]
copyright = ["2026 PolyRebels"]
```

Feldnamen und erlaubte Tags vor dem Release mit der aktuellen Blender-Dokumentation abgleichen.

### 6.2 Bezeichner im Code

| Element | Muster | Beispiel |
|---|---|---|
| Operator `bl_idname` | `<add-on-id>.<verb_objekt>` | `sen_line.bake_lines` |
| Operator-Klasse | `<KÜRZEL>_OT_<Name>` | `SEN_LINE_OT_bake_lines` |
| Panel-Klasse | `<KÜRZEL>_PT_<Name>` | `SEN_LINE_PT_main` |
| Menü-Klasse | `<KÜRZEL>_MT_<Name>` | `SEN_STUDIO_MT_styles` |
| PropertyGroup-Klasse | `<KÜRZEL>_PG_<Name>` | `SEN_LINE_PG_object` |
| Panel-Tab in der Seitenleiste | `SEN` (für alle Produkte gleich) | – |
| Render-Engine `bl_idname` | `SEN_STUDIO` | – |
| Shader-Nodes (Custom Group) | `SEN_ShaderNode<Name>` | `SEN_ShaderNodeCel`, `SEN_ShaderNodeEye` |
| Render-Passes | `SEN_<Bereich>_<Name>` (Unterstriche, keine Punkte) | `SEN_Shadow_Cast`, `SEN_Line_Outline` |
| Asset-Kataloge | `SEN/<Produkt>/<Kategorie>` | `SEN/Studio/Materials/Skin` |
| Asset- und Preset-Namen | `SEN <Typ> <Name>` | `SEN Material Skin Warm` |

### 6.3 Daten in der .blend-Datei

Jedes Produkt speichert seine Einstellungen unter einem **eigenen Property mit Produktpräfix**:

| Datenblock | Property | Beispiel |
|---|---|---|
| Szene, Objekt, Material, Licht … | `sen_<produkt>` | `object.sen_line.width`, `material.sen_studio.ramp_steps` |
| Gemeinsame Daten (Wind, Stil, Charakter-ID) | `sen_common` | `scene.sen_common.wind.direction` |

**Regeln:**
- Gemeinsame Daten (`sen_common`) bringt **jedes Produkt als identisches Modul mit**. Das Modul registriert `sen_common` nur, wenn es noch nicht registriert ist, und hat eine Schema-Version. Änderungen an `sen_common` werden nur in Abstimmung aller Produkte gemacht und hier dokumentiert.
- Jedes Property-Set enthält ein Feld `schema_version` (Ganzzahl). Bei Änderungen am Datenmodell wird es erhöht und eine Migration geschrieben.
- Werte für Stärke, Intensität, Glow, Dichte: **immer 0 bis 1**.
- Größen (Linienstärke, Radien, Korn): **auflösungsunabhängig**, relativ zur Referenzauflösung 1080p.
- Zeit: in Frames, bezogen auf die Szenen-Framerate.

---

## 7. Code-Stil und Dateinamen

| Sprache | Dateien | Klassen/Typen | Funktionen/Variablen | Konstanten | Namespace |
|---|---|---|---|---|---|
| Python | `snake_case.py` | Blender-Muster (6.2), sonst `PascalCase` | `snake_case` | `UPPER_SNAKE` | Paket `sen_<produkt>` |
| C++ | `snake_case.cpp/.h` | `PascalCase` | `camelCase` | `kPascalCase` | `sen::` (z. B. `sen::render`, `sen::sync`) |
| Slang | `snake_case.slang` | `PascalCase` | `camelCase` | `UPPER_SNAKE` | – |
| TypeScript | `kebab-case.ts`, Komponenten `PascalCase.tsx` | `PascalCase` | `camelCase` | `UPPER_SNAKE` | – |
| Dokumente | `kebab-case.md`, Ausnahme: `README.md`, `CHANGELOG.md`, `CLAUDE.md`, `LICENSE` | – | – | – | – |
| Bilder, Videos | `<slug>-<inhalt>-<variante>.<ext>` | – | – | – | – |

Beispiel Medien: `sen-line-hero-loop.webm`, `sen-studio-classic-cel-compare.png`.

---

## 8. Versionen

| Was | Schema | Beispiel |
|---|---|---|
| Produkte | Semantic Versioning `MAJOR.MINOR.PATCH` | `1.4.2` |
| Vorabversionen | `-alpha.N`, `-beta.N`, `-rc.N` | `1.0.0-beta.2` |
| Git-Tags | `v<version>` pro Repository | `v1.4.2` |
| Protokoll Add-on ↔ Kern | Ganzzahl, bei jeder inkompatiblen Änderung +1 | `protocol_version = 3` |
| Datenmodell in .blend | Ganzzahl pro Property-Set | `schema_version = 2` |
| Stil-Dateien `.senstyle` | Feld `format_version` (Ganzzahl) | `"format_version": 1` |
| Docs | Ordner pro Minor-Version | `docs/manual/1.4/` |

**MAJOR** = neue kostenpflichtige Hauptversion bzw. inkompatible Änderung. **MINOR** = neue Funktionen. **PATCH** = Fehlerbehebungen und Kompatibilität mit neuen Blender-Versionen.

Unterstützte Blender-Versionen: aktuelle LTS (derzeit 5.2) bis neueste Version. Jede Version hält in `polyrebels.meta.json` und im Changelog fest, mit welchen Blender-Versionen sie getestet wurde.

---

## 9. Changelog

Format nach „Keep a Changelog“, neueste Version oben:

```markdown
## [1.4.2] – 2026-12-01
Blender: 5.2 LTS, 5.3 · Plattformen: Windows, Linux

### Added
- …
### Changed
- …
### Fixed
- …
### Removed
- …
```

Für die Website wird zusätzlich pro Release eine MDX-Datei mit Frontmatter angelegt (Abschnitt 10.3).

---

## 10. Metadaten für Dokumente (Frontmatter)

Alle MDX- und Markdown-Inhalte für Website und Docs beginnen mit YAML-Frontmatter. **Pflichtfelder sind mit * markiert.**

### 10.1 Docs-Seite

```yaml
---
title: "Line width"                # * Seitentitel
description: "How to control line width per object and material."  # * 1 Satz, max. 160 Zeichen
product: sen-line                  # * Slug aus dem Produkt-Register
version: "1.4"                     # * Produktversion (Minor)
lang: en                           # * en | de | ja
edition: free                      # free | pro
blender: ["5.2", "5.3"]            # getestete Blender-Versionen
section: features                  # getting-started | features | workflows | reference | faq | troubleshooting
order: 20                          # Sortierung innerhalb der Sektion
updated: 2026-11-13                # * ISO-Datum der letzten inhaltlichen Änderung
translation_of: null               # Pfad der Quellseite, wenn Übersetzung
youtube: null                      # YouTube-ID eines Tutorials
---
```

### 10.2 Blogpost

```yaml
---
title: "SEN Line 1.4: Region lines"   # *
description: "Draw lines around texture regions like dirt and patterns."  # *
date: 2026-12-01                      # * Veröffentlichung
author: PolyRebels                    # *
lang: en                              # *
products: [sen-line]                  # betroffene Produkte
tags: [release, tutorial]             # aus der Tag-Liste unten
cover: /media/blog/sen-line-1-4-cover.webp
youtube: null
featured: false
draft: false
---
```

Erlaubte Tags: `release`, `tutorial`, `workflow`, `making-of`, `announcement`, `community`, `roadmap`.

### 10.3 Changelog-Eintrag (Website)

```yaml
---
product: sen-line         # *
version: "1.4.2"          # *
date: 2026-12-01          # *
type: patch               # * major | minor | patch | prerelease
blender: ["5.2", "5.3"]   # *
platforms: [windows, linux]  # *
lts_supported: true       # gilt die LTS-Garantie für diese Version
download_tier: free       # free | pro
---
```

### 10.4 Produktseite

```yaml
---
product: sen-line                 # *
name: "SEN Line"                  # *
tagline: "Real-time anime line art for Blender."  # *
status: released                  # * planned | in-development | beta | released
editions: [free, pro]             # *
current_version: "1.4.2"
blender: ["5.2", "5.3"]
platforms: [windows, linux]
hero_video: /media/sen-line/sen-line-hero-loop.webm
lang: en                          # *
---
```

### 10.5 Galerie-Eintrag

```yaml
---
title: "Rooftop at dusk"   # *
artist: "Name"             # * Name, wie er genannt werden möchte
artist_url: null
products: [sen-studio, sen-line]  # *
style: cinematic           # classic_cel | painterly | cinematic | custom
media: /media/showcase/rooftop-at-dusk.webm  # *
permission: confirmed      # * confirmed | pending (nur confirmed wird veröffentlicht)
date: 2026-12-01           # *
---
```

---

## 11. Entscheidungsprotokolle

Jede Architektur- oder Produktentscheidung wird als Datei in `docs/decisions/` abgelegt, damit Agents und Menschen später nachvollziehen können, **was** und **warum** entschieden wurde.

Dateiname: `NNNN-kurzer-titel.md`, z. B. `0007-forward-plus-statt-deferred.md`.

```markdown
---
id: 0007
title: "Forward+ statt Deferred Rendering"
status: accepted          # proposed | accepted | superseded | rejected
date: 2026-11-13
products: [sen-studio]
supersedes: null
---

## Kontext
…
## Entscheidung
…
## Folgen
…
```

Bereits getroffene Entscheidungen stehen in `SEN_Render_Roadmap.md` und `PolyRebels_Website_Roadmap.md`. Agents übertragen sie bei Gelegenheit als einzelne Protokolle.

---

## 12. Git

### 12.0 Git-Identität

In jedem Repository bzw. global auf dem Entwicklungsrechner:

```bash
git config user.name "PolyRebels"
git config user.email "dev@polyrebels.com"
```

Remote: `git remote add origin https://github.com/polyrebels/<repo>.git`

Damit GitHub die Commits dem Konto `polyrebels` zuordnet, muss `dev@polyrebels.com` dort unter Settings → Emails hinterlegt und bestätigt sein.

Fragt ein Tool oder Agent nach einem Benutzer, Autor oder Ersteller, ist die Antwort immer `PolyRebels`. Keine persönlichen Namen in Commits, Dateien oder Metadaten.

### 12.1 Commits (Conventional Commits, Englisch)

```
<type>(<scope>): <kurze Beschreibung im Imperativ>
```

| Type | Bedeutung |
|---|---|
| `feat` | Neue Funktion |
| `fix` | Fehlerbehebung |
| `perf` | Performance |
| `refactor` | Umbau ohne Verhaltensänderung |
| `docs` | Dokumentation |
| `test` | Tests |
| `build` | Build-System, Abhängigkeiten |
| `chore` | Sonstiges |

**Scopes:** `addon`, `core`, `protocol`, `sync`, `gpu`, `gbuffer`, `lighting`, `shadow`, `material`, `transparency`, `post`, `atmosphere`, `reflection`, `aa`, `passes`, `style`, `diag`, `license`, `ui`, `web`, `portal`, `docs`.

Beispiel: `feat(shadow): add per-character shadow maps`

### 12.2 Branches

`<type>/<kurze-beschreibung>`, z. B. `feat/character-shadow-maps`, `fix/terminator-artifacts`.

### 12.3 Releases

- Tag `v<version>` auf `main`
- Changelog aktualisiert
- `polyrebels.meta.json` aktualisiert (Version, getestete Blender-Versionen)

---

## 13. Ablage von Medien und Testdaten

| Inhalt | Ort |
|---|---|
| Testszenen | `test-scenes/<bereich>-<inhalt>.blend`, z. B. `test-scenes/shadow-face-closeup.blend` |
| Referenzbilder für Tests | `tests/reference/<testname>.png` |
| Website-Medien | `polyrebels-website/public/media/<produkt-slug>/` |
| Logos und Marke | Design System „PolyRebels Design System“ |
| Messergebnisse | `docs/benchmarks/YYYY-MM-DD-<thema>.md` |

Große Binärdateien (Videos, .blend über 10 MB) nicht direkt in Git, sondern über Git LFS oder externen Speicher.

| Inhalt außerhalb der Repositories | Ort |
|---|---|
| Arbeitsdateien (.blend-Stände, FBX, Referenzen) | `PolyRebels/Arbeit/<slug>/` (nicht in Git) |
| Fremdsoftware, Installer, Blender-Versionen | `PolyRebels/Tools/` |

---

## 14. Verhaltensregeln für Agents

1. Lies diese Datei und `CLAUDE.md`, bevor du arbeitest.
2. Nutze ausschließlich die IDs, Namen und Muster aus dieser Datei.
3. Triff keine Produkt-, Preis-, Lizenz- oder Rechtsentscheidungen. Lege Optionen vor.
4. Ändere keine Dateien außerhalb deines Repositories bzw. Auftrags. Ausnahme: der Master-Agent (Rolle `~/.claude/agents/sen-master.md`) darf in allen SEN-Repositories und im Brain ändern.
5. Halte Metadaten aktuell: Frontmatter, `polyrebels.meta.json`, Changelog.
6. Neue Entscheidungen → Protokoll in `docs/decisions/`.
7. Fehlt eine Regel, schlage eine Ergänzung dieser Datei vor, statt eine eigene Konvention einzuführen.
8. Lies zu Beginn `PolyRebels/Brain/SEN/10 Produkte/<Produkt>/<Produkt>.md` und folge nur den nötigen Links, statt den Code neu zu lesen. Schreibe am Ende einen Log-Eintrag und aktualisiere die berührten Brain-Seiten (Regeln: `Brain/CLAUDE.md`).
9. Wünsche an andere Produkte und Vorschläge an den Autor kommen als Notiz nach `Brain/SEN/50 Austausch/`.

---

## Anhang A – Vorlage `CLAUDE.md`

```markdown
# <Anzeigename> – Hinweise für Agents

Produkt: <Anzeigename> (`<slug>`) von PolyRebels.
Verbindliche Standards: `docs/STANDARDS.md` – zuerst lesen.
Projekt-Metadaten: `polyrebels.meta.json`.
Wissen: zuerst `../../Brain/SEN/10 Produkte/<Anzeigename>/<Anzeigename>.md` lesen, nur nötigen Links folgen.
Am Ende jeder Session: Log-Eintrag und berührte Seiten im Brain aktualisieren (Regeln: `../../Brain/CLAUDE.md`).

## Wichtige Dokumente
- Architektur: `docs/architecture/` · Roadmap und Meilensteine: `docs/roadmap/`
- Entscheidungen: `docs/decisions/`

## Build und Test
- Build: `<befehl>`
- Tests: `<befehl>`
- Testszenen: `test-scenes/`

## Regeln für dieses Repository
- <projektspezifische Regeln>
- Ein anderer Agent arbeitet parallel an <anderes Projekt>. Keine Dateien außerhalb dieses Repositories ändern.
```

## Anhang B – Vorlage `polyrebels.meta.json`

```json
{
  "meta_version": 1,
  "company": "PolyRebels",
  "product": {
    "slug": "sen-line",
    "name": "SEN Line",
    "addon_id": "sen_line",
    "prefix": "SEN_LINE",
    "family": "SEN"
  },
  "version": "0.1.0",
  "status": "in-development",
  "editions": ["free", "pro"],
  "license": {
    "addon": "GPL-3.0-or-later",
    "core": null
  },
  "compatibility": {
    "blender_min": "5.2.0",
    "blender_tested": ["5.2", "5.3"],
    "platforms": ["windows", "linux"]
  },
  "data_model": {
    "property": "sen_line",
    "schema_version": 1,
    "uses_sen_common": true
  },
  "protocol_version": null,
  "links": {
    "repository": "https://github.com/polyrebels/sen-line",
    "website": "https://polyrebels.com/sen/line",
    "docs": "https://docs.polyrebels.com/sen-line",
    "support": "support@polyrebels.com"
  },
  "maintainer": "PolyRebels <support@polyrebels.com>",
  "author": "PolyRebels",
  "copyright": "© 2026 PolyRebels"
}
```

Für SEN Studio zusätzlich: `"license": {"addon": "GPL-3.0-or-later", "core": "LicenseRef-PolyRebels-Proprietary"}` und `"protocol_version": 1`.
