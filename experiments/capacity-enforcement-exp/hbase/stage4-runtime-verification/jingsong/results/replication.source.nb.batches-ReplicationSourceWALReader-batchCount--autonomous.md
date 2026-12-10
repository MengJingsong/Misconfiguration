# replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous — stage-4 results  <!-- file: results/replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous.md -->

> **Case:** [`replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous.md)
>
> **Status:** verdict filed (2026-12-10 EST): audited and frozen 2026-12-10 03:39:17 EST (08:39:17 UTC, node 01:39 MST);
> unit run 1 08:39:18–08:40:20 UTC; cluster run 1 08:40:20–09:06:27 UTC (node clock 01:39–02:06 MST; HBase logs,
> surefire and epochs in UTC); self-checked; no run 2.
>
> **Outcome class:** **true positive** — estimate `positive`; unit **Confirmed — caps** (queue = N and accounted
> bytes exactly (N+1)·k·s for N = 1, 2, 4, 8, 16, +1 batch when a batch is held, reader blocked in
> `LinkedBlockingQueue.put`, live `WAL$Entry` exactly (N+1)·54; 31/31 bands) and cluster **Confirmed — caps** (RS gauge
> exactly (N+2)·256·s = 48.17 / 80.28 / 128.44 MiB at N = 1 / 3 / 6 and 192.10 MiB at the shipped defaults, live heap
> +47.9 / +80.4 / +129.3 / +192.9 MiB with Δ live `WAL$Entry` = (N+2)·k, reader blocked in `put`, quota control
> 40.01 MiB, all released by the drain; 35/35 bands)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f/B2g as amended by A2/A3 (unit) and B3f/B3g as amended by A5/A6 (cluster); "§9b–§9e" means B2a–B2e or
> B3a–B3e as amended by A1, A4; the case file's feedback section is its section D. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case
file is in `hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous/`](../harness/replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous/);
raw excerpts are in
[`replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous/run1/`](replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous/run1/)
(below, `run1/<file>` means that folder); the protocol is
[`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol);
the node is described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed in commit `463ee7d55` (stage 3 batch 11), sha256 `b5b3c08c592cf3b40971c15af518c80da3193fb4f55cf5880d513adeee62a2fd`. Amended copy with A1–A7 (2026-12-10), **frozen sha256 `59bfc930b290d8e132e2a69a6979afd72168d0bffebc074e45d1b0d21d86e6f2`** at 2026-12-10 03:39:17 EST (08:39:17 UTC, node 01:39 MST), before any run-1 reading ([`run1/case-amended.FROZEN.md`](replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous/run1/case-amended.FROZEN.md), [`run1/freeze.txt`](replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous/run1/freeze.txt)). Before the freeze only the test-compile and the instrument checks ran: unit `instcheck` (warm-up, N1, N2hold, quota), cluster `instcheck` attempt 1 (stopped: the attach gauge read NA, see A5) and cluster `instcheck` (I1 = N 2, I2 = quota 40 MiB, 1,600 rows each) — `run1/instcheck/`. |
| **Harness** | [`../harness/replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous/`](../harness/replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous/): `TestNbBatchesBound.java` (unit test, A1–A2), `run-unit.sh`, `check-unit.py` (A3 bands and verdict), `run-cluster.sh` (A4–A5), `gauge-poll.py` (RS `/jmx` gauge reader, A5), `check-cluster.py` (A5/A6 bands and verdict), `chain.sh` (unit then cluster), `known-answer/` (inputs, generators), `known-answer-results.txt`, `measure-lib.version`. Run 1 used these files unchanged (sha256 in A7 of the frozen file and `run1/freeze.txt`). Commit: filed by the coordinator. |
| **Tiers and values** | Unit (B2): `ReplicationSourceWALReader` on a MiniDFS FSHLog WAL of 3,000 one-cell entries (1,024-B values), C = 64 KiB, quota 1 GiB; N = 1, 2, 4, 8, 16; N = 4 with one batch held (stuck shipper); quota control N = 16, quota 3C; N = 0. Cluster (B3): two standalone HBase 2.6.7 JVMs on pc82 (A source 3 GiB G1, B sink 2 GiB G1), table absent on B (shipper stuck on `TableNotFoundException`), 6,400 × 64 KiB PE rows written with the peer disabled (420 MB WAL, one file); peer CONFIG N = 1, 3, 6 with C = 16 MiB at quota 1 GiB; control N = 6 at quota 40 MiB; shipped defaults (N = 1, C = 64 MiB, quota 256 MiB). |
| **Audit bottom line** | **Ready after amendments** (A1–A7), 2026-12-10. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: RS heap held by a replication source's read-but-unshipped WAL entries; the count (queue slots) has a derivable byte size (B per batch). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b: 1 (default), 2, 4, 8, 16; B3b: 1 (default), 3, 6 plus the full defaults run. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met after A2/A5 | Unit filed only `Runtime` post-GC "direction only" (TLAB noise, lessons o16/o26); A2 adds live `WAL$Entry` instances by class histogram. Cluster filed `jcmd` Total and `KeyValue` rows; A5 uses measure-lib `live-heap` (Total + `WAL$Entry`, the reader-only class). |
| A. Core question | usage driven to the limit and past it | Met | Unit 3,000 entries vs ≤ 18 · 54 held; cluster 420 MB WAL vs ≤ 192 MiB held. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met after A3/A5 | Filed (N+1)·k·s / (N+2)·B relations with approximate s; A3/A5 compute s exactly from source (1,227 B; 65,746 + 8 per optional key long) so every band is an equality. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met after A3/A6 | Filed rows lacked Invalid/Not-confirmed mapping and the Effect field; added. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met after A2/A5 | Filed B3d made the reader's blocked `put` optional (jstack "optionally"); A2/A5 band it (unit: reader stack; cluster: jstack) and band the quota WARN for the control. |
| B. Logic | alternative explanations and their controls | Met | Quota control, held-batch row, drain control, flush before baseline, fresh A per run, per-peer CONFIG read back from the init line; A4 adds no minor compaction between baseline and plateau. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate row, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met after A1/A4 | Filed unit runbook needed `mvn install -am` and a JUnit assertion per method (order of methods undefined, no warm-up); filed cluster runbook built from source and edited `hbase-env.sh`. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after A4/A5 | Plateau rule (30 equal 1 s samples), drain rule, gauge read path and run order made exact. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met after A1/A4 | pc82 base build and distribution (environment.md §3–4); per-case source copy; measure-lib. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | ≈ 4 GB disk at peak (A 1.1 GB, B 2.8 GB); A 3 GiB heap holds ≤ 200 MiB backlog; ≈ 5 min per cluster run. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ReplicationSourceWALReader.java:105,110,149-151,175-193,211-228,238-264`, `WALEntryBatch.java:64-67,179-183`, `ReplicationSourceManager.java:224-225,965-1032`, `ReplicationSourceShipper.java:147-220`, `HBaseInterClusterReplicationEndpoint.java:506-590`, `WALKeyImpl.java:609-633`, `WALEdit.java:288-294`, `KeyValue.java:78-81,2235-2247`, `KeyValueUtil.java:645-664`, `AbstractFSWAL.java:493-495`, `HMasterCommandLine.java:195-231` checked in `~/hbase-2.6.7` (rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| A1 | B2a/B2e: no `mvn install`; one `@Test` with a fixed arm order and a discarded warm-up arm; `stubOnly` mocks; fresh WAL per arm; readings file; verdict by frozen script | applied 2026-12-10 (before freeze) | shared `~/.m2`; lessons o2, o7; filed per-method assertions had no defined order |
| A2 | B2d: reader-stack disallow evidence; live `WAL$Entry` by measure-lib `live-heap` replaces `Runtime` post-GC | applied | lessons o16/o26 (TLAB); direct disallow evidence |
| A3 | B2f/B2g: exact s = 1,227, k = 54, B = 66,258 from source; per-arm equalities; quota arm m = 161; verdict table with Effect | applied | source arithmetic |
| A4 | B3a/B3e: distribution copy (no build), env-var JVM settings, `hbase-daemon.sh`, compaction threshold 100 on A, DEBUG reader/shipper lines, scripted run order, drain rule | applied | runbook exactness; environment.md §3–4 |
| A5 | B3d/B3f: gauge from RS `/jmx` (attach cannot read a dotted attribute), plateau rule, measure-lib `live-heap` + `WAL$Entry`, jstack/quota-WARN disallow bands, exact s set and k, m; drain heap and `KeyValue` counts recorded only | applied | first instcheck attempt (gauge NA); lessons o26–o30; source |
| A6 | B3g: verdict table with Effect as executed | applied | missing rows |
| A7 | freeze the harness and analysis scripts with the file (sha256) | applied | analysis-script freeze rule |
| R1 | Stage 3: the per-batch `ArrayList(nb.capacity)` pre-size (≈ 100 KB at the default 25,000) is outside the accounting; with small edits it dominates real heap per batch (unit tier: ≈ 194 KB live per 66 KB accounted batch) | left for stage 3 | a byte source the B2f "secondary" did not count |
| R2 | Stage 3: puts written through the 2.x client (PE) carry nonceGroup and nonce in each WALKey, +16 B per entry in the accounting (s = 65,762, not 65,746) | left for stage 3 | per-entry size arithmetic |

### 1.2 Analysis scripts at freeze

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `check-unit.py` | `855f6880e722db578455ed2ff81e750998eb9e9ec65e7042c9ce267d91d1101d` | `known-answer/unit-pass.txt` → Confirmed / same (31/31); `unit-fail-used.txt` (N8 one batch over) → Not confirmed / same; `unit-flat.txt` (used equal for every N) → Refuted / same; `unit-heapflat.txt` (live entries flat) → Refuted / same; `unit-notreached.txt` (N16 queue 10) → Not confirmed (limit not reached) / same; `unit-na.txt` (N4 heap reading `NA rc=1`) → Not confirmed (band MISS) / same; `unit-malformed.txt` (garbage NBB/HEAP lines) → ignored, Confirmed / same; `unit-missing.txt` (no END) → Invalid / same; real pre-freeze `unit-instcheck-real.txt` → Confirmed 14/14 / same |
| `check-cluster.py` | `71a180b4279954815cc74c09377ef167b96b408d6fd38b2d62c4a880fa5c2e8a` | `known-answer/cl-pass` → Confirmed / same (35/35); `cl-fail-gauge` (P1N3 one entry short) → Not confirmed / same; `cl-bypass` (P1N6 300 MiB) → Refuted / same; `cl-flat` → Refuted / same; `cl-heapflat` → Refuted (real memory) / same; `cl-ctrl-nocap` (control at 128 MiB) → Not confirmed / same; `cl-noplateau` → Not confirmed / same; `cl-na` (plateau histogram unreadable) → Not confirmed (MISS) / same; `cl-nplus1` ((N+1)·B row) → Confirmed (B3g row 2) / same; `cl-malformed` → ignored, Confirmed / same; `cl-missing` (P3DEF without END) → Invalid / same; real pre-freeze `cl-instcheck-real/` (I1, I2) → Confirmed 14/14 / same |
| `gauge-poll.py` | `c6d2ea77074a4496c0537a9c2818d2c37f5ceef902fcca65c6a11e7946724487` | used by the real cluster instcheck: base 0, plateau 67,340,288 (I1) and 41,956,156 (I2), 0 after the drain, matching the RS's own init/WARN log lines |
| `known-answer/gen-unit.py`, `gen-cluster.py` | `c4c705bb…6d8`, `e4aae662…c6c9` | generators of the synthetic inputs (full hashes in `run1/freeze.txt`) |

The end-to-end check found one instrument defect before the freeze: measure-lib's attach `poll`/`jmx` read every
sample of `source.walReaderEditsBufferUsage` as NA ("AttributeNotFoundException: source not found",
`run1/instcheck/attempt1-I1.poll.err`), because the helper treats the `.` in the attribute name as a composite path.
That attempt was stopped and the gauge is read from the RS `/jmx` servlet (A5). The instcheck also fixed which of the
source-derived per-entry sizes PE produces (s = 65,762: nonceGroup and nonce present); the frozen band accepts all four
source variants, which give the same k and m.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-10 (EST session; node MST; logs UTC) |
| Node (CloudLab name and type) | `pc82` (`node1` of `jason92-326665`), 40 cores, 125 GiB RAM, under the node lock `jingsong-hbase-s4 o105` |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for build, test and daemons |
| Build tool | Apache Maven 3.6.3 (unit tier only; `-Dhadoop.profile=3.0`, online) |
| Local source copy | `copy-source.sh` of `systems/hbase/source/` (rel/2.6.7) at repository HEAD `567fca543` (session start; `3636f2d5f` at filing) → `pc82:$R/src`; cluster tier: copy of the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` → `$R/hbase` |
| Case-file commit / harness commit | `463ee7d55` / filed by the coordinator |
| Storage for node data | `/mydata` local disk (`$R` = `/mydata/jingsong-s4-hbase/replication.source.nb.batches-ReplicationSourceWALReader-batchCount-run1`) |
| Full logs (path, outside the repo) | `pc82:$R/` (logs/, unit/, cluster/{run,instcheck,instcheck-attempt1-gaugeNA}/ incl. per-run A logs, GC logs, jstacks, heap JSON, B log gzipped; 7.3 MB after trimming) |

