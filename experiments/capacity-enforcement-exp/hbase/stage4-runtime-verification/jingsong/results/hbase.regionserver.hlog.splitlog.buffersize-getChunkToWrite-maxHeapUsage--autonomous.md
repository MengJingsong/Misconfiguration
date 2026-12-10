# hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous — stage-4 results  <!-- file: results/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous.md -->

> **Case:** [`hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous.md) (queue order 110)
>
> **Status:** verdict filed (2026-12-10 EST): audited and frozen 2026-12-10 04:03:43 EST (09:03:43 UTC, node 02:03 MST);
> unit run 1 09:03:44–09:06:07 UTC; cluster run 1 09:06:07–09:16:15 UTC (R1–R6, one after another); self-checked; no run 2.
> Clocks: session node EST; node `pc72` MST; HBase, surefire and script logs UTC; samples carry Unix epoch seconds.
>
> **Outcome class:** **true positive** — estimate `positive`; unit **Confirmed — caps** (peak `totalBuffered` in
> [cap, cap + e] at 1, 8, 32 MiB in the direct mechanism and in a real `WALSplitter.splitWAL`, = C exactly at 256 MiB with no
> chunk taken below the limit) and cluster **Confirmed — caps** (RegionServer WAL split after kill -9: max `Used N` = limit +
> 872…5,624 B and live buffered KeyValues = 0.9955–0.9967 × limit at 32 MiB, 128 MiB (default) and 512 MiB, slope 3.996 / 15.981
> for knob ratios 4 / 16; 2 GiB control holds all 80,004 KeyValues = C; 14/14 bands incl. validity).
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f/B2g as amended by A2 (unit) and B3f/B3g as amended by A7 (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e as
> amended by A1, A3–A6; the case file's feedback section is its section D. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous/`](../harness/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous/); raw excerpts are in [`hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous/run1/`](hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous/run1/) (below, `run1/<file>` means that
folder); the protocol is [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol);
the node is described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed in commit `463ee7d55` (stage 3 batch 11), sha256 `21b8152244345120f425dd9f9ea5662efbc19692a0ffcf6522e363b706a078a3`. Amended copy with A1–A7 (2026-12-10), **frozen sha256 `f32b112a9034fc446fd462834b272520986614d58aab0828a0bee93ca52ad4c7`** at 2026-12-10 04:03:43 EST (09:03:43 UTC), before any reading of a frozen arm ([`run1/case-amended.FROZEN.md`](hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous/run1/case-amended.FROZEN.md), [`run1/freeze.txt`](hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous/run1/freeze.txt)). Repository HEAD at the run: `cc64aacca`. |
| **Harness** | [`../harness/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous/`](../harness/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous/): `TestBoundedEntryBuffersCap.java` (unit test, A1), `run-unit.sh` (A1), `check-unit.py` (A2), `Calc.java` + `calc.out` (h and e of the PE cells, A6), `run-cluster.sh` (A3–A6), `check-cluster.py` (A7), `chain-instcheck*.sh` (pre-freeze checks), `chain-run1.sh` (run 1), `measure-lib.version`, `known-answer/` (inputs and outputs below). |
| **Tiers and values** | Unit (B2): `maxHeapUsage` 1, 8, 32 MiB and 256 MiB (control > C = 73,924,608 B), `BoundedEntryBuffers` vs plain `EntryBuffers`, writer delay 0 / 2 ms, M = 65,536 entries of e = 1,128 B; real `WALSplitter.splitWAL` on a MiniDFSCluster WAL at 1, 8, 32, 256 MiB (bounded). Cluster (B3): pseudo-distributed HBase 2.6.7 on local FS, JDK 8, RS 4 GiB (CMS), `hbase.regionserver.hlog.splitlog.buffersize` 32 MiB (R1), 128 MiB = default (R2), 512 MiB (R3), 2 GiB (R4 control), 32 MiB with 100-B values (R5), 512 MiB with `hbase.split.writer.creation.bounded=false` (R6 control); 80,000 × 10 KiB puts (R5: 800,000 × 100 B), kill -9 of the RS, restart, split. |
| **Audit bottom line** | **Ready after amendments** (A1–A7), 2026-12-10. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: heap of WAL edits buffered by one split task, as `EntryBuffers.totalBuffered` (accounted bytes) and as live KeyValues in the RS. |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b: 1/8/32/256 MiB; B3b: 32 MiB, 128 MiB (the default), 512 MiB, 2 GiB. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met after A6 | Unit tier measures the operand only (B2d says so); cluster tier reads live KeyValue instances from a full-GC histogram. A6 fixes how: the histogram's KeyValue line counts the 32-B shells, so the count × `KeyValue.heapSize()` is the reading. Not counted overhead (WALKeyImpl, Entry) is named (A3 5b) and recorded in R5. |
| A. Core question | usage driven to the limit and past it | Partly → Met after A4 | Unit: C = 70.5 MiB > 32 MiB. Cluster: C ≈ 789 MiB > 512 MiB; but the as-filed `sequentialWrite` fills regions one by one, so a take drains ≈ all of the buffer and live heap would not sit at the limit (A4: `randomWrite`). |
| B. Logic | each step says what it establishes | Met | B2e/B3e steps, B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met after A2/A7 | B2f/B3f ranges; "≈" values and plain-mode columns made exact bands or "recorded only". |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g cover above-limit, flat, well-below-limit, limit never reached, invalid run. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Ceiling: U1/U3/C1/C2 across caps; disallow: reader `Used N … waiting` events (EntryBuffers:83) and, for the target line, U2 (0 chunks taken below the limit at 256 MiB) and C3 (R4: no block, all of C held). |
| B. Logic | alternative explanations and their controls | Met | 256 MiB / R4 (limit not binding), plain mode / R6 (target line off), output counts / `Processed` line (skipped entries), single WAL and no HFiles (pre-kill flush). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met after A1/A5 | Build step used `install` (forbidden here) and a log4j2 file that does not exist in `hbase-server`; `stop-hbase.sh`/`start-hbase.sh` need ssh to localhost. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after A6/A7 | Window definition, sampler, Used-line selection, validity ("skipped=0" impossible: region-open markers are always skipped, A7). |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly → Met after A3 | HDFS is not set up for HBase on these nodes; local FS used (A3). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | e = 1,128 B (unit), 10,392 B / 248 B (cluster, `calc.out`); WAL ≈ 830 MB < 973 MiB roll; memstore ≈ 0.8 GB < 1.6 GiB; disk ≈ 2 GB per run on `/mydata`. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `BoundedEntryBuffers.java:37-42`, `EntryBuffers.java:67-125,162-170`, `OutputSink.java:222-250`, `WALSplitter.java:161-163,259-275,365-372,412-425`, `BoundedRecoveredEditsOutputSink.java:58-123`, `KeyValueCodecWithTags.java:75-78`, `KeyValueUtil.java:645-664`, `AbstractRecoveredEditsOutputSink.java:206-214` (read in `~/hbase-2.6.7`). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Unit build/run without `mvn install`, enforcer skipped, exact `Used N` capture by an in-test appender, maxTB = max(sampler, logged N), warm-up arms | A1, 2026-12-10 | needed to run as written; shared `~/.m2` must not be overwritten |
| 2 | Freeze exact unit bands; plain-mode columns recorded only | A2 | "≈" is not a band; the plain columns are contrasts the conclusions table already says do not refute B1 |
| 3 | Local FS instead of HDFS | A3 | HDFS for HBase not available on the node; the split code path is the same |
| 4 | `randomWrite 4 × 20,000` instead of `sequentialWrite 1` (R5 `randomWrite 8 × 100,000`) | A4 | `getChunkToWrite` hands out the largest region buffer; a sequential WAL would drain to ≈ 0 on every take (source reason) |
| 5 | Daemons via `hbase-daemon.sh`; wait for the dead RS's wrapper before restart | A5 | no ssh to localhost; wrapper cleanup race seen in a pre-freeze check |
| 6 | Sampler definition: full-GC histogram every 0.2 s, KeyValue count × h, window by log lines | A6 | the histogram's KeyValue bytes are shells only; R4 needs samples in `close()` |
| 7 | Validity N − skipped ∈ [rows, rows + 100], skipped ≤ 100; bands C1–C3 | A7 | region-open markers are always skipped |
| 8 | Stage 3: state per-entry e and C exactly and the order of WAL entries per region | left for stage 3 | design quality |

