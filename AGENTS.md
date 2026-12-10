# AGENTS.md

Guidance for working on the CbDD (*Corpus der barocken Deckenmalerei in
Deutschland*) digitisation scripts under `src/`. The source is the printed
*Corpus der barocken Deckenmalerei* (Oberbayern): Band 1–14 plus Gesamtindex,
being turned into MediaWiki articles for deckenmalerei.eu. For cleaning and
proofreading articles, see the `clean-cbd-skill`.

## Data layout (the two trees)

- **`data/extracted/{Band}_chunk{NNN}/wiki/p{NNN}.wiki`** — one file per PDF
  page. Iterated with chunk/page-aware ordering (`band_chunk_key`,
  `page_sort_key` in `src/articles/helpers.py`). Used by
  `src/articles/page_index.py`, `fix_zitat.py` and `evaluation/sources.py`.
- **`data/formatted/{Band}/{Lemma}.wiki`** — one file per article, grouped by
  band. This is the tree most pipeline steps operate on.

Band directories are `Band01` … `Band14`; Band 3 and Band 12 are split into
`Band03-1`/`Band03-2` and `Band12-1`/`Band12-2`. Chunks are segments of a
volume's PDF; page numbers are zero-padded to 3 digits. Sort order: band →
band part → chunk → page (use `band_chunk_key`, don't re-implement it).

Per-page wiki files carry HTML-comment metadata:

| Comment | Meaning |
|---|---|
| `<!-- dropbox: URL -->` | Link to the PDF page, for checking against the source |
| `<!-- citation-page-top: Band01 p12 -->` | Printed book page number at the top of the PDF page |
| `<!-- citation-page-bottom: Band01 p13 -->` | Printed book page number at the bottom |
| `<!-- header: ORTSNAME -->` | Running page header from the book (place name), not article text |

Images are named `{Band}_chunk{NNN}_p{NNN}_img{NNN}.jpg` (band, chunk, PDF page,
image index on that page).

## Iterating over formatted articles — use the shared helpers

Do **not** re-implement the `for band: glob("*.wiki")` boilerplate. Every script
that walks the formatted tree uses these helpers from
[`src/articles/helpers.py`](src/articles/helpers.py):

```python
from articles.helpers import (
    formatted_band_prefixes,   # band dirs, sorted; or just [band] when given
    iter_formatted_articles,   # yields every article .wiki path, ordered
    parse_article_file,        # -> (template_block, fields, body)
)

# all bands, or one with --band
for path in iter_formatted_articles(args.band):
    text = path.read_text(encoding="utf-8")
    template_block, fields, body = parse_article_file(text)
    ...
```

- `iter_formatted_articles(band=None, *, base=OUTPUT_DIR)` — yields paths ordered
  by band then filename. Pass `base=` to point at a different root (run_pass2's
  `--input-dir`).
- `formatted_band_prefixes(band=None, *, base=OUTPUT_DIR)` — the band-selection
  logic for a `--band` CLI flag (returns the single band, or all of them).
- `parse_article_file(text)` — splits the `{{Artikel …}}` template from the body.

Current consumers: `src/run_pass2.py`, `src/articles/format_articles.py`,
`src/articles/check_headers.py`, `src/articles/postprocess.py`.

## Script conventions

- **Dry-run by default.** A `--apply` flag writes to disk; without it, only
  report what *would* change.
- Optional `--band BANDXX` restricts a run to one band.
- Read/write UTF-8. Preserve a trailing newline.
- Run modes differ by package:
  - root scripts: `python src/run_pass2.py …` (relies on `src/` being on
    `sys.path`, so imports read `from articles.helpers import …`).
  - `articles` package: `python -m src.articles.check_headers …` (relative
    imports, `from .helpers import …`).
  - A standalone script in `src/format/` that needs the helpers must add `src/`
    to `sys.path` first — see `main()` in `src/articles/postprocess.py`.

## Where files go

Keep the repo root clean: it holds only config (`pyproject.toml`,
`user-config.py`, which pywikibot needs in the working directory) and the
top-level docs (`README.md`, `AGENTS.md`).

- Pipeline code: the matching package under `src/` (`ocr/`, `format/`,
  `articles/`, `mediawiki/`).
- Utility and one-off scripts: `src/tools/`. Delete a one-off fix once it has
  been applied; git history keeps it.
- SLURM jobs: `cluster/`. Documentation: `docs/`.
- Code that belongs to a skill lives in `.claude/skills/<skill>/scripts/`.

## Deterministic vs. LLM formatting

`src/articles/postprocess.py` holds the **deterministic** MediaWiki cleanups
(spaces before punctuation, dash normalisation, blank-line normalisation, one blank line around
`== headings ==`). Anything needing language judgment stays in the LLM prompt in
`run_pass2.py`. Keep that split: if a rule can be a regex/line transform, move it
to `postprocess.py` rather than asking the model.

`postprocess.py` is both imported (by `run_pass2`) and runnable standalone over
the whole formatted tree:

```bash
python src/articles/postprocess.py                 # dry-run, all bands
python src/articles/postprocess.py --band Band01 --apply
```

When run standalone it normalises only the article **body**; the
`{{Artikel …}}` template is left byte-for-byte unchanged.
