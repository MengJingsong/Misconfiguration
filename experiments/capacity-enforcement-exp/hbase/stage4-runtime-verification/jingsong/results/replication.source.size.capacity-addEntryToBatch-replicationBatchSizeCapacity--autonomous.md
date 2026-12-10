# replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity--autonomous — stage-4 results  <!-- file: results/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity--autonomous.md -->

> **Case:** [`replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity--autonomous.md)
>
> **Status:** verdict filed (run 1 + self-check; no run 2), 2026-12-10
>
> **Outcome class:** true positive — estimate `positive`; unit Confirmed — caps and cluster Confirmed — caps: every full batch ended in [C, C + one entry) at C = 1, 4, 16, 64 MiB (unit), and with the shipper stalled the RegionServer held exactly (nb.batches + 2) batches: P = 3.0002–3.0018 C at C = 16, 64, 128 MiB and 5.0007 C at nb.batches 3, with live heap 1.05–1.07 × P; the 256 MiB total quota bound the 128 MiB arm at 2 C ([definition](../../../../stage4-runtime-verification/README.md#outcome-class)). strict = lenient.
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e;
> the case file's feedback section is its section D.

Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).
Raw excerpts: `replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity--autonomous/run1/`. Harness: `../harness/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity--autonomous/`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Case file at commit `463ee7d55` (repo HEAD `3636f2d5f` when the run started). As filed sha256 `0f7549a256eb4737dd829006b3c1ff6a3b16c04faf99605f9aeef9572e235a9d`; after amendments A1–A13 (2026-12-10) **frozen sha256 `d1207d8237f8303a4e62302386e9f07378146c7a096b4fe4f42c6eeb738aa893`** (`run1/case-amended.FROZEN.md`, `run1/freeze-time.txt`: frozen 2026-12-10 03:41:20 EST = 08:41:20 UTC, before any run-1 reading). After the freeze one runbook-defect note D1 (a path only; no prediction, band or analysis script changed) was added to `case-amended.md`, so the final file's hash differs (§3; final `case-amended.md` with D1 and section D: sha256 `6d0e26904e220f1b1155715b34253953fca995f33fddadb0f9034449ea795470`) |
| **Harness** | `harness/…/`: `TestReplicationSourceBatchSizeCapacity.java` (unit probe), `run-unit.sh`, `run-cluster.sh`, `chain-run1.sh` (sequencer), `check-unit.py`, `check-cluster.py`, `known-answer/` (unit and cluster: synthetic inputs per verdict branch + the real pre-freeze instchecks, generators `gen.py`), `known-answer-results.txt`, `sha256-at-freeze.txt`, `measure-lib.version` |
| **Tiers and values** | Unit (B2): `replication.source.size.capacity` C = 1 MiB, 4 MiB, 16 MiB, 64 MiB (default) with 100 KB entries; U5/U6 overshoot rows (3 MB and 8 MB entries at C = 4 MiB); controls U7 (quota 8 MiB binds) and U8 (`nb.capacity` 50 binds); `-Xmx3g`, Parallel GC. Cluster (B3): standalone source, C = 16 MiB, 64 MiB (default), 128 MiB with `nb.batches` 1; R4 C = 64 MiB with `nb.batches` 3; control R5 C = 128 MiB with the default 256 MiB total quota; source `HBASE_HEAPSIZE=4G` (CMS, shipped `HBASE_OPTS` unset) |
| **Audit bottom line** | **Ready after amendments** — 2026-12-10 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: RegionServer heap holding decoded WAL entries read ahead per WAL group |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | unit 1/4/16/64 MiB (default 64 MiB); cluster 16/64/128 MiB (default 64 MiB) |
| A. Core question | real resource measured, not only the counter | Partly → Met (A3, A9) | B2d's `MemoryMXBean` after `System.gc()` is TLAB-sensitive; A3/A9 use measure-lib `live-heap` (class-histogram Total after full GC) at both tiers |
| A. Core question | usage driven to the limit and past it | Met | unit K entries ≥ 4 batches at every C; cluster 100,000 rows ≈ 1.06 GB of WAL ≥ 4 batches at C = 128 MiB; shipper stalled by the throttle |
| B. Logic | each step says what it establishes | Met | B2g/B3g |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A5, A8) | B2f exact in entries/bytes; B3f MB bands rounded (R3 band [403, 410] MB excluded the exact 3C = 402.65 MB) and based on BufferedMutator entries of unfixed size → exact byte bands with a one-entry bound (A8) |
| B. Logic | every plausible outcome has a conclusions row | Met | exceeds by > one entry, flat across C, heap ≫ counter, (nb+1) multiplier, stall failed, quota bound |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | per-batch heapSize ∈ [C, C+e) at four C (unit, direct); P = (nb+2) batches of C at three C, per-batch entry counts from the reader's DEBUG line (cluster, A11) |
| B. Logic | alternative explanations and their controls | Met | U7/U8 and R5 controls; one WAL, no roll, quota 8 GiB / 4 GiB, `nb.capacity` 25,000 not binding |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate + B1 |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A2, A7) | `mvn install` from a copy (not allowed here), PE family `info`≠`info0`, table could split |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A5, A10, A12) | plateau rule, drain rule and verdict mapping written out |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | node pc99 built 2026-12-07; harness written in step 1 |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | unit ≤ 300 MB of WAL in MiniDFS, 3 GB heap; cluster ≈ 2.5 GB disk per arm, 4 GB heap, < 600 MB held |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ReplicationSourceWALReader.java:100-115, 211-228, 238-264`, `WALEntryBatch.java:64-65, 153-165, 179-183`, `ReplicationSourceManager.java:965-1032`, `ReplicationSourceShipper.java:100-200`, `ReplicationSource.java:463-491, 802-808`, `ReplicationThrottler.getNextSleepInterval` all as cited |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Run from a per-case copy without `mvn install` (A1) | applied 2026-12-10 (A1) | a case copy is never installed into the shared `~/.m2` |
| 2 | Warm-up arm before the first heap baseline, ordered test methods (A2) | applied (A2) | first-baseline extras of a fresh JVM (HBase o7) |
| 3 | TLAB-free heap instrument in both tiers (A3, A9); two cluster baselines, H0 = second | applied (A3, A9) | `MemoryMXBean` after `System.gc()` carried 5–13 MB in earlier cases |
| 4 | stubOnly mocks (A4) | applied (A4) | Mockito keeps invocation arguments |
| 5 | Judge B2f in a frozen script from logged lines; exact bands and B2g mapping (A5) | applied (A5) | assertions would stop a test at the first miss and hide later rows |
| 6 | PE family `info0`; one region (A7) | applied (A7) | PE writes `info0`; a split changes entries per region |
| 7 | autoFlush load, one row per WAL entry; byte bands with EMAX = 12,000 B (A8) | applied (A8) | BufferedMutator entry size is not fixed by source; R3's filed MB band excluded 3C |
| 8 | Plateau rule and NA handling for the 5 s JMX poll (A10); throttle-before-enable order (A12) | applied (A10, A12) | stop condition exact |
| 9 | Per-batch DEBUG line of the reader, recorded only (A11) | applied (A11) | direct per-batch evidence at the cluster tier |
| 10 | The code comment at `ReplicationSourceWALReader.java:103-104` ("× (nb.batches + 1)") omits the shipper's batch | left for stage 3 / upstream doc | the file already says so (A3); confirmed by R1–R4 (§4) |

**Analysis scripts at freeze** (also A13 in the frozen case file; known-answer inputs in `harness/known-answer/`, outputs in `harness/known-answer-results.txt`):

| Script | sha256 at freeze | Known-answer inputs → expected = actual |
|---|---|---|
| `check-unit.py` | `40bf1e1a4637367dbb698c4301e63219cdf31886f72a73cd97312d2edee8fd34` | pass → Confirmed; U4 one batch of 3,000 → Refuted; U3 heap NA → Partial; malformed line → Not confirmed; U7 missing → Partial; U1 missing → Not confirmed; real unit instcheck (W0, IC1, IC7) → 14/14 bands pass |
| `check-cluster.py` | `8acee4b59e8c1883acf5cb530e37e2556f3c479f237bf4ec0ee82ad1668d50ce` | pass → Confirmed; flat P → Refuted; (nb+1) multiplier → Confirmed (amended multiplier); ΔH > 2P → Partial (weakened); R2 heap NA → Partial; R3 no plateau → Not confirmed; R5 no WARN → Partial; real cluster instcheck (IC1 size, IC5 quota) → 5/5 bands pass |
| `run-unit.sh` | `b05cc794…` at freeze; `197e4285…` after D1 (path only) | runner |
| `run-cluster.sh` | `19a6deb2eeda941f828527bbba1898cc21a51409a3678d755c997f3e1bc39f94` | runner (plateau rule A10) |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` | library (not edited) |

End-to-end check on real pre-freeze output (by hand): the unit instcheck's `O107-BATCH` lines give IC1 batches of 21 entries × 100,195 B = 2,104,095 B and P = 4,208,190 = two of them, read from the test JVM's own objects; the cluster instcheck's `used.tsv` (from `/jmx`, `"source.walReaderEditsBufferUsage": <n>`) gave IC1 P = 12,590,598 = 3 × 4,196,866 = 3 × 401 entries (DEBUG `Read 401 WAL entries` × 4) and IC5 P = 8,393,732 with the WARN `buffer usage 8393732B exceeds limit 8388608B` in the RegionServer log — each band read the value from where HBase writes it. The first cluster instcheck attempt read the counter as NA (regex expected `" : "`; the servlet writes `": "`); fixed before the freeze and re-run.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-10 (node clock MST; session node EST; HBase logs UTC) |
| Node (CloudLab name and type) | `pc99` (`node4` of `jason92-326665`), 32 cores, 125 GiB RAM |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3 (unit tier, online); cluster tier: the 2026-12-07 distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (`-Dhadoop.profile=3.0`), copied to the run folder |
| Local source copy | `copy-source.sh` of `systems/hbase/source/` (rel/2.6.7) at repository commit `3636f2d5f`, to `<run>/srccopy` (D1) |
| Case-file commit / harness commit | `463ee7d55` / not committed yet (the coordinator files `harness/`) |
| Storage for node data | `/mydata` local disk on pc99 |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity-run1/` (`logs/`, `unit/run/`, `cluster/run/<arm>/`) |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | run 1, first start (03:41 EST) | B2a (A1 copy path) | The unit case copy at `<run>/src` had been deleted by the cluster instcheck's per-arm cleanup (`rm -rf <run>/src`, the source cluster's data dir). Maven stopped at "Could not find the selected project in the reactor: hbase-server"; no test ran, no reading existed. The chained cluster step was stopped during peer start-up (no source cluster had started) so the unit tier would still run first (`run1/attempt1-D1/`). | Copy to `<run>/srccopy`; `run-unit.sh` paths changed (sha256 `b05cc794…` → `197e42856d86abebe2ddf6ae4682ccd1093e4c61ebd5205f81103d25ce0d8131`). Predictions, bands and both analysis scripts unchanged; both tiers restarted from the beginning (03:42 EST). | AI, 2026-12-10 (runbook defect with §9a unchanged) | not committed (case-amended.md note D1, coordinator files it) |

