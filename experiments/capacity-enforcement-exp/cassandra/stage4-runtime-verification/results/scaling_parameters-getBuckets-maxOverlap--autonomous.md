# scaling_parameters-getBuckets-maxOverlap--autonomous — stage-4 results

> **Case:** [`scaling_parameters-getBuckets-maxOverlap--autonomous`](../../stage3-ai-deep-read/cases/scaling_parameters-getBuckets-maxOverlap--autonomous.md) (Cassandra extension set, order 236, band C; UCS `scaling_parameters`, a per-table option; typed `mixed ×2`)
>
> **Status:** done 2026-12-02 — unit tier (run 1, `ms0611`) and cluster tier (attempt 2, a full re-run on `ms0617`) both Confirmed; self-check holds (one informative part, peak disk, does not)
>
> **Outcome class:** true negative (TN) — estimate `negative`; unit Confirmed `does not cap`, cluster Confirmed `does not cap`
>
> **Agent:** autonomous. "§9a" means B2f/B2g (unit) and B3f/B3g (cluster); feedback goes to the case file's section D.

Stage-4 sessions: Claude Opus 5.5 (`claude-opus-5-5`), working as Jingsong, 2026-12-02 — audit, unit tier and cluster attempt 1 on node `ms0611`; cluster attempt 2, self-check and verdict by a fresh agent on node `ms0617` (both Utah m400, aarch64).
Draft location (outside the repo): `~/writeup-ext/out/o236/` on the repo host; run data `/mydata/jingsong-cass-s4/o236/` on `ms0611` (unit, attempt 1) and `ms0617` (attempt 2).

