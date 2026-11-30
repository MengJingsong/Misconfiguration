# OnDiskIndexBuilder.BLOCK_SIZE-hasSpaceFor-sizeAfter--autonomous — stage-4 results  <!-- file: results/OnDiskIndexBuilder.BLOCK_SIZE-hasSpaceFor-sizeAfter--autonomous.md -->

> **Case:** [`OnDiskIndexBuilder.BLOCK_SIZE-hasSpaceFor-sizeAfter--autonomous`](../../stage3-ai-deep-read/cases/OnDiskIndexBuilder.BLOCK_SIZE-hasSpaceFor-sizeAfter--autonomous.md) (Cassandra extension set, order 167)
>
> **Status:** verdict filed (run 1 + self-check; no run 2), 2026-11-29
>
> **Outcome class:** true negative (estimate `negative`; unit and cluster tiers both Confirmed — does not cap)
>
> **Agent:** autonomous. "§9a" means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback field is section D.

Results and harness are kept outside the repository (`~/writeup-ext/out/o167/`), as instructed for this batch. Nothing in the repo was edited.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: commit `fbf13e8c0`, sha256 `709201864cb68de0a52fde5e801e1013114f9c6629dc12fbad08632555a6c44d`. **Frozen after the audit's amendments A1–A6** (2026-11-29): `~/writeup-ext/out/o167/case-amended.md`, sha256 `bbc0965593c24db4384216d1036e0c6c3fb5a3a2f66cd709b69499a898e6a6c6`. B2f/B3f copied to `harness/predictions-frozen.md` (sha256 `b06e5460…d466`). Freeze record: `harness/freeze.sha256`, written 2026-11-30T01:57:41Z, before any build or run. |
| **Harness** | `~/writeup-ext/out/o167/harness/`: `BlockSizeProbeTest.java` (copied verbatim from B2a, sha256 `58907ba6…c111`), `unit.sh` (B2e), `cluster.sh` (B3a–B3e), `analyze.py` (comparison against B2f/B3f, written after the run, reads only the raw files), `md5-*.txt` (base copy against repo). Not committed (outside the repo by instruction). |
| **Tiers and values** | Unit: `BLOCK_SIZE` 4096 (stock) and 8192 (patched copy); N 10⁴/10⁵/10⁶ at L=16; L 16/64/256/1000; positive control C1 (1 MiB segment rule) in both builds. Cluster: `BLOCK_SIZE` 4096 (not settable); tables t16 (10⁵, L16), t16m (10⁶, L16), t256 (10⁵, L256); positive control `max_compaction_flush_memory_in_mb` 1 (pc_cap) vs default 153.6 MiB (pc_def). |
| **Audit bottom line** | **Ready after amendments** — 2026-11-29 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A | constrained quantity is memory or disk bytes | Met | A2/B2d: heap of the staging buffers (`block_buf_bytes`), builder heap (`deep_bytes`), SI file bytes. |
| A | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Partly | `BLOCK_SIZE` is a compile-time constant (A1), so only 2 values (4096, 8192, by patched build; B2b explains why 8192 is the smallest safe change). The workload axes N (3 values) and L (4 values) carry the dose-response. Acceptable for a not-settable constant. |
| A | real resource measured, not only the counter (gap named) | Met | jamm `measureDeep` of the builder, reflected buffer capacity, file size on disk; B2d names what is not observed (buffer fill at check time, transient `finish` heap) and B3d(4) drops node heap as evidence. |
| A | usage driven to the limit and past it | Met | B2c: 62–6667 check crossings per run; B3c: 614/6135/6667. |
| B | each step says what it establishes | Met | B2d/B2h. |
| B | prediction stated in numbers or a clear relation | Met | B2f table (exact k, F_max, blocks, levels, buffers, est; file ±1%) and relations; B3f table. |
| B | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g cover overshoot, level-off, follows-knob, buffers grow, limit never reached, control did not move. |
| B | confirmation needs ceiling-follows-knob and direct disallow evidence | Met (negative file) | For a "does not cap" file: F_max ≤ B−3 with k_first/data_blocks as predicted is the direct evidence the check fired; the claim then rests on totals not following B. |
| B | alternative explanations and their controls | Met | C1 and pc_cap/pc_def positive controls; exact `est_bytes` for same workload; fixed-length terms. |
| C | a human can follow it from the intro and §9a | Met | B1 + B2g/B3g. |
| C | an AI can run §9b–§9e without re-deriving the code path | Partly | Runnable, but three facts were wrong or missing: the test heap (A1), stale inlined constants in a pre-built copy (A3), and a histogram grep that cannot match (A5). |
| C | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly | B2b vs B2e step 6 disagreed on whether the patched build runs c1 (A4). |
| D | harness and environment prerequisites exist or are listed | Met | Probe class given in full; environment.md supplies JDK 11/Ant and the base copy (A2). |
| D | workload arithmetic reaches the limit (data, time, disk, memory) | Met | ≈ 1 GB disk for two copies plus data, 30 GB free; R3 builder ≈ 400 MB fits the 1 GiB test heap (A1). |
| D | load-bearing citations spot-checked against the pinned source | Met | Checked in `systems/cassandra/source` (5.0.9): `OnDiskIndexBuilder.java:127,165-197,264-324,428-442,545-556,558-570,621-664`; `PerSSTableIndexWriter.java:240-303,365-369`; `IndexMode.java:58-60,186-194`; `DataOutputBufferFixed.java:46-50`; `conf/cassandra.yaml:706,960,966,1023,1992`; `cassandra-env.sh:235`. All as cited, except `build.xml:1255` (A1). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| A1 | B2a: `testsome` forks with `junit maxmemory="1024m"` (`build.xml:1153`); `-Xmx4G` at `build.xml:1255` belongs to the `testlist` macro. State the 1 GiB heap; an OOM would be a runbook defect. | Applied, 2026-11-29 (case-amended.md, B2a) | Wrong citation; does not touch the predictions. |
| A2 | B2e step 2: copy `/mydata/s4/cassandra-base` (md5-checked against the repo source) instead of `~/cassandra-5.0.9`. | Applied, 2026-11-29 (B2e step 2) | environment.md is the node procedure. |
| A3 | B2e step 3: in the patched copy also `touch OnDiskBlock.java OnDiskIndex.java` and check with `javap` that every inlined use reads 8192. | Applied, 2026-11-29 (B2e step 3) | `build.xml` has no `<depend>`; a pre-built copy would keep 4096 inlined in the reader classes, so the "consistent format" premise of B2a would be false. |
| A4 | B2b: patched copy runs `r2,r3,c1`, matching B2e step 6 and B2f. | Applied, 2026-11-29 (B2b) | Internal inconsistency. |
| A5 | B3d(3): grep `'OnDiskIndexBuilder\$Mutable(Data)?Block( |$)'`. | Applied, 2026-11-29 (B3d) | On JDK 11 an unnamed-module class name ends the histogram line, so the filed pattern with a trailing space can never match (confirmed by the run: matched lines end at the class name). |
| A6 | B3e(1): raise `ulimit -n` (node soft limit 1024) and wait for `statusbinary` = running; stop if the daemon dies. | Applied, 2026-11-29 (B3e step 1) | environment.md §6. |
| R1 | For stage 3: note that the C1 positive control re-implements the segment rule inside the probe rather than calling `PerSSTableIndexWriter`; the cluster tier's pc_cap is the in-tree control. | Left for stage 3 | Does not affect validity. |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-29 (MST) / 2026-11-30 UTC, 18:52–19:08 MST |
| Node | `ms0604` = `node2.jason92-326377.misconfiguration-pg0.utah.cloudlab.us`, Utah m400, **aarch64**, 8 cores, 62 GiB |
| OS and kernel | Ubuntu 22.04.1 LTS, `5.15.0-191-generic` |
| JDK | OpenJDK 11.0.33 (`11.0.33+9-post-1ubuntu1-22.04.1`) |
| Ant | 1.10.12 |
| Local source copy | `cp -a /mydata/s4/cassandra-base` → `$RUN/stock`, `$RUN/b8192`; base md5-identical to repo `systems/cassandra/source/` at commit `28362d1b1` except build-generated files (`harness/md5-diff.txt`) |
| Case-file commit / harness | `fbf13e8c0` / harness outside the repo (sha256 in `harness/freeze.sha256`) |
| Storage | `/mydata` (local LVM, 39 GB, 30 GB free); `RUN=/mydata/jingsong-cass-s4/o167` |
| Full logs | node: `/mydata/jingsong-cass-s4/o167/logs/` (unit.log, cluster.log, build-*.log, test-*.log, system.log, debug.log, gc.log); excerpts here in `run1/` |
| Builds | stock `ant jar build-test` 1 min 3 s; b8192 1 min ≈ 10 s; both `BUILD SUCCESSFUL` |
| Node lock | `/mydata/s4/NODE-LOCK` held 18:52:37–19:10 MST, released; driver PID file removed |

