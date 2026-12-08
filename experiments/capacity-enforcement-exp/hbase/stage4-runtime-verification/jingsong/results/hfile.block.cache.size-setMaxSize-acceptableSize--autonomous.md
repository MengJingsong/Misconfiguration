# hfile.block.cache.size-setMaxSize-acceptableSize--autonomous — stage-4 results  <!-- file: results/hfile.block.cache.size-setMaxSize-acceptableSize--autonomous.md -->

> **Case:** [`hfile.block.cache.size-setMaxSize-acceptableSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hfile.block.cache.size-setMaxSize-acceptableSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 05:59:36 EST; unit tier 05:59:40–06:01:16 EST; cluster tier
> 06:01:28–06:11:49 EST (main run, then the positive control); self-checked; no run 2. Clocks: session node `pc63` EST; node
> `pc99` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; the RegionServer GC log MST; readings carry Unix
> epoch seconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: every shrink that put
> the accounted size above `0.99 × M'` started one eviction at once (unit: synchronous, within the call; threaded 5 ms; cluster
> 0–1 ms after the tuner's resize line) that left the cache at `≤ 0.95 × M'`, the retained heap fell by 0.99–1.00 × the evicted
> accounted bytes (unit K4 47.2 MB; cluster 204/404/611 MB after GC at 0.3/0.2/0.1 of a 2 GiB heap), and later inserts stayed
> under the new acceptable size; shrinks that kept the size under `0.99 × M'` and growth evicted nothing.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions table:
> B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3/A4 (unit) and A3/A6 (cluster). "§9b–§9e"
> means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hfile.block.cache.size-setMaxSize-acceptableSize--autonomous/`](../harness/hfile.block.cache.size-setMaxSize-acceptableSize--autonomous/).
- Raw excerpts: `hfile.block.cache.size-setMaxSize-acceptableSize--autonomous/run1/` (`unit/`, `cluster/`, `known-answer-results.txt`, `FREEZE.txt`, `case-amended.FROZEN.md`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed in the repository at HEAD `425a1a51f`; sha256 as filed `9be9f8a2bd995f52cba59c63276ed05dfaef296f6f7cd10f197eaf66379486e7`. After the audit's amendments A1–A6 the whole-file sha256 is **`ea0c59dbcf7a0e8dff3f24a654301d75cfb15bdc519f252c35dcac4e6301bc83`**, frozen **2026-12-08 05:59:36 EST** (epoch 1796727576) before any reading (read-only copy `run1/case-amended.FROZEN.md`; hashes and harness md5 in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the `hbase-server` test-compile of the probe (`run1/unit/unit-run-precheck.log`, BUILD SUCCESS), `cluster-run.sh precheck` (distribution copy, conf, tuner jar; no daemon), and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`: pass → Confirmed, refute → Refuted, invalid/no resize → Not confirmed, for both tiers). No amendment after the freeze; section D was added after the verdict, so the final file's hash differs. |
| **Harness** | [`../harness/hfile.block.cache.size-setMaxSize-acceptableSize--autonomous/`](../harness/hfile.block.cache.size-setMaxSize-acceptableSize--autonomous/): `TestAdaptiveLruSetMaxSizeCap.java` (unit probe, `hbase-server`, package `org.apache.hadoop.hbase.io.hfile`), `unit-run.sh`, `s4/FileTargetTuner.java` (B3a's tuner), `jmxread.py` (RS JMX reading / 1-s sampler), `cluster-run.sh` (precheck / main / pc / all), `analyze.py` (the frozen bands of A4 and A6), `amend.py` (writes A1–A6 into the case copy), `known-answer/make.py`. Uncommitted at run time (md5 in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): `LruAdaptiveBlockCache(64 MiB, 64 KiB)`, filled to 0.94 × M0 with 959 real 64 KiB items, then `setMaxSize(M')` for K0 = M0, K1/K2 = just above/below the 0.99 boundary, K3 = M0/2, K4 = M0/4 (+ heap reading and 2048-insert post-shrink load), K5 = 0.05 M0, K6 = 2 M0; Test B with the eviction thread: 5 treatment (M0/2) and 5 control (floor(F/0.97)) trials at fixed phases. Cluster (B3): pseudo-distributed HBase 2.6.7, RegionServer `-Xms2g -Xmx2g` G1, AdaptiveLRU, a deterministic tuner moving `hfile.block.cache.size` online 0.4 → 0.3 → 0.2 → 0.1 → 0.4 on a 1.58 GB table; negative control (target unchanged); positive control (static 0.1 at start-up, same table). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2: the accounted heap of the on-heap L1 cache (`size`), and in B2d/B3d the real heap after GC and the live `LruCachedBlock` count. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit seven `M'` values incl. the unchanged one (K0) and growth (K6); cluster 0.4 (the initial and the default fraction), 0.3, 0.2, 0.1, back to 0.4, and static 0.1 (B2b, B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Unit K4 heap after GC (B2d); cluster `GC.heap_info` after `GC.run` and the class histogram (B3d). Gap named: accounted vs real heap (A3(c)); A3 adds the per-block copy count. |
| A. Core question | usage driven to the limit and past it | Met | Every shrink K2–K5 / 0.3–0.1 starts above the new acceptable size; the post-shrink loads insert 8 × (unit) and 7.4 × (cluster) the new maximum. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f bands exist, but B3f's maxima used decimal `t × H` where the code computes `long × float` in float (644,245,094 vs 644,245,120), "about 47 MB" and "a few blocks" were not exact, and no verdict words. **Amended** (A3, A4, A6). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g cover over-limit, no eviction, delayed eviction, heap not freed, hard limit, tuner idle, controls; A4/A6 add the verdict words and the Partial rule. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Unit: one `evict()` run counted between two readings with no thread (only line 443 can start it); cluster: the TRACE `eviction started` line right after the resize line. |
| B. Logic | alternative explanations and their controls | Partly → Met | The 10-s loop as the trigger is covered by Test B and the cadence; but B3g's "aligned with the `BlockCache evicted` cadence" misread when that INFO line is printed. **Amended** (A3: the cadence line and the ambiguous-step rule). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 and B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | Filed build used `mvn install` (overwrites shared `~/.m2`), `start-hbase.sh` (ssh to localhost fails), `jps`, `hbase classpath` for the tuner (shaded client only: the tuner does not compile), and no `HBASE_OPTS` (CMS + G1 conflict on JDK 8). **Amended** (A1, A5). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Random Test B phases, 15-s waits shorter than the JMX cache needs, region split/compaction not pinned, `shutdown()` NPE for thread-less caches not handled. **Amended** (A2, A5). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, the node's built distribution with `hbase-mapreduce-2.6.7-tests.jar` (`run1/cluster/cluster-run-all.log`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 1.58 GB of HFiles (16 files) vs an 819 MiB cache; RS 2 GiB + master/ZK 1 GiB on 89 GiB free; 687 GB disk free. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `LruAdaptiveBlockCache.java:330-348,388-393,408-409,441-446,467-477,521-552,593-602,723-729,744-865,904-912,1028,1034-1038,1055,1111,1201-1206,1301-1307,1322-1343`; `HeapMemoryManager.java:89-99,123-129,159-196,276-317,319-420`; `MemorySizeUtil.java:95-155,304-329`; `BlockCacheFactory.java:139-154`; `LruCachedBlock.java:35-37,62-63`; `HFileBlock.java:719-727,2214-2218`; `MetricsRegionServerWrapperImpl.java:267-274`; `bin/hbase:158-170,184-186,870-897`. All as cited, except: `shutdown()` dereferences a null eviction thread (`:1343`, A2), and the float products (A3). |

**Retained copies and noise counted before the freeze (A3).** Unit: one 64 KiB `byte[]` per cached item, no second copy
(`asReferencedHeapBlock` retains the same object), victims held only inside `evict()`; real ≈ accounted per block within
0.2 %; ±15 % for GC noise after a discarded warm-up arm. Cluster: one block buffer per cached block plus its wrapper objects,
key and map node; index/bloom blocks counted in `blockCacheCount`; clients stopped, so no RPC holds a block; ±15 % of the
predicted drop for RegionServer idle churn; `OV` = 1 MiB for the fixed overhead (observed 630,176 B), `BC` = 70,000 B per block;
the JMX 10-s cache (readings at 25 s) and the TRACE completion line as the live value.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A5) | Node paths; `copy-source.sh` copy; no `mvn install`/full build (unit: `mvn -pl hbase-server test` online; cluster: copy of the built distribution); `hbase-daemon.sh` start/stop with pid waits; `HBASE_OPTS=-XX:+UseG1GC`; tuner compiled against `lib/*` | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed build overwrites the shared `~/.m2`; ssh to localhost fails; CMS + G1 conflict; `hbase classpath` lacks `HeapMemoryTuner` |
| R2 (A2) | One probe printing readings, warm-up arm W1, finalization + GC before heap readings, `shutdown()` NPE handled, fixed Test B phases | Applied 2026-12-08 | Order-7/14 lessons; `LruAdaptiveBlockCache.shutdown()` NPE with no eviction thread; deterministic control spread |
| R3 (A3) | Float arithmetic of every maximum; copy count; exact eviction relation; 10-s-loop log semantics; JMX staleness; `OV`/`BC` allowances | Applied 2026-12-08 | Last-batch lesson: count every copy, state every allowance |
| R4 (A4, A6) | Frozen bands on claim-needed quantities and verdict words; "a few blocks" and the PC heap recorded only | Applied 2026-12-08 | Order-3 lesson: band only what the claim needs |
| R5 (A5) | `DisabledRegionSplitPolicy`, compactions off, blockingStoreFiles 200, `wal.provider=filesystem`; PC on the same loaded table; growth scan skipped | Applied 2026-12-08 | No HFile change during the steps; same workload for the PC |
| R6 | B3f's decimal maxima (858,993,459 etc.) and the reading of the `BlockCache evicted` line as a strict 10-s tick | Left for stage 3 (recorded in A3 and section D) | Wording of the stage-3 prediction; the bands use A3 |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase, surefire and Maven logs UTC; RS GC log MST (−0700). |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o25 throughout (`jingsong-hbase-s4 o25 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the test, daemons and PE clients; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc99:$R/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at repository commit `425a1a51f` (`run1/copy-source.log`); only the probe class added |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$R/cluster/hbase`; `HBase 2.6.7`, 272 `lib/` entries, `hbase-mapreduce-2.6.7-tests.jar` present |
| Case-file commit / harness commit | case file as at `425a1a51f`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: surefire fork `-Xmx2200m -Xms1000m`, Parallel GC (`PS Scavenge`, `PS MarkSweep`), max heap 2,051,014,656 B; `ClassSize` ARRAY 16, OBJECT 12, REFERENCE 4 (`ENV` line, `run1/unit/lines-TestAdaptiveLruSetMaxSizeCap.txt`). Cluster: RegionServer `-Xmx1g -XX:+UseG1GC -Xms2g -Xmx2g -XX:+UseG1GC` + GC log (the later `-Xmx2g` wins: `HeapMemoryUsage.max` 2,147,483,648); master, ZooKeeper and PE clients `-Xmx1g` G1 (`run1/cluster/cluster-run-all.log`) |
| Storage for node data | `/mydata` (local LVM, 753 GB, 687 GB free); `hbase.rootdir=file://$R/cluster/data/hbase` |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hfile.block.cache.size-setMaxSize-acceptableSize-run1/` (`unit/`: surefire output and reports; `cluster/out/{main,pc}/`: daemon logs, RS GC log, samples, readings, full class histograms, PE outputs), trimmed after the run to 3.6 MB (§8) |

`$R` = `/mydata/jingsong-s4-hbase/hfile.block.cache.size-setMaxSize-acceptableSize-run1`.

## 3. Runbook defects

None during run 1 (the defects found in the audit were amended before the freeze: A1, A2, A5). One observation that differs
from A3's description and changes no reading or band:

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| — | run 1, cluster | A3 (copies per cached block) | A3 described the cached block as an on-heap deep clone of a pooled block. The histograms show `ExclusiveMemHFileBlock` instances (12,239 at P0.4), i.e. the local-FS read path put the blocks on the heap and the cache retained the original (`buf.retain()`). Either way one block buffer per cached block, which is what the bands assume. | none needed | 2026-12-08 | none |

## 4. Run 1

**Scope:** both tiers as amended. Unit: warm-up W1, K0–K6, K4 heap and post-shrink load, Test B (5 + 5 trials). Cluster: main run
(load, fill, idle, negative control, steps 0.3/0.2/0.1, scan at 0.1, growth to 0.4), then the positive control on the same table.
**Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-all.log`. Freeze 05:59:36 EST (epoch 1796727576) is
before every reading: surefire ran 10:59:40–11:01:16 UTC; the cluster 04:01:28–04:11:49 MST.