## 4. Run 1

**Scope:** unit tier U1–U8 (+ discarded warm-up W0) and cluster tier R1–R5, as frozen. **Command log:**
`run1/unit/run-unit-run.out`, `run1/cluster/run-cluster-run.out`, `run1/chain-run1.out`.

### 4.1 Readings

**Unit tier** (`run1/unit/check-unit.out`, `run1/unit/o107-lines.txt`; surefire `Tests run: 11, Failures: 0, Errors: 0, Skipped: 2`, `run1/unit/surefire-summary.txt`). Entry size e = 100,195 B (V = 100,000) in U1–U4, U7, U8.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U1 C = 1,048,576: k = ceil(C/e) = 11; all 90 full batches nb 11, heapSize 1,102,145 (1.0511 C ∈ [C, C+e)); used == heap; P = 2,204,290 = 2 batches; effective C in `inited` line | PASS | `check-unit.out`, `o107-lines.txt`, `inited-lines.txt` |
| U2 C = 4,194,304: k = 42; 23 full batches of 4,208,190 (1.0033 C); P = 8,416,380 = 2 batches | PASS | same |
| U3 C = 16,777,216: k = 168; 5 full batches of 16,832,760 (1.0033 C); P = 33,665,520; H1 − H0 = 34,091,152 = 1.013 P (band 0.75–1.25); KeyValue Δ 336 = 2 × 168 (recorded) | PASS | same |
| U4 C = 67,108,864 (default): k = 670; 4 full batches of 67,130,650 (1.0003 C); P = 134,261,300; H1 − H0 = 135,118,864 = 1.006 P; KeyValue Δ 1,340 = 2 × 670 (recorded) | PASS | same |
| U5 C = 4 MiB, e = 3,000,195: every batch nb 2, heapSize 6,000,390 = 1.43 C (< C + e) | PASS | same |
| U6 C = 4 MiB, e = 8,000,195: every batch nb 1, heapSize 8,000,195 = 1.91 C (single entry > C, not capped) | PASS | same |
| U7 control, quota 8,388,608: batch 1 nb 84 = ceil(Q/e), heapSize 8,416,380 < C; P = one batch; reader TIMED_WAITING; 342 quota WARN lines for peer U7 | PASS | `check-unit.out`, `warn-per-peer.txt`, `warn-first3.txt` |
| U8 control, nb.capacity 50: every full batch nb 50, heapSize 5,009,750 < C; P = 10,019,500 = 2 batches | PASS | `check-unit.out` |
| Frozen script verdict | `VERDICT unit: Confirmed - caps` | `check-unit.out` |