## 3. Runbook defects

None during run 1. The three execution problems found by the audit (A1, A3, A5) were fixed before the freeze.

## 4. Run 1

**Scope:** both tiers, all values. **Command logs:** `run1/unit.log`, `run1/cluster.log`.

### 4.1 Readings

**Unit tier** (`run1/probe-B4096.csv`, `run1/probe-B8192.csv`; comparison `run1/analysis.txt`; JUnit `run1/TEST-stock.xml` 7/7 pass, `run1/TEST-b8192.xml` 3/3 pass)

| Run | B | L | N | k_first | F_max | F_min_nonfinal | data_blocks | levels | block_buf_bytes | est_bytes | deep_bytes | file_bytes | vs B2f |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | 4096 | 16 | 10⁴ | 163 | 4079 | 4079 | 62 | 1 | 8192 | 2 360 000 | 3 985 888 | 1 270 284 | exact; file +0.02% |
| R2 | 4096 | 16 | 10⁵ | 163 | 4084 | 4079 | 614 | 2 | 12 288 | 23 600 000 | 40 248 928 | 12 596 080 | exact; −0.03% |
| R3 | 4096 | 16 | 10⁶ | 163 | 4084 | 4079 | 6135 | 2 | 12 288 | 236 000 000 | 400 389 152 | 125 853 952 | exact; +0.00% |
| R4 | 4096 | 64 | 10⁵ | 55 | 4036 | 4019 | 1819 | 2 | 12 288 | 28 400 000 | 45 048 928 | 22 505 984 | exact; +0.03% |
| R5 | 4096 | 256 | 10⁵ | 15 | 3979 | 3979 | 6667 | 4 | 20 480 | 47 600 000 | 64 248 928 | 56 635 240 | exact; +0.06% |
| R6 | 4096 | 1000 | 10⁴ | 4 | 4040 | 4040 | 2500 | 6 | 28 672 | 12 200 000 | 13 825 888 | 23 926 872 | exact; +0.11% |
| R2′ | 8192 | 16 | 10⁵ | 327 | 8179 | 8179 | 306 | 1 | 16 384 | 23 600 000 | 40 248 928 | 12 544 428 | exact; +0.04% |
| R3′ | 8192 | 16 | 10⁶ | 327 | 8188 | 8179 | 3059 | 2 | 24 576 | 236 000 000 | 400 389 152 | 125 386 752 | exact; −0.01% |

