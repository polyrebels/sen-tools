# PoleMover – Design

Stand: 2026-12-16. Freigabe der Entwicklung und dieses Entwurfs: Autor (PolyRebels) in der Sitzung SEN Tools.
Gehört zu SEN QuadFlow (`addons/sen_topokit`), Teil des Umfangs für 1.0.0. Release (0.6.0) braucht eine eigene Freigabe.

## Zweck

Nach Tris to Quads und Fix Triangles bleiben in Quad-Meshes viele Poles (VRoid-Körper: 1025 irreguläre Punkte). PoleMover setzt einzelne Poles an eine bessere Stelle und löst Paare aus 3er- und 5er-Poles auf, die sich gegenseitig aufheben. Das Netz bleibt dabei ganz aus Quads, die Form bleibt gleich.

## Ziele, Nicht-Ziele, Anti-Ziele

- Ziele: zwei Werkzeuge „Move Pole“ und „Cancel Pole Pairs“ im Edit Mode; nur Quads; keine neuen Punkte; Varianten im Redo-Panel; Symmetry X; Relax danach.
- Nicht-Ziele: automatische Optimierung aller Poles im ganzen Mesh; Poles auf Dreiecken oder N-Gons; neue Punkte oder Schnitte (dafür gibt es Fix Triangles).
- Anti-Ziele: geänderte Form; gedrehte Normalen; neue Dreiecke; Kanten über Seams, Sharp-Kanten oder Materialgrenzen werden umgelegt; Laufzeit über einige Sekunden bei einem einzelnen Pole.

## Grundlage (Experiment 2026-12-16, Blender 5.2.4)

- Werkzeug ist die **Kantendrehung** (`bmesh.ops.rotate_edges` bzw. zwei Quads zu einem Sechseck verbinden und anders teilen). Sie senkt die Kantenzahl der beiden alten Endpunkte um 1 und hebt die der zwei neuen Endpunkte um 1.
- Ein **einzelner Pole** lässt sich nicht lokal verschieben: Auf einem unterteilten Würfel ergab keine Folge von bis zu 3 Drehungen um einen 3er-Pole einen verschobenen Pole ohne weitere Poles.
- Ein **3er/5er-Paar** (benachbart) wandert mit einer Drehung um einen Schritt, ohne Nebenwirkung. Zwei entgegengesetzte Paare heben sich auf. Am Mesh-Rand verschwindet ein Paar.
- Folge (vom Autor bestätigt): „Move Pole“ setzt den Pole auf das Ziel; das dabei entstehende Paar wird bis zum Mesh-Rand oder bis zu einem anderen Pole geschoben. Ein Kantenzug von dort bis zum Pole verläuft danach anders.

## Ansätze

1. **Suche über Kantendrehungen (gewählt).** Eine Strahlsuche (beam search) über Folgen von Drehungen in einer Region um die beteiligten Poles. Bewertung nach Ladung und Abstand. Ein Kern für beide Werkzeuge, findet auch Wege, die man nicht vorher kennt, liefert natürliche Varianten.
2. Feste Regeln für Paar-Schritte (Schrittmuster je Richtung). Schneller, aber jede Sonderlage (Rand, 6er-Pole, schiefe Netze) braucht eigene Regeln.
3. Region neu füllen (Muster-Quadrangulierung eines Patches mit Singularität am Ziel). Am flexibelsten, aber viel Code und neue Punkte; passt nicht zu „keine neuen Punkte“.

## Bedienung

### Move Pole (`mesh.sen_polemove`, Label „Move Pole“)
- Edit Mode. Den Pole auswählen, dann mit Shift den Zielpunkt; der aktive Punkt ist das Ziel. Genau zwei Punkte, einer davon ein Pole (innen, Kantenzahl ≠ 4).
- Ergebnis: Ziel ist Pole mit der Kantenzahl des alten Poles, der alte Punkt hat 4 Kanten. Die Zahl der inneren Poles steigt nicht. Andere Poles dürfen dabei das Paar aufnehmen und sich verschieben, Randpunkte dürfen sich ändern.
- Fehler: „Move Pole: select a pole, then the target vertex“, „Move Pole: no solution found, try more steps“.

### Cancel Pole Pairs (`mesh.sen_polepairs`, Label „Cancel Pole Pairs“)
- Edit Mode. Wirkt auf die ausgewählten Poles; Gegenstücke (entgegengesetzte Ladung) in Reichweite dürfen mitgenommen werden, auch wenn sie nicht ausgewählt sind.
- Ergebnis: weniger innere Poles; Paare, die keinen Partner finden, werden zum Rand geschoben, wenn er in Reichweite ist.
- Meldung: „Cancel Pole Pairs: N poles removed, M left in the mesh“.

### Optionen (Redo-Panel, beide)
| Option | Standard | Bedeutung |
|---|---|---|
| Variant | 0 | welche Lösung, sortiert nach Bewertung |
| Max Steps | 12 | höchstens so viele Kantendrehungen (je Seite) |
| Use Mesh Border | an | Paare dürfen am Rand verschwinden |
| Symmetry X | an | gespiegelte Seite gleich behandeln |
| Relax | an | danach Relax Faces, 5 Durchgänge, auf den geänderten Flächen und ihren Nachbarn |

### Ort in Blender
- Seitenleiste › SEN Tools › QuadFlow › Convert, nur im Edit Mode, unter Fix Triangles: „Move Pole“, „Cancel Pole Pairs“.
- Rechtsklick › SEN Tools und Face-Menü (Edit Mode).
- Inspect: Knopf neben „Poles (3 edges)“ und „Poles (5+ edges)“ startet Cancel Pole Pairs auf den ausgewählten Poles (wie der Fix-Triangles-Knopf neben Triangles).

