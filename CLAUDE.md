# SEN Tools: Hinweise für Agents

Vor jeder Arbeit lesen: `docs/release/UEBERGABE-MASTER.md`. Das allgemeine Wissen über die Add-ons steht in `docs/brain/SEN-Tools.md`.

- Autor ist immer `PolyRebels`. Keine persönlichen Daten in Dateien oder Commits.
- Commits nach Conventional Commits, auf Englisch.
- Repo-README ist nur für Nutzer, auf Englisch, ohne erklärende Zusätze.
- Jede Änderung an `addons/` braucht danach `python tools/build.py` und `python tools/check.py`. `repo/` wird mit committet.
- Vor dem Push mit Blender 5.2 testen: `python tests/run.py`.
- Repo nicht umbenennen: Die Extension-URL hängt am Namen.