| Relation (B2f) | Predicted | Reading |
|---|---|---|
| deep R3/R2 | [9, 11] | 9.948 |
| file R3/R2 | [9, 11] | 9.992 |
| block_buf_bytes max | ≤ 28 KiB | 28 672 (R6, 7 buffers) |
| deep, B=8192 vs 4096 | ±2% | 0.000% (R2, R3 identical) |
| file, B=8192 vs 4096 | ±2% | −0.410% (R2), −0.371% (R3) |
| F_max ≤ B−3 | all | yes (max 4084 stock, 8188 patched) |
| C1 segments / maxEst | 23 / 1 048 784 | 23 / 1 048 784 (both builds) |
| C1 maxDeep vs deep(R2)/22.5 | ±20% | 1 775 168 = 0.992× |
| No `BufferOverflowException`, no `.db` left | — | none (`run1/unit.log`) |
| Patched build consistent (A3) | 8192 everywhere | `javap`: `MutableBlock` `sipush 8192`, `OnDiskBlock` `long 8192l`; stock 4096 (`run1/javap-readers.txt`) |

**Cluster tier** (`run1/inst1-si.txt`, `run1/inst2-segments.txt`, `run1/inst3-histogram.txt`, `run1/sstables.txt`, `run1/segment-lines.txt`, `run1/system-sasi-excerpt.txt`)

