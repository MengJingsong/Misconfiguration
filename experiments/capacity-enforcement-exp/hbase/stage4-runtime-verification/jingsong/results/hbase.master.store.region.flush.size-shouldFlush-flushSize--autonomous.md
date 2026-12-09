# hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous — stage-4 results  <!-- file: results/hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous.md -->

> **Case:** [`hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous.md) (queue order 57)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-08; no run 2)
>
> **Outcome class:** true positive — estimate positive, effect caps: both tiers Confirmed — caps (unit: every flush began at F + 0.2–2.2 %, peak 1.2–1.7 F with one writer and ≤ 4F + 8 cells with eight, flushes 71/17/4 for W = 72 MiB, live KeyValues = counted cells; cluster: master-region flushes at 8.0–8.7 / 32.1–32.8 / 128.1–128.2 MiB for F = 8/32/128 MiB, master live-heap peak +22.8 / +44.5 / +133.6 MiB)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `1084d7886` (the case file was last changed in `bfec79492`), sha256 `e4920d4e320736bc75b11622d13805ef319684e03578dd2157eb926eaf98f277`. After the audit's amendments A1–A9 (all 2026-12-08, before any reading of run 1): **frozen sha256 `15a42afed8a07a30bad6abd12f2b4b1b8da0793aac59913e91154d7d4e4450d4`** ([`run1/case-amended.FROZEN.md`](hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous/run1/case-amended.FROZEN.md), read-only copy), frozen at 2026-12-08 22:18:27 EST (20:18:31 MST on pc91; master logs are UTC, 03:18 on 2026-12-09), before any reading of run 1 ([`run1/FREEZE.txt`](hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous/run1/FREEZE.txt)). |
| **Harness** | [`../harness/hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous/`](../harness/hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous/): `TestMasterRegionFlushSizeCap.java` (unit probe), `unit-run.sh`; `cluster-run.sh`, `create.rb`, `alter.rb`, `flushstore.rb`, `sampler.py` (2 s live-heap sampler on measure-lib); `chain.sh` (runs the steps in order on the node), `push.sh` (copies the harness to the node); `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer.tar.gz`; `amend.py` (inserts A1–A9); `measure-lib.version`. Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): `F` = 1, 4, 16, 128 MiB with one writer, and 1 MiB with 8 writers; 64 MiB of 1 KiB values per rep (N = 65536 cells, W = 72.0 MiB of memstore heap), 3 reps + 1 discarded warm-up per arm. Cluster (B3): `hbase.master.store.region.flush.size` = 8, 32, 128 MiB (default), 2 boots each, 50 `alter`s with a 256 KiB table-metadata value (W = 348 MiB of master-region memstore per boot). |
| **Audit bottom line** | **Ready after amendments** (A1–A9) — 2026-12-08. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2: heap (+ off-heap) of the master local region's memstore, `getMemStoreHeapSize() + getMemStoreOffHeapSize()`. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit 1/4/16/128 MiB (128 = default), cluster 8/32/128 MiB (B2b, B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A3, A8) | Unit as filed reads only the accounting counter `h`; A3 adds a live class histogram (KeyValue instances held at quiescence vs the counter). Cluster as filed: a 10 s histogram loop with the wrong expectation (chunk-pool high-water mark); A8 uses measure-lib `live-heap` B/E1/E2 + a 2 s sampler and states that the ≈ 0.5 MiB procedure cells bypass MSLAB. B3d(5) names the gap (no JMX for the master region). |
| A. Core question | usage driven to the limit and past it | Met | Unit W = 72 MiB ≫ 1–16 MiB; cluster W = 348 MiB ≫ 8/32 MiB and above the default 128 MiB. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls (other triggers held out, compaction off, T = 1 vs 8, the default as control). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A4, A9) | Bounds `[F, 4F + mutation]` and counts `[W/(4F), W/F + 1]` are exact; "expected" values and "≈" relations were not bands. A4/A9 freeze explicit bands, resolutions and allowances; the rest is recorded only. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met (A5, A9) | Rows for exceed-4F, flat, no flush, other trigger, control failed, abort, W too small exist. Added: counter capped but real heap not (unit and cluster), NA/missing data, the traced stale-read race. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | The check's true branch is a flush: per-flush heap ≥ F at every flush and flush counts ≈ W/F are direct evidence; the 4F `checkResources` rejections (unit T = 8) are the hard branch. |
| B. Logic | alternative explanations and their controls | Met | Change-count, interval, WAL-count triggers and compaction held out; Constructor/Injected lines confirm F; default F as control on the same workload. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A2, A6, A7) | As filed: `mvn -am install` (forbidden here), one `mvn` run per configuration, `start-hbase.sh` (ssh to localhost fails), CMS/G1 clash, final memstore only at stop. Made exact by A1/A2/A6/A7. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A3, A7, A8) | Quiescence condition, per-cell accounting (c, s), sampling interval, forced flush and end readings made exact. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Harness listed as step-1 work; written here; pc91 has JDK 8, Maven 3.6.3, the built distribution and `~/.m2` 2.6.7. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met (A7 corrects the size) | Unit: 72 MiB per rep under `-Xmx2200m`. Cluster: instcheck measured ≈ 6.5 MiB per alter (filed 3–5), so W ≈ 348 MiB; 4F = 512 MiB at the default is under the 1 GiB master heap; disk < 2 GB per boot. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `MasterRegionFlusherAndCompactor.java:116-122, 128-134, 189-240, 242-271`, `MasterRegionFactory.java:59-61, 118-124`, `MasterRegion.java:160-188, 218-224, 437-528`, `MasterRegionWALRoller.java:85-106`, `HRegion.java:805-808, 929-943, 1411-1418, 1561, 2902-2906, 3099-3104, 5106-5130`, `MasterRegionTestBase.java:83-115`, `Segment.java:157-169, 346-361`, `MemStoreLAB.java:58-64`, `HMaster.java:954, 4350-4360` — as cited (checked in `~/hbase-2.6.7`, rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 | Run from a `copy-source.sh` copy with `mvn -pl hbase-server test`, never `install`; module-default argLine | A1 (2026-12-08) | shared `~/.m2`; order 43 |
| R2 | One surefire JVM, one test method per arm, warm-up rep, fresh region per rep | A2 | MediumTests 6-min timeout; order 7 |
| R3 | Measure `c` and the per-segment overhead `s`; per-flush heap from HFile entry counts; quiescence rule; live-histogram KeyValue count as the real-heap reading | A3 | instcheck: the first cell of a segment adds 512 B; TLAB-free reading (orders 16/26) |
| R4 | Explicit unit bands with resolutions; "expected" values recorded only | A4 | orders 26/28/30 |
| R5 | Unit reading → verdict mapping incl. NA and the traced stale-read race | A5 | every outcome needs a row |
| R6 | Node distribution copy, per-arm dirs, hbase-daemon.sh, `HBASE_OPTS=-XX:+UseG1GC` | A6 | environment.md §4; CMS/G1 clash (order 46) |
| R7 | Split create/warm-up/alters; forced `flushMasterStore` for `h_forced`; procedure eviction TTLs held; corrected W | A7 | exact W; monotone retained-procedure heap; instcheck size |
| R8 | measure-lib `live-heap` B/E1/E2 and a 2 s sampler; MSLAB bypass of the large cells stated | A8 | shared library; the as-filed high-water-mark expectation is wrong for these cells |
| R9 | Cluster bands (validity, C2–C7) and mapping; side observations recorded only | A9 | "≈" relations replaced |
| R10 | (stage 3) A4's "process heap tracks the high-water mark of master-region memstore" holds only for cells ≤ 256 KiB; the procedure cells (≈ 0.5 MiB) bypass MSLAB and are freed after each flush | left for stage 3 (section D) | does not change the claim |
| R11 | (stage 3) B3c's per-alter estimate 3–5 MiB is ≈ 6.5–7 MiB (each persisted state carries both descriptors ≈ 0.5 MiB, ≈ 13 persisted updates per alter) | left for stage 3 | corrected by A7 for the run |

**Agreement criteria** — not filled (no run 2).

### 1.2 Analysis scripts at freeze

Written and tested before the freeze (2026-12-08); sha256 from `run1/analysis-scripts-at-freeze.sha256`. Known-answer
inputs: `harness/known-answer.tar.gz` (built by `known_answer.py`), results `run1/known-answer-results.txt`.

| File | sha256 | Known-answer inputs → expected / actual verdict | Real pre-freeze run (end to end) |
|---|---|---|---|
| `analyze_unit.py` | `2b58797662f9b1317b08e66a9dccd6747f5ae3c020d37636ed1c4974d25afd60` | `u-pass` → Confirmed − caps / Confirmed − caps; `u-refute-max` (max above CEIL) → Refuted / Refuted; `u-malformed-missing` (garbled CAP line, missing rep) → Not confirmed / Not confirmed; `u-na` (c = 0) → Not confirmed / Not confirmed; `u-control-fail` (F128 flushes) → Not confirmed / Not confirmed | `run1/prefreeze/unit/instcheck-readings.txt` (5 arms × 1 rep, 6 MiB; incl. 8 RegionTooBusy rejections at T = 8): every band read by hand against the CAP/FLUSHES lines (c = 1152, s = 512, kvDelta = cells_end in every rep) |
| `analyze_cluster.py` | `c0c02ca3e0b15063ca98dca60f90ff610feac1e4e29455283263e2face6b6c2d` | `c-pass` → Confirmed − caps / Confirmed − caps; `c-refute-over` (flush heap > 4F + 1 MiB) → Refuted / Refuted; `c-malformed-noE2` (garbled flush line, missing E2) → Not confirmed / Not confirmed; `c-na-samples` (all samples NA) → Not confirmed / Not confirmed; `c-subF` (2 sub-F flushes) → Not confirmed / Not confirmed | `run1/prefreeze/cluster/F8-ic1` (6 alters, cap arm) and `F128-ic1` (22 alters, control above F): W, n_w, m, h_forced, P, R checked by hand against `flush-lines.txt`, `heap-*.json`, `samples.jsonl` (instcheck verdict Not confirmed only for valid-W of the 6-alter arm, as designed) |
| `known_answer.py` | `6ffa42839ae70ccd470178dc4aa3c5a7a9c2f9494158c4d654c646216e89ad25` | builds the inputs above; 10/10 MATCH | — |
| `sampler.py` (instrument) | `968cebc8255849429edeaf9df88fd166ea05351c2e352b5feba7a8ec45d1138e` | — | 12/12 and 25/25 readable samples in the two cluster instchecks |
| `TestMasterRegionFlushSizeCap.java` (probe) | `432cc0e0170a231322e4b01e76db181b76b8fed7b01dacaa6ef7f409ee37796f` | — | unit instcheck above |
| `unit-run.sh`, `cluster-run.sh`, `chain.sh`, `create.rb`, `alter.rb`, `flushstore.rb` | see `run1/analysis-scripts-at-freeze.sha256` | — | used by both instchecks |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`harness/measure-lib.version`) | library's own validation (README) | `live-heap`, `wait-log`, `wait-exit`, `leftovers` |

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08 (pc63 EST 22:18–22:45; node MST 20:18–20:45; master logs UTC 2026-12-09 03:18–03:45) | not done |
| Node (CloudLab name and type) | `pc91` (`node0` of `jason92-326665`), 32 cores, 125 GiB RAM, under the node lock `jingsong-hbase-s4 o57` (taken and released by the coordinator) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | |
| Maven (`mvn -v`) | Apache Maven 3.6.3 (online), `-Dhadoop.profile=3.0` | |
| Local source copy | `copy-source.sh pc91:/mydata/jingsong-s4-hbase/<stem>-run1/src` from `systems/hbase/source/` (rel/2.6.7) at repository HEAD `1084d7886`; `git status` in the copy showed only the added probe class | |
| Case-file commit / harness commit | case file `bfec79492` (unchanged at HEAD `1084d7886`); harness not committed (coordinator files it) | |
| Distribution (cluster) | copy of the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-08, Hadoop 3.4.3 profile) in the run folder; pseudo-distributed, local filesystem, ZooKeeper/HMaster/HRegionServer as separate JVMs; HMaster `-Xms1g -Xmx1g`, G1, NMT summary; RS and ZK `-Xmx1g` (G1) | |
| measure-lib | `jvm.py` sha256 `7905186297cf…` (`harness/measure-lib.version`): `live-heap`, `wait-log`, `wait-exit`, `leftovers` | |
| Storage for node data | `/mydata` (local disk, 663 GB free) | |
| Full logs (path, outside the repo) | `pc91:/mydata/jingsong-s4-hbase/hbase.master.store.region.flush.size-shouldFlush-flushSize-run1/` (trimmed to 3.2 MB: `unit/` probe readings, CSV series, gzipped surefire output; `cluster/{instcheck,main}/<arm>/` conf, gzipped daemon logs, GC logs, heap JSON, samples, listings; `chain/`, `harness/`) | |

## 3. Runbook defects

None in run 1: every step ran as frozen. The runbook problems found by the audit and the pre-freeze instchecks were fixed
before the freeze as amendments A1–A9 (§1.1): `mvn install` and per-configuration `mvn` runs (A1, A2), the per-segment
memstore overhead `s` found by the first unit instcheck (the probe's `c` read 1664 B, 1152 + 512; fixed in the probe and
re-run before the freeze, A3), `start-hbase.sh` over ssh and the CMS/G1 clash (A6), the per-alter size (A7).

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| — | — | — | none | — | — | — |

## 4. Run 1

**Scope:** both tiers, all frozen arms (unit: 5 arms × 3 reps + warm-ups, one surefire JVM, 71 s; cluster: 6 boots,
≈ 3 min each). One chain on the node, steps one after the other: [`run1/chain.log`](hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous/run1/chain.log).
**Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/<arm>/cluster-run.log`. Analysis outputs:
`run1/unit/analyze_unit.out`, `run1/cluster/analyze_cluster.out` (the frozen scripts, unchanged).

### 4.1 Readings

**Unit tier** — `TestMasterRegionFlushSizeCap` (surefire: Tests run 5, Failures 0, Errors 0, Skipped 0;
`run1/unit/org.apache.hadoop.hbase.master.region.TestMasterRegionFlushSizeCap.txt`). Every rep: c = 1152 B, s = 512 B,
N = 65536 (T = 8: 65538), W = 75,497,984 B = 72.0 MiB (T = 8: 75,500,288 B). Raw: `run1/unit/readings.txt`.

| Arm (F, T) | Reading (reps 1 / 2 / 3) | Band | Result | Evidence (file) |
|---|---|---|---|---|
| 1 MiB, 1 | max(h) = 1,581,296 / 1,758,704 / 1,780,592 B (1.51 / 1.68 / 1.70 F) | U1 [F, 4F + c + 1024 = 4,196,480] | holds | `run1/unit/readings.txt`, `analyze_unit.out` |
| 1 MiB, 1 | files = 71 / 71 / 71; per-flush heap 1.002–1.022 MiB, none < F | U2 [1, 71..72], U3 | holds | same |
| 1 MiB, 1 | hend = 615,680 / 654,848 / 718,208 B; kvDelta = 534 / 568 / 623 = cells_end exactly; blocked 0 | U4 | holds | same |
| 4 MiB, 1 | max(h) = 5,749,232 / 5,198,576 / 5,174,384 B (1.37 / 1.24 / 1.23 F); files 17 / 17 / 17; per-flush 4.004–4.024 MiB; kvDelta = cells_end (3496 / 3535 / 3536); blocked 0 | U1–U4 | holds | same |
| 16 MiB, 1 | max(h) = 18,830,192 / 18,967,280 / 18,925,808 B (1.12–1.13 F); files 4 / 4 / 4; per-flush 16.009–16.014 MiB; kvDelta = cells_end (7245 / 7244 / 7242); blocked 0 | U1–U4 | holds | same |
| 128 MiB, 1 (control, W < F) | max(h) = hend = W = 75,497,984 B in all reps; files 0; kvDelta = 65536 = N | U5 | holds | same |
| 1 MiB, 8 | max(h) = 3,675,632 / 4,200,944 / 4,202,096 B (3.51 / 4.006 / 4.007 F) ≤ 4F + 8c + 1024 = 4,204,544; files 53 / 50 / 55 (≥ 18); per-flush 1.016–2.972 MiB ≤ CEIL; kvDelta = cells_end (491 / 538 / 0) | U1, U2, U3 upper, U4 | holds | same |
| 1 MiB, 8 | blocked (`checkResources` rejections at > 4F) = 0 / 16 / 24; 40 `Region is too busy` + 40 `is too busy... retry` lines; sub-F flushes 0 | recorded only | — | `run1/unit/flush-lines.txt` |
| all | mean max(h): 1.628 < 5.125 < 18.032 < 72.000 MiB (F = 1, 4, 16, 128 MiB) | U7 | holds | `analyze_unit.out` |
| all | V: Σ entries + cells_end = N exactly, one entry count per file, in all 15 reps | V | holds | same |
| all | `Constructor flushSize=` 1048576 ×8, 4194304 ×4, 16777216 ×4, 134217728 ×9 (4 reps + the 5 base-class setUps) | validity | holds | `run1/unit/constructor-lines.txt` |
| all | live histogram Total delta at quiescence (recorded only): ≈ 3.0 MB (1 MiB), 4.9–5.0 MB (4 MiB), 8.8–8.9 MB (16 MiB), 75.4 MB (128 MiB), 1.8–2.4 MB (1 MiB, T = 8) | recorded only | — | `run1/unit/readings.txt` |

**Cluster tier** — W = 348.20 MiB in every boot (50 alters + create + warm-up), 48–49 readable samples per boot (none NA),
`KNOB-OK` and `leftovers` clean after every boot, 0 `too busy`, 0 abort lines. Raw: `run1/cluster/<arm>/`.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 8 MiB | r1 / r2 | workload flushes n_w, heap at each (`Finished flush … heapSize ~…/<bytes>`) | 43 / 43; 8.03–8.71 MiB (all ≥ F, ≤ 4F + 1 MiB = 33 MiB) | `F8-r1/flush-lines.txt`, `F8-r2/flush-lines.txt` |
| 8 MiB | r1 / r2 | h_forced (memstore at the end) | 1.01 / 1.01 MiB | same |
| 8 MiB | r1 / r2 | P = sampled live-heap peak − B; R = E2 − B; bound 4F + 1 MiB + R + 16 MiB | P 21.91 / 23.70 MiB; R 16.63 / 16.75; bound 65.6 / 65.8 | `heap-B.json`, `heap-E2.json`, `samples.jsonl` |
| 32 MiB | r1 / r2 | n_w; flush heaps; h_forced | 10 / 10; 32.13–32.82 MiB; 26.12 / 26.12 MiB | `F32-r*/flush-lines.txt` |
| 32 MiB | r1 / r2 | P; R; bound | 45.00 / 43.94; 16.08 / 16.36; 161.1 / 161.4 | `F32-r*/heap-*.json`, `samples.jsonl` |
| 128 MiB (default, control above F) | r1 / r2 | n_w; flush heaps; h_forced | 2 / 2; 128.22 and 128.07 MiB; 91.90 / 91.90 MiB | `F128-r*/flush-lines.txt` |
| 128 MiB | r1 / r2 | P (≥ 0.75 F = 96 MiB); R | 133.49 / 133.61; 15.89 / 16.09 | `F128-r*/heap-*.json`, `samples.jsonl` |
| all | r1, r2 | C3 count ⌊(W − h_forced)/(4F + 1 MiB)⌋ ≤ n_w ≤ ⌊(W − h_forced)/F⌋ + 1 | 8: 10 ≤ 43 ≤ 44; 32: 2 ≤ 10 ≤ 11; 128: 0 ≤ 2 ≤ 3 — holds | `analyze_cluster.out` |
| all | rep means | C6 operand peak m, C7 live-heap peak P | m: 8.71 < 32.82 < 128.22 MiB; P: 22.81, 44.47 < 133.55 MiB — holds | `analyze_cluster.out` |
| all | r1 | recorded only: E1 − E2 (heap freed by the forced flush) vs h_forced; peak live `KeyValue`s; `proc` HFiles; master WAL dir | E1 − E2 vs h_forced: 0.88 vs 1.01; 25.94 vs 26.12; 91.60 vs 91.90 MiB. Peak live `KeyValue` instances in samples: 16–17 / 72 / 254. `proc` HFiles 44 / 11 / 3 (= n_w + 1); master WAL dir 14.8 / 39.0 / 365.0 MB (WAL roll size = F). P(8) < P(32). | `cluster-run.log`, `samples.jsonl` |

### 4.2 Conclusion and logic

1. **Validity.** Both tiers valid. Unit: the frozen knob values reached the region ([observed: `run1/unit/constructor-lines.txt`]
   `Constructor flushSize=` per rep), the other flush triggers stayed off: no flush below F in any T = 1 rep and none
   below F at T = 8 [observed: `run1/unit/analyze_unit.out`], compaction off (files = flushes; V holds), the limit was
   passed (W = 72 MiB ≫ 1–16 MiB) [observed: `run1/unit/readings.txt`]. Cluster: `KNOB-OK flushSize=F` and the
   `Injected`/`Constructor` lines in every boot, held knobs in `conf/hbase-site.xml` [observed: `run1/cluster/*/cluster-run.log`,
   `conf/`]; every workload flush began at ≥ F, so no interval/change-count/WAL-count flush fired [observed:
   `run1/cluster/*/flush-lines.txt`]; W = 348 MiB ≥ 64 MiB and above every F; no abort [observed: `analyze_cluster.out`].
2. **Readings.** Nothing contradicts another reading. Notable: at T = 8 the 4F ceiling bound twice (max(h) = 4.007 F with
   16 and 24 rejections), as B2g's last row foresees; in the cluster the operand never went past 1.04 F (single client).
   W was identical in all six boots (348.20 MiB) [observed: `analyze_cluster.out`].
3. **Matched row.** Unit B2g row 1, "For every F < W, `max(h)` ≤ 4F + one mutation, flushes ≈ W/F, and every 'Flushing'
   heapSize ≥ F" — max(h) ≤ CEIL in all 12 cap reps, flushes 71/17/4 ≈ 72/1, 72/4, 72/16, every per-flush heap ≥ F
   [observed: `run1/unit/analyze_unit.out`], plus the control row "F = 128 MiB run shows h growing to about W with no
   flush" (U5) and "blocked > 0 with T = 8 and max(h) just above 4F" [observed: same]. Cluster B3g row 1, "Flush count ≈
   W/F, each 'Flushing' heapSize ∈ [F, 4F], peak heap delta grows with F" — n_w 43/10/2 for W/F 43.5/10.9/2.7, every heap
   ∈ [F, 1.04 F], P 22.8 → 44.5 → 133.6 MiB [observed: `run1/cluster/analyze_cluster.out`], plus row 6 (positive control:
   at the default F the same workload drives the memstore to 128 MiB and the live heap to +133 MiB).
4. **Excluded rows.** Unit row 2 (max > 4F + T·c): largest 4,202,096 < 4,204,544 B. Row 3 (few flushes, h toward W):
   71/17/4 flushes, hend < F. Row 4 (heapSize < F/2): smallest per-flush heap 1.002 MiB at F = 1 MiB. Row 5 (max(h) same
   for 1/4/16): 1.6/5.1/18.0 MiB. Row 6 (control flushes): 0 files at 128 MiB. Counter-vs-real-heap row (A5): kvDelta =
   cells_end exactly in every rep [all observed: `analyze_unit.out`]. Cluster row 2 (heap same for 8 and 128): 22.8 vs
   133.6 MiB. Row 3 (heap > 4F): max 8.71 at F = 8 MiB. Row 4 (heap ≪ F): min 8.03 / 32.13 / 128.07. Row 5 (no flush
   at 8 MiB): 43. Row 7 (W < 64 MiB): 348. Row 8 (abort): none. C5 row (A9): P ≤ bound in all four cap boots [all
   observed: `analyze_cluster.out`].
5. **Observed vs. inferred.** Inferred statements the conclusion uses: (a) that `kvDelta` counts memstore cells — [inferred:
   MSLAB is off in the base class, so memstore cells are the Puts' own `KeyValue` objects (`Segment.java:157-160`); the
   F = 128 MiB control reads kvDelta = N exactly, which supports it]; (b) that the cluster's sampled peak P is the master's
   heap peak to within the sampling interval — [inferred: 2 s samples during ≈ 80 s of alters, ≈ 6.9 MiB per alter, so at
   most ≈ 10 MiB of memstore can rise and fall unseen; at F = 128 MiB P (133.5) ≥ m (128.2) shows the peak was caught];
   (c) that the T = 8 rejections are `checkResources` at 4F — [inferred: `blockedRequestsCount` is incremented only there
   (`HRegion.java:5112`), and the log lines read "Region is too busy due to exceeding memstore size limit"].
6. **Deviations and gaps.** None from the frozen design. Not observable: the master region's memstore between flushes in
   the cluster (no JMX for it, as B3d(5) says); bracketed by the per-flush heaps, `h_forced` and the live-heap samples.
   The `RegionTooBusyException` → master-abort path (9 retries) was not reached in the cluster (single client), so the
   abort consequence of the 4F ceiling is traced, not observed.
7. **Core question.** Yes. The constraint caps the memstore of the master local region: in both tiers each flush begins as
   soon as heap + off-heap reaches F (parts 3, 4), the peak and the flush count follow F across 1–128 MiB (unit) and
   8–128 MiB (cluster), and the real resource follows the counter — live `KeyValue`s at quiescence (unit) and the master's
   live heap (cluster: +23 / +44 / +134 MiB, and the heap freed by a forced flush equals that flush's memstore) (parts 1–5).
   The hard ceiling at 4F bound under eight concurrent writers (part 2).

**Conclusion (one line):** unit B2g row 1 — confirmed; cluster B3g row 1 — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/constructor-lines.txt` (counts per F above), `run1/unit/readings.txt` (W, files, entries), every `run1/cluster/*/cluster-run.log` (KNOB-OK, leftovers rc=0, too-busy 0, abort 0) and `conf/hbase-site.xml` of F8-r1 (held knobs). |
| 2. Readings | yes | Re-computed by hand: F1M-T8 rep 3 max 4,202,096 vs 4,194,304 + 8 × 1152 + 1024 = 4,204,544; unit F1M-T1 rep 1 kvDelta 534 = (615,680 − 512)/1152; F128-r1 P = 169,792,696 − 29,821,320 = 139,971,376 B = 133.49 MiB; F128-r1 flush heaps 134,450,856 and 134,290,400 B and h_forced 96,368,816 B in `flush-lines.txt` lines 780, 1176, 1456 after the marker at 1450. |
| 3. Matched row | yes | B2g row 1 and B3g row 1 quoted from `run1/case-amended.FROZEN.md`; each clause has a reading above. |
| 4. Excluded rows | yes | Every B2g/B3g row (and the A5/A9 rows) addressed in part 4; no Refuted row has a matching reading. |
| 5. Observed vs. inferred | yes | (a) supported by U5 (kvDelta = N = 65536 at 128 MiB); (b) supported by P ≥ m at 128 MiB and peak `KeyValue` count 254 ≈ 128 MiB / 0.5 MiB; (c) `run1/unit/flush-lines.txt` holds 40 "Region is too busy due to exceeding memstore size limit" lines = 16 + 24. |
| 6. Deviations and gaps | yes | `run1/chain.log`: steps in the frozen order, no overlap; the analysis scripts' sha256 at the end equal `run1/analysis-scripts-at-freeze.sha256`. |
| 7. Core question | yes | Ceiling follows the knob (per-flush heap ≈ F at every F, both tiers) and direct disallow evidence (flush at F; 4F rejections at T = 8). |

### 5.2 Run 2?

**No** — 2026-12-08. Both tiers matched their confirm row on every frozen band in every rep; the inferred statements are
supported by the run's own controls (5.1, part 5); the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate positive, effect caps: both tiers
Confirmed — caps.

**Claim tested (B1):** while the HMaster's local region receives writes, its memstore (heap + off-heap) is flushed each
time it reaches `F = hbase.master.store.region.flush.size`; it is never more than 4·F plus one mutation; the number of
flushes over a workload writing W is about W/F (between W/(4F) and W/F + 1); lowering F lowers the peak retained
memstore and the master's heap high-water mark roughly in proportion; F above W lets memstore grow to W with no
size-triggered flush. "Confirmed" below means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g row 1 (with the control row and the T = 8 4F-ceiling row) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | Confirmed — B3g row 1 (with the positive-control row 6) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); the default F = 128 MiB arm served as the cap-above-workload
control in both tiers (unit: memstore grew to W = 72 MiB with no flush; cluster: 128 MiB per flush and +133.6 MiB of
live heap on the same workload that stayed at 8.7 MiB / +22.8 MiB at F = 8 MiB).

**Retry list:** not entered (strong class; no design defect).

**Findings beyond the verdict (doc/upstream candidates):**
- With the shipped default (128 MiB, no `hbase-default.xml` entry) a master that persists large procedures holds up to
  128 MiB of procedure-store memstore (+133.6 MiB live heap here) and blocks writes only at 4 × 128 MiB = 512 MiB; a master
  region write rejected 9 times aborts the master (`MasterRegion.java:167-176`). The key is undocumented.
- Each `alter` that carries a 256 KiB table-metadata value writes ≈ 6.9 MiB into the master store (every persisted
  `ModifyTableProcedure` state holds both descriptors), so descriptor size is amplified ≈ 27× in master memstore and WAL;
  the master WAL directory reached 365 MB at the default F (roll size = F) vs 14.8 MB at 8 MiB.
- Procedure-store cells larger than 256 KiB bypass MSLAB, so the master's heap returns after each flush (heap freed by a
  forced flush = its memstore: 91.6 vs 91.9 MiB); case A4's high-water-mark statement applies only to small cells.

**Feedback filed:** the case file's section D "Stage-4 feedback" filled in `case-amended.md` (to be committed by the
coordinator with A1–A9); no section amended beyond A1–A9.
