## Band03-2 / München, Schloss Nymphenburg, die kurfürstlichen Appartements
<!-- started: 2026-12-04T06:23:20+01:00 -->
- RESTORED p017: continuation of »III<sub>1–4</sub>, III<sub>a–d</sub> Jean Delamonce … sowohl von« (»denen J.A. Gumpps 1701/02 (IV<sub>1–4</sub>). Ihre Komposition … erinnert an das späte 18. Jh.«) — dropped at the page break, from Transkribus/scan.
- RESTORED p019: entries I<sub>1</sub>–I<sub>4</sub> (Nymphe …) after I<sub>1–4</sub> QUELLNYMPHEN — dropped by pass 1, from Transkribus/scan.
- RESTORED p020: entries II<sub>1</sub>–II<sub>4</sub> and II<sub>a und c</sub>, and the room line »III Schlafzimmer« — dropped by pass 1, from Transkribus/scan.
- RESTORED p023 img002, img003: crops dropped by pass 1 (V<sub>a</sub>, V<sub>d</sub>), added as gallery after V<sub>b und d</sub>.
- SLIP p016–p019: pass-1 placeholders {ZITAT|…} (3×) replaced by the printed parenthesised citations; modernised »Flussgottes«/»Fluss« → »Flußgottes«/»Fluß«; quotation words restored as printed (»Zimer unnd«, »sambt«, »unnd«, »zusamen gericht«).
- SLIP p024: duplicated passage »mion, der durch das allnächtliche Erforschen … entwarf« (pass-1 repeat) removed; kept once.
- SLIP p016: Max Emanuel »(1670/80–1726)« → »(1679/80–1726)«; p024 Riccoboni »Arte Veneta XXI« → »XXIII«; »5.425.« → »Quellen s. S. 425.« (both OCRs).
- SCAN p017: Zanchi »ca. 1674/73« → »1674/75«; IV<sub>1–4</sub> Gumpp »†1716« → »†1719«; Michael Gumpp quote »167 …« → »1675 …«, »DIECES« → »pieces«; »Jakob Dorner nin.« → »hin.«.
- SCAN p016: »vor Bildhauerarbeith« → »von«; »Sacrifici fontanali«, »fontano«, »e altri« → »Sacrificij«, »fontane«, »et altri«; closing »« after »zu thun gehabt…«.
- LEFTOVER p018, p020, p022: running headers »NYMPHENBURG, HAUPTSCHLOSS« (2×) and »DIE KURFÜRSTLICHEN APPARTMENTS« removed, split sentences rejoined; garbage »5 (S) (S) III« removed.
- LAYOUT: room lines printed alike throughout; in Autor und Entstehungszeit made plain lines (pass 1 had »== Nördliches Appartement ==«, »== V Audienzzimmer ==«, »== V<sub>1–4</sub> Jean Delamonce: ==« (printed »Jean Delamonce?«), »== VI Schlafzimmer ==«, »== Zeichnung ==«); in Beschreibung made === Appartement === / ==== room ==== headings (pass 1 had a mix of level-2 headings and plain lines). Label »== <b>Autor und Entstehungszeit</b> ==« → bold label.
- CAPTION p018–p023: all captions set from the sheets (I Arethusa, II Cybele, III Flora, IV Ceres, V Consilium und Inventio, VI Thetis, series captions); wrong »384«, »IL«, »III Flor«, »IV Cere«, »VI«, and the Flora body text pass 1 had put into the caption of p020 img004 removed.
- GALLERY I<sub>1–3</sub>, II<sub>1–4</sub>, II<sub>a–d</sub>, III<sub>1–4</sub>, IV<sub>1–4</sub>, V<sub>1–4</sub>, V<sub>a/d</sub>, VI<sub>1–4</sub>, VI<sub>a/b</sub>.
- RECROPPED p018 img002: crop cut across I<sub>1</sub> and I<sub>2</sub> — re-cut to I<sub>1</sub> alone (R1).
- ADDED p018 img101: »I<sub>2</sub>« — cut from the scan, in the I gallery.
- ADDED p020 img101: »IV<sub>3</sub>« — cut from the scan, in the IV gallery.
- ADDED p023 img101: »VI<sub>2</sub>« — cut from the scan, in the VI gallery.
- RECROPPED p018 img004: crop cut across I<sub>3</sub>/I<sub>4</sub> — re-cut to the I<sub>4</sub> photo alone, moved into the I gallery with the printed caption; bild of I<sub>4</sub> changed from img002 to img004.
- BADCROP p020 img006: crop across IV<sub>1</sub>–IV<sub>4</sub> and the frame, no picture of its own — remove.
- BADCROP p022 img004: near-duplicate of img005 (V<sub>4</sub>) — remove.
- ENTITY: room headings »==== I Vorzimmer ====« etc. are turned into entries »I '''Vorzimmer'''« by check_headings.py --apply (Roman numeral read as field); restored by hand — do not re-run check_headings --apply on this file.
- ENTITY: III, III<sub>1–4</sub>, III<sub>a–d</sub> painting templates set by hand (entities.py does not recognise the three-letter identifier III); finalize put a false {{Entität|HA|…}} (from caption »… Initialen FM und HA«) on the monogram in II<sub>b und d</sub> — unwrapped by hand.
- INSCRIPTION: monograms FM/HA/ME in the entries wrapped by hand (typ=Monogramm); finalize's rewrap moved them into gallery captions and into »MONOGRAMME« — fixed by hand after the last finalize run; do not re-run finalize on this file without checking the {{Inschrift}} positions.
- CHECK p021: »Tethis, Tochter von Nereus und Doris« printed so (vs Thetis) — left as printed.
<!-- done: 2026-12-04T06:37:35+01:00 -->