**Cluster tier** (`run1/cluster/<arm>/check-cluster.out`, `run1/cluster/summary.out`). Entry size e = 10,466 B (one PE row; P(R1)/(3 × 1,604)); `shippedBatches` stayed 1 in every poll (`used.tsv`); no ERROR/Exception lines in any source log (`src-errors-tail.txt` empty).

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 16,777,216 | R1 | P (`walReaderEditsBufferUsage` plateau) | 50,362,392 = 3.0018 C ∈ [50,331,648, 50,367,648] | `R1/used.tsv`, `R1/plateau.txt`, `R1/check-cluster.out` |
| 16,777,216 | R1 | ΔH = Total(H1) − Total(H0) | 53,672,376 = 1.066 P ∈ [0.75, 1.25] P; KeyValue Δ 4,865; H1b 1.075 P (recorded) | `R1/hist-H0.json`, `R1/hist-H1.json`, `R1/hist-H1b.json` |
| 16,777,216 | R1 | reader batches (recorded) | 4 batches × 1,604 entries (1 shipped + 3 held) | `R1/reader-lines.txt` |
| 67,108,864 (default) | R2 | P / ΔH | 201,355,374 = 3.0004 C ∈ band; ΔH 211,743,616 = 1.052 P; 4 × 6,413 entries | `R2/*` |
| 134,217,728 | R3 | P / ΔH | 402,679,350 = 3.0002 C ∈ band; ΔH 422,431,648 = 1.049 P; 4 × 12,825 entries | `R3/*` |
| 67,108,864, nb.batches 3 | R4 | P / ΔH | 335,592,290 = 5.0007 C ∈ [335,544,320, 335,604,320]; ΔH 352,387,400 = 1.050 P; 6 × 6,413 entries | `R4/*` |
| 134,217,728, quota default 268,435,456 | R5 (control) | P / WARN / ΔH | 268,442,434 = quota + 6,978 ∈ [quota, quota + 12,000] (2.0001 C, not 3 C); 211 WARN `buffer usage 268442434B exceeds limit 268435456B`; ΔH 281,873,064 = 1.050 P; batches 12,825 / 12,824 (ended by the quota) / 12,825 | `R5/*`, `R5/reader-lines.txt` |
| all | — | effective value | `inited, replicationBatchSizeCapacity=<C>, …, replicationBatchQueueCapacity=<nb>` matches each arm | `<arm>/inited.txt` |
| — | — | P(R3)/P(R1) (recorded) | 7.996 | `summary.out` |
| — | — | Frozen script verdict | `VERDICT cluster: Confirmed - caps` | `summary.out` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: every row consumed K entries and reached a stable plateau (P2 == P) [observed: `run1/unit/check-unit.out`]; the
   effective C appears in each row's `inited` line [observed: `run1/unit/inited-lines.txt`]; the quota (8 GiB) and
   `nb.capacity` (25,000) never bound in U1–U6, since every batch ended at nb == ceil(C/e) [observed: `check-unit.out`].
   Cluster: each arm logged its C and nb.batches [observed: `<arm>/inited.txt`]; a plateau unchanged ≥ 60 s with
   `shippedBatches` == 1 was found in every arm [observed: `<arm>/used.tsv`]; the throttle was applied right after batch 1
   [observed: `<arm>/reader-lines.txt`, "bandwidth throttling changed, currentBandWidth=1024"]; the WAL held all 1.04 GB in
   one rolled file before enabling [observed: `R1/du.txt`, `<arm>/wals-before.txt`]. The limit was reached and passed in
   every arm. Valid.
