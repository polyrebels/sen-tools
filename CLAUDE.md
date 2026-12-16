# SEN Tools: Hinweise für Agents

Zuerst `../../Brain/SEN/10 Produkte/SEN Tools/SEN Tools.md` lesen (Brain, zentrales Wissen; Details unter `Wissen.md`).
Regeln für alle Repos: `docs/STANDARDS.md` (nur per `Brain/tools/sync_standards.py` ändern). Sammel-Repo nach STANDARDS §4.4 Ausnahme: `addons/` und `repo/`.

- Autor ist immer `PolyRebels`. Keine persönlichen Daten in Dateien oder Commits.
- Commits nach Conventional Commits, auf Englisch.
- Repo-README ist nur für Nutzer, auf Englisch, ohne erklärende Zusätze.
- Jede Änderung an `addons/` braucht danach `python tools/build.py` und `python tools/check.py`. `repo/` wird mit committet.
- Vor dem Push mit Blender 5.2 testen. Mit installiertem Blender: `python tools/blender_test.py --blender <blender.exe>` (oder Umgebungsvariable `SEN_BLENDER`; Standard-Skript `smoke_addon.py`, weitere Skripte und Argumente dahinter, leerer Benutzerordner). Alternativ mit bpy-venv (`tests/requirements.txt`): `python tests/blender/topokit/run.py`. Beide müssen mit `RESULT OK` enden.
- Repo nicht umbenennen und `repo/` nicht verschieben: Die Extension-URL hängt daran.
- Zeilenenden LF (`.gitattributes`), sonst passen die Zips nicht zu den Quellen.