**Agreement criteria:** not filled (no run 2).

### 1.2 Pre-freeze checks and analysis scripts at freeze

Pre-freeze runs (readings not used for any verdict): unit `instcheck` with M = 8,192 (all arms ran; e = 1,128 printed); cluster
I1 (8 MiB, 8,000 × 10 KiB, binding), I2 (2 GiB, 8,000, non-binding: only 1 in-window sample at 1 s → A6 sampling 0.2 s), I3
(2 GiB, 40,000, after the wrapper fix of A5). The first end-to-end check of `check-cluster.py` on real I1 output found that the
sampler's `head -8` had cut the histogram's `Total` line (exception classes matched the filter): fixed in `run-cluster.sh`
before the freeze and I1 re-run.

| File | sha256 at freeze | Known-answer inputs → expected = actual |
|---|---|---|
| `check-unit.py` | `96c5434425c9f4a5da049224a89330da76ff08942747bb8521f27b54621daff9` | `unit-pass` → row 1; `unit-over` → row 2; `unit-low` → row 3; `unit-gate` → row 5; `unit-missing` → Not confirmed (U0); `unit-malformed` → Not confirmed (U0); real `unit-instcheck-real-M8192` (C < 32 MiB) → row 3 (expected: the 32 MiB arm cannot reach its limit) — all as expected (`known-answer/ka-unit-results.txt`) |
| `check-cluster.py` | `406c344fe5b3c94285695aae07fbe8a03d11b185d81506fa2d0add60b1d93179` | synthetic `pass` → row 1; `over` → row 2; `flat` → row 3; `low` → row 4; `r4used` → row 5; `invalid` (skipped 500) → row 8; `twowals` → row 8; `nohist` (attach failure, all samples NA) → Not confirmed; real I1 (`--one R1` at 8 MiB): V, C1 (8,397,016 ∈ [8,388,608, 8,404,992]), C2 (812 × 10,344 = 8,399,328) PASS, checked by hand against `hist.txt` and `split-lines.txt`; real I3 (`--one R4` at 40,000 rows): V, C3 (40,004 × 10,344 = 413,801,376 ∈ [393,072,000, 417,954,304]) PASS (`known-answer/ka-cluster-results.txt`) |
| `run-unit.sh` / `run-cluster.sh` / `chain-run1.sh` | `022b4a86…`, `77c718e5…`, `ee22c9b4…` | instcheck runs above |
| `TestBoundedEntryBuffersCap.java` | `8ff13711dd08f9eb66faf93ea92c1cc945f9421e8cba47257531439b111f3990` | unit instcheck |
| measure-lib | `jvm.py` `7905186297cf…` (`measure-lib.version`) | used for `wait-exit`, `leftovers` |

