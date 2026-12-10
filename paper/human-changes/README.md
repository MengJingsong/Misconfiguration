# Human changes to verdicts (ATC '27 human-intervention metric)

## Definition (owner, 2026-12-10)

The human-intervention metric is **the number of verdicts whose strict class differs from the lenient class**:
**strict** = the literal result of the frozen design / frozen analysis script; **lenient** = with the correction an owner
call proposes, or the owner accepted (PAPER-PLAN §6.1). Reported per phase and system, as changed / all filed verdicts.
Listed apart: the **"design changed after readings"** exceptions (a call that changed a band or the verdict mapping after
readings existed), and the **re-runs after a human call** (a call that was not accepted, so the tier was re-run and the
class comes from new readings).

## How to run

    python3 paper/human-changes/human-changes.py          # tables, headline, exceptions, re-runs, unclassified
    python3 paper/human-changes/human-changes.py --list   # plus every entry behind each count

Standard library only. Exit 1 if a cited record moved or changed (the "Problems" section names it).

## What the script reads, and how it decides

- **Filed classes, phase 1:** the Outcome-class column of each `_INDEX.md` §1 under
  `experiments/capacity-enforcement-exp/<system>/stage3-ai-deep-read/` (HBase: `jingsong/_INDEX.md`); a row counts when
  the cell is not empty and not `—`.
- **HBase, structured:** index cells `<lenient> (lenient; strict: <strict>[; design changed after readings])`
  (written by `strict-lenient.py`), the `## Strict / lenient` and `## Owner ruling` sections of the results files
  (strict = the last class named in the "Strict reading" sentence; `unchanged` = lenient), cells
  `… (attempt 2; attempt 1 …)` (re-run), and "strict = lenient" statements. A results file with an
  `**Owner call…**` paragraph and none of these records, or a progress-table row naming an owner call, is **unclassified**.
- **Hadoop and Cassandra, prose only:** the `PROSE` table in the script, one entry per owner call or ruling, with the file,
  line and a snippet the script checks is still on that line. Strict and lenient are the classes the cited text names
  (where the filed class is one of them, the other is the one the text names); an entry whose text does not name both
  is **unclassified** (no reading of our own).
- **Not counted, listed with `--list`:** open retry rows (§1 of each `retry-list.md`: the filed class is the strict
  one; no lenient class is recorded), rule-wide reclassifications (the tier rule and the undetermined-estimate rule of
  2026-12-07, applied to every case, not one call), phase-2 owner rulings on the deployment/diagnostic status, and stage
  3-a/3-b owner rulings (labels and levels).
