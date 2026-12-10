# hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous — stage-4 results  <!-- file: results/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous.md -->

> **Case:** [`hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous.md) (queue order 80)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-10; run 2 not done)
>
> **Outcome class:** true negative. The stage-3 estimate is `negative`, and both tiers are Confirmed — does not cap. Lowering `max.allocation` below the cell size moved 1000 × 100 KB cells from 2 MiB MSLAB chunks (50 → 0) into per-cell heap arrays while memstore `dataSize` stayed identical and live heap changed only by the chunk tails (bypass/MSLAB 0.977 in the probe, 0.977–0.980 on a RegionServer); the flush-size control bounded the same memory in both tiers.
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means B2f and B2g (unit) and B3f and B3g
> (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback section is its section D.

Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).
Raw excerpts: [`hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous/run1/`](hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous/run1/)
(written `run1/<file>` below). Harness: [`../harness/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous/`](../harness/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous/)
(written `harness/<file>` below).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: unchanged since commit `3c7f88964` (repository HEAD `672c86810` at the start, `c1660d815` at the freeze). sha256 as filed `ba8cede738ca2ea6022617d7d2f10e827f3c132d29a1185d15992188ed397377`. The audit's amendments A1–A6 (2026-12-10) were written before any run-1 reading. **Frozen sha256: `df4f7b9044504b96eb0546f2f8cd615530e9d8bda9283ad9667f7f7a7b0246e6`** (`run1/case-amended.FROZEN.md`). `run1/FREEZE.txt` dates the freeze 2026-12-10 02:38:23 EST (00:38:23 MST, epoch 1796888303); the first run-1 reading came after it (`run1/unit/run1.log`: K262144 started at epoch 1796888308) |
| **Harness** | `harness/`: `MslabMaxAllocProbe.java` (unit probe), `unit-build.sh`, `probe-compile.sh` (not needed in run 1), `unit-run.sh`, `cluster-run.sh`, `cluster-instcheck.sh`, `run-all.sh` (run-1 chain), `analyze_unit.py`, `analyze_cluster.py`, `known_answer_unit.py`, `known_answer_cluster.py`, `known-answer.tar.gz` (the generated known-answer inputs), `amend.py` (writes A1–A6), `measure-lib.version`. Not committed by this session (the coordinator files them) |
| **Tiers and values** | **Unit (B2):** `DefaultMemStore` + `ChunkCreator` (no pool) driven directly, one JVM per arm, 1000 cells of S = 102,432 B through the `ByteBufferKeyValue` (BBE) path at maxAlloc 262,144 (default), 102,432 (= S), 102,431 (S − 1), 4,096 and MSLAB off; 4,194,304 (> chunk size, recorded); N sweep 500/2000 at 262,144; PC = 4,096 with an emulated 32 MiB flush (A3); a repeat of the five knob arms (recorded). **Cluster (B3):** pseudo-distributed HBase 2.6.7, RegionServer `-Xms4g -Xmx4g`, PE `sequentialWrite` of 1000 rows × 102,400-B values (S = 102,452 B at the server) at maxAlloc 262,144, 102,452 (= S), 102,451 (S − 1), 4,096, and PC = 4,096 with `hbase.hregion.memstore.flush.size` = 32 MiB |
| **Audit bottom line** | **Ready after amendments** (A1–A6), 2026-12-10 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | B1/A2: memstore memory (accounted `dataSize`, live JVM heap held by the memstore) |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b/B3b: default 262,144, the boundary pair S / S−1, 4,096 (and off in the unit tier) |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → amended | B2d used `MemoryMXBean` after `System.gc()`, B3d `GC.heap_info`; A2/A5 switch to the measure-lib live histogram Total (TLAB-free) and chunk instance counts |
| A. Core question | usage driven to the limit and past it | Met | every cell (S ≈ 100 KB) is compared with maxAlloc; S > maxAlloc in the 102,431/102,451 and 4,096 arms, ≤ in the others |
| A. Core question | positive control for a negative estimate | Partly → amended | Cluster: the 32 MiB flush-size PC is a cap that binds on the same memory (filed). Unit: only the N sweep and a "flush" that dropped the memstore (`ms = null`). A3 adds an emulated flush-size PC with HRegion's comparison; A2 keeps the memstore reachable after snapshot + clear |
| B. Logic | each step says what it establishes | Met | B2g/B3g, B2h/B3h |
| B. Logic | prediction stated in numbers or a clear relation | Partly → amended | chunk counts and data sizes were exact; heap bands were wide ("95–110 MiB", "GC noise is a few MiB"). A3/A6 trace every retained copy and freeze exact bands with stated allowances |
| B. Logic | every plausible outcome has a conclusions row | Partly → amended | no row for a missing/malformed reading, a missed side band, or a table recreated by PE; A3/A6 add them, applied by frozen scripts |
| B. Logic | confirmation needs ceiling-follows-knob and direct evidence of the disallow branch | Met | the disallow (bypass) branch is seen directly: `labChunks`/`OnheapChunk` 50 → 0 and the stored cell's class (`KeyValue` / `NoTagsKeyValue` instead of a chunk cell) |
| B. Logic | alternative explanations and their controls | Met | boundary pair at the strict `>`, MSLAB-off arm, no pool in the unit tier, flush counts, N sweep, flush-size PC |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2f/B3f |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → amended | `mvn install` and `start-hbase.sh` cannot run as written on these nodes (A1, A4); PE would recreate a pre-created table whose split policy differs (A4) |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → amended | the warm-up, split policy, quiesce times and the flush-count source were missing; the "1 s peak" is not resolvable with a gauge that steps every ~5–10 s (A4, A5) |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | pc75 has the setup build, JDK 8, Maven 3.6.3, measure-lib |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | unit ≤ 210 MB live in a 1 GiB JVM; cluster ≈ 100 MB memstore in a 4 GiB RS, below the 128 MiB flush size; ≈ 4.5 min per arm, ≈ 0.2 GB disk per arm |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `MemStoreLABImpl.java:100-110, 115-120, 145-205, 237-257`, `AbstractMemStore.java:157-172, 207-212`, `Segment.java:157-169, 307-361`, `ByteBufferKeyValue.java:263-268, 318-324`, `NoTagsByteBufferKeyValue.java:54-60`, `KeyValue.java:2235-2245`, `Chunk.java:144-172`, `OnheapChunk.java:39-44`, `ChunkCreator.java:120-129, 465-495`, `HRegion.java:3099, 5225-5227`, `CompactingMemStore.java:56-57`, `NettyServerRpcConnection.java:80-87`, `KeyValueCodec.java:87-100`, `MultiByteBuff.java:1017-1037`, `RingBufferTruck.java:69-84`, `WrapperAsyncFSOutput.java:108-115`, `MetricsRegionServerWrapperImpl.java:962`, `PerformanceEvaluation.java:354-437, 2395-2425, 2572-2580`, all in `~/hbase-2.6.7` |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Unit runbook: main-class probe compiled in the case copy, no install; one JVM per arm; exact arm list | A1 (2026-12-10, before the freeze) | install from a case copy is not allowed; one JVM per arm removes carry-over |
| 2 | TLAB-free live heap; warm-up arm + discarded first reading; static references; keep the memstore reachable after snapshot + clear | A2 | lessons of orders 3, 7, 16, 26; the filed after-flush reading measured a dropped memstore |
| 3 | Retained-copy trace, exact unit bands (core/side), emulated flush-size PC, verdict mapping by a frozen script | A3 | count every retained copy; a negative estimate needs a binding control in each tier |
| 4 | Cluster runbook: per-case distribution copy, `hbase-daemon.sh`, fresh conf per arm, MSLAB-off warm-up table, `DisabledRegionSplitPolicy` with PE `--splitPolicy` | A4 | runnable as written; a warm-up through the MSLAB would leave pool chunks for the measured load to reuse |
| 5 | Cluster instruments: live histogram + `OnheapChunk` count, attach JMX after quiesce, 1 s poll recorded only, flush counts from the RS log | A5 | lessons of orders 10–12, 16, 26; a gauge cannot resolve a 1 s peak |
| 6 | Exact cluster bands with allowances; after-flush readings recorded only; verdict mapping by a frozen script | A6 | lessons of orders 26–30 (no side bands the claim does not need) |
| 7 | B3c/A3.5: the cluster cells take `copyBBECellInto` (line 152), not the twin at 187 — worth stating in the case file | applied as a note in A5 | the request frame is one direct Netty buffer (`NettyServerRpcConnection.java:87`), so the decoder builds `NoTagsByteBufferKeyValue` |
| 8 | A3.5 "Off-heap memstore" (bypassed on-heap clones charged to the off-heap counter) — a doc/upstream candidate, untested here | left for stage 3 | outside the frozen claim |

**Pre-freeze instcheck** (values not used in run 1; `run1/prefreeze/`): unit IK262144 / IK4096 / IKOFF at N = 300, IPC (4,096, flush 10 MiB, N = 400), IK4194304; cluster IC262144 / IC4096 at 200 rows and ICPC (4,096, flush 8 MiB, 200 rows). Both analysis scripts ran end to end on them (unit 33 bands, cluster 28 bands, all PASS); each band was checked by hand against the file it reads (`run1/prefreeze/analyze_*-instcheck.txt`). The instcheck found the per-cell overheads used in A3 (95 B MSLAB / 81 B bypass) and the ≈ 0.28 MB fixed RS overhead of a new client connection used in A6; it also found the `UnsupportedOperationException` wrapper of the 4,194,304 arm (recorded only), and one analysis-script defect (a missing PE log was read as a put failure → Refuted; fixed before the freeze, known-answer case `pe-log-missing` added).

**Analysis scripts at freeze** (sha256 also in `run1/FREEZE.txt`; known-answer outputs in `run1/known-answer-results.txt`, inputs in `harness/known-answer.tar.gz`):

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `harness/analyze_unit.py` | `dcd3973741f2b05ac26c099f4cfc8047e4e6f123e33c3a8f01dc8ce3333dba2d` | 11 synthetic run-1-mode inputs built from the B2c formulas: pass → Confirmed / Confirmed; bypass heap halved → Refuted / same; bypass `labChunks` 50 → Not confirmed / same; `labChunks` 0 at 262144 → Invalid / same; one side heap band +3 MiB → Partial / same; an indented echoed `RESULT` line with refuting values → ignored, Confirmed / same; PC with no flush → Not confirmed / same; `dataSize` 0 → Refuted / same; N sweep flat → Not confirmed / same; writes rejected → Refuted / same; a missing JSON reading → Not confirmed / same. Real instcheck end to end → Confirmed (33 bands) |
| `harness/analyze_cluster.py` | `b7c3ff637fe3031b1d437a270d0a3ba28e58af0fedf6338c5f75640294720082` | 16 synthetic run-1-mode arms in the formats of the real instcheck: pass → Confirmed / same; echoed indented `READING` line → ignored, Confirmed / same; memstore and heap halved in bypass arms → Refuted / same; bypass heap cut to 40 MB → Refuted / same; PE failed only in a bypass arm → Refuted / same; PE log missing → Not confirmed / same; bypass arm with 50 chunks → Not confirmed / same; 262144 with 0 chunks → Invalid / same; PC unbounded → Not confirmed / same; flush during a knob load → Not confirmed / same; JMX file empty / a Python traceback → Not confirmed / same; PE "Table will be recreated" → Not confirmed / same; wrong `/conf` knob → Not confirmed / same; boundary arm 0 chunks → Partial / same; bypass ΔLive +7 MB → Partial / same. Real instcheck end to end → Confirmed (28 bands) |
| Run scripts | `MslabMaxAllocProbe.java` `ed5089a7…0350`, `unit-run.sh` `53ecc1be…4f25`, `cluster-run.sh` `995bc0a6…1498`, `run-all.sh` `d5729867…447d` | unchanged after the freeze |

Measure-lib `jvm.py` sha256 `7905186297cf…2ab287` (`harness/measure-lib.version`). Functions used: `live-heap` (histogram Total and per-class instances after `GC.run` + `GC.run_finalization`; exact for reachable objects, TLAB-free; two readings of one state differ by ≤ 2 KB per the library README), `jmx` (attach; the first call during warm-up), `poll` (1 s, recorded only; metrics2 values step every ~5–10 s), `wait-log`, `ready`, `wait-exit`, `leftovers`.

**Agreement criteria:** not filled (no run 2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-10 (node clock MST; session node EST; HBase/PE logs UTC) |
| Node | `pc75` (CloudLab `node3.jason92-326665`), 40 cores, 125 GiB RAM, under node lock `jingsong-hbase-s4 o80` (taken by the coordinator) |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Apache Maven 3.6.3 (online), `-Dhadoop.profile=3.0` (Ant not used) |
| Local source copy | `copy-source.sh pc75:$RUN/src` from `systems/hbase/source` (rel/2.6.7) at HEAD `672c86810` (`run1/copy-source.log`); unit tier compiled `hbase-server` main + test classes there (`mvn -pl hbase-server test-compile`). Distribution: a copy of the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` (setup build) |
| Case-file commit / harness commit | `3c7f88964` (unchanged at `c1660d815`) / not committed |
| JVMs | Unit: `java -Xms1g -Xmx1g`, Parallel GC (JDK 8 default; `maxHeap` 1,029,177,344 in every START line). Cluster: RS `-Xms4g -Xmx4g`, CMS (bin/hbase default), GC log; master 1 GiB, ZooKeeper 512 MiB; PE client JVM defaults |
| Storage for node data | `/mydata` (local, 753 GB) |
| Full logs | `pc75:/mydata/jingsong-s4-hbase/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc-run1/` (`unit/{instcheck,run1}/`, `cluster/{instcheck,run1}/<arm>/` with daemon and GC logs, `run-all.out`); trimmed to 4.3 MB |

## 3. Runbook defects

None in run 1. (Before the freeze, A1 and A4 recorded the filed steps that cannot run as written on these nodes: `mvn install` from a case copy and `start-hbase.sh`.)

## 4. Run 1

**Scope:** both tiers, every arm of A1 and A4. **Command log:** `run1/run-all.out` (the chain), `run1/unit/run1.log` and `run1/unit/run1/<tag>.out` (unit), `run1/cluster/run1/<arm>/run.log` and `readings.txt` (cluster).

### 4.1 Readings

**Unit tier** (frozen analysis `run1/unit/analyze_unit-run1.txt`: 69 bands PASS, 0 FAIL, 0 NA → **VERDICT Confirmed**). Δ = reading − `base` (live histogram Total).

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| K262144 (default) | S = 102,432; `labChunks` **50**, `mappedDelta` 50; `dataSize` **102,432,000**; `heapSizeAcct` 102,504,000; 0 rejected; stored cell `NoTagByteBufferChunkKeyValue`; **ΔHeld 104,942,712** (pred. 104,858,400, band [104,334,112, 105,906,976]); live `OnheapChunk` +50, chunk cells +1000 | `run1/unit/run1/K262144.out`, `K262144-{base,held}.json` |
| K102432 (= S, boundary) | `labChunks` **50**; `dataSize` 102,432,000; ΔHeld **104,942,072** | `K102432.out`, `K102432-*.json` |
| K102431 (S − 1) | `labChunks` **0**, `mappedDelta` 0; `dataSize` **102,432,000**; `heapSizeAcct` 102,520,000; 0 rejected; stored cell `KeyValue`; **ΔHeld 102,524,088** (pred. 102,448,000); live `KeyValue` +1000, `OnheapChunk` +0 | `K102431.out`, `K102431-*.json` |
| K4096 | `labChunks` **0**; `dataSize` 102,432,000; ΔHeld **102,523,888** | `K4096.out`, `K4096-*.json` |
| KOFF (MSLAB disabled) | no LAB (`labChunks` −1); `dataSize` 102,432,000; ΔHeld **102,525,280** | `KOFF.out`, `KOFF-*.json` |
| Ratio ΔHeld(bypass or off) / ΔHeld(MSLAB) | **0.97695–0.97697** for all six pairs (band [0.93, 1.02]; the 2.4 MB difference is the 50 chunk tails of 48,508 B) | `analyze_unit-run1.txt` |
| After snapshot + clear | Δ = 6,496 / 6,496 / 8,696 / 8,688 / 8,496 B in the five knob arms (≤ 5 MiB) | `*-flushed.json` |
| N sweep (262144) | N500: 25 chunks, ΔHeld 52,473,704 = **0.50002** × K262144; N2000: 100 chunks, ΔHeld 209,878,920 = **1.99994** × | `N500.out`, `N2000.out` |
| PC (4096, emulated 32 MiB flush) | **3** flushes; 16 cells left (`activeHeapSize` 1,640,576); `dataSize` 102,432,000 (nothing refused); **ΔHeld 1,648,952** (≤ 34,603,008) against 102,523,888 without the flush | `PC.out`, `PC-*.json` |
| K4194304 (recorded) | memstore construction fails: `UnsupportedOperationException`, root `IllegalArgumentException` "hbase.hregion.memstore.mslab.max.allocation must be less than hbase.hregion.memstore.mslab.chunksize" | `K4194304.out` |
| Repeat sweep (recorded) | ΔHeld / first sweep 1.00000 / 1.00002 / 1.00000 / 1.00000 / 0.99999; same chunk counts | `R*.out`, `analyze_unit-run1.txt` |
| No probe left | `jps` empty after the arms | `run1/unit/run1.log` |

**Cluster tier** (frozen analysis `run1/cluster/analyze_cluster-run1.txt`: 49 bands PASS, 0 FAIL, 0 NA → **VERDICT Confirmed**). Δ = N1 − B; files under `run1/cluster/run1/<arm>/`.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 262,144 | K262144 | `/conf`; PE; flushes; Δ`memStoreSize` | 262144; `Finished TestClient-0 in 2504ms over 1000 rows`, no recreate; TestTable flushes 0 at B and N1; **102,452,000** (= 1000 × 102,452) | `rs-conf.xml.gz`, `pe-TestTable.out`, `readings.txt`, `jmx-{B,N1}.json` |
| 262,144 | K262144 | ΔOnheapChunk; ΔLive | **+50** (pool chunks; pool max count 712); chunk cells +1000, `NoTagsKeyValue` +0; **ΔLive 105,256,472** (pred. 104,858,400, band [102.76 M, 111.15 M]) | `live-{B,N1}.json`, `rs-chunkpool-lines.txt` |
| 102,452 (= S) | K102452 | same | Δmem **102,452,000**; ΔOnheapChunk **+50**; ΔLive **105,539,704**; no flush | `run1/cluster/run1/K102452/` |
| 102,451 (S − 1) | K102451 | same | Δmem **102,452,000**; ΔOnheapChunk **0**; `NoTagsKeyValue` **+1000**, chunk cells 0; **ΔLive 103,144,584** (pred. 102,472,000); no flush | `run1/cluster/run1/K102451/` |
| 4,096 | K4096 | same | Δmem **102,452,000**; ΔOnheapChunk **0**; `NoTagsKeyValue` +1000; **ΔLive 103,142,632**; no flush | `run1/cluster/run1/K4096/` |
| across knobs | — | ratio ΔLive(bypass) / ΔLive(MSLAB) | **0.97729–0.97994** (band [0.93, 1.03]) | `analyze_cluster-run1.txt` |
| 4,096 + flush 32 MiB | PC | flushes; Δmem; ΔLive; per-flush size | **3** TestTable flushes during the load; Δmem **0** at N1; **ΔLive 1,390,616** (< 45 MiB); flush lines: heapSize 34,455,024 / 34,455,024 / 33,634,672 B per flush, `currentSize` 4,302,984 B at the first two (the largest memstore the RS reported, ≈ 38.8 MB, vs 102.5 MB unflushed) | `readings.txt`, `live-*.json`, `rs-flush-lines.txt` |
| all (recorded) | after `flush 'TestTable'` (F) | ΔLive(F − B); ΔOnheapChunk(F − B) | MSLAB arms **105,776,456 / 106,059,184**, +50 chunks kept in the pool; bypass arms **1,192,776 / 1,192,912**, 0 chunks; PC 1,630,536 | `live-F.json` per arm |
| all (recorded) | 1 s poll of `memStoreSize` during the load | max | 102,455,699 in the knob arms (the end state); 3,699 in the PC (the gauge never showed the in-flight memstore: the load took 3.2 s, shorter than the gauge's refresh) | `poll-memstore.tsv` |
| — | after run 1 | leftovers | clean: no process, no listener on 2181/16000/16010/16020/16030 | `run1/leftovers-after-run1.txt` |

### 4.2 Conclusion and logic

1. **Validity.** The check was reached and decided both ways. Unit: every cell (S = 102,432) went through `copyBBECellInto` [inferred: the input is a `ByteBufferKeyValue`, `MemStoreLABImpl.java:115-120`]; it was copied into chunks at 262,144 and 102,432 (`labChunks` 50, chunk-cell class) and returned null at 102,431 and 4,096 (`labChunks` 0, `KeyValue` class) [observed: `run1/unit/run1/K*.out`]. Cluster: the RS ran with each arm's value [observed: `rs-conf.xml.gz`], S at the server was 102,452 (Δmem / 1000) [observed: `jmx-*.json`], and the route switched between 102,452 and 102,451 (+50 chunks vs +1000 `NoTagsKeyValue`) [observed: `live-N1.json`]. Held fixed: same cells, rows, client, one region with no split (`DisabledRegionSplitPolicy`), no TestTable flush before N1 in the knob arms [observed: `readings.txt`], baselines after a warm-up [observed: `WARMUP` lines; `pe-t0.out`, t0 flush]. The run is valid.
2. **Readings.** Nothing contradicts anything else. The cluster ΔLive sits 0.40–0.68 MB above the array arithmetic in every arm, the size the instcheck attributed to the new client connection's Netty objects (A6). The 1 s poll could not see the PC's in-flight memstore (recorded only, as A5 said); the flush lines give it instead.
3. **Matched rows.** Unit B2g row 1, "labChunks 50 → 0 as maxAlloc crosses S (102432 → 102431), while dataSize and ΔheapFilled stay within ±5 %", and row 4, "Usage flat across knobs and the N sweep scales 50/100/200 MiB and snapshot+clear drops it to ~0": `labChunks` 50/50/0/0, `dataSize` identical, ratio 0.977, N sweep 0.50002/1.99994, after-clear ≤ 8.7 KB, emulated flush bounded the same memory at 1.6 MB [observed: `analyze_unit-run1.txt`]. Cluster B3g row 1, "Δ memStoreSize and Δ live heap (filled) equal within ±5 % across 262144/102452/102451/4096, while Δ OnheapChunk goes 50 → 0", and row 4, "Flat across knobs and PC memStoreSize/heap are bounded near 32 MiB": Δmem 102,452,000 in all four, ratio 0.977–0.980, ΔOnheapChunk 50/50/0/0; PC 3 flushes of ≈ 32.9 MB each and 1.4 MB left [observed: `analyze_cluster-run1.txt`, `PC/rs-flush-lines.txt`].
4. **Excluded rows.** *Refuted — lowering the key cuts memory / usage follows the knob / puts fail:* excluded; the lowest bypass-to-MSLAB ratio is 0.977 in both tiers (> 0.93; < 0.5 needed for B2g/B3g row 2), `dataSize`/Δmem are identical at every value, 0 writes were rejected and PE finished 1000 rows in every arm [observed]. *Not confirmed — the check never fired / the control did not move:* excluded; 0 chunks below S, the N sweep scaled ×0.5/×2.0 and the flush-size controls bounded memory in both tiers [observed]. *Invalid — 0 chunks at 262144:* excluded (50). *A flush during a knob load:* excluded (0). *4194304 does not throw:* not the case; it throws as A1 says (recorded). *Post-flush Δ heap ≈ +100 MiB only on the MSLAB route:* seen (105.8 / 106.1 MB vs 1.19 MB), the expected pool retention, recorded only.
5. **Observed vs. inferred.** The conclusion depends on: (a) the cluster cells went through `copyBBECellInto` (line 152) and not the twin at 187 [inferred: one direct Netty buffer per request frame (`NettyServerRpcConnection.java:87`) makes the decoder build `NoTagsByteBufferKeyValue` (`KeyValueCodec.java:93-97`); both twins have the same check and outcome, so the verdict does not hinge on it]; (b) the 50 chunks and the 1000 `NoTagsKeyValue` are the TestTable memstore's copies [inferred: no other table was written between B and N1, meta and t0 took no writes, and the counts equal the cell count exactly].
6. **Deviations and gaps.** A1–A6 applied before the freeze; no run-1 defect. Not observed: an individual `null` return (inferred from the chunk counts and cell classes, as B2d/B3d say); the PC's in-flight peak by the 1 s poll (taken from the flush lines instead; recorded). Not tested (outside the frozen claim): the off-heap memstore case and the in-memory-compaction forced copy (A3.5).
7. **Core question.** Usage did not follow the constraint. Lowering `hbase.hregion.memstore.mslab.max.allocation` below the cell size moved the same bytes from 2 MiB MSLAB chunks into per-cell heap arrays: memstore `dataSize` was identical and live heap fell only by the chunks' tail waste (ratio 0.977) in the probe and on a RegionServer (parts 1, 3). The same instruments resolved usage that follows the data (N sweep) and a binding cap (flush size) bounding the same memory (parts 3, 4). The key routes allocations; it does not cap memory.

**Conclusion (one line):** Unit B2g rows 1 and 4, and cluster B3g rows 1 and 4 — **confirmed** (the claim "does not cap" holds).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read the RESULT lines in `run1/unit/run1.log` (`labChunks` 50/50/0/0/−1, `cellClass` chunk cell vs `KeyValue`), the K262144/K102451 `rs-conf.xml.gz` values, and the class deltas of `live-{B,N1}.json` per arm (OnheapChunk +50/+50/0/0; `NoTagByteBufferChunkKeyValue` +1000/+1000/0/0; `NoTagsKeyValue` 0/0/+1000/+1000) |
| 2. Readings | yes | `run1/prefreeze/cluster/IC262144/live-*.json` top classes: the +0.28 MB is `Object[]`/`MpscChunkedArrayQueue` (Netty), not per cell; in run 1 the excess is 0.40–0.68 MB at 1000 rows, the same order |
| 3. Matched row | yes | Re-read `analyze_unit-run1.txt` (69/0/0, Confirmed) and `analyze_cluster-run1.txt` (49/0/0, Confirmed); checked by hand: `PC/rs-flush-lines.txt` (three flushes of TestTable's region `254f7cab…`, heapSize 34,455,024 / 34,455,024 / 33,634,672) and `PC/readings.txt` (flushes_TestTable 0 at B, 3 at N1) |
| 4. Excluded rows | yes | every refuting row is addressed in 4.2(4) with its reading; `rejected=0` in all 13 measured unit RESULT lines; `Finished TestClient-0 … over 1000 rows` in all five `pe-TestTable.out` and no "recreated" line |
| 5. Observed vs. inferred | yes | (a) re-read `NettyServerRpcConnection.java:80-87` and `KeyValueCodec.java:87-100`: one `SingleByteBuff` over `buf.nioBuffer()`, direct → `NoTagsByteBufferKeyValue`; either twin gives the same result. (b) `readings.txt` t0 flush count 1 at B and N1 (no t0 writes after B); class deltas equal 1000 exactly |
| 6. Deviations and gaps | yes | no run-1 defect; gaps listed |
| 7. Core question | yes | the steps follow B1: flat across the knob with the route switching, the controls moving |

### 5.2 Run 2?

**No** (2026-12-10). Every band in both tiers passed with margin; the two inferred statements are settled from run 1's evidence and the source; the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** **true negative** (negative, does not cap).

**Claim tested** (B1): for a fixed write workload of cells larger than the threshold, memstore memory (`dataSize` and the live heap the memstore retains) does **not** shrink as `hbase.hregion.memstore.mslab.max.allocation` is lowered below the cell size; the same bytes move from MSLAB chunks to individually allocated heap arrays, live heap within ±5 % while the MSLAB chunk count goes to 0.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — does not cap** (B2g rows 1 and 4) | does not cap | run 1 + self-check | 2026-12-10 |
| Cluster | **Confirmed — does not cap** (B3g rows 1 and 4) | does not cap | run 1 + self-check | 2026-12-10 |

**Positive control.** Unit: the N sweep moved ΔHeld ×0.50 / ×2.00, and HRegion's flush-size comparison at 32 MiB (emulated) bounded the same 1000-cell workload at 1.6 MB of held heap instead of 102.5 MB. Cluster: `hbase.hregion.memstore.flush.size` = 32 MiB flushed TestTable three times (≈ 32.9 MB per flush) and left 1.4 MB of ΔLive against 103.1 MB at the same maxAlloc without it.

**Findings beyond the verdict** (upstream or documentation candidates):

1. **A larger max.allocation keeps more heap after a flush (documentation candidate).** On the MSLAB route the 50 chunks go back to the chunk pool on flush and stay live: ΔLive after `flush` was 105.8–106.1 MB at 262,144 / 102,452 against 1.19 MB at 102,451 / 4,096, with memstore size back to 3,699 B in all arms. That retained heap is bounded by `hbase.hregion.memstore.chunkpool.maxsize` (pool max count 712 × 2 MiB here), is invisible to memstore accounting, and is the opposite sign to what a "cap" reading of this key suggests.
2. **The bypass route costs slightly less heap.** Per 1000 × 100 KB cells the heap-array route held 2.1–2.4 MB less than the chunk route (the chunk tails, 48,108–48,508 B per chunk). The key's description in `hbase-default.xml` ("allocated from JVM heap rather than MemStoreLAB") does not say the memory is the same; a doc note could.
3. **An out-of-range value fails late and wrapped.** `max.allocation` > `chunksize` passes configuration loading and fails only when a memstore is built, as `UnsupportedOperationException` from `ReflectionUtils.instantiateWithCustomCtor` with the `IllegalArgumentException` as cause (unit `K4194304.out`); on a RegionServer this happens at region open.

**Feedback filed:** section D of `case-amended.md` (written for the coordinator to apply to the case file); A1–A6 are amendments to the case file, dated 2026-12-10. Not committed by this session.
