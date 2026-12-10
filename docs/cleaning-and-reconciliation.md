# Cleaning and reconciliation (Claude Code skills)

After the articles are split (pipeline step 7), they can be finished with two
Claude Code skills instead of the Pass 2 LLM run. The skills hold the
instructions. Deterministic scripts do everything that needs no judgment. The
result is an edited article whose building, rooms, people and paintings carry
stable ids, plus Wikidata statements cited to the printed volume, with the QIDs
written back into the article.

The skill files are the source of truth for every detail:
[clean-cbd-skill](../.claude/skills/clean-cbd-skill/SKILL.md) and
[extract-cbd-to-wd-skill](../.claude/skills/extract-cbd-to-wd-skill/SKILL.md).
This page only gives the overview.

```text
data/formatted/{Band}/  ──clean-cbd-skill──▶  data/cleaned-with-skill-v2/{Band}/
                                                 │  {{Abk}}, {{Entität|…|id=…}}, {{Inschrift}}
                                                 ▼
                         extract-cbd-to-wd-skill ──▶  data/claim-bundles/{Band}/
                                                 │  drafts/*.json → bundle.json
                                                 ▼
                 como-game-creator (reconcile, verify, route, upload, games)
                                                 │
                         apply_qids.py ◀─────────┘   qid= set on {{Entität|…|id=…}}
                                                 │
                 src.mediawiki.upload_pages ─────▶  deckenmalerei-lab wiki
```

## 1. Clean: `clean-cbd-skill`

Turns `data/formatted/{Band}/{Lemma}.wiki` into a faithful edition of the
printed text. Trigger it with "clean Band01" or "clean this article".

- Fixes OCR errors by cross-checking the Surya and Transkribus readings. The
  page scan is opened only where the two disagree.
- Removes what splitting the volumes left behind (the next article's heading,
  book-part titles, running headers). Normalises headings and labels. This is
  formatting only: no section is renamed.
- Images: corrects captions from the scan and places each image after its
  entry. Series become galleries. Bad crops are re-cut from the scan into
  `data/recrops/` (ledger: `recrops.jsonl`).
- Marks entities with `{{Entität}}`: the building, rooms with paintings,
  persons and paintings, each once. Every entity gets a stable 8-character `id`
  that never changes. It is the key between the article and its Wikidata item.
- Marks inscriptions with `{{Inschrift}}`.
- Tags the book's own abbreviations with `{{Abk}}`. Generic ones (St., S.,
  vgl., hl. …, marked `generisch = true` in
  [Modul-Abk-Daten.lua](../templates/Modul-Abk-Daten.lua)) stay plain.

The core per-article chain (see SKILL.md §4 for the full procedure):

```bash
S=.claude/skills/clean-cbd-skill/scripts
uv run python $S/prepare.py "$SRC"                       # sources, OCR diff, image sheets
uv run python $S/apply_edits.py "$SRC" "$TARGET" edits.txt \
  && uv run python $S/check_headings.py "$TARGET" --apply \
  && uv run python $S/finalize.py "$TARGET" \
  && uv run python $S/check_preservation.py "$SRC" "$TARGET"
uv run python $S/tag_abk.py "$TARGET" --apply
```

Re-cut images are reviewed and uploaded with:

```bash
uv run python -m src.mediawiki.compare_recrops            # side-by-side diff with the live files
uv run python -m src.mediawiki.upload_images --recrops
```

## 2. Extract: `extract-cbd-to-wd-skill`

Reads cleaned articles and writes one draft per article to
`data/claim-bundles/{Band}/drafts/<id>.json`: every statement the article
supports, with the verbatim passage behind it. `make_bundle.py` builds these
into a claim bundle (`bundle.json`) for the como-game-creator skill. That skill reconciles, verifies and routes the claims, uploads the
direct ones and turns the interpretive ones (painter, dating, Iconclass,
depicted subjects) into Como games.

```bash
S=.claude/skills/extract-cbd-to-wd-skill
uv run python $S/scripts/make_bundle.py --articles data/cleaned-with-skill-v2/Band01 --out data/claim-bundles/Band01
```

## 3. Write QIDs back and publish

```bash
B=data/claim-bundles/Band01/bundle.json
uv run python $S/scripts/apply_qids.py --bundle $B --articles data/cleaned-with-skill-v2/Band01           # dry run
uv run python $S/scripts/apply_qids.py --bundle $B --articles data/cleaned-with-skill-v2/Band01 --apply
uv run python -m src.mediawiki.upload_pages --articles data/cleaned-with-skill-v2/Band01
```

`apply_qids.py` sets `qid=` on the `{{Entität}}` whose `id` matches an item's
ref. It never overwrites a different existing QID (reported as `CONFLICT`).

`upload_pages` is interactive. It asks for a normal wiki account (no bot
password), logs in via `clientlogin`, shows which pages are new or changed and
uploads after confirmation. Besides the articles it uploads the Lua modules
(`templates/Modul-*.lua` → `Modul:…`), stylesheets (`*-styles.css` →
`Vorlage:…/styles.css`) and templates (`*.template` → `Vorlage:…`).

The [deckenmalerei-lab-skill](https://github.com/kristbaum/deckenmalerei-lab-skill)
documents the resulting article format for research questions against the
wiki. Running the clean skill with an OpenRouter model instead of Claude Code
is discussed in [openrouter-agent-options.md](openrouter-agent-options.md).