measure-lib: `jvm.py` `7905186297cf…ab287`, `JmxAttach.java` `1a1f993cd366…978ee`, `systems.json` `1c1b295a6963…af6f5`
(`harness/measure-lib.version`).

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| — | — | — | None in run 1. The pre-freeze defects (filed build commands, gauge unreadable by attach) were fixed in A1/A4/A5 before the freeze. | — | — | — |

## 4. Run 1

**Scope:** both tiers, all values of the frozen design. **Command log:** `run1/unit/run-unit-run.out`,
`run1/cluster/run-cluster-run.out`, `run1/cluster/chain.out`.

### 4.1 Readings

**Unit tier** (`run1/unit/nbb-readings.txt`, `run1/unit/check-unit.out`; surefire: Tests run 1, Failures 0, Errors 0,
`run1/unit/org.apache.hadoop.hbase.replication.regionserver.TestNbBatchesBound.txt`). s = 1,227, k = 54 in every arm;
every queued batch 54 entries / 66,258 B.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| N1: queue 1; used 132,516 = 2·54·1,227; reader in `put`; live `WAL$Entry` 108 | all = prediction | `nbb-readings.txt`, `check-unit.out` |
| N2: queue 2; used 198,774 (3 batches); in `put`; 162 | = | same |
| N4: queue 4; used 331,290 (5); in `put`; 270 | = | same |
| N8: queue 8; used 596,322 (9); in `put`; 486 | = | same |
| N16: queue 16; used 1,126,386 (17); in `put`; 918 | = | same |
| N4hold (one batch of 54 held by the test): queue 4; used 397,548 (6); in `put`; 324 | = | same |
| quota (N 16, quota 196,608): queue 3; used 197,547 = 161·1,227; reader `TIMED_WAITING`, not in `put`; 161 | = | same |
| N = 0: `java.lang.IllegalArgumentException` at construction | = | `ZERO` line |
| Recorded only: live Total Δ (plateau − pre) 433,872 / 626,424 / 1,037,424 / 1,805,376 / 3,302,328 B for N 1 / 2 / 4 / 8 / 16; 1,196,288 (N4hold); 629,496 (quota) | ≈ 194 KB per held batch vs 66,258 accounted | `check-unit.out` RECORD lines |
| Verdict script | **Confirmed — caps (31/31 bands)** | `check-unit.out` |

