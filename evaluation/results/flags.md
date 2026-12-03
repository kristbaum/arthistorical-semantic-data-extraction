# Content-change flags of the LLM merge

23,166 flags on 2916 scans with flags; 120 of them have reference text.

| Flag | total | corroborated | unsupported | confirmed | not in reference | outside reference | no reference | words |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| insertion (word) | 5724 | 41 | 132 | 0 | 0 | 115 | 5436 | 6438 |
| insertion (passage) | 663 | 2 | 18 | 0 | 0 | 7 | 636 | 6231 |
| omission (both) | 1025 | 0 | 0 | 23 | 2 | 7 | 993 | 8945 |
| omission (Transkribus only) | 12630 | 0 | 0 | 92 | 65 | 65 | 12408 | 208287 |
| omission (Surya only) | 3124 | 0 | 0 | 5 | 80 | 27 | 3012 | 33461 |

## Passage insertions by category

| category | flags | words | >= 20 words |
|---|---:|---:|---:|
| prose | 269 | 2819 | 20 |
| list/table | 394 | 3412 | 20 |

## Flags followed into later stages

Cells: still present / checked (articles that exist in that stage). For omissions "present" means the lost passage was restored.

| Flag | Article split | Pass 2 | Skill cleaning |
|---|---:|---:|---:|
| insertion (passage) | 516 / 530 | 1 / 1 | 10 / 35 |
| omission (both) | 73 / 792 | 1 / 1 | 42 / 68 |
| omission (Transkribus only) | 174 / 11802 | 3 / 45 | 249 / 898 |
| omission (Surya only) | 23 / 2667 | 0 / 16 | 15 / 276 |

Matched comparison (same flags): still present in *Article split* → in the later stage. The Article split figure for omissions is the tracker's false-restoration baseline (the split cannot restore text).

| Flag | Article split → Pass 2 | Article split → Skill cleaning |
|---|---:|---:|
| insertion (passage) | 1 → 1 / 1 | 35 → 10 / 35 |
| omission (both) | 1 → 1 / 1 | 12 → 42 / 68 |
| omission (Transkribus only) | 3 → 3 / 45 | 21 → 249 / 898 |
| omission (Surya only) | 0 → 0 / 16 | 5 → 15 / 276 |
| insertion (passage), prose only | 1 → 1 / 1 | 22 → 8 / 22 |