### 4.1 Readings

**Unit tier** (`run1/unit/lines-TestAdaptiveLruSetMaxSizeCap.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`: 0 failed;
surefire `Tests run: 2, Failures: 0, Errors: 0, Skipped: 0`, `run1/unit/org.apache.hadoop.hbase.io.hfile.TestAdaptiveLruSetMaxSizeCap.txt`;
`WARMUP done` printed before K0). Every case: F = 63,114,016 = ov 50,176 + 959 × b 65,760; no eviction during the fill.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| K0 (M' = M0), K1 (M' = 63,883,052, accP 63,244,224 ≥ F), K6 (2 M0) | no eviction run, 0 evicted, sizeAfter = F, `getMaxSize()` = M' | `ROW K0/K1/K6` |
| K2 (M' = 63,620,011, accP 62,983,812 < F) | 1 run, 41 evicted, sizeAfter 60,417,856 in [60,373,252, 60,554,948] (minP 60,439,012) | `ROW K2` |
| K3 (M0/2) | 1 run, 476 evicted, sizeAfter 31,812,256 in [31,810,950, 31,992,646] | `ROW K3` |
| K4 (M0/4) | 1 run, 718 evicted, sizeAfter 15,898,336 in [15,872,595, 16,054,291] | `ROW K4` |
| K5 (0.05 M0 = 3,355,443) | 1 run, 912 evicted, sizeAfter 3,140,896 in [3,121,910, 3,303,606] | `ROW K5` |
| Exact relation of A3 (recorded) | K2–K5: evicted = ceil((F − minP)/b) and sizeAfter = F − evicted·b ≤ minP, exactly | `analyze-unit.txt` (`U-R2-*`) |
| K4 heap after GC | before 71,986,496, after 24,822,528: drop 47,163,968 = 0.9989 × freed 47,215,680 (band 0.85–1.15) | `ROW K4` |
| K4 post-shrink load (2048 inserts) | max size after any insert 16,555,936 ≤ accP + b 16,675,204; 186 evictions, each leaving 15,898,336 ≤ minP + ov + b; 0 failed inserts (hard limit 19,931,334 never approached) | `POST K4` |
| Test B treatment (thread, M0/2) | 5/5 reached the target at the first 5-ms poll: 5.1–5.2 ms, at phases 515–8519 ms | `TB T1–T5` |
| Test B control (floor(F/0.97), check not fired) | 9481, 7481, 5472, 3452, 1448 ms = the next 10-s wake (5/5 > 1 s) | `TB C1–C5` |
| `shutdown()` with no eviction thread (recorded) | `NullPointerException` in all 8 thread-less caches (W1, K0–K6) | `SHUTDOWN_NPE` lines |
| Warm-up W1 (discarded) | drop 48,387,456 = 1.0248 × freed (1.2 MB of first-run garbage), K4 itself 0.9989 | `ROW W1` |

**Cluster tier** (readings: `run1/cluster/out/main/reading-*.txt`, `samples.txt`, `marks.txt`, `step-*/{rslog.txt,heap_info.txt,histogram-excerpt.txt}`,
`P0.4/`, `scan-0.1/rslog.txt`, `grow-0.4/rslog.txt`, `rs-log-excerpt.txt`; `run1/cluster/out/pc/`; bands by `analyze.py`,
`run1/cluster/analyze-cluster.txt`: 0 failed. H = 2,147,483,648; load 1,500,000 rows in 44 s → 16 HFiles, 1,584,746,452 B
(`store-files.txt`); fill scan 1,500,000 rows in 76 s.)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 0.4 (start) | main | Allocating / tuner / size+free | `Allocating BlockCache size=819.20 MB`, `Starting, tuneOn=true`; empty cache size 630,176 (= the overhead), size+free 858,993,472 | `rs-log-excerpt.txt`, `reading-start.txt` |
| 0.4 | fill | max sample / evicted | 844,800,704 ≥ minS 816,043,776 (≤ acc 850,403,520); 11,659 blocks evicted by P0.4 | `samples.txt`, `reading-P0.4.txt` |
| 0.4 | negative control (15 s) | resize / evictions / tuner | no resize line, no positive eviction, 3 × `No changes made by HeapMemoryTuner` | `P0.4/rslog-nc.txt` |
| 0.4 | P0.4 | plateau / heap / live blocks | 816,023,192 in [815,973,776, 817,092,352]; heap after GC B0 = 1,072,658,432; live `LruCachedBlock` 12,175 = `blockCacheCount` | `reading-P0.4.txt`, `P0.4/heap_info.txt`, `P0.4/histogram-excerpt.txt` |
| 0.3 | step | resize → eviction | `Setting block cache heap size to 644245120` at 11:05:16,591; `eviction started; Attempting to free 194.54 MB of total=778.22 MB` at 16,592 (1 ms; previous eviction-start 3.78 s earlier, not aligned); completed at 16,603 (`total=583.63 MB`); next wake 10.0 s after the eviction ends prints `BlockCache evicted (MB): 194` | `step-0.3/rslog.txt` |
| 0.3 | step | plateau / heap / live | 611,978,720 ≤ minS + OV 613,081,408 (minS 612,032,832), size+free 644,245,120; heap drop 203,636,736 = 0.998 × predicted 204,010,934; live 9,127 = JMX count, ratio 1.000 | `reading-P0.3.txt`, `step-0.3/heap_info.txt`, `step-0.3/histogram-excerpt.txt` |
| 0.2 | step | resize → eviction | resize to 429,496,736; eviction start 0 ms later (4.99 s after the previous wake), free 194.51 MB | `step-0.2/rslog.txt` |
| 0.2 | step | plateau / heap / live | 407,970,472 ≤ 409,070,464, size+free 429,496,736; drop 403,831,808 = 0.990 × 408,021,899; live 6,082, ratio 0.999 | `reading-P0.2.txt`, `step-0.2/*` |
| 0.1 | step | resize → eviction | resize to 214,748,368; eviction start 0 ms later (4.90 s after the previous wake), free 194.51 MB | `step-0.1/rslog.txt` |
| 0.1 | step | plateau / heap / live | 204,003,528 ≤ 205,059,520, size+free 214,748,368; drop 610,741,248 = 0.998 × 612,032,849; live 3,036, ratio 0.997 | `reading-P0.1.txt`, `step-0.1/*` |
| 0.1 | scan (1.5 M rows, 81 s) | max size | max of 89 samples 209,773,424 and of 187 eviction-start totals 212,724,613 ≤ 1.2 × acc 255,121,056 (also ≤ acc + 16 BC 213,720,880, recorded); 185 positive evictions; 0 refusals | `samples.txt`, `scan-0.1/rslog.txt`, `refusal-count.txt` |
| 0.1 | after scan + 25 s | plateau | 204,003,528 ≤ 205,059,520 | `reading-P0.1-after-scan.txt` |
| 0.4 (growth) | main | resize / evictions / size | resize to 858,993,472; no positive eviction; size 204,003,528 unchanged; size+free 858,993,472 | `grow-0.4/rslog.txt`, `reading-P-grow.txt` |
| 0.1 static | positive control (same table) | Allocating / plateau | `Allocating BlockCache size=204.80 MB`, no resize line, evictions during the scan; plateau 203,943,976 ≤ 205,059,520, 59,552 B from the main run's 204,003,528; live 3,047 | `pc/rs-log-excerpt.txt`, `pc/reading-PC.txt`, `pc/PC/histogram-excerpt.txt` |
| 0.1 static | positive control | heap after GC (recorded) | 237,310,976 vs main B0 − 612 MB = 460,625,583 (different JVM, A6) | `pc/PC/heap_info.txt` |
| all | main | heap occupancy alarm (recorded) | 0 alarm lines; `aboveLWM=0` in every reading | `rs-log-excerpt.txt`, `reading-*.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: surefire 2/0/0, both `DONE` lines, every fill reached F = 63,114,016 in [0.94 M0, 0.94 M0 + b) with no
   eviction **[observed: `unit/analyze-unit.txt`, U-V0–U-V3]**. Cluster: H = 2 GiB on G1, the AdaptiveLRU cache at 819.20 MB, tuner
   on, the fill reached minS(0.4) with evictions, and every step has its resize line **[observed: `cluster/analyze-cluster.txt`
   C-V1–C-V3, `rs-log-excerpt.txt`]**. Hold-fixed settings: memstore fraction 0.4 in every resize line (`memstore heap size to
   858993472`), no split/compaction (16 store files, `store-files.txt`), clients stopped during the steps (`marks.txt`) **[observed]**.
   Valid.
2. **Readings.** Nothing contradicts another. The unit treatment delay of 5 ms is the poll period (the eviction completed before
   the first poll after the call) **[inferred: the loop sleeps 5 ms before its second check]**. The PC heap is 223 MB below the
   main run's B0 − 612 MB; it is recorded only (A6) **[inferred: the main RegionServer took the 1.5 M-row load, so its
   MemStoreChunkPool (max 368 × 2 MB, `rs-log-excerpt` start-up lines) retains chunks the PC RegionServer never allocated]**.
3. **Matched rows.** Unit, B2g "K2–K5: one eviction run, `sizeAfter` within the predicted band → line 443 triggers and caps the
   operand at about 0.95 × M'", "K0, K1, K6: no eviction, `sizeAfter = F` → the check is exactly `size > 0.99 × M'`" and "Test B
   treatment ≤ 1 s in all trials; control spread 0–10 s → the immediate shrink is due to line 443" **[observed: `ROW K0–K6`,
   `TB T1–C5`]**. Cluster, B3g "Each step: resize line, eviction start within 1 s, plateau ≤ 0.95 M' + ov → line 443 enforces the
   new maximum at once", "Heap-after-GC and live `LruCachedBlock` fall by the predicted amounts → real heap follows the resized
   limit" and "Positive control plateau ≈ the 0.1 step plateau" **[observed: `step-*/`, `pc/`]**.
