# Model usage per case, in USD at API list price

*Written 2026-12-10 for `paper/TODO-ATC27.md` O13 (owner decision 2026-12-10: model usage in US dollars at the
public Anthropic API list price is a primary cost metric). Every number below comes from
[`model-cost.py`](model-cost.py) (Python 3 standard library only); none is typed by hand.*

The pipeline ran on a Claude subscription, not on the API, so nobody was billed these amounts. The figure is
what the same model calls would cost at the public per-token API price.

## How to run

```
python3 paper/model-cost/model-cost.py --until 2026-12-10T07:28:00Z            # tables to stdout
python3 paper/model-cost/model-cost.py --until 2026-12-10T07:28:00Z \
    --json out.json --cases-csv cases.csv --transcripts-csv transcripts.csv   # optional extra files
```

- `--projects-dir` (default `~/.claude/projects/-proj-misconfiguration-PG0-git-repos-Misconfiguration/`) is the
  Claude Code transcript folder. Files are opened read-only and read line by line; nothing is written there.
- `--repo` (default: two levels above the script) is where the case indexes are read; the output prints its commit.
  Attribution depends on the indexes, so a later checkout can attribute a few more transcripts (e.g. a case added
  to an index after its stage 2 ran).
- `--until` ignores API calls recorded after that time. The live transcript files only grow (sessions append),
  so `--until 2026-12-10T07:28:00Z` reproduces the frozen backup below. Without `--until` the live files are read
  as they are, which includes sessions still running.
- Run time about 6 s for the 715 files (≈ 0.7 GB).

**Frozen copy.** A backup of the transcript folder as of 2026-12-10 07:28 UTC is on pc26:
`/mydata/jingsong-backup/claude-transcripts-20261210T0728Z.tar.zst`
(sha256 `3c4af7ff005b93003354cea0731f05fbed12b3cba1d12fc808308b201491e1d0`; checksum as recorded by its maker,
not re-checked by the script). To rerun on it: extract it into an empty folder and pass that folder's
`-proj-misconfiguration-PG0-git-repos-Misconfiguration` directory as `--projects-dir`.

## What is counted

- **Unit:** one API response. Claude Code writes one JSONL record per content block of a response and repeats the
  same `message.usage` in each, so each `(message.id, requestId)` is counted once (checked on 2026-12-10: the
  repeated usage was identical in all 58,462 assistant records; 31,868 distinct calls up to the cutoff).
- **Tokens by type:** `input_tokens`, cache writes split by TTL from `usage.cache_creation`
  (`ephemeral_5m_input_tokens`, `ephemeral_1h_input_tokens`; any remainder, or no breakdown, is priced as 5-minute),
  `cache_read_input_tokens`, `output_tokens` (thinking tokens are part of output and billed as output).
- **Modifiers handled:** `usage.speed == "fast"` (fast-mode price), `usage.inference_geo == "us"` (×1.1),
  `server_tool_use.web_search_requests` ($10 per 1,000), Haiku 5.5's prompt-length tiers. In these transcripts
  every call is `speed: standard`, `inference_geo: global`, `service_tier: standard`, no web searches, and no
  advisor-tool iterations, so none of the modifiers changes a number today.
- `<synthetic>` records (23, client-side placeholders, zero usage) are not API calls and cost 0.

### Price table (USD per million tokens)

