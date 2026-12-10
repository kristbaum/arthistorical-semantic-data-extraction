# Arthistorical Semantic Data Extraction

Digitisation of the printed *Corpus der barocken Deckenmalerei in Deutschland*
(CBD, Oberbayern: Band 1–14 and the Gesamtindex, 1976–2010). The scanned
volumes are OCR'd, merged, split into one article per building or room and
published as MediaWiki articles on the deckenmalerei-lab wiki. Their content
is then extracted into referenced Wikidata statements.

Background, goals and progress: [docs/corpus-modernization.md](docs/corpus-modernization.md).

## Setup

```bash
uv sync                     # Python ≥ 3.14, dependencies from pyproject.toml / uv.lock
cp user-password.cfg.example user-password.cfg   # pywikibot bot password, for src/mediawiki
```

`user-config.py` (pywikibot) has to stay in the repo root: pywikibot looks for
it in the working directory. `apicache/`, `*.lwp` and `throttle.ctrl` are
pywikibot runtime files and are gitignored.

## Repository layout

```text
.
├── src/
│   ├── ocr/                  # Steps 1–2: PDF → page images → Surya layout/OCR → per-page wiki
│   ├── move_additional_ocr.py  # Step 3: Transkribus OCR → data/extracted/*/add_txt
│   ├── dropbox_links.py      # Step 3: Dropbox + citation-page comments on wiki pages
│   ├── run_pass1.py          # Step 4: LLM merge of Surya + Transkribus (per page)
│   ├── format/               # Page-level repairs of Pass 1 output
│   ├── articles/             # Steps 5–7: collect, mark, split into articles; article fixes and checks
│   ├── run_pass2.py          # Step 8: LLM cleanup of each article body
│   ├── mediawiki/            # Step 9: upload images and pages, sync articles, categories
│   └── tools/                # excel_to_csv.py (article list), result_table.py (corpus statistics)
├── .claude/skills/           # clean-cbd-skill, extract-cbd-to-wd-skill (instructions + scripts)
├── evaluation/               # Evaluation of the pipeline stages against a checked reference
├── templates/                # MediaWiki templates, Lua modules and styles (Artikel, Abk, Entität, Inschrift, …)
├── cluster/                  # SLURM jobs for Pass 1/2 on the LRZ AI Systems
├── docs/                     # Documentation (see below) and example pages
└── data/
    ├── raw/                  # Input PDF chunks for pdf_to_images.py            – gitignored
    ├── extracted/{Band}_chunk{NNN}/
    │   ├── pages/            # Full-page JPGs (300 dpi)                        – gitignored
    │   ├── images/           # Picture/figure crops from Surya                 – gitignored
    │   ├── processed_images/ # Margin-trimmed crops                            – gitignored
    │   ├── wiki/p{NNN}.wiki  # Surya OCR, one file per PDF page
    │   ├── add_txt/          # Transkribus OCR per page
    │   └── pass1/p{NNN}.wiki # LLM-merged page (Pass 1)
    ├── splitting/{Band}/     # {Band}.wiki (all pages), {Band}.csv, {Band}_split.wiki (with markers)
    ├── formatted/{Band}/{Lemma}.wiki           # One file per article: the main working tree
    ├── pass2/{Band}/{Lemma}.wiki               # Pass 2 LLM output (sample)
    ├── cleaned-with-skill-v2/{Band}/{Lemma}.wiki  # Articles finished with clean-cbd-skill
    ├── claim-bundles/{Band}/ # extract-cbd-to-wd-skill drafts and claim bundle
    ├── recrops/              # Images re-cut from the scans by clean-cbd-skill (recrops.jsonl ledger)
    ├── cache/                # Skill caches: image crops, page overviews       – mostly gitignored
    └── meta/                 # Liste_Bände.csv (articles per band), Zur_Benutzung, Hauptseite, notes
```

## Pipeline