**Claim tested (B1):** the per-level threshold t from `scaling_parameters`, enforced through `Level.maxOverlap` at `UnifiedCompactionStrategy.java:671`, decides only on a count of overlapping SSTables; it does not bound disk or memory bytes. **Constraints:** the case is typed `mixed ×2`, but its design (B1–B3) states one claim about one constraint (t against `maxOverlap`); the second compare on the same operand (`max_sstables_to_compact`, A2) is only a secondary knob in the unit tier (B2b). One verdict per tier is therefore given, with the `max_sstables_to_compact` reading reported inside the unit tier.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repo commit `fbf13e8c0` (file last changed), repo HEAD `941fdd8ad`; sha256 `476d0dd694af0c80f0db43379905e1f55b73b5097ede553e37c8dc9202983211` (matches `_INDEX.md`), recorded before any reading. **Frozen run version** (after the step-0 amendments AM1–AM6 of 2026-12-02, before any run reading): `~/writeup-ext/out/o236/case-amended.md`, sha256 `cf9cfd034f9aa6894e2462a6d6978c401598332cccac6f341bb5048d83bd6151` (section D still "none yet"). |
| **Harness** | Not committed (outside the repo by instruction): `~/writeup-ext/out/o236/harness/` — `UcsMaxOverlapProbeTest.java` (B2a test body verbatim), `unit.sh` (B2e), `node-start.sh` (B3a), `quiesce.sh` (AM5), `sampler.sh` (B3d du sampler), `arm.sh` (B3e per arm). Copies used on the node: `/mydata/jingsong-cass-s4/o236/harness/`. Cluster attempt 2 (`ms0617`) used `lib.sh` (settle/measure/write_batch, AM5), `arm.sh`, `cluster-all.sh`, `node-setup.sh`, `node-start.sh` and the reporting script `cluster-summary.sh` (§3 notes); `quiesce.sh` and `sampler.sh` are folded into `lib.sh` and `arm.sh`. |
| **Tiers and values** | Unit: w ∈ {0, 2, 6, 14, −8} (T2, T4, T8, T16, L10) × s ∈ {1, 64 MiB} × mtc ∈ {unset, 32}, n = 1…40 (arm A); arm B n ∈ {1, 10, 100, 1000}; arm Q `T4,T16`. Cluster: T2, T4 (default), T16 (arm A); PCs `bloom_filter_fp_chance` 0.1 and 2× data; L and C informative. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-02 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | The compared quantity is an SSTable count (A2); the design measures the bytes it might move: live/total disk, peak disk, BF/index/compression off-heap, reader objects (B3d). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | Unit 5 values incl. T4; cluster T2, T4, T16 (B2b, B3b). |
| A. Core question | real resource measured, not only the counter | Met | Cluster tier measures disk and off-heap bytes; the unit tier names its gap (mocks have no bytes, B2d). |
| A. Core question | usage driven to the limit and past it | Met | Unit n = 1…40 crosses every t; cluster 40 flushes cross t in L0 for all arms (B2c, B3c). |
| A. Core question | positive control for a negative claim | Met | Cluster: BF fp-chance and 2× data on the same instruments (B3h); unit: arm A flip at t (B2h). |
| B. Logic | each step says what it establishes | Met | B2g/B3g, B2h/B3h. |
| B. Logic | prediction in numbers or a clear relation | Met | B2f exact flips and pick sizes; B3f ±10% equality, PC ratio bands. |
| B. Logic | every plausible outcome has a row | Partly → amended | B3g had no row for a >10% difference not ordered by t, nor for an unsettled reading; "follow t" was undefined; unit verdict mapping implicit. AM3, AM6. |
| B. Logic | alternatives and their controls | Met | Table checks (`DESCRIBE`, debug.log `max overlap`), settling, incompressible values with compression off (B3h). |
| C. Specific | a human can follow it from B1 and B2f/B3f | Met | |
| C. Specific | an AI can run the runbook without re-deriving | Met | Test body and commands given. |
| C. Specific | exact values, commands, sampling, stop conditions | Partly → amended | Settling loop greps `pending tasks: 0` (5.0.9 prints no colon) with no timeout — known to hang (AM5). The arm-C variant's t was unnamed (AM5). |
| D. Runnable | prerequisites exist or are listed | Partly → amended | Paths `~/cassandra-5.0.9`, `/mydata/$USER/ucs-t` are not this node's (AM1); `ulimit -n` 1024 (AM4); `printf` fragments (AM2). |
| D. Runnable | workload arithmetic reaches the limit | Partly → amended | Disk: peak ≈ 11 GiB vs 30 GB free (Met). Time: 9 cluster arms × 15–30 min exceed the 3-h cap; AM5 folds `ks_t4x2` into `ks_t4` and runs L and C only if time remains. |
| D. Runnable | load-bearing citations spot-checked | Met | On the repo source (md5 = node copy): `UnifiedCompactionStrategy.java:552` (`int maxOverlap = -1`), `:561-562` (threshold, list hint), `:670-671` (max, check), `:516` (compacting excluded), `:369-389` (`chooseCompactionPick`, strict `>`), `:759-801` (`constructPick` branches), `:803-826` (`selectPickSize`), `:111-114` (threshold formula); `Controller.java:51-53`, `:221-227`, `:243-246`, `:201-202` (mtc ≤ 0 → MAX; the case cites 202-203), `CassandraRelevantProperties.java:612` (`T4`); test fixture `mockSSTable` (`:824`, `onDiskLength` honours size `:849`), `mockNonOverlappingSSTables` (`:896`). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | AM1: node paths, one pre-built copy for both tiers | applied 2026-12-02 (case-amended.md, not committed) | runnable as written on `ms0611` |
| 2 | AM2: reassemble `PROBE` rows from logger fragments; instrument-sanity test as an explicit step | applied 2026-12-02 | known 5.0.9 test-JVM logging pitfall |
| 3 | AM3: unit verdict mapping (Confirmed/Refuted/Not confirmed from B2g rows) | applied 2026-12-02 | unstated outcome mapping (group B) |
| 4 | AM4: `ulimit -n 100000`, start wait on UN + statusbinary with timeout | applied 2026-12-02 | node's soft limit 1024; known start race |
| 5 | AM5: settling regex/timeout; `ks_t4x2` as `ks_t4` continued; run order and priority; arm-C variant at T16 | applied 2026-12-02 | known hang; 3-h cap; unnamed t |
| 6 | AM6: rows for an unordered >10% difference and for an unsettled reading; "follow t" defined; Effect mapping | applied 2026-12-02 | unstated outcomes (group B) |
| 7 | Stage 3: the unit tier cannot see bytes; B1's unit sentence ("the decision is the same whatever the bytes are") is a mechanism claim — say so | left for stage 3 | wording |
| 8 | Stage 3: cite `Controller.java:201-202` (not 202-203) for mtc ≤ 0 → `Integer.MAX_VALUE` | left for stage 3 | line drift |

**Agreement criteria:** run 2 not planned.

## 2. Environment