Source: <https://platform.claude.com/docs/en/about-claude/pricing>, "Model pricing" table, fetched 2026-12-10
(found through the `claude-api` skill's live-sources "Pricing" row). Claude API first-party list price,
standard tier, global routing. The same table is in the script (`PRICES`).

| Model id (as in the transcripts) | Input | Cache write 5 min | Cache write 1 h | Cache read (hit/refresh) | Output |
|---|---:|---:|---:|---:|---:|
| `claude-opus-5-5` | 4.00 | 5.00 | 8.00 | 0.20 | 20.00 |
| `claude-opus-4-8` | 5.00 | 6.25 | 10.00 | 0.50 | 25.00 |
| `claude-fable-5-2` | 8.00 | 10.00 | 16.00 | 0.20 | 40.00 |
| `claude-haiku-5-5`, prompt ≤ 100,000 tokens | 0.10 | 0.125 | 0.20 | 0.01 | 0.50 |
| `claude-haiku-5-5`, prompt > 100,000 tokens | 0.50 | 0.625 | 1.00 | 0.05 | 2.50 |

Haiku 5.5's prompt length is input + cache reads + cache writes of that one request (pricing page, "Long context
pricing"). Fast mode (not used here): Opus 5.5 $8 / $40, Fable 5.2 $16 / $80, with the cache multipliers on top.
**Unpriced models: none** — every model id in the transcripts has a list price.

**Check of the formula.** Claude Code writes its own running cost of a session process into some main transcripts
(`cost-state` records, same list prices). For session `3b3f5d8e` it says USD 0.5046648 and this script gives
USD 0.5046648. Over the 20 sessions that carry such a record, Claude Code's last values sum to USD 3,240.30 and
this script to USD 3,210.50 (−0.9%); the script is lower because some calls of the Claude Code process (e.g.
title generation, the permission classifier) are not written to the transcripts, and because a resumed process
can carry cost from before. So the transcript total is a slight lower bound.

## Attribution rule

Applied mechanically by `attribute()` in the script, to every sub-agent transcript
(`<session>/subagents/agent-<id>.jsonl`; its `agent-<id>.meta.json` holds the `description` the coordinator gave
in the same Agent tool call as the prompt). All calls in a main-session file `<session>.jsonl` are
**orchestration overhead** and are reported separately, not spread over cases.

**Case identities** come from the repository:

- Phase 1 (`experiments/capacity-enforcement-exp/<system>/stage3-ai-deep-read/[<person>/]_INDEX.md`): a case is a
  case file `cases/<stem>.md`; the index's "Queue order" column maps order numbers to stems (Hadoop and HBase).
  Case files present in `cases/` but not yet in the index count too.
- Phase 2 (`experiments/OOM-exp/<system>/cases/_INDEX.md`): a case is the ID in the parentheses of the "Case"
  column (B1, U18, R6-V, …; a row without an ID uses its folder name), its folder from the "Link" column, the
  former ID it was "renamed from", and the OC candidate it was made "from" (`from hadoop:OC-251`, or Cassandra's
  "B13, OC-57"; an OC number claimed by two cases is not used). Case folders on disk that the index does not list
  yet count as cases named `folder:<name>`.

**Steps, first match wins:**

1. A prompt that points to the CodeQL ablation kit (`ablation-codeql`) is excluded (not a pipeline unit).
2. **Stage** from the description (case-insensitive regex, in this order): `^S5` / `triage` / `clue` → P1 stage 5;
   `3-b` / `client check|trigger` → P2 3-b; `3-a` / `JIRA check` → P2 3-a; `banding` / `anchor` → P1 stage 2;
   `stage 1` / `design` → P2 stage 1; `stage 2` / `verify` → P2 stage 2; `stage 3` / `deep read` → P1 stage 3;
   `stage 4` / `order N attempt` → P1 stage 4. No match → no pipeline stage.
3. **System**: the first of cassandra / hadoop / hbase named in the description, else the first named in the first
   user prompt (the Java package `org.apache.hadoop` is ignored, because HBase source paths contain it). No name →
   all three systems are searched.
4. **Case**: the cases of that phase and system named in the **description**; if none, those named in the **first
   user prompt**. "Named" means, strongest first: the case folder / case-file name appears; otherwise an ID, former
   ID, `OC-N` / `system:OC-N` of the case, or a phase-1 `order N` / `/oN/` work path appears. Exactly one case →
   **attributed** to (phase, system, stage, case). Several → **shared / unattributed** ("several cases"); none →
   **shared / unattributed** ("no case").
5. Two narrowings: a transcript with no pipeline stage, and a coordinator sub-agent (prompt begins
   "You coordinate"), is attributed only if its **description** names exactly one case. A transcript with no
   pipeline stage that is attributed goes to the stage "other (case-specific)" (report drafts, Kerberos arms,
   production-incident searches, default-heap re-runs, per-case coordinators); it is shown but not summed into the
   pipeline cost per case.

**Pipeline stages** (summed per case in the second table): phase 1 = stage 3 deep read + stage 4 runtime
verification; phase 2 = stage 1 design, stage 2 verification, 3-a JIRA check (`stage3-jira-check/<ID>.md`),
3-b client trigger (`stage3b-client-trigger/<ID>.md`). Phase-1 stages 2 and 5 are shown when transcripts exist.
"USD per case" in a stage = sum over that case's transcripts in that stage (retries and attempts included); median
and p90 use linear interpolation between order statistics (as numpy's default).

The rule uses the description as well as the first prompt because many prompts only point to a brief file
outside the transcripts ("Your full instructions are in …/PROMPT.txt"), and the description is the coordinator's
label for the same call.

## Output on 2026-12-10 (`--until 2026-12-10T07:28:00Z`, repo commit 150a98274)

Headline: **USD 3,500.58** of model usage at API list price in all saved transcripts (31,868 calls). Of it,
**75.1 % is attributed to a case** (71.1 % to a pipeline stage of a case, 4.1 % to case-specific extra work),
17.8 % is shared / unattributed sub-agent work and 7.1 % is orchestration (main sessions).

```
# Model cost at API list price — 29 main sessions, 686 sub-agent transcripts
Transcripts: /users/jason92/.claude/projects/-proj-misconfiguration-PG0-git-repos-Misconfiguration (API calls up to 2026-12-10T07:28:00Z)
Case indexes: /proj/misconfiguration-PG0/git-repos/Misconfiguration at commit 150a98274 (plus its working tree)
Time span of records: 2026-12-07T02:48:06.461Z .. 2026-12-10T07:51:02.899Z
Prices: https://platform.claude.com/docs/en/about-claude/pricing (Model pricing table; fetched 2026-12-10)
```

(The time span shows the latest record in the files; calls after the `--until` time are not counted.)

### By model

| Model | API calls | Input (M) | Cache write 5m (M) | Cache write 1h (M) | Cache read (M) | Output (M) | USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| claude-opus-5-5 | 31,779 | 0.07 | 333.72 | 11.07 | 5112.54 | 35.82 | 3,496.33 |
| claude-fable-5-2 | 7 | 0.00 | 0.00 | 0.11 | 0.44 | 0.00 | 1.98 |
| claude-opus-4-8 | 9 | 0.00 | 0.00 | 0.12 | 0.96 | 0.01 | 1.96 |
| claude-haiku-5-5 | 50 | 0.00 | 0.75 | 0.00 | 1.69 | 0.07 | 0.31 |
| <synthetic> | 23 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| **all** | 31,868 | 0.07 | 334.47 | 11.31 | 5115.63 | 35.90 | **3,500.58** |

Unpriced models: none.

### Headline split

| Bucket | Transcripts | USD | Share of all USD |
|---|---:|---:|---:|
| attributed | 351 | 2,629.78 | 75.1% |
| unattributed | 330 | 622.08 | 17.8% |
| orchestration | 29 | 248.72 | 7.1% |
| total | 710 | 3,500.58 | 100.0% |

(710 = 29 main + 681 sub-agent files with calls before the cutoff; 5 sub-agent files started later.)

### Attributed: per phase × system × stage

| Phase | System | Stage | Transcripts | Cases | USD | Median USD/case | p90 USD/case | Input (M) | Cache write 5m (M) | Cache write 1h (M) | Cache read (M) | Output (M) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P1 | hbase | 3 deep read | 112 | 112 | 255.11 | 2.24 | 2.97 | 0.01 | 13.07 | 0.00 | 413.25 | 5.35 |
| P1 | hbase | 4 runtime verification | 83 | 81 | 876.41 | 9.39 | 15.92 | 0.01 | 72.49 | 0.00 | 1538.59 | 10.31 |
| P2 | cassandra | 1 design | 3 | 3 | 20.16 | 7.31 | 7.83 | 0.00 | 0.96 | 0.00 | 44.59 | 0.32 |
| P2 | cassandra | 2 verification | 3 | 3 | 56.58 | 14.09 | 28.82 | 0.00 | 8.02 | 0.00 | 52.23 | 0.30 |
| P2 | cassandra | 3-a JIRA check | 3 | 3 | 8.94 | 3.00 | 3.07 | 0.00 | 0.53 | 0.00 | 19.79 | 0.12 |
| P2 | cassandra | 3-b client trigger | 3 | 3 | 7.65 | 2.46 | 2.83 | 0.00 | 0.48 | 0.00 | 15.00 | 0.11 |
| P2 | cassandra | other (case-specific) | 18 | 16 | 65.89 | 1.70 | 10.15 | 0.00 | 6.99 | 0.00 | 93.71 | 0.61 |
| P2 | hadoop | 1 design | 8 | 8 | 49.48 | 6.54 | 7.40 | 0.00 | 2.37 | 0.00 | 101.53 | 0.87 |
| P2 | hadoop | 2 verification | 15 | 15 | 579.30 | 38.39 | 53.15 | 0.00 | 91.54 | 0.00 | 412.74 | 1.95 |
| P2 | hadoop | 3-a JIRA check | 17 | 17 | 45.35 | 2.58 | 3.32 | 0.00 | 2.82 | 0.00 | 96.34 | 0.60 |
| P2 | hadoop | 3-b client trigger | 18 | 17 | 40.63 | 2.08 | 3.48 | 0.00 | 2.75 | 0.00 | 78.84 | 0.55 |
| P2 | hadoop | other (case-specific) | 20 | 11 | 72.61 | 1.54 | 15.64 | 0.00 | 6.06 | 0.00 | 128.35 | 0.83 |
| P2 | hbase | 1 design | 11 | 11 | 68.25 | 6.20 | 7.31 | 0.00 | 3.17 | 0.00 | 138.83 | 1.23 |
| P2 | hbase | 2 verification | 12 | 12 | 410.57 | 35.74 | 58.52 | 0.00 | 62.19 | 0.00 | 335.84 | 1.62 |
| P2 | hbase | 3-a JIRA check | 10 | 10 | 32.95 | 3.43 | 4.01 | 0.00 | 1.84 | 0.00 | 79.68 | 0.39 |
| P2 | hbase | 3-b client trigger | 12 | 10 | 36.13 | 2.94 | 7.22 | 0.00 | 2.41 | 0.00 | 69.33 | 0.51 |
| P2 | hbase | other (case-specific) | 3 | 3 | 3.76 | 1.33 | 1.35 | 0.00 | 0.34 | 0.00 | 5.78 | 0.05 |

No transcript of phase-1 Cassandra or Hadoop stage 3/4 exists (that work predates the transcripts, see Coverage).

### Pipeline stages summed per case

| Phase | System | Cases | Cases with all stages in transcripts | USD | Median USD/case | p90 USD/case | Median USD/case (all-stage cases) |
|---|---|---:|---:|---:|---:|---:|---:|
| P1 | hbase | 112 | 81 | 1,131.51 | 10.26 | 17.37 | 12.02 |
| P2 | cassandra | 3 | 3 | 93.34 | 24.34 | 41.34 | 24.34 |
| P2 | hadoop | 17 | 8 | 714.77 | 47.21 | 64.95 | 52.66 |
| P2 | hbase | 12 | 10 | 547.90 | 47.83 | 72.60 | 50.54 |

"Cases with all stages" = cases with a transcript in every pipeline stage of the phase; for the others an earlier
stage ran before the transcripts begin (or a later stage has not run yet), so their sum is partial.

### Shared / unattributed sub-agent transcripts

| Reason | Stage label | Transcripts | USD |
|---|---|---:|---:|
| no case | P1 / 5 OOM clue find | 246 | 351.13 |
| no case | P1 / 4 runtime verification | 2 | 96.85 |
| no case | no pipeline stage | 50 | 73.92 |
| excluded (ablation) | no pipeline stage | 18 | 40.01 |
| several cases | P2 / 3-b client trigger | 2 | 21.39 |
| no case | P1 / 2 AI preprocessing | 7 | 16.88 |
| no case | P2 / 3-b client trigger | 3 | 8.42 |
| no case | P2 / 1 design | 1 | 7.37 |
| several cases | P2 / 1 design | 1 | 6.10 |

- P1 stage 5 (HBase OOM clue find: 236 "S5 HBase read" units, 9 triage / merge units, 1 coordinator): the prompt says only
  "Your whole task is in …/s5-hbase/prompts/69A.txt"; the case file is named inside that brief, not in the
  transcript, so the rule cannot attribute it.
- P1 stage 4, USD 94.56: the coordinator of the first HBase stage-4 run ("You coordinate … starting from queue
  order 1"), which ran many cases; the other is the stage-4 node build.
- No pipeline stage: paper reading and related-work searches, CFP fetches, security-policy reads, cross-case
  analyses (verdict counts, client-type judging), report drafts covering several cases.

The script also prints a per-session table (orchestration USD and attributed / shared sub-agent USD for each of the
29 sessions) and the `cost-state` cross-check above.

## Coverage and caveats

- **The transcripts cover only the last 3.5 days of the project.** The earliest record is 2026-12-07 02:48 UTC
  (2026-12-06 21:48 EST); the first commits are 2026-04-14 (`d52158178 init commit: codebase`), and 533 of the 726
  commits (73 %) predate the first transcript. Monthly commits: 2026-04 16, 09 135, 10 147, 11 175, 12 253.
  So everything before 2026-12-06 evening has no model-usage record on this machine:
  all of phase 1 for Cassandra (344 stage-3 case files) and Hadoop (66), phase-1 stages 1–2 for all systems,
  most of phase 2 for Cassandra (only U18, B30, B31 have stage 1–3 transcripts) and the Hadoop phase-2 work from
  2026-11-03 to 2026-12-06 (of the 17 Hadoop cases seen, 9 have no stage-1 transcript and C5, U3 no stage-2 one
  either; the other Hadoop cases of the index, e.g. C1, U2, have none). Only HBase phase 1 (stage-3 case files from
  2026-12-07) and HBase phase 2 (case folders from 2026-12-08) lie wholly inside the window.
- **Other machines and people.** Only this node's transcript folder for this repository path is read. Work run
  from another node, another user (e.g. Yang's Hadoop queue), another checkout path, or claude.ai is not included.
  Why no earlier transcript is in this folder is not recorded here; `~/.claude/projects/` holds only this one
  project folder.
- **Remote nodes don't matter for cost.** Stage-2 / stage-4 agents run on the session node and only drive the
  pc nodes over ssh, so their model calls are in these transcripts.
- **Lower bound.** Calls Claude Code makes outside the transcript (see the cost-state check, about 1 %) are missing.
- **Rule limits.** A stage label comes from a short description; a wrong label moves a transcript between stages
  but not between cases. Prompts that list other cases for context are resolved by the description first; when
  both name several cases the transcript goes to shared. Phase-1 stage 4 per-case figures include retries
  ("order N attempt 2"). Per-case coordinators of phase 2 ("You coordinate an OOM-exp phase-2 case … OC-268")
  are in "other (case-specific)", not in a pipeline stage.
- **Live files.** Sessions keep appending (this one included); runs without `--until` give larger numbers. The
  attribution also reads the current case indexes, so re-running on a later commit can move a few transcripts
  from "no case" to a case (e.g. HBase U12, whose case folder is not in the index yet, is attributed by its folder).
- The amounts are at list price for the first-party Claude API; no subscription, batch, or negotiated discount.