| # | Step | Script | Input → Output |
|---|------|--------|----------------|
| 0 | Article list | `src/tools/excel_to_csv.py` | `Liste_Bände.xlsx` → `data/meta/Liste_Bände.csv` |
| 1 | PDF chunks → page images | `src/ocr/pdf_to_images.py` | `data/raw/{Band}_chunk{NNN}.pdf` → `extracted/{chunk}/pages/` |
| 2 | Layout, image extraction, OCR | `src/ocr/surya_pipeline.py` | `pages/` → `images/`, `wiki/p{NNN}.wiki` |
| 2b | Trim crop margins | `src/ocr/preprocess_images.py` | `images/` → `processed_images/` |
| 3 | Add Transkribus OCR | `src/move_additional_ocr.py` | `data/additional_ocr/` → `extracted/{chunk}/add_txt/` |
| 3b | Citation and page comments | `src/dropbox_links.py` (+ `src/format/shift_band10_pages.py` for Band10) | edits `wiki/` in place |
| 4 | **Pass 1**: LLM merge Surya + Transkribus | `src/run_pass1.py` (cluster: `cluster/submit.sh cluster/batch_pass1.sh`) | `wiki/` + `add_txt/` → `pass1/` |
| 4b | Pass 1 repairs | `src/format/fix_pass1_metadata.py`, `src/format/count_missing_pass1.py`, `src.articles.fix_zitat` | fixes `pass1/` |
| 5 | Collect pages per band | `python -m src.articles.assemble` | `pass1/` → `data/splitting/{Band}/{Band}.wiki` + `.csv` |
| 6 | Insert article markers | `python -m src.articles.marker_inserter`, check with `src.articles.fix_split` | → `{Band}_split.wiki` (review by hand) |
| 7 | Split into articles | `python -m src.articles.splitter` | → `data/formatted/{Band}/{Lemma}.wiki` |
| 7b | Deterministic article fixes | `src.articles.format_articles`, `normalize_structure`, `check_headers`, `check_bib_tail`, `fix_linebreaks`, `format_register_tables`, `postprocess`; checks: `check_ort`, `check_pages` | edits `data/formatted/` |
| 8a | **Pass 2**: LLM article cleanup | `src/run_pass2.py` (cluster: `cluster/submit.sh cluster/batch_pass2.sh`) | `data/formatted/` → `data/pass2/` |
| 8b | *or* cleaning with Claude Code | `clean-cbd-skill` | `data/formatted/` → `data/cleaned-with-skill-v2/` |
| 9 | Wikidata extraction | `extract-cbd-to-wd-skill` | → `data/claim-bundles/{Band}/` |
| 10 | Publish | `python -m src.mediawiki.upload_pages`, `upload_images`, `sync_articles`, `create_categories` | → deckenmalerei-lab wiki |

Fix scripts are dry-run by default and write only with `--apply`. `--band
BandXX` restricts a run to one band. See [AGENTS.md](AGENTS.md) for the script
conventions and the shared helpers.

## Documentation

| Document | Content |
|---|---|
| [docs/corpus-modernization.md](docs/corpus-modernization.md) | The printed volumes, project goals, progress checklist, corpus statistics |
| [docs/cleaning-and-reconciliation.md](docs/cleaning-and-reconciliation.md) | Steps 8b–10: clean-cbd-skill, extract-cbd-to-wd-skill, QIDs back into the articles, upload |
| [docs/lrz-cluster.md](docs/lrz-cluster.md) | Running Pass 1 and Pass 2 with Ollama + Qwen3 on the LRZ AI Systems |
| [docs/openrouter-agent-options.md](docs/openrouter-agent-options.md) | Running clean-cbd-skill in VSCodium with OpenRouter models |
| [evaluation/README.md](evaluation/README.md) | How the pipeline stages are evaluated, and the results |
| [AGENTS.md](AGENTS.md) | Data layout and conventions for working on the scripts |
| [docs/examples/](docs/examples/) | Sample page scans and corrections |

## License

See [LICENSE](LICENSE).
