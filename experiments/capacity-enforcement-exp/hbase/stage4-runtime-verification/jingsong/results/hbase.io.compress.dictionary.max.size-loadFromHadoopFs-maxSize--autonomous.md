# hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous — stage-4 results  <!-- file: results/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous.md -->

> **Case:** [`hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 05:19:08 EST; unit tier 05:19:13–05:19:46 EST; cluster tier
> 05:20:00–05:43:36 EST; self-checked; no run 2. Clocks: session node `pc63` EST; node `pc99` shell MST = EST − 2 h; HBase
> and probe log lines UTC = EST + 5 h.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps. Unit: a dictionary of
> L bytes was kept (one `byte[L]`) only when L ≤ M, and a refused load allocated 33,614,392 B whatever L (10 MiB + 1 B, 64 MiB,
> 512 MiB) at M = 10 MiB and 134,278,504 B at M = 64 MiB − 1; with M = 1 GiB the 512 MiB file exhausted the 384 MiB heap. Cluster:
> the RegionServer kept exactly one cache-held `byte[67108864]` at M = 128 MiB and 64 MiB, and none at 64 MiB − 1 and the 10 MiB
> default, where every open attempt logged `is too large, limit=<M>` and the region stayed closed.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions table:
> B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3/A4 and A6. "§9b–§9e" means B2a–B2e or B3a–B3e,
> and the case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous/`](../harness/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous/).
- Raw excerpts: `hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous/run1/` (`unit/`, `cluster/<run>/`, `instcheck/`, `FREEZE.txt`, `case-amended.FROZEN.md`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `92ee0b04e`; repository HEAD `425a1a51f` at the freeze. sha256 as filed: `9a3e0a599a684d493daf1ee60d08fdff52efecff8b7c6864c73845c1c62a4df4`. After the audit's amendments A1–A7 the whole-file sha256 is **`498fff2418f27df3089fdfdc02df2d9ef4f249725cf366921f77763f18f9e485`**, frozen **2026-12-08 05:19:08 EST** (10:19:08 UTC, node 03:19:09 MST) before any reading (`run1/FREEZE.txt`, read-only copy `run1/case-amended.FROZEN.md`). Only instrument checks ran before the freeze: the probe's `selftest` mode (3 JVMs), the jhat known-answer JVM, and the two analysis scripts on synthetic inputs (`run1/instcheck/`). |
| **Harness** | [`../harness/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous/`](../harness/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous/): `DictCapProbe.java` (unit probe, modes `one`/`two`/`zstd`/`selftest`), `unit-run.sh` (`prep`, `run`), `analyze-unit.py`; `cluster-run.sh` (`all`, `teardown`), `jhat-oql.sh` (instrument (b)), `HoldBytes.java` (its known-answer check), `analyze-cluster.py`. md5 of each at the freeze in `run1/FREEZE.txt`; run 1 used these files unchanged. Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): fresh JVM per run, `-Xms384m -Xmx384m -XX:+UseParallelGC`; M ∈ {unset = 10485760, 67108864, 67108863, 1073741824}; L ∈ {1 MiB, 10 MiB, 10 MiB + 1, 64 MiB, 512 MiB}; U1–U7 three times, U8, U9. Cluster (B3): pseudo-distributed HBase 2.6.7 (HQuorumPeer, HMaster, HRegionServer, 1 GiB heap each), table `dictcap` with ZSTD and a 67,108,864-byte dictionary per CF; M ∈ {134217728 (W, K1), 67108864 (K2), 67108863 (K3), absent = 10485760 (K4)}, control C (112,640-byte dictionary), K5 (write path at the default). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the heap `byte[]` one dictionary keeps, and the bytes a load allocates (`DictionaryCache.java:130-154`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: default, L, L − 1, 1 GiB; B3b: 128 MiB, L, L − 1, default. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Thread-allocated bytes and retained heap after full GC (unit); live heap dump array lengths and `[B` totals in the RegionServer (cluster). B2d/B3d name what cannot be observed (`len`; native DDict copies). |
| A. Core question | usage driven to the limit and past it | Met | L = M, M + 1, 6.4·M, 51·M (unit); L = M, M + 1, 6.4·M (cluster). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | "≈ 42 MiB", "±10 % plus 2 MiB", "≈ 0" had no source-derived exact values or stated instrument allowance. **Amended** (A3): exact allocation per run from the `ByteArrayOutputStream` doubling, bands [pred − 256 KiB, pred + 2 MiB], retained bands, with the reasons. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g rows had no verdict words and some vague thresholds ("a few MiB"). **Amended** (A4, A6). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Disallow evidence: `is too large, limit=<M>` in the exception chain (unit) and RS log (cluster), `contains=false` / no cache-held array. |
| B. Logic | alternative explanations and their controls | Partly → Met | A same-length transient buffer (a refused attempt in flight at M = L − 1 holds a `ByteArrayOutputStream` array of exactly 67,108,864 B) could be mistaken for a kept dictionary in a heap dump. **Amended** (A5/A6): instrument (b) reports referrer classes; only a Guava-cache-held array counts as kept. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 and B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | Filed runbook used `mvn install` (would overwrite the shared `~/.m2`), a fresh build, `start-hbase.sh`/`stop-hbase.sh` (ssh to localhost fails on these nodes) and `jps`. **Amended** (A1, A5). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Warm-up left the first cache/logging/exception path inside the measured window (orders 3/7/14 lesson). **Amended** (A2): discarded warm-up arm through the same `getDictionary` path, cache reset by reflection, finalization + GC before every reading. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 1.8.0_514 with jhat/jcmd/jmap, built rel/2.6.7 distribution with `hbase-compression-zstd-2.6.7.jar` and `zstd-jni-1.5.7-2.jar` in `lib/` on `pc99`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Files 0.6 GB on `/mydata` (688 GB free); 384 MiB unit heaps; 3 × 1 GiB daemons + 3 GiB jhat on a 125 GiB node; ≈ 25 min cluster. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `DictionaryCache.java:46-47,62-96,130-154`; `ZstdCodec.java:61-69,167-191`; `ZstdCompressor.java:45-56,141-148`; `ZstdDecompressor.java:44-53,149-156`; `ZstdHFileDecompressionContext.java:66-75`; `HFileInfo.java:353,414-420`; `Compression.java:563-570`; `HFileBlockDefaultEncodingContext.java:80-100`; `AssignmentManager.java:148-149`. |

**Retained copies and noise counted before the freeze (A3, A6).** Unit: a load of C buffered bytes allocates 2·cap(C) − 8192 B in
`ByteArrayOutputStream` growth (cap = 8192·2^k ≥ C); an accepted load adds the `toByteArray()` copy (L) and keeps only that copy (the
cache value); a refused load buffers the largest multiple of 8192 ≤ M and keeps nothing; small in-window objects +2 MiB, read-size
variance −256 KiB. Cluster: exactly one Java-heap copy of an accepted dictionary (the `DictionaryCache` value); zstd-jni 1.5.7-2's
`ZstdDictCompress`/`ZstdDictDecompress` byte[] constructors copy into native memory only (`javap`: their only field is a
`ByteBuffer sharedDict` used by the ByteBuffer constructors); `ZstdCodec.dictionary` is null in the RS (no dictionary in
`hbase-site.xml`). `[B` totals also move with MSLAB chunks (2 MiB, pooled after a flush), cached data blocks and meta writes, so they
are recorded, not banded (except the filed "claim wrong" threshold K3/K4 ≥ C + 48 MiB).

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Run folder on `pc99`; `copy-source.sh` copy (for `zstd.test.dict`); no `mvn install`: compile/run the probe against the node's built distribution jars; JDK 8; explicit `-XX:+UseParallelGC` | Applied 2026-12-08, uncommitted (frozen sha256 above) | Shared `~/.m2`; reproducible heap |
| R2 (A2) | Discarded warm-up arm through `getDictionary` (refused and accepted), reflective reset of `DictionaryCache.CACHE`, finalization + GC ×2 before each reading; `selftest` known answer | Applied 2026-12-08 | Orders 3/7/14 lesson (first-baseline noise) |
| R3 (A3) | Exact allocation/retained predictions from the source, with stated allowances; U8/U9 recorded only | Applied 2026-12-08 | Last-batch lesson (count every copy; state the allowance); order-3 lesson (band only what the claim needs) |
| R4 (A4) | Verdict words and refutation thresholds for B2g | Applied 2026-12-08 | Group B |
| R5 (A5) | Distribution copy, `hbase-daemon.sh` start/stop with pid waits, logs moved per lifetime, RS pid by `-Dproc_regionserver`, GC/finalization before histogram, jhat OQL with referrers (known-answer checked) | Applied 2026-12-08 | ssh to localhost fails; log4j appends across restarts; same-length transient buffer |
| R6 (A6) | Cluster bands on (a), (b) cache-held arrays, (e), RS alive; (c), (d), K5 recorded; verdict words | Applied 2026-12-08 | Group B; order-3 lesson |
| R7 (A7) | Cleanup and trim on the shared node | Applied 2026-12-08 | Safety rules |
| R8 | State in the file that the knob is read once per JVM and that the loader ignores its key (A3 step 7) also means a second dictionary path is never size-checked; and that a refusal at region open makes the master retry for ever and at flush aborts the RS | Left for stage 3 (results §8 findings) | Not needed for the verdict |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08 |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665…`), 32 cores, 125 GiB RAM; node lock held by the coordinator (`jingsong-hbase-s4 o22 …`, checked before each tier) |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK 1.8.0_514 (`/usr/lib/jvm/java-8-openjdk-amd64`); jhat/jcmd/jmap from the same JDK |
| Ant (`ant -version`) | n/a (HBase); Maven 3.6.3 present but not used (no Maven step in this design) |
| Local source copy | `copy-source.sh` of `systems/hbase/source/` (rel/2.6.7) at repository HEAD `425a1a51f` → `$R/src` (used for `zstd.test.dict`, 112,640 B); binaries: copy of the node's rel/2.6.7 distribution built 2026-12-07 (`HBase 2.6.7`, `hbase-compression-zstd-2.6.7.jar`, `zstd-jni-1.5.7-2.jar`, Hadoop 3.4.3 jars) |
| Case-file commit / harness commit | `92ee0b04e` / not committed (files above, md5 in `run1/FREEZE.txt`) |
| Storage for node data | local `/mydata` (753 GB LV) |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize-run1/` (`logs-unit/`, `unit/*.out`, `logs-cluster/all.log`, `runs/<run>/` incl. every daemon log and full histograms) |

## 3. Runbook defects

None. The runbook adaptations to these nodes (A1, A5) were made before the freeze. One cosmetic analysis glitch, found after the
readings and not fixed: `analyze-unit.py`'s regex reads U8's `RETAINED12` line as a second `RETAINED1` (printed
`'RETAINED1': '2 2103344'` in the recorded-only U8 line of `run1/unit/analysis.txt`); U8 is not banded, no banded run prints a
`RETAINED12` line, and the raw `run1/unit/U8.out` holds `RETAINED1 1052824` and `RETAINED12 2103344`.

## 4. Run 1

**Scope:** both tiers, all values, as frozen. **Command log:** `run1/unit/run.log`, `run1/instcheck/unit-prep.log`,
`run1/cluster/all.log`.

### 4.1 Readings

**Unit tier** (fresh JVM each; `run1/unit/U<n>[.r2|.r3].out`; bands checked by `run1/unit/analysis.txt`: 96 PASS, 0 MISS, 0 REFUTE)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Instruments (before freeze): `new byte[1048576]` | allocated 1,048,592 B, retained 1,048,592 B, in 3 of 3 JVMs | `run1/instcheck/unit-prep.log` |
| U1 M = 10485760, L = 10485760 | `OK len=10485760`; alloc 44,089,840 (pred 44,032,000, +57,840); retained 10,490,952 / 10,490,560 / 10,490,952; `contains=true` | `U1.out`, `U1.r2.out`, `U1.r3.out` |
| U2 M = 10485760, L = 10485761 | FAIL `…IOException: Dictionary file:///…/f10M1 is too large, limit=10485760`; alloc 33,614,392 ×3 (pred 33,546,240, +68,152); retained 6,256; `contains=false` | `U2*.out` |
| U3 M = 10485760, L = 64 MiB | FAIL `limit=10485760`; alloc 33,614,248 ×3; retained 6,248; `contains=false` | `U3*.out` |
| U4 M = 10485760, L = 512 MiB (> heap) | FAIL `limit=10485760`, no OOM; alloc 33,614,392 ×3; retained 6,256; `contains=false` | `U4*.out` |
| U2/U3/U4 independence of L | U3 − U2 = −144 B, U4 − U2 = 0 B in each repetition (band ±256 KiB) | `analysis.txt` |
| U5 M = 67108864 = L | `OK len=67108864`; alloc 201,377,200 / 201,377,200 / 201,377,504 (pred 201,318,400); retained 67,114,960 / 67,114,960 / 67,115,264; `contains=true` | `U5*.out` |
| U6 M = 67108863 = L − 1 | FAIL `limit=67108863`; alloc 134,278,504 / 134,278,504 / 134,278,808 (pred 134,209,536); retained 7,152 / 7,152 / 7,456; `contains=false` | `U6*.out` |
| U7 M = 1 GiB, L = 512 MiB (positive control) | `…ExecutionError: java.lang.OutOfMemoryError: Java heap space` ×3; 268,491,128 / 268,490,384 / 268,490,384 B allocated before the OOM (growth to the 128 MiB array, failing at the 256 MiB step) | `U7*.out` |
| U8 (recorded): f1M then key f64M | RESULT1 `OK len=1048576`; RESULT2 `OK len=1048576 sameArray=false sameContent=true`; ALLOC2 3,191,712; log: `Loading file …/f1M` then `Loaded dictionary from …/f64M (size 1048576)` — the f64M file is never opened | `U8.out` |
| U9 (recorded, gate for B3) | `ROUNDTRIP ok in=1048576 compressed=18432 dictLen=67108864` | `U9.out` |

**Cluster tier** — `run1/cluster/<run>/`; analysis `run1/cluster/analysis.txt` (all banded checks PASS)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 134217728 | W (create/put/flush) | (a) | `Loaded dictionary from …dict64M (size 67108864)` ×1 (flush thread, 10:20:41 UTC); no `too large` | `W/a-rs-log-lines.txt`, `W/a-counts.txt` |
| 134217728 | W | (e) | `5000 row(s)`, load exit 0 | `W/e-count.txt` |
| 134217728 | W | (b) | 1 live `byte[]` ≥ 8 MiB: `67108864 REFS …LocalCache$StrongValueReference` | `W/b-oql.txt` |
| 134217728 | W | (c), (d) | `[B` 76,249,192 B (C + 63.9 MiB); VmRSS 831,676 kB | `W/c-byte-arrays.txt`, `W/d-rss.txt` |
| 134217728 | K1 (restart) | (a), (e), (b), (c) | `Loaded … (size 67108864)` ×1 by `StoreFileOpener` (region-open path); 5000 rows; 1 cache-held `byte[67108864]`; `[B` 70,001,032 (C + 57.9 MiB) | `K1/*` |
| 67108864 (= L) | K2 | (a), (e), (b), (c) | `Loaded … (size 67108864)` ×1, no refusal; 5000 rows; 1 cache-held `byte[67108864]`; `[B` 69,985,096 (C + 57.9 MiB) | `K2/*` |
| 67108863 (= L − 1) | K3 | (a) | 10 `Loading file …dict64M`, 40 lines with `is too large, limit=67108863` (cause chains); no `Loaded`; master `TransitRegionStateProcedure … Retry=n of max=2147483647` | `K3/a-rs-log-lines.txt`, `K3/a-counts.txt`, `K3/a-master-log-lines.txt` |
| 67108863 | K3 | (e) | count failed: exit 1, `RetriesExhaustedException … NotServingRegionException` | `K3/e-count.txt`, `K3/e-count.out` |
| 67108863 | K3 | (b), (c), alive | 0 live `byte[]` ≥ 8 MiB; `[B` 2,943,656 (C − 6.0 MiB); RS alive before and after | `K3/b-oql.txt`, `K3/c-byte-arrays.txt`, `K3/rs-alive.txt` |
| absent (10485760) | K4 | (a), (e), (b), (c), alive | 9 attempts, 36 lines `is too large, limit=10485760`, no `Loaded`; count exit 1; 0 arrays ≥ 8 MiB; `[B` 2,914,696 (C − 6.1 MiB); RS alive | `K4/*` |
| absent (10485760) | C (112,640-byte dictionary) | (a), (e), (b), (c) | `Loaded dictionary from …small (size 112640)`; 5000 rows; 0 arrays ≥ 8 MiB; `[B` 9,262,400 | `C/*` |
| all | — | heap/GC | `-XX:MaxHeapSize=1073741824 -XX:+UseConcMarkSweepGC -XX:+UseParNewGC` | `<run>/vm-flags.txt` |
| absent (10485760) | K5 (write path, recorded) | (a), (e), alive | 4 lines `is too large, limit=10485760` during the flush (10:33:24 UTC), `DroppedSnapshotException` ×2, `ABORTING region server … Replay of WAL required` ×1; RS dead; the shell flush hung until the 600 s load timeout (exit 124, puts done) | `K5/a-rs-log-lines.txt`, `K5/a-counts.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Both tiers valid. Unit: each run was a fresh JVM with the stated heap and GC [observed: `run1/unit/U1.out` PROBE line
   `maxHeap=385875968 gc=PS Scavenge,PS MarkSweep, java=1.8.0_514`]; the warm-up arm ran before each measured call [observed:
   WARMUP lines in every `U*.out`]; the instruments read a known allocation exactly [observed: `run1/instcheck/unit-prep.log`]; usage
   was driven past each M (L up to 51·M) [observed: U2–U4, U6]. Cluster: the knob was the only change between K runs [observed:
   `run1/cluster/all.log` "hbase-site.xml knob" lines]; every RS was a fresh JVM with 1 GiB heap [observed: `<run>/vm-flags.txt`];
   the dictionary was requested in every run [observed: `Loading file` lines in each `a-rs-log-lines.txt`]; C worked [observed:
   `C/a-counts.txt`, `C/e-count.txt`].
2. **Readings.** No gap or outlier. Allocations sit 57–69 KB above the exact source predictions (small in-window objects, inside the
   +2 MiB allowance) and repeat to within 304 B [observed: `run1/unit/analysis.txt` REPEAT lines]. Cluster `[B` deltas met even the
   filed ±10 MiB comparisons, which A6 had made recorded-only [observed: `run1/cluster/analysis.txt` RECORDED (c) lines]. No live
   array ≥ 8 MiB other than the cache-held dictionary appeared in any dump [observed: `<run>/b-oql.txt`].
3. **Matched row.** Unit B2g (A4 Confirmed — caps): "U1 OK, U2 FAIL, U5 OK, U6 FAIL — boundary is `len > M`" [observed: U1/U5
   `OK len=L`, U2/U6 `too large, limit=M`]; "U2, U3, U4 allocation equal …, all ≤ 4 × M — refused loads are bounded by M, not L"
   [observed: 33,614,392 / 33,614,248 / 33,614,392 B for L = 10 MiB + 1 / 64 MiB / 512 MiB]; "U1/U5 retained ≈ L, U2–U4/U6 ≈ 0 —
   kept heap = L iff L ≤ M" [observed: retained 10,490,952 and 67,114,960 vs 6,248–7,456 B]; "U7 OOM while U4 (same file) clean —
   the cap is what prevents heap exhaustion" [observed: `U7*.out`, `U4*.out`]. Cluster B3g row 1 (A6 Confirmed — caps): "W/K1/K2
   keep exactly one `byte[67108864]`, K3/K4 none, with the matching log lines — heap held for the dictionary follows the limit"
   [observed: `W|K1|K2/b-oql.txt` one cache-held 67108864; `K3|K4/b-oql.txt` none; log counts in `a-counts.txt`].
4. **Excluded rows.** Unit "U4 allocation ≥ 100 MiB, or U4 OOM — claim wrong": U4 = 33.6 MB, FAIL `too large` [observed: `U4*.out`].
   "Any FAIL run with retained ≈ L or `contains=true` — claim wrong": max retained 7,456 B, all `contains=false` [observed: `U2–U4,
   U6*.out`]. "U7 succeeds": it OOMed ×3. "U9 fails": `ROUNDTRIP ok`. Cluster "K3 or K4 shows a `byte[67108864]`, or count succeeds
   with the dictionary — claim wrong": none held, counts failed [observed: `K3|K4/b-oql.txt`, `e-count.txt`]. "K2 refused": K2
   loaded and served 5000 rows [observed: `K2/a-counts.txt`]. "K3/K4 `[B` ≈ W": K3/K4 are 73 MB below W [observed:
   `c-byte-arrays.txt`]. "W fails with `Not a ZStandard dictionary`": W loaded and counted 5000. "C fails": C counted 5000. "No
   `Loaded`/`too large` line": every run has one.
5. **Observed vs. inferred.** The conclusion depends on two inferred statements: (i) [inferred: a live `byte[]` referenced by
   `LocalCache$StrongValueReference` is the `DictionaryCache` value] — the only Guava `LoadingCache<String, byte[]>` on the
   load path is `DictionaryCache.CACHE` (`DECOMPRESS_DICT_CACHE` holds `Pair<ZstdDictDecompress,Integer>`), and the known-answer JVM
   showed the referrer for exactly this construction (`run1/instcheck/hold.oql`); (ii) [inferred: refused-load allocation is
   bounded by M, not by the native/zstd side] — only the Java load path is measured; the native DDict copies are outside the claim.
6. **Deviations and gaps.** None from the frozen runbook. Native memory (zstd CDict/DDict) was recorded only as RSS (W 831,676 kB
   vs K3 625,768 kB; indicative, B3f). `len` at line 144 is not observable; the exception message carries M and the allocation
   stands in for how far `len` got (B2d).
7. **Core question.** Usage follows the constraint: a dictionary is kept on the heap (one `byte[L]`) only when L ≤ M, at a one-byte
   boundary in both tiers (parts 3 unit rows 1/3, cluster row 1), and a refused load allocates 2·cap(M) bytes regardless of the
   file's size, then keeps nothing (part 3 unit row 2). The constraint caps one dictionary's heap: with the cap raised to 1 GiB the
   same 512 MiB file exhausts a 384 MiB heap that the default cap protects (part 3, U7 vs U4).

**Conclusion (one line):** unit B2g rows 1, 2, 4, 6 and cluster B3g row 1 (A4/A6 Confirmed — caps) — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `U1.out` PROBE/WARMUP lines, `unit-prep.log` SELFTEST lines (1048592/1048592 ×3), `all.log` knob lines (134217728, 134217728, 67108864, 67108863, absent, absent, absent), `K3/vm-flags.txt`. |
| 2. Readings | yes | Re-read `analysis.txt` (unit: 96 PASS; REPEAT spreads 0–304 B) and every `c-byte-arrays.txt` (W 76,249,192; K1 70,001,032; K2 69,985,096; K3 2,943,656; K4 2,914,696; C 9,262,400). |
| 3. Matched row | yes | Re-read `U2.out`, `U3.out`, `U4.out` ALLOC1 (33,614,392 / 33,614,248 / 33,614,392), `U5.out` RETAINED1 67,114,960, `U7.out` RESULT1 OOM; `W/K1/K2/b-oql.txt` single `67108864 REFS …LocalCache$StrongValueReference`; `K3/K4/b-oql.txt` `ARRAYS_GE_8MiB 0`. |
| 4. Excluded rows | yes | `K3/e-count.out` ends in `RetriesExhaustedException … NotServingRegionException`; `K2/a-counts.txt` `too_large_limit_67108864 0`, `Loaded_size_67108864 1`; `U9.out` `ROUNDTRIP ok`. |
| 5. Observed vs. inferred | yes | (i) `run1/instcheck/hold.oql` shows the referrer class for a shaded-Guava cache value; `ZstdCodec.java:63-64` (`DECOMPRESS_DICT_CACHE` value type) re-checked. (ii) is a scope statement, matching A4 of the case (native copies outside the constraint). |
| 6. Deviations and gaps | yes | §3 records the U8 parse glitch (recorded-only line; raw `U8.out` re-read). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1 clauses 1–3 each map to a matched row (kept iff L ≤ M; refused allocation depends on M not L; cap prevents OOM). |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on observed readings; the two inferred statements are settled by the known-answer check
and the source; the result neither refutes the case nor confirms a bypass of the traced check.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — both tiers Confirmed — caps: the dictionary kept on the heap
follows `hbase.io.compress.dictionary.max.size` at a one-byte boundary (unit and RegionServer), and a refused load's allocation is
set by M, not by the file (33.6 MB for 10 MiB + 1 B … 512 MiB files at the default).

**Claim tested:** (B1) In a JVM where `hbase.io.compress.dictionary.max.size = M`, a dictionary of L bytes is loaded and kept (one
heap `byte[L]`) if and only if L ≤ M; for L > M the load fails, nothing is kept, and the bytes allocated by the attempt depend on
M, not on L; consequently a dictionary larger than the heap is refused without `OutOfMemoryError`, while raising M above L lets the
same file exhaust the heap. "Confirmed" below always means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g rows 1, 2, 4, 6; A4) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1; A6) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); the file's own control U7 (M = 1 GiB, same 512 MiB file, same heap) ran out of
heap in 3 of 3 runs, while the default cap refused the file after 33.6 MB.

**Findings beyond the verdict (upstream / doc candidates; check JIRA first):**
1. **The dictionary loader ignores its key** (`DictionaryCache.java:75-80` uses the captured `path` of the first call). Observed in
   U8: key `…/f64M` was served the bytes of the first key's file `…/f1M` (`Loading file …/f1M` → `Loaded dictionary from …/f64M
   (size 1048576)`), so a second dictionary path in the same JVM is never opened and never size-checked, and its column family
   silently compresses with the first dictionary.
2. **A refused dictionary at region open makes the master retry the assignment for ever** (`hbase.assignment.maximum.attempts`
   default `Integer.MAX_VALUE`): K3/K4 logged 9–10 attempts in about 2 minutes, each re-reading up to M bytes; the region stays
   closed until the knob is raised and the RegionServer restarted (the value is captured once per JVM).
3. **A refused dictionary at flush aborts the RegionServer** (K5: `DroppedSnapshotException`, `ABORTING region server … Replay of WAL
   required`), so lowering the limit below a configured dictionary, or configuring a dictionary above 10 MiB, takes a RegionServer
   down at its first flush of that family.
4. The key has no `hbase-default.xml` entry; the default is the Java constant 10485760 (case A1).

**Node state at the end:** no `java`, jhat or helper process of this run on `pc99` (`ps -eo user,pid,comm` shows no `java`), nothing
listening on 2181/16000/16010/16020/16030/7401 (`run1/cluster/all.log` last lines); the run folder was trimmed to 4.8 MB (logs,
configuration, harness, readings). The node lock was left to the coordinator.

**Feedback filed:** the case file's section D "Stage-4 feedback" filled in `case-amended.md` (2026-12-08), with amendments A1–A7
next to the text they change; commit by the coordinator.