- **Phase 2:** `experiments/OOM-exp/<system>/cases/_INDEX.md`, read like `paper/results.py` (history rows "… (as X, via Y)"
  skipped; filed = true positive, false positive or retry). No verdict cell records a strict and a lenient verdict; a
  verdict cell that cites an owner decision is **unclassified**. Sub-results with a recorded strict/lenient pair whose
  verdict does not change (Hadoop B32's Kerberos arm) are listed apart.

## Output as of 2026-12-10 (repo at `ea9907fcf`)

```
# Human changes to verdicts (strict ≠ lenient), computed from the repo

## Phase 1 — capacity-enforcement-exp stage 4

| System | Filed classes | strict ≠ lenient | of which owner-accepted | design changed after readings | re-run after a human call | strict = lenient (call recorded) | unclassified | open retry rows (no lenient class) | rule-wide reclassifications |
|---|---|---|---|---|---|---|---|---|---|
| cassandra | 301 | 17 | 2 | 0 | 1 | 2 | 10 | 25 | 12 |
| hadoop | 66 | 15 | 0 | 0 | 0 | 2 | 5 | 3 | 1 |
| hbase | 77 | 7 | 5 | 1 | 2 | 8 | 19 | 7 | 0 |

Transitions (strict → lenient):
- cassandra: true negative → false negative: 2 (C 212, C 219)
- cassandra: undetermined → true negative: 2 (C 133, OTCP_LARGE_MESSAGE_THRESHOLD)
- cassandra: undetermined → true positive: 4 (C 116, index_summary_capacity, file_cache_size · allocateMoreChunks, commitlog_max_compression_buffers_in_pool · usedbuffers)
- cassandra: weak false negative → true negative: 1 (largestRatio)
- cassandra: weak true negative → false negative: 1 (table_name_length)
- cassandra: weak true negative → true negative: 4 (max-region-size, block_size · add, block_size · writeposting, group-per-partition-limit)
- cassandra: weak true positive → true positive: 3 (C 57, C 115, C 172)
- hadoop: undetermined → true negative: 1 (H 5)
- hadoop: undetermined → true positive: 5 (H 48, H 51, H 52, H 59, H 60)
- hadoop: weak false negative → false negative: 1 (H 54)
- hadoop: weak true negative → true negative: 1 (H 50)
- hadoop: weak true positive → true positive: 7 (H 14, H 37, H 43, H 53, H 58, H 62, H 65)
- hbase: weak true positive → true positive: 7 (HB 43, HB 44, HB 46, HB 54, HB 56, HB 66, HB 71)

## Phase 2 — OOM-exp

| System | Filed verdicts | strict ≠ lenient (verdict) | sub-results strict ≠ lenient (verdict unchanged) | unclassified (verdict cites an owner decision) |
|---|---|---|---|---|
| cassandra | 82 | 0 | 0 | 6 |
| hadoop | 19 | 0 | 1 | 9 |
| hbase | 11 | 0 | 0 | 0 |

## Headline

- Phase 1: 40 / 444 filed verdicts changed by a human decision (strict ≠ lenient: 39, plus 1 "design changed after readings" exception(s)); 3 re-run after a human call; 34 unclassified.
  - cassandra: 17 / 301
  - hadoop: 15 / 66
  - hbase: 8 / 77
- Phase 2: 0 / 112 filed verdicts changed (strict ≠ lenient recorded); 15 unclassified.
- Overall: 40 / 556 (phase 1 + phase 2); unclassified 49.

## "Design changed after readings" exceptions (listed apart)

- hbase  HB 58                                    strict weak true positive   lenient true positive        frozen  [experiments/capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/_INDEX.md:71]  — index cell
  owner decision on this exception: [paper/TODO-ATC27-log.md:31]

## Re-runs after a human call (class from new readings)

- cassandra C 235: attempt 1 (see record) → re-run class true negative  [experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/results/NO_COMPACTION_LIMIT-getOverlappingStarvedSSTables-compactionCounter--autonomous.md:58] — cluster tier re-run as attempt 2 (owner ruling 2026-12-03); filed: true negative
- hbase HB 42: attempt 1 weak true positive → re-run class true positive  [experiments/capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/_INDEX.md:55] — class from attempt-2 readings (owner ruling 2026-12-08: correction not taken as deciding evidence)
- hbase HB 45: attempt 1 undetermined → re-run class true positive  [experiments/capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/_INDEX.md:58] — class from attempt-2 readings (owner ruling 2026-12-08: correction not taken as deciding evidence)

## Unclassified (record names an owner call/decision but not both classes)

- phase 1 cassan max_log_size · onreleased                strict —                    lenient —                    frozen  [experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/retry-list.md:57]  — the ruling cell only says "As #36"; no class named; filed: weak true positive
- phase 1 cassan C 70                                     strict —                    lenient —                    frozen  [experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/retry-list.md:70]  — call offers two readings; neither is marked strict; filed: false negative
- phase 1 cassan C 158                                    strict —                    lenient —                    frozen  [experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/retry-list.md:72]  — strict class not named; filed: true positive
- phase 1 cassan C 169                                    strict —                    lenient —                    frozen  [experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/retry-list.md:73]  — strict class not named; filed: true positive
- phase 1 cassan C 173                                    strict —                    lenient —                    frozen  [experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/retry-list.md:74]  — credit question; other class not named; filed: true positive
- phase 1 cassan C 208                                    strict —                    lenient —                    frozen  [experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/retry-list.md:75]  — tally question; class effect not named; filed: true negative
- phase 1 cassan C 202                                    strict —                    lenient —                    frozen  [experiments/FLOWCHART.md:391]  — FLOWCHART text predates the tier rule of 2026-12-07 (class now weak TP); retry row 25 open; filed: weak true positive
- phase 1 cassan C 239                                    strict —                    lenient —                    accepted  [experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/results/scaling_parameters-getBuckets-maxOverlap-2--autonomous.md:9]  — ruling changed the per-tier verdict (TN as filed -> weak TN); records do not say which is the literal frozen result; filed: weak true negative
- phase 1 cassan C 207                                    strict —                    lenient —                    accepted  [experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/results/sai_string_term_size_fail_threshold+sai_sstable_indexes_per_query_fail_threshold+data_disk_usage_percentage_fail_threshold-failsOn-value--autonomous.md:9]  — ruling merged per-place outcomes (P1 TP, P2 TN, P3 TP) into one TP; no single strict class; filed: true positive
- phase 1 cassan C 237                                    strict —                    lenient —                    accepted  [experiments/capacity-enforcement-exp/cassandra/stage4-runtime-verification/results/scaling_parameters-Level-threshold--autonomous.md:9]  — accepted reading; class without it not named; filed: true negative
- phase 1 hadoop H 3                                      strict —                    lenient —                    frozen  [experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/case-notes.md:24]  — no lenient class named; retry row 1 says no owner call is framed; filed: undetermined
- phase 1 hadoop H 10                                     strict —                    lenient —                    frozen  [experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/retry-list.md:41]  — call offers two readings; neither is marked strict; filed: true negative
- phase 1 hadoop H 45                                     strict —                    lenient —                    frozen  [experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/retry-list.md:43]  — call offers two readings; neither is marked strict; filed: true negative
- phase 1 hadoop H 47                                     strict —                    lenient —                    frozen  [experiments/capacity-enforcement-exp/hadoop/stage4-runtime-verification/retry-list.md:15]  — two possible lenient classes; filed: weak true positive
- phase 1 hadoop H 57                                     strict —                    lenient —                    frozen  [experiments/FLOWCHART.md:391]  — strict class not named; A6 was made after readings, so it may be a "design changed after readings" case (not flagged in the records); filed: true positive
- phase 1 hbase  HB 18                                    strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous.md:236]  — owner call in results file; no strict/lenient record (filed: true positive)
- phase 1 hbase  HB 16                                    strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.md:218]  — owner call in results file; no strict/lenient record (filed: undetermined)
- phase 1 hbase  HB 9                                     strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous.md:229]  — owner call in results file; no strict/lenient record (filed: true positive)
- phase 1 hbase  HB 39                                    strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous.md:250]  — owner call in results file; no strict/lenient record (filed: true positive)
- phase 1 hbase  HB 40                                    strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous.md:224]  — owner call in results file; no strict/lenient record (filed: true positive)
- phase 1 hbase  HB 3                                     strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous.md:221]  — owner call in results file; no strict/lenient record (filed: undetermined)
- phase 1 hbase  HB 6                                     strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous.md:236]  — owner call in results file; no strict/lenient record (filed: true positive)
- phase 1 hbase  HB 2                                     strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.client.write.buffer-mutate-writeBufferSize--autonomous.md:178]  — owner call in results file; no strict/lenient record (filed: true negative)
- phase 1 hbase  HB 1                                     strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous.md:250]  — owner call in results file; no strict/lenient record (filed: weak true positive)
- phase 1 hbase  HB 14                                    strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous.md:244]  — owner call in results file; no strict/lenient record (filed: weak true negative)
- phase 1 hbase  HB 26                                    strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md:250]  — owner call in results file; no strict/lenient record (filed: undetermined)
- phase 1 hbase  HB 23                                    strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous.md:229]  — owner call in results file; no strict/lenient record (filed: true negative)
- phase 1 hbase  HB 33                                    strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous.md:253]  — owner call in results file; no strict/lenient record (filed: weak true positive)
- phase 1 hbase  HB 32                                    strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous.md:238]  — owner call in results file; no strict/lenient record (filed: true positive)
- phase 1 hbase  HB 28                                    strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous.md:243]  — owner call in results file; no strict/lenient record (filed: true positive)
- phase 1 hbase  HB 31                                    strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous.md:242]  — owner call in results file; no strict/lenient record (filed: true positive)
- phase 1 hbase  HB 30                                    strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous.md:252]  — owner call in results file; no strict/lenient record (filed: weak true positive)
- phase 1 hbase  HB 7                                     strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/perRegionServerBufferQueueSize-put-capacity--autonomous.md:212]  — owner call in results file; no strict/lenient record (filed: true positive)
- phase 1 hbase  HB 15                                    strict —                    lenient —                    not ruled  [experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/progress-2026-12-08.md:39]  — progress table names an owner call; no strict/lenient record (filed: true positive)
- phase 2 cassandra C3     verdict false positive [experiments/OOM-exp/cassandra/cases/_INDEX.md:90] — verdict cell cites an owner decision: owner 2026-11-20, via R9
- phase 2 cassandra R9     verdict false positive [experiments/OOM-exp/cassandra/cases/_INDEX.md:91] — verdict cell cites an owner decision: owner 2026-11-20
- phase 2 cassandra T2     verdict true positive  [experiments/OOM-exp/cassandra/cases/_INDEX.md:155] — verdict cell cites an owner decision: on T2; owner to rule on T2's forged length vs "corrupt input" and on T's V4
- phase 2 cassandra B21    verdict true positive  [experiments/OOM-exp/cassandra/cases/_INDEX.md:156] — verdict cell cites an owner decision: owner to confirm: the frozen rule's named intervention I-2G failed
- phase 2 cassandra U13    verdict true positive  [experiments/OOM-exp/cassandra/cases/_INDEX.md:158] — verdict cell cites an owner decision: owner to rule deployment vs diagnostic
- phase 2 cassandra U15    verdict true positive  [experiments/OOM-exp/cassandra/cases/_INDEX.md:159] — verdict cell cites an owner decision: owner to confirm the "not corrupt input" reading
- phase 2 hadoop    U2     verdict true positive  [experiments/OOM-exp/hadoop/cases/_INDEX.md:14] — verdict cell cites an owner decision: a caught handler OOM counts, owner 2026-12-06
- phase 2 hadoop    U4     verdict true positive  [experiments/OOM-exp/hadoop/cases/_INDEX.md:16] — verdict cell cites an owner decision: a caught handler OOM counts, owner 2026-12-06
- phase 2 hadoop    B10    verdict true positive  [experiments/OOM-exp/hadoop/cases/_INDEX.md:22] — verdict cell cites an owner decision: a caught worker OOM counts, owner 2026-12-06
- phase 2 hadoop    S1     verdict true positive  [experiments/OOM-exp/hadoop/cases/_INDEX.md:23] — verdict cell cites an owner decision: a caught handler OOM counts, owner 2026-12-06
- phase 2 hadoop    B30    verdict true positive  [experiments/OOM-exp/hadoop/cases/_INDEX.md:24] — verdict cell cites an owner decision: a caught handler OOM counts; below-default heap boundary counts, owner 2026-12-06
- phase 2 hadoop    U31    verdict true positive  [experiments/OOM-exp/hadoop/cases/_INDEX.md:25] — verdict cell cites an owner decision: a caught handler OOM counts, owner 2026-12-06
- phase 2 hadoop    B13    verdict true positive  [experiments/OOM-exp/hadoop/cases/_INDEX.md:27] — verdict cell cites an owner decision: a caught launcher OOM counts, owner 2026-12-06
- phase 2 hadoop    B33    verdict true positive  [experiments/OOM-exp/hadoop/cases/_INDEX.md:29] — verdict cell cites an owner decision: a caught handler OOM counts, owner 2026-12-06
- phase 2 hadoop    U34    verdict true positive  [experiments/OOM-exp/hadoop/cases/_INDEX.md:30] — verdict cell cites an owner decision: owner rule "every restart fails, 3/3", 2026-12-07

## Phase-2 sub-results with strict ≠ lenient (verdict unchanged)

- hadoop B32, Kerberos arm K-SASL1 (stage 3-b): strict not confirmed (MIXED 5/6), lenient confirmed (PASS 5/5 counted) [experiments/OOM-exp/hadoop/kerberos/B32/RESULTS.md:101] — verdict true positive and 3-b level unchanged in both counts
```

## Where other records disagree (2026-12-10)

- **`paper/results.py` computes no strict or lenient count.** PAPER-PLAN §7 says it computes "every count, strict and
  lenient"; the script has no strict/lenient code, and the phase-2 indexes it reads hold no strict/lenient verdicts.
- **FLOWCHART §5.1 HBase** says "TP 48 includes … 43, 44, 46 … and 54, 56" (strict weak TP) in the same paragraph as
  "TP 65"; it does not name 66 and 71 (strict weak TP in their index cells and results files). PAPER-PLAN §6.1 names
  43, 44, 46 (and 50) but not 54 and 56 (ruled 2026-12-08 ≈ 23:25, `progress-2026-12-08.md:168`).
- **HBase orders 1–41:** 19 cases name an owner call in their results file (or the progress table) with no strict /
  lenient record; neither FLOWCHART nor PAPER-PLAN counts them. They are unclassified here.
- **Hadoop H 5** (`MAX_KEY_SIZE-write-limit`): `case-notes.md:20` records "a strict reading of amendment A6 would make …
  the case undetermined" (filed true negative); it is not on the FLOWCHART owner list or the retry list.
- **Cassandra C 202:** FLOWCHART's owner list says "an override to Confirmed keeps the class TP", written before the
  tier rule of 2026-12-07 made the filed class weak TP.
- **Hadoop H 57 and H 48:** corrections made after readings (A6 after attempt-2 readings; a restart after a prediction
  mistake). No record flags either as "design changed after readings"; H 57 is unclassified, H 48 is counted
  (strict undetermined) but not flagged. The owner may want to look at both.