## 2. Environment

| Field | Run 1 | Run 2 |
|---|---|---|
| Date | 2026-12-10 (UTC 09:03–09:16) | not done |
| Node (CloudLab name and type) | `pc72` (`node2` of `jason92-326665`), 40 cores, 125 GiB RAM; node lock held by the coordinator (`jingsong-hbase-s4 o110 …`, checked before the first command) | |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`); surefire fork: Parallel GC, max heap 2,051,014,656 B (`-Xmx2200m` from `hbase-surefire.argLine`); RS: CMS, `-Xms4g -Xmx4g` (`run1/cluster/R*/rs-maxheap.txt`, `rs-vmflags.txt`) | |
| Build tool | Apache Maven 3.6.3 (online, `-Dhadoop.profile=3.0`, `-Denforcer.skip=true`) | |
| Local source copy | `systems/hbase/source/` (rel/2.6.7) via `copy-source.sh pc72:<run>/src` at repository `cc64aacca`; distribution copied from `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-08) | |
| Case-file commit / harness | `463ee7d55` (as filed) + A1–A7 (frozen sha256 `f32b112a…`); harness as in §1 | |
| Storage for node data | `/mydata` (local disk); HBase rootdir `file://<run>/data/hbase`, tmp and ZooKeeper under the run folder (deleted after each run) | |
| Full logs (path, outside the repo) | `pc72:/mydata/jingsong-s4-hbase/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage-run1/` (12 MB after trimming: `unit-run/`, `cluster-run1/R1…R6/` with all daemon logs and GC logs, `unit-instcheck/`, `cluster-instcheck/`, `conf/`, `harness/`) | |

## 3. Runbook defects

None during run 1. The defects found by the audit and the pre-freeze checks were fixed before the freeze (A1, A3–A6; §1.2).

## 4. Run 1

**Scope:** unit tier (all arms of B2 as amended) and cluster tier R1–R6. **Command log:** `run1/chain-run1.out`,
`run1/unit/run-unit.log`, `run1/cluster/R*/run.log`; analysis outputs `run1/unit/check-unit.out`, `run1/cluster/check-cluster.out`.

