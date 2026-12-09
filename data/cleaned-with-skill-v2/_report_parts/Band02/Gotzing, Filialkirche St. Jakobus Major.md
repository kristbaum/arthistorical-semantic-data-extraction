## Band02 / Gotzing, Filialkirche St. Jakobus Major
<!-- started: 2026-12-09T12:24:11+01:00 -->
- RESTORED p003/p004: placeholder »{ZITAT|NNN}« in A<sub>1</sub> replaced by the printed citation »(Robert L. Füglister, Das lebende Kreuz, Einsiedeln 1964).«; the orphaned continuation »Kreuz, Einsiedeln 1964). In Gotzing …« rejoined (from Transkribus).
- LAYOUT p004: Ikonographie entry C was duplicated, garbled and fused with the a–f heading and c; rebuilt in print order from Transkribus (two-column text below the Chor plate): »… wohl als Schriftgelehrter bezeichnet; den Hohenpriester dahinter kennzeichnen Ephod und Mitra. In dieser Gruppe ist sicher der Hohepriester Abiathar … S. 95 f.).«; »a–f JAKOBUS-SZENEN in chronologischer Folge:« and c set as own paragraphs (order c, a, f, e, d, b is as printed).
- CAPTION p004 img005: body text used as caption removed; img005 is A<sub>6</sub> Kreuzesüberführung (captions sheet).
- CAPTION p004 img001: article caption »A<sub>5</sub> Schlacht an der Milvischen Brücke« was wrong — img001 is A<sub>1</sub> Das lebende Kreuz; captions for img002 (A<sub>3</sub>), img003 (A<sub>2</sub>), img004 (A<sub>4</sub>), img006 (»Fresken im Chor: B St. Helena, C Enthauptung des hl. Jakobus, a–f Jakobus-Szenen«) restored from the sheet.
- RECROPPED p004 img101: A<sub>5</sub> Schlacht an der Milvischen Brücke had no crop (region R2), new crop cut without the caption line; added to the A<sub>1–6</sub> gallery. (recrop.py logged it as mode »replace« after a --replace re-cut of the new file; corrected to »new« in recrops.jsonl.)
- GALLERY p004: A<sub>1</sub>–A<sub>6</sub> as packed gallery after A<sub>1–6</sub> KREUZESTHEMEN in Beschreibung; A (p003 img001) after A, Chor plate img006 after a–f; all image lines removed from Ikonographie.
- LAYOUT p002 img001: uncaptioned floor plan moved to the end of Befund.
- OCR p002–p005: »Korbbo-gentonne« → »Korbbogentonne«, »St. Jakobi« → printed »St. Jacobi«, »aufgefundenen Kreuz« → »aufgefundene«, »erhobener Augen« → »erhobenen«, »zur Eherne Schlange« → »Ehernen«, »JUNGLING« → »JÜNGLING«, »LA- Benz« → »LA-Benz«, »(Mt 24, 29–31)« → printed »(Mt 24,29–31)«, missing periods after »Weihe 17. 8. 1761« and »verbunden«; dashes normalised.
- SCAN p002: signature printed in lower case »Joh. georg gaill pinx. 1761« (article had »Georg Gaill«); restored as printed.
- LAYOUT p002: Maße as table; identifiers A<sub>1–6</sub>, A<sub>1, 2, 5, 6</sub>, A<sub>3, 4</sub> subscripted; Literatur entries »Mayer-Westermayer …« / »KDB I OB (2) …« split.
- ENTITY: LHs, AR (Raum), Augustin Hamel (Auftraggeber), Johann Georg Gaill (Maler) marked by hand; automatic titel fixed for B (took the joint Chor caption), f »Maria DEL Pilar«, d »Der Erhängte Jüngling«; C given bild= of the Chor plate.
- INSCRIPTION p002: signature »Joh. georg gaill pinx. 1761« (la, Signatur, 1761) and chronogram »EX HOC SPLENDOREM RECEPI« (la, Chronogramm; chronogram.py: 1761, matches the date) wrapped.
- CHECK p004 img002/img004: page_images flags them as cutting across R1/R4 (IoU 0.76/0.79); the crops only trim the stucco frame, painting complete — left as is.
<!-- done: 2026-12-09T12:27:16+01:00 -->