2. **Readings.** Nothing contradicts another. The second cluster baseline was 1.6–2.3 MB below the first in every arm
   (first-baseline extras freed, as A9 expected) [observed: `<arm>/hist-H0a.json`, `hist-H0.json`]. KeyValue Δ exceeds
   the held entry count by 53 in R1 (4,865 vs 4,812) — unrelated live objects, recorded only [observed: `R1/check-cluster.out`].
   The R3 source JVM needed `kill -9` at teardown, after every reading [observed: `run1/cluster/run-cluster-run.out`].
3. **Matched row.** B2g "U1-U4 batch heap within `[C, C+e)` and scales with C; P = 2 batches → claim holds at the
   operand level", with "U5/U6 overshoot exactly one entry → expected overshoot" and "U7 plateau = one batch → quota
   operand works": every full batch in [C, C+e) at four C, k = 11/42/168/670 entries, P = 2 batches, ΔH = 1.006–1.013 P
   [observed: `run1/unit/check-unit.out`]. B3g "P and ΔH ≈ (nb.batches+2) × C across R1-R4, scaling with C → claim
   confirmed" with "R5 plateau ≈ 2 × C with WARN → positive control": P = 3.0002–3.0018 C (nb 1) and 5.0007 C (nb 3),
   ΔH = 1.049–1.066 P, R5 = quota + 6,978 B with the WARN [observed: `run1/cluster/summary.out`, `<arm>/check-cluster.out`].