### 4.1 Readings

**Unit tier** (M = 65,536 entries, e = 1,128 B, C = 73,924,608 B; surefire `Tests run: 2, Failures: 0, Errors: 0`, 124.8 s)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U1 bounded mechanism 1 MiB, 0 / 2 ms | maxTB 1,049,040 = cap + 464 (both); chunksBeforeEnd 408 / 457; 282 / 161 reader blocks — PASS | `run1/unit/readings.txt`, `check-unit.out` |
| U1 bounded mechanism 8 MiB, 0 / 2 ms | maxTB 8,388,936 = cap + 328; chunksBeforeEnd 47 / 54 — PASS | same |
| U1 bounded mechanism 32 MiB, 0 / 2 ms | maxTB 33,554,616 = cap + 184; chunksBeforeEnd 9 / 12 — PASS | same |
| U2 bounded mechanism 256 MiB, 0 / 2 ms | maxTB 73,924,608 = C exactly; chunksBeforeEnd 0; 0 blocks — PASS | same |
| U3 realSplit 1 / 8 / 32 MiB | maxTB 1,049,040 / 8,388,936 / 33,554,616; output counts 65,536 each; 288 / 35 / 7 blocks — PASS | same |
| U4 realSplit 256 MiB | maxTB 73,924,608 = C; 0 blocks; output 65,536 — PASS | same |
| U0 validity | e = 1,128 in every arm, C = M·e, realSplit corrupt=false finished=true `BoundedEntryBuffers` — PASS | same |
| plain `EntryBuffers`, 0 ms (recorded) | maxTB 86,856 / 42,864 / 37,224 / 148,896 B at 1 / 8 / 32 / 256 MiB (≤ 0.083 × cap) | same |
| plain `EntryBuffers`, 2 ms (recorded) | maxTB 1,049,040 / 8,388,936 / 19,814,448 / 18,474,384 B (1.00, 1.00, 0.59 × cap; 256 MiB: 0.069) | same |

**Cluster tier** (80,000 × 10,240-B puts, h = 10,344 B, e = 10,392 B; WAL 828,322,252 B; R5: 800,000 × 100 B, h = 200 B, WAL 171,871,212 B)

