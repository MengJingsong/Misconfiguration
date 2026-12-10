# hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous — stage-4 results  <!-- file: results/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous.md -->

> **Case:** [`hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous.md) (queue order 79)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-10; no run 2)
>
> **Outcome class:** true positive — estimate positive, effect caps: unit Confirmed — caps (45/45 startup constructions accepted iff memstore-max% + 30 + F ≤ 100, the largest accepted memstore budget falling 0.70/0.60/0.50/0.40/0.30 of heap for F = 0/10/20/30/40; 25/25 tuner proposals applied iff 30 + Y% + F ≤ 100, final block-cache budget 0.50/0.50/0.50/0.40/0.30); cluster Confirmed — caps (8/8 RS boots: the boundary starts and one step over is refused with the reserve's exception for F = 0/10/20/30; R-F30 keeps a 614.4 MiB cache, logs 6 refusals in 30 s and retains +583.5 MiB of live heap after 800,000 random gets, while R-F0/F10/F20 reach 1024.0 MiB and +971.8–972.1 MiB; R-ctl1 819.2 MiB / +777.4 MiB). strict = lenient
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `2f931de80` at the start of this session (the case file was last changed in `3c7f88964`), sha256 `cf6705cb48905952ccee787939f1751ac2c2df043757dcd8893a2c3271bf1e1a`. After the audit's amendments A1–A9 (all 2026-12-10, before any reading of run 1): **frozen sha256 `08a1828f86a20ce4b285bb9aadbcca626b349365c8c330fd8aab9ca904820362`** ([`run1/case-amended.FROZEN.md`](hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous/run1/case-amended.FROZEN.md), read-only copy), frozen at 2026-12-10 02:31:49 EST (node0; 00:31:50 MST on pc82; daemon and surefire logs are UTC, 07:31:50), before any reading of run 1 ([`run1/FREEZE.txt`](hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous/run1/FREEZE.txt)). |
| **Harness** | [`../harness/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous/`](../harness/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous/): `TestHeapMemoryManager.java` (the pinned file + the probe, `O79Probe.snippet.java`), `unit-run.sh`; `cluster-run.sh`, `tuner/o79/FixedProposalTuner.java` (the case's tuner, as filed), `flush-compact.rb`, `compaction-state.rb`; `chain.sh`, `push.sh`; `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer.tar.xz`; `amend.py` + `amendments/A1–A9.md`, `freeze.sh`; `collect.sh` (copies run-1 files to node0, written during run 1, judges nothing); `measure-lib.version`. Not committed by this session (the coordinator files them). |
| **Tiers and values** | Unit (B2): `HeapMemoryManager` with the test stubs; free-heap key `0`, `(long)(H·0.105)`, unset, `(long)(H·0.305)`, `(long)(H·0.405)` → F = 0/10/20/30/40; Sweep A (startup, memstore max range X = 0.30…0.70, 45 constructions); Sweep B (runtime, a fixed-proposal tuner, block cache Y = 0.30…0.50, memstore 0.30). Cluster (B3): pseudo-distributed (ZooKeeper, master, RS JVMs; RS `-Xms2g -Xmx2g` G1), key `0` / `210m` / unset / `620m` → F = 0/10/20/30; Phase S: 8 RS boots at the boundary X = 0.70 − F/100 and one step over; Phase R: `FixedProposalTuner` proposing block cache 0.50 (R-F0/F10/F20/F30), 0.40 at F = 30 (R-ctl1), no tuner (R-base); 800,000 × 2,000 B rows, 800,000 random gets per case. |
| **Audit bottom line** | **Ready after amendments** (A1–A9) — 2026-12-10. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2, B1: RegionServer heap claimed by the global memstore and the L1 block-cache budgets; the check's operand is the reserve `minFreeHeapPercent`. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit: 5 values incl. unset (default 0.2) and `0`; cluster: 4 values incl. unset and `0` (B2b, B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A7) | As filed: `HeapMemoryUsage.used` after `GC.run` + `jstat` (TLAB/eden error, orders 16/26); amended to the TLAB-free live-heap histogram Total before and after the read (ΔT), next to the cache's own `blockCacheSize`. The unit tier reads the budgets only (stated in B2a: it tests the mechanism). |
| A. Core question | usage driven to the limit and past it | Met | Unit: X and Y cross `100 − F` for F ≥ 10/30; cluster: Phase S one step over the boundary for every F; Phase R data 1.7 GB > the largest capacity 1 GiB (evictions banded, A8 CR4). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A3, A8) | Exact accept/refuse tables were given; "≈ 970–1024 MiB", "≥ 5", "≈ baseline + ~1 GB" became frozen bands with resolutions; the B3f `tuneOn=true` for an accepted Phase-S boot was wrong from source (degenerate block-cache range turns tuning off, `HeapMemoryManager.java:181-186`) and was corrected before the freeze (A8). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met (A4, A9) | Rows for over-limit accepted, in-limit refused, flat, tuner idle, control failure exist; A4/A9 add missing/NA rows and a literal mapping. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Unit: refusal exception text (`:248`) and `calls − applied` per (F, Y) + the `:382` log lines; cluster: the startup exception / `startup failed` lines and the `from HeapMemoryTuner exceeds` lines, with capacity following F. |
| B. Logic | alternative explanations and their controls | Met | F = 0/10 positive controls, R-ctl1 (refusal specific to the sum), R-base (workload fills a fixed LRU cap), alarm-line control, separate master conf, H read by JMX. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A1, A5, A6) | As filed: `-am install` and a source build into the shared `~/.m2`, `HBASE_REGIONSERVER_OPTS` with G1 while `bin/hbase` adds CMS when `HBASE_OPTS` is unset, an interface name the compiler cannot see (`HeapMemoryTuneObserver` is nested). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A6) | "repeat once if not plateaued for 2 min" replaced by the eviction band; window and reading points defined by log marks; load made one-region-per-split-free and compacted. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Probe and scripts written as step-1 work; pc82 has JDK 8, Maven 3.6.3, the built distribution and `~/.m2` 2.6.7. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit: no heap need. Cluster: 1.7 GB HFiles (≈ 27,000 64-KB blocks) vs ≤ 1 GiB cache; ~3.8 GB disk; RS 2 GiB + master/ZK/PE 1 GiB each on 125 GiB; ~4 min per R case. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `HeapMemoryManager.java:51, 114, 131-199, 233-255, 276-317, 319-412`, `MemorySizeUtil.java:63-64, 95-122, 131-155, 304-320`, `StorageSize.java:61-62`, `HConstants.java:1095, 1559-1561`, `LruBlockCache.java:133-141, 350-355, 357-380, 903-904` — as cited (checked in `~/hbase-2.6.7`, rel/2.6.7). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 | Per-case copy, `mvn -pl hbase-server test`, no install, no `-DargLine` | A1 (2026-12-10) | shared `~/.m2`; order 43 |
| R2 | Probe: per-(F, Y) calls/applied via a tune observer, exception text, output file, no asserts, counts after shutdown | A2 | direct disallow evidence; order 15 |
| R3 | Unit bands U1–U4 with resolutions | A3 | orders 26/28/30 |
| R4 | Unit verdict mapping incl. missing/NA | A4 | every outcome needs a row |
| R5 | Node distribution copy; `HBASE_OPTS` set to G1; tuner jar in `lib/` compiled against the internal classpath; per-boot conf/log dirs; non-default ports | A5 | environment.md §4; orders 46, 66, 70 |
| R6 | Exact sequence with completion conditions; split policy disabled + major compaction after the load; discarded warm-up histogram | A6 | orders 5–7, 33 |
| R7 | measure-lib `jmx`/`poll`/`live-heap`; retained-copy trace and allowance | A7 | orders 16/26; Hadoop batch lesson |
| R8 | Cluster bands C0, CS1–CS2, CR0–CR6; Phase-S `tuneOn` prediction corrected from source; side observations recorded only | A8 | orders 26/28/30 |
| R9 | Cluster verdict mapping incl. missing/NA | A9 | every outcome needs a row |
| R10 | (stage 3) B2a/B3a portability: `-am install`, source build, G1 only in `HBASE_REGIONSERVER_OPTS`, unqualified nested interface; B3f `tuneOn=true` with a degenerate block-cache range | left for stage 3 (section D) | runbook portability |

**Agreement criteria** — not filled (no run 2).

### 1.2 Analysis scripts at freeze

Written and tested before the freeze (2026-12-10); sha256 from `run1/analysis-scripts-at-freeze.sha256`. Known-answer
inputs: `harness/known-answer.tar.xz` (built by `known_answer.py` from the real instcheck outputs), results
`run1/known-answer-results.txt` (**20/20 MATCH**).

| File | sha256 | Known-answer inputs → expected / actual verdict | Real pre-freeze run (end to end) |
|---|---|---|---|
| `analyze_unit.py` | `27a35d50c24f38e9559e38a8baeee42c7ff66453db7eb8873a309baabfed58a3` | `u-pass` → Confirmed / Confirmed; `u-refute-startup-over` (F20 X0.55 OK) → Refuted / Refuted; `u-refute-startup-in` (F30 X0.40 THROW) → Refuted / Refuted; `u-refute-runtime-over` (F40 Y0.35 applied) → Refuted / Refuted; `u-knob-not-landed` → Not / Not; `u-missing-line` → Not / Not; `u-malformed` → Not / Not; `u-tuner-no-calls` → Not / Not; `u-log-mismatch` (one `exceeds` line dropped) → Not / Not; `u-missing-file` → Not / Not | `run1/prefreeze/unit/` (the full probe, both sweeps): every line checked by hand against the probe source and the B2f tables; analyzer Confirmed (`run1/prefreeze/unit/analyze_unit.out`) |
| `analyze_cluster.py` | `37db12a8c15d2485cf2c69ebe57b0df19162ca879fd95aae942f342cab745b3a` | `c-pass` → Confirmed / Confirmed; `c-refute-over-starts` → Refuted / Refuted; `c-refute-boundary-refused` → Refuted / Refuted; `c-refute-f30-capacity` (1024 MiB) → Refuted / Refuted; `c-base-no-evictions` → Not / Not; `c-alarm` → Not / Not; `c-missing-cap` → Not / Not; `c-poll-all-na` → Not / Not; `c-malformed-heap` → Not / Not; `c-heap-out-of-band` → Not / Not | `run1/prefreeze/cluster/` (instcheck: S F=10 boundary + over, load, R-F30, R-F10): every band read by hand from where HBase writes it (RS log, `/jmx` Server bean by attach, histogram JSON); the first end-to-end run caught a parser bug before the freeze (`HeapMemoryUsage` max is a JSON key `HeapMemoryUsage.max`, not `max=`); analyzer then PASS on all present bands, the other arms reported missing (expected) (`run1/prefreeze/cluster/analyze_cluster.out`) |
| `known_answer.py` | `18db31508addf75e138c0abef6ed647e0af316d9e1c513dd42b7bd485a320ba0` | builds the inputs above; 20/20 MATCH | — |
| `TestHeapMemoryManager.java` (probe) | `c802c89335cc09bf70340945f3a1db9b9aa62c2808aaeb13db721ec469f7ebfe` | — | unit instcheck above |
| `unit-run.sh`, `cluster-run.sh`, `chain.sh`, `FixedProposalTuner.java`, `flush-compact.rb`, `compaction-state.rb`, `amend.py`, `push.sh` | see `run1/analysis-scripts-at-freeze.sha256` | — | `cluster-run.sh` changed once before the freeze (leftovers ignore list); the frozen versions ran run 1 unchanged |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`harness/measure-lib.version`) | library's own validation (README) | `jmx` (Server bean, Memory bean), `poll` (1 s; NA-safe), `live-heap` (Total exact for live objects), `direct` (attach warm-up), `wait-log`, `wait-port`, `wait-exit`, `http-jmx` (recorded only), `leftovers` |

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-10 (node0 EST 02:09 audit start, 02:31:49 freeze, run 1 02:31:55 – 03:08:58; node MST two hours earlier; daemon/surefire logs UTC 07:31–08:08) | not done |
| Node (CloudLab name and type) | `pc82` (`node1` of `jason92-326665`), 40 cores, 125 GiB RAM, under the node lock `jingsong-hbase-s4 o79` (taken and released by the coordinator) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | |
| Ant (`ant -version`) | n/a — Maven 3.6.3 (`-Dhadoop.profile=3.0`, online) | |
| Local source copy | `copy-source.sh` copy of the repository's `systems/hbase/source/` (rel/2.6.7) at repository HEAD `2f931de80`, in the run folder `src/` (probe added; nothing installed; deleted after the run) | |
| Case-file commit / harness commit | `3c7f88964` (case file as filed) / harness not committed (filed by the coordinator) | |
| Storage for node data | `/mydata` (local disk); cluster distribution: copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-08 on pc82) + `lib/o79-tuner.jar`; HBase root dir, WAL and ZooKeeper data on the local filesystem under the run folder | |
| Full logs (path, outside the repo) | `pc82:/mydata/jingsong-s4-hbase/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent-run1/` (`unit/{instcheck,main}/`, `cluster/{instcheck,main}/<boot or case>/` with `logs/` (gzipped), `chain/`) | |

JVMs: unit surefire JVM `-Xmx2200m -Xms1000m` (module default, Parallel GC; H = 2,051,014,656 B printed by the probe,
`run1/unit/readings.txt` `O79-ENV`). Cluster: RS `-Xms2g -Xmx2g -XX:+UseG1GC` (the RS command line also carries the
earlier `-Xmx1g` from `HBASE_HEAPSIZE`; the later `-Xmx2g` wins: JMX `HeapMemoryUsage.max` = 2,147,483,648 in all 10
live RS boots), master/ZooKeeper/PE client/shell `-Xmx1g`, all G1.

## 3. Runbook defects

None during run 1. The as-filed runbook problems (`-am install` / source build into the shared `~/.m2`, CMS added by
`bin/hbase` next to the RS's G1, the unqualified nested `HeapMemoryTuneObserver` in the A2 probe, and the B3f
`tuneOn=true` for an accepted Phase-S boot) were found in the audit or the pre-freeze instchecks and fixed before the
freeze (A1, A2, A5, A8). The instchecks ran the frozen scripts; `cluster-run.sh` changed once before the freeze (the
`leftovers` ignore list: two `until grep` loops of another session on pc82, not touched).

## 4. Run 1

**Scope:** both tiers, all values. Unit: 2026-12-10 02:31:55–02:35:11 EST (probe JVM 59.4 s, then the regression run).
Cluster: 02:35:11–03:08:58 EST (logs UTC 07:35–08:08): `setup`, 8 Phase-S boots, `load`, R-F0, R-F10, R-F20, R-F30,
R-ctl1, R-base, `stop`, one after the other (`chain.sh`). **Command log:** `hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous/run1/chain.log`,
`run1/unit/unit-run-run.log`, `run1/cluster/cluster-run.log`. Analyzer outputs (frozen scripts):
`run1/unit/analyze_unit.out`, `run1/cluster/analyze_cluster.out` (the RS log copies are gzipped in `run1/cluster/*/`).

### 4.1 Readings

**Unit tier** — `run1/unit/readings.txt`, `run1/unit/hmm-lines.txt` (H = 2,051,014,656 B).

| F (key) | Sweep A: memstore-max X accepted / refused (sum = X% + 30 + F) | Sweep B: Y applied (calls = applied) / refused (applied = 0) | final bcMax / msLimit | `exceeds` lines (log) | Bands |
|---|---|---|---|---|---|
| 0 (`0`) | 0.30–0.70 OK (sum ≤ 100) / none | 0.30–0.50, 2 = 2 each / none | 0.5000 / 0.3000 | 0 | U1–U4 PASS |
| 10 (`215356538`) | 0.30–0.60 / **0.65, 0.70 THROW** (105, 110) | 0.30–0.50 (sum 90 at 0.50) / none | 0.5000 / 0.3000 | 0 | PASS |
| 20 (unset → 0.2) | 0.30–0.50 / **0.55–0.70 THROW** | 0.30–0.50 (sum = 100 accepted) / none | 0.5000 / 0.3000 | 0 | PASS |
| 30 (`625559470`) | 0.30–0.40 / **0.45–0.70 THROW** | 0.30–0.40 / **0.45, 0.50** (2 calls, 0 applied each) | **0.4000** / 0.3000 | **4** (`At least 0.305`) | PASS |
| 40 (`830660935`) | 0.30 / **0.35–0.70 THROW** | 0.30 / **0.35–0.50** | **0.3000** / 0.3000 | **8** (`At least 0.405`) | PASS |

Every THROW message: `Current heap configuration for MemStore and BlockCache exceeds the allowed heap usage. At least
0.xx of the heap must remain free ... Please check the settings for hbase.regionserver.global.memstore.size.max.range and
hfile.block.cache.size.min.range`. `Setting block cache heap size to` lines: 38 = Σ applied. `tunerOn=true` in all 25
rows. Surefire: `Tests run: 2, Failures: 0, Errors: 0, Skipped: 0`
(`run1/unit/org.apache.hadoop.hbase.regionserver.TestHeapMemoryManager.txt`). Analyzer: U1–U4 PASS, `VERDICT: Confirmed -
caps (row 1)`. Regression (recorded only): whole `TestHeapMemoryManager` 17/17 and `TestMemorySizeUtil` 4/4 pass
(`run1/unit/regression/`).

**Cluster tier** — `run1/cluster/<boot or case>/`; H = 2,147,483,648 B (2048 MiB) in every live RS (C0/CR0 PASS).

Phase S (`S-F<F>-X<X>/state.txt`, `key-lines.txt`, `heap-mxbean.json`, `master-server.json`):

| F (key) | Boundary X (sum 100) | Over X + 0.02 (sum 102) | Bands |
|---|---|---|---|
| 0 (`0`) | 0.70: alive at 90 s, `Starting, tuneOn=false`, no refusal, master `numRegionServers` 1 | 0.72: `Current heap configuration ... At least 0.00 ...` → `ABORTING ... Unhandled: Region server startup failed`, process gone 4.0 s after start | CS1, CS2 PASS |
| 10 (`210m`) | 0.60: alive, `tuneOn=false` | 0.62: `At least 0.10`, startup failed, gone after 4.0 s | PASS |
| 20 (unset) | 0.50: alive, `tuneOn=false` | 0.52: `At least 0.20`, startup failed, gone after 4.0 s | PASS |
| 30 (`620m`) | 0.40: alive, `tuneOn=false` | 0.42: `At least 0.30`, startup failed, gone after 4.0 s | PASS |

So the largest memstore-max budget a RegionServer accepts is 1434 / 1229 / 1024 / 819 MiB (0.70/0.60/0.50/0.40 × 2048)
for F = 0/10/20/30.

Phase R (`R-<case>/cap.json`, `rs-window.log`, `poll.tsv`, `heap-pre.json`, `heap-post.json`, `pe-read.out`;
capacity = `blockCacheSize + blockCacheFreeSize` at T0 + 30 s; peak from the 1-s poll during the read; ΔT = live-heap
Total post − pre):

| Case (F, proposal) | Capacity (CR1) | Window: tuneOn / `Setting` / `exceeds` / alarm (CR2, CR3) | Evictions max, PE (CR4) | Peak `blockCacheSize` (CR5) | Live heap pre → post, ΔT (CR6) | Live `LruCachedBlock` post (recorded) |
|---|---|---|---|---|---|---|
| R-F0 (0, bc 0.50) | **1024.0 MiB** | true / 6 × 1073741824 / 0 / 0 | 289,509; 4/4 | **1014.2 MiB** | 24.4 → 996.2 MiB, **+971.8** | 15,365 |
| R-F10 (10, 0.50) | **1024.0 MiB** | true / 5 × 1073741824 / 0 / 0 | 289,766; 4/4 | **1011.2 MiB** | 23.9 → 996.0, **+972.1** | 15,366 |
| R-F20 (20, 0.50) | **1024.0 MiB** | true / 6 × 1073741824 / 0 / 0 | 289,963; 4/4 | **1014.4 MiB** | 24.3 → 996.3, **+971.9** | 15,366 |
| R-F30 (30, 0.50) | **614.4 MiB** | true / **0** / **6** (`At least 0.30273438`) / 0 | 491,813; 4/4 | **608.5 MiB** | 24.0 → 607.5, **+583.5** | 9,213 |
| R-ctl1 (30, 0.40) | **819.2 MiB** | true / 5 × 858993472 / 0 / 0 | 389,885; 4/4 | **809.9 MiB** | 24.5 → 801.9, **+777.4** | 12,289 |
| R-base (20, no tuner) | **614.4 MiB** | **false** / 0 / 0 / 0 | 492,313; 4/4 | **608.2 MiB** | 23.9 → 607.4, **+583.5** | 9,213 |

All CR0–CR6 PASS (`run1/cluster/analyze_cluster.out`, `VERDICT: Confirmed - caps`). R-F30 kept refusing for the whole
boot (52 `exceeds` lines, `R-F30/hmm-lines.txt`). Each PE client read 200,000 rows in 184–205 s. Load (recorded):
800,000 rows in 20 s, then flush + major compaction (`compaction_state` NONE), no TestTable compaction during the R cases.

### 4.2 Conclusion and logic

1. **Validity** — Valid at both tiers. Unit: the knob landed (printed F = 0/10/20/30/40, keys as set) [observed:
   `run1/unit/readings.txt`]; the tuner ran (2 calls per (F, Y), `tunerOn=true`) and the alarm was off by design
   (`low_water_mark=1.01`). Cluster: H = 2048 MiB in every live RS [observed: `*/heap-mxbean.json`]; the master never
   got a test key (`conf-base`) [observed: `cluster-run.sh`, `R-*/conf-rs/hbase-site.xml`]; no alarm line in any window
   [observed: `R-*/rs-window.log`]; the limit was reached and passed: evictions in every R case and four completed PE
   clients [observed: `R-*/poll.tsv`, `R-*/pe-read.out`]; the data set (≈ 1.6 GB of HFiles) exceeds every capacity
   [observed: `load/hfiles.txt`].
2. **Readings** — Nothing unusual. The refused boots died ~4 s after start (after report-for-duty, as traced)
   [observed: `S-*/state.txt`, `marks.txt`]. The startup message prints the reserve with `%.2f` (unit F = 10 shows
   "0.11" for 0.105 while the check uses 10) [observed: `run1/unit/readings.txt`]: cosmetic, the accept/refuse
   boundary followed the truncated F exactly.
3. **Matched row** — Unit B2g row 1 "Accept/reject in both sweeps matches B2f exactly → claim confirmed at the
   mechanism level": 45/45 startup and 25/25 runtime outcomes as predicted, with the reserve's own exception and log line
   as the refusal evidence (U2–U4) [observed: `run1/unit/analyze_unit.out`]. Cluster B3g rows "Phase S boundary starts and
   +0.02 is refused for every F, with the threshold moving by 0.10 of heap per 10 points of F" [observed: Phase S table]
   and "R-F30 capacity 614 MiB with exceeds logs, while R-F10/R-F20 reach 1024 MiB and fill it → the reserve decides the
   block-cache capacity, and actual cache occupancy and retained heap follow it" [observed: Phase R table].
4. **Excluded rows** — Unit: "sum > 100 gives OK / grown bcMax" (none: every over-limit row THROW / applied 0); "sum ≤ 100
   gives THROW / unchanged bcMax" (none); "thresholds do not move with F" (they move 0.10 per 10 points); "bcMax never
   changes even for F = 0" (F = 0 reached 0.50). Cluster: "+0.02 starts or boundary refused" (none of 8); "R-F30 capacity
   1024 MiB" (614.4); "no case changes capacity" (F0/F10/F20 1024.0, ctl1 819.2); "R-base plateau not ≈ 0.30·H" (608.2 MiB
   = 0.99 × 614.4, evictions 492,313); "R-ctl1 not at 819 MiB" (819.2). The Refuted rows of both tiers are ruled out by
   these readings [observed: analyzer outputs].
5. **Observed vs. inferred** — Inferred: that the integer sum at `:242` is the cause of each refusal [inferred: the
   refusals are exactly the rows whose printed truncated sum exceeds 100, and the exception/log text is the one built at
   `:248`/`:382` right after that comparison]; that the live-heap growth ΔT is the cache contents [inferred: ΔT tracks
   capacity (583.5 / 777.4 / 972 MiB at 614.4 / 819.2 / 1024 MiB capacity, ratio 0.95) and the live `LruCachedBlock` count
   (9,213 / 12,289 / 15,366); nothing else ran in the RS between pre and post].
6. **Deviations and gaps** — The unit tier measures the budgets (stub fields), not heap, as the file states. The cluster
   tier tests only the block-cache side of the budget at runtime (the memstore proposal is fixed at 0.30), and only the
   startup side for the memstore budget; occupancy of the memstore budget was not driven (read-only workload, as filed).
   The default tuner (`DefaultHeapMemoryTuner`) was not exercised at runtime (A3.5 of the case: the runtime branch
   practically binds only for a plugged-in tuner). No deviation from the frozen runbook.
7. **Core question** — Yes. At startup the reserve sets the largest memstore + block-cache budget a RegionServer accepts,
   moving by 0.10 of heap per 10 points of the reserve (parts 3, 4; unit and cluster), and at runtime it refuses a
   tuner resize past `100 − F` (parts 3, 4); the refused budget is what the cache then fills: with F = 30 the cache stays
   at 614.4 MiB and the RS retains ~390 MiB less live heap than with F ≤ 20 under the same proposal and workload (parts 1,
   3, 5). The cap is on the two budgets (and through them on cache/memstore contents), not on total heap.

**Conclusion (one line):** unit B2g row 1 — confirmed; cluster B3g rows "Phase S ... startup branch confirmed" and "R-F30
capacity 614 MiB ... claim confirmed" — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/readings.txt` (O79-ENV, F per line, calls), `R-*/heap-mxbean.json` (max 2147483648), `R-*/rs-window.log` (no alarm), `R-*/pe-read.out` (4 `Finished TestClient` each), `R-*/poll.tsv` (eviction counts). |
| 2. Readings | yes | Re-read `S-*/state.txt` and `marks.txt`: over boots exit 4.0 s after the `started` mark; unit THROW text shows "0.11" for F = 10. |
| 3. Matched row | yes | Re-read `S-F30-X0.42/key-lines.txt` (exception "At least 0.30", `ABORTING ... Region server startup failed`), `R-F30/rs-window.log` (`... from HeapMemoryTuner exceeds ... At least 0.30273438 ...`), `R-ctl1/rs-window.log` (`Setting block cache heap size to 858993472`), `R-*/cap.json` sums; `run1/unit/hmm-lines.txt` counts (12 `exceeds`, 38 `Setting`). |
| 4. Excluded rows | yes | Every B2g/B3g row checked against the tables in §4.1; the analyzer's Refuted conditions are all false (`analyze_*.out`). |
| 5. Observed vs. inferred | yes | The two inferences rest on the code path (`HeapMemoryManager.java:233-255, 381-388`) and on ΔT vs. capacity and live `LruCachedBlock` counts (`R-*/heap-post.json`), re-read. |
| 6. Deviations and gaps | yes | Scope limits stated; no step skipped (`run1/chain.log`: all 18 steps rc=0). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob (startup threshold and runtime capacity move with F) and direct disallow evidence (exception and `:382` log lines) are both present, as group B requires. |

### 5.2 Run 2?

**No** — 2026-12-10. Both tiers match their confirmation rows on direct observations with exact or wide-margin readings;
the inferred statements are backed by the traced code and by count/byte agreement; the result confirms the estimate and
no bypass is claimed.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; both tiers settle and agree).

**Claim tested:** for a RegionServer with max heap H, the memstore and L1 block-cache budgets are kept within
`(100 − F)` whole percent of H together, where F = `(int)(100·bytes/H)` for `hbase.regionserver.free.heap.min.memory.size`
(20 when unset, 0 when `0`); a range combination over the limit refuses to start the RS, a proposed resize over the limit
is not applied, so the largest block-cache capacity and occupancy reachable moves down as the reserve moves up (B1).

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1: accept/reject in both sweeps matches B2f exactly) | caps | run 1 + self-check | 2026-12-10 |
| Cluster | **Confirmed — caps** (B3g: Phase S boundary starts / +0.02 refused for every F; R-F30 capacity 614 MiB with refusals while R-F0/F10/F20 reach and fill 1024 MiB) | caps | run 1 + self-check | 2026-12-10 |

**Positive control** — not required (positive estimate); F = 0/10 arms, R-ctl1 and R-base moved as predicted.

**Feedback filed:** the case file's section D is written in `case-amended.md` (this session's copy); the coordinator
files it, A1–A9 and the frozen sha256 `08a1828f…` in the repository.
