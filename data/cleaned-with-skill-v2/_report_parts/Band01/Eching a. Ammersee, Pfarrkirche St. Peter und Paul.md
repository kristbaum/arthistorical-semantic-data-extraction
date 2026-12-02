## Band01 / Eching a. Ammersee, Pfarrkirche St. Peter und Paul
- TODO: check_support.py reported 1033 words »in neither OCR« — not invented text. The article starts on printed S. 48/49 = Band01_chunk001/p025 (last page of chunk001), but the template says `|Chunk=2`, and find_sources.py only searches the given chunk and the next one, so p025 was never searched. With a scratch copy set to `Chunk=1` check_support.py prints [OK] for the source and, for the cleaned file, only the new Maße table markup (»goldocker Maße class wikitable Bereich Höhe …«). The template (`Chunk=2`, `Chunkseite=1`) is left unchanged; it should probably read Chunk=1 / Chunkseite=25 (or 26, see the Band01 offset).
- SLIP p002: Literatur »Braun-Augsburg, Bd 1, S. 36« → »S. 362« (Transkribus; scan).
- SCAN p025: »Mittelsenkrechte ein: sein Haupt« → »ein; sein Haupt« (Transkribus; scan).
- OCR p025: »Wölbungs feld« → »Wölbungsfeld«, »Mittelsenk rechte« → »Mittelsenkrechte«, »gold ocker« (line-break hyphen »gold-/ocker«) → »goldocker«; missing period after »keine richtige Fortsetzung«, »An der oberen Brüstung:« colon, »S. 410.« period.
- LAYOUT p002: inscription »CAELO- RUM.« (typesetting hyphen at line end, no »/«) → »CAELORUM.«.
- LAYOUT p025: plain line »Beschreibung« made `== Beschreibung ==`; Maße as table; Literatur entries »Feulner …« and »Glaser …« split; »1761 -1809«, »1764-66« → en dashes.
- CAPTION p001 img001: »B<sub>2</sub> Matthäus« → »B Martyrium der Apostelfürsten«, placed after entry B.
- CAPTION p001 img002–005: B<sub>1</sub> Johannes (img002), B<sub>3</sub> Markus (img003), B<sub>2</sub> Matthäus (img004), B<sub>4</sub> Lukas (img005) from the captions sheet (img005 already right).
- CAPTION p002 img001: »EB<sub>6</sub> Befreiung Petri« → »C Die Übergabe der Schlüssel«, moved from the middle of entry C to after its last paragraph.
- CAPTION p002 img002–007: shifted captions fixed — EB<sub>1</sub> Berufung des Petrus und Andreas, EB<sub>2</sub> Cornelius vor Petrus, EB<sub>3</sub> Taufe des Paulus (was on img002), EB<sub>4</sub> Flucht des Paulus aus Damaskus, EB<sub>5</sub> Rede auf dem Areopag, EB<sub>6</sub> Befreiung Petri.
- GALLERY B<sub>1–4</sub> (after the B<sub>1–4</sub> paragraph, identifier order), EB<sub>1–6</sub> (after EB<sub>6</sub>).
- NOCAPTION p025 img001: floor plan, no caption; stays at the end of Befund.
- ENTITY: Ziegler marked Auftraggeber (church built and painted under him), Schorer as Person (legacy financed the building), Perfall as Person; Pfarrer Lorenz Gruber (author of the »Geschichtliche Notizen«, a source) not marked. Rooms: »Chor« (Zum Bauwerk) and »Langhauses« (Beschreibung; first plain mention). titel »Evangelisten« added by hand to the group template B<sub>1–4</sub>; EB<sub>1–6</sub> group template left without titel (single fields marked separately).
<!-- done: 2026-12-01T23:26:39+01:00 (migrated) -->