4. **Excluded rows.** *Batches ≫ C + e / all entries in one batch (Refuted)*: no batch reached C + e; U4 made 4 full
   batches of 670 [observed: `check-unit.out`]. *Batch size the same for all C (Refuted)*: 11, 42, 168, 670 entries
   [observed]. *heapSize far below C*: every full batch ≥ C [observed]. *H1−H0 ≪ P*: 1.006–1.013 [observed].
   Cluster *P and ΔH the same in R1–R3 (Refuted)*: P(R3)/P(R1) = 7.996 [observed: `summary.out`]. *P ≈ (nb+1) × C*:
   3 C and 5 C, not 2 C and 4 C [observed]. *ΔH ≫ P*: ≤ 1.066 P [observed]. *P ≈ 0 or shippedBatches rising (invalid)*:
   shippedBatches 1 throughout [observed: `used.tsv`]. *P far below 3C with WARN in R3*: R3 P = 3.0002 C, no WARN
   (quota 4 GiB) [observed: `R3/warn-count.txt` = 0].
5. **Observed vs. inferred.** Inferred: (a) the three cluster batches held are batch 2 (shipper, in the throttle sleep),
   batch 3 (queue) and batch 4 (reader blocked in `put`) [inferred: 4 DEBUG `Read` lines after enable, shippedBatches 1,
   queue capacity 1, `ReplicationSourceShipper.java:154-160` throttle before `replicate`]; (b) ΔH − P (≈ 5 %) is the
   uncounted per-entry objects (`WALKeyImpl`, `WAL.Entry`, `Pair`) and the batches' preallocated lists [inferred: the
   ratio is the same 1.05 at C = 64 and 128 MiB, so it is per entry, not per JVM].
6. **Deviations and gaps.** D1 (§3): unit tier restarted before any reading. The cluster load uses PE autoFlush
   (A8, pre-freeze) instead of the filed BufferedMutator load, so the cluster entries are one row (10.5 KB), not ~2 MB;
   the per-entry overshoot claim at MB entries is covered by U5/U6 instead. Cluster heap was read only at the plateau, not
   per batch (per-batch heapSize is a unit-tier observable).