4. **Excluded rows.** Unit: "K1 evicts" — K1 0 runs; "K2–K5 `sizeAfter > 0.99 × M' + b` or no eviction run" — all one run, all
   ≤ minP; "K4 heap drop < 0.6 × (F − sizeAfter)" — 0.9989; "K4 post-shrink max > 1.2 × 0.99 × M'" — max 16,555,936 < accP;
   "Test B treatment similar to control" — 5 ms vs 1.4–9.5 s; "Fill evicts" — no **[observed]**. Cluster: "plateau above
   0.99 M' + a few blocks > 15 s after a resize" — all ≤ minS(t); "eviction only at the next `BlockCache evicted` tick" — 0–1 ms
   after the resize, 3.8–5.0 s from the previous wake; "`blockCacheSize` falls but heap after GC does not" — 0.990–0.998 of the
   prediction; "0.1 with scan > 1.2 × 0.99 M'" — max 212.7 MB < 255.1 MB; "tuner did not act / alarm" — three resize lines, 0
   alarms; "negative control shows evictions" — none **[observed]**.
5. **Observed vs. inferred.** The conclusion rests on observed values only. Inferred and not load-bearing: that the unit Test A
   eviction came from line 443 (it is the only caller of `evict()` between the two readings with no thread and no insert:
   source, B2d); that the cluster eviction was the `notifyAll` from line 443 rather than the periodic wake (0–1 ms after the
   resize line, not aligned, and the following wake is 10.0 s after it ends, as A3 derives for a notify wake); the PC heap
   explanation (part 2).
