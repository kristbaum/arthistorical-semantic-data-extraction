# Error rates against the hand-checked reference

Reference: 10 articles of CBD Bd. 3/1, 3/2 and 4 re-published as checked full text in the online CbDD (Modul 0); 2025 paragraphs, 103,945 words, 705,353 characters on 130 scans (two-page spreads; 260 printed pages). 104 reference paragraphs (31,423 characters) had no counterpart in any recogniser output and were excluded (editorial additions of the online edition).


## Segments: all (n = 2025)

| Text | CER (%) | WER (%) | CER, hyphenation joined (%) | WER, hyphenation joined (%) | CER, corrected ref. (%) | WER, corrected ref. (%) | median scan CER (%) | scans > 10 % CER |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Transkribus | 3.49 [2.11–5.17] | 9.69 [7.98–11.82] | 2.87 [1.47–4.72] | 5.67 [3.84–8.08] | 3.39 [2.10–5.01] | 9.18 [7.53–11.30] | 1.19 | 12 |
| Surya | 8.92 [6.54–11.43] | 15.17 [12.22–18.24] | 8.89 [6.45–11.34] | 14.98 [12.12–17.98] | 8.83 [6.49–11.23] | 14.66 [11.77–17.43] | 3.02 | 31 |
| LLM merge (pass 1) | 2.91 [2.08–3.75] | 5.97 [4.80–7.14] | 2.89 [2.08–3.79] | 5.93 [4.82–7.13] | 2.81 [2.04–3.73] | 5.46 [4.43–6.68] | 0.99 | 11 |
| Article split (formatted) | 2.91 [2.08–3.83] | 5.94 [4.83–7.20] | 2.90 [2.12–3.78] | 5.94 [4.82–7.18] | 2.81 [1.96–3.71] | 5.44 [4.31–6.66] | 0.97 | 12 |

## Segments: subset covered by Skill cleaning v2 (n = 1261)

| Text | CER (%) | WER (%) | CER, hyphenation joined (%) | WER, hyphenation joined (%) | CER, corrected ref. (%) | WER, corrected ref. (%) | median scan CER (%) | scans > 10 % CER |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Transkribus | 4.49 [2.57–6.88] | 11.04 [8.62–14.04] | 3.95 [2.04–6.43] | 7.45 [4.92–10.65] | 4.37 [2.52–6.83] | 10.43 [8.06–13.54] | 1.33 | 10 |
| Surya | 9.46 [6.53–13.25] | 15.85 [12.21–20.32] | 9.44 [6.22–12.87] | 15.73 [11.96–19.90] | 9.35 [6.18–12.94] | 15.23 [11.38–19.61] | 2.94 | 21 |
| LLM merge (pass 1) | 2.80 [1.88–3.92] | 5.98 [4.70–7.51] | 2.79 [1.77–3.75] | 5.96 [4.52–7.34] | 2.68 [1.76–3.72] | 5.37 [4.14–6.77] | 0.92 | 7 |
| Article split (formatted) | 2.78 [1.83–3.94] | 5.94 [4.63–7.49] | 2.78 [1.80–3.77] | 5.94 [4.58–7.26] | 2.66 [1.71–3.67] | 5.34 [4.01–6.68] | 0.88 | 8 |
| Skill cleaning v2 | 0.63 [0.44–0.93] | 2.84 [2.33–3.42] | 0.63 [0.43–0.90] | 2.84 [2.37–3.35] | 0.52 [0.35–0.76] | 2.29 [1.89–2.76] | 0.36 | 3 |

95 % bootstrap intervals in brackets (pages resampled). *Corrected ref.*: reference words on which Transkribus, Surya and the merge all agree on the same other reading are replaced by that reading (residual OCR errors in the online edition, e.g. »HI.« for »Hl.«, »0« for »O«).


## By layout status of the scan (CER %, strict / hyphenation joined)

| Scans | n | chars | Transkribus | Surya | LLM merge (pass 1) | Article split (formatted) |
|---|---:|---:|---:|---:|---:|---:|
| Transkribus layout correct | 118 | 665,186 | 1.43 / 0.79 | 9.29 / 9.26 | 2.94 / 2.93 | 2.94 / 2.94 |
| Transkribus layout failure | 12 | 40,167 | 37.60 / 37.31 | 2.84 / 2.83 | 2.34 / 2.34 | 2.33 / 2.33 |

## Per article (strict CER %)

| Article | Bd. | chars | Transkribus | Surya | LLM merge (pass 1) | Article split (formatted) | Skill cleaning v2: chars covered | Article split (formatted) on Skill cleaning v2 subset | Skill cleaning v2 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| München, Residenz | Band03-2 | 431,842 | 1.47 | 11.56 | 2.93 | 2.91 | 214,081 | 3.13 | 0.53 |
| München, Schloss Nymphenburg, Hauptschloss | Band03-2 | 150,002 | 1.52 | 4.52 | 3.28 | 3.24 | 148,848 | 2.71 | 0.57 |
| München, St Johann Nepomuk, sog Asamkirche | Band03-1 | 45,877 | 26.42 | 2.45 | 2.00 | 2.00 | 45,815 | 1.93 | 1.26 |
| München, Schloss Nymphenburg, Pagodenburg | Band03-2 | 21,734 | 1.25 | 6.21 | 5.77 | 5.77 | 21,734 | 5.77 | 0.84 |
| München, Schloss Nymphenburg, Badenburg | Band03-2 | 17,191 | 1.16 | 5.85 | 1.60 | 1.75 | 17,156 | 1.60 | 0.41 |
| Grafrath, Wallfahrts und Klosterkirche St Rasso | Band04 | 13,229 | 10.65 | 1.92 | 1.86 | 2.12 | 13,141 | 1.86 | 1.03 |
| München, Schloss Nymphenburg, Magdalenenklause | Band03-2 | 9,765 | 0.98 | 2.04 | 0.14 | 0.14 | 9,765 | 0.14 | 0.37 |
| München, Schloss Nymphenburg, Amalienburg | Band03-2 | 7,348 | 1.37 | 0.44 | 0.41 | 0.41 | 7,348 | 0.41 | 0.46 |
| Hohenbrunn, Pfarrkirche St Stephan | Band03-1 | 7,314 | 24.28 | 30.80 | 2.63 | 3.60 | 7,048 | 0.98 | 0.70 |
| München, Schloss Nymphenburg, Klosterkirche der Chorfrauen von Notre Dame | Band03-2 | 1,051 | 1.43 | 3.04 | 0.57 | 0.57 | 1,051 | 0.57 | 0.57 |

Stages that cover only some paragraphs are scored on those paragraphs only; the column before each such stage gives the article split on the same paragraphs for comparison (– = no paragraph of the article covered).


## Reference noise

Of 103,945 reference words, 1,690 (1.63 %) are missed by all three page-level texts; at 527 (0.51 %) Transkribus, Surya and the merge agree on the same different reading – most likely a deviation of the reference from the print (see reference_deviations.csv).

