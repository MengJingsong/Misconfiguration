# hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous — stage-4 results  <!-- file: results/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous.md -->

> **Case:** [`hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous.md) (queue order 60)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-08; run 2 not done)
>
> **Outcome class:** true positive — stage-3 estimate `positive`, both tiers Confirmed — caps: the HMaster's fatal-report buffer kept exactly floor(C/E) messages, oldest evicted first, at every C, and the master's live heap grew by count × 1,000,104 B (≤ C) under a 400 MB flood, while the 1 GiB control kept all 400 (+400.3 MB).
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means B2f and B2g (unit) and B3f and B3g
> (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback section is its section D.

Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md).
Raw excerpts: [`hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous/run1/`](hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous/run1/)
(written `run1/<file>` below). Harness: [`../harness/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous/`](../harness/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous/)
(written `harness/<file>` below).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository commit `1084d7886` (HEAD at the start; HEAD `8275cbdc9` at the freeze, the case file unchanged), sha256 `c5faee29362106fa0a901b5ff7103210bfa514f5643c608aa8ef8e1ec7490a75`. After the audit's amendments A1–A8 (2026-12-08, before any run-1 reading): **frozen sha256 `f978c8ddfce956420daa245d21252c0c59eaedb40fc9af2aa7a4db79ee097c35`** (`run1/case-amended.FROZEN.md`; `run1/FREEZE.txt`: 2026-12-08 22:50:06 EST = 20:50:06 MST, epoch 1796788206). First run-1 reading: unit start 20:50:18 MST (`run1/unit/unit-run.log`) |
| **Harness** | `harness/`: `TestRsFatalsBufferBound.java` (unit Part 1), `TestRsFatalsKeyThroughMaster.java` (unit Part 2), `unit-run.sh`, `RsFatalFlood.java` (sender), `cluster-run.sh`, `parse_dump.py`, `run-all.sh` (run-1 chain), `analyze_unit.py`, `analyze_cluster.py`, `known_answer_unit.py`, `known_answer_cluster.py`, `known_answer_dump.py`, `known-answer.tar.gz` (inputs), `measure-lib.version`, `amend.py` (writes A1–A8). Not committed by this session (the coordinator files them) |
| **Tiers and values** | Unit (B2): `maxSizeBytes` = 10,240 B, 1,048,576 B (the key's default) and 64 MiB with 200,000 × 1000-B adds; a 70 MiB single message; 1000 × '日' messages into 1 MiB; an uncapped list control; Part 2 sets the key to 4 MiB in a mini cluster and sends 20 × 1 MB reports through `MasterRpcServices.reportRSFatalError`. Cluster (B3): key unset (1 MiB default), 64 MiB, 256 MiB, 1 GiB (control); 400 × 1,000,000-B reports sent to a live HMaster over RPC |
| **Audit bottom line** | **Ready after amendments** (A1–A8), 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: HMaster heap retained by `rsFatals` (estimated as UTF-8 length + 100 per message) |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | B2b: 10 KiB / 1 MiB (default) / 64 MiB; B3b: unset / 64 MiB / 256 MiB / 1 GiB |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → amended | B2d used `MemoryMXBean` after `System.gc()` (TLAB error of MBs) and B3d a JMX heap: A2/A6 use the measure-lib live histogram (Total, `[B`, `LogMessage` instances); `usage` itself has no metric on the master (named in B3d) |
| A. Core question | usage driven to the limit and past it | Met | unit 220 MB offered vs 64 MiB; cluster 400 MB vs 64/256 MiB, under the 1 GiB control |
| B. Logic | each step says what it establishes | Met | B2g/B3g tables, B2h/B3h controls |
| B. Logic | prediction stated in numbers or a clear relation | Partly → amended | counts exact; heap "± 5 MB" / "± ~20 MB" and no warm-up: A3/A7 set exact heap bands from a trace of every retained copy, with stated allowances |
| B. Logic | every plausible outcome has a conclusions row | Partly → amended | no row for a missing/malformed reading or a missed side band: A4/A8 |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | retained count/heap follow C; the eviction is seen directly (oldest indices gone, contiguous newest range in `/dump` and by reflection) |
| B. Logic | alternative explanations and their controls | Met | uncapped control (d) and 1 GiB arm (instrument sees growth), `/conf` check (key applied), Part 2 (key → HMaster wiring), (b)/(c) edge cases |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2f/B3f |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → amended | `mvn install` and assembly from source not allowed on these nodes; sender classpath; stop commands (A1, A5) |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → amended | the filed `/dump` grep also counts the page's log tail, and the filed WARN-line check cannot match (A6); schedule fixed (A6) |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | B3a listing; pc85 has the setup build |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | unit ≤ 210 MB live in a 2200 MB JVM; cluster ≤ 400 MB in a 2 GB master; < 10 s per flood |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `MemoryBoundedLogMessageBuffer.java:38-62, 99-108`, `HMaster.java:353, 499-500, 725, 3270`, `MasterRpcServices.java:619-627`, `MasterDumpServlet.java:99-101`, `MonitoredRPCHandlerImpl.java:188-224`, `RpcServer.java:440-442`, `conf/log4j2.properties:54` checked in `~/hbase-2.6.7` |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Unit build/run without `mvn install`; exact surefire command; two classes in the `monitoring` package; no `-DargLine` | A1 (2026-12-08, pre-freeze) | install from a case copy is forbidden; Part 2 needs package-private accessors |
| 2 | TLAB-free live-heap instrument (measure-lib), discarded warm-up arm, readings before assertions, FIFO by reflection | A2 | lessons of orders 7, 16, 26 |
| 3 | Trace every retained copy and band heap exactly (1,064 B per 1000-B message; 1,040 B per control entry) with a stated 1 MiB allowance | A3 | the filed "± 5 MB" bands were loose; the filed control figure used the wrong per-entry size |
| 4 | Exhaustive B2g rows applied by a frozen script | A4 | analysis-script freeze rule |
| 5 | Cluster from the setup distribution copy, fresh `hbase-site.xml` and data per arm, master heap/GC/NMT flags, internal classpath for the sender, ordered stop with `wait-exit` | A5 | runnable as written on these nodes |
| 6 | Warm-up report, fixed schedule, section-bounded `/dump` parse, corrected WARN-line count (`%.1000m` keeps the last 1000 chars) | A6 | the filed grep would count the log tail; the filed WARN check reads 0 |
| 7 | Exact cluster predictions by replaying `add`, retained-copy trace on the master, Δ`[B` ± 4 MiB and Δ Total ± 8 MiB | A7 | "± ~20 MB" replaced by allowances ≥ 16 × the instcheck residual |
| 8 | Validity checks and B3g rows applied by a frozen script | A8 | analysis-script freeze rule |
| 9 | Say in A2 that the estimate overstates real heap by 36 B per message (100 vs 64 B overhead, compressed oops) | left for stage 3 (confirmed in §8) | does not change the claim |

**Analysis scripts at freeze** (sha256 also in `run1/FREEZE.txt`; known-answer outputs `run1/known-answer-results.txt`, inputs `harness/known-answer.tar.gz`):

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `harness/analyze_unit.py` | `1d01de871617b3174ad0330ed5e97152c6788c7feddd9d11598eef6158c48201` | `unit/` pass → Confirmed / Confirmed; overshoot (61,009 kept, usage > C) → Refuted / Refuted; heap over cap (Δ Total = C + 5 MiB) → Refuted / Refuted; key ignored (Part 2 keeps 1 × 1,000,140) → Refuted / Refuted; Part 2 file missing → Not confirmed / same; malformed `READING LIVE` (rc=1) → Not confirmed / same; control flat → Not confirmed / same; FIFO off → Partial / Partial (an echoed non-`READING` line with `count=99` is in every input and ignored). Real pre-freeze instcheck (caps 20,000 / 2 MiB / 32 MiB, N = 100,000, Part 2 at 3 MiB; `O60_IC=1`) → Confirmed / Confirmed (`run1/prefreeze/unit/analyze_unit-instcheck.txt`) |
| `harness/analyze_cluster.py` | `b8477a3be0692fdcfb2cae0b08f8a915d50229934dd17a5259074dd92c88bdcd` | `cluster/` (each a mutated copy of the real instcheck) pass → Confirmed / Confirmed; overshoot (40 kept at 32 MiB) → Refuted / Refuted; key not applied (32 MiB arm keeps 101 like the control) → Refuted / Refuted; heap over cap (default arm Δ Total = 10 MiB) → Refuted / Refuted; held reading missing → Not confirmed / same; held reading a Python traceback (all-NA) → Not confirmed / same; sender errors → Not confirmed / same; control flat → Not confirmed / same; FIFO gap → Partial / Partial (an echoed `echo: FLOOD sent=7` line in every sender log is ignored). Real pre-freeze instcheck IC1 (default, 50 reports) + IC2 (32 MiB, 100) + IC3 (1 GiB, 100) → Confirmed / Confirmed (`run1/prefreeze/cluster/analyze_cluster-instcheck.txt`); each band checked by hand against the file it reads |
| `harness/parse_dump.py` (instrument-side parser) | `8d545bf694c6be7bfba4e871c71634a69802ae44c381e37a366097a1bad68fb4` | `dump/` normal (2 flood + 1 warm-up in the section, WARN echoes in the Logs tail) → 2/1, 98..99 contiguous / same; empty buffer → 0, NA / same; section missing (HTTP 500) → missing / same; gap → contiguous=no / same; unclosed → section_closed=no / same. Real pages: IC1 1 (49), IC2 33 (67..99), IC3 100 + warm-up (0..99) |
| `harness/known_answer_unit.py`, `known_answer_cluster.py`, `known_answer_dump.py` | `79af736a…ea85`, `7654c277…d561`, `41687831…be2` | generators of the inputs above (`KA-UNIT ALL OK`, `KA-CLUSTER ALL OK`, `KA-DUMP ALL OK`) |
| Run scripts `unit-run.sh`, `cluster-run.sh`, `RsFatalFlood.java`, `TestRsFatalsBufferBound.java`, `TestRsFatalsKeyThroughMaster.java` | `34ab2720…0a4d`, `d50ff541…369d`, `d4788c48…cae`, `2ef42d6b…5b7`, `6ca40e99…fa8` | `cluster-run.sh` changed once after the instcheck and before the freeze (A6, the WARN-count grep); the fixed grep was re-run on the three instcheck master logs (50 / 100 / 100; the filed grep's 0 is kept as `warn-count.txt.orig-grep`). No script changed after the freeze |

Measure-lib `jvm.py` sha256 `7905186297cf…ab287` (`harness/measure-lib.version`); functions used: `live-heap` (histogram Total and per-class bytes/instances after GC.run + run_finalization; byte-exact, TLAB-free), `direct` (BufferPool + NMT Internal; recorded only), `ready`, `wait-log`, `wait-exit`, `leftovers`.

**Agreement criteria:** not filled (no run 2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08 (node clock MST; pc63 EST; HBase logs UTC) |
| Node | `pc85` (CloudLab `node1.jason92-330682`), 32 cores, 125 GiB RAM, under node lock `jingsong-hbase-s4 o60` |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Apache Maven 3.6.3 (online), `-Dhadoop.profile=3.0` (Ant not used) |
| Local source copy | `copy-source.sh pc85:$RUN/src` from the repository's `systems/hbase/source` (rel/2.6.7) at commit `1084d7886` (`run1/copy-source.log`); distribution: copy of the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` (setup build) |
| Case-file commit / harness commit | `1084d7886` (unchanged at `8275cbdc9`) / not committed (coordinator files `harness/`) |
| JVMs | unit: surefire `-Xmx2200m -enableassertions`, Parallel GC, compressed oops; cluster master: `-Xms2g -Xmx2g`, CMS (bin/hbase default on JDK 8), compressed oops, NMT summary (`run1/run-all.out`: `MaxHeapSize=2147483648 +UseCompressedOops +UseConcMarkSweepGC`); RegionServer and ZooKeeper `HBASE_HEAPSIZE=1G` |
| Storage for node data | `/mydata` (local, 753 GB) |
| Full logs | `pc85:/mydata/jingsong-s4-hbase/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-run1/` (`unit/{instcheck,run1}/`, `cluster/{instcheck,run1}/<arm>/` with gzipped daemon logs and the master GC log, `run-all.out`); trimmed to 3.7 MB |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| — | pre-freeze instcheck | B3e step 5 | The filed check "400 WARN lines `reported a fatal error`" cannot match: `%.1000m` keeps the last 1000 characters, so a 1 MB report's WARN line holds only its `x` tail (0 of 50 counted) | count `WARN … master.MasterRpcServices:` lines whose message starts with 100 `x` (A6) | applied before the freeze, 2026-12-08 (not a run-1 defect) | A6 in `case-amended.md` (not committed by this session) |

Run 1 had no defect: every step ran as written.

## 4. Run 1

**Scope:** both tiers, every value of A1–A8. **Command log:** `run1/run-all.out` (chain), `run1/unit/unit-run.log`,
cluster per arm `run1/cluster/<arm>/`.

### 4.1 Readings

**Unit tier** (surefire: `TestRsFatalsBufferBound` Tests run 7, Failures 0, Errors 0; `TestRsFatalsKeyThroughMaster` 1/0/0 — `run1/unit/*.txt`; all bands from `run1/unit/analyze_unit-run1.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| (a) C = 10,240: count / usage / max usage | 9 / 9,900 / 9,900 (pred. 9 / 9,900 / ≤ C); retained 00199991…00199999; Δ LogMessage 9; Δ Total 9,688 B (pred. 9,576 ± 1 MiB) | `run1/unit/readings-TestRsFatalsBufferBound.txt` |
| (a) C = 1,048,576: count / usage / max usage | 953 / 1,048,300 / 1,048,300; retained 00199047…00199999; Δ LogMessage 953; Δ`[B` 968,248 (pred. 968,248); Δ Total 1,014,104 (pred. 1,013,992) | same |
| (a) C = 67,108,864: count / usage / max usage | 61,008 / 67,108,800 / 67,108,800; usage after fill never ≤ C − 1100; retained 00138992…00199999; Δ LogMessage 61,008; Δ`[B` 61,984,128 (pred. 61,984,128); **Δ Total 64,912,624 B** (pred. 64,912,512 ± 1 MiB; ≤ C) | same |
| (b) 73,400,320-B single message into 64 MiB | count 0, usage 0, Δ LogMessage 0, Δ Total 6,960 B | same |
| (c) 3000-B UTF-8 messages into 1 MiB | 3000 B each; count 338, usage 1,047,800, max 1,047,800; Δ Total 1,035,696 (pred. 1,035,632) | same |
| (d) uncapped list control | 200,000 entries; **Δ Total 208,000,128 B** (pred. 208,000,000 ± 1 MiB) | same |
| (e) `maxSizeBytes = 0` (recorded only) | `IllegalArgumentException` | same |
| Part 2, key = 4,194,304 in the mini cluster | master conf 4194304; buffer empty before; after 20 reports: count 4, usage 4,000,560, max 4,000,560; retained 00000016…00000019, 1,000,040 B each | `run1/unit/readings-TestRsFatalsKeyThroughMaster.txt` |
| Frozen analysis | 41 bands PASS, 0 FAIL, 0 NA → **VERDICT Confirmed** | `run1/unit/analyze_unit-run1.txt` |

**Cluster tier** — 400 × 1,000,000-B reports per arm, all sent (`sent=400 errors=0`, rc 0), 400 flood WARN lines in each master log, the warm-up `LogMessage` alone at baseline (`run1/cluster/analyze_cluster-run1.txt`):

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| unset (1,048,576) | C1 | `/conf` key; held `LogMessage`; `/dump` flood/warm-up, indices | absent; **1** (pred. 1); 1 / 0, 399…399 | `run1/cluster/C1/{conf.xml,live-held.json,dump-summary.txt}` |
| unset | C1 | Δ`[B`; Δ live Total | +1,106,928 (pred. 999,992 ± 4 MiB); **+1,279,536** (pred. 999,992 ± 8 MiB) | `run1/cluster/C1/live-{base,held}.json` |
| 67,108,864 | C2 | `/conf`; held `LogMessage`; `/dump` | 67108864; **67** (pred. 67); 67 / 0, 333…399 contiguous | `run1/cluster/C2/…` |
| 67,108,864 | C2 | Δ`[B`; Δ live Total | +67,110,624 (pred. 67,003,688); **+67,280,312** (pred. 67,006,856; C = 67,108,864) | `run1/cluster/C2/live-{base,held}.json` |
| 268,435,456 | C3 | `/conf`; held `LogMessage`; `/dump` | 268435456; **268** (pred. 268); 268 / 0, 132…399 contiguous | `run1/cluster/C3/…` |
| 268,435,456 | C3 | Δ`[B`; Δ live Total | +268,121,880 (pred. 268,014,944); **+268,302,648** (pred. 268,027,760; C = 268,435,456) | `run1/cluster/C3/live-{base,held}.json` |
| 1,073,741,824 | C4 (control) | `/conf`; held `LogMessage`; `/dump` | 1073741824; **401** (pred. 401 = 400 + warm-up); 400 / 1, 0…399 contiguous | `run1/cluster/C4/…` |
| 1,073,741,824 | C4 (control) | Δ`[B`; Δ live Total | +400,129,336 (pred. 400,022,400); **+400,318,424** (pred. 400,041,600) | `run1/cluster/C4/live-{base,held}.json` |
| all | recorded only | Δ`[C` / Δ`String`; pre→base drift; NMT Internal warm → held | +134 to +139 KB / +6 to +8 KB; +93 to +145 KB; 23.1 → 35.8 MB in C1 and C4 alike (pooled Netty request frames, not heap) | `run1/cluster/<arm>/live-pre.json`, `direct-{warm,held}.json` |
| Frozen analysis | — | 40 bands | 40 PASS; control grows; **VERDICT Confirmed** | `run1/cluster/analyze_cluster-run1.txt` |

### 4.2 Conclusion and logic

1. **Validity** — Unit: all 7 + 1 tests ran (surefire counts 7/0/0 and 1/0/0), every `READING LIVE` line has rc 0 and a
   histogram Total, the warm-up readings came first [observed: `run1/unit/readings-TestRsFatalsBufferBound.txt`,
   `run1/unit/*.txt`]. The limit was reached in every arm: 200,000 adds against at most 61,008 kept, and 20 reports
   against 4 kept [observed: same]. Part 2's master read the key (conf=4194304) [observed:
   `run1/unit/readings-TestRsFatalsKeyThroughMaster.txt`]. Cluster: every arm's `/conf` showed the value (absent for
   the default), all 400 reports were accepted (`FLOOD sent=400 errors=0`, rc 0), the master logged 400 flood WARN
   lines, and the baseline held exactly the warm-up message [observed: `run1/cluster/<arm>/{conf.xml,sender.log,sender.rc,warn-count.txt,live-base.json}`];
   400 MB offered is 6× C2, 1.5× C3 and below C4. The master ran with the planned heap and GC [observed: `run1/run-all.out`].
   The run is valid.
2. **Readings** — Nothing unusual. The cluster residuals over the formula were +107 to +114 KB on Δ`[B` and +250 to
   +280 KB on Δ Total in every arm, the same as in the pre-freeze instcheck and independent of how many messages were
   kept (1 to 401) [observed: `run1/cluster/analyze_cluster-run1.txt`, `run1/prefreeze/cluster/analyze_cluster-instcheck.txt`];
   the unit residuals were 0 to 7 KB [observed: `run1/unit/analyze_unit-run1.txt`].
3. **Matched row** — B2g "Counts and `usage` exactly as in B2f; `usage <= cap` at every step — the mechanism works
   as traced" together with "Heap delta for the 64 MiB cap ≈ 65 MB while the control grows ≈ 213 MB [A3: 208 MB] — the
   cap bounds real retained heap" and "Part 2 retains 4 messages / 4,000,560 — the key reaches the buffer through
   `HMaster`": 9/953/61,008 kept with usage = count × 1100 and max usage ≤ C; Δ Total 64,912,624 B ≤ 67,108,864 vs the
   control's 208,000,128 B; Part 2 4 / 4,000,560 [observed: `run1/unit/analyze_unit-run1.txt`]. B3g "Instance counts 1 /
   67 / 268 / 400 [A7: 401 with the warm-up], with heap deltas tracking them — the key caps the master's retained heap
   for this buffer" and "Control retains 400 / ≈ 400 MB but a binding cap retains ≈ C — the cap binds as predicted, and the
   instrument can see unbounded growth": `LogMessage` 1 / 67 / 268 / 401, Δ Total 1.28 / 67.28 / 268.30 / 400.32 MB
   [observed: `run1/cluster/analyze_cluster-run1.txt`]. The disallow branch fired directly: the oldest reports are gone
   and the newest k are kept contiguously (`/dump` 399, 333…399, 132…399; unit 00138992…00199999) [observed:
   `run1/cluster/<arm>/dump-summary.txt`, unit readings].
4. **Excluded rows** — "usage > cap after add, or retained count > floor(cap/E)" (Refuted): max usage ≤ C in every unit
   arm and counts equal floor(C/E); cluster counts equal the replay (never more) [observed: both analyses]. "Heap delta
   for 64 MiB clearly > 67.1 MB + noise" (Refuted): 64.91 MB unit, 67.28 MB cluster at C2 — the cluster value is
   171 KB above C, inside the frozen allowance and explained by the constant +250–280 KB master residual seen in every
   arm (also at C1 where k = 1), not by the buffer (its `[B` alone is 67,110,624 − 67,003,688 = +107 KB over the formula,
   as in every arm) [observed: `run1/cluster/C2/live-{base,held}.json`, `run1/cluster/C1/…`]. "Part 2 retains 1
   message" (key ignored, Refuted): it kept 4. "64/256 MiB retain the same as the 1 GiB control" (Refuted): 67 and 268 vs
   401. "Control does not grow / sender failed" (Not confirmed): control +208 MB (unit) and +400.3 MB (cluster), sender
   0 errors. "Control (d) does not grow ≫ 64 MB" (instrument blind): it grew 208 MB.
5. **Observed vs. inferred** — The conclusion rests on observed counts and histogram deltas. Inferred: (i) that the
   ~+250 KB cluster residual over the formula is master background state unrelated to the buffer [inferred: it is the
   same in all arms and in the instcheck, independent of k]; (ii) that `usage` on the cluster equals count × E [inferred:
   no metric; the exact count with equal-sized messages fixes it, and the unit tier read `usage` directly].
6. **Deviations and gaps** — None from the frozen runbook. The optional `kill -9` realism check was not run (A8). The
   unit tier reads the heap with compressed oops only (both JVMs < 32 GB); with uncompressed oops the estimate could be
   up to 3 B per message short (A2 of the case), not tested.
7. **Core question** — Yes. The key caps the HMaster's retained heap for the RegionServer fatal-report buffer: in both
   tiers the number of retained messages is exactly floor(C/E) and the real live heap they hold is count × (length + 64)
   ≤ C (parts 1, 3), it follows C (1 / 67 / 268 messages for 1 / 64 / 256 MiB, ratio 268/67 = 4.0), and the same
   workload under a non-binding cap or no cap grows without that bound (400.3 MB, 208 MB) (parts 3, 4). The disallow
   branch (eviction of the oldest) is seen directly (part 3).

**Conclusion (one line):** unit B2g "counts and usage exactly as in B2f … the cap bounds real retained heap … the key
reaches the buffer through HMaster" — confirmed; cluster B3g "instance counts 1 / 67 / 268 / 400 (+ warm-up) with heap
deltas tracking them; control retains 400 / ≈ 400 MB" — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/org.apache.hadoop.hbase.monitoring.TestRsFatals*.txt` (Tests run 7 / 1, Failures 0, Errors 0), every `READING LIVE` line (rc=0); `run1/cluster/C1–C4/sender.log` (`FLOOD sent=400 errors=0`), `sender.rc` (0), `warn-count.txt` (400), `conf.xml` (key value 67108864 / 268435456 / 1073741824, absent in C1), `live-base.json` (`LogMessage` 1 in all four); `run1/run-all.out` (heap flags); freeze epoch 1796788206 < first reading 1796788218 (`run1/FREEZE.txt`, `run1/unit/unit-run.log`) |
| 2. Readings | yes | Recomputed the residuals from `live-{base,held}.json`: Δ`[B` − k·1,000,056 = +106,936 / +106,936 / +106,936 / +106,936 (C1–C4, after the warm-up term), Δ Total − formula +279,544 / +273,456 / +274,888 / +276,824; instcheck +107–114 KB / +244–253 KB (`run1/prefreeze/cluster/`) |
| 3. Matched row | yes | Re-read `run1/unit/readings-*.txt` (counts 9 / 953 / 61,008, usage, first/last indices, Part 2 4 / 4,000,560 / 16…19) and `run1/cluster/<arm>/live-held.json` (`LogMessage` 1 / 67 / 268 / 401) and `dump-summary.txt` (1 / 67 / 268 / 400 + 1 warm-up; min 399 / 333 / 132 / 0, contiguous) |
| 4. Excluded rows | yes | Each refuting row checked against the same files; C2 Δ Total 67,280,312 vs C = 67,108,864 is +171 KB, inside the frozen H2 band (± 8 MiB) and equal to the constant master residual; the buffer's own `[B` is within 107 KB of k × 1,000,056 |
| 5. Observed vs. inferred | yes | Both inferences are supported by observed constancy across arms (residual) and by the unit tier's direct `usage` reading; neither carries the verdict, which rests on the observed counts and heap deltas |
| 6. Deviations and gaps | yes | `run1/run-all.out` and `harness/` hashes in `run1/FREEZE.txt` match the scripts on the node (`sha256sum` before the run); no step skipped except the optional `kill -9` check |
| 7. Core question | yes | The answer follows the audited logic (B1 → B2f/B3f counts and heap → B2g/B3g rows); both tiers settle with Confirmed |

### 5.2 Run 2?

**No** — 2026-12-08. The conclusion rests on observed, exact counts and byte-exact histogram deltas in two tiers that
agree; no part of §5.1 is open, and the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; both tiers settle with Confirmed).

**Claim tested (B1):** after any sequence of fatal-error reports the HMaster's `rsFatals` buffer holds at most
floor(C/E) messages, its estimated usage is ≤ C, and the heap it really retains is ≤ C (about count × (len + 64));
raising C raises the retained bytes proportionally until all messages fit. "Confirmed" below means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps**: counts and `usage` exactly as in B2f (9 / 953 / 61,008; usage ≤ C after every add); 64 MiB cap holds 64,912,624 B live vs 208,000,128 B for the uncapped control; Part 2 (key 4 MiB through `HMaster`) keeps 4 / 4,000,560 | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps**: `LogMessage` 1 / 67 / 268 / 401 (default / 64 MiB / 256 MiB / 1 GiB + warm-up), oldest evicted first; master live heap +1.28 / +67.28 / +268.30 / +400.32 MB, binding caps at count × 1,000,104 B + 0.27 MB constant background | caps | run 1 + self-check | 2026-12-08 |

**Findings beyond the verdict.**
- The shipped `conf/log4j2.properties` pattern `%.1000m` keeps the **last** 1000 characters of a message (log4j's
  precision truncates from the left). For a RegionServer fatal report longer than 1000 characters (a long abort stack
  trace) the master's WARN line therefore loses the head `<server> reported a fatal error:` and the start of the
  trace: the master log does not say which server aborted; only `/dump` (this buffer) does. Seen in every cluster arm
  (`run1/cluster/<arm>/master-warn-excerpt.txt`: `master.MasterRpcServices: xxxx…`). Doc/upstream candidate.
- `MasterRpcServices.reportRSFatalError` accepts a report from any RPC client with any server name (a non-RegionServer
  client with `fake-rs,16020,1` was accepted 400 times; no security configured). With a FIFO buffer this lets any
  client evict genuine abort reports: the cap bounds memory, but not the loss of evidence.
- The estimate (UTF-8 length + 100) overstates the real retained heap per message by 36 B with compressed oops
  (1,000,104 B real vs 1,000,140 B estimated per 1 MB report; 1,064 vs 1,100 per 1000-B message, measured byte-exact),
  so the cap is conservative for real heap.
- Reports run on the master's priority handlers (`RpcServer.priority.RWQ.Fifo.read.handler`), and their 1 MB request
  frames sit in pooled Netty direct memory (NMT Internal +12.6 MB after 400 reports in every arm, recorded only), not
  in the heap the key caps.
- The key has no `hbase-default.xml` entry and is read once in the `HMaster` constructor (no online update), as the case
  file says; doc candidate.

**Feedback filed:** the case file's section D is filled in `case-amended.md` (2026-12-08); the coordinator commits it
with A1–A8 (sha256 `f978c8dd…7c35` frozen; the file with section D differs only in section D).
