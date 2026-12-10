# Running `clean-cbd-skill` in VSCodium with OpenRouter

Status: 2026-12-09. Prices come from the OpenRouter models API on that date.
Project facts come from GitHub and Open VSX on the same day. Both change often,
so check again before committing to a large run.

## 1. What the skill needs from an agent

The skill lives in `.claude/skills/clean-cbd-skill/` (`SKILL.md`, 10 reference
files, 23 Python scripts). The agent must be able to:

| Capability | Why |
|---|---|
| Run shell commands | Every step is `uv run python $S/<script>.py` (prepare, apply_edits, check_preservation, inscriptions, tag_abk, report). |
| Read and write files | Edit lists go to a scratch folder, articles to `{target}/{Band}/{Lemma}.wiki`. |
| Read images (vision) | The `_captions.png` sheet must be read for every article with images. Scan crops are read wherever the OCRs disagree. |
| Long context (≥128k) | The reference files are about 16k tokens. The `prepare.py` output for a median article is about 12k tokens. A whole session grows to about 60k tokens. |
| Strict instruction following | Edit lists replace exact text. The prime directive forbids paraphrase. |
| Subagents | Not needed (`parallel.md` is optional). |

Environment: `uv`, the local scans in `data/extracted/*/pages/`, and
`data/cache/wiki_images/`.

## 2. Agent extensions: an open-source comparison

**Roo Code has been discontinued.** It shut down on 2026-05-15. The repo
`RooCodeInc/Roo-Code` is archived, and the last Open VSX release is 3.54.0, also
from 2026-05-15. A third-party source reports unpatched security issues in that
final release. Do not start new work on it. Its two successors are listed below.

| | **Cline** | **Roo Code** | **Kilo Code** | **Zoo Code** |
|---|---|---|---|---|
| Relationship | upstream | fork of Cline | rebuilt, CLI based on OpenCode; legacy code was a Roo/Cline fork | community fork of Roo Code |
| Licence | Apache-2.0 | Apache-2.0 | MIT (legacy repo Apache-2.0) | Apache-2.0 |
| Status | active (pushed today) | **archived 2026-05-15** | active (pushed today) | active (Open VSX release today) |
| GitHub stars | ~72k | ~24k (frozen) | ~28k | small |
| Open VSX (VSCodium) | `saoudrizwan.claude-dev` 4.1.28, ~7.6M downloads | `RooVeterinaryInc.roo-cline` 3.54.0, final | `kilocode.kilo-code` 7.8.40, ~4.9M downloads | `ZooCodeOrganization.zoo-code`, ~0.3M downloads |
| OpenRouter | native provider | native | native (also picks up `OPENROUTER_API_KEY`) | native (inherited) |
| Reads `.claude/skills/` | **yes**, project-level (Agent Skills spec, since 3.48). The Settings → Features toggle may still be needed. | no (used modes and rules) | yes, with **Claude Code Compatibility** turned on. Otherwise `.kilo/skills/` or `.agents/skills/`. | not verified |
| Telemetry | **on by default**, opt-out (setting "Allow error and usage reporting", or `CLINE_TELEMETRY_DISABLED=1` / `DO_NOT_TRACK=1`). Excludes code and prompts, except when you use Cline's own provider. | n/a | optional. Follows VS Code's telemetry setting. Sources disagree on the default. | not verified |
| Commercial side | Cline company; paid credits and ClinePass are optional, bring your own key is free. JetBrains plugin is closed source. | company pivoted to "Roomote" | Kilo company; own gateway optional | none known |

**Recommendation: Cline.** It has the largest and most active Apache-2.0
codebase, it is on Open VSX, and it reads this repo's `.claude/skills/` without
copying files. The only open-source caveat is that telemetry is on by default,
so switch it off. If you want an MIT licence, or the OpenCode CLI for scripted
runs, use Kilo Code as the second choice. Zoo Code is still too young for a
corpus-scale run.

### Cline setup

1. Install `saoudrizwan.claude-dev` from Open VSX.
2. Choose the OpenRouter provider, add your key, and pick a model from §3.
3. Turn off "Allow error and usage reporting".
4. Enable Skills if the toggle is present. `clean-cbd-skill` should then show up
   as `/clean-cbd-skill`.
5. Auto-approve `uv run python` and file reads and writes inside the repo.
   Otherwise every step asks for permission.
6. Optional rule file `.clinerules/cbd.md`: "Read means your file-read tool;
   Python is always `uv run python`."

## 3. Models on OpenRouter

Filter: image input, tool calling and ≥128k context. All models listed have a
context of 1M, except where noted. `:batch` variants are cheaper, but an
interactive agent cannot use them.

**Quality is unknown for every model except Opus.** The skill was developed and
run with Claude Opus. None of the others have been tested on it. Prices come
from the API; the quality notes are the vendors' own positioning.

### Proprietary

| Model | $/M in | $/M out | $/M cache read | Note |
|---|---:|---:|---:|---|
| `anthropic/claude-opus-5.5` | 4.00 | 20.00 | 0.20 | reference: the model the skill was built with |
| `anthropic/claude-sonnet-5.5` | 2.00 | 10.00 | 0.10 | most likely to match Opus at half the price |
| `openai/gpt-6.2-sol` | 2.00 | 10.00 | 0.10 | mid/upper tier |
| `google/gemini-4-neon` | 3.00 | 15.00 | 0.15 | mid tier, coding/agentic |
| `google/gemini-4-hydrogen` | 1.50 | 7.50 | 0.075 | Google's efficient model for agentic workloads |
| `openai/gpt-6.1-terra` | 1.00 | 5.00 | 0.05 | mid tier, strong on screenshots |
| `anthropic/claude-haiku-5.5` | 0.10 | 0.50 | 0.01 | small; likely too weak for the judgment steps |

