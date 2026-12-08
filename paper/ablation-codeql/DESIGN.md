# CodeQL-preprocessing ablation — design

**Frozen 2026-12-07, before any run.** Approved to start by the owner on 2026-12-07
([`../PAPER-PLAN.md`](../PAPER-PLAN.md) §4, "CodeQL-preprocessing ablation"). Target venue ATC '27 (paper due
2027-01-19), so the full run must fit in about one week. Anything changed after the freeze goes in §12
(Amendments), dated, and never silently into the sections above it. The frozen prompts are in
[`prompts/`](prompts/) (hashes in §12.1). The pilot is reported in
[`pilot-2026-12-08.md`](pilot-2026-12-08.md); the only measured numbers here are the pilot figures quoted in the
owner decisions (§11, updated 2026-12-08).

## 1. The question

PAPER-PLAN §6.0 makes the pipeline a *supporting* contribution that "earns credit through measured claims";
claim (2) is "CodeQL preprocessing + banding — token/search-space reduction, proven by ablation". This
experiment answers, for a fixed piece of source code:

1. **Accuracy.** Does the pipeline (CodeQL units → stage-2 banding → stage-3 deep read) find as many of the real
   capacity checks as an agent that reads the source itself, and are its estimates as often right?
2. **Cost.** What does each approach spend (agents, tokens, wall-clock) per real capacity check found, and how
   does that scale from one subsystem to the whole system?

Recall of the pipeline is otherwise out of scope (PAPER-PLAN §6.1); this experiment produces a *scoped, pooled*
recall for three subsystems, which also serves the §4 "local recall" item if the owner accepts a Hadoop scope for
it (§11, D5).

## 2. Conditions

Every condition uses the **same model** (the session model, `claude-opus-5-5`), fresh agents with no shared
context, and the **same source copy outside the repository** (`~/hadoop-3.4.2/`, `rel/release-3.4.2`; agents are
told not to read `/proj/`). Agents never see a case file, a stage-2 band or reason, a stage-4 result, or another
condition's output.

| | Condition | Finds places by | Judges each place by | Output per place |
|---|---|---|---|---|
| **(a)** | **Full pipeline** | stage-1 CodeQL units in the scope, stage-2 bands A–C only (band D is not read, as in the pipeline) | one fresh **stage-3 autonomous agent per unit** (Hadoop playbook + template, unchanged), target = the unit's `file:line` | full stage-3 case file |
| **(b)** | **No CodeQL, no banding** | **b1:** one fresh agent per scope, given only the scope directory and [`prompts/B1-BRIEF.md`](prompts/B1-BRIEF.md): read every file, list every place where a memory/disk constraint is enforced or a capacity set from one, with a short trace and an estimate ([`prompts/B1-TEMPLATE.md`](prompts/B1-TEMPLATE.md) = the stage-3 header + section A) | **b2:** one fresh **stage-3 autonomous agent per b1 entry**, exactly as in (a), target = the entry's `file:line` | b1 entry, then a full stage-3 case file |
| **(c)** | **CodeQL without banding** (optional) | stage-1 units in the scope, **all bands** | as (a) | as (a) |

Notes on the conditions:

- **(a) = what the pipeline does.** The Hadoop A–C queue has read only orders 1–65 (band A), so for each scope
  (a) is **completed**: every in-scope A–C unit without a case file gets one, by the procedure of
  `hadoop/PROCEDURE.md` step 3 (helper and verdict units: the comparison line found with `grep -n`), anchors
  included (the pipeline on a new system reads them as band A). The completion case files are written under
  this folder, **not** filed into the experiment or Jingsong's queue (queue order is never skipped there).
- **(a′) re-run of the existing in-scope cases.** The 8 in-scope case files written 2026-11-24/12-05 are re-run
  under this design's prompt, so every (a) judgment in the comparison comes from the same model, prompt shell and
  week. The existing files give a free **test–retest** figure for stage 3. The comparison uses (a′); the
  existing files are reported beside it.
