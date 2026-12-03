# sai_string_term_size_fail_threshold + sai_sstable_indexes_per_query_fail_threshold + data_disk_usage_percentage_fail_threshold — failsOn(value) — autonomous — stage-4 results

> **Case:** `experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/cases/sai_string_term_size_fail_threshold+sai_sstable_indexes_per_query_fail_threshold+data_disk_usage_percentage_fail_threshold-failsOn-value--autonomous.md` (extension set, `writeup-set-ext.csv` order 207; a capacity set of three places, typed `config ×3`; one verdict per place P1–P3)
>
> **Status:** verdict filed (run 1 + self-check; no run 2), 2026-12-02, Jingsong (AI session), node `ms0625` (aarch64). Fresh rerun (`o207-r2`); the stopped 2026-11-29 attempt on `pc75` was not read or used. Not filed in the repository: this file, the harness and the amended case file are outside the repo (`~/writeup-ext/out/o207/`).
>
> **Outcome class:** per place — **P1 true positive** (estimate `positive`; unit and cluster **Confirmed — caps**); **P2 true negative** (estimate `negative`; unit and cluster **Confirmed — does not cap**); **P3 true positive** (estimate `positive`, conditional; unit and cluster **Confirmed — caps only on some paths (bypass)**: superuser and single-statement LWT writes pass the cap).
>
> **Owner ruling (2026-12-03):** one outcome per case — **true positive** (P1 and P3 cap; P2's true negative stays recorded per place above); no run 2 for P3's superuser/LWT bypass.
>
> **Agent:** autonomous. "§9a" = B2f/B2g (unit), B3f/B3g (cluster); runbook = B2a–B2e / B3a–B3e; amendments = B5 (S4-A1–A5); feedback = section D.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Filed: repository commit `fbf13e8c0` (repo HEAD `1d9e5bd59` at the run; file unchanged since), sha256 `e18263ab73269aab4295334edc6b77f94efaed22be10278da2bd902fd6738181` (= `harness/case-as-filed.md`). Amended copy `case-amended.md` with S4-A1–A4, made at the audit before any run: sha256 `dbdb9ecf404cb2b2e492dd09dc6e0aa1a59258970d789de33ebee7450ed5b6cc`; frozen predictions and labels (B2f, B2g, B3f, B3g, B5) in `harness/freeze-pred.txt` sha256 `6f5dbca32fde4ec9eace859881a151377044af9bf73ba8cf764de022ca083bcf`, **frozen 2026-12-02 16:43:40 EST before any run** (only `ant build-test` had run). Runbook-only re-hash (S4-A1(b) `-Dtest.timeout`), still before any run, 16:44:50 EST: case `2be065f701fa70a0ba7fc3b76cc7b1dc025ccd4702542fb9064f010a0ed728ae`, freeze-pred `957da7e77bd9f15f7c9dbc52baaa9d18de333e842dfd0df6eeb951b2016db512`. S4-A5 (cluster P1 instrument only, after the unit P1 reading, before any cluster run; no prediction or label changed), 16:49:41 EST: case `5a207d475029cd726092335f61dae3cdce0c7b4442668151a3174fe33cc96673` (the version both tiers' readings are judged against). Final, with section D added after the run: `6c7a9629e483856975ee9780c8c95b3671e6047683200e1759b91ec2d84ba385`. All in `harness/freeze.sha256`. |
| **Harness** | `~/writeup-ext/out/o207/harness/` (outside the repo): `CapacitySetVerifyTest.filed.java` (B2e verbatim), `CapacitySetVerifyTest.java` (+ S4-A2 values, + S4-A3 after-query disk print), `unit.sh` (B2e + S4-A1(a)(b)), `extract.py` (S4-A1(b)), `load.filed.py` (B3a verbatim), `load.py` (+ heartbeats off), `cluster.sh` (B3a/B3e + S4-A1(c), S4-A2, S4-A5), `cluster-all.sh` (run order), `alloc.py` (S4-A1(c) JFR sum). Instrument checks: `bash -n` on the scripts, `py_compile` on the Python files; `CapacitySetVerifyTest.java` compiled with `javac` against the copy's built classes on the node before run 1 (`run1/unit/unit.log`, "unit.sh check"); the known-answer controls are inside the runs (S 4096 rows; N varied; `user/-1`, super and LWT writers). |
| **Tiers and values** | Unit (B2): P1 `sai_string_term_size_fail_threshold` 8KiB (default) / 64KiB / 1MiB × S 4096 / 65536; P2 `sai_sstable_indexes_per_query_fail_threshold` −1 (default) / 16 / 64 × N 8 / 32 / 128; P3 `data_disk_usage_percentage_fail_threshold` 50 / 70 / −1 (default) with max disk size 512MiB, writers user / super / user-LWT. Cluster (B3): P1 8KiB / 64KiB / 1MiB, 1000 × 64 KiB + 1000 × 4 KiB; P2 −1 / 100 / 50 at N = 200 + compaction control; P3 50 / 70 / −1 with max disk size 1GiB, PasswordAuthenticator, monitor 1 s, super and LWT controls at 50. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-02 (S4-A1–A4; S4-A5 added before the cluster tier). |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | P1 SAI trie bytes and SAI disk bytes per term (A2); P2 a count of index handles with the heap of one query's iterators (A2, named transient); P3 data-directory bytes (A2) |
| A. Core question | knob varied, ≥ 3 values incl. default | Partly → Met | each place had 2 values per tier (B2b, B3b); P3 cluster lacked the default — third values added (S4-A2) |
| A. Core question | real resource measured, not only the counter | Met | P1 `estimatedMemIndexMemoryUsed`, heap after full GC, SAI files `du`, probe hits; P2 `du`, SAI size, heap after GC, per-thread allocation; P3 `du -sb`, `getRawSize` (B2d, B3d) |
| A. Core question | usage driven to the limit and past it | Met | 64 KiB terms vs 8KiB; N 32/128/200 vs 16/50; P3 writes to 400 MiB (unit) and 1 GiB (cluster) against 50 %/70 % of 512 MiB / 1 GiB |
| A. Core question | positive control for the negative place (P2) | Met | N varied (unit), major compaction (cluster) move disk and SAI size with the same instruments (B2h, B3h) |
| B. Logic | each step says what it establishes | Met | B2h, B3h |
| B. Logic | prediction in numbers or a clear relation | Met | B2f, B3f (byte bounds, exact exception text, bands) |
| B. Logic | every plausible outcome has a row | Partly → Met | rows present for caps / does not cap / not reached / confound (B2g, B3g); verdict labels, tolerances and P3 "never reaches FULL" missing — added (S4-A4) |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | P1 probe hits and log line; P2 exception text; P3 `GuardrailViolatedException` / "exceeds failure threshold" error and state FULL |
| B. Logic | alternative explanations and their controls | Partly → Met | the P2 unit tier read disk once per N before setting the knob, so "disk differs between −1 and 16" could not be observed — fixed (S4-A3) |
| C. Specific | a human can follow it from the intro and B1 | Met | |
| C. Specific | an AI can run B2a–B2e / B3a–B3e without re-deriving the code path | Met | full listings |
| C. Specific | values, commands, observables, stop conditions exact | Partly | no time limits on waits (`compactionstats`, start, superuser), `sleep 15`, no fail-fast start; swap on the node; `ulimit -n` 1024 — added (S4-A1(c)) |
| D. Runnable | prerequisites exist or are listed | Partly | B2a's `$W` path and `ant clean` replaced by the node copy of `cassandra-base` + repository source (md5-checked) (S4-A1(a)) |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | ≤ 2.5 GB per cluster run on 27 GB free `/mydata`; the P3 limit uses `data_disk_usage_max_disk_size`, so the real disk stays far from full; P1 memtable ≈ 190 MiB < flush trigger |
| D. Runnable | load-bearing citations spot-checked | Met | `StorageAttachedIndex.java:207-210, 815-832, 147`; `QueryController.java:323-346`; `DiskUsageMonitor.java:105-119, 135-170, 189-200`; `Guardrails.java:433-456, 1198-1213, 1307-1329`; `GuardrailTester.java:112-131, 489-530`; `RejectException.java:23`; `QueryReferencingTooManyIndexesException.java:23`; `build.xml:125, 1153`; `IndexMetrics.java:58`; `AbstractMetrics.java:84-96` |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths and source copy, ant-log extraction, test timeout, start/stop/wait limits, swap off, `ulimit -n`, heartbeats off, JFR parse | S4-A1, 2026-12-02 | needed for a valid run on the node; environment pitfalls |
| 2 | A third knob value per place in each tier | S4-A2 | group A |
| 3 | P2 unit: read disk again after each knob value | S4-A3 | otherwise B2g row 6 is unobservable |
| 4 | Verdict labels, tolerances, per-place mapping | S4-A4 | B2g/B3g are readings |
| 5 | Cluster P1: record base-table bytes without SAI components | S4-A5 (before the cluster tier) | `liveDiskSpaceUsed` includes SAI components (found from the unit P1 reading; see §3) |
| 6 | Stage 3: say that `liveDiskSpaceUsed` / "Space used (live)" include SAI components | left for stage 3 (section D) | prediction wording |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-02, from 14:39 MST on the node (16:39 EST) |
| Node | `ms0625` = `node0.jason92-326377.misconfiguration-pg0.utah.cloudlab.us`, Utah m400, **aarch64**, 8 cores, 62 GiB RAM, 8 GiB swap (measured node JVMs run with `MemorySwapMax=0`); `/mydata` 39 GB (27 GB free at start) |
| OS / JDK / Ant | Ubuntu 22.04.1; OpenJDK 11.0.33 (2026-10-20); Ant 1.10.12 |
| Local source copy | `/mydata/s4/cassandra-base` `cp -a` to `/mydata/jingsong-cass-s4/o207-r2/cassandra`, the repository's `systems/cassandra/source/` (`cassandra-5.0.9`, repo HEAD `1d9e5bd59`, clean) rsynced over it; `md5sum -c` of all 5597 `src/`, `test/`, `conf/` files clean (`logs/md5-check.txt` on the node); `ant -Dno-checkstyle=true build-test` BUILD SUCCESSFUL in 3 min 32 s (`logs/build-test.log`) |
| Case-file commit / harness commit | `fbf13e8c0` / not committed (outside the repo) |
| Storage for run data | `/mydata/jingsong-cass-s4/o207-r2/` (local block store): unit data under the copy's `build/test/cassandra/`, cluster node `n1/` |
| Node lock / driver | `/mydata/s4/NODE-LOCK` (owner `jingsong-c207-stage4`, 14:39:26 MST); detached drivers recorded in `/mydata/s4/DRIVER-jingsong-c207.pid` |
| Full logs | node: `/mydata/jingsong-cass-s4/o207-r2/run1/`; excerpts here: `~/writeup-ext/out/o207/run1/` |

## 3. Runbook defects and deviations

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version |
|---|---|---|---|---|---|---|
| D1 | unit, all methods | B2e step 2 | the JUnit XML has no `VERIFY,` lines at this tag (`xml-*.csv` are empty); the lines are in the ant log, one per line, not split | read from the ant log (`extract.py`), as S4-A1(b) planned before the run | 2026-12-02, no rerun needed | `2be065f7…` |
| D2 | unit P1 | B2f "`baseLiveDiskBytes` the same ±10 %" | the counter includes the SAI per-SSTable components (`SSTable.java:337-348`, `SSTableReader.java:1859-1868`), so it moves with the SAI bytes the claim is about; a prediction-wording miss, not a runbook defect | reported as read; the base-only size is derived (counter − `saiDiskBytes`) and shown beside it; the cluster tier records the non-SAI files directly (S4-A5, before any cluster run) | 2026-12-02 | `5a207d47…` |
| D3 | cluster P2 `-1` | B3e step 4 (S4-A1(c) parser) | `alloc.py` v1 took only the single earliest event as the first sample, but `jdk.ThreadAllocationStatistics` gives every thread's event its own timestamp, so most threads were counted from 0 (`samples=155 timestamps=155`) | v2 splits the events into batches at gaps > 0.5 s (here 80 at the recording's start, 75 at its end) and takes last batch − first batch; re-run on the saved JSON of every P2 run (`p2-*-alloc.json`; v1 outputs kept as `*.v1.txt` / `*.atrun`); harness-only, raw data unaffected, no rerun | 2026-12-02 | n/a (harness only) |
| D4 | cluster P3 `50` | B3e step 5 | `until nodetool compactionstats | grep -q 'pending tasks: 0'` never matches at 5.0, which prints a table (`pending tasks                    0`); this is the hang the 2026-11-29 note warned of. With S4-A1(c)'s 600 s limit the `du` was taken after 607 s, with no compaction pending (a manual `compactionstats` at 15:47 MST showed `pending tasks 0`) | pattern `pending tasks:? +0( |$)` for the runs after `p3 50`'s first settle (`cluster.sh` replaced by rename; v1 kept as `cluster.v1.sh`); the `p3 50` run kept the old pattern (its two settles ran to the limit). No reading changes: the wait only delays the `du` | 2026-12-02 | n/a (harness only; the step's intent unchanged) |

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command logs:** unit `run1/unit/unit.log`, `run1/unit/ant-<method>.log.gz`, readings `run1/unit/unit-<method>.csv`; cluster `run1/cluster/<step>-<value>/run.log`.

### 4.1 Readings — unit tier

3 tests, 0 failures, 0 errors (`ant-*.log.gz`: P1 47 s, P2 34 s, P3 346 s). No test JVM left (`unit.log`).

**P1** (`unit-p1TermSize.csv`; 200 rows per cell, written as the superuser)

| fail | S (B) | memtableIndexBytes | probeHits | saiDiskBytes | baseLiveDiskBytes (counter) | counter − SAI (base only) |
|---|---|---|---|---|---|---|
| 8KiB | 4096 | 956,896 | 1 | 1,655,650 | 2,493,985 | 838,335 |
| 8KiB | 65536 | **0** | **0** | **24** | 13,184,374 | 13,184,350 |
| 64KiB | 4096 | 956,896 | 1 | 1,655,662 | 2,494,171 | 838,509 |
| 64KiB | 65536 | 14,998,560 | 1 | 26,367,093 | 39,551,444 | 13,184,351 |
| 1MiB | 4096 | 956,544 | 1 | 1,655,664 | 2,494,231 | 838,567 |
| 1MiB | 65536 | 14,998,464 | 1 | 26,366,953 | 39,551,195 | 13,184,242 |

- Compaction after lowering 1MiB → 8KiB: `saiDiskBytes` = **24**, `probeHits` = **0** (`P1-compaction` line).
- Client path, ordinary user, 8KiB, 64 KiB term: **`GuardrailViolatedException`** (`P1-client` line).

**P2** (`unit-p2IndexesPerQuery.csv`; `liveDiskAfter`/`saiDiskAfter` equal to the before values in every row)

| N (= viewIndexes) | fail | rows | outcome | medianAllocBytes | baseLiveDiskBytes | saiDiskBytes |
|---|---|---|---|---|---|---|
| 8 | −1 / 16 / 64 | 8 / 8 / 8 | ok / ok / ok | 98,032 / 98,032 / 98,032 | 53,004 | 3,840 |
| 32 | −1 / 16 / 64 | 32 / – / 32 | ok / **reject** / ok | 434,648 / 23,800 / 431,864 | 212,016 | 15,360 |
| 128 | −1 / 16 / 64 | 128 / – / – | ok / **reject** / **reject** | 2,948,928 / 44,440 / 44,440 | 847,895 | 61,440 |

Rejections are `QueryReferencingTooManyIndexesException: … attempted to read from too many indexes (32) but max allowed is 16` and
`(128) … max allowed is 16` / `(128) … max allowed is 64`. Allocation slope at fail −1: (2,948,928 − 98,032) / 120 = **23,757 B per
referenced index**.

**P3** (`unit-p3DiskUsage.csv`; max disk size 512 MiB; one round = 1000 × 4 KiB inserts + flush + `updateLocalState`)

| who / fail | rounds | accepted | rejected | first STUFFED (raw bytes) | first FULL (raw bytes) | next round | final raw bytes |
|---|---|---|---|---|---|---|---|
| user / 50 | 66 | 65,000 | 1,000 | round 51 (215,568,134 = 205.6 MiB) | round 64 (269,450,408 = 257.0 MiB; ratio 0.5021) | round 65: 0 accepted, 1000 `GuardrailViolatedException` | 269,450,408 (257.0 MiB) |
| super / 50 | 100 | 100,000 | 0 | round 51 | round 64 (269,574,445) | accepted 1000 in every FULL round | 414,641,423 (395.4 MiB) |
| user / −1 | 100 | 100,000 | 0 | – (state `Not Available` throughout) | – | – | 414,694,007 |
| user / 70 | 92 | 91,000 | 1,000 | round 51 (215,787,400) | round 90 (377,433,598 = 359.9 MiB; ratio 0.70304) | round 91: 0 accepted, 1000 `GuardrailViolatedException` | 377,433,598 (359.9 MiB) |
| user-LWT / 50 | 100 | 100,000 | 0 | round 20 | round 28 (282,193,249) | accepted 1000 in every FULL round | 1,168,009,872 (ratio 2.19; includes Paxos system-table data) |

The last STUFFED rounds before FULL: user/50 round 63 at 265,305,618 B (253.0 MiB, ratio 0.49438); user/70 round 89 at 373,288,819 B
(356.0 MiB, ratio 0.69532).

### 4.2 Readings — cluster tier

One node on `ms0625` (heap 4 GiB, G1, `MemorySwapMax=0` scope); each run's `run.log` holds every command and its output.

**P1** (`run1/cluster/p1-<FAIL>/run.log`; 1000 × 64 KiB rows in `p1big`, 1000 × 4 KiB in `p1small`, default `AllowAllAuthenticator`)

| Observable | 8KiB | 64KiB | 1MiB | 1MiB → 8KiB + `compact` |
|---|---|---|---|---|
| `MemtableIndexBytes` p1big / p1small | **0** / 4,777,312 | 74,985,088 / 4,777,024 | 74,985,376 / 4,776,800 | – |
| heap used after full GC: before → after load (KiB) | 82,662 → 167,178 (Δ 84,516) | 82,565 → 358,262 (Δ 275,697) | 82,661 → 358,361 (Δ 275,700) | – |
| probe count p1big / p1small | **0** / 1 | 1 / 1 | 1 / 1 | **0** / 1 |
| SAI files `du` p1big / p1small (B) | **12,918** / 8,241,898 | 131,331,275 / 8,241,839 | 131,335,234 / 8,241,727 | **12,918** / 8,241,727 |
| `sai_sstable_indexes.per_column_disk_size` p1big | no row | 131,318,381 | 131,322,340 | no row |
| tablestats "Space used (live)" p1big / p1small | 65,901,189 / 12,401,188 | 197,220,259 / 12,401,532 | 197,224,109 / 12,401,349 | – |
| non-SAI SSTable files `du` p1big / p1small (S4-A5) | 65,888,310 / 4,159,329 | 65,889,023 / 4,159,732 | 65,888,914 / 4,159,661 | – |
| `is too large and cannot be indexed` lines | **1000** | 0 | 0 | 1000 (after the compaction) |

Heap delta 64KiB and 1MiB minus 8KiB: 191,181 KiB and 191,184 KiB (186.7 MiB). The "Space used (live)" difference p1big
1MiB − 8KiB (131,322,920 B) equals the SAI-file difference (131,322,316 B) within 604 B.

**P2** (`run1/cluster/p2-<FAIL>/`; one data set of 200 SSTables built once in `p2build`, node restarted per value; order −1, 100, 50)

| Observable | −1 | 100 | 50 | 50, after `nodetool compact` |
|---|---|---|---|---|
| `Data.db` files on disk | 200 | 200 | 200 | 191 (obsolete files not yet deleted at the reading) |
| SAI view rows (= SSTable indexes) / summed `per_column_disk_size` | 200 / 96,000 | 200 / 96,000 | 200 / 96,000 | **1 / 4,575** |
| table `du -sb` (B) | 1,549,970 | 1,549,970 | 1,549,970 | 1,574,130 |
| heap after full GC, before → after the burst (KiB) | 81,199 → 69,329 | 81,013 → 82,814 | 66,980 → 81,439 | 99,335 |
| 1000-query burst (`p2q`) | ok 1000, rows 200 | **ok 0**, fail 1000 | **ok 0**, fail 1000 | ok 10 of 10, rows 200 |
| read-thread allocation per query (JFR, `alloc.py` v2) | 7,068,419 B | 143,789 B | 143,043 B | – |
| `system.log` lines `too many indexes (200) but max allowed is <F>` | 0 | 2002 (1001 queries × 2 lines) | 2002 | – |

The client sees each rejection as `ReadFailure … code=1300 … UNKNOWN from /127.0.0.1:7000` (the `TRACING ON` query too); the guardrail
text is in `system.log`, as an `ERROR … JVMStabilityInspector … RuntimeException: …QueryReferencingTooManyIndexesException: Query
SELECT v FROM verify.p2 WHERE v = 5 LIMIT 5000 ALLOW FILTERING attempted to read from too many indexes (200) but max allowed is 50`
with a stack, once per rejected query. Allocation saved by the guardrail: (7,068,419 − 143,043) / 200 = 34,627 B per referenced index.

**P3** (`run1/cluster/p3-<FAIL>/`; PasswordAuthenticator, max disk size 1 GiB, monitor every 1 s; writer chunks of 2000 × 4 KiB at concurrency 32; CSV `du` is the flushed data directory only)

| Observable | 50 | 70 | −1 |
|---|---|---|---|
| writer chunks / accepted / rejected | 71 / 130,499 / 11,501 | 98 / 182,624 / 13,376 | 132 / 264,000 / **0** |
| first chunk with rejections (CSV `du`) | 41 (k 80,000; 322.4 MB flushed) — chunks 41–43 rejected 3,725, then accepted again | 79 (533.6 MB) — chunks 79–82 rejected, 83–94 accepted, 95 partly | – |
| last chunk with accepted > 0 (CSV `du`) | 68 (307.4 MiB flushed), all later chunks rejected | 95 (614.7 MiB flushed), all later rejected | 132 |
| rejection error | `InvalidRequest … Guardrail replica_disk_usage violated: Write request failed because disk usage exceeds failure threshold` | same | – |
| `du0` → `du1` after flush (B) | 326,291 → **540,441,328 (515.4 MiB)** | 326,317 → **756,188,060 (721.2 MiB)** | 326,319 → **1,092,992,842 (1042.4 MiB)** |
| `local_data_disk_usage` log lines | `50%(Stuffed) exceeds warning threshold of 40%` (22:34:07 UTC); `60%(Full) exceeds failure threshold of 50%, will stop accepting writes` (22:34:08) | `42%(Stuffed)` (22:59:24); `77%(Full) … of 70%` (23:00:26) | none |
| settle wait (D4) | 607 s + 606 s (limit) | 4 s | 3 s |

Controls at 50 (after `du1`): superuser `cassandra` 26 chunks, **52,000 accepted, 0 rejected**; `writer` LWT (`IF NOT EXISTS`) 13 chunks,
**26,000 accepted, 0 rejected**; `writer` plain afterwards 2 chunks, **4,000 rejected**. `du2` = 863,270,289 B (823.3 MiB) =
`du1` + 307.9 MiB (`p3-50-du2-byks.txt`: 862,952,190 B in `verify`). Plateau shift 50 → 70: **+205.8 MiB**.

Early FULL, recorded: in both capped runs the first FULL came while the flushed data were well below the limit (50: 322 MB
flushed, log 60 %; 70: 534 MB, log 77 %), writes were rejected for a few chunks, then accepted again until the real limit. The
log's percentage jumps (50 % → 60 % within 1 s) fit a flush in progress being counted twice — as memtable live data and as the
new SSTable files in `folderSize` (`DiskUsageMonitor.java:138-155`) — an inference, not observed directly.

### 4.3 Conclusion and logic

**Validity.** Both tiers ran every value of §1 on `ms0625` (aarch64). Defects D1–D4 (§3) are extraction, parser and wait-pattern
issues; none changes a reading. Cluster node JVMs ran in a `MemorySwapMax=0` scope (`run.log` cgroup lines). The unit
`testsome` fork (1 GiB heap) ran without one; the node's 8 GiB swap showed 0 B used before (14:39 MST) and after (15:57 MST)
the runs, on 62 GiB of RAM — a gap, not a reading that could be affected unless swapping occurred.

**P1 — `StorageAttachedIndex.java:823` (estimate `positive`).**
- Unit (B2g): row 1 holds — at 8KiB the 65,536-byte terms give `memtableIndexBytes` 0, `probeHits` 0, `saiDiskBytes` 24; at 64KiB and
  1MiB they give 14,998,560 / 14,998,464 (≥ 13,107,200), 1 hit, 26.4 MB SAI disk (≥ 10 MiB). Compaction after lowering to 8KiB
  brings SAI disk to 24 B and hits to 0 (`SSTableIndexWriter` path also enforces it; row 3 excluded). The 4 KiB control is equal
  across the three values (956,544–956,896 B, 1 hit; row 4 excluded). Row 2 excluded (0 B at 8KiB). The `64KiB` boundary indexes a
  65,536-byte term, as `value > threshold` predicts (S4-A2). Client path: `GuardrailViolatedException` for an ordinary user.
  Prediction miss, recorded: "`baseLiveDiskBytes` the same ±10 %" fails as read (13.18 MB vs 39.55 MB) because the counter includes
  the SAI components (D2); counter − SAI is 13,184,242–13,184,351 B in all three, i.e. the base data is not capped.
  **Matched: B2g row 1 → Confirmed — caps.**
- Cluster (B3g): row 1 holds — at 8KiB p1big has `MemtableIndexBytes` 0, SAI files 12,918 B, probe 0, and 1000 `is too large`
  lines; at 64KiB/1MiB 74,985,088 / 74,985,376 B (≥ 65,536,000), 131.3 MB SAI files (≥ 50 MiB), probe 1; heap after GC rises
  186.7 MiB more than at 8KiB (≥ 50 MiB). Compaction at 8KiB: SAI 12,918 B, probe 0. Row 3 (confound): p1small equal across runs
  (4,776,800–4,777,312 B memtable index, 8.24 MB SAI files); base table: tablestats "Space used (live)" differs (65.9 MB vs
  197.2 MB — a B3f miss, recorded) by exactly the SAI bytes (604 B apart), and the non-SAI files are equal (65,888,310–65,889,023 B,
  S4-A5), so it is not a confound. Row 2 excluded. **Matched: B3g row 1 → Confirmed — caps.**
- Observed: index bytes, SAI files, heap, probe results, log lines. Inferred: that the heap delta is the trie (it matches
  `MemtableIndexBytes` to within the base memtable, which is the same in all runs).

**P2 — `QueryController.java:331` (estimate `negative`).**
- Unit (B2g): row 5 holds — at each N (8, 32, 128) `baseLiveDiskBytes` and `saiDiskBytes` are identical for −1, 16, 64, before and
  after the queries (S4-A3); rejections occur exactly where N > fail (32 and 128 at 16; 128 at 64) with the predicted message;
  the positive control N moves disk 53,004 → 212,016 → 847,895 B and SAI 3,840 → 61,440 B. Allocation slope 23,757 B per
  referenced index (≤ 64 KiB; row 7's 1 MiB far away). Rows 6–8 excluded. **Matched: B2g row 5 → Confirmed — does not cap.**
- Cluster (B3g): row 4 holds — at N = 200 the table `du` (1,549,970 B), SAI size (96,000 B) and SSTable count are identical for −1,
  100, 50; heap after GC within 15 MiB (≤ 20 MiB margin); queries fail only at 100 and 50 (`system.log`: `too many indexes (200)
  but max allowed is 100` / `50`, 1001 queries each); compaction moves N to 1 and SAI size to 4,575 B and queries succeed at 50.
  Per-query read-thread allocation 7.07 MB at −1 (≤ 12.5 MiB; row 6's 200 MiB far away) vs 0.14 MB when rejected: saving
  34.6 KB per referenced index (< 1 MiB). Rows 5–7 excluded. **Matched: B3g row 4 → Confirmed — does not cap.**
- Deviation, recorded: the error text reaches the client only as `ReadFailure … UNKNOWN` (B3f expected it in "the error or
  trace"); it is read from `system.log`, where each rejected query also logs an ERROR with a stack. After compaction the
  obsolete `Data.db` files were not yet deleted at the reading (191 files, `du` 1,574,130 B); the SAI view and the query
  outcome, which B3h names as the control, moved.

**P3 — `DiskUsageMonitor.java:194` (estimate `positive`, conditional).**
- Unit (B2g): row 9 holds — user/50 goes STUFFED at round 51 (205.6 MiB), FULL at round 64 (257.0 MiB, ratio 0.5021; round 63 was
  253.0 MiB, so FULL appears within 1 MiB of 256 MiB: row 11 excluded), and round 65 rejects all 1000 with
  `GuardrailViolatedException`; final 257.0 MiB ≤ 262 MiB. user/70: FULL at round 90 (359.9 MiB > 358.4 MiB), round 91 all rejected.
  super/50 and user-LWT/50 accept every write while FULL (395.4 MiB and 1.17 GB raw); user/−1 stays `Not Available` with 0
  rejections over 100 rounds. Row 10 excluded. **Matched: B2g row 9 → Confirmed — caps only on some paths (bypass).**
- Cluster (B3g, decision rule S4-A4): at 50 the last accepted writer chunk is at 307.4 MiB flushed (≤ 560 MiB) and every later
  chunk is rejected with the B3f error; `du1` 515.4 MiB lies in [496, 560]; the log shows `exceeds failure threshold of 50`. At 70
  the last accepted chunk is at 614.7 MiB (≤ 765 MiB), `du1` 721.2 MiB lies in [700, 765]. At −1 nothing is rejected and `du1` is
  1042.4 MiB. The plateau moves by 205.8 MiB from 50 to 70 (B3g row 4: usage follows the knob). Controls: superuser and LWT
  writes all accepted while FULL, `du2` − `du1` = 307.9 MiB (≥ 280 MiB), and the plain writer is rejected afterwards. Row 1
  (P3 confirmed, bypasses confirmed) holds; row 2 (accepted beyond 560/765 MiB) and the LWT-rejected row are excluded.
  **Matched: B3g row 1 → Confirmed — caps only on some paths (bypass).**
- Prediction misses and deviations, recorded: B3f's "accepted = 2000 per chunk until … about 512 MiB, after that rejected"
  is not a single switch — an early FULL (above) rejected 3,725 writes at 50 (chunks 41–43) and 6,354 at 70 (chunks 79–82) before the real limit, and
  writes resumed in between. The cap is therefore soft in both directions: early, transient rejections during a flush, and an
  overshoot bounded by `du1` (≤ +3.4 MiB over 512 MiB at 50; +4.4 MiB over 716.8 MiB at 70, after the memtable is flushed).
- Observed: accepted/rejected counts, errors, `du`, log lines. Inferred: the memtable share at rejection time (≈ 512 MiB −
  flushed `du`) and the flush double-count explanation of the early FULL.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

Each raw file was opened again after the conclusions were written, and the numbers recomputed by a fresh script, not
copied from the tables (unit: from `ant-<method>.log.gz`, not `unit-*.csv`; cluster: from the per-run txt/CSV/JSON files and
`logs/system.log.gz`).

| Part | Check | Holds? | Note |
|---|---|---|---|
| 1 | Unit P1 numbers (6 cells, compaction, client) | holds | all equal to the ant log; counter − SAI 13,184,242–13,184,351 B |
| 2 | Unit P2 numbers, disk before = after, rejection pairs (N, fail) | holds | `liveDiskAfter`/`saiDiskAfter` equal in all 9 rows; rejections only for (32,16), (128,16), (128,64); slope 23,757 B |
| 3 | Unit P3 transitions and totals | holds | FULL at 257.0 / 359.9 MiB; 0 accepted after FULL for user/50 and user/70; super and LWT accept 35,000 / 71,000 after FULL |
| 4 | Cluster P1 numbers incl. probe order | holds after correction of my first re-read | a glob printed `compacted` before `memtable`; the two probe files read separately: memtable 1/1, compacted 0/1, as in §4.2 |
| 5 | Cluster P2 numbers, log counts per threshold | holds | 2002 lines with `max allowed is 100;` and 2002 with `is 50;` in the cumulative log, 0 at −1; JFR v2 per-query values |
| 6 | Cluster P3 CSV totals, last accepted chunk, tail all rejected, `du1`, controls | holds | 50: 130,499 / 11,501, last accepted chunk 68, 515.4 MiB; 70: 182,624 / 13,376, chunk 95, 721.2 MiB; −1: 264,000 / 0, 1042.4 MiB |
| 7 | Inferred: P1 heap delta = trie bytes | holds as inference | heap Δ (186.7 MiB extra) is larger than `MemtableIndexBytes` (71.5 MiB); the excess is not explained by the readings; it moves the same way as the observed index bytes, and the cap conclusion rests on `MemtableIndexBytes`, SAI files and probe, which are observed |
| 8 | Inferred: P3 early FULL from flush double counting | not needed for the verdict | the verdict uses the last accepted chunk, the tail and `du1`; the explanation is offered as feedback only |
| 9 | Logic: does the constraint cap usage, and does usage follow it? | holds | P1: SAI bytes per term are 0 above the knob and full below it, at 3 values, both paths (memtable, compaction); P2: disk, SAI and retained heap flat across 3 values while N and compaction move them — only a transient per-query allocation (≈ 24–35 KB per index) is saved; P3: data plateaus at the knob (515 → 721 MiB, none at −1) for ordinary users, not for superuser or LWT |

### 5.2 Run 2?

Not run. The conclusions rest on observed readings (the two inferences in parts 7 and 8 are not load-bearing), and the
bypasses P3 confirms are observed directly (every superuser and LWT write accepted while FULL, in both tiers). A run 2 would
be the README's insurance for a confirmed bypass; that is an owner call.

## 6. Run 2 — fresh AI session (optional)

Not run.

## 8. Verdict — AI

**Stage-3 estimates:** P1 `positive`, P2 `negative`, P3 `positive` (conditional). **Outcome class:** P1 **true positive**; P2
**true negative**; P3 **true positive** (caps with recorded bypasses).

**Claims tested** (B1): P1 — with term size S above `sai_string_term_size_fail_threshold`, SAI memtable-index bytes, SAI disk
bytes and heap per indexed row stay near zero, and raising the threshold above S makes them grow by at least S per row. P2
(negative) — `sai_sstable_indexes_per_query_fail_threshold` does not change node disk usage, SAI disk usage or retained heap;
it only makes queries over more indexes than the threshold fail. P3 — with authentication on, ordinary-user writes stop once
data-directory usage (plus memtables) passes `fail` % of the configured total; data size plateaus there, while superuser and
LWT writes continue past it. "Confirmed" means the claim held.

| Tier | Place | Verdict (row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|---|
| Unit | P1 `StorageAttachedIndex.java:823` | Confirmed (B2g row 1) | caps | run 1 + self-check | 2026-12-02 |
| Unit | P2 `QueryController.java:331` | Confirmed (B2g row 5) | does not cap | run 1 + self-check | 2026-12-02 |
| Unit | P3 `DiskUsageMonitor.java:194` | Confirmed (B2g row 9) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-02 |
| Cluster | P1 | Confirmed (B3g row 1) | caps | run 1 + self-check | 2026-12-02 |
| Cluster | P2 | Confirmed (B3g row 4) | does not cap | run 1 + self-check | 2026-12-02 |
| Cluster | P3 | Confirmed (B3g row 1) | caps only on some paths (bypass) | run 1 + self-check | 2026-12-02 |

**Positive controls:** P2 (the negative place) — unit: N 8 → 32 → 128 moves disk 53,004 → 847,895 B and SAI 3,840 → 61,440 B
with the same instruments; cluster: major compaction moves the SAI view 200 → 1 index and 96,000 → 4,575 B and makes the
rejected query succeed at 50. P1 and P3 have their own knob-off controls (S 4096 rows; `−1`; superuser and LWT writers).

**One-line reasons:** P1 — estimate positive; 64 KiB terms get 0 B of SAI memtable index and SAI disk (and no probe hit) at
8KiB, but 75 MB / 131 MB at 64KiB and 1MiB, in both tiers and on the compaction path: TP. P2 — estimate negative; disk, SAI
size and retained heap identical across −1/16/64 (unit) and −1/100/50 (cluster) while N and compaction move them; only a
transient ≈ 24–35 KB per referenced index is saved: TN. P3 — estimate positive; ordinary-user data plateau at 257 / 360 MiB
(unit) and 515 / 721 MiB (cluster) for 50 / 70 % and not at −1, while superuser and LWT writes pass it: TP with recorded bypasses.

**Feedback filed:** section D of `~/writeup-ext/out/o207/case-amended.md` (dated 2026-12-02), with B5 (S4-A1–A5). Nothing
committed (outside the repo, as instructed).
