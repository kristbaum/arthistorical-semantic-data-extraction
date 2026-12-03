# Parallel runs and the session limit

Read this only when orchestrating more than ~5 articles or fanning out over subagents. Subagents themselves do not need it.

**Parallel runs (subagents).** List the work with
`prepare.py --target "$TARGET_ROOT" --band {Band} --list N` and give each
subagent 2–4 *consecutive* articles (neighbours share PDF pages, and the
per-page files in `data/cache/page_images/` — `…_crop.png`, `…_captions.png`,
`…_overview.jpg` — are overwritten by whoever renders that page last; agents
must Read them right after creating them or copy them to their own scratch
directory — or run `prepare.py ARTICLE --target … --out "$SCRATCH"` (or `page_images.py ARTICLE --out "$SCRATCH"`), which writes
the captions sheets and overviews there). Each subagent:
- reads SKILL.md and follows §4 for its articles, including
  `report.py start` before and `report.py done` after each article;
- writes its findings only into its own article's part (§5), never into
  `_cleaning_report.md`;
- does not edit the skill or `src/`, but returns improvement suggestions.
- edits another agent's article only through `move.py add` (§3.8) and only
  when that article is done (done stamp) — a move into an article that is
  not done stays pending and is placed by whoever cleans it.

**Session limit.** A Claude plan has a 5-hour usage window; agents cut off by
it leave half-done articles. The model gets no warning — only the status line
sees the usage, and `usage.py statusline` (configured in
`.claude/settings.local.json`) saves it. Before **every** batch, ask how many
agents may start:
```bash
python3 .claude/skills/clean-cbd-skill/scripts/usage.py check --max 4
```
The last line is `AGENTS=N`: launch at most N agents (4 below 50 % of the
window, 2 to 65 %, 1 to 85 %, 0 above 85 % or when the current burn rate
reaches 85 % within ~20 min). With `AGENTS=0`, launch nothing more: wait for
the running agents, merge and report, and tell the user when the window
resets (printed by the check) so the run can be resumed. `NO DATA` (status
line not set up, no Pro/Max plan, stale file) gives `AGENTS=1` — work on with
a single agent and mention it in the summary. Launch agents in batches, not
all at once, so each batch gets a fresh check; give a late batch fewer
articles per agent (1–2) so it finishes in time.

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
