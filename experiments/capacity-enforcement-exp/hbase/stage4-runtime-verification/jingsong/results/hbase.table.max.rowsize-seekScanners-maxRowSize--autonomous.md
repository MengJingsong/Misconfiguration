# hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous — stage-4 results  <!-- file: results/hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous.md -->

> **Case:** [`hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous.md)
>
> **Status:** verdict filed (run 1 + self-check; no run 2)
>
> **Outcome class:** true positive — estimate `positive`; unit and cluster both Confirmed: the seek-time check stops reading store files once the peeked cells reach L (files read = k(L) = 1/2/3/3/7 of 12; RS bytes read per Get 4.2/12.6/29.4 MB vs 50.3 MB at the default), with two runtime-confirmed bypasses (explicit-column lazy seek, parallel seek) that read all 12 files ([definition](../../../../stage4-runtime-verification/README.md#outcome-class))
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the case file's feedback section is its section D.

Stage-4 worker for HBase queue order 101, node `pc72`, 2026-12-09/10. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `672f6ef58`, sha256 `693a925c58498f1198350a06058d8c9beba2ddc103a41d93fea65fb3fb791680`. **Frozen** (after amendments A1–A8): sha256 **`b1a35b73dd240be66232ee5084c839778b372165df3d0630f8101bd225dead1f`**, frozen 2026-12-09 22:02:31 MST (2026-12-10 00:02:31 EST, epoch 1796878951), before any reading of the run-mode design; copy [`run1/case-amended.FROZEN.md`](hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/run1/case-amended.FROZEN.md). |
| **Harness** | [`../harness/hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/`](../harness/hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/): `TestRowSizeSeekCheck.java` (unit test, Part A + Part B + lazy arm), `unit-run.sh`, `cluster-run.sh`, `rowsize.rb` (amended client), `ThreadAlloc.java` (RS per-thread allocation by attach), `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer/known-answer-inputs.tar.gz`, `chain.sh`, `measure-lib.version`. Not committed by this worker (coordinator files them). |
| **Tiers and values** | Unit (B2): L = 1, 8,388,608, 8,388,808, 10,485,760, 27,262,976, 50,331,648, 1,073,741,824 (default) on 12 × 4 MiB cells; lazy-seek control at 10,485,760. Cluster (B3): standalone HBase 2.6.7, L = 1,073,741,824 (default), 27,262,976, 10,485,760, 1 with parallel seek off; run 5 control L = 10,485,760 with parallel seek on. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-09 (A1–A8, all before any reading). |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2: HFile block bytes read and pinned while seeking (heap with the allocator pool off). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b: 7 values incl. default; B3b: 4 values incl. default. |
| A. Core question | real resource measured, not only the counter | Partly → Met (A5, A7) | Unit Part B measured thread allocation; cluster had only `rchar` (proxy) and a jstat heap under a closed loop. A7 adds RS heap allocated per Get (per-thread `getThreadAllocatedBytes`); the jstat heap became recorded only. |
| A. Core question | usage driven to the limit and past it | Met | Row of 12 × 4 MiB ≈ 48 MiB, every non-default L below it. |
| B. Logic | each step says what it establishes | Met | B2g/B3g. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A5, A7) | k exact; bytes/allocation "≈" with an unstated tolerance and an allocation figure that missed a copy (A5). Frozen bands added. |
| B. Logic | every plausible outcome has a row | Partly → Met (A8) | Added rows mapping bands to Confirmed/Refuted/Not confirmed/Invalid, and the lazy-control failure row. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | k/bytes follow L, and the throw site (`seekScanners`) is read directly (stack frame; client message). |
| B. Logic | alternative explanations and their controls | Met | Default-L positive control, lazy-seek control (moved to Part B, A3), parallel-seek control (run 5), block cache off, file count checked. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2f, B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A6) | Build step would `mvn install` from a copy (not allowed); start/stop, warm-up, data dirs and the throw-site read made explicit. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Met | — |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Harness written in step 1 (above). |
| D. Runnable | workload arithmetic reaches the limit | Met | 12 files ≈ 48 MiB; RS heap 4 GiB (A6) leaves room for run 1's C = 8 phase. |
| D. Runnable | load-bearing citations spot-checked | Partly → amended | `StoreScanner.java:275-277, 349-355, 368-375, 414-442, 683-689`, `ScanInfo.java:92`, `HRegionServer.java:2235-2240` checked as filed. Two defects found: Part A cannot be lazy (test constructor passes `isLazy=false`, A3) and Part A's `next()` dereferences `store == null` (A2). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Build/run without `mvn install` from the case copy; Maven online; harness copy of the test; instcheck mode (A1) | Applied 2026-12-09 (A1) | Environment rules. |
| 2 | Part A `next()` outcome recorded only (A2) | Applied (A2) | `store == null` → NPE in the `next()` message (`StoreScanner.java:683-686`). |
| 3 | Lazy-seek control in Part B with explicit columns, with a source-derived prediction (all 12 files, throw from `next()`) (A3) | Applied (A3) | Test constructor never takes the lazy branch. |
| 4 | One discarded warm-up get, fresh region per L, BSETUP validity line, instrument resolutions (A4) | Applied (A4) | Lessons o7/o16. |
| 5 | Count every copy: Hadoop checksum stream (unit), `BlockIOUtils.preadWithExtraOnHeap` temp copy (both tiers); frozen bands (A5, A7) | Applied (A5, A7) | The filed allocation prediction (≈ k·V) misses the second copy; instcheck at V = 1/2 MiB calibrated the per-pread constant. |
| 6 | RS heap 4 GiB, GC log in `HBASE_MASTER_OPTS`, scripted start/stop, client throw-site parse, on-disk HFile count (A6) | Applied (A6) | Avoid an RS abort before runs 2–5; JMX cache. |
| 7 | Heap under C = 8 recorded only (A7) | Applied (A7) | Not needed by the claim; closed-loop peak heap depends on throughput. |
| 8 | Verdict-mapping rows (A8) | Applied (A8) | Group B. |
| 9 | Stage 3: say in B1 that an explicit-column Get (default config) also skips the check | Left for stage 3 | Listed in A3 as a bypass; now confirmed at runtime. |

**Analysis scripts at freeze** ([`run1/analysis-scripts-at-freeze.md`](hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/run1/analysis-scripts-at-freeze.md); known-answer table [`run1/known-answer-results.md`](hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/run1/known-answer-results.md)):

| File | sha256 | Known-answer inputs (expected → actual) |
|---|---|---|
| `analyze_unit.py` | `16eabfe8ea9a83dde3f265a90753c8a56deba0dee06f4c686a2de7e731005e94` | real instcheck V = 1 MiB (Confirmed → Confirmed); synthetic run-mode incl. the `next()` arm (Confirmed → Confirmed); alloc out of band (Not confirmed → Not confirmed); seek check not binding (Refuted → Refuted); file count ≠ N (Invalid → Invalid); NA/malformed lines (Not confirmed → Not confirmed; first version crashed here and was fixed before the freeze); empty (Invalid → Invalid) |
| `analyze_cluster.py` | `f0127248c985a5a5b211773f56b6b726e46e5a1cf5b457a6e4775449d5456ca0` | real pre-freeze instcheck (Confirmed → Confirmed); WARN in a seek arm (Not confirmed); throw arm reads all files (Refuted); HFile count changed (Invalid); missing alloc snapshot (Not confirmed); no `RS_PARALLEL_SEEK` thread (Not confirmed); empty alloc snapshot (Not confirmed) — all matched |
| `known_answer.py` | `4bbba5ad8083dc4739f6a2321fa87be6d2caae915dafadb5ce32eb5be6f5a4b6` | — |
| `known-answer-inputs.tar.gz` | `f87b94f2ef1b45e6e9d892916a0c3848b32d9e90971ea60c65a737d3c036a1d6` | — |

End-to-end pre-freeze checks on real output (instcheck sizes, not the design's): unit V = 1 MiB and 2 MiB, N = 4 ([`run1/prefreeze/unit-v1m-readings.txt`](hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/run1/prefreeze/unit-v1m-readings.txt), `unit-v2m-readings.txt`); cluster CELLS = 4 × 1 MiB, arms default / L = 1 / parallel L = 2 MiB, twice ([`run1/prefreeze/cluster-try1/`](hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/run1/prefreeze/cluster-try1/), [`run1/prefreeze/cluster/`](hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/run1/prefreeze/cluster/)). The first cluster instcheck failed C4 at L = 1 by 77 KB because the first batch after start carried ~160 KB/Get of baseline noise; the frozen design adds a discarded warm-up batch and a 512 KiB allowance (A7); the second instcheck passed every band and was checked by hand (WARN lines in the RS log, `seekScanners`/`next` frames in the client message, `RS_PARALLEL_SEEK` threads in the snapshot). measure-lib (`jvm.py` `7905186…`) used for `wait-log`, `wait-exit`, `leftovers`, `version`; per-thread allocation needed its own helper (measure-lib reads attributes, not operations).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-09 22:02–22:17 MST (chain), node clock MST; node0 EST |
| Node | `pc72` (CloudLab `node2`, experiment `jason92-326665`), 40 cores, 125 GiB RAM, node lock held by the coordinator (`jingsong-hbase-s4 o101 …`) |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Maven | 3.6.3 (online; `-Dhadoop.profile=3.0`) |
| Local source copy | `copy-source.sh pc72:…/src` from repository HEAD `672f6ef58` (systems/hbase/source, rel/2.6.7) |
| Distribution | node's built `/mydata/jingsong-s4-hbase/hbase-2.6.7` copied to the run folder (Hadoop 3.4.3 jars) |
| Unit JVM | surefire `-Xmx2200m` (Xmx read 2,051,014,656), Parallel GC |
| RS JVM | standalone HMaster (master + RS + ZK), `HBASE_HEAPSIZE=4g`, CMS (bin/hbase default), allocator pool off, ports 2181/16000/16010/16020/16030 |
| Storage | `/mydata` local disk |
| Full logs | `pc72:/mydata/jingsong-s4-hbase/hbase.table.max.rowsize-seekScanners-maxRowSize-run1/` (run1/unit, run1/cluster, prefreeze/, chain.log; 3.6 MB after trimming) |

## 3. Runbook defects

None during run 1. The design defects found in the audit (Part A lazy control impossible; Part A `next()` NPE; missing allocation copy) were amended before the freeze (A2, A3, A5).

## 4. Run 1

**Scope:** both tiers, all values. **Command log:** [`run1/chain.log`](hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/run1/chain.log), [`run1/unit/unit-run.log`](hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/run1/unit/unit-run.log), [`run1/cluster/cluster-run.log`](hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/run1/cluster/cluster-run.log). Analyzer outputs: [`run1/unit/analyze_unit.out`](hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/run1/unit/analyze_unit.out) (`UNIT_TIER: Confirmed`), [`run1/cluster/analyze_cluster.out`](hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/run1/cluster/analyze_cluster.out) (`CLUSTER_TIER: Confirmed`).

### 4.1 Readings

**Unit tier** (surefire: Tests run 2, Failures 0, Errors 0; V = 4,194,304, N = 12, δ = 30; readings [`run1/unit/readings.txt`](hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/run1/unit/readings.txt))

| L | Part A k (expect) | Part A constructor | S_{k−1} / S_k | Part B outcome (site) | Part B bytes read, median (band) | Part B allocated, median (band) |
|---|---|---|---|---|---|---|
| 1 | 1 (1) | RowTooBigException @ seekScanners | 0 / 4,194,334 | RTBE (seekScanners) | 4,239,928 [4,194,304, 4,325,376] | 8,630,784 [8,388,608, 10,813,440] |
| 8,388,608 | 2 (2) | RTBE @ seekScanners | 4,194,334 / 8,388,668 | RTBE (seekScanners) | 8,479,856 [8,388,608, 8,585,216] | 17,253,064 [16,777,216, 19,529,728] |
| 8,388,808 | 3 (3) | RTBE @ seekScanners | 8,388,668 / 12,583,002 | RTBE (seekScanners) | 12,719,784 [12,582,912, 12,845,056] | 25,872,064 [25,165,824, 28,246,016] |
| 10,485,760 | 3 (3) | RTBE @ seekScanners | 8,388,668 / 12,583,002 | RTBE (seekScanners) | 12,719,784 (same band) | 25,870,704 (same band) |
| 27,262,976 | 7 (7) | RTBE @ seekScanners | 25,166,004 / 29,360,338 | RTBE (seekScanners) | 29,679,496 [29,360,128, 29,884,416] | 60,353,696 [58,720,256, 63,111,168] |
| 50,331,648 | 12 (12) | none (`next()`: NPE, recorded only, A2) | 46,137,674 / 50,332,008 | RTBE (next) | 50,879,136 [50,331,648, 51,183,616] | 103,465,936 [100,663,296, 106,692,608] |
| 1,073,741,824 | 12 (12) | none | 46,137,674 / 50,332,008 | OK, 12 cells | 50,879,136 (same) | 103,443,864 (same) |
| 10,485,760, **lazy** (12 columns named) | — | — | — | RTBE (next), "row info q02, 3 cells" | 50,879,136 (k = 12 band) | 103,457,304 (k = 12 band) |

Validity: every BSETUP line 12 files, memstore 0, block cache null; every get line 12 files. All 5 measured reps per arm identical in bytes read.

**Cluster tier** (n = 20 Gets per batch; baseline b: `rchar` 198 B/Get and alloc 27,700 B/Get (phase A), 200 / 28,186 (phase B); files [`run1/cluster/`](hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous/run1/cluster/))

| L | Run | Observable | Reading (band) | Evidence |
|---|---|---|---|---|
| 1,073,741,824 | 1 (positive control) | rchar/Get − b | 50,345,303 [50,069,504, 51,478,528] | `get-run1.out` |
| | | client result | 20 × OK cells=12 | `get-run1.out` |
| | | RS WARN in window | 0 | `rslog-get-run1.txt`, `warncount.txt` |
| | | RS alloc/Get − b | 230,748,233 (≥ 100,139,008) | `alloc-run1-*.tsv` |
| 27,262,976 | 2 | rchar/Get − b | 29,368,127 [29,097,984, 30,466,048] (k = 7) | `get-run2.out` |
| | | client result | 20 × RowTooBigException, first StoreScanner frame `seekScanners` | `get-run2.out` |
| | | WARN | 0 | `warncount.txt` |
| | | alloc/Get − b | 58,809,396 [58,195,968, 61,046,784] | `alloc-run2-*.tsv` |
| 10,485,760 | 3 | rchar/Get − b | 12,586,084 [12,320,768, 13,656,064] (k = 3) | `get-run3.out` |
| | | client result | 20 × RTBE @ `seekScanners` ("Max row size allowed: 10485760, but row is bigger than that … StoreScanner.seekScanners(StoreScanner.java:429)") | `get-run3.out` |
| | | WARN | 0 | `rslog-get-run3.txt` |
| | | alloc/Get − b | 25,205,794 [24,641,536, 27,361,280] | `alloc-run3-*.tsv` |
| 1 | 4 | rchar/Get − b | 4,195,230 [3,932,160, 5,251,072] (k = 1) | `get-run4.out` |
| | | client result | 20 × RTBE @ `seekScanners` | `get-run4.out` |
| | | WARN | 0 | `warncount.txt` |
| | | alloc/Get − b | 8,419,070 [7,864,320, 10,518,528] | `alloc-run4-*.tsv` |
| 10,485,760 | 5 (parallel seek on) | rchar/Get − b | 50,345,895 [50,069,504, 51,478,528] (k = 12) | `get-run5.out` |
| | | client result | 20 × RTBE @ `next` ("… the row info: r1/f:q02/…, already have process row cells = 3 …") | `get-run5.out` |
| | | WARN | 20 | `rslog-get-run5.txt` |
| | | alloc/Get − b (handlers + 10 `RS_PARALLEL_SEEK` threads) | 100,804,571 [100,139,008, 103,153,664] | `alloc-run5-*.tsv` |
| all | validity | HFiles on disk | 12 at all 16 checks | `hfiles.txt` |
| all | validity | RS alive, no OOM/abort | yes / 0 matches | `alive.txt`, `logs-P*/` |
| all | recorded only | jstat max OU / max used under C = 8, 60 s; conc Gets | run1 1,559 / 1,982 MiB, 352 Gets; run2 2,683 / 3,605, 5,961; run3 2,552 / 3,421, 14,987; run4 655 / 1,726, 42,627; run5 2,613 / 3,374, 4,440 | `jstat-run*.txt`, `conc-run*.out` |

### 4.2 Conclusion and logic

1. **Validity** — valid. Limit reached and passed: the row is 12 × 4,194,334 B of peeked size; every non-default L is below it [observed: `run1/unit/readings.txt` Sk values]. Held fixed: 12 store files throughout both tiers [observed: unit BSETUP/B lines; `run1/cluster/hfiles.txt`]; no block cache (unit `blockcache=null`; cluster CF `BLOCKCACHE => 'false'`, and every Get re-read its blocks: identical per-rep bytes [observed: `readings.txt`; `get-run*.out`]); allocator pool off and parallel seek off in phase A, on in phase B [observed: `run1/cluster/hbase-site-Pfalse.xml`, `hbase-site-Ptrue.xml`]; RS alive, no OOM [observed: `alive.txt`, `analyze_cluster.out`]. The CF-level L was applied by `alter` before each arm [observed: `describe-run*.out`].
2. **Readings** — no gap or outlier among banded readings. Part A's `next()` at L = 48 MiB ended in `NullPointerException@next`, as A2 predicted from source [observed: `readings.txt`]. The recorded-only jstat heap does not follow L (run 2 > run 5 ≈ run 3 > run 1 > run 4) [observed: `jstat-run*.txt`]; under a fixed-duration closed loop the allocation volume per minute is throughput × per-Get bytes (run 1: 352 Gets × 231 MB ≈ 81 GB; run 3: 14,987 × 25 MB ≈ 378 GB) [inferred: from `conc-run*.out` × C4], so the peak heap is not a cap observable; this is the B3g row "heap flat/inconclusive while rchar follows L", and A7 made it recorded only before the run.
3. **Matched row** — B2g "k and bytes read match the table; exception from `seekScanners` for L < 12s → Claim confirmed": Part A k = 1, 2, 3, 3, 7, 12, 12 exactly, constructor throws at `seekScanners` for every L ≤ 26 MiB with S_{k−1} < L ≤ S_k [observed: `analyze_unit.out` U1]; Part B bytes read and allocation in the k-bands and the same throw sites [observed: U2]. B2g "k = 2 at 8,388,608 but 3 at 8,388,808 → confirms `>=` and δ < 200 counted" also holds [observed: U1, δ = 30]. B3g "Runs 1–4 rchar ≈ 48 / 28 / 12 / 4 MiB, seek-path exception, no WARN → Claim confirmed": 50.3 / 29.4 / 12.6 / 4.2 MB [observed: `analyze_cluster.out` C1–C3]; the memory itself follows L too: RS heap allocated per Get 231 / 58.8 / 25.2 / 8.4 MB [observed: C4].
4. **Excluded rows** — B2g "k = 12 for L ≤ 10 MiB, exception only from next()" (Refuted): k = 1–7 and `seekScanners` [observed: U1]. B2g "bytes read ≈ 48 MiB at every L although k < 12": 4.2–29.7 MB [observed: U2]. B2g "allocated ≫ k·V": allocation is 2.06 k·V, the two copies of A5, within band [observed: U2]. B2g "file count ≠ 12": 12 [observed]. B3g "Runs 2–4 rchar ≈ 48 MiB (Refuted)": 29.4 / 12.6 / 4.2 MB [observed: C1]. B3g "Runs 2–4 next() message and WARN": `seekScanners`, WARN 0 [observed: C2, C3]. B3g "Run 5 rchar ≈ run 3 (control did not run)": run 5 50.3 MB, 10 `RS_PARALLEL_SEEK` threads [observed: C1, C4]. B3g "Run 1 rchar ≪ 48 MiB (invalid)": 50.3 MB [observed]. (A8) lazy row: lazy arm read 50.9 MB and threw from `next` [observed: U3].
5. **Observed vs. inferred** — the conclusion rests on observed readings. Inferred: (a) "bytes read = blocks pinned by the sought scanners" — each counted byte goes into a fresh heap block buffer; supported by the observed allocation ≈ 2 × bytes read in both tiers (A5's two copies) [observed: U2, C4]; (b) the allocation in the cluster belongs to these Gets — per-thread deltas on the RS handler and parallel-seek threads only, minus a small-row baseline of 28 KB/Get [observed: `alloc-*.tsv`].
6. **Deviations and gaps** — none from the frozen runbook. Gap: retained (live) heap at the moment of the throw is not measured; allocation per Get and bytes read are the frozen observables (B2d "Not directly observable"). The jstat heap is recorded only (A7).
7. **Core question** — Usage follows the constraint: per Get, the RegionServer reads and allocates heap for k(L) store-file blocks (1, 3, 7 files at L = 1 B, 10 MiB, 26 MiB vs 12 at the default), i.e. at most L plus one cell, and throws `RowTooBigException` from the seek before reading more (parts 3, 1). The cap is real on this path and absent on two others: an explicit-column (lazy-seek) Get at default settings and the non-default parallel seek both read all 12 files at L = 10 MiB and are stopped only later by the `next()` check (parts 3–4).

**Conclusion (one line):** B2g row 1 and B3g row 1 — confirmed (with the lazy and parallel-seek bypasses recorded as their controls predicted).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `hfiles.txt` (16 × n=12), `alive.txt`, `hbase-site-P*.xml`, unit BSETUP lines; freeze (22:02:31 MST, `run1/FREEZE.txt`) precedes `chain start 22:02:37 MST` (`run1/chain.log`). |
| 2. Readings | yes | Re-read `readings.txt` (A L=50331648 line: `next=NullPointerException@next`) and jstat maxima in `analyze_cluster.out`. |
| 3. Matched row | yes | Re-read `get-run3.out` FIRSTMSG (`StoreScanner.seekScanners(StoreScanner.java:429)`), GETRESULT lines of runs 1–4, `analyze_unit.out` U1/U2. |
| 4. Excluded rows | yes | Re-read `get-run5.out` (`StoreScanner.next(StoreScanner.java:689)`, q02, 3 cells), `rslog-get-run5.txt` (20 WARN), `alloc-run5-after.tsv` (10 `RS_PARALLEL_SEEK-regionserver/pc72:16020-*` threads). |
| 5. Observed vs. inferred | yes | Allocation ≈ 2 × bytes read in every throw arm (e.g. unit 25,870,704 vs 12,719,784; cluster 25,205,794 vs 12,586,084). |
| 6. Deviations and gaps | yes | Harness hashes on the node equal the frozen ones (checked before the chain). |
| 7. Core question | yes | Steps follow B1 → B2f/B3f → B2g/B3g rows as audited. |

### 5.2 Run 2?

**No** — 2026-12-10. Both tiers' conclusions rest on observed readings with every frozen band passing; the bypasses are the design's own controls.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (strict = lenient; no owner call).

**Claim tested (B1):** for a whole-row user Get against one CF with N store files of one cell of size s (non-parallel, non-lazy seek), the RS seeks — reads and pins the blocks of — exactly k(L) = min(N, smallest k with k·s ≥ L) files and throws `RowTooBigException` from `seekScanners` when k(L) < N, so bytes read and allocated per Get follow L; with the check bypassed (parallel seek) the same Get reads all N files.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed (B2g row 1) — caps; lazy-seek control read all 12 files (bypass) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-09 |
| Cluster | Confirmed (B3g row 1) — caps; parallel-seek control read all 12 files (bypass) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-09 |

**Feedback filed:** section D of `case-amended.md` (this worker's copy; the coordinator files it).