## Technik

Neues Modul `addons/sen_topokit/modules/polemover.py` mit `classes = (...)`, registriert in `__init__.py` wie die anderen Module. Nutzt `quadflow._Mirror`, `flowrelax.relax`, die Knick- und Winkelgrenzen aus `trifix` (`_MIN_ANGLE`, `_MAX_FOLD`) und den Ansatz von `trifix._apply_resplit` (Flächen verbinden, neu teilen, `copy_from_face_interp` für UVs und Attribute).

### Ladung
- Innerer Punkt: `4 - Kantenzahl` (3er-Pole +1, 5er-Pole −1, 6er −2). Randpunkt: `3 - Kantenzahl`.
- Ein Paar ist ein Plus und ein Minus. Die Summe der Ladungen bleibt bei jeder Drehung gleich.

### Region und Zustand
- Region: alle sichtbaren Quads im Abstand von höchstens `Max Steps + 2` Ringen um die beteiligten Punkte (Pole, Ziel; bei Cancel alle ausgewählten Poles).
- Zustand: Flächen der Region als Tupel von Punkt-Indizes (Umlaufrichtung wie im Mesh). Kanten am Rand der Region werden nie gedreht; die Kantenzahl eines Punktes = Kanten in der Region + feste Kanten außerhalb.
- Erlaubte Drehung: beide Flächen Quads in der Region, gleiches Material, Kante nicht Seam und nicht Sharp; kein innerer Punkt unter 3 Kanten, kein Randpunkt unter 2; die beiden neuen Quads: Ecken ≥ `_MIN_ANGLE`, Knick ≤ `_MAX_FOLD`, Normale zeigt in dieselbe Richtung wie die alten Flächen (Skalarprodukt > 0).
- Kandidaten-Drehungen je Zustand: Kanten an Punkten mit Ladung ≠ 0, die sich gegenüber dem Start geändert haben (bei Move Pole zusätzlich am Pole), beide Richtungen.

### Bewertung und Ziel
- Abstand: Luftlinie geteilt durch die mittlere Kantenlänge der Region.
- Move Pole: Kosten = 4 × Abstand der Ladung des Poles zum Ziel + Summe über neue Ladungen (|q| × Abstand zur nächsten Senke: Mesh-Rand, wenn erlaubt, oder Punkt mit entgegengesetzter Ladung) + 0,1 × Schritte. Ziel erreicht: Ziel hat die Ladung des Poles, alter Punkt 0, innere Pole nicht mehr als vorher.
- Cancel Pole Pairs: Kosten = 2 × Zahl der inneren Pole + Summe über positive Ladungen (Abstand zur nächsten negativen) + 0,1 × Schritte. Ziel erreicht: weniger innere Pole als am Start und keine Verbesserung mehr in Reichweite.
- Strahlsuche: Breite 40, Tiefe `Max Steps`, besuchte Zustände über einen Hash der Flächenmenge. Lösungen sammeln (höchstens 20), sortiert nach Schritten, dann mittlerer Abweichung der Quad-Ecken von 90° (wie `trifix._quality_penalty`).

### Symmetry X
- Wenn `_Mirror` das Mesh als symmetrisch erkennt: Jede Aktion ist ein Paar aus Drehung und gespiegelter Drehung, beide werden zusammen angewandt. Liegt eine Kante auf der Mitte, ist ihre Drehung nur erlaubt, wenn sie mit ihrem Spiegelbild übereinstimmt (praktisch: nie). Ein Pole auf der Mittellinie bleibt damit auf der Mittellinie.
- Nicht symmetrisch oder ausgeschaltet: einfache Drehungen.

### Anwenden
- Die gewählte Folge wird Drehung für Drehung auf das BMesh angewandt: die zwei Flächen an der Kante verbinden (`bmesh.utils.face_join`), mit der neuen Diagonale in zwei Quads teilen, `copy_from_face_interp`. Danach neue Flächen auswählen, Relax wie bei Fix Triangles.
- Ein Undo-Schritt pro Aufruf (`bl_options = {'REGISTER', 'UNDO'}`).

## Tests

- `tests/blender/topokit/test_polemover.py`, Lauf über `tools/blender_test.py`:
  - Gitter 12×12 mit zwei entgegengesetzten Paaren (eine Drehung): Cancel Pole Pairs ergibt 0 innere Pole.
  - Gitter mit einem Paar nahe am Rand: Cancel Pole Pairs schiebt es hinaus, 0 innere Pole.
  - Unterteilter Würfel, 3er-Pole an einer Ecke: Move Pole auf einen Punkt zwei Ringe weiter. Ziel hat 3 Kanten, alter Punkt 4, Zahl der inneren Pole gleich, nur Quads, keine gedrehten Normalen (Inspect).
  - Symmetrisches Mesh: Move Pole auf einer Seite, die Spiegelseite ist danach gleich (Symmetrie 100 %).
  - Laufzeit pro Fall unter 2 s.
- Smoke-Test (`smoke_addon.py`): Operatoren vorhanden, je ein Aufruf, Zeichnen der Panels.

## Offen für den Builder

- Feinwerte von Gewichten, Strahlbreite und Regionsgröße nach den Tests anpassen; Grenzen oben sind Startwerte.
- Wenn die Suche bei großen Regionen zu langsam ist: Kandidaten-Drehungen auf den Ring um die bewegten Ladungen begrenzen.
- Nach PoleMover: `website`, `doc_url`, `tracker_url` im Add-on auf `polyrebels/sen-tools` umstellen (gleicher Release).