| Value | Table | Observable | Reading | B3f |
|---|---|---|---|---|
| B=4096 | t16 (10⁵, L16) | Σ SI bytes / files | 12 596 080 / 1 | 12.6 MB ±2% → −0.03%; equals unit R2 byte for byte |
| B=4096 | t16m (10⁶, L16) | Σ SI bytes / files | 125 874 524 / 4 (memtable auto-flushed 3× during COPY) | 125.9 MB → −0.02%; t16m/t16 = 9.993 ∈ [9.5, 10.5]; R3 + 20 572 B over 3 extra SSTables (≤ 3×30 KiB) |
| B=4096 | t256 (10⁵, L256) | Σ SI bytes / files | 56 635 240 / 1 | 56.6 MB → +0.06%; equals unit R5 |
| default cap | pc_def | SI after compact; segment lines; temp files | 12 596 080 / 1; **0**; 0 | ≈ t16; 0 |
| cap 1 MiB | pc_cap | SI after compact; segment lines; temp files | 12 596 080 / 1; **23** (`_0`…`_22`); 0 | ≈ t16; 23; deleted |
| B=4096 | t16m flush | instrument 3 (A5 pattern) | 8 samples; 2 caught a builder: 2 `MutableBlock` + 1 `MutableDataBlock` = 3 | ≤ 3 per builder |
| — | node | `^ERROR` lines; "SASI indexes are disabled" / "Failed to build index segment" | 0; 0 | — |

### 4.2 Conclusion and logic