**Cluster tier** (`run1/cluster/*.readings.txt`, `run1/cluster/check-cluster.out`). Every run: init line with the
expected capacity and batch size, B's `exists 'TestTable'` false before the run, 6,400 PE rows, `WALs/` 420,252,616–617 B
(RS WAL blocksize 1 GB, rollsize 512 MB in the A log, so the backlog is not rolled), gauge 0 at baseline, plateau
reached 48–50 s after `enable_peer` (30 s of it the stability window), 7–8 `TableNotFoundException` retry WARNs
before the drain, DEBUG "Read k WAL entries" lines at the plateau = N+2 batches of 256 (3 of 1,021 at the defaults;
256 + 256 + 126 in the control), drain to 0 in 36–51 s, 6,400 rows on B after the drain.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| N 1, C 16 MiB, quota 1 GiB | P1N1 | gauge plateau | 50,505,216 = 3·256·65,762 (48.17 MiB) | `P1N1.readings.txt`, `P1N1.poll.tsv` |
| | | Δ live heap / Δ live `WAL$Entry` | +50,219,392 B (0.994 G) / 768 | `P1N1.readings.txt` |
| | | reader thread | `WAITING` in `LinkedBlockingQueue.put` ← `ReplicationSourceWALReader.run(…:183)` | `P1N1.jstack-reader.txt` |
| | | drain | gauge 0, Δ `WAL$Entry` 0 (Δ live −874,112 B, recorded) | `P1N1.readings.txt` |
| N 3 | P1N3 | gauge / Δ live / Δ entries / reader | 84,175,360 = 5·256·s (80.28 MiB) / +84,331,408 (1.002 G) / 1,280 / in `put` | `P1N3.*` |
| | | drain | 0 / 0 (Δ live −887,488) | `P1N3.readings.txt` |
| N 6 | P1N6 | gauge / Δ live / Δ entries / reader | 134,680,576 = 8·256·s (128.44 MiB) / +135,540,112 (1.006 G) / 2,048 / in `put` | `P1N6.*` |
| | | drain | 0 / 0 (Δ live −856,296) | `P1N6.readings.txt` |
| N 6, quota 40 MiB (control) | P2Q40 | gauge / Δ live / Δ entries | 41,956,156 = 638·s (40.01 MiB), not 128 MiB / +41,632,984 (0.992 G) / 638 | `P2Q40.*` |
| | | disallow | 36 "can't read more edits from WAL as buffer usage" WARN lines; reader not in `put`; batches 256 + 256 + 126 | `P2Q40.alog-excerpt.txt`, `P2Q40.jstack-reader.txt` |
| | | drain | 0 / 0 (Δ live −851,392) | `P2Q40.readings.txt` |
| defaults (N 1, C 64 MiB, quota 256 MiB) | P3DEF | gauge / Δ live / Δ entries / reader | 201,429,006 = 3·1,021·s (192.10 MiB, below the 256 MiB quota) / +202,237,136 (1.004 G) / 3,063 / in `put`; DEBUG: 3 batches of 1,021 | `P3DEF.*` |
| | | drain | 0 / 0 (Δ live −935,584) | `P3DEF.readings.txt` |
| all | — | verdict script | **Confirmed — caps (35/35 bands)**; teardown: no java, ports free, measure-lib `leftovers` clean | `check-cluster.out`, `leftovers.json`, `run-cluster-run.out` |