- **(b) is split in two on purpose.** b1 is the ablation proper: the agent must find the places without
  CodeQL and judge them. b2 gives (b) the same judge and the same deliverable (a case file with a two-tier
  test design that stage 4 can run) as (a), so the cost comparison is deliverable for deliverable and the estimate
  comparison is judge for judge. b1's own estimates are reported too (a cheap "single-agent" variant).
- **b1 is run twice per scope** (replicas r1, r2, independent). b2 runs on **r1's entries only** (r1 is "the"
  condition-(b) run); r2 measures how much a single discovery run varies. Both replicas feed the reference set.
- **(c) splits into a free part and a paid part.** (c1) **computed**: from (a)'s per-unit outcomes and the
  band of every reference item's units, the expected recall if stage 3 read the same number of units as (a)
  but chosen at random from all bands (§5.4). (c2) **run**: stage 3 on every band-D unit of the smallest scope
  (monitor, 14 units). (c1) shows what banding's ordering buys; (c2) checks (c1)'s assumption and finds items
  hidden in band D.

## 3. Scope

**Rule** (applied 2026-12-07 with [`tools/scope_units.py`](tools/scope_units.py)): Hadoop packages (one source
directory, recursive) that (i) already have at least one stage-3 case **with a stage-4 outcome**, (ii) have at most
about 6,000 lines of Java, so one b1 agent can read all of it, and (iii) come from three different projects (HDFS,
MapReduce, YARN). Among the packages that pass, the ones with the most stage-4 outcomes were taken.

