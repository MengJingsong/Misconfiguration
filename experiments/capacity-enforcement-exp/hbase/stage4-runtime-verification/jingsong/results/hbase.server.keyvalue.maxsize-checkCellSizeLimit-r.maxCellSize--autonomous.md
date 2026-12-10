# hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous — stage-4 results  <!-- file: results/hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous.md -->

> **Case:** [`hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous.md) (queue order 74)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-10; no run 2)
>
> **Outcome class:** true positive — estimate positive, effect caps: both tiers Confirmed — caps (unit: accept/reject boundary exactly at operand = L for 65536 / 1048576 (table and site), memstore +V+27 B per accepted and 0 B per rejected put, 2 MiB cells stored at L = 0 and table 4 MiB over site 1 MiB; cluster: at site 1048576 and online alter 1048576 all 60 puts of 1 MiB + 1 to 3 MiB rejected with 0 B WAL growth and HFile max 1,048,545, while 4 MiB / 0 / default store all 100; default boundary at 10,485,729 / 10,485,730)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `fa7c20d26` (case file last changed in `3c7f88964`), sha256 `ef0b87a1a74966b1cbc84a69c78ac9debc1b7a07406476e96a4aeeb264a82683`. After the audit's amendments A1–A7 (all 2026-12-10, before any reading of run 1): **frozen sha256 `233cf4f62f2970b71866abed00f8d1de0dcc68477789aa474cc7d68718bc1325`** ([`run1/case-amended.FROZEN.md`](hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/run1/case-amended.FROZEN.md), read-only copy), frozen at 2026-12-10 01:58:24 EST on node0 (2026-12-09 23:58:24 MST on pc75; 06:58:24 UTC, the zone of surefire and daemon logs) ([`run1/FREEZE.txt`](hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/run1/FREEZE.txt)). The first run-1 reading is the unit probe's START line, epoch 1796885946 (06:59:06 UTC). |
| **Harness** | [`../harness/hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/`](../harness/hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/): `TestCellSizeLimitVerification.java` (unit probe), `unit-run.sh`; `PutLoop.java` (cluster client), `cluster-run.sh`; `chain.sh` (unit then cluster on the node); `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer/inputs.tar.gz`; `amend.py` (inserts A1–A7), `freeze.sh`; `measure-lib.version`. Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): one mini cluster (site 1048576); tables TS (table 65536), TM (table 1048576), T0 (table 0), TSITE (site 1048576), TOVER (table 4194304 over site); 5 puts each of V ∈ {W/2, W−32, W−31, W−30, 2W}, a 4-put non-atomic batch per table, two Append steps in TM. Cluster (B3): standalone HBase 2.6.7, 2 GiB heap, G1; site 1048576 (`cs1m`), 4194304 (`cs4m`), 0 (`cs0`), table 1048576 by online `alter` (`csalt`), no site key = default 10485760 (`csdef`, with boundary classes F/G); 20 puts per class A–E (512 KiB, 1 MiB − 31, 1 MiB − 30, 2 MiB, 3 MiB). |
| **Audit bottom line** | **Ready after amendments** (A1–A7) — 2026-12-10. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2, B1: bytes of one stored cell in memstore (heap), WAL and HFile (disk); per-cell cap, aggregate named as not capped (A4). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Partly → Met (A5) | Unit: 64 KiB / 1 MiB / 0 / 4 MiB (table) + 1 MiB (site), but no default; cluster 1 MiB / 4 MiB / 0 (site) + online alter. The default (10 MiB) was not among the values: added as cluster phase p4 with its exact boundary (A5). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A2, A6) | Unit: region memstore data size per put (exact byte counter), stored cells read back, HFile bytes. Cluster: WAL `du`, HFile bytes and `hbase hfile -s`, Get of every row. The unit WAL reading as filed (`getLogFileSize`) does not move per put (A2); the cluster memstore `/jmx` refreshes every 45 s (A6, recorded only). Gap as filed: the transient RPC buffer of a rejected request. |
| A. Core question | usage driven to the limit and past it | Met | Every capped table gets L − 31 (operand = L), L − 30 (L + 1) and 2L / 3L; default phase gets 10 MiB − 31 and − 30. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A7) | "≈ 30 MB", "< 1 MB", "about V" made exact bands with stated resolution/allowance. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met (A3, A7) | Added missing/NA/leftover, knob-not-reached, another-check and boundary-shift mappings; one prediction (batch "3 accepted, 1 rejected") contradicted the source and was corrected (A3). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Exception text `Cell[...] with size S exceeds limit of L bytes` is built only at `RSRpcServices.java:973-976`; S and L are banded exactly. |
| B. Logic | alternative explanations and their controls | Met | T0 / TOVER (unit) and `cs4m` / `cs0` / `csdef` A–F (cluster) take the same workload; client pre-check disabled; descriptor value and `r.maxCellSize` printed. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A2, A5) | As filed: `mvn -am install` into the shared `~/.m2`, a JUnit-4-style class description, a full source build of the cluster, a JRuby script, `jps`. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A2, A6) | Batch request split by the 4 MiB client per-request heap limit, automatic flush at 128 MiB (150 MiB per table), WAL cleaner, memstore metric refresh — all fixed before the freeze. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | pc75 has JDK 8, Maven 3.6.3, the built distribution and `~/.m2` 2.6.7. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit ≤ 27.5 MiB memstore per table under `-Xmx2200m`; cluster ≤ 180 MiB memstore (`csdef`) under a 2 GiB heap (global limit 819 MiB), WAL + HFiles < 1.5 GB on `/mydata` (692 GB free); ~25 min. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `HRegion.java:245-247, 415, 795, 908, 4105-4113`, `RSRpcServices.java:967-980, 993-1004, 1062, 3088`, `PrivateCellUtil.java:2749-2751`, `Segment.java:174-176`, `MemStoreLAB.java:57-58`, `MetricsRegionWrapperImpl.java:45,80`, `AbstractFSWAL.java:834,955`, `HTable.java:584-594`, `SimpleRequestController.java:60-85`, `ConnectionUtils.java:517-536` — checked in `~/hbase-2.6.7` (rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 | Per-case copy, `mvn -pl hbase-server test`, never `install`; module-default argLine; read surefire counts | A1 (2026-12-10) | shared `~/.m2`; orders 2, 43 |
| R2 | JUnit 5 probe with a readings file; client retries 1 and 64 MiB request heap limits; batch in every table; unit WAL dropped; every retained copy traced | A2 | Hadoop-batch lesson (count every copy); the 4-put batch at 1 MiB would be split by the 4 MiB client limit |
| R3 | Exact unit bands and mapping; batch prediction corrected from source (all four rejected; recorded only) | A3 | `doBatchOp` throws before `batchMutate`, exception set on every action |
| R4 | Pre-freeze instcheck on another workload, through the same scripts | A4 | orders 15, 42, 76 |
| R5 | Distribution copy, run paths, non-default ports, Java client instead of JRuby, measure-lib readiness/stop/leftovers; online alter pass run; **default value added** | A5 | environment.md §4; group A |
| R6 | 512 MiB flush size, WAL cleaner TTL, per-class WAL `du`, client Get readback, memstore recorded only | A6 | 150–180 MiB per table would auto-flush at 128 MiB and archive WALs mid-table |
| R7 | Exact cluster bands and mapping | A7 | every outcome needs a row |
| R8 | (stage 3) The non-atomic-batch prediction "3 accepted, 1 rejected" contradicts `RSRpcServices.java:993-1004,1062`: one over-limit cell rejects every put of the same `doBatchOp` call | applied as A3, noted for stage 3 (section D) | source trace |
| R9 | (stage 3) Name the client per-request heap limit (`hbase.client.max.perrequest.heapsize`, 4 MiB) as a factor in batch outcomes | left for stage 3 | runbook portability |

**Agreement criteria** — not filled (no run 2).

### 1.2 Analysis scripts at freeze

Written and tested before the freeze (2026-12-10); sha256 from [`run1/analysis-scripts-at-freeze.sha256`](hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/run1/analysis-scripts-at-freeze.sha256). Known-answer inputs: `harness/known-answer/inputs.tar.gz` (built by `known_answer.py` by editing the **real** instcheck outputs), results [`run1/known-answer-results.txt`](hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/run1/known-answer-results.txt): **32/32 MATCH**.

| File | sha256 | Known-answer inputs → expected / actual verdict | Real pre-freeze run (end to end) |
|---|---|---|---|
| `analyze_unit.py` | `a52a68235674af8300a441e9673b6950f22e70c8f9badcc1e1b3a48e764b035f` | `u-pass` → Confirmed / same; `u-refute-nocap` (over-limit put accepted), `u-refute-maxv` (flushed max > L − 31), `u-refute-retained` (rejected put memstore Δ > 0) → Refuted (does not cap) / same; `u-early` (operand = L rejected) → Refuted (boundary shifted) / same; `u-knob` → Not confirmed (knob) / same; `u-control` (T0 rejects) → Not confirmed / same; `u-othercheck` (client-check text) → Not confirmed (another check) / same; `u-append-bypass` → Refuted (caps only on some paths) / same; `u-band` (memstore +1 B) → Not confirmed (band) / same; `u-batch-partial` (3 batch rows stored: recorded-only quantity) → Confirmed / same; `u-missing`, `u-na`, `u-surefire-fail` → Not confirmed (invalid) / same; `u-marker-line` (echoed reading and a DEBUG line with the message) → Confirmed / same | [`run1/prefreeze/unit/`](hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/run1/prefreeze/unit/) (L = 8192 / 262144 / 1048576, n = 2): every line read by hand; memstore Δ = V + 27 to the byte (4,123 for V = 4,096), batch 4/4 rejected in capped tables, Append S = 307,231 rejected |
| `analyze_cluster.py` | `81d30e3a2f937452cffdffa8c24c11df2b93ee20bfcddae051dbe383f19aec25` | `c-pass` → Confirmed / same; `c-refute-nocap`, `c-refute-hfile`, `c-refute-wal` (+2 MiB WAL in a rejected class) → Refuted (does not cap) / same; `c-early` (class B rejected, HFile/WAL consistent) → Refuted (boundary shifted) / same; `c-knob` (DESC), `c-site` (site file) → Not confirmed (knob) / same; `c-control` → Not confirmed / same; `c-othercheck` → Not confirmed (another check) / same; `c-alter-only` → Confirmed (site path), A1 alter wrong / same; `c-band` → Not confirmed (band) / same; `c-missing`, `c-na-wal`, `c-two-files`, `c-leftover`, `c-not-ready` → Not confirmed (invalid) / same; `c-memstore-na` (recorded only) → Confirmed / same | [`run1/prefreeze/cluster-instcheck/`](hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/run1/prefreeze/cluster-instcheck/) (Lb = 262144, N = 4, all four phases incl. alter and default; 25 rejections): every band checked by hand against `client-*.log`, `wal.txt`, `storefiles.txt`, `hfile-*.txt`, `site-*.txt`, `leftovers.json`. The end-to-end known-answer build caught one input defect before the freeze (the first `c-early` input left HFile and WAL as if class B were stored, so it read as "does not cap"; the input was made consistent, the analyzer was not changed). |
| `known_answer.py` | `177a328eebd634d52feba2702fb10f8cf74903b9e5077096177b76ac9eb35a35` | builds the inputs above | — |
| `TestCellSizeLimitVerification.java`, `PutLoop.java` | `fae8658c…`, `b0e78065…` | — | the instchecks above |
| `unit-run.sh`, `cluster-run.sh`, `chain.sh`, `amend.py` | `b7597774…`, `35777432…`, `8b42198b…`, `4a89a92f…` (full in the sha256 file) | — | used by the instchecks (`chain.sh` only by run 1) |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`harness/measure-lib.version`) | library's own validation | `wait-log` (readiness), `wait-exit` (stop), `leftovers` (end); no heap/direct reading is needed by this claim (the byte counters are the region memstore counter, `du` and the HFile) |

## 2. Environment

| Field | Run 1 | Run 2 |
|---|---|---|
| Date | 2026-12-10 (node0 EST 01:36–02:20; audit and instchecks 01:36–01:58, run 1 01:58:27–02:13:31 EST = 23:58:27–00:13:31 MST on pc75 = 06:58:27–07:13:31 UTC) | not done |
| Node (CloudLab name and type) | `pc75` (`node3`), 40 cores, 125 GiB RAM, under the node lock `jingsong-hbase-s4 o74` (taken and released by the coordinator) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the unit JVM, the HBase JVM and the client | |
| Ant (`ant -version`) | n/a — Maven 3.6.3 (online, `-Dhadoop.profile=3.0`) | |
| Local source copy | `copy-source.sh pc75:<run>/src` from repository `systems/hbase/source/` (rel/2.6.7) at HEAD `fa7c20d26`; cluster: copy of the node's distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` | |
| Case-file commit / harness commit | case file `3c7f88964` (as filed); harness not committed by this session | |
| Storage for node data | `/mydata` (local, 692 GB free); unit test data under the copy's `target/`; HBase rootdir, WAL and ZooKeeper under `<run>/cluster/run/tmp` (file://) | |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize-run1/` (`chain/`, `unit/{instcheck,main}/`, `cluster/{instcheck,run}/`; logs gzipped, source/distribution copies and data deleted; 2.8 MB) | |

Heap: unit JVM module default `-Xmx2200m -Xms1000m` (printed by the probe, `maxMemory` 2,051,014,656 B); HBase JVM
`-Xmx2G -XX:+UseG1GC` in all four phases (`cluster-run.out`). No reading depends on heap size or GC.

## 3. Runbook defects

None during run 1. The defects of the as-filed runbook were fixed in the audit, before the freeze (A1, A2, A5, A6).

## 4. Run 1

**Scope:** unit tier (B2, all tables) and cluster tier (B3, phases p1–p4 incl. the online alter pass and the default
phase), as frozen. **Command log:** [`run1/chain.log`](hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/run1/chain.log), [`run1/unit/unit-run.out`](hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/run1/unit/unit-run.out), [`run1/cluster/cluster-run.out`](hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/run1/cluster/cluster-run.out).

### 4.1 Readings

**Unit tier** ([`run1/unit/readings.txt`](hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/run1/unit/readings.txt), analysis [`run1/unit/analyze_unit.out`](hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/run1/unit/analyze_unit.out): 328 bands PASS, 0 FAIL; surefire `Tests run: 1, Failures: 0, Errors: 0`)

| Table (L) | maxCellSize | puts acc / rej | boundary (last accepted / first rejected V) | memstore Δ per put | rejection text (S / L) | batch (4 puts) | max stored V after flush | store file (B, files) |
|---|---|---|---|---|---|---|---|---|
| TS (table 65536) | 65536 | 15 / 10 | 65,505 / 65,506 | acc V+27 (65,532 at V = 65,505), rej 0 | `Cell[r0015/…] with size 65537 exceeds limit of 65536 bytes` | 4 rejected, 0 stored, Δ 0 | 65,505 | 824,943, 1 |
| TM (table 1048576) | 1048576 | 15 / 10 | 1,048,545 / 1,048,546 | acc V+27 (1,048,572), rej 0 | size 1048577 / 1048576 | 4 rejected, Δ 0 | 1,048,545 | 14,755,395, 1 |
| TM Append | — | r9000 rejected, r9001 accepted | — | r9000 Δ 0, r9001 Δ 1,024,027 | `Cell with size 1228831 exceeds limit of 1048576 bytes in region …` | — | r9000 stays 614,400; r9001 1,024,000 | — |
| T0 (table 0, control) | 0 | 25 / 0 | none (2,097,152 stored) | V+27 | — | 4 stored, Δ 4,194,289 | 2,097,152 | 33,045,305, 1 |
| TSITE (site 1048576) | 1048576 | 15 / 10 | 1,048,545 / 1,048,546 | acc V+27, rej 0 | size 1048577 / 1048576 | 4 rejected, Δ 0 | 1,048,545 | 13,116,412, 1 |
| TOVER (table 4194304 over site, control) | 4194304 | 25 / 0 | none | V+27 | — | 4 stored | 2,097,152 | 33,045,305, 1 |

**Cluster tier** ([`run1/cluster/`](hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/run1/cluster/), analysis [`run1/cluster/analyze_cluster.out`](hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous/run1/cluster/analyze_cluster.out): 166 bands PASS, 0 FAIL)

| Capacity value | Run | Observable | Reading | Evidence (file) |
|---|---|---|---|---|
| site 1048576 | p1 `cs1m` | DESC / regions | null / 1 | `client-cs1m-*.log` |
| | | A, B accepted / readable | 20 / 20 each (V 524,288 and 1,048,545) | same |
| | | C, D, E | 0 accepted, 20 rejected, 0 readable each; `Cell[r0200/…/vlen=1048546/…] with size 1048577 exceeds limit of 1048576 bytes` (C) | same |
| | | WAL Δ (WALs + oldWALs) | A 10,487,420; B 20,972,560; C, D, E **0** B | `wal.txt` |
| | | HFile (bytes, Val count, Val max) | 31,473,071 B, 40, 1,048,545 | `storefiles.txt`, `hfile-cs1m-1.txt` |
| | | memstore (recorded) | 31,457,740 = Σ 20(V+27) of A and B | `memstore.txt` |
| site 4194304 | p2 `cs4m` (control) | A–E | all 100 accepted and readable; WAL Δ A–E 10.5 / 21.0 / 21.0 / 41.9 / 62.9 MB | `client-cs4m-*.log`, `wal.txt` |
| | | HFile | 157,338,066 B, 100, 3,145,728 | `hfile-cs4m-1.txt` |
| site 0 | p3 `cs0` (control) | A–E | all 100 accepted; WAL as `cs4m` (±20 B) | `client-cs0-*.log`, `wal.txt` |
| | | HFile | 157,338,066 B, 100, 3,145,728 | `hfile-cs0-1.txt` |
| site 0, `alter` 1048576 | p3 `csalt` | DESC | 1048576 | `client-csalt-A.log`, `shell-create-alter-csalt.out` |
| | | A, B / C–E | 20 + 20 accepted / 60 rejected (size 1048577 … at C), 0 readable, WAL Δ 0 B | `client-csalt-*.log`, `wal.txt` |
| | | HFile | 31,473,071 B, 40, 1,048,545 | `hfile-csalt-1.txt` |
| default (no site key) | p4 `csdef` | A–E (control) | all 100 accepted | `client-csdef-*.log` |
| | | F (V 10,485,729, operand 10 MiB) / G (10,485,730) | 3 accepted, readable / 3 rejected `with size 10485761 exceeds limit of 10485760 bytes`, WAL Δ 31,457,532 / 0 | `client-csdef-F.log`, `client-csdef-G.log`, `wal.txt` |
| | | HFile | 188,803,216 B, 103, 10,485,729 | `hfile-csdef-1.txt` |
| all | recorded only | RS DEBUG `exceeds limit` lines | 123 (= 60 + 60 + 3 rejected puts) | `rs-cellsize-lines.txt` |
| all | validity | site files, master ready, leftovers | site value per phase as set; ready in 12.5–15.5 s; clean | `site-*.txt`, `wait-log-p*.json`, `leftovers.json` |

### 4.2 Conclusion and logic

1. **Validity** — valid on both tiers. Unit: surefire 1 test, 0 failures, 0 errors; START echoes 65536 / 1048576 /
   4194304, n = 5, site 1048576; every table has one region, 25 PUT lines, a BATCH and a FLUSH line, and the memstore
   never dropped before the flush [observed: `run1/unit/readings.txt`, `run1/unit/org.…TestCellSizeLimitVerification.txt`].
   `r.maxCellSize` equals the intended L in every table [observed: TABLE lines]. Cluster: each phase's site file
   carries the intended value (none in p4), the master was ready before each phase, DESC shows the table value
   (`null`, `csalt` 1048576), one region and one store file per table, leftovers clean [observed: `run1/cluster/site-*.txt`,
   `wait-log-p*.json`, `client-*.log`, `storefiles.txt`, `leftovers.json`]. The limit was reached and passed in
   every capped table (operand L and L + 1 both sent).
2. **Readings** — nothing unusual. Two side observations: TM's store file (14,755,395 B) is smaller than its memstore
   before the flush (15,360,171 B) because `r9000`/`r9001` held two versions in the memstore and the flush writes
   one (VERSIONS = 1) [observed: FLUSH/ROW lines; inferred: A2 item 6]; the cluster memstore (recorded only) equals
   Σ(V + 27) of the accepted puts exactly [observed: `memstore.txt`].
3. **Matched row** — B2g row 1, "Boundary exactly at V = L − 31 for L = 64 KiB and 1 MiB; memstore Δ = 0 on every
   rejection; max stored V = L − 31": TS last accepted 65,505, first rejected 65,506; TM and TSITE 1,048,545 /
   1,048,546; every rejected put Δ 0, every accepted Δ V + 27; max stored 65,505 / 1,048,545 [observed:
   `analyze_unit.out`, `readings.txt`]. B3g row 1, "`cs1m`: C, D, E all rejected; memstore, WAL and HFile bytes
   flat through C to E; max Val length = 1048545; `cs0` stores all 150 MB": 60 rejected, WAL Δ 0 B for C–E, HFile max
   1,048,545 and 40 cells, `cs0` 100 cells and 157,338,066 B [observed: `client-cs1m-*.log`, `wal.txt`,
   `hfile-cs1m-1.txt`, `hfile-cs0-1.txt`].
4. **Excluded rows** — Unit: "over-limit put succeeds / HFile value > L − 31" (**Refuted** row): no put with operand
   > L accepted, max stored = L − 31; "rejected but memstore Δ > 0" (**Refuted** row): Δ 0 on all 30 rejected puts and
   on the three rejected batches; "boundary shifted": operand = L accepted, L + 1 rejected, the message S = V + 31;
   "T_site unlimited / T_over 1 MiB": TSITE rejects at 1 MiB + 1, TOVER stores 2 MiB; "client message": the text is
   the server's `Cell[…] with size … exceeds limit` with the `RSRpcServices.checkCellSizeLimit` frame; "Append
   beyond L": rejected at S = 1,228,831; "T0 also rejects": T0 stored all 25 + 4. Cluster: "stores a cell > 1048545"
   (**Refuted**): 0 readable and HFile max 1,048,545 in `cs1m`/`csalt`; "rejects but grows" (**Refuted**): WAL Δ 0 B,
   HFile cell count = accepted; "`cs0` flat or rejecting": all accepted; "`cs4m` rejects D or E": all accepted;
   "online alter differs": `csalt` identical to `cs1m` (same counts, same HFile bytes); heap row not measured
   (optional, A6) [observed: `analyze_unit.out`, `analyze_cluster.out` and the files they cite].
5. **Observed vs. inferred** — the conclusion rests on observed byte counters (memstore data size, `du -sb`, HFile
   stats, Get readback). Inferred: (a) the WAL Δ of 0 B shows no rejected byte reached the WAL — inferred from the
   WAL being synced before a put returns (accepted classes moved it by ≥ N(V + 27) within 2 s of the client exit);
   (b) the transient RPC buffer of a rejected request is not retained — not measured (named gap, as filed).
6. **Deviations and gaps** — the knob-value set was extended (default phase, A5) and the batch prediction corrected
   from source before the freeze (A3); no deviation after the freeze. Not observable: the transient request buffer
   (bounded by `hbase.ipc.max.request.size`, outside this key).
7. **Core question** — Usage follows the constraint: the largest stored cell is exactly L − 31 B of value (operand L)
   for every finite L tried (64 KiB, 1 MiB table/site/alter, 10 MiB default), and rises to the largest written cell
   when L = 0 or L is above it (parts 3, 4). A rejected cell adds 0 B to the memstore, WAL and HFiles (parts 3, 5).
   So the key **caps the per-cell memory and disk use**; it does not bound the aggregate (N cells ≤ L still use N × L,
   as the 157 MB controls show).

**Conclusion (one line):** unit B2g row 1 and cluster B3g row 1 — **confirmed** (caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit/org.…TestCellSizeLimitVerification.txt` (1/0/0), START/TABLE lines; `cluster/site-*.txt` (1048576, 4194304, 0, absent), `wait-log-p1..p4.json` (15.54/12.53/12.53/13.03 s), `leftovers.json` clean, `cluster-run.out` (`-Xmx2G`, `-XX:+UseG1GC` × 4). |
| 2. Readings | yes | TM FLUSH line (15,360,171 before flush, 14,755,395 store file) and ROW lines; `memstore.txt` i=12 values 31,457,740 / 157,287,880 / 188,745,148 recomputed as Σ 20(V + 27) (+ 3(V + 27) for F). |
| 3. Matched row | yes | PUT lines r0010/r0015 of TS and TM (operand 65536 accepted Δ 65,532; 65537 rejected Δ 0); `client-cs1m-C.log` text `with size 1048577 exceeds limit of 1048576 bytes`; `wal.txt` C–E before = after = 31,476,346 B (sum); `hfile-cs1m-1.txt` max 1048545 count 40. |
| 4. Excluded rows | yes | `analyze_unit.out` / `analyze_cluster.out`: 0 FAIL, FLAGS none; `client-csalt-*.log` equals `cs1m`; `client-csdef-G.log` size 10485761 > 10485760; `rs-cellsize-lines.txt` 123 RSRpcServices DEBUG lines, none from HRegion in the cluster. |
| 5. Observed vs. inferred | yes | Inference (a) checked: accepted classes in the same phase moved the WAL by 10.49 MB within the 2 s settle (`wal.txt`). (b) is the as-filed gap. |
| 6. Deviations and gaps | yes | `FREEZE.txt` precedes the first reading (06:58:24 vs 06:59:06 UTC); no script changed after the freeze (`analysis-scripts-at-freeze.sha256` equals the files used; node copies md5-checked before the chain). |
| 7. Core question | yes | Ceiling follows the knob (4 finite values, 3 setting paths) and the disallow branch's own text and DEBUG line are present; controls move every instrument. |

### 5.2 Run 2?

**No** — 2026-12-10. Every part holds on observed byte counters; the result confirms the estimate without a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested (B1):** with `hbase.server.keyvalue.maxsize = L > 0`, a client write whose cell has
`estimatedSerializedSizeOf` > L is rejected and adds zero bytes to the memstore, WAL and HFiles; every accepted cell
is ≤ L (largest value L − 31 for R = 5, F = Q = 1); with L ≤ 0 the same writes are stored.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1 | caps | run 1 + self-check | 2026-12-10 |
| Cluster | **Confirmed** — B3g row 1 | caps | run 1 + self-check | 2026-12-10 |

**Feedback filed:** the case file's section D (in `case-amended.md`, for the coordinator to file) with the verdicts,
the class and two stage-3 notes (batch prediction wrong from source, A3; the default value was missing, A5).
Strict class = lenient class = true positive; no owner call; no design change after a reading.