### 4.2 Conclusion and logic

1. **Validity.** The limit was reached in every arm: unit queue = N with 3,000 entries available
   [observed: `run1/unit/nbb-readings.txt`]; cluster plateaus at (N+2) batches out of a 420 MB backlog in one WAL file
   [observed: `run1/cluster/*.readings.txt` WALDISK, `*.alog-excerpt.txt` rollsize 512 MB]. Held fixed: C = 64 KiB
   (unit) via the per-test conf and 16 MiB / 64 MiB (cluster) read back from the reader's init line; quota 1 GiB
   (unit conf; cluster `hbase-site.xml` echoed in the run log); identical entries (s constant: one s for every unit
   arm; every DEBUG batch line 256 or 1,021 entries, 126 for the quota-closed batch) [observed:
   `run1/unit/check-unit.out`, `run1/cluster/*.readings.txt` INIT/DEBUGBATCH, `run1/cluster/run-cluster-run.out`].
   The shipper was stuck: 7–8 `TableNotFoundException` retry WARNs per run before the drain [observed: `*.readings.txt` SINKERR, `*.alog-excerpt.txt`].
2. **Readings.** No gap or outlier: every banded reading is an exact equality with the source arithmetic. Recorded
   only: after the drain the live heap is 0.85–0.94 MB below its baseline (the memstore/cache state after a flush moves
   slightly); the unit live Total grows ≈ 194 KB per held batch while the accounting counts 66 KB (each batch's
   `ArrayList(25000)` ≈ 100 KB plus per-entry objects) [observed: `check-unit.out`, `check-cluster.out` RECORD lines].
