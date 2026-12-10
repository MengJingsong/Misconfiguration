# hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous — stage-4 results  <!-- file: results/hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous.md -->

> **Case:** [`hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous.md) (queue order 76)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-10; no run 2)
>
> **Outcome class:** true positive — estimate positive, effect caps: both tiers Confirmed — caps (unit: stored cell 4,000 / 65,000 / 262,000 B at L = 4096 / 65536 / 262144, rejected at exactly the predicted size, 400,000 B at L = 0 and default; cluster: stored and on-disk cell 260,000 / 1,040,000 B at L = 262144 / 1048576 (table) and 260,000 B at site 262144, 1,500,000 B at L = 0 and default, online `alter` rejects the next append without shrinking the stored cell)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `68c603871` (the case file was last changed in `3c7f88964`), sha256 `b701846e84f59f04a45271afc3f89447406b5e5c296c05eea388d83906120a01`. After the audit's amendments A1–A6 (all 2026-12-09, before any reading of run 1): **frozen sha256 `5a8b8ec69165c940991200e5fccbae6b8c6ea1d864c2d2ae2cba1fac27c2e360`** ([`run1/case-amended.FROZEN.md`](hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous/run1/case-amended.FROZEN.md), read-only copy), frozen at 2026-12-10 00:14:52 EST on node0 (22:14:52 MST on 2026-12-09 on pc75; 05:14:52 UTC, the time zone of surefire and daemon logs), before any reading of run 1 ([`run1/FREEZE.txt`](hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous/run1/FREEZE.txt)). The first run-1 reading is the unit probe's START line at 05:15:20 UTC (epoch 1796879720). |
| **Harness** | [`../harness/hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous/`](../harness/hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous/): `TestAppendCellSizeCap.java` (unit probe), `unit-run.sh`; `AppendLoop.java` (cluster client), `cluster-run.sh`; `chain.sh` (runs unit then cluster on the node); `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer/inputs.tar.gz`; `amend.py` (inserts A1–A6), `freeze.sh`; `measure-lib.version`. Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): local `HRegion` per arm, d = 1000 B appends up to 400, `maxCellSize` 0 / 4096 / 65536 / 262144 (table value), 65536 (site conf), 0 (table 0 over site 65536), default 10485760; plus a `put` scope control (recorded only). Cluster (B3): standalone HBase 2.6.7 (one JVM, 2 GiB heap), d = 10,000 B appends up to 150: phase 1 table values 262144, 1048576, default, 0; `alter` 1048576 → 262144 online; phase 2 site value 262144 (restart) with a table at 0. |
| **Audit bottom line** | **Ready after amendments** (A1–A6) — 2026-12-09. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2, B1: bytes of one stored cell (memstore heap and HFile disk); per-cell cap, aggregate named as not capped (A4). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit 0/4096/65536/262144/default + site path + precedence (B2b); cluster 0/262144/1048576/default + online alter + site path (B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Met (A2, A5) | Stored cell read back (Get), memstore data size (exact Σ of versions, A2 item 2), HFile bytes and `hbase hfile -s` Val length max (disk). Gap named as filed: the transient `byte[old+delta]` before the check is not measured. |
| A. Core question | usage driven to the limit and past it | Met | 400 × 1000 B and 150 × 10,000 B exceed every finite L but the default; the first over-limit append is attempted in every capped arm. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A6) | "≈"/"±2 %" memstore and "+ < 64 KiB" made exact bands with stated resolutions; failure size S and L exact. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met (A3, A6) | Rows exist for exceed, early failure, flat, control stops, other check; added missing/NA/leftover and alter-step mapping. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Exception text `Cell with size S exceeds limit of L bytes in region` is built only at `HRegion.java:4110-4113`; cluster text also carries the server frame `reckonDeltasByStore`. |
| B. Logic | alternative explanations and their controls | Met | Uncapped arms (0, default), RPC-check text differs (`Cell[...]`), delta below every limit, printed operand/descriptor value. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A2, A4, A5) | As filed: `mvn -am install` (shared `~/.m2`), JUnit-4 test form, a source build of the cluster, `major_compact` followed at once by `du` (discharger leaves old files), `jps`. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A5) | Memstore `/jmx` metric refreshes every 45 s: sampled 60 s, recorded only; readiness and stop made exact. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | pc75 has JDK 8, Maven 3.6.3, the built distribution and `~/.m2` 2.6.7. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit memstore ≤ 80.2 MB under `-Xmx2200m`; cluster ≤ 113.3 MB memstore per table under the 128 MiB flush size, WAL + HFiles < 1 GB on `/mydata` (692 GB free); ~20 min. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `HRegion.java:245-247, 415, 795, 908, 3742, 4071-4128, 5162-5170, 7889-7905`, `RSRpcServices.java:967-980`, `PrivateCellUtil.java:2749-2751`, `KeyValue.java:152-175`, `Segment.java:174-176`, `MutableSegment.java:63-111`, `MetricsRegionWrapperImpl.java:45,80`, `StoreFlusher.java:94-95`, `HFilePrettyPrinter.java:671-689`, `hbase-default.xml:590-598`, `HBaseTestingUtility.java:2657-2695` — as cited (checked in `~/hbase-2.6.7`, rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 | Run the probe from a `copy-source.sh` copy with `mvn -pl hbase-server test`, never `install`; module-default argLine | A1 (2026-12-09) | shared `~/.m2`; order 43 |
| R2 | JUnit 5 probe, fixed arm order, readings file; trace every copy of the cell; `put` arm recorded only | A2 | lesson of order 2; Hadoop batch lesson; scope of B1 |
| R3 | Exact unit bands B0–B5 incl. memstore Σ and HFile window; verdict mapping incl. missing/NA | A3 | orders 26/28/30 (resolution, side bands) |
| R4 | Node distribution copy, run-folder paths, non-default ports, `HBASE_HEAPSIZE=2G` exported, measure-lib readiness/stop/leftovers, HRegion DEBUG | A4 | environment.md §4 |
| R5 | Flush only (no `major_compact`), single-HFile reading, DESC line from the client, memstore/WAL/RS lines recorded only, instcheck plan | A5 | discharger (order 33); 45 s region metric |
| R6 | Exact cluster bands C0–C4 and verdict mapping incl. the alter step | A6 | every outcome needs a row |
| R7 | (stage 3) The exception message says "in region" but prints the `MutationBatchOperation` object, not the region name (`HRegion.java:4110-4111`: `this` inside the inner class); B2g/B3g's "in region" test still works | left for stage 3 (section D) | does not change the claim |
| R8 | (stage 3) B3e step 4.4 `major_compact` + immediate `du` would count compacted-away files; flush alone gives one cell at VERSIONS = 1 | applied as A5 (runbook), noted for stage 3 | runbook portability |

**Agreement criteria** — not filled (no run 2).

### 1.2 Analysis scripts at freeze

Written and tested before the freeze (2026-12-09); sha256 from `run1/analysis-scripts-at-freeze.sha256`. Known-answer
inputs: `harness/known-answer/inputs.tar.gz` (built by `known_answer.py` from the real instcheck outputs), results
`run1/known-answer-results.txt` (26/26 MATCH).

| File | sha256 | Known-answer inputs → expected / actual verdict | Real pre-freeze run (end to end) |
|---|---|---|---|
| `analyze_unit.py` | `5a346d3a593ba53a4f3a9e15a0150b1a0e8d90c5f903a70f5945102fb0c9479b` | `u-pass` → Confirmed / Confirmed; `u-refute-nocap` (u2 ok 40, no failure) → Refuted / Refuted; `u-refute-early` (u2 ok 10) → Refuted (earlier) / same; `u-knob` (u4 maxCellSize 0) → Not confirmed / same; `u-control` (u0 ok 30) → Not confirmed / same; `u-othercheck` (`Cell[...]` text) → Not confirmed / same; `u-band` (storefiles 999,999) → Not confirmed / same; `u-memstore` (+1 B) → Not confirmed / same; `u-missing` (garbled line) → Not confirmed (invalid) / same; `u-na` (memstore=NA) → Not confirmed (invalid) / same; `u-surefire-fail` → Not confirmed (invalid) / same; `u-marker-line` (echoed source line with the message text) → Confirmed / Confirmed | `run1/prefreeze/unit/` (d = 3000, max = 40): every `CAP` field read by hand against the probe source; memstore matched Σ(23 + 3000k) to the byte (2,460,920 / 3,023 / 693,483); HFile overhead 4,944–4,972 B |
| `analyze_cluster.py` | `d1701b6042d7d290e5ba12c5ffae0e0720a149bde496fb2c68a0ae002887e66b` | `c-pass` → Confirmed / Confirmed; `c-refute-nocap` (i_64k ok 12, no failure) → Refuted / Refuted; `c-refute-hfile` (HFile max 40,000 > L − 27) → Refuted / Refuted; `c-refute-alter` (alter ok 3) → Refuted / Refuted; `c-early` (i_site ok 1) → Refuted (earlier) / same; `c-knob` (DESC mismatch) → Not confirmed / same; `c-control` (i_def ok 5) → Not confirmed / same; `c-othercheck` (RPC `Cell[...]` text) → Not confirmed / same; `c-band` (file bytes 999,999) → Not confirmed / same; `c-missing` (no client log) → Not confirmed (invalid) / same; `c-na-hfile` (no Val length block) → Not confirmed (invalid) / same; `c-two-files` → Not confirmed (invalid) / same; `c-leftover` → Not confirmed (invalid) / same; `c-memstore-na` (recorded-only NA) → Confirmed / Confirmed | `run1/prefreeze/cluster-instcheck/` (mode instcheck, all steps incl. alter, restart and site path; 3 rejections): every band checked by hand against `client-*.log`, `storefiles.txt`, `hfile-*.txt`, `leftovers.json`. **The end-to-end runs caught three defects before the freeze**: (1) the alter step was flagged "stored > L − 27" although its stored value precedes the alter by design — fixed to "grew past V0"; (2) the memstore `/jmx` regex expected `" : "` (HBase prints `": "`), all samples NA; (3) the readiness wait used `hostname -f` (`pc75.cloudlab.umass.edu`) but the log is named after `node3.jason92-326665…`, so a second instcheck timed out (its master was stopped by hand, then an EXIT trap was added) — the first instcheck (`cluster-instcheck1/`) and the timed-out one are kept |
| `known_answer.py` | `50d696ae8806892c326a2eadede9bd3fa0bc62da77f3a499f7e5e9dfbf4fdecb` | builds the inputs above; 26/26 MATCH | — |
| `TestAppendCellSizeCap.java` (probe) | `19976c1e71751dc53c6bfeba20f8993021392722261f3b9696f1d4aa390b85cf` | — | unit instcheck above |
| `AppendLoop.java` (client) | `fd12b97edd4065453765dc08dcf20f7180b64d3c98e8120d36f0706d7d02d3d3` | — | cluster instcheck above |
| `unit-run.sh`, `cluster-run.sh`, `chain.sh`, `amend.py` | `360794f8…`, `1ccdddb8…`, `55381454…`, `ab597c30…` (full in `run1/analysis-scripts-at-freeze.sha256`) | — | used by the instchecks (`chain.sh` only by run 1) |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`harness/measure-lib.version`) | library's own validation (README) | `wait-log` (readiness), `wait-exit` (stop), `leftovers` (end); no heap/direct reading is needed by this claim |

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-09/10 (node0 EST 23:36–00:40; audit and instchecks 23:36–00:14, run 1 00:14:55–00:25:51 EST = 22:14:55–22:25:51 MST on pc75 = 05:14:55–05:25:51 UTC in surefire/daemon logs) | not done |
| Node (CloudLab name and type) | `pc75` (`node3` of `jason92-326665`), 40 cores, 125 GiB RAM, under the node lock `jingsong-hbase-s4 o76` (taken and released by the coordinator) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the unit JVM, the HBase JVM and the client | |
| Ant (`ant -version`) | n/a — Maven 3.6.3 (unit tier, online, `-Dhadoop.profile=3.0`) | |
| Local source copy | `copy-source.sh pc75:<run>/src` from repository `systems/hbase/source/` (rel/2.6.7) at HEAD `68c603871`; cluster: copy of the node's distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07, Hadoop 3.4.3 profile) | |
| Case-file commit / harness commit | case file `3c7f88964` (as filed); harness not committed by this session | |
| Storage for node data | `/mydata` (local, 692 GB free); unit test data under the source copy's `target/`; HBase rootdir, WAL and ZooKeeper under `<run>/cluster/run/tmp` (file://) | |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize-run1/` (`chain/`, `unit/`, `cluster/{instcheck1,instcheck2-failed,instcheck,run}/`; logs gzipped, data deleted; 1.7 MB) | |

Heap: unit JVM module default `-Xmx2200m -Xms1000m` (printed by the probe, `maxMemory` 2,051,014,656 B, Parallel GC);
HBase JVM `-Xmx2G -XX:+UseConcMarkSweepGC` (`HBASE_HEAPSIZE=2G`, `bin/hbase` default GC; `cluster-run.out`). No
reading depends on heap size or GC.

## 3. Runbook defects

None during run 1. The defects found in the design (as-filed runbook) were fixed in the audit, before the freeze
(A1, A2, A4, A5); the harness defects found by the pre-freeze instchecks are in §1.2.

## 4. Run 1

**Scope:** unit tier (B2, all arms) and cluster tier (B3, phases 1 and 2, alter step), as frozen. **Command log:**
[`run1/chain.log`](hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous/run1/chain.log), [`run1/unit/unit-run.out`](hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous/run1/unit/unit-run.out),
[`run1/cluster/cluster-run.out`](hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous/run1/cluster/cluster-run.out).

### 4.1 Readings

**Unit tier** (`run1/unit/readings.txt`, analysis `run1/unit/analyze_unit.out`; surefire `Tests run: 1, Failures: 0, Errors: 0`)

| Arm (L) | maxCellSize | ok | valueLen / storedSize | failure (S / L) | memstore (B) | storefiles (B, files) | Bands | Evidence (file) |
|---|---|---|---|---|---|---|---|---|
| u0 (table 0) | 0 | 400 | 400,000 / 400,027 | none | 80,209,200 | 405,042, 1 | B0–B5 pass | `run1/unit/readings.txt` |
| u1 (table 4096) | 4096 | 4 | 4,000 / 4,027 | 5,027 / 4096 | 10,092 | 8,944, 1 | pass | same |
| u2 (table 65536) | 65536 | 65 | 65,000 / 65,027 | 66,027 / 65536 | 2,146,495 | 69,956, 1 | pass | same |
| u3 (table 262144) | 262144 | 262 | 262,000 / 262,027 | 263,027 / 262144 | 34,459,026 | 267,006, 1 | pass | same |
| u4 (site 65536) | 65536 | 65 | 65,000 / 65,027 | 66,027 / 65536 | 2,146,495 | 69,956, 1 | pass | same |
| u5 (site 65536, table 0) | 0 | 400 | 400,000 / 400,027 | none | 80,209,200 | 405,042, 1 | pass | same |
| u6 (default) | 10485760 | 400 | 400,000 / 400,027 | none | 80,209,200 | 405,042, 1 | pass | same |
| put (table 65536; recorded only) | 65536 | — | 100,000 accepted | none | — | — | recorded only | same |

Every failure text is `DoNotRetryIOException: Cell with size S exceeds limit of L bytes in region
org.apache.hadoop.hbase.regionserver.HRegion$MutationBatchOperation@…`.

**Cluster tier** (`run1/cluster/`, analysis `run1/cluster/analyze_cluster.out`)

| Capacity value | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| table 262144 | p1 `t_256k` | DESC / ok / valueLen | 262144 / 26 / 260,000 | `client-p1-t_256k.log` |
| | | rejection | `DoNotRetryIOException` … `Cell with size 270027 exceeds limit of 262144 bytes in region`, server frame `reckonDeltasByStore(HRegion.java:4113)` | same |
| | | HFile (files, bytes, Val max) | 1, 265,004, 260,000 | `storefiles.txt`, `hfile-p1-t_256k.txt` |
| | | memstore (recorded) | 3,510,598 | `memstore.txt` |
| table 1048576 | p1 `t_1m` | DESC / ok / valueLen | 1048576 / 104 / 1,040,000 | `client-p1-t_1m.log` |
| | | rejection | size 1050027 > 1048576, `reckonDeltasByStore` | same |
| | | HFile | 1, 1,045,196, 1,040,000 | `storefiles.txt`, `hfile-p1-t_1m.txt` |
| | | memstore (recorded) | 54,602,392 | `memstore.txt` |
| default (10485760) | p1 `t_def` (control) | DESC / ok / valueLen | null / 150 / 1,500,000, no failure | `client-p1-t_def.log` |
| | | HFile | 1, 1,505,309, 1,500,000 | `storefiles.txt`, `hfile-p1-t_def.txt` |
| table 0 | p1 `t_off` (control) | DESC / ok / valueLen | 0 / 150 / 1,500,000, no failure | `client-p1-t_off.log` |
| | | HFile | 1, 1,505,309, 1,500,000 | `storefiles.txt`, `hfile-p1-t_off.txt` |
| alter 1048576 → 262144 | `t_1m` online | DESC / ok / valueLen | 262144 / 0 / 1,040,000 (unchanged) | `client-alter-t_1m.log`, `shell-alter-t_1m.out` |
| | | rejection | size 1050027 > 262144, `reckonDeltasByStore` | same |
| site 262144 (restart) | p2 `t_site` | DESC / ok / valueLen | null / 26 / 260,000 | `client-p2-t_site.log` |
| | | rejection | size 270027 > 262144, `reckonDeltasByStore` | same |
| | | HFile | 1, 265,004, 260,000 | `storefiles.txt`, `hfile-p2-t_site.txt` |
| site 262144, table 0 | p2 `t_off` (precedence) | DESC / ok / valueLen | 0 / 150 / 1,500,000, no failure | `client-p2-t_off.log` |
| | | HFile | 1, 1,505,309, 1,500,000 | `storefiles.txt`, `hfile-p2-t_off.txt` |
| all | recorded only | RS DEBUG lines | 4 `Cell with size` (one per rejection), 0 `Cell[` | `rs-cellsize-lines.txt` |
| all | recorded only | WAL (incl. oldWALs) | phase 1 ≈ 284.7 MB total = Σ of every appended version of the four tables | `wal.txt` |
| all | validity | leftovers | clean (no process, no port) | `leftovers.json` |

### 4.2 Conclusion and logic

1. **Validity** — valid on both tiers. Unit: surefire 1 test, 0 failures, 0 errors; all 7 arm lines with d = 1000,
   max = 400; the operand printed equals the intended L in every arm [observed: `run1/unit/readings.txt`,
   `run1/unit/org.apache.hadoop.hbase.regionserver.TestAppendCellSizeCap.txt`]. Cluster: every step's DESC and
   APPEND lines present, DESC equals the table value set (null where none), the master was ready before each phase,
   leftovers clean [observed: `run1/cluster/client-*.log`, `cluster-run.out`, `leftovers.json`]. The limit was reached
   and passed in every capped arm (the next append was attempted and rejected) [observed: same].
2. **Readings** — nothing unusual. Every banded reading equals its frozen value exactly; the recorded-only memstore
   samples equal Σ(23 + 10,000k) exactly (3,510,598 / 54,602,392 / 113,253,450) [observed: `memstore.txt`]. HFile
   overhead 4,948–5,309 B over the value [observed: `storefiles.txt`].
3. **Matched row** — B2g "`ok` and `valueLen` match the table, and `storedSize ≤ L` for U1–U4" + "U0/U5/U6 grow to
   400,000 while U1–U3 stop at K": ok 4/65/262/65 and stored 4,027/65,027/262,027/65,027 ≤ L; u0/u5/u6 400,000
   [observed: `run1/unit/readings.txt`]. B3g "HFile max Val length and du follow L (260 KB / 1.04 MB) while
   t_off/t_def reach 1.5 MB" (260,000 / 1,040,000 vs 1,500,000, files 265,004 / 1,045,196 vs 1,505,309), "t_site stops
   at 26 in phase 2 and t_off does not" (26 vs 150), "After alter, the stored value is still 1,040,000 and the next
   append fails" (ok 0, valueLen 1,040,000) [observed: `run1/cluster/client-*.log`, `storefiles.txt`, `hfile-*.txt`].
   Disallow evidence: the rejection text `Cell with size S exceeds limit of L bytes in region` with S = 27 + d(K+1) and
   the server frame `reckonDeltasByStore(HRegion.java:4113)` [observed: same; source: `HRegion.java:4109-4113`].
4. **Excluded rows** — "storedSize > L" / "Any capped table stores a value > L − 27" (Refuted): largest capped stored
   value 262,027 ≤ 262,144 (unit), HFile max 260,000 ≤ 262,117 and 1,040,000 ≤ 1,048,549 (cluster). "Failure earlier
   than K" (Refuted): ok = K exactly everywhere. "Capped tables also reach 1.5 MB" (Refuted): t_256k/t_1m/t_site stop
   at 26/104/26. "maxCellSize printed differs" / describe: B0 and C0 pass (u4 65536 from site, u5 0 over site; DESC
   values as set). "U0 also stops early" / "t_off also stops early": 400 and 150. "fail message lacks in region" /
   "Cell[...]": every rejection carries "in region" and no `Cell[` text appears in any client log or RS line. "memStoreSize
   and WAL grow quadratically even under the cap": present and expected (A4), not a refutation. The `put` row:
   accepted at 100,000 > 65,536 (scope, recorded only).
5. **Observed vs. inferred** — inferred: (a) the rejection comes from the HRegion check at line 4109 and not another
   check [inferred: the text "Cell with size … in region" is built only at `HRegion.java:4110-4111` (the RPC check
   writes `Cell[...]`), and the cluster text carries the server frame `reckonDeltasByStore(HRegion.java:4113)`];
   (b) the HFile holds one cell of the stored size [inferred from Val length min = max = valueLen and file bytes =
   valueLen + < 5.4 KB].
6. **Deviations and gaps** — none from the frozen runbook. Not measured, as filed: the transient `byte[old+delta]`
   built before the check (also on a rejected append, ≤ ~2 L). The memstore and WAL are aggregate and not capped by
   this key (A4); their readings are recorded only. The cluster tier is standalone on the local filesystem (no HDFS);
   the check is in the RegionServer's write path above the WAL/FS, so the file system does not enter the claim.
7. **Core question** — Usage follows the constraint: the largest stored cell (read back, in the memstore and in the
   HFile) is `d·floor((L−27)/d)` for every finite L and moves with L on the table, site and online-alter paths, while
   the same workload grows it to 400,000 / 1,500,000 B with the check off or at the default (parts 1, 3). The disallow
   branch fired at exactly the first append whose merged cell would exceed L (part 3). So
   `hbase.server.keyvalue.maxsize` caps the heap and disk bytes of a single cell produced by Append (per cell only;
   aggregate memstore/WAL are not capped, part 6).

**Conclusion (one line):** unit B2g "ok and valueLen match … storedSize ≤ L" + positive control — **confirmed**;
cluster B3g "HFile max Val length and du follow L … t_off/t_def reach 1.5 MB" + site/precedence + alter rows —
**confirmed**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/org.apache.hadoop.hbase.regionserver.TestAppendCellSizeCap.txt` (Tests run 1, F 0, E 0), `readings.txt` (7 arm lines, d=1000 max=400, START 05:15:20 UTC after the 05:14:52 UTC freeze); `run1/cluster/leftovers.json` (clean), `cluster-run.out` (ready after 19 s / 15 s, both stops waited for the JVM), node check after the trim: no java, no port. |
| 2. Readings | yes | `analyze_unit.out` and `analyze_cluster.out`: every band PASS, FLAGS none; values in §4.1 re-copied from `readings.txt`, `client-*.log`, `storefiles.txt`. |
| 3. Matched row | yes | `hfile-*.txt` re-read: Val length min = max = 260,000 / 1,040,000 / 1,500,000 / 1,500,000 / 260,000 / 1,500,000; `client-alter-t_1m.log`: ok=0 valueLen=1040000, S 1050027 L 262144; `shell-alter-t_1m.out` shows the new descriptor value. |
| 4. Excluded rows | yes | `grep -c 'Cell\['` = 0 in every client log; `rs-cellsize-lines.txt`: 4 HRegion DEBUG lines, one per rejection, sizes/limits equal to the client texts. |
| 5. Observed vs. inferred | yes | (a) source re-read: `HRegion.java:4109-4113` builds "Cell with size … in region" and throws; `RSRpcServices.java:972-975` builds "Cell[" text; every client text holds `reckonDeltasByStore(HRegion.java:4113)` (4 of 4). (b) one file per store, Val length min = max. |
| 6. Deviations and gaps | yes | `chain.log`: unit then cluster, no overlap; no amendment after the freeze; the frozen scripts produced the verdicts (sha256 in `run1/analysis-scripts-at-freeze.sha256` re-checked against `harness/`). |
| 7. Core question | yes | Ceiling follows L on three setting paths and the disallow branch's own message and frame are present; controls at 0/default grow past every L. |

### 5.2 Run 2?

**No** — 2026-12-10. The conclusion rests on observed exact readings on both tiers; the two inferred statements are
settled from source and the recorded stack frame; the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** true positive (positive, caps) — both tiers Confirmed — caps.

**Claim tested:** "With `hbase.server.keyvalue.maxsize = L > 0`, repeated Appends of a delta `d` to one cell succeed
exactly while `valueLen + 27 ≤ L` …; the first Append that would make it larger fails with `DoNotRetryIOException`
from the HRegion check, and the stored cell (in memstore and, after flush, in the HFile) never exceeds `L − 27` value
bytes. With `L ≤ 0`, the same workload grows the cell without bound." (B1)

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g "ok and valueLen match the table, storedSize ≤ L for U1–U4" + "U0/U5/U6 grow to 400,000 while U1–U3 stop at K" | caps | run 1 + self-check | 2026-12-10 |
| Cluster | **Confirmed** — B3g "HFile max Val length and du follow L while t_off/t_def reach 1.5 MB" + "t_site stops at 26 and t_off does not" + "After alter … next append fails" | caps | run 1 + self-check | 2026-12-10 |

**Positive control:** not required (positive estimate); the uncapped arms (0, default) grew the cell to 400,000 B
(unit) and 1,500,000 B (cluster) under the same workload.

**Strict / lenient class:** true positive / true positive (no owner call; no design change after a reading).

**Findings beyond the verdict.** (1) The rejection message prints `HRegion$MutationBatchOperation@<hash>` where it says
"in region" (`HRegion.java:4110-4111` uses `this` inside the inner class), so the RS DEBUG line and the client
exception do not name the region (cosmetic upstream candidate). (2) Every appended version stays in the memstore and
WAL until the flush (Append applies with `delta = false`, `store.add`, not `upsert`): 150 appends of 10 KB to one
capped-at-1.5 MB cell hold 113.3 MB of memstore and write ≈ 113 MB of WAL; the per-cell cap does not bound this
quadratic aggregate (A4 of the case, measured). (3) `HRegion.put` called in-process stores a 100,000 B cell on a
65,536 B table (unit `put` arm): Puts are checked only at the RPC layer (A3 scope, recorded only).

**Feedback filed:** section D of `case-amended.md` (to replace the case file's "none yet" when the coordinator files
it); amendments A1–A6 (2026-12-09) in `case-amended.md`. Not committed by this session.