6. **Deviations and gaps.** A3's "deep clone" description vs `ExclusiveMemHFileBlock` (§3): no effect. The optional growth
   scan was not run (A5). The JMX samples are cached ≤ 10 s; the post-shrink maximum also uses the live TRACE totals.
7. **Core question.** Usage followed the constraint: shrinking the cache maximum (the runtime form of `hfile.block.cache.size`)
   to M' made the very check under test start an eviction at once that brought the accounted size to ≤ 0.95 × M' (parts 1, 3),
   the retained heap fell by the evicted bytes (parts 3, 4), and later inserts were held under 0.99 × M' (unit) and 1.2 × 0.99 ×
   M' (cluster); a shrink that left the size under the acceptable level, an unchanged target and growth evicted nothing (part 4),
   and a cache sized 0.1 at start-up plateaued at the same level as one shrunk to 0.1 (part 3). The constraint caps usage.

**Conclusion (one line):** unit B2g rows 1, 2 and the Test B row, cluster B3g rows 1, 2 and the positive-control row —
**confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit/org.apache.hadoop.hbase.io.hfile.TestAdaptiveLruSetMaxSizeCap.txt` (2/0/0/0), the `ROW` fill fields, `cluster/cluster-run-all.log` (RS cmdline, `Allocating BlockCache size=819.20 MB`, `tuneOn=true`), `reading-start.txt` (heapMax 2147483648). |
| 2. Readings | yes | `TB` lines: T delays 5.1–5.2 ms; C delays match 10 s − phase (e.g. C1 phase 519 → 9481). PC heap note is marked inferred and not banded. |
| 3. Matched row | yes | `ROW K2–K5` (evRuns=1, sizeAfter ≤ minP); `step-0.3/rslog.txt` lines at 11:05:16,591 / ,592 / ,603 / 11:05:26,603 re-read; `reading-P0.{3,2,1}.txt`; `heap_info.txt` used 848654K / 653151K / 451091K vs 1047518K; histogram excerpts 9127 / 6082 / 3036 vs 12175. |
| 4. Excluded rows | yes | `ROW K1` evRuns=0; `POST K4` maxSize 16555936; `scan-0.1/rslog.txt` largest total 202.87 MB; `P0.4/rslog-nc.txt` only negative "Attempting to free"; `rs-log-excerpt.txt` no "above heap occupancy alarm". |
| 5. Observed vs. inferred | yes | The inferred trigger attributions agree with the observed cadence (the wake after each resize eviction comes 10.0 s after it ends: 11:05:26,603, 11:06:01,605, 11:06:36,515, `step-*/rslog.txt`). |
| 6. Deviations and gaps | yes | Histogram class names re-read (`ExclusiveMemHFileBlock`). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob at four unit and three cluster values plus the static control; direct disallow evidence (one eviction run between two readings; TRACE eviction-start 0–1 ms after each resize). |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on observed readings with wide margins against every band; nothing in §5.1 is
unsettled, and the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested** (B1): when the RegionServer's L1 `LruAdaptiveBlockCache` is shrunk from M to M' < M through `setMaxSize`, then if
its accounted size S exceeds 0.99 × M' the check at line 443 starts an eviction at once (well under 1 s, not on the 10-s cycle)
that brings S to at most about 0.95 × M' (plus overhead and one block); if S ≤ 0.99 × M' no eviction is started; the heap
retained by cached blocks falls by about the evicted bytes; later caching keeps S ≤ 1.2 × 0.99 × M'.
"Confirmed" below means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g rows "K2–K5 one eviction run, sizeAfter in band", "K0, K1, K6 no eviction", "Test B treatment ≤ 1 s; control spread 0–10 s") | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g rows "Each step: resize line, eviction start within 1 s, plateau ≤ 0.95 M' + ov", "Heap-after-GC and live `LruCachedBlock` fall by the predicted amounts", "Positive control plateau ≈ the 0.1 step plateau") | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); B3's static-0.1 positive control was run and matched (203,943,976 vs
204,003,528).

**Findings beyond the verdict** (for the owner):
- `LruAdaptiveBlockCache.shutdown()` (`:1343`) and `LruBlockCache.shutdown()` (`:1198`) call `evictionThread.shutdown()` with
  no null check, so `shutdown()` of a cache built with `evictionThread=false` (the test constructor) throws
  `NullPointerException` (8 of 8 thread-less caches here, `SHUTDOWN_NPE`). Test-path only; the RegionServer always has a thread.
- A resize wake restarts the eviction thread's 10-s wait; the next `BlockCache evicted (MB)` INFO line, 10 s later, reports
  the MB freed by the resize (194 at each step). This line is not a fixed 10-s clock.
- The cache maximum after a tuner step is `(long)(heapMax × fraction)` in float: 644,245,120 for 0.3 of 2 GiB, not
  644,245,094 (±64 B; harmless).

**Node state after the run:** no java process, no listener on 2181/16000/16010/16020/16030, no helper process; run folder
trimmed (source copy, distribution copy, data dirs and tuner classes deleted) to 3.6 MB:
`pc99:/mydata/jingsong-s4-hbase/hfile.block.cache.size-setMaxSize-acceptableSize-run1/`.

**Feedback filed:** the case file's section D "Stage-4 feedback" (in `case-amended.md`, with A1–A6 as dated amendments; the
coordinator files it). No section of the claim needed a correction; R6 is left for stage 3.