3. **Matched row.** B2g "queue = N and used = (N+1)·k·s for every N (N+2 with a held batch)" — queue 1/2/4/8/16,
   used = (N+1)·66,258 exactly, 6·66,258 with the held batch [observed: `nbb-readings.txt`]; with the quota row
   "used ≈ 3C with queue ≤ 3" (197,547, queue 3). B3g "Gauge plateaus at (N+2)·B for N = 1, 3, 6, Δlive ≈ gauge, and
   drain returns both to baseline" — (N+2)·256·s for N = 1/3/6, Δ live 0.994–1.006 G, gauge and `WAL$Entry` back to
   baseline [observed: `check-cluster.out`]; with "Control N=6/quota 40 MiB plateaus at ≈ 40 MiB" (40.01 MiB)
   [observed: `P2Q40.readings.txt`]. Disallow branch fired: reader thread inside `LinkedBlockingQueue.put` in every
   unit N arm and every cluster nb run [observed: `nbb-readings.txt` inPut=1, `P1N*.jstack-reader.txt`,
   `P3DEF.jstack-reader.txt`].
4. **Excluded rows.** Unit: "used the same for every N" — used rises 132,516 → 1,126,386; "used > (N+2)·(C+s)" — every
   arm equals (N+1)·B < (N+2)·(C+s); "queue < N and the reader consumed all entries" — queue = N; "quotaControl: used
   grows to 17·B" — 197,547. Cluster: "(N+1)·B" — the gauge is (N+2)·B and Δ entries (N+2)·256; "rises past
   (N+2)·(C+s)" — exact (N+2)·B; "identical across N" — 48.17/80.28/128.44 MiB; "gauge follows N but Δlive does not" —
   Δ live 0.99–1.01 G; "control does not cap" — 40.01 MiB; "plateau never reached / gauge 0" — reached at 50 s, non-zero
   [all observed in the files above].
