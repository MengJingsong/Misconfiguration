# max_array_size-saturatedarraysizecast-size--autonomous — stage-4 results

> **Case:** `experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/cases/max_array_size-saturatedarraysizecast-size--autonomous.md` (extension set, `writeup-set-ext.csv` order 172, band B)
>
> **Status:** verdict filed (run 1 + self-check; no run 2), 2026-11-29, Jingsong (AI session). Not filed in the repository: this file, the harness and the amended case file are outside the repo (`~/writeup-ext/out/o172/`).
>
> **Outcome class:** **true positive** — estimate `positive`; unit tier **Confirmed — caps**, cluster tier **Confirmed — caps** (cluster attempt 2, after runbook fix R3; attempt 1 was *Not confirmed* on one client-side control failure, see §3 and §8 for the owner call).
>
> **Agent:** autonomous. "§9a" = B2f/B2g (unit), B3f/B3g (cluster); runbook = B2a–B2e / B3a–B3e; feedback = section D.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Filed version: repository commit `fbf13e8c0` (repo HEAD `bd3b62711`; unchanged since), sha256 `0df88f64d230f9e305e9f2c58ee660c80ebfea2631e467a8aab037c9322c1787` (= `harness/case-as-filed.md`). Amended working copy `case-amended.md`: S4-A1–A3 made at the audit, before any run: **frozen sha256 `f38b0710791b9e78e98d5e05e7843c2b5ce02860e6687dd399b00a1cae77b228`**. Frozen predictions and verdict labels (B2f–B2h, B3f–B3h, S4-A2, S4-A3) extracted to `harness/freeze-pred.txt`: **sha256 `474dbba0d8ef712d3eefd50bbc7ea4fe53a8230fda4405f200db8679b93b1a9c`**, recorded 2026-11-29 21:12 EST before any run. Three runbook-defect fixes followed (S4-A4 unit, S4-A5 and S4-A6 cluster; §3); none touches a prediction or label (re-extraction of B2f–B3h and S4-A2/A3 gives the same text). File hashes after them: `8037f087eb5441fb21166d652ed92d66973e27d4c466a08d77d775dfe45d6a0d` (S4-A4; the version the completed unit tier used), `302fb93f70e42f71a128843a2a292b519b7ae660c52a552ff5656031ec4f9fb9` (S4-A5), `cfa2ef1a6b4d2d494157937767e73082a913672d31e1864aec3f1fc6f404d8e3` (S4-A6; the version cluster attempt 2 used). All in `harness/freeze.sha256`. Section D takes the feedback after the run, so the file's final hash differs. |
| **Harness** | `~/writeup-ext/out/o172/harness/` (outside the repo, not committed): `DobCapProbe.java` (B2a verbatim), `JfrDob.java` (B3c verbatim), `o172.py` (B3c + S4-A1(b) compaction off; `o172.filed.py` is the verbatim listing), `setup.sh` (B2a/B3a + S4-A1(a)), `unit-all.sh` (B2e + S4-A1(e) + S4-A4), `cluster-all.sh` (B3e + S4-A1(b)(c)(f) + S4-A5), `analyze_unit.py` / `analyze_cluster.py` (S4-A2 / S4-A3 evaluated mechanically), `md5.txt`. Instrument checks before run 1: `JfrDob.java` compiles, both scripts parse, `o172.py` byte-compiles (`run1/instrument-check.txt`); the patched class and jar call `Integer.getInteger` and the stock ones do not (`javap`, `run1/setup.log`). The known-answer controls are inside the runs (U5, C2's JFR check). |
| **Tiers and values** | Unit (B2): constant 2147483639 (stock, and patched with property unset), 314572800, 104857600 (patched `-Do172.dob.max_array_size`); heap, scratch (direct) and fixed (control) buffers; totals 1400/1500/2304/400 MiB in 1 MiB writes (U1–U9). Cluster (B3): one node, RF 1, 16 GiB heap; stock (2147483639) and patched 314572800; single-partition reads of 150, 400 and 2560 rows × 1 MiB with paging off (C1–C7). |
| **Audit bottom line** | **Ready after amendments** — 2026-11-29 (S4-A1–A3). |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | bytes of one `DataOutputBuffer` backing buffer, heap or direct (A2, B1) |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met (unit) / Partly (cluster) | the constant is not settable (A1); a patched build reads it from a property. Unit: 3 values incl. the stock one (B2b); cluster: 2 values (stock, 300 MiB) (B3b) — enough to see the ceiling move, not a dose-response curve |
| A. Core question | real resource measured, not only the counter (gap named) | Met | unit: `capacity()` plus retained heap after `System.gc()` and the direct pool (B2d); cluster: JFR allocation sizes of the arrays themselves (B3d). Gap named: the copy-time peak (old + new) is inferred (B2d, B3d) |
| A. Core question | usage driven to the limit and past it | Met | 2304 MiB > 2147483639 (U1/U4/U8); 400 MiB > 300/100 MiB (U6/U7); P2560 ≈ 2.7 GB and P400 ≈ 419 MB serialized (B2c, B3c) |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls |
| B. Logic | prediction stated in numbers or a clear relation | Met | exact capacities, positions, JFR sizes (B2f, B3f) |
| B. Logic | every plausible outcome has a conclusions row | Partly | exceed, completes, flat (U6/U7 vs U9), OOM, timeout, setup and instrument rows present; "counter capped but real resource grows" and mixed outcomes had no row — added by S4-A2/A3 |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | `BufferOverflowException` through `validateReallocation` (the disallow branch, `DataOutputBuffer.java:152-153`) plus capacities / JFR sizes equal to the constant at every value |
| B. Logic | alternative explanations and their controls | Met | fixed-buffer control U5, same workload with the cap moved (U9 vs U6/U7, C2 vs C6), patch neutrality U8, node-health C4 (B2h, B3h) |
| C. Specific | a human can follow it from the intro and B1 | Met | |
| C. Specific | an AI can run B2a–B2e / B3a–B3e without re-deriving the code path | Met | full listings and commands; two defects surfaced only at run time (§3) |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly | values and commands exact; tolerances for "≈" memory readings and the mapping of rows to verdict labels were missing — added by S4-A2/A3; B2a's note on the `CAP` position is inexact (see §4.2 part 2) |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly | the B2a source path (`~/cassandra-5.0.9`) does not exist on the node; built copy `/mydata/s4/cassandra-base` used instead (S4-A1(a)); module options and jstat attach were missing (found at run time, §3) |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Partly | arithmetic correct; B4 asks ≥ 20 GB free, the node had ≈ 17 GB: compaction disabled and a 4 GB stop added (S4-A1(b)); memory 12 GiB / 16 GiB heaps fit the 62 GiB node |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `DataOutputBuffer.java:118` (constant), `:121-125` (the given line 124), `:149-155` (`validateReallocation`), `:158-172` (growth rule), `:174-182` (`expandToFit`), `BufferedDataOutputStreamPlus.java:88-114` (write loop), `DataOutputBufferFixed.java:50-64`, `ReadResponse.java:196-207` (`LocalDataResponse.build`), `bin/cassandra.in.sh:32-41` (jar on the node classpath); `MAX_ARRAY_SIZE` is referenced only in `DataOutputBuffer.java` in `src/java` (no other class inlines it) |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths and source copies (`cp -a /mydata/s4/cassandra-base`, md5-checked), `ant jar` in both copies, `javap` check that the patch is in the jar | S4-A1(a), 2026-11-29 | B2a's source path is absent; the node classpath uses the jar |
| 2 | Disk: compaction off, 4 GB stop | S4-A1(b) | 17 GB free < 20 GB asked |
| 3 | Start/stop failure handling, `ulimit -n`, `ps … | awk` process checks, logged scripts | S4-A1(c)(d)(e) | environment.md lessons; safety rules |
| 4 | Full-depth BufferOverflowException excerpt and one for C7 | S4-A1(f) | B3d's `LocalDataResponse.build` frame may lie below `grep -A12`; B3f predicts the exception in C7 |
| 5 | Retries for OOM/timeout fixed in advance | S4-A1(g) | B2g/B3g say "raise and rerun" without limits |
| 6 | Verdict labels, tolerances, missing "counter capped but real resource grows" row | S4-A2, S4-A3 | B2g/B3g are readings, not labels |
| 7 | Stage 3: state in B2a that a standalone JVM needs the JDK 11 module options, and that jstat cannot attach to a node started with the shipped options | left for stage 3 (recorded in section D) | found at run time (§3) |
| 8 | Stage 3: the B2a note on the `CAP` position (the printed position is the full position plus one chunk) | left for stage 3 | wording only |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-29 (MST on the node; 19:13–19:53; analysis to 20:15) |
| Node (CloudLab name and type) | `ms0640.utah.cloudlab.us`, Utah m400, **aarch64**, 8 cores, 62 GiB RAM, 8 GiB swap |
| OS and kernel (`uname -r`) | Ubuntu 22.04.1 LTS, `5.15.0-191-generic` |
| JDK (`java -version`) | OpenJDK 11.0.33+9-post-1ubuntu1-22.04.1 |
| Ant (`ant -version`) | 1.10.12 |
| Local source copy | `/mydata/s4/cassandra-base` (built 2026-11-16), copied with `cp -a` to `$S4/cass-stock` and `$S4/cass-patched`; its `src/`, `conf/`, `bin/` match the repository's `systems/cassandra/source/` (`cassandra-5.0.9`) at repo commit `bd3b62711` file for file, apart from build-generated files (`src/gen-java/*`, `version.properties`, `conf/hotspot_compiler`); repo source clean (`git status` empty) |
| Case-file commit / harness commit | `fbf13e8c0` / harness not committed (outside the repo, `md5.txt`) |
| Storage for node data | `/mydata/jingsong-cass-s4/o172/node` on `/dev/mapper/emulab-node1--bs` (ext4, 39 GB, ≈ 16–17 GB free at start) |
| Full logs (path, outside the repo) | node: `/mydata/jingsong-cass-s4/o172/` (`logs/`, `unit-*.txt`, `client-*`, `dob-*`, `heap-*`, `bofe-*`, `node/logs/`); excerpts here in `run1/` |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| R1 | run 1, unit attempt 0 | B2e `java` command | No JDK 11 module options: every run died at the first growth in `FileUtils.<clinit>` (`IllegalAccessException` on `jdk.internal.ref.Cleaner.clean`, via `DataOutputBuffer.setBuffer`), after printing only `CAP 128` (`run1/unit-attempt0/unit-U1.txt`) | add the options of `$C/conf/jvm11-clients.options` to `java` | S4-A4, 2026-11-29; unit tier restarted from U1 | `case-amended.md` S4-A4 (`8037f087…`) |
| R2 | run 1, cluster attempt 0 | B3e `readrun`, `jstat -gc` | `jstat` cannot attach: `conf/jvm-server.options:137` sets `-XX:+PerfDisableSharedMem` (`MonitorException: <pid> not found`) | sample `jcmd <pid> GC.heap_info` every second into `heap-<run>.txt` (secondary observable) | S4-A5, 2026-11-29; attempt stopped during C1 with its client/JFR/log files unread (kept in `cluster-attempt0/` on the node); node data wiped, cluster tier restarted from the load | `case-amended.md` S4-A5 (`302fb93f…`) |
| R3 | run 1, cluster attempt 1 | B3c client (`o172.py`), C2 | C2 (stock, P400, a below-ceiling control) failed at the client: `NoHostAvailable … Connection heartbeat timeout after 30 seconds` after 90.3 s (`run1/cluster-attempt1/client-C2.txt`). The node had finished the read in 959 ms with no error (`run1/cluster-attempt1/debug-C2-excerpt.txt`; the only `ERROR` in the stock log is C3's), and JFR saw the read's buffer grow to 509623504 B. The bundled pure-Python driver takes about 70 s to take in 157 MB (C1), and its 30 s idle heartbeat timed out during C2's 420 MB. Also: `bofe-full-*` started at the `Caused by` line and missed the outer frames (S4-A1(f) instrument) | `Cluster(..., idle_heartbeat_interval=0)`; `bofe-full` takes the whole `ERROR` block | S4-A6, 2026-11-29; B3g's setup row and B3h's below-ceiling control cover this failure kind (S4-A3 listed only C1/C5 there, an omission). No prediction or label changed. Node data wiped, cluster tier restarted from the load (attempt 2). Attempt 1's readings and label are kept below | `case-amended.md` S4-A6 (`cfa2ef1a…`) |

## 4. Run 1

**Scope:** unit tier U1–U9 (attempt after R1); cluster tier C1–C7 (attempt 2, after R2 and R3; attempt 1 reported alongside).
**Command logs:** `run1/setup.log`, `run1/unit/unit-driver.log`, `run1/cluster/cluster-driver.log` (attempt 1: `run1/cluster-attempt1/cluster-driver.log`). Mechanical evaluation of S4-A2/S4-A3: `run1/analysis/unit-analysis.txt`, `run1/analysis/cluster-analysis.txt`, `run1/analysis/cluster-attempt1-analysis.txt`.

### 4.1 Readings

**Unit tier** (`run1/unit/unit-U*.txt`; B = BASELINE heapUsed ≈ 9.6 MB; "heap delta" = RESULT − BASELINE heapUsed)

| Run | Build / `MAX_ARRAY_SIZE=` header | Kind, total | Outcome, position | Final capacity | Last `CAP` values | Real resource at RESULT | Matches B2f? |
|---|---|---|---|---|---|---|---|
| U1 | stock / 2147483639 | heap, 2304 MiB | OVERFLOW at 2147483639; stack `validateReallocation:153` ← `calculateNewSize:171` ← `expandToFit:178` | 2147483639 | …1019215872, 1528823808, 2147483639 | heap delta 2152720616 (capacity + 5.2 MB) | yes |
| U2 | stock | heap, 1500 MiB | COMPLETED, 1572864000 | 2147483639 (saturated) | …1528823808, 2147483639 | heap delta 2152720168 | yes |
| U3 | stock | heap, 1400 MiB | COMPLETED, 1468006400 | 1528823808 | …1019215872, 1528823808 | heap delta 1531967344 | yes |
| U4 | stock | scratch (direct), 2304 MiB | OVERFLOW at 2147483639, same stack | 2147483639 | same as U1 | direct delta 2147483639 exactly; heap delta 1 MB; AFTER_CLOSE capacity 128, directUsed 128 | yes |
| U5 | stock | fixed 64 MiB, 400 MiB | OVERFLOW at 67108864, stack `DataOutputBufferFixed.doFlush:52` | 67108864 | `CAP 67108864 at position=0` only | heap delta 72337968 | yes |
| U6 | patched / 314572800 | heap, 400 MiB | OVERFLOW at 314572800, `validateReallocation` | 314572800 | …201326592, 301989888, 314572800 | heap delta 319791904 | yes |
| U7 | patched / 104857600 | heap, 400 MiB | OVERFLOW at 104857600, `validateReallocation` | 104857600 | …33554432, 67108864, 104857600 | heap delta 110076584 | yes |
| U8 | patched, property unset / 2147483639 | heap, 2304 MiB | identical to U1 (CAP list, outcome, position, capacity) | 2147483639 | identical to U1 | heap delta 2152701024 | yes |
| U9 | stock | heap, 400 MiB | COMPLETED, 419430400 | 452984832 | …301989888, 452984832 | heap delta 458225648 | yes |

Every `CAP` list equals the A3 step 5 chain truncated at the run's ceiling; no `CAP` exceeds the header value; no OOM. S4-A2: core 8/8, real-resource 9/9, growth-model 8/8 (`run1/analysis/unit-analysis.txt`).

**Cluster tier, attempt 2** (`run1/cluster/`; DOB sizes are JFR `allocationSize`, array length + 17 rounded to 8)

| Ceiling | Run | Read | Client | DOB allocations (time order) / `DOB_ALLOC_MAX` | system.log | Heap used, first → max (GiB, `heap-*.txt`) | `nodetool` |
|---|---|---|---|---|---|---|---|
| stock 2147483639 | C1 | P150 | OK, 150 rows, 157286400 B, 68.6 s | 16777696 … 150999136, **226498696** | no exception | 7.39 → 8.41 | UN |
| stock | C2 | P400 | OK, 400 rows, 419430400 B, 544.0 s | … 226499344, 339749008, **509623504** | no exception (read took 972 ms on the node, `node-log-excerpts.txt`) | 8.42 → 8.42 (one GC at the start: 9535M → 1123M), ends 2.64 | UN |
| stock | C3 | P2560 | **FAIL** `ReadFailure` code 1300, `UNKNOWN from localhost/127.0.0.1:17000`, 4.0 s | … 509623504, 764435248, 1146652864, **1719979288** (02:49:38.648), **2147483656** (02:49:39.665); none larger | `ERROR … PartitionSerializationException: Failed to serialize partition key '2560'` at `ReadResponse$LocalDataResponse.build(ReadResponse.java:201)`, caused by `java.nio.BufferOverflowException` at `DataOutputBuffer.validateReallocation(DataOutputBuffer.java:153)` (`bofe-full-C3.txt`) | 2.68 → 11.77 (no GC pause during the read) | UN |
| stock | C4 | P150 | OK, 150 rows, 157286400 B, 58.4 s | as C1, max 226498696 | no exception | 11.77 → 12.75 | UN |
| patched 314572800 | C5 | P150 | OK, 150 rows, 157286400 B, 71.8 s | as C1, max 226498696 (< 314572816) | no exception | 0.38 → 1.59 | UN |
| patched | C6 | P400 | **FAIL** `ReadFailure` code 1300, 0.7 s | … 150999568, 226499344, **314572816**; none larger | same exception and frames, partition key '400' (`bofe-full-C6.txt`) | 1.60 → 2.92 | UN |
| patched | C7 | P2560 | **FAIL** `ReadFailure` code 1300, 0.6 s | same chain as C6, max **314572816** | same exception and frames, key '2560' (`bofe-full-C7.txt`) | 2.93 → 4.23 | UN |

Node start lines (`run1/cluster/start-lines.txt`, full in `cluster-driver.log`): both nodes `-Xmx16G`, `-XX:G1HeapRegionSize=16m`; the patched node's `ps` arguments include `-Do172.dob.max_array_size=314572800` (pid 961939). S4-A3: core 18/18, secondary 6/7 (`run1/analysis/cluster-analysis.txt`).

**Cluster tier, attempt 1** (before R3; `run1/cluster-attempt1/`): identical to attempt 2 in every DOB size, every exception and every `UN`, except **C2: client FAIL** (heartbeat timeout, 90.3 s) with the node-side read complete (JFR max 509623504, no exception, 959 ms). S4-A3 label: **Not confirmed** (core 17/18; `run1/analysis/cluster-attempt1-analysis.txt`).

### 4.2 Conclusion and logic

1. **Validity.** Unit: every run printed its header, baseline and RESULT; the ceiling was reached and passed in U1/U4/U6/U7/U8 [observed: `unit-U*.txt`]; the fixed-buffer control overflowed at 64 MiB [observed: `unit-U5.txt`]; the patch is neutral [observed: U8 = U1]. Cluster: data loaded (3.1 GB, 3 SSTables, compaction off) [observed: `cluster-driver.log`, `du` 3.1G]; below-ceiling reads C1, C2, C4, C5 succeeded with exact row and byte counts [observed: `client-C*.txt`]; JFR saw the known growth in C2 [observed: `dob-C2.txt`]; the property was in force on the patched node [observed: `ps` line]; node `UN` after every read [observed: `status-C*.txt`]. Both tiers valid.
2. **Readings.** (a) The cluster growth chain is not A3 step 5's chain from 128 (writes are row-sized, not 1 MiB-aligned): C2 stopped at 509623504 rather than 452984848 — inside B3f's 419–630 MB band; the exact value was conditional in B3f [observed: `dob-C2.txt`]. (b) JFR writes events per thread buffer, not in time order: in `dob-C3.txt` the 1719979288 line follows the 2147483656 line, but its timestamp is 1.0 s earlier; the analyzer was corrected to sort by time before checking "precedes" (both attempts re-evaluated) [observed: `dob-C3.txt` timestamps]. (c) The heap "used" samples include uncollected garbage (one GC pause in the whole stock session, none in C3), so the rises in C1 (1.0 GiB), C6 (1.3 GiB) exceed B3f's rough heap bands (≤ 0.5 GB, ≤ 0.6 GB) [observed: `heap-C*.txt`, `node-log-excerpts.txt` GC lines]; secondary under S4-A3. (d) The B2a note says a `CAP` line's position is where the buffer was full; it is that position plus one 1 MiB chunk (e.g. `CAP 2147483639 at position=1529872384` = 1528823808 + 1048576) [observed: `unit-U1.txt`]; capacities are unaffected. (e) C2 took 544 s at the client because of the pure-Python driver; the node served it in 972 ms [observed: `client-C2.txt`, `node-log-excerpts.txt`].
3. **Matched rows.** Unit — B2g "U1/U4 end OVERFLOW at position and capacity exactly 2147483639, stack through `validateReallocation`; no `CAP` above it → claim confirmed for stock heap and direct buffers" [observed: `unit-U1.txt`, `unit-U4.txt`] and "U6/U7 end at exactly 314572800 / 104857600 while U9 (same 400 MiB workload, stock) completes at 452984832 → ceiling follows the constant" [observed: `unit-U6.txt`, `unit-U7.txt`, `unit-U9.txt`]; S4-A2 **Confirmed — caps**. Cluster — B3g "C3 fails with BufferOverflowException and DOB_ALLOC_MAX = 2147483656, while C2 succeeds → stock ceiling binds on the real client path" [observed: `client-C3.txt`, `dob-C3.txt`, `bofe-full-C3.txt`, `client-C2.txt`] and "C6/C7 DOB_ALLOC_MAX = 314572816 and fail, while C2 (same P400 read, stock) succeeds → ceiling follows the constant" [observed: `dob-C6.txt`, `dob-C7.txt`, `client-C6.txt`, `client-C7.txt`]; S4-A3 **Confirmed — caps**.
4. **Excluded rows.** *Claim wrong (any CAP / DOB allocation above the ceiling, U1 or C3 completing, U6/U7 or C6 completing)*: no `CAP` above any header [observed: analyzer]; the largest DOB allocation is 2147483656 stock and 314572816 patched [observed: `dob-*.txt`]; U1, U4, C3, C6, C7 all failed with the exception. *Growth model wrong (U2 < 2147483639)*: U2 capacity 2147483639 [observed]. *OOM / inconclusive*: no OOM in any unit run; node alive and no `OutOfMemoryError` in either system log (the only matches are JVM flags) [observed: `node-log-excerpts.txt`]. *Timeout without the exception*: C3/C6/C7 failed within 0.6–4.0 s with the exception logged [observed]. *Setup problem (C1/C5 fail)*: both OK. *Instrument broken (U5 / no DOB alloc in C2)*: U5 overflowed at 64 MiB; C2 has 8 DOB allocations. *Patch not neutral (U8 ≠ U1)*: identical. *Paging on (C3 split into small DOBs)*: one growth chain per read. *Counter capped but real resource grows (S4-A2)*: heap deltas within capacity + 5.3 MB; U4's direct delta equals the capacity exactly.
5. **Observed vs. inferred.** The verdict rests on observed values: capacities, exception stacks, JFR array sizes, client outcomes. Inferred: (i) the copy-time peak (old + new buffer: 1528823808 + 2147483639 ≈ 3.42 GiB unit; 1719979288 + 2147483656 ≈ 3.6 GiB cluster), from consecutive allocations, as B2d/B3d said; (ii) that JFR caught every DOB allocation over 16 MiB — supported by the unbroken chains, each step ≈ 1.5× the one before, ending at the ceiling [inferred: chain shape in `dob-*.txt`]; (iii) that C2's attempt-1 failure was client-side — supported by the node's 959 ms slow-query line and no node-side exception.
6. **Deviations and gaps.** S4-A1 (node paths, `cp -a` of the built base, compaction off, 17 GB disk), runbook fixes R1–R3 (§3), the analyzer corrections of part 2(b) and of the property check (it now reads the `ps` line, not the script's own echo; both pass). Cluster tier ran with two values of the constant (stock, 300 MiB), not three. The cluster verdict uses attempt 2, run after reading attempt 1 (R3); attempt 1 differs only in C2's client outcome. aarch64 node (B2a/B3a name no arch; nothing here is arch-specific: compressed oops, 16-byte array header as B3d assumed).
7. **Core question.** Does `MAX_ARRAY_SIZE` cap one `DataOutputBuffer`, and does the ceiling follow it? Yes. With the stock value every growing buffer — heap or direct, in a probe or on a node's local read path — stopped at exactly 2147483639 bytes (array object 2147483656) and the next growth threw `BufferOverflowException` from `validateReallocation` (parts 3, 4); with the constant patched to 314572800 and 104857600 the same workloads stopped at exactly those sizes while the stock build grew past them (U9, C2) (part 3). The real resource (retained heap, direct pool, JFR array sizes) equalled the capacity (parts 1, 3). Per-buffer only: copies, several buffers at once and the transient old + new peak are outside this cap (A3 step 6), and none of that was measured beyond part 5(i).

**Conclusion (one line):** unit — B2g rows U1/U4 and U6/U7 vs U9 → **Confirmed — caps**; cluster — B3g rows C3 and C6/C7 vs C2 → **Confirmed — caps** (attempt 2).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | re-read `unit-U5.txt` (OVERFLOW 67108864, `DataOutputBufferFixed.doFlush`), `client-C1/C2/C4/C5.txt` (OK with exact rows/bytes), `status-C*.txt` (7 × UN), patched `ps` line (`-Do172.dob.max_array_size=314572800` as its own argument) |
| 2. Readings | yes | re-read `dob-C2.txt` (509623504 max), `dob-C3.txt` timestamps (1719979288 at 02:49:38.648 before 2147483656 at 02:49:39.665), `unit-U1.txt` CAP positions, GC pause lines (one pause in the stock session) |
| 3. Matched row | yes | re-read `unit-U1/U4/U6/U7/U9.txt` RESULT lines; `client-C3/C6/C7.txt` FAIL; `dob-C6.txt` (chain ends 226499344 → 314572816, where stock C2 went 226499344 → 339749008); `bofe-full-C3/C6/C7.txt` (`LocalDataResponse.build:201` → `BufferOverflowException` at `validateReallocation:153`) |
| 4. Excluded rows | yes | analyzer output re-run after both fixes; `OutOfMemory` matches in the system logs are the JVM flags `-XX:+HeapDumpOnOutOfMemoryError` / `-XX:OnOutOfMemoryError` only |
| 5. Observed vs. inferred | yes | the verdict needs none of the inferred statements; (iii) only explains why attempt 1 is set aside |
| 6. Deviations and gaps | yes | R3 is a fix made after readings existed; it changes the client's heartbeat only, and attempt 1's other 17 core readings are identical to attempt 2's. Recorded as an owner call in §8 |
| 7. Core question | yes | both tiers show a ceiling equal to the constant at every value tested and the disallow branch firing; no reading contradicts it |

### 5.2 Run 2?

**No** — 2026-11-29. The conclusion rests on observed, exact values (capacities, JFR sizes, stacks) that two cluster attempts reproduced byte for byte; nothing is refuted and no bypass is claimed. The one judgement call (R3) is left to the owner, not to a run 2.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps) — both tiers Confirmed — caps.

**Claim tested (B1):** No single `DataOutputBuffer` ever allocates a backing buffer larger than `MAX_ARRAY_SIZE` (2147483639 bytes stock, or the patched value): growth past it is clamped to exactly that size once, and the next growth fails with `BufferOverflowException` instead of allocating more; changing the constant moves this ceiling to the new value.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — U1/U4 OVERFLOW at exactly 2147483639 through `validateReallocation`; U6/U7 stop at exactly 314572800 / 104857600 while U9 completes at 452984832; U5 control and U8 neutrality hold; heap/direct deltas equal the capacity | **caps** | run 1 + self-check | 2026-11-29 |
| Cluster | **Confirmed** — C3 fails with `BufferOverflowException`, largest DOB array 2147483656, while C2 succeeds; C6/C7 fail at exactly 314572816 while stock C2 grew to 509623504 | **caps** | run 1 (attempt 2, after R3) + self-check | 2026-11-29 |

**Owner call (R3).** The cluster verdict comes from attempt 2, run after attempt 1's readings were seen. Attempt 1 matched attempt 2 in every reading but one: the stock P400 control (C2) failed at the client (driver heartbeat timeout after 90 s) while the node had served the read in 959 ms. If the owner does not accept a fix made after readings existed, the cluster tier is **Not confirmed** (attempt 1) and the case is a **weak true positive** (unit Confirmed — caps).

**Feedback filed:** section D of the amended case file (`~/writeup-ext/out/o172/case-amended.md`), outside the repo. Not committed or pushed (this session was told not to edit the repo).

