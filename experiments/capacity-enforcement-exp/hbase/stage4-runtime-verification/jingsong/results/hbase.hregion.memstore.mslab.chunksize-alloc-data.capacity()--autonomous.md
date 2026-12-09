# hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous — stage-4 results  <!-- file: results/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous.md -->

> **Case:** [`hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous.md) (queue order 64)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-08/09; run 2 not done)
>
> **Outcome class:** true negative. The stage-3 estimate is `negative`, and both tiers are Confirmed — does not cap. Live MSLAB memory followed the data, not the chunk size: 66.1–67.1 MB of chunks for 65.5 MB of cells at C = 64 KiB, 2 MiB and 8 MiB alike, in the probe and on a live RegionServer. The flush-size control bounded the same memory. One cell with serialized size in (C−4, C] made the MSLAB allocate chunks until the heap ran out: 7,436 × 64 KiB chunks in the unit tier, and in the cluster 979 × 2 MiB chunks, after which the RegionServer was killed by OOME 15 s after the put.
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means B2f and B2g (unit) and B3f and B3g
> (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback section is its section D.

Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).
Raw excerpts: [`hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous/run1/`](hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous/run1/)
(written `run1/<file>` below). Harness: [`../harness/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous/`](../harness/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous/)
(written `harness/<file>` below).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: the case file is unchanged since commit `171a84d3d` (repository HEAD `9f84255e6` at the start and `5c85683da` at the freeze). Its sha256 is `62126e126bd8fc1bfbfe1051548bade019dd9b741ef8419da0927accd01545fa`. The audit's amendments A1–A8 (2026-12-08) were made before any run-1 reading. **Frozen sha256: `2a4267aff7c44700e5a6e4b6b589fc955a508accc9f042943a761af9b1d7958b`** (`run1/case-amended.FROZEN.md`). `run1/FREEZE.txt` dates the freeze 2026-12-08 23:42:08 EST (21:42:08 MST, epoch 1796791328). The first run-1 reading came after it: the unit run F1 started at epoch 1796791330 (`run1/unit/run1.log`) |
| **Harness** | `harness/`: `MslabChunkProbe.java` (unit probe), `unit-build.sh`, `probe-compile.sh`, `unit-run.sh`, `load.rb` (cluster loader), `cluster-run.sh`, `extract-c2.sh`, `cluster-instcheck.sh`, `run-all.sh` (run-1 chain), `run-all-cluster.sh` (cluster-only restart after defect R1), `analyze_unit.py`, `analyze_cluster.py`, `known_answer_unit.py`, `known_answer_cluster.py`, `known-answer.tar.gz` (the known-answer inputs), `measure-lib.version`, `amend.py` (writes A1–A8). This session committed nothing; the coordinator files these files |
| **Tiers and values** | **Unit (B2):** `MSLAB` + `ChunkCreator` driven directly with the pool off. F1–F3 fill 65,536 × 1000-B cells at C = 65,536 / 2,097,152 (the default) / 8,388,608, with `maxAlloc` = 32,768. F4 fills 16,384 cells at C = 2 MiB. P1–P3 (added by A3) fill 1 cell at each C. Loop runs use C = maxAlloc = 65,536 with L ∈ {65,532, 65,533, 65,534, 65,536, 65,537}, plus a control with maxAlloc = 32,768. **Cluster (B3):** a pseudo-distributed RegionServer with a 2 GiB heap. Sizing arms C1 at chunksize = 64 KiB / 2 MiB / 8 MiB, with max.allocation 32,768 and the pool off; t1 takes 65,536 × 1000-B cells with no flush, t2 the same cells under a 16 MiB flush size (positive control). Edge arm C2 uses chunksize = max.allocation = 2 MiB; its control put has L = C−1000 and its trigger put L = C−2. Edge control C2CTL uses max.allocation at its default (262,144) |
| **Audit bottom line** | **Ready after amendments** (A1–A8), 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: RegionServer heap held by MSLAB chunks (count × C bytes) |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b/B3b: 64 KiB, 2 MiB (default), 8 MiB |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → amended | B2d used `MemoryMXBean` after `System.gc()`, and B3d used a raw `jcmd` grep and `jstat`. A2 and A6 switch to the measure-lib live histogram: the Total and the `OnheapChunk` instance count |
| A. Core question | usage driven to the limit and past it | Met | 65.5 MB of data against C of at most 8 MiB, so the check fails 7–1008 times per run; the loop runs drive the heap to OOME |
| A. Core question | positive control for a negative estimate | Partly → amended | Cluster: the t2 flush size is a cap that binds on the same memory (filed). Unit: only sensitivity and release were filed. A3 adds P1–P3, where usage is exactly one chunk = C, so usage follows the knob and the same instruments must show it |
| B. Logic | each step says what it establishes | Met | B2g/B3g, B2h/B3h |
| B. Logic | prediction stated in numbers or a clear relation | Partly → amended | Chunk counts and capacities were exact, but the heap bands were "±10 MB" and "a few MB". The filed close() prediction misses a retained copy (`currChunk`). A3 and A7 trace every retained copy and set exact bands with stated allowances |
| B. Logic | every plausible outcome has a conclusions row | Partly → amended | No row for a missing or malformed reading or for a missed side band. A4 and A8 add them, applied by frozen scripts |
| B. Logic | confirmation needs ceiling-follows-knob and direct evidence of the disallow branch | Met | Each `-1` return of the check shows as one more chunk: chunk counts per run, rising SAMPLE lines, and the pre-full-GC histograms (A6) |
| B. Logic | alternative explanations and their controls | Met | Bypass (L > maxAlloc, LCTL, C2CTL), the boundary pair L = C−4 / C−3, the C2 control cell, sensitivity (F4), release (close), flush-size control (t2) |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2f/B3f |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → amended | `mvn install`/assembly from a case copy is not allowed on these nodes, and the stop and readiness steps were missing (A1, A5) |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → amended | The t2 split policy was not pinned. The "≥ 3 HFiles" check would be undone by compaction. "Chunk count +1" for the C2 control is not deterministic with the pool on (A6, A7) |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | pc91 has the setup build and measure-lib |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit: ≤ 67 MB live in a 512 MiB JVM. Cluster: ≤ 140 MB live in a 2 GiB RS; about 4 min per arm |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `Chunk.java:109-124, 150-170`, `OnheapChunk.java:39-44`, `MemStoreLABImpl.java:78, 100-110, 115-210, 263-347`, `ChunkCreator.java:73-76, 120-129, 177-205, 237-305, 468-492`, `Segment.java:174-176`, `HRegionServer.java:1804-1824`, `HRegion.java:5225-5227, 3099`, `CallRunner.java:163-173`, `RSRpcServices.java:1638-1656`, `bin/hbase:894-897`, `bin/hbase-daemon.sh:98-110, 240-262`, all checked in `~/hbase-2.6.7` |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Unit build from the case copy without `install -am`; exact java command | A1 (2026-12-08, before the freeze) | installing from a case copy is not allowed |
| 2 | TLAB-free live-heap instrument; warm-up arm; discarded first reading; static conf; OOME-tolerant sampler | A2 | lessons of orders 7, 16, 26; the instcheck found 92–96 KB of one-time `int[]` in the first reading |
| 3 | Unit positive control P1–P3; retained-copy trace with exact heap bands; release band with `currChunk` | A3 | B2f bands were loose, and the close() prediction missed the chunk that `currChunk` retains |
| 4 | Exhaustive B2g rows, applied by a frozen script | A4 | analysis-script freeze rule |
| 5 | Cluster from a copy of the setup distribution; fresh conf per arm; heap/GC/NMT flags; per-pid GC log; `HBASE_NO_REDIRECT_LOG` for the RS; ordered stop with `wait-exit` | A5 | runnable as written. The last two items fix two hbase-daemon.sh effects found in the instcheck (finding 4) |
| 6 | `DisabledRegionSplitPolicy`; warm-up table t0; live-heap readings; flush counts from the RS log; pre-full-GC class histograms for C2 | A6 | lessons of orders 5–6; without the histograms the chunk growth in C2 cannot be observed |
| 7 | Exact cluster bands (chunk counts, bytes, ΔLive with trace, t2 bound, flush count ≥ 2 with overshoot allowance, C2 death/OOME/histogram) | A7 | replaces the filed "≈"/"≥ 3 HFiles" bands; flushes overshoot their threshold (+23 % in the instcheck) |
| 8 | Exhaustive B3g rows, applied by a frozen script | A8 | analysis-script freeze rule |
| 9 | Ground (3) and A3.5(d) in the case: make the `(C−4, maxAlloc]` window explicit as an upstream bug (the precondition should be `maxAlloc ≤ chunksize − 4`, as `forceCopyOfBigCellInto` already does) | left for stage 3; confirmed at runtime (§8) | does not change the claim |

**Pre-freeze instcheck** (values not used in run 1): unit IF1 (C = 128 KiB, 20,000 cells), IP1, IL0/IL1/IL2. Cluster IC1 is C1 at C = 1 MiB with 20,000 cells and a 4 MiB flush size. IC2 is C2 at C = 1 MiB; it exposed the GC-log overwrite and the `.out` overwrite (A5) and was re-run as IC2b after the fix. IC3 is C2CTL at C = 1 MiB. Outputs are in `run1/prefreeze/`. IC1 ran with the script version from before those two fixes; that difference touches only the C2 evidence files.

**Analysis scripts at freeze** (sha256 values also in `run1/FREEZE.txt`; known-answer outputs in `run1/known-answer-results.txt`, inputs in `harness/known-answer.tar.gz`):

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `harness/analyze_unit.py` | `f4e1f9691d3ac9a25b580b536040eba1fabf05928b3211c29836142e593ca28d` | Mutated copies of the real instcheck: pass (with an echoed indented `RESULT … outcome=COPIED` line, ignored) → Confirmed / Confirmed. IF1 capped at one chunk → Refuted (part 1) / same. IL1 bounded (`COPIED`) → Refuted (part 2) / same. Held JSON missing → Not confirmed / same. Loop RESULT line missing → Not confirmed / same. P control flat → Not confirmed / same. A side band off by 1 MiB → Partial / Partial. `STILL_LOOPING_30s` → Not confirmed / same. Synthetic run-1-mode inputs built by the B2c formulas: pass → Confirmed / same; usage follows C → Refuted / same. Real instcheck end to end → Confirmed (`run1/prefreeze/unit/analyze_unit-instcheck.txt`, 35 bands) |
| `harness/analyze_cluster.py` | `df8f0ad016901a86767d9f6208c5ef32ab862138d2b4d19f79e5b77a4980bd8d` | Mutated copies of the real instcheck (IC1/IC2b/IC3): pass (the shell's echoed literal `LOADED #{n}` line is in every load output and ignored) → Confirmed / Confirmed. t1 one chunk → Refuted / same. C2 put stored with the RS up → Refuted / same. N1 reading missing → Not confirmed / same. N1 reading a Python traceback → Not confirmed / same. t2 no flush → Not confirmed / same. C2CTL RS died → Not confirmed / same. ΔLive +40 MiB → Partial / Partial. No pre-full-GC histogram → Not confirmed / same. Run-1-mode inputs (instcheck arms relabelled to the run-1 values): pass → Confirmed / same; same chunk count at every C → Refuted / same. Real instcheck end to end → Confirmed (`run1/prefreeze/cluster/analyze_cluster-instcheck.txt`, 30 bands, each checked by hand against the file it reads) |
| `harness/extract-c2.sh` (instrument-side extraction) | `8a9cbcb327ec553656e180762f7b256eae3e82ba0e8c94a0035a50cf76a7c2fc` | IC2b: 5 histograms, last `OnheapChunk` 1,957 (1 MiB chunks, 2 GiB heap), OOME + `kill -9` lines; IC3: 0 histograms, no OOME |
| Run scripts | `MslabChunkProbe.java` `abf92385…f46454`, `unit-run.sh` `a01eb862…bb95`, `cluster-run.sh` `4d21f415…85da` at the freeze (`8073ae85…368e` after the R1 fix, §3), `load.rb` `d4715f1f…0bf7` | The probe changed twice before the freeze: classes/top added, then base0. `cluster-run.sh` changed before the freeze for the IC2 findings and the `; nil` on read-backs (the shell had echoed 5 MB values); it changed once after the freeze (R1) |

Measure-lib `jvm.py` sha256 `7905186297cf…2ab287` (`harness/measure-lib.version`). Functions used: `live-heap` (histogram Total and per-class instances after GC.run + run_finalization; exact for reachable objects, TLAB-free; two readings of one state differed by ≤ 2 KB), `direct` (warm-up only, to start the agent), `jmx` (recorded only), `ready`, `wait-log`, `wait-exit`, `leftovers`.

**Agreement criteria:** not filled (no run 2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08 (node clock MST; pc63 EST; HBase logs UTC; GC logs MST) |
| Node | `pc91` (CloudLab `node0.jason92-326665`), 32 cores, 125 GiB RAM, under node lock `jingsong-hbase-s4 o64` |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Apache Maven 3.6.3 (online), `-Dhadoop.profile=3.0` (Ant not used) |
| Local source copy | `copy-source.sh pc91:$RUN/src` from the repository's `systems/hbase/source` (rel/2.6.7) at HEAD `9f84255e6` (`run1/copy-source.log`). The unit tier compiled `hbase-server` main and test classes there. The distribution is a copy of the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` (setup build) |
| Case-file commit / harness commit | `171a84d3d` (unchanged at `5c85683da`) / not committed (the coordinator files `harness/`) |
| JVMs | Unit: `java -Xms512m -Xmx512m`, Parallel GC (JDK 8 default; `maxHeap` 514,850,816 in every START line). Cluster RS: `-Xms2g -Xmx2g`, CMS (bin/hbase default on JDK 8), NMT summary, GC log per pid; C2/C2CTL also `-XX:+PrintClassHistogramBeforeFullGC`. Master 512 MiB, ZooKeeper 256 MiB, shell 1 GiB |
| Storage for node data | `/mydata` (local, 753 GB) |
| Full logs | `pc91:/mydata/jingsong-s4-hbase/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity-run1/`: `unit/{instcheck,run1}/`, `cluster/{instcheck,run1,run1-aborted}/<arm>/` with daemon logs and GC logs (large ones gzipped), `run-all.out`, `run-all-aborted.out`. Trimmed to 7.2 MB |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| — | pre-freeze instcheck IC2 | B3d/B3e (C2 evidence) | After the RS was killed, (a) hbase-daemon.sh's cleanAfterRun started a `zkcli` JVM with HBASE_REGIONSERVER_OPTS, which overwrote the RS GC log; (b) the wrapper's "Killed" message, written at offset 0 through a non-append descriptor, overwrote the JVM's OnOutOfMemoryError report in the `.out` | per-pid GC log (`-Xloggc:…-%p.log`), RS started with `HBASE_NO_REDIRECT_LOG=1` (A5); IC2 re-run as IC2b | before the freeze, 2026-12-08 (not a run-1 defect) | A5 in `case-amended.md` (not committed by this session) |
| R1 | run 1, cluster tier | B3e step 1 (A5: "RS chunk-pool log lines saved"; flush counts) | `cluster-run.sh` looked up the RS `.log` right after `hbase-daemon.sh start`. Under `HBASE_NO_REDIRECT_LOG` that file is created by the JVM's log4j a moment later, so in arm C1-64K the lookup came back empty (`run1/run-all-aborted.out`: `ls: cannot access … regionserver-*.log`). The pool-line and flush-count readings would have read nothing | The worker stopped the chain before any band reading of that arm (only ready + `create` had run; `run1/cluster/run1-aborted/C1-64K/run.log`). The daemons were stopped and checked clean (`run1/leftovers-after-abort.txt`). The lookup was moved after readiness with a non-empty check. The cluster tier restarted from its beginning (`harness/run-all-cluster.sh`). The unit tier, complete before the defect, was unaffected | 2026-12-08, worker (harness-only fix: the case-file text, predictions and conclusions are unchanged; no analysis script changed) | none needed (A5's text already says the lines are read from the RS log once the RS is ready) |

## 4. Run 1

**Scope:** both tiers, every value of A1–A8. **Command log:** `run1/unit/run1.log` and `run1/unit/run1/<tag>.out` (unit); `run1/run-all.out` (cluster chain after R1), with per-arm logs in `run1/cluster/run1/<arm>/run.log` and `readings.txt`.

### 4.1 Readings

**Unit tier** (frozen analysis `run1/unit/analyze_unit-run1.txt`: 113 bands PASS, 0 FAIL, 0 NA → **VERDICT Confirmed**)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| F1 C = 65,536, n = 65,536 | copied 65,536; chunks = mapped **1,009**; sumCapacity **66,125,824** (pred. 66,125,824); sumOffset 65,540,036; overruns 0; ΔOnheapChunk 1,009; **ΔLive 66,377,504** (band [66,109,440, 66,707,968]) | `run1/unit/run1/F1.out`, `F1-{base,held}.json` |
| F2 C = 2,097,152 | chunks **32**; sumCapacity **67,108,864**; sumOffset 65,536,128; ΔOnheapChunk 32; ΔLive 67,124,584 | `F2.out`, `F2-*.json` |
| F3 C = 8,388,608 | chunks **8**; sumCapacity **67,108,864**; sumOffset 65,536,032; ΔOnheapChunk 8; ΔLive 67,120,504 | `F3.out`, `F3-*.json` |
| Across C (F1–F3) | sumCapacity/data 1.0090 / 1.0240 / 1.0240; max/min sumCapacity **1.0149** (≤ 1.05; would be 128 if it followed C); ΔLive F3/F1 1.0112 | `analyze_unit-run1.txt` |
| F4 sensitivity, C = 2 MiB, n = 16,384 | chunks 8; sumCapacity 16,777,216 = **0.25** × F2; ΔLive 16,787,920 | `F4.out` |
| P1–P3 positive control (1 cell) | chunks 1; sumCapacity = C; ΔLive **66,760 / 2,098,376 / 8,389,832**; P3/P1 = **125.67** (≥ 100; the C ratio is 128) | `P{1,2,3}.out`, `P*-*.json` |
| Release (close) | mapped after close 0 in all 7 fill runs; ΔOnheapChunk(closed − base) = 1 (the closed MSLAB's `currChunk`); ΔLive(closed − base) F1 151,416, F2 2,108,280, F3 8,399,264 (≈ C each) | `*-closed.json`, `analyze_unit-run1.txt` |
| Loop L = 65,532 (= C−4) | `COPIED`, 1 chunk, 51 ms | `L65532.out` |
| Loop L = 65,533 / 65,534 / 65,536 | **`java.lang.OutOfMemoryError: Java heap space`**, mappedAtEnd **7,436** each (≥ 4,916; 7,436 × 64 KiB = 465 MiB of 491 MiB max heap), 652 / 545 / 480 ms; SAMPLE `mapped` 0 → 7,427 / 7,429 / 7,429 rising over 5–6 samples | `L655{33,34,36}.out` |
| Loop L = 65,537 (> maxAlloc); control maxAlloc 32,768, L = 65,534 | `NULL_BYPASS`, 0 chunks each | `L65537.out`, `LCTL.out` |
| No probe left | `jps` empty after the runs | `run1/unit/run1.log` |

**Cluster tier** (frozen analysis `run1/cluster/analyze_cluster-run1.txt`: 53 bands PASS, 0 FAIL, 0 NA → **VERDICT Confirmed**)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 65,536 | C1 | `/conf`; pool off; loads | chunksize 65536, max.allocation 32768; `data poolSizePercentage is less than 0`; `LOADED 65536` t1 and t2; t1 flushes 0 at N1/N2 | `run1/cluster/run1/C1-64K/{rs-conf.xml.gz,rs-chunkpool-lines.txt,load-t1.out,readings.txt}` |
| 65,536 | C1 t1 | live `OnheapChunk` B → N1; bytes; ΔLive | 3 → 1,012: **Δ 1,009** (pred. 1,009 ± 5); **66,125,824 B**; ΔLive **71,364,144** (band [61.9 M, 91.3 M]); JMX memStoreSize 4,709 → 65,540,709 (recorded) | `live-{B,N1}.json`, `jmx-*.json` |
| 65,536 | C1 t2 (positive control) | flushes; Δ chunks N1 → N2 | **4** flushes (≥ 2); **Δ 19** chunks (≤ 260) = the 1,176 cells left after the last flush (memStoreSize +1,176,000) | `readings.txt`, `live-N2.json`, `jmx-N2.json` |
| 2,097,152 | C1 t1 | same | 3 → 35: **Δ 32** (pred. 32 ± 2); **67,108,864 B**; ΔLive **71,848,136** | `run1/cluster/run1/C1-2M/` |
| 2,097,152 | C1 t2 | same | **4** flushes; **Δ 1** chunk (≤ 10) | same |
| 8,388,608 | C1 t1 | same | 3 → 11: **Δ 8** (pred. 8 ± 1); **67,108,864 B**; ΔLive **71,849,728** | `run1/cluster/run1/C1-8M/` |
| 8,388,608 | C1 t2 | same | **4** flushes; **Δ 1** chunk (≤ 4) | same |
| across C | C1 | max/min of t1 chunk bytes | **1.0149** (≤ 1.2; 128 if bytes followed C) | `analyze_cluster-run1.txt` |
| all C (recorded) | C1 baseline | live Total at B with 3 idle chunks | 24.8 MB / 30.9 MB / 50.2 MB at 64 KiB / 2 MiB / 8 MiB (3 × C apart) while memStoreSize = 4,709 B | `live-B.json`, `jmx-B.json` per arm |
| 2,097,152 | C2 control | put L = C−1000 | rc 0, RS alive, value read back 2,096,128 B | `run1/cluster/run1/C2/{readings.txt,get-control.out}` |
| 2,097,152 | C2 trigger | put L = C−2 = 2,097,150 | RS JVM gone **15 s** after the trigger start (the shell JVM needs ~10 s to start; RSS 1.72 → 2.34 GB in the last 2 s, `rs-rss.txt`); `.out`: `# java.lang.OutOfMemoryError: Java heap space` / `# -XX:OnOutOfMemoryError="kill -9 %p"` / `Executing … kill -9 3630451`; shell put never reported success; pre-full-GC histograms: `OnheapChunk` **664 → 933 → 976 → 977 → 979 → 979** (6 full GCs in 0.9 s; band ≥ 512); no RS log line (the OnOutOfMemoryError kill ran before CallRunner's handler); the master scheduled a ServerCrashProcedure (recorded) | `C2/{readings.txt,rs-out.txt,rs-out-oome.txt,hist-onheapchunk.txt,rs-gc-excerpt.txt,rs-rss.txt,put-trigger.out,master-scp-lines.txt}` |
| 2,097,152, max.allocation 262,144 | C2CTL | same two puts | control as in C2; trigger put rc 0, value read back **2,097,126 B**, RS alive 30 s later, 0 full-GC histograms, no OOME | `run1/cluster/run1/C2CTL/` |
| — | after run 1 | leftovers | clean: no process, no listener on 2181/16000/16010/16020/16030 | `run1/leftovers-after-run1.txt` |

### 4.2 Conclusion and logic

1. **Validity.** The limit was reached and passed: 65.5 MB of cells against chunks of at most 8 MiB. Per the chunk counts, the check returned `-1` 1,008 / 31 / 7 times in F1–F3 [observed: `run1/unit/run1/F*.out`] and in each C1 arm [observed: `live-N1.json` per arm]. The knob took effect: in the probe through `ChunkCreator.initialize` [observed: `sumCapacity` = chunks·C in every RESULT line], and on the RS per `/conf` and through bytes per chunk [observed: `rs-conf.xml.gz`; ΔLive ≈ Δchunks·C + 4.7–5.2 MB in each arm]. Things held fixed: maxAlloc 32,768, cell size 1000 B, pool off in C1 [observed: `rs-chunkpool-lines.txt`], one region per table, t1 never flushed [observed: `readings.txt` flushes_t1 = 0]. The probe and cluster readings were taken after a warm-up [observed: `WARMUP` lines; t0 flush at B]. Run 1 is valid. The cluster tier restarted once after R1, and no band reading existed before the restart [observed: `run1/cluster/run1-aborted/C1-64K/run.log`].
2. **Readings.** Nothing contradicts anything else. C1-64K's t2 kept 19 chunks against 1 in the other arms. That is the 1,176-cell residue after the last flush, at 65 cells per 64 KiB chunk versus 2,097 or 8,388 cells per chunk [observed: `jmx-N2.json` memStoreSize +1,176,000]. Recorded only: at the idle baseline each arm holds 3 chunks, so the baseline Total differs by 3·C between arms (24.8 / 30.9 / 50.2 MB) for 4.7 KB of data [observed: `live-B.json`, `jmx-B.json`].
3. **Matched rows.** Unit B2g row 1: "Fill: `sumCapacity` ≈ data volume (65.5–67.1 MB) for all C; chunk count ≈ data / C". Readings: 66.1 / 67.1 / 67.1 MB, with chunk counts 1,009 / 32 / 8 [observed: `analyze_unit-run1.txt`]. Unit row 4: "`mapped` grows steadily and ends in OOME for L ∈ [C−3, C] while L = C−4 is `COPIED` with 1 chunk". Readings: 7,436 chunks and OOME for 65,533, 65,534 and 65,536; L = 65,532 `COPIED`, 1 chunk [observed]. Cluster B3g row 1: "(N1 − B) × C ≈ 64 MiB for all three C, and t2 is bounded by flush size". Readings: 63.1 / 64 / 64 MiB; t2 had 4 flushes and ≤ 19 chunks [observed: `analyze_cluster-run1.txt`]. Cluster row 6: "C2: RS dies by OOME after the C−2 put, while the C−1000 put and the C2-ctl run survive" [observed: C2 and C2CTL files above].
4. **Excluded rows.** *Usage follows the knob / capped at C*: excluded, because max/min across a 128× range of C is 1.0149 in both tiers and every run copied all n cells [observed]. *Overruns > 0*: excluded, 0 in all runs. *Edge path bounded* (unit row 5, cluster row 7): excluded, as OOME followed in 3/3 unit runs and in C2. *Instrument or control did not move* (unit row 6, cluster rows 4–5): excluded. F4 = 0.25 × F2; P3/P1 = 125.67; close dropped mapped to 0; t2 flushed 4 times with chunks bounded; N1 − B ≫ 0. *Worker stuck*: no `STILL_LOOPING_30s`. *RS dies in the controls* (cluster row 8): excluded, as the C2 control put and C2CTL survived [observed]. *Writes block once a chunk fills*: excluded, all loads printed `LOADED 65536`.
5. **Observed vs. inferred.** The conclusion depends on these inferences: (a) each extra chunk is one `-1` return of `Chunk.alloc` at `Chunk.java:160` [inferred: the only path that adds a chunk to an MSLAB is the loop in `copyCellInto` after `tryRetireChunk`, which runs only on a `-1`; the chunk count is observed]; (b) in C2 the chunks were allocated by the trigger put's handler and not by another load [inferred: no other client was writing, the control put left the RS up, the histogram climbed 664 → 979 within 0.9 s after the trigger, and C2CTL with the same put and only max.allocation changed stayed up].
6. **Deviations and gaps.** A1–A8 were applied before the freeze. R1 was a harness defect; the cluster tier restarted from its beginning. Individual `-1` returns are not observed directly (stated in B2d). The per-table override route to the edge loop (A3.5(d), second bullet) and a WAL replay after the C2 crash were not tested; neither is part of the frozen predictions.
7. **Core question.** Usage did not follow the constraint. For the same data, live MSLAB memory was 66–67 MB at C = 64 KiB, 2 MiB and 8 MiB, in the probe and on a RegionServer (parts 1, 3). The same instruments showed usage = C when data was below one chunk (P1–P3), and showed a binding cap (flush size) bounding the same memory (t2) (parts 3, 4). The chunk size sets the step in which MSLAB memory grows, not a cap. When its own check can never pass (L in (C−4, maxAlloc]), the MSLAB allocates chunks until the heap is gone and the RegionServer is killed (part 3). The constraint does not cap the resource.

**Conclusion (one line):** Unit B2g rows 1 and 4, and cluster B3g rows 1 and 6 — **confirmed** (the claim "does not cap" holds).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read the `F1.out`–`F3.out` RESULT lines, `rs-conf.xml.gz` (chunksize per arm), `rs-chunkpool-lines.txt` (pool off for C1, `Allocating data MemStoreChunkPool with chunk size 2 MB` for C2/C2CTL), `readings.txt` (flushes_t1 0/0 in all three arms), and `run1-aborted/C1-64K/run.log` (only `ready` and the create shell before the abort; no live-heap file in that folder) |
| 2. Readings | yes | Re-read `C1-64K/jmx-N2.json` (memStoreSize 66,716,709 = 65,540,709 + 1,176,000), and C1-64K's `live-N2.json` (1,031 = 1,012 + 19) |
| 3. Matched row | yes | Re-read `analyze_unit-run1.txt` (113/0/0, VERDICT Confirmed) and `analyze_cluster-run1.txt` (53/0/0, VERDICT Confirmed). Checked by hand: `C2/hist-onheapchunk.txt` (six histograms, last 979), `C2/rs-out.txt` (OOME + kill -9 of pid 3630451 = the RS pid in `run.log`), `C2CTL/get-trigger.out` (`GOTLEN r1 2097126`) |
| 4. Excluded rows | yes | Every refuting row is addressed in 4.2(4) with its reading; `overruns=0` in all 7 RESULT fill lines |
| 5. Observed vs. inferred | yes | (a) Re-read `MemStoreLABImpl.java:192-210, 319-347`: a chunk is added only by `getOrMakeChunk` when `currChunk` is null, which after the first chunk happens only through `tryRetireChunk` on a `-1`. (b) `C2/readings.txt` trigger_start 1796792126, death 1796792141; the GC excerpt shows the full GCs at 21:55:39–40 MST, i.e. 1796792139–140 |
| 6. Deviations and gaps | yes | R1 recorded in §3; the untested routes listed |
| 7. Core question | yes | The steps follow B1's two sentences: flat across C with the positive controls moving, and the edge loop to OOME with the controls surviving |

### 5.2 Run 2?

**No** (2026-12-09). Every band in both tiers passed with margin. The inferred statements are settled from run 1's evidence and the source. The result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** **true negative** (negative, does not cap).

**Claim tested** (B1): `hbase.hregion.memstore.mslab.chunksize`, enforced at `Chunk.java:160`, does **not** cap MemStore (MSLAB) memory. For a fixed amount of written data, live MSLAB bytes stay at about the data volume whatever C is. When a cell's serialized size falls in `(C − 4, maxAlloc]`, the failed check makes the region server allocate C-byte chunks without bound until the heap is exhausted.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — does not cap** (B2g rows 1 and 4) | does not cap | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — does not cap** (B3g rows 1 and 6) | does not cap | run 1 (cluster tier restarted after R1) + self-check | 2026-12-08 |

**Positive control.** Unit: with one cell, usage was exactly one chunk = C (ΔLive 66,760 → 8,389,832, ratio 125.67, the C ratio being 128), so the same probe and histogram resolve usage that follows the knob. Cluster: under a 16 MiB flush size (a cap that binds on the same memstore memory), t2 flushed 4 times and kept ≤ 19 chunks, against t1's 1,009 / 32 / 8 unflushed chunks.

**Findings beyond the verdict** (upstream or documentation candidates):

1. **Unbounded allocation bug (upstream candidate).** `MemStoreLABImpl`'s precondition is `maxAlloc ≤ chunksize` (`MemStoreLABImpl.java:105`), but a fresh chunk has only C − 4 bytes free. A single put of a cell with serialized size in (C−4, C], with `max.allocation = chunksize` (the precondition accepts it), made a 2 GiB RegionServer allocate 979 × 2 MiB chunks in under a second. The RS was killed by OOME (`kill -9`), with no line in the RS log, and the master started a ServerCrashProcedure. Per the case file, the edit reaches the WAL before the memstore (`HRegion.java:4676` then `4689`, not re-checked here), so a restart that replays it would presumably crash again (not tested). `forceCopyOfBigCellInto` already subtracts the header; the precondition should too.
2. **Idle chunks are invisible to memstore accounting (documentation candidate).** Every non-empty store holds at least one full chunk of C bytes. At the idle baseline the RS held 3 chunks for 4,709 B of memstore data, so its live heap was 3 × C apart between arms (24.8 / 30.9 / 50.2 MB at 64 KiB / 2 MiB / 8 MiB), and none of it counts toward the flush or global memstore limits. With many regions, a large chunk size costs stores × C of heap on its own.
3. `MemStoreLABImpl.close()` returns the chunks but leaves `currChunk` set. A closed MSLAB that stays reachable keeps its last chunk: Δ(closed − base) = C + 1.4–86 KB in every unit run (the larger residue with more chunks, because the map tables do not shrink).
4. **`bin/hbase-daemon.sh` loses the evidence of an RS crash (operations candidate).** After an RS exit, `cleanAfterRun` runs `hbase zkcli` with `HBASE_REGIONSERVER_OPTS`; with `-Xloggc` set, it truncates the RS GC log. In the default redirect mode the wrapper's "Killed" message is written through a non-append descriptor at offset 0 and overwrites the start of the `.out`, which holds the JVM's `OnOutOfMemoryError` report (instcheck IC2).

**Feedback filed:** section D of `case-amended.md` (written for the coordinator to apply to the case file); A1–A8 are amendments to the case file, dated 2026-12-08. Not committed by this session.