| Capacity value | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| all | R1–R6 | validity V | `Processed 80011 edits across 9 Regions … skipped=9` (R5: 800,011), corrupted=false, cancelled=false; 1 non-meta WAL; 0 HFiles; no roll — PASS ×6 | `run1/cluster/R*/split-lines.txt`, `wals-prekill.txt`, `hfiles-prekill.txt`, `check-cluster.out` |
| 32 MiB | R1 | max `Used N` | 33,556,048 (cap + 1,616), 55 block lines — PASS | `R1/split-lines.txt` |
| 32 MiB | R1 | H (peak in-window KeyValues × h) | 3,233 × 10,344 = 33,442,152 (0.9967 × cap), 40 in-window samples, all 3,233 — PASS | `R1/hist.txt` |
| 128 MiB (default) | R2 | max `Used N` | 134,223,352 (cap + 5,624), 13 lines — PASS | `R2/split-lines.txt` |
| 128 MiB | R2 | H | 12,920 × 10,344 = 133,644,480 (0.9957 × cap), 12 samples — PASS | `R2/hist.txt` |
| 512 MiB | R3 | max `Used N` | 536,871,784 (cap + 872), 2 lines — PASS | `R3/split-lines.txt` |
| 512 MiB | R3 | H | 51,666 × 10,344 = 534,433,104 (0.9955 × cap), 6 samples — PASS | `R3/hist.txt` |
| 2 GiB | R4 control | `Used` lines; H | 0 lines; 80,004 × 10,344 = 827,561,376 (C_kv = 827,520,000 + 4 non-split KeyValues), 5 samples — PASS | `R4/split-lines.txt`, `R4/hist.txt` |
| 32 MiB, 100-B values | R5 | max `Used N` | 33,554,680 (cap + 248), 10 lines — PASS | `R5/split-lines.txt` |
| 32 MiB, 100-B values | R5 (recorded) | H; live Total | peak 102,601 KeyValues (H = 20,520,200 = 0.61 × cap; ≈ 25.4 MB accounted); peak in-window Total 81,112,272 vs 26,285,504 before the window: live delta 54,826,768 B = 1.63 × cap = 2.16 × the accounted bytes of the buffered entries | `R5/hist.txt` |
| 512 MiB, plain | R6 (recorded) | H; `Used` lines | peak 5 KeyValues in window (≈ 52 KB), 0 lines: the writers drain as fast as the reader appends | `R6/hist.txt`, `R6/split-lines.txt` |
| — | slope (recorded) | H(R2)/H(R1), H(R3)/H(R1) | 3.996, 15.981 (knob ratios 4, 16) | `check-cluster.out` |
| — | split time (recorded) | `Processed … in N ms` | R1 23,553; R2 7,691; R3 4,614; R4 4,452; R5 9,037; R6 2,430 | `R*/split-lines.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: every arm ran once with e uniform and C = M·e; realSplit wrote all 65,536 edits each time
   [observed: `run1/unit/readings.txt`]. Cluster: every run split exactly one 828,322,252-B user WAL (R5: 171,871,212 B) with
   80,011 edits of which 9 region-event markers were skipped (80,002 = 80,000 puts + 2 namespace edits), no HFile and no roll
   before the kill, so every put went through the split buffers [observed: `R*/split-lines.txt`, `wals-prekill.txt`,
   `hfiles-prekill.txt`]. Bounded mode was on in R1–R5 and off in R6 [observed: `R*/hbase-site.split.xml`]; the knob value
   was in the file the restarted RS read [observed: same]. The limit was reached in R1–R3 and R5 (block lines) and not in
   R4 [observed]. Valid.
2. **Readings.** Nothing contradicts. R1's 40 in-window samples all read 3,233 KeyValues: with 8 interleaved regions the
   reader refills the ≈ 1/8 a writer releases faster than the next chunk is written, so every sample sees the full level
   [inferred: from the constant count and the 55 block lines]. R5's sampled level was lower (0.61 × cap) — recorded only.
3. **Matched rows.** B2g row 1 ("Bounded: maxTB ∈ [cap, cap+e] for 1, 8 and 32 MiB, and = C for 256 MiB → claim
   confirmed at the operand"): U1, U3 for every cap and delay; U2, U4 = C exactly. B3g row 1 ("R1–R3 peaks ≈ limit (slope
   ≈ 1), R4 ≈ C → the RS split heap follows the key"): C1, C2 for R1–R3 (0.9955–0.9967 × limit, slope 3.996 and 15.981),
   C3 for R4 (all 80,000 cells held).
4. **Excluded rows.** B2g row 2 (maxTB > cap + e): maximum excess 464 B < e. Row 3 (≪ cap): every bounded maxTB ≥ cap.
   Row 4 (flat): 1 → 8 → 32 MiB scale 1 : 8 : 32. Row 5 (256 MiB chunksBeforeEnd > 0): 0. Row 6 (plain 0 ms ≈ cap): plain
   0 ms ≤ 0.083 × cap, so the contrast holds. Row 7 (realSplit disagrees): identical maxTB. B3g row 2 (above limit):
   max excess 5,624 B and H ≤ limit. Row 3 (flat): ratios 3.996/15.981. Row 4 (well below limit): H ≥ 0.9955 × limit.
   Row 5 (R4 Used lines or ≪ C): 0 lines, H = C. Row 6 (R5 ≫ 3 × limit): live delta 1.63 × limit. Row 7 (R6 ≈ 512 MiB):
   R6 ≈ 52 KB. Row 8 (invalid): V held everywhere.
5. **Observed vs. inferred.** Inferred: (a) that live KeyValue count × `KeyValue.heapSize()` is the heap of buffered
   cells — each WAL-decoded KeyValue owns its array (`KeyValueUtil.java:659-662`) and outside the window the count is 0–96 before the split (95/96 while the meta WAL and `hbase:meta` open; R1 also 581 in the sample that straddled the user-WAL `Splitting` line, excluded by the conservative window rule) and 2–5 after it;
   (b) that the R1–R3 samples are the split task's buffers — the restarted RS hosts no user region until the split ends and
   the count falls to 2–5 right after `Processed` [observed: `R*/hist.txt`].
6. **Deviations and gaps.** Local FS instead of HDFS (A3); `randomWrite` instead of `sequentialWrite` (A4); sampling 0.2 s
   (A6); all before the freeze. Not observed: the per-entry overhead in R1–R4 (recorded only in R5); HDFS output-stream
   memory of the writers.
7. **Core question.** Yes: in bounded mode the key sets the buffered heap of a WAL-split task — the reader blocks once the
   accounted heap passes the limit (EntryBuffers:83; block lines in every binding arm) and the target check keeps writers idle
   below it (BoundedEntryBuffers:38; U2: no chunk taken below 256 MiB; R6 vs R3), so the operand and the live KeyValue heap
   sit at the limit (≤ one entry above) and scale 1 : 4 : 16 with it, while a limit above the data holds all of it (parts 1, 3, 4).

**Conclusion (one line):** unit B2g row 1 — confirmed; cluster B3g row 1 — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `R1…R6/split-lines.txt` (one `Processed 80011 … skipped=9` / `800011` line per user WAL, `corrupted=false, cancelled=false`), `wals-prekill.txt` (one non-meta WAL each), `hfiles-prekill.txt` (empty), `hbase-site.split.xml` (bounded true/false and the buffersize line). |
| 2. Readings | yes | `R1/hist.txt`: in-window samples all show `3233` KeyValues; `R5/hist.txt` peak 102,601 and Total 81,112,272. |
| 3. Matched row | yes | `run1/unit/check-unit.out` (17 PASS, verdict row 1) and `run1/unit/readings.txt` lines re-read; `run1/cluster/check-cluster.out` (14 PASS, verdict row 1); max `Used` lines re-grepped in `R1–R3, R5/split-lines.txt`. |
| 4. Excluded rows | yes | Each excluded row checked against the same files (plain arms in `readings.txt`, R4/R6 lines). |
| 5. Observed vs. inferred | yes | (a) `KeyValueUtil.java:659-662` re-read; out-of-window counts 0–96 before and 2–5 after the window in `R1–R4/hist.txt` (R1: one 581 at the window edge); (b) `R*/hist.txt` falls to 2–5 after `processedPost=1`. |
| 6. Deviations and gaps | yes | All amendments dated before the freeze (`run1/freeze.txt` 09:03:43 UTC; first run-1 line 09:03:44 UTC in `run1/chain-run1.out`). |
| 7. Core question | yes | Ceiling follows the knob (U1/U3, C1/C2, slopes) and the disallow branches fired (block lines, U2, R4 vs R6). |

### 5.2 Run 2?

**No** — 2026-12-10. Every band rests on exact readings (log-printed longs, in-test exact longs, histogram instance counts),
no part of §5.1 is inferred beyond the two source-backed points, and the result confirms the case.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; both tiers Confirmed).

**Claim tested (B1):** in bounded split mode, the heap held by one WAL-split task follows
`hbase.regionserver.hlog.splitlog.buffersize`: peak accounted `totalBuffered` in [limit, limit + one entry] when the WAL holds
more than the limit, = the WAL's edit heap C when it holds less; on a real RegionServer the live heap of buffered cells rises
≈ 1:1 with min(limit, C).

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** (B2g row 1) | caps | run 1 + self-check | 2026-12-10 |
| Cluster | **Confirmed** (B3g row 1) | caps | run 1 + self-check | 2026-12-10 |

**Findings beyond the verdict (recorded, not banded).**
- The key bounds only the *accounted* edit heap (`WALEdit.heapSize()` + 16 B per entry). For 100-B cells (R5) the live heap of
  the split was 2.16 × the accounted bytes (1.63 × the 32 MiB limit): the per-entry `WALKeyImpl`/`Entry` shells are not counted
  (A3 5b of the case, within its predicted 1.5–3 ×).
- In the default (unbounded) mode the key is only an upper bound: with fast writers the buffer stays ≪ the key (unit plain 0 ms
  ≤ 0.083 ×; cluster R6 ≈ 52 KB at 512 MiB), but with slow writers it fills to it (unit plain 2 ms: 1.00 × at 1 and 8 MiB).
- A small limit in bounded mode makes the split slower (one recovered-edits file per chunk): R1 (32 MiB) 23.6 s vs R4 4.5 s for
  the same 828 MB WAL on local disk.
- Operational: after `kill -9` of a RegionServer started by `hbase-daemon.sh`, the old wrapper's `cleanAfterRun` (pid-file
  removal plus `hbase zkcli delete` of the dead znode) can run after a quick restart and delete the **new** RS's pid file (seen
  in pre-freeze check I3), so `hbase-daemon.sh stop regionserver` would no longer find it.

**Feedback filed:** the case file's section D (in `case-amended.md`, for the coordinator to file), amendments A1–A7.