7. **Core question.** Usage follows the constraint: the batch estimate ends at the first entry that reaches C (unit,
   parts 1 and 3) and the RegionServer's held replication buffer and live heap are (nb.batches + 2) × C plus < one entry
   per batch, scaling ×8 from 16 to 128 MiB (cluster, part 3), while other operands bind only when set below it (U7,
   U8, R5; part 4). The key caps the heap read ahead per WAL group, per batch, with a one-entry overshoot (U6: a single
   8 MB entry is never capped).

**Conclusion (one line):** B2g row 1 + U5/U6 overshoot row + controls; B3g row 1 + R5 control — **confirmed** at both tiers.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | re-read `run1/unit/inited-lines.txt` (8 rows, C as configured), `run1/cluster/R3/used.tsv` (402,679,350 with shippedBatches 1 to the end), `R4/reader-lines.txt` (queue capacity 3, 6 batches of 6,413) |
| 2. Readings | yes | `hist-H0a.json` vs `hist-H0.json` in all five arms: −1.6 to −2.3 MB; teardown kill in `run-cluster-run.out` after the R3 histograms |
| 3. Matched row | yes | `run1/unit/check-unit.out` (all bands PASS, verdict line) and `run1/cluster/summary.out` (all bands True, verdict line) re-read; numbers in §4.1 copied from them |
| 4. Excluded rows | yes | `o107-lines.txt` batch lines: U4 idx 1–4 nb 670, idx 5 nb 320; R5 `reader-lines.txt` WARN 268442434B / 268435456B |
| 5. Observed vs. inferred | yes | (a) shipper code re-read (`tryThrottle` at `ReplicationSourceShipper.java:160` precedes `replicate` at :178; quota released only in `postShipEdits`); 4 `Read` lines per nb-1 arm. (b) ΔH/P 1.052/1.049/1.050/1.050 at R2–R5 and 1.066 at R1 (fixed part larger at small C) — consistent with a per-entry share |
| 6. Deviations and gaps | yes | D1 log `run1/attempt1-D1/` shows no test ran; A8 is a pre-freeze amendment |
| 7. Core question | yes | the knob moves both the operand (unit) and the held heap (cluster) in proportion, and the disallow branch is seen directly (batch ends at nb = ceil(C/e); DEBUG `Read N` lines) |

### 5.2 Run 2?

**No** — 2026-12-10. Every band is met at both tiers by the frozen scripts, the conclusion rests on observed readings
(the two inferences are backed by source and by the per-batch lines), and the result neither refutes the case nor
confirms a bypass beyond the one-entry overshoot the file predicts.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; strict = lenient).

**Claim tested (B1):** every full batch has an estimated heap size C ≤ heapSize < C + e, and the heap the RegionServer
pins for un-shipped replication edits with the shipper stalled is about (nb.batches + 2) × C (+ ≤ one entry per batch)
and scales linearly with C, as long as `replication.total.buffer.quota` and `replication.source.nb.capacity` do not bind first.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1; U5/U6 one-entry overshoot as predicted; U7/U8 controls) | caps | run 1 + self-check | 2026-12-10 |
| Cluster | **Confirmed — caps** (B3g row 1; R5 positive control) | caps | run 1 + self-check | 2026-12-10 |

**Findings beyond the verdict.** (1) The code comment at `ReplicationSourceWALReader.java:103-104` ("memory used will be
batchSizeCapacity × (nb.batches + 1)") omits the batch the shipper holds: measured (nb.batches + 2) batches (R1–R4) —
doc candidate. (2) Real heap is ≈ 1.05 × the accounted size for ~10 KB entries (uncounted `WALKeyImpl`/`WAL.Entry`/
`Pair` objects) and 1.12–1.15 × at C = 4 MiB (the per-batch preallocated `ArrayList(nb.capacity)`). (3) The cap is per
batch: a single WAL entry larger than C is shipped as a one-entry batch of any size (U6: 1.91 C). (4) With the shipped
256 MiB total quota and C = 128 MiB the quota binds at 2 C and the WARN repeats every second (211 lines in 3.5 min).

**Feedback filed:** `case-amended.md` section D (the coordinator copies it into the case file); A1–A13 and D1 in the file.