1. **Validity.** Unit: every run crossed the check N/k times (data_blocks 62–6667) [observed: `probe-B4096.csv`]; `est_bytes` exact in all runs, so each build got the same workload [observed: `analysis.txt`]; the patched build reads 8192 in writer and reader classes [observed: `javap-readers.txt`]; all tests passed [observed: `TEST-*.xml`]. Cluster: SASI enabled and indexes built (SI files present, 0 errors) [observed: `system-sasi-excerpt.txt`, `cluster.log`]; autocompaction off (t16m kept 4 SSTables until the end) [observed: `sstables.txt`]. Valid.
2. **Readings.** Nothing unusual. t16m had 4 SSTables instead of 1 because the memtable flushed on its own during the 1M-row COPY; B3f allows for this, and the extra 20 572 bytes is the per-SSTable overhead [observed: `inst1-si.txt`, `system-sasi-excerpt.txt`]. Side reading: `deep_bytes` is 1.13–1.71× `est_bytes` [observed: `analysis.txt`], so `estimatedMemoryUse()` underestimates the builder's real heap (not this case's claim).
3. **Matched rows.** B2g: "deep_bytes and file_bytes grow about 10× per 10× N; block_buf_bytes ≤ 28 KiB; B=8192 changes deep and file by < 2%; C1 shows deep capped near 1 MiB → **Claim confirmed**", preceded by the gate row "F_max ≤ 4093 (≤ 8189 patched); k_first and data_blocks as predicted" — readings 9.948/9.992, 28 672, 0.000%/−0.41%/−0.37%, C1 1.78 MB per segment against 40.2 MB unsegmented, F_max 4084/8188 [observed: `probe-*.csv`, `analysis.txt`]. B3g: "SI bytes scale about linearly with N (ratio about 10) and with L as predicted; pc_cap shows about 23 segment flushes against 0 for pc_def → **Claim confirmed**" — 9.993, t256 = R5, 23 vs 0 [observed: `inst1-si.txt`, `inst2-segments.txt`].
4. **Excluded rows.** B2g overshoot row: F_max ≤ B−3 everywhere, no exception. B2g refuted row (level off / >10% change with B): ratios ≈ 10, change ≤ 0.41%. B2g refuted row (buffers grow linearly with N): 12 288 at both 10⁵ and 10⁶. B2g not-confirmed row: data_blocks ≫ 1, C1 = 23 segments, deep reduced 22.7×. B3g refuted rows: ratio 9.993 (no level-off); SI per SSTable grows with data (t16m's three large SSTables hold about a third of 10⁶ rows each and carry 41.7–41.8 MB of SI each, against 12.6 MB for 10⁵ rows); instrument 3 saw 3 instances, not growing. B3g not-confirmed row: pc_cap 23 segment lines, SI files present.
5. **Observed vs. inferred.** Inferred: (a) the check fired at each block boundary — inferred from the file (every flushed block holds what the buffer held), as B2d states; supported by exact k_first/data_blocks/F_min_nonfinal. (b) The 4096/8192 staging buffers are the only heap the check governs — from the source (A3 of the case), measured as `block_buf_bytes`. (c) Unit heap was 1 GiB — from `build.xml`, not observed in the JVM (not load-bearing).
6. **Deviations and gaps.** Only the dated pre-run amendments A1–A6. Transient heap inside `finish` and node-level heap were not measured (stated in B2d/B3d). Instrument 3 sampled 8 times and caught the builder in 2; it is secondary.
7. **Core question.** The check bounds one term block (F_max ≤ B−3, blocks filled to the limit), but total usage follows the workload, not the constant: builder heap and SI bytes scale ≈ 10× per 10× N, and doubling `BLOCK_SIZE` leaves builder heap unchanged and SI bytes within 0.41%, while the check-governed buffers stay at (levels+1) × B ≤ 28 KiB. Where a real heap cap binds (C1, pc_cap) the same instruments move. `BLOCK_SIZE` does not cap memory or disk.

**Conclusion (one line):** B2g "Claim confirmed" and B3g "Claim confirmed" — confirmed (does not cap).

## 5. Self-check of run 1 — AI

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `probe-B4096.csv`/`probe-B8192.csv` (data_blocks, est_bytes), `TEST-stock.xml` (7 tests, 0 failures/errors), `TEST-b8192.xml` (3, 0), `javap-readers.txt` (8192l/8192 in b8192), `cluster.log` (node up, no STOP), `sstables.txt`. |
| 2. Readings | yes | `inst1-si.txt` t16m 4 files; `system-sasi-excerpt.txt` lists nb-1..nb-4 SI files 41 766 944 + 41 766 944 + 41 742 360 + 598 276 = 125 874 524. |
| 3. Matched row | yes | `analysis.txt` recomputed from the CSVs by `harness/analyze.py`; every B2f exact column matches, every relation inside its bound; `inst2-segments.txt` 0 / 23. |
| 4. Excluded rows | yes | Each refuted / not-confirmed row of B2g and B3g addressed above with a reading from the same files. |
| 5. Observed vs. inferred | yes | Inferred (a) is the design's own stated method (B2d); (b) is backed by the measured `block_buf_bytes`; (c) is not used by the conclusion. |
| 6. Deviations and gaps | yes | Amendments are dated and precede the freeze (`harness/freeze.sha256` 01:57:41Z; unit log starts 18:57:50 MST = 01:57:50Z). |
| 7. Core question | yes | The logic follows B1: per-block bound observed, totals follow N and L, insensitive to B, positive controls move. |

### 5.2 Run 2?

**No** — 2026-11-29. The conclusion rests on observed, exact readings that match a pre-computed table, both tiers agree byte for byte (cluster SI = unit file size), and the result neither refutes the case nor confirms a bypass.

## 6. Run 2

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** **true negative** — both tiers Confirmed, effect `does not cap`.

**Claim tested (B1):** the `BLOCK_SIZE` check at `OnDiskIndexBuilder.java:545` caps only each term block's footprint (≤ B−3); it does **not** cap the memory or disk that SASI index building uses — builder heap and index file size grow about linearly with N, the check-governed buffers stay at (levels+1) × `BLOCK_SIZE`, and doubling `BLOCK_SIZE` changes total index size by < 2%.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | B2g "Claim confirmed" | does not cap | run 1 + self-check | 2026-11-29 |
| Cluster | B3g "Claim confirmed" | does not cap | run 1 + self-check | 2026-11-29 |

**Positive control:** unit C1 (segment rule at 1 MiB on the same terms) held each builder to `maxEst` 1 048 784 and `maxDeep` 1 775 168 B against 40 248 928 B unsegmented (23 segments, both builds); cluster pc_cap (`max_compaction_flush_memory_in_mb` = 1) forced 23 "Flushed index segment" lines against 0 for pc_def on identical data.

**Feedback filed:** section D of `~/writeup-ext/out/o167/case-amended.md` (outside the repo; the repo's case file, `_INDEX.md` and HANDOFF were not edited, per the run instructions). Amendments A1–A6 are dated in that file.