| Field | Value |
|---|---|
| Node | `ms0611` (`node3.jason92-326377…utah.cloudlab.us`, Utah CloudLab m400), aarch64, 8 cores, 62 GiB RAM, 8 GiB swap (0 used at start), `/mydata` 39 GB (30 GB free) |
| JDK / Ant | OpenJDK 11.0.33 / Ant 1.10.12 |
| Source | `/mydata/s4/cassandra-base` (pre-built `cassandra-5.0.9`, md5 of the four cited files equal to the repo's `systems/cassandra/source/`), copied with `cp -a` to `/mydata/jingsong-cass-s4/o236/cassandra` |
| Lock | `/mydata/s4/NODE-LOCK` held as `jingsong-c236-stage4` from 2026-12-02 15:15:56 MST |
| **Cluster attempt 2** | `ms0617` (`node4.jason92-326377…utah.cloudlab.us`, Utah m400), aarch64, 8 cores, 62 GiB RAM, 8 GiB swap (0 used; the node JVM ran in a systemd user scope with `memory.swap.max` 0, logged in `cluster-all.log`), `/mydata` 39 GB (35 GB free at start); OpenJDK 11.0.33; fresh `cp -a` of `/mydata/s4/cassandra-base` to `/mydata/jingsong-cass-s4/o236/cassandra`, configured by `harness/node-setup.sh` (same B3a edits as attempt 1). Lock `/mydata/s4/NODE-LOCK` held as `jingsong-c236-stage4` from 2026-12-02 16:07:19 MST; driver `harness/cluster-all.sh` started 16:08:08 MST (detached, PID in `/mydata/s4/DRIVER-jingsong-c236.pid`). |

## 3. Runbook defects

| # | Tier, step | Problem | Fix | §9a changed? |
|---|---|---|---|---|
| — | Unit | None at run time. The `printf` fragmentation (each fragment logged as its own `INFO [main]` line, `SubstituteLogger.java:222`) was foreseen by AM2; rows were reassembled from `build/test/logs/_jdk11/TEST-…UcsMaxOverlapProbeTest.log` (`harness/unit-analyze.py`); the XML system-out held no `PROBE` text. 862 rows, 0 unparsed. | — | No |
| — | Cluster, B3a (runbook note, 2026-12-02) | Cluster attempt 2 runs on `ms0617`, not `ms0611`. Not a defect: the run paths (`/mydata/jingsong-cass-s4/o236/…`) are the same on both nodes. Changes to the harness: `node-start.sh` starts `bin/cassandra` under `systemd-run --user --scope -p MemorySwapMax=0` (the node has 8 GiB swap; swap stays 0 for the measured JVM); `cluster-all.sh` deadline for the informative arms moved to 19:50 MST (4.5-h cap from the 16:07 lock), `mkdir -p` of the log folder, and a log line with the JVM's cgroup `memory.swap.max`. Arms, sizes, order and predictions unchanged. | No |
| — | Cluster, harness only | `harness/cluster-summary.sh` (a reporting script, not a runbook step) had an unquoted `(` in its header (bash syntax error) and printed the read-latency column instead of `SSTables` from `tablehistograms`. Fixed 2026-12-02 during attempt 2 before any reading was taken from it; raw files unaffected. | No |

## 4. Run 1

Unit tier: 2026-12-02 15:19–15:24 MST, copy `/mydata/jingsong-cass-s4/o236/cassandra`, driver log `/mydata/jingsong-cass-s4/o236/unit/unit.sh.log`, ant log `unit/unit.log`, test log copied to `run1/unit-test.log.gz`; rows `run1/probe.txt`, summary `run1/unit-summary.txt`, excerpts `run1/unit-armA-excerpt.txt`, `run1/unit-armBQ.txt`.

### 4.1 Unit tier readings (B2d)

`UcsMaxOverlapProbeTest.probeMaxOverlap`: `Tests run: 1, Failures: 0, Errors: 0`, 225.8 s (`run1/unit-ant-result.txt`). Instrument sanity `UnifiedCompactionStrategyTest.testGetBucketsSameWUniqueArena`: `Tests run: 1, Failures: 0, Errors: 0` (`run1/unit-sanity.txt`). Rows: arm A 800, arm B 20, arm Q 14 strategy rows + 28 level rows (`run1/unit-summary.txt`).

| Check (B2e/B2f) | Reading |
|---|---|
| Step 4, size independence: (w, mtc, n) groups whose 1 MiB and 64 MiB rows differ in anything but `size`/`levelBytes` | **0 of 400** |
| Arm A `maxOverlap = n`, all in level 0 | 800/800 |
| Arm A first `pick=true` (all four size × mtc variants) | T2 n=2, T4 n=4, T8 n=8, T16 n=16, L10 n=2 — i.e. n = t; `levelBytes` at the first trigger t·1 MiB vs t·64 MiB (e.g. T16: 16,777,216 vs 1,073,741,824 B) |
| Arm A `pickSize` against B2f (and against the `constructPick`/`selectPickSize` branches computed row by row) | 0 misses in 800 rows. Examples: T2 n=5 → 4, n=40 → 32; T4 n=17 and 40 → 16; L10/T8/T16 n=40 → 40 (mtc unset) and 32 (mtc = 32) |
| Arm B | `maxOverlap = 1`, `pick=false` for all 20 (w, n); the level holds up to 1000 SSTables and 67,108,864,000 B (62.5 GiB) with no trigger |
| Arm Q | `strategyPick=false` for n = 1…9 although the level-0 row shows `pick=true` for n = 4…9 (level 1: 10 SSTables, `maxOverlap` 10 < t₁ 16); `strategyPick=true`, `pickLevel=0` from n = 10 (pick size = n) |

### 4.2 Unit tier conclusion

- **Validity:** the positive control holds — `pick` moves false → true exactly at n = t for each of the five w (the check binds on its own operand); the sanity test passes; `maxOverlap = n` (B2g row A-3 does not apply).
- **Matched rows (B2g):** A-1 (flip at t, size variants identical) and B-1 (`pick=false` for every n, level bytes to 62.5 GiB). Q-1 (the cross-level quirk is real: level 0's overlap reached 9 against t₀ = 4 with no compaction chosen).
- **Excluded rows:** A-2 (0 size-dependent groups), A-3 (0 rows with `maxOverlap ≠ n`), B-2 (no arm-B pick), Q-2 (no strategy pick at n = 4), positive control fails (it moved).
- **Observed vs inferred:** observed — the decision and pick size are byte-independent; non-overlapping SSTables never trigger at any byte volume. Inferred — that this holds for real SSTables (the mocks have no bytes; B2d names the gap, left to the cluster tier).
- **`max_sstables_to_compact` (the second compare on the same operand, A2):** it changes only `pickSize` (40 → 32 for n = 33…40 where the middle branch applies), never the trigger, and also independently of bytes.
- **Unit verdict (AM3): Confirmed — Effect `does not cap`** (mechanism level: the check counts SSTables, ignores bytes, and lets bytes grow without a trigger).

### 4.3 Cluster tier, attempt 1 — stopped, partial (not used for the verdict)

Node started 15:25 MST (2 GB heap, `concurrent_compactors` 2, `compaction_throughput` 0, `auto_snapshot` false; `harness/node-setup.sh`, `node-start.sh`). Arm `ks_t4` (T4, fp 0.01) loaded 40 batches 15:26–15:44 MST (every batch 65,536 partitions, 0 errors; ≈ 29 s per batch), settled after 85 s (AM5), and was measured; its read phase ran (200,000 reads, 0 errors). The ×2 extension (AM5) had written batch 40 when the run was stopped at 15:47 MST on the caller's request. **No other arm ran** (T2, T16, BF control, L, C). Excerpts (moved 2026-12-02): `run1/cluster-attempt1/cluster-ks_t4/`, `run1/cluster-attempt1/cluster-all.log`. Per the caller's ruling this is **cluster attempt 1**; its readings are kept for the record only and do not enter the verdict (§4.4 is a full re-run from the start).

| `ks_t4` settled reading (B3d) | Value |
|---|---|
| `Space used (live)` = `(total)` | 2,841,831,979 B (`du -sb` 2,841,844,267) |
| SSTable count | 12 (4 × ≈139 MB, 8 × ≈279 MB); UCS levels at the end: L0 0, L1 4 (max overlap 2), L2 8 (max overlap 2) |
| Bloom filter / index summary / compression metadata off-heap | 3,270,072 / 450,692 / 0 B (total 3,720,764) |
| SSTables per read (50/95/99/Max) | 1 / 1 / 1 / 2 |
| Peak `du` during the arm | 3,292,069,487 B |

These match B3f's T4 column where it gives numbers (≈ 2.6 GiB live, ≈ 12 SSTables, ≤ 4 SSTables per read). On its own they decide nothing: the verdict rows of B3g need T2 and T16 and both positive controls.

Attempt 1 gave no cluster verdict. The tier was re-run from its start as attempt 2 (§4.4) on the same frozen version `cf9cfd03…`.

### 4.4 Cluster tier, attempt 2 — full re-run from the start (`ms0617`)

Frozen version checked before anything else: `sha256sum case-amended.md` = `cf9cfd034f9aa6894e2462a6d6978c401598332cccac6f341bb5048d83bd6151` (2026-12-02 16:07 MST). Node started 16:08 MST (UP after 57 s; JVM cgroup `memory.swap.max` 0), kept for all arms; arms run one at a time in the AM5 order by `harness/cluster-all.sh` → `harness/arm.sh`; arm logs `/mydata/jingsong-cass-s4/o236/cluster/` on `ms0617` (kept; node data deleted, §4.6), copied to `run1/cluster/` (`cluster-summary.txt`, `node-logs/{system,debug}.log.gz`, `cluster-all.log`, per arm `arm.log`, `describe.txt`, `*-tablestats.txt`, `*-datasizes.txt`, `*-lastoverlap.txt`, `*-jmap.txt`, `settled-tablehistograms.txt`, `ucs-maxoverlap.txt`, `du-peak.txt`). Every write batch of every arm: 65,536 partitions, `rc 0`, 0 errors. Table checks: each `describe.txt` shows UCS with the arm's `scaling_parameters`, `compression = {'enabled': 'false'}` and the arm's `bloom_filter_fp_chance`; debug.log `Level … max overlap` lines were logged for every arm (UCS selecting). Every arm settled under AM5 (no give-up): `ks_t4` 85 s, `ks_t4`×2 141 s, `ks_t2` 112 s, `ks_t16` 71 s, `ks_bf` 85 s.

**Arm A and positive controls, settled (B3d; `cluster-summary.sh`, values from each arm's `settled-tablestats.txt` / `x2-tablestats.txt`):**

| Reading | `ks_t2` (T2) | `ks_t4` (T4) | `ks_t16` (T16) | `ks_bf` (T4, fp 0.1) | `ks_t4`×2 (T4, 80 batches) |
|---|---|---|---|---|---|
| `Space used (live)` = `(total)`, B | 2,845,948,611 | 2,841,858,254 | 2,841,493,848 | 2,840,022,905 | 5,698,349,512 |
| `du -sb` data dir, B | 2,845,960,899 | 2,841,870,542 | 2,841,514,328 | 2,840,035,193 | 5,698,369,992 |
| SSTable count | **8** (4 × ≈139 MB + 4 × ≈559 MB) | **12** (4 × ≈139 MB + 8 × ≈279 MB) | **16** (8 × ≈69.7 MB flushes in L0 + 8 × ≈279 MB) | 12 | 8 (4 × ≈279 MB + 4 × ≈1.12 GB) |
| UCS levels at the end (last `max overlap` lines) | L3 4 SSTables (overlap 1), L5 4 (overlap 1) | L1 4 (2), L2 8 (2) | L0 8 (overlap 8), L1 8 (2) | — | L2 4 (overlap 1), L3 4 (overlap 1) (`x2-lastoverlap.txt`) |
| Bloom filter off-heap, B | 3,273,168 | 3,270,072 | 3,253,464 | **1,635,080** | **6,569,416** |
| Index summary off-heap, B | 450,648 | 450,692 | 450,648 | 450,692 | 901,164 |
| Compression metadata off-heap, B | 0 | 0 | 0 | 0 | 0 |
| Off-heap total, B | 3,723,816 | 3,720,764 | 3,704,112 | 2,085,772 | 7,470,580 |
| SSTables/read 50/95/99/Max (`settled-tablehistograms.txt`, after 200,000 reads, 0 errors) | 1 / 1 / 1 / **1** | 1 / 1 / 1 / **2** | 1 / 1 / 1 / **2** | 1 / 1 / 1 / 2 | (not read) |
| L0 `max overlap`, max over the arm (`ucs.log`) | 2 | 4 | 16 | 4 | 4 (whole arm incl. ×2) |
| Peak `du` during the 40-batch load and settle (`du.txt`), B | 3,615,477,458 | 3,335,854,972 | 3,620,095,445 | 3,337,882,454 | 7,088,775,735 (×2 phase) |
| `BigTableReader` instances, node-wide (`jmap -histo:live`) | 42 | 30 | 59 | 46 | 26 |

Derived (from the table):
- **Live disk across t:** max/min = 2,845,948,611 / 2,841,493,848 = 1.0016 (spread 0.16 %), well inside ±10 %. Order: T2 ≥ T4 ≥ T16 — opposite to the refutation order, and within 0.2 %.
- **BF off-heap across t:** 3,273,168 / 3,253,464 = 1.006 (0.6 %); **index summary:** 450,692 / 450,648 = 1.0001; compression metadata 0 in all (compression off). Inside ±10 %.
- **SSTable count:** 8 < 12 < 16 — follows t, and equals B3f's ≈ 8 / 12 / 16 exactly. **SSTables/read Max:** 1 ≤ 2 ≤ 2, T16 > T2 — follows t under AM6's definition (non-decreasing, T16 > T2); the 50/95/99 percentiles are 1 in every arm.
- **Positive control, bloom filter:** 1,635,080 / 3,270,072 = **0.500** (band 0.4–0.6). **Positive control, volume:** 5,698,349,512 / 2,841,858,254 = **2.005** (band 1.9–2.1); BF ×2.009, index summary ×2.000.
- **The operand:** L0 `max overlap` reached t in each arm (2, 4, 16) and not more, so the threshold bound the count as designed (B3f "≤ 2, ≤ 4, ≤ 16").
- **Peak disk (informative, B3f):** peak/live = 1.27 (T2), 1.17 (T4), 1.27 (T16); peak(T2) = 3,615,477,458 < peak(T16) = 3,620,095,445 by 0.13 %. B3f's "peak(T2) ≥ peak(T16), T2 ≈ 2 × live" did **not** hold: the sampled peaks are equal, and no arm came near 2 × live. Not a verdict row (AM6). Possible causes, not tested: the 2-s `du` sampler misses short peaks; UCS splits the top merge into per-shard compactions and frees inputs as outputs are opened, so the whole 2 × 1056 MiB never coexists; the T2 top run is 4 × 559 MB, not B3f's 4 × 660 MiB. Either way, peak disk is not ordered by t towards "smaller t caps tighter".
- **Reader objects (informative):** node-wide counts (system tables included) do not follow the table's SSTable count and are a few KB shallow; not used (B3d names on-heap retained size as not directly observable).

**Arm L (informative, `ks_lag`: T4, `setcompactionthroughput 1` during the 40-batch load, 0 afterwards; `run1/cluster/ks_lag/`).** Load 17:52–18:11 MST, then unthrottled; settled after 263 s.

| Reading | During the throttled load (`during-*`) | Settled (`settled-*`) | Arm-A `ks_t4` settled |
|---|---|---|---|
| L0 `max overlap` (max) | **12** (`L0 max overlap during load: 12`; L1 reached 5) | 0 SSTables in L0 | 4 during its load |
| SSTable count | **39** (32 × ≈69.7 MB flushes, 5 × ≈139 MB, 1 × 209 MB, plus 2 partly written outputs) | **4** (4 × ≈700 MB, L2, overlap 1) | 12 |
| `Space used (live)`, B | 2,836,983,065 (`du` 3,311,706,294 with in-flight output) | 2,849,049,654 | 2,841,858,254 |
| BF / index summary off-heap, B | 3,937,008 / 514,888 | 3,246,552 / 450,582 | 3,270,072 / 450,692 |
| SSTables/read Max | — | 1 | 2 |
| Peak `du`, B | 4,266,357,443 (during the post-unthrottle catch-up) | | 3,335,854,972 |

- **B3g row L-1 matched:** L0 `max overlap` reached 12 > 4 (B3f: ≥ 8) and the SSTable count 39 exceeded the settled T4 value — the count is a trigger, not a cap (supports Ground (4)). L-2 excluded.
- **B3f "after unthrottling, back to arm-A T4 within ±10 % (count ±2)": partly.** Live disk (+0.25 %), BF (−0.7 %) and index summary (−0.02 %) returned; the SSTable count did **not** (4, not 12 ± 2): the 39-SSTable backlog was compacted as one wide bucket into a single L2 run of 4 × ≈700 MB, so the settled layout depends on history, not only on t. Bytes were again the same; informative only (AM6).
- During the backlog the BF and index-summary off-heap were 20 % and 14 % above the settled value (per-SSTable overhead of 39 vs 4 SSTables): a transient byte effect of the SSTable *count* when compaction lags, not a bound set by t.

**Arm C (informative, overwrites: the same 65,536 keys rewritten in each of 40 batches; `run1/cluster/ks_ow2/`, `ks_ow16/`, `ks_ow16v/`).** All three settled (85, 72, 71 s); 40 batches each, 0 errors; `Number of partitions (estimate)` 65,730 in all.

| Reading | `ks_ow2` (T2, 200 B values) | `ks_ow16` (T16, 200 B) | `ks_ow16v` (T16, 400 B) |
|---|---|---|---|
| `Space used (live)`, B | 70,950,706 | 709,579,584 | 409,434,581 |
| Copies of the 64 Ki-key dataset held (live / one copy: ≈ 70.95 MB at 200 B, ≈ 135 MB at 400 B) | 1.0 | 10.0 | ≈ 3.0 |
| SSTable count | 1 | 13 (4 × ≈17.5 MB + 9 × ≈69.7 MB flushes) | 8 (2 × ≈7 MB, 4 × ≈33.8 MB, 2 × ≈128 MB) |
| BF / index summary off-heap, B | 82,168 / 11,264 | 819,544 / 112,706 | 246,040 / 33,902 |
| SSTables/read (all percentiles) | 1 | 10 | 3 |
| L0 `max overlap` (max) | 2 | 16 | 16 |
| Peak `du`, B | 212,832,105 | 1,202,956,664 | 1,363,856,105 |

- **live(T16)/live(T2) = 709,579,584 / 70,950,706 = 10.0** (B3f: ≥ 2) — met: t sets how many overwritten copies are kept (space amplification), and the per-key off-heap structures follow the copies (BF ×10.0).
- **live(`ks_ow16v`)/live(`ks_ow16`) = 0.577** (B3f: 1.8–2.2) — **missed.** At 400 B a flush (≈ 135 MB) is above `min_sstable_size` (100 MiB) and is split into shards, so the UCS level layout and the point of the T16 merge cycle at which batch 40 ends differ from the 200 B arm: ≈ 3 copies were held instead of 10. The settled live size under overwrites is a phase of a sawtooth (1 to ≈ t copies), so one end-state reading cannot show a 2× value-size scaling.
- **B3g rows:** C-1 matched for its first half only (ratio ≥ 2), not its second (2× with value size); C-2 ("live disk stays at a fixed byte level regardless of value size") **not matched** either — live moved by −42 % with the value size, so no byte level held it. Informative only (AM6); no effect on the verdict. What the arm does show: bytes under overwrite are a multiple of the dataset between 1 and about t copies, not a byte bound.


### 4.5 Cluster tier conclusion

- **Validity:** every arm-A keyspace and both controls settled (no AM5 give-up); `DESCRIBE` shows each arm's t and fp chance; UCS logged `max overlap` per level for every arm and L0's overlap reached exactly t (2, 4, 16), so the limit took effect (B3g row 3 excluded). Both positive controls moved inside their bands (BF 0.500, volume 2.005), so the instruments and workload register byte changes of the predicted size.
- **Readings:** live disk 2.8415–2.8459 GB, BF off-heap 3.253–3.273 MB, index summary 450.6–450.7 KB across T2/T4/T16 (§4.4).
- **Matched row (B3g):** **A-1** — live disk and BF/index off-heap equal within ±10 % (0.16 %, 0.6 %, 0.01 %); SSTable count (8, 12, 16) and SSTables/read Max (1, 2, 2) follow t; PC moved as predicted. **Claim confirmed.**
- **Excluded rows:** A-2 (no >10 % difference, and the tiny differences run T2 ≥ T4 ≥ T16, against t); AM6's unordered->10 % row (no >10 % difference); A-3 (`max overlap` 2 vs 16 in L0; SSTables/read Max 1 vs 2); PC row (both in band); AM6's unsettled-arm row (all settled).
- **Observed vs inferred:** observed — bytes on disk and per-key off-heap memory are set by the data written (doubling the data doubles them; the fp knob halves the BF) and are the same whatever t is, while t moves the SSTable count and read fan-out. Inferred — that this holds beyond one node, unique keys and 2.6 GiB (the arm-C overwrite workload is the design's probe of the other shape; §4.4 informative arms).
- **Deviations and gaps:** cluster attempt 1 (on `ms0611`, stopped after `ks_t4`) is not used. Three informative B3f predictions missed, none a verdict row (AM6): peak disk (T2 ≈ T16, both ≈ 1.27 × live, not T2 ≈ 2 × live); arm L's settled SSTable count (4, not 12 ± 2; bytes did return); arm C's value-size scaling (×0.58, not ×1.8–2.2). SSTables/read separates the arms only at Max. Informative rows: L-1 matched (overshoot to 12 > 4); C-1 half-matched (T16/T2 = 10.0), C-2 not matched.
- **Cluster verdict: Confirmed — Effect `does not cap`** (AM6 mapping).

### 4.6 Processes and cleanup (attempt 2)

The driver ran 16:08:08–19:17:29 MST (all eight arms; no arm skipped by the deadline: `ks_t4` 2,507 s incl. ×2, then 1,173–1,424 s per arm). It stopped the node itself (`nodetool stopdaemon`, "Cassandra has shutdown", "no cassandra processes", swap 0 B used — `cluster-all.log`). Checked afterwards on `ms0617`: no `CassandraDaemon`, `cassandra-stress`, driver, `arm.sh` or log-tail process; the driver PID (480450) gone and `/mydata/s4/DRIVER-jingsong-c236.pid` removed. Bulk data deleted (`o236/node`, `o236/cassandra`, stress outputs); kept on the node: `/mydata/jingsong-cass-s4/o236/{cluster,harness}` (1.2 MB of logs); `/mydata` back to 35 GB free. Lock `/mydata/s4/NODE-LOCK` released 2026-12-02 ≈ 19:20 MST.

## 5. Self-check

Unit tier:

| Part | Holds? | Note |
|---|---|---|
| Rows were reassembled correctly | holds | 862 row starts in the test log = 800 + 20 + 14 + 28 expected; 0 unparsed (`run1/unit-summary.txt`). |
| Size independence | holds | 400 groups, 0 differ (`unit-summary.txt` step4 line); spot-check in `run1/unit-armA-excerpt.txt`: T16 n=16 has `pick=true` at 64 MiB, as at 1 MiB. |
| Arm B no trigger at any volume | holds | 20/20 `pick=false`, `maxOverlap=1`, up to 67,108,864,000 B (`run1/unit-armBQ.txt`). |
| The logic answers the core question | holds, at mechanism level | The check never reads bytes; whether real disk/memory follows t is the cluster tier's question, still open. |

Cluster tier (attempt 2), re-read on the node from the raw files before writing §8:

| Part | Holds? | Note |
|---|---|---|
| Frozen version | holds | `sha256sum case-amended.md` = `cf9cfd03…6151` before the run; the file was not edited until section D, after the results body. |
| The tablestats values in §4.4 | holds | Re-read `ks_{t2,t4,t16,bf}/settled-tablestats.txt` and `ks_t4/x2-tablestats.txt`: SSTable count 8/12/16/12/8, `Space used (live)` 2,845,948,611 / 2,841,858,254 / 2,841,493,848 / 2,840,022,905 / 5,698,349,512, BF 3,273,168 / 3,270,072 / 3,253,464 / 1,635,080 / 6,569,416, index summary 450,648 / 450,692 / 450,648 / 450,692 / 901,164 — as in §4.4 (excerpts `run1/cluster/`). |
| The limit took effect (row A-3 excluded) | holds | Raw `ucs.log` per arm: L0 `max overlap` reached 2 (T2, 20 lines), 4 (T4, 20 lines; BF 10 lines), 16 (T16, e.g. `Level 0 sstables 16 max overlap 16` at 00:19:27Z) and never more; `describe.txt` shows the arm's `scaling_parameters`. |
| Settled readings | holds | Each arm's `arm.log` has `SETTLED … after N s` (85, 141, 112, 71, 85) and `settle rc 0`; no `NOT_SETTLED`. |
| Same workload in every arm | holds | `arm.log`: 40 batches (80 for `ks_t4`), each `rc 0`, 65,536 partitions, 0 errors; `Number of partitions (estimate)` 2,575,657 in T2 and T16. |
| The logic answers the core question | holds | The constraint (t) moved what it compares — SSTables per level (8/12/16) and read fan-out (Max 1/2/2) — while disk and per-key off-heap bytes stayed within 0.6 %; the two byte knobs moved bytes by the predicted factors on the same instruments. So t does not cap bytes, and bytes do not follow t. |
| "SSTables/read follow t" | holds, narrowly | Only the Max percentile separates the arms (1, 2, 2); 50/95/99 are 1 everywhere (bloom filters skip non-matching SSTables). This meets AM6's definition; the verdict does not rest on it alone (the SSTable count follows t exactly). |
| Peak disk | does not hold (informative) | B3f's peak prediction missed (§4.4); AM6 makes it informative, so the verdict is unchanged. Recorded for stage 3 (section D). |
| Arms L and C (informative) | hold as recorded | Re-read `ks_lag/arm.log` (`SSTable count: 39`, `L0 max overlap during load: 12`, settled `SSTable count: 4`), `ks_lag/settled-tablestats.txt` (live 2,849,049,654), `ks_ow{2,16,16v}/settled-tablestats.txt` (70,950,706 / 709,579,584 / 409,434,581). The two C misses do not touch the verdict: neither shows bytes held at a level set by t (C-2 not matched). |

## 8. Verdict

- **Unit tier:** **Confirmed — Effect `does not cap`** (B2g A-1, B-1; positive control moved; Q-1 bypass note confirmed).
- **Cluster tier:** **Confirmed — Effect `does not cap`** (B3g A-1: live disk 0.16 % and BF off-heap 0.6 % apart across T2/T4/T16 while the SSTable count went 8/12/16; BF control 0.500, volume control 2.005; attempt 2 on `ms0617`; attempt 1 not used).
- **Informative arms:** L — overshoot confirmed (L0 overlap 12 > t = 4, 39 SSTables), bytes back to T4's after catch-up (count not); C — T16 keeps 10.0 copies vs T2's 1.0 under overwrites, value-size scaling missed (phase of the merge cycle). Peak disk not ordered by t (prediction of T2 ≥ 2 × live missed).
- **Outcome class: true negative (TN)** — stage-3 estimate `negative`, both tiers `does not cap`.
- https://cwiki.apache.org/confluence/display/CASSANDRA/CEP-26%3A+Unified+Compaction+Strategy (cited from the source; not fetched)