5. **Observed vs. inferred.** Inferred: that the batch the unit reader holds while blocked is the one not in the queue
   [inferred: used − queued·B = one B in every arm, and the live entries count it]; that the cluster's (N+2)-th batch
   is the shipper's [inferred: the reader logged exactly N+2 "Read 256 WAL entries" batches before the plateau
   (DEBUGBATCH 3/5/8), N are queued and one is the reader's own (blocked in `put`), and the shipper logged
   `TableNotFoundException` retries; the gauge counts acquired, unreleased quota]. Both follow from exact
   counts rather than from a direct thread-to-batch view.
6. **Deviations and gaps.** None from the frozen runbook. The cluster tier runs standalone JVMs on the local FS
   (FSHLog WAL), not HDFS; the WAL-reading path is the same `WALEntryStream`. Real heap is read as live histogram
   Total and `WAL$Entry` counts; the transient request copy of a failing `replicate` attempt is not observed
   (it is direct memory in Netty, and gone between retries).
7. **Core question.** Usage followed the constraint: held replication buffer = (nb.batches + 1) batches per reader
   without a shipper and (nb.batches + 2) with a stuck shipper, exactly, in accounted bytes and in live heap objects
   (parts 1, 3), and the reader was stopped by the queue's `put` (part 3). The constraint caps usage per WAL group as
   long as the global quota is not tighter (control, part 3); at the shipped defaults it is the binding limit
   (192.1 MiB < 256 MiB, part 3).

**Conclusion (one line):** unit B2g row 1 and cluster B3g row 1 — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/nbb-readings.txt` (queue = N, 54-entry batches) and `run1/cluster/P1N1.readings.txt`…`P3DEF.readings.txt` (INIT capacity/size per run, WALDISK 420 MB, PLATEAU reached=1); `P2Q40.alog-excerpt.txt` (blocksize 1 GB, rollsize 512 MB; TableNotFound WARN). |
| 2. Readings | yes | `check-unit.out` and `check-cluster.out` RECORD lines re-read; the post-drain −0.9 MB and the unit +128 KB per batch are recorded-only quantities. |
| 3. Matched row | yes | Each number in part 3 re-read from the readings files; `P1N6.jstack-reader.txt` shows `LinkedBlockingQueue.put(LinkedBlockingQueue.java:350)` ← `ReplicationSourceWALReader.run(ReplicationSourceWALReader.java:183)`, the line the case cites. |
| 4. Excluded rows | yes | Every B2g and B3g row of the frozen file checked against the readings. |
| 5. Observed vs. inferred | yes | The two inferences rest on exact counts (used − queued·B = B; Δ entries = (N+2)·256 with 256-entry DEBUG batches); no reading contradicts them. |
| 6. Deviations and gaps | yes | `run1/freeze.txt` hashes equal the harness files run 1 used (`run-unit-run.out` prints the test file's sha256 `a0011ba8…`). |
| 7. Core question | yes | Follows the audited logic: ceiling follows the knob (both tiers) + direct disallow evidence (reader in `put`) + positive control binds + drain releases. |

### 5.2 Run 2?

**No** — 2026-12-10. Every banded reading is an exact source-derived equality, the disallow branch is observed
directly in both tiers, and no part of §5.1 needs a second run.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; both tiers Confirmed).

**Claim tested (B1):** for one replication source whose shipper cannot ship, with `replication.total.buffer.quota`
not binding, the replication buffer held in the RegionServer plateaus at (nb.batches + 2) × B (unit tier, no shipper:
(nb.batches + 1) × B) and rises by one B per unit of nb.batches.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1 (queue = N, used = (N+1)·k·s, N+2 with a held batch) and the quota row | caps | run 1 + self-check | 2026-12-10 |
| Cluster | **Confirmed** — B3g row 1 ((N+2)·B for N = 1, 3, 6, Δlive ≈ gauge, drain to baseline) and the control row | caps | run 1 + self-check | 2026-12-10 |

**Feedback filed:** the case file's section D (in `case-amended.md`, for the coordinator to file), and amendments
A1–A7 (dated 2026-12-10, before the freeze).
