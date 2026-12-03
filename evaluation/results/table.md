# Error rates against the hand-checked reference

Reference: 10 articles of CBD Bd. 3/1, 3/2 and 4 re-published as checked full text in the online CbDD (Modul 0); 2025 paragraphs, 103,945 words, 705,353 characters on 130 scans (two-page spreads; 260 printed pages). 104 reference paragraphs (31,423 characters) had no counterpart in any recogniser output and were excluded (editorial additions of the online edition).


## Segments: all (n = 2025)

| Text | CER (%) | WER (%) | CER, hyphenation joined (%) | WER, hyphenation joined (%) | CER, corrected ref. (%) | WER, corrected ref. (%) | median scan CER (%) | scans > 10 % CER |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Transkribus | 3.49 [2.11–5.17] | 9.69 [7.98–11.82] | 2.87 [1.47–4.72] | 5.67 [3.84–8.08] | 3.39 [2.10–5.01] | 9.18 [7.53–11.30] | 1.19 | 12 |
| Surya | 8.92 [6.54–11.43] | 15.17 [12.22–18.24] | 8.89 [6.45–11.34] | 14.98 [12.12–17.98] | 8.83 [6.49–11.23] | 14.66 [11.77–17.43] | 3.02 | 31 |
| LLM merge (pass 1) | 2.91 [2.08–3.75] | 5.97 [4.80–7.14] | 2.89 [2.08–3.79] | 5.93 [4.82–7.13] | 2.81 [2.04–3.73] | 5.46 [4.43–6.68] | 0.99 | 11 |
| Article split (formatted) | 2.91 [2.08–3.83] | 5.94 [4.83–7.20] | 2.90 [2.12–3.78] | 5.94 [4.82–7.18] | 2.81 [1.96–3.71] | 5.44 [4.31–6.66] | 0.97 | 12 |

95 % bootstrap intervals in brackets (pages resampled). *Corrected ref.*: reference words on which Transkribus, Surya and the merge all agree on the same other reading are replaced by that reading (residual OCR errors in the online edition, e.g. »HI.« for »Hl.«, »0« for »O«).


## By layout status of the scan (CER %, strict / hyphenation joined)

| Scans | n | chars | Transkribus | Surya | LLM merge (pass 1) | Article split (formatted) |
|---|---:|---:|---:|---:|---:|---:|
| Transkribus layout correct | 118 | 665,186 | 1.43 / 0.79 | 9.29 / 9.26 | 2.94 / 2.93 | 2.94 / 2.94 |
| Transkribus layout failure | 12 | 40,167 | 37.60 / 37.31 | 2.84 / 2.83 | 2.34 / 2.34 | 2.33 / 2.33 |

## Per article (strict CER %)

| Article | Bd. | chars | Transkribus | Surya | LLM merge (pass 1) | Article split (formatted) |
|---|---|---:|---:|---:|---:|---:|
| München, Residenz | Band03-2 | 431,842 | 1.47 | 11.56 | 2.93 | 2.91 |
| München, Schloss Nymphenburg, Hauptschloss | Band03-2 | 150,002 | 1.52 | 4.52 | 3.28 | 3.24 |
| München, St Johann Nepomuk, sog Asamkirche | Band03-1 | 45,877 | 26.42 | 2.45 | 2.00 | 2.00 |
| München, Schloss Nymphenburg, Pagodenburg | Band03-2 | 21,734 | 1.25 | 6.21 | 5.77 | 5.77 |
| München, Schloss Nymphenburg, Badenburg | Band03-2 | 17,191 | 1.16 | 5.85 | 1.60 | 1.75 |
| Grafrath, Wallfahrts und Klosterkirche St Rasso | Band04 | 13,229 | 10.65 | 1.92 | 1.86 | 2.12 |
| München, Schloss Nymphenburg, Magdalenenklause | Band03-2 | 9,765 | 0.98 | 2.04 | 0.14 | 0.14 |
| München, Schloss Nymphenburg, Amalienburg | Band03-2 | 7,348 | 1.37 | 0.44 | 0.41 | 0.41 |
| Hohenbrunn, Pfarrkirche St Stephan | Band03-1 | 7,314 | 24.28 | 30.80 | 2.63 | 3.60 |
| München, Schloss Nymphenburg, Klosterkirche der Chorfrauen von Notre Dame | Band03-2 | 1,051 | 1.43 | 3.04 | 0.57 | 0.57 |

## Reference noise

Of 103,945 reference words, 1,690 (1.63 %) are missed by all three page-level texts; at 527 (0.51 %) Transkribus, Surya and the merge agree on the same different reading – most likely a deviation of the reference from the print (see reference_deviations.csv).