### Open weights (published on Hugging Face, can be self-hosted later)

| Model | $/M in | $/M out | $/M cache read | Note |
|---|---:|---:|---:|---|
| `mistralai/mistral-large-4-0` | 0.70 | 2.10 | 0.07 | 1T/52B-active MoE; EU vendor; likely good at German |
| `minimax/minimax-m4` | 0.80 | 3.10 | 0.05 | 2.7T/66B-active, agentic flagship |
| `z-ai/glm-5.4` | 1.40 | 4.40 | 0.26 | flagship with native vision |
| `moonshotai/kimi-k3.1-pro` | 0.25 | 8.10 | 0.18 | reasoning; costs come mostly from output |
| `stepfun/step-5` | 1.00 | 2.70 | 0.10 | 600B/27B-active, agentic |
| `nvidia/nemotron-3.5-super-vl` | 0.15 | 0.47 | 0.02 | 120B/12B-active; also `:free` |
| `qwen/qwen4-35b-a3b` | 0.024 | 0.144 | 0.001 | 35B/3B-active; runs locally (successor to the pass-2 Qwen); probably too small |

## 4. Cost estimate

**Per-article assumptions**, based on this repo's Claude Code sessions with the
skill loaded (24–46 turns, 1.3–3.5M cache-read tokens and 20–35k output tokens
per session) and on measured sizes:

- about 30 agent turns, with the context growing from about 15k to about 60k
  tokens → about **1.5M input tokens** per article
- with prompt caching, about 1.4M of these are cache reads and about 0.1M are
  new or cache-write tokens
- about **25k output tokens** (edit lists, commands, reasoning)
- corpus: 995 articles, minus 86 `|Meta=` articles = **909 articles**. The mean
  article is 17 KB, the median 11 KB, and Band02 has 125 articles.

| Model | $/article (cached) | $/100 articles | Corpus, cached | Corpus, **no** caching |
|---|---:|---:|---:|---:|
| claude-opus-5.5 | 1.28 | 128 | ~1,160 | ~5,900 |
| claude-sonnet-5.5 | 0.64 | 64 | ~580 | ~2,950 |
| gpt-6.2-sol | 0.64 | 64 | ~580 | ~2,950 |
| gemini-4-neon | 0.59 | 59 | ~540 | ~4,430 |
| gpt-6.1-terra | 0.32 | 32 | ~290 | ~1,480 |
| gemini-4-hydrogen | 0.30 | 30 | ~270 | ~2,220 |
| glm-5.4 | 0.61 | 61 | ~560 | ~2,010 |
| kimi-k3.1-pro | 0.48 | 48 | ~440 | ~530 |
| stepfun step-5 | 0.31 | 31 | ~280 | ~1,430 |
| minimax-m4 | 0.23 | 23 | ~210 | ~1,160 |
| mistral-large-4-0 | 0.22 | 22 | ~200 | ~1,000 |
| nemotron-3.5-super-vl | 0.05 | 5 | ~50 | ~215 |
| claude-haiku-5.5 | 0.04 | 4 | ~35 | ~150 |
| qwen4-35b-a3b | 0.01 | 1 | ~7 | ~36 |

All figures are in USD. How to read them:

- **Prompt caching is the biggest factor**, by a factor of 3–8. Cline sets
  cache breakpoints for Anthropic models, and OpenAI, Gemini and DeepSeek cache
  automatically. For the open-weight models, whether caching works depends on
  which provider OpenRouter routes to. Pin a provider that caches, and look at
  the cache columns of the first runs on the OpenRouter activity page.
- Treat the numbers as ±50 %. Long articles (p90 is 36 KB) and articles with
  many images or inscriptions cost 2–3× the median. Reasoning-heavy models
  produce more output than 25k tokens.
- The cost of failures is not included. A weaker model that needs re-runs, or
  manual fixing after a `check_preservation` FAIL, quickly loses its price
  advantage.

## 5. How to choose: test before running a band

`data/cleaned-with-skill-v2/Band02/` holds about 107 articles finished with
Opus. They make a ready-made reference set:

1. Pick 5–10 lemmas: short and long, with and without images, with inscriptions.
2. Run each candidate into its own target, for example
   `data/eval-openrouter/<model>/`.
3. Compare against the reference: `check_preservation.py` / `check_support.py`
   must print `[OK]`, then diff against the reference, then count `{{Entität}}`,
   `{{Inschrift}}` and `{{Abk}}`, then look at the report parts.
4. Spending: 10 articles × 3–4 models comes to roughly 10–30 USD.

Suggested first test: **Sonnet 5.5** (quality anchor), **Gemini 4 Hydrogen**
or **GPT-6.1 Terra** (cheap proprietary), **Mistral Large 4** and
**MiniMax M4** (cheap open weights).

## Sources

- OpenRouter models API: <https://openrouter.ai/api/v1/models>
- GitHub API: `cline/cline`, `RooCodeInc/Roo-Code`, `Kilo-Org/kilocode`; Open VSX API for the extension listings
- Roo Code shutdown: <https://www.morphllm.com/roo-code>, <https://agentscamp.com/guides/comparisons/cline-vs-kilo-code-vs-roo-code>
- Cline skills: <https://docs.cline.bot/customization/skills>, <https://cline.bot/blog/cline-3-48-0-skills-and-websearch-make-cline-smarter>
- Cline telemetry: <https://docs.cline.bot/more-info/telemetry>
- Kilo skills: <https://kilo.ai/docs/customize/skills>; Kilo changelog: <https://open-vsx.org/extension/kilocode/kilo-code/changes>