| Scope | Directory under `systems/hadoop/source/` | Files / LOC | Units (A / B / C / D) | A–C units, read by stage 3 | Stage-4 outcomes in scope |
|---|---|---|---|---|---|
| **S-nfs3** (HDFS NFS gateway) — **pilot** | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3` | 13 / 5,956 | 165 (7 / 3 / 14 / 141) | 24, read 5 (orders 14–18) | 5: TP 5 |
| **S-shuffle** (MapReduce reduce-side shuffle and merge) | `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce` | 20 / 4,097 | 142 (6 / 2 / 13 / 121) | 21 (incl. 2 anchors), read 1 (order 54) | 1: weak FN |
| **S-monitor** (YARN NodeManager container monitor) | `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/monitor` | 8 / 1,791 | 25 (5 / 5 / 1 / 14) | 11, read 2 (orders 63–64) | 2: TP 2 |
| **Total** | | 41 / 11,844 | 332 (18 / 10 / 28 / 276) | 56, read 8 | 8 |

Why Hadoop and not the alternatives:

- **Hadoop's (a) is homogeneous**: one playbook (unchanged since 2026-11-17), one template, one model, autonomous
  agents only, all stage-4-run. Cassandra's (a) mixes guided and autonomous agents, a non-config agent, an advisor
  run, write-ups and judged-without-write-up sets from September to November, so a Cassandra subsystem would
  compare (b) against several pipelines at once.
- **HBase is not cheaper**: band A is read (112 cases) but B and C are not, and no stage-4 run exists yet, so it
  has no precision data and needs as much completion as Hadoop.
- **A scope is a directory**, so its boundary is mechanical and the same for every condition. A unit is in scope
  when its file is (helper units: when any call site is, as stage 2 scoped them; verdict units: when any use site
  is). Only places **in the scope's files** count for any condition; a stage-3 agent that moves from an in-scope
  unit to a check outside the scope contributes nothing to that scope (counted and reported).
- The pilot scope is S-nfs3: the richest existing (a) record (5 stage-4 true positives) at a size one agent can
  read. Its pilot outputs count for the full run unless an amendment changes the (b) prompts.

## 4. What is counted: the capacity-check item

- **Item** = one constraint compared (or capacity set) in one method, in the scope's files: key
  `<constraint>@<Class.method>` (definition in [`prompts/ADJUDICATOR-BRIEF.md`](prompts/ADJUDICATOR-BRIEF.md)).
  This is the granularity of a stage-3 case stem (`constraint-function-operand`) without the operand, and the
  granularity b1 is told to report at. Two comparisons of one constraint in one method are one item.
- **A capacity check** passes Rule 1 (the limit is a capacity) and Rule 2 (it bounds memory or disk) of
  `capacity-enforcement-exp/README.md` §3.4–3.5, in any form of §3.7.2; a capacity-set place with no enforcing
  comparison in the scope is its own item. **Rule 3 (does the verdict really withhold?) is not part of being an
  item** — that is what the estimate predicts and stage 4 measures.
- **Claims.** Every condition's output is reduced to claims `(file:line, Class.method, constraint)`:
  one per (a)/(a′)/(c2)/b2 case file (the check the case is about, as the agent reports it back or as its A3
  link and stem name it) and one per b1 index row. Claims are normalized to these three fields only, by a script
  or by hand without changing them, so wording does not reveal the condition.
- **Reference set R** (per scope) = the items that blind adjudication (§6) rules `check`, pooled over all
  conditions and both b1 replicas. A claim ruled `not-a-check` is a *false find* of its condition. R is a pooled
  reference: an item no condition found is not in it (§9).

## 5. Measures

### 5.1 Recall (primary)

`recall(X) = |items(X) ∩ R| / |R|`, per scope and pooled over the three scopes, for X = (a′), (a) existing ∪
completion, b1-r1, b1-r2, b1-r1 ∪ b1-r2, b2 (= b1-r1's entries as judged by stage 3; an entry b2 moves to another
check counts for the check it ends on), (c2) on S-monitor. Reported with the full per-item table (item × condition
found / not), because with tens of items the table, not the percentage, is the evidence.

### 5.2 False finds and estimate accuracy

- **False-find rate** of X = claims ruled `not-a-check` / all claims of X. For (a) this is the share of read
  units that were not capacity checks — the cost of reading what banding let through.
- **Estimate accuracy against stage 4.** For every item with an existing stage-4 outcome whose effect is settled
  (`caps` / `does not cap`; weak classes count in their direction; `undetermined` outcomes are left out), each
  condition's estimate for that item is right or wrong (`positive` ↔ `caps`, `negative` ↔ `does not cap`; an
  `undetermined` estimate counts as `negative`, rule of 2026-12-07). Reported as counts per condition — positive
  estimates right/total and negative estimates right/total — not as rates: the three scopes hold 8 stage-4
  outcomes, all from (a).
- **Agreement where there is no stage 4.** For items found by two conditions, the estimate agreement (count and
  Cohen's κ) between (a′) and b2, and between b1 and b2 (how much the deep read changes b1's call). Stage-3
  test–retest: (a′) vs the existing files.

### 5.3 Cost

Per agent, from the Agent tool's own usage report: **total tokens**, **tool calls**, **duration**. Per condition
and scope: number of agents, tokens, agent-minutes, and elapsed wall-clock at the fixed concurrency (§7).
Derived: **tokens per item found** (`tokens(X) / |items(X) ∩ R|`) and **agents per item found**.
The pipeline's shared costs are prorated by the scope's share of units: CodeQL (database build + queries,
CPU-minutes, no tokens) and stage-2 banding (tokens; for Hadoop not recorded, so taken from HBase's measured
1.39 M tokens for 10,441 units, `hbase/portability-log.md`). These are small next to stage 3; they are reported
so the comparison is complete.

**Whole-system projection** (the scaling claim): (a) = CodeQL + banding of all 19,674 units + stage 3 on all 1,746
A–C units; (b) = b1 per kLOC × 1,397 kLOC (the four core projects, 6,754 files) + b2 per b1 entry × projected
entries; both at the measured per-agent means, with the measured recall attached.

### 5.4 Diagnostics (free, no agents)

- **Where the pipeline lost each item it missed**: for each item of R not found by (a), is there a stage-1 unit in
  its method (`tools/item_units.py`, written with the pilot analysis: units in the same file whose CSV row has the
  same `declaringType` and `method`)? If not → **CodeQL miss**; if only band-D units → **banding miss**; if an
  A–C unit was read and its case is about something else or ruled the place not a check → **stage-3 miss**.
- **(c1) equal-budget random order**: with `N` units in scope, `k` = A–C units read by (a), and `m_i` units mapped
  to item `i`, the expected number of items covered by reading `k` random units is
  `Σ_i h_i · (1 − C(N−m_i, k) / C(N, k))`, where `h_i` is the rate at which reading a unit mapped to an item yields
  that item, measured on (a)'s reads. Compared with (a)'s actual count, this is what banding's order is worth at
  equal cost.

## 6. Fairness controls

1. **Same model** for every agent in every condition and the adjudicators (`claude-opus-5-5`); the existing (a)
   files are kept only as a test–retest reference (§2, (a′)).
2. **Same judge and template.** (a), (a′), b2 and (c2) all use the Hadoop stage-3 autonomous playbook and template,
   unchanged (hashes §12.1), and the same prompt shell ([`prompts/STAGE3-PROMPT.txt`](prompts/STAGE3-PROMPT.txt),
   the HBase/Hadoop stage-3 prompt with paths changed and the check's `file:line` added to the reply). b1's brief
   is the same playbook's goal, sources, method and estimate text, word for word where it applies; its template is
   the same header and section A.
3. **Same information.** Every agent gets only its target or scope, works in the source copy outside the
   repository, and is told not to read `/proj/`. No agent sees a band, a reason, another case, a stage-4 result or
   another condition. b2 agents get only a `file:line`, never b1's text.
4. **Blind adjudication.** Two fresh adjudicators per scope, each with [`prompts/ADJUDICATOR-BRIEF.md`](prompts/ADJUDICATOR-BRIEF.md),
   the source copy and the scope's claims as `claim_id,file:line,Class.method,constraint` in a random order with
   random ids; no condition, estimate or text. Where the two differ (verdict, or item key), a third fresh
   adjudicator gets the claim and both rulings (still blind) and decides; every such case is listed. The mapping of
   claim ids to conditions is kept by the orchestrating session and opened only after the rulings are final.
5. **Same concurrency and environment**: at most 4 agents at a time in the full run (6 in the pilot), on one local
   node, no node work, no build.
6. **Pre-registered analysis.** Sections 4–5 are fixed now; the analysis is computed by script from the claim and
   adjudication files, and a measure not listed here is reported as exploratory.

## 7. Procedure (full run)

Kit outside the repository, once per node: `~/ablation-codeql/kit/` holds copies of the Hadoop
`playbook-autonomous.md` and `_TEMPLATE-autonomous.md` and of `prompts/`; agents write to
`~/ablation-codeql/out/<scope>/<condition>/...`; the orchestrating session copies outputs into this folder.

1. **Units.** `tools/scope_units.py <dir> --csv > run/<scope>/units.csv` for each scope.
2. **(b) first** (so no (a) output exists on disk while b1 runs): b1-r1 and b1-r2 per scope (6 agents), then b2 on
   r1's entries.
3. **(a) completion and (a′):** one stage-3 agent per in-scope A–C unit (48 completion + 8 re-runs = 56 agents).
4. **(c2)** on S-monitor's 14 band-D units, if the owner keeps it (§11).
5. **Claims**: `run/<scope>/claims-keyed.csv` (claim id → condition, agent, source file) and the blind
   `run/<scope>/claims.csv`.
6. **Adjudication**: two adjudicators per scope, then the third on disagreements.
7. **Analysis**: `tools/analyze.py` (written after the pilot from the pilot's files) → `results.md`.
8. Every agent gets a row in `run/runs.csv`:
   `run_id,date,scope,condition,step,target,agent_type,tokens,tool_uses,duration_s,output,notes`.

If a usage-limit pause hits, stop after the agents in flight and record the state in [`progress.md`](progress.md).

## 8. What the results would mean (stated before the run)

| Outcome | Reading for the paper |
|---|---|
| recall (a′) ≥ recall (b), and tokens per item (a) ≤ (b) | CodeQL + banding is both more complete and cheaper: claim (2) of §6.0 holds as stated. |
| recall (a′) ≈ (b), (a) cheaper per item | The pipeline buys cost, not recall: claim (2) as "search-space and token reduction at equal recall". |
| recall (b) > (a′) | The paper reports the pipeline's misses by cause (§5.4: CodeQL blind spot, band D, stage-3) and states the recall cost honestly; the scaling projection (§5.3) is the argument for the pipeline at system scale. |
| (b) cheaper per item at subsystem scale | Expected if subsystems are small: b1 reads a few kLOC once. The claim then rests on the whole-system projection and on b1's recall variance between replicas (r1 vs r2). |
| b1 estimates much less often right than b2 | The deep read, not the discovery, carries accuracy; reported as a design argument for stage 3. |

## 9. Threats to validity

- **Pooled recall.** R holds only items some condition found; an item every condition missed is invisible. A
  human hand-enumeration of S-monitor (1.8 kLOC, one main class) would give one absolute recall (§11, D5).
- **Scope selection favours (a).** Scopes were chosen where the pipeline already has stage-4 cases, i.e. where
  banding put something in band A. The rule is stated (§3), and the per-item table shows what (b) finds that
  the pipeline ranked low.
- **Small numbers.** About 8 stage-4 outcomes and, expected, 20–50 items in R. Report counts and the per-item
  table; avoid rates with three significant digits.
- **Same-model adjudication.** The adjudicators share the agents' model and may share their notion of a
  capacity check; the third-adjudicator rule and the listed disagreements make that visible, and the owner can
  spot-check any ruling.
- **b1 knows its boundary, (a) does not.** A stage-3 agent may move out of scope; such moves are counted.
- **Granularity.** One b1 entry may cover what CodeQL splits into several units; the item key (constraint ×
  method) absorbs most of this, and the adjudicator resolves the rest.
- **Banding cost borrowed from HBase.** Hadoop's banding tokens were not recorded; the HBase rate is used and
  marked.

## 10. Cost model (prior; the pilot replaces the guesses)

Per-agent means from earlier logs: stage-3 autonomous agent ≈ 0.14–0.17 M tokens, 5–10 min
(`hbase/portability-log.md`, 124 agents); banding ≈ 133 tokens per unit. b1 and adjudication costs are unknown
before the pilot.

| Work | Agents | Tokens (prior) |
|---|---|---|
| (a) completion 48 + (a′) 8 | 56 | ≈ 8.4 M |
| b1, 2 replicas × 3 scopes | 6 | pilot |
| b2 on r1's entries | ≈ 30–45 | ≈ 4.5–6.8 M |
| Adjudication, 2 per scope + third | 6–9 | pilot |
| (c2) S-monitor band D | 14 | ≈ 2.1 M |
| **Total** | **≈ 80–130** | **≈ 17–20 M + pilot terms** |

At ≤ 4 agents at once and the 5-hour usage window (≈ 9 M subagent tokens in an hour hit it on 2026-11-24,
`HANDOFF.md`), this is two to three working days of agent time.

## 11. Owner decisions

D3, D6, D7 and D8 were updated or added on 2026-12-08 from the pilot; the method sections above are unchanged.

| # | Decision | Recommendation |
|---|---|---|
| D1 | **Scope** | The three Hadoop scopes of §3 (S-nfs3, S-shuffle, S-monitor). Not Cassandra (heterogeneous (a)), not HBase (no stage 4). |
| D2 | **Conditions** | (a) completed + (a′) re-runs, (b) = b1 ×2 + b2, (c1) computed. **(c2) yes** on S-monitor only (14 agents); skip (c2) on the other scopes (262 band-D units ≈ 40 M tokens). |
| D3 | **Budget** | Cap the remaining work at **17.5 M tokens** (pilot estimate 14.0 M with (c2), 11.9 M without, + 25 %; `pilot-2026-12-08.md` §5), ≈ 95 agents, ≤ 4 at once, ≈ 1.5–2 days; stop and report if exceeded. |
| D4 | **Where (a)'s completion files go** | Keep them in this folder only. They are valid stage-3 case files, but filing them would take units out of Jingsong's queue order; the owner may import them later. |
| D5 | **Absolute recall** | Optional: the owner (or Yang/Jingsong) hand-enumerates S-monitor's capacity checks before seeing R (≈ 2 h). It also serves PAPER-PLAN §4's "local recall" item on Hadoop instead of Cassandra memtable. |
| D6 | **Stage 4 for disagreements** | *Revised after the pilot:* the pilot's stage-4 items were all `caps` and every condition got them right, so precision cannot discriminate without new runs. Recommend **≤ 4 targeted stage-4 runs** on items where conditions disagree or that only (b) found (pilot candidates: `RpcCallCache` maxEntries, `DEFAULT_DFS_CLIENT_CACHE_SIZE`), on Jingsong's stage-4 nodes, if a node day is free. |
| D7 | **CodeQL relocated-library gap** (found by the pilot) | Stage 1 misses every Guava `CacheBuilder` bound in Hadoop (relocated to `org.apache.hadoop.thirdparty`; 0 `maximumSize` rows) and HBase (`org.apache.hbase.thirdparty`). **Do not fix before the ablation** — (a) is the pipeline as it was run — but fix it right after (match the type by simple name or add the relocated packages) and report the gap and the fix in the paper. |
| D8 | **Framing if (b) wins at subsystem scale** (pilot: (b) 8/8 at 266 k tokens per item vs (a) ≤ 5/8 at ≥ 713 k) | Decide now how the paper uses the result: recommend reporting it honestly as "CodeQL + banding pays off only at whole-system scale; a per-subsystem source-reading agent is a strong discovery baseline", and promoting **b1-only** (one agent per subsystem, 26 k tokens per item) to a named condition in the results. |

## 12. Amendments

- **2026-12-07 23:12, before the first run.** Added `prompts/B1-PROMPT.txt`, the b1 prompt shell, which the freeze
  left out (b1's instruction is the frozen brief; the shell only names the brief, template, working directory,
  scope and output path, in the form of `STAGE3-PROMPT.txt`). No method change.
- **2026-12-08, after the pilot (no method change).** (1) Identical normalized claims from several conditions are
  merged into one claim id that lists all its sources (`claims-keyed.csv`); scoring expands the sources. (2) Scope rule
  clarified: an item is in scope when any of its claims is placed in the scope's files (a capacity set in scope and
  compared outside it, such as `RpcCallCache`, counts). (3) The adjudicator prompt shell is now
  `prompts/ADJ-PROMPT.txt` (sha256 `6ad63d1cf5d0b52c9c09c31aa54ca51fb4e4327cf679bce35b65d53e7a6d8c08`); the pilot's
  adjudicator 1 ran without its last restriction line, adjudicator 2 with it. (4) `tools/analyze.py` written from
  the pilot's files (sha256 `56ed54913e01fa4b12656930c85d486e089aeb1e197ff5ee214799065976ba50`). (5) §10's prior is
  replaced by `pilot-2026-12-08.md` §5. S-nfs3's pilot outputs count for the full run.

### 12.1 Frozen inputs (sha256, 2026-12-07)

| File | sha256 |
|---|---|
| `prompts/B1-BRIEF.md` | `653171db0b0d6fa2709f44e9013bd13f724753e4ea9fb6885b9b162c39bbef64` |
| `prompts/B1-TEMPLATE.md` | `a49f013cdf10b0c6c47015866d1a5b45cdc333891fe4f612e7ed68ba89c13189` |
| `prompts/B1-PROMPT.txt` (added 23:12, §12) | `00741f062a4c6308a420179640d0f705a54e497ca5bffa1d35a9f21714218779` |
| `prompts/STAGE3-PROMPT.txt` | `18a70ef2841dcb7b098a7746d25a84710e80f7b25193cd7fd649f68125a455ae` |
| `prompts/ADJUDICATOR-BRIEF.md` | `5c266bbfa628856c19875fd4342aa4bf413846dd7755884c15d3b975545b29f8` |
| `experiments/capacity-enforcement-exp/hadoop/stage3-ai-deep-read/playbook-autonomous.md` (unchanged since 2026-11-17) | `c45ff25fc2d0003672839e7f46ceb0ea113141c9b4ac8c52dd7fece3f2da828e` |
| `experiments/capacity-enforcement-exp/hadoop/stage3-ai-deep-read/_TEMPLATE-autonomous.md` (unchanged since 2026-11-17) | `c4b0eb6f456d02d790c473f501a1f4f6a531175f26db614f3e8ece541ac1f463` |
