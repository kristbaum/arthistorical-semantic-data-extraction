# Parallel runs

Read this only when orchestrating more than ~5 articles or fanning out over subagents. Subagents themselves do not need it.

**Parallel runs (subagents).** List the work with
`prepare.py --target "$TARGET_ROOT" --band {Band} --list N` and give each
subagent 2–4 *consecutive* articles (neighbours share PDF pages, and the
per-page files in `data/cache/page_images/` — `…_crop.png`, `…_captions.png`,
`…_overview.jpg` — are overwritten by whoever renders that page last; agents
must Read them right after creating them or copy them to their own scratch
directory — or run `prepare.py ARTICLE --out "$SCRATCH"` (or `page_images.py ARTICLE --out "$SCRATCH"`), which writes
the captions sheets and overviews there; leave out `--target` when naming an article, or prepare.py takes the next pending one instead). Each agent uses its own subdirectory of the scratchpad, never the shared root. Each subagent:
- reads SKILL.md and follows §4 for its articles, including
  `report.py start` before and `report.py done` after each article;
- writes its findings only into its own article's part (§5), never into
  `_cleaning_report.md`;
- does not edit the skill or `src/`, but returns improvement suggestions.
- edits another agent's article only through `move.py add` (§3.8) and only
  when that article is done (done stamp) — a move into an article that is
  not done stays pending and is placed by whoever cleans it.

**Batches.** Launch agents in rounds, not all at once: the first round with
4 agents, then one fewer per round (4, 3, 2, 1), then go on with a single
agent per round. Wait for a round to finish (and check `report.py status`)
before starting the next. Give each agent 2–4 consecutive articles.

When all are done, check that nothing was left half-done and rebuild the
report:
```bash
S=.claude/skills/clean-cbd-skill/scripts
uv run python $S/report.py status "$TARGET_ROOT" --band {Band}   # INCOMPLETE/STARTED = redo, MOVE = place/remove
uv run python $S/report.py build "$TARGET_ROOT" --apply
```
An agent that returns without error but leaves `INCOMPLETE` or `STARTED`
articles crashed or ran out mid-article — give those articles to a new agent
(or clean them yourself); `report.py start` resets their parts. Then review a
sample of the agents' output (templates, captions, galleries) and run
`check_preservation.py --band` and `check_support.py` over the whole target
band yourself.
