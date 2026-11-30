# MAX_ARRAY_SIZE-checkedArraySizeCast-size--autonomous — stage-4 results  <!-- file: results/MAX_ARRAY_SIZE-checkedArraySizeCast-size--autonomous.md; written outside the repo at ~/writeup-ext/out/o173/results.md -->

> **Case:** `MAX_ARRAY_SIZE-checkedArraySizeCast-size--autonomous` (stage-3 order 173, extension set, band B; filed case file `experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/cases/MAX_ARRAY_SIZE-checkedArraySizeCast-size--autonomous.md`; the amended copy is `~/writeup-ext/out/o173/case-amended.md`, outside the repo)
>
> **Status:** verdict filed (run 1 + self-check; no run 2), 2026-11-29
>
> **Outcome class:** **true positive** (estimate `positive`; unit and cluster tiers both Confirmed — caps)
>
> **Agent:** autonomous (the suffix of the case-file stem). Below, "§9a" means each tier's predictions and readings table: B2f/B2g for the unit tier and B3f/B3g for the cluster tier; "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback section is section D. Run as Jingsong by a fresh stage-4 agent on 2026-11-29 (MST; 2026-11-30 UTC). The earlier copy `~/writeup-ext/out/o173/MAX_ARRAY_SIZE-…--autonomous.md` (2026-11-24) is byte-identical to the filed file and was not otherwise used; no earlier stage-4 attempt left a run folder on the node.

## 1. Before run 1: design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Filed at repo commit `fbf13e8c0`; repo HEAD at the audit `bd3b62711`. sha256 as filed: `b0ba4d6c570655a36d7dc4bcd0367ce15ddf5bc1aed0d4652db608e0fb139d04` (matches `_INDEX.md` §4). The audit added 5 dated amendment notes (2026-11-29) before any reading; **sha256 after them, frozen at 2026-11-30T02:25:49Z before any harness run: `6d8cf34b21843e6eebcbd5f5ecdfb0649db6a37f3dd263aa89eef7f429a6c180`**. Runbook defect D1 (§3, an instrument fix in the B2a probe, B2f/B2g unchanged) was applied after unit attempt 1; **re-frozen at 2026-11-30T02:30:16Z: `3a0ead47647253dbb945c6388763d76247da9790b30725b8a212138d9efa501a`** — the version both tiers' run 1 used (`run1/frozen-sha256.txt`). For the hash with section D filled, see §8. |
| **Harness** | `~/writeup-ext/out/o173/harness/`, not committed (outside the repo by instruction): `org/apache/cassandra/io/util/DobCapProbe.java` and `JfrDob.java` (B2a texts, verbatim except D1), `load.py`, `read.py` (B3c, verbatim), `HeapPoll.java` (amendment 2, JMX heap sampler), `org/apache/cassandra/io/util/JfrKnownAnswer.java` (instrument check), `unit.sh` (B2e), `cluster.sh` (B3a prep and B3e), `case-as-filed.md`. md5s: `cluster.sh` 5bf45e03…, `HeapPoll.java` 3e02f455…, `JfrDob.java` 3e487916…, `load.py` 16c1d20d…, `DobCapProbe.java` 4a626423… (after D1), `JfrKnownAnswer.java` 45ad9b7f…, `unit.sh` ab0736dc…; `read.py` and `clientcheck.py` were changed by D2/D3 (final `read.py` = the B3c text with `idle_heartbeat_interval=0, protocol_version=4`) |
| **Instrument checks** | (1) **JfrDob known answer** (`run1/unit/check.log`): one heap DOB grown by 1 MiB writes to ≥ 10,000,000 B ends at capacity 16,777,216; JfrDob reported `MAX_ALLOCATION_SIZE=16777232` (= 16,777,216 + 16-byte header) — the reader sees DOB growth allocations with the expected header. (2) **Patched class** (`run1/unit/unit-driver.log`): `diff` shows only line 118 changed; `javap -constants` of `$W/patched` shows `MAX_ARRAY_SIZE = 268435448`; at the cluster tier `javap` of the stock jar shows 2147483639 and of the patched jar 268435448 (`run1/cluster/cluster-driver.log`). (3) **Loaded constant** (after D1): each unit log's first line prints the reflectively read constant and the class's code source (`build/classes/main` stock, `u/patched` patched). (4) **HeapPoll**: a 3-sample known-answer call against the started node printed plausible heap values (704,643,072 B at attempt 1; `cluster-driver.log` for attempt 3). (5) **Client** (D3): `run1/cluster/clientcheck/` timings of v4 vs v5 reads. |
| **Tiers and values** | **Unit (B2):** one heap or direct DOB written 1 byte at a time until it throws; U1 stock heap + JFR, U2 stock direct, U3 stock heap with `DOB_DOUBLING_THRESHOLD_MB=4096`, U4 patched (256 MiB − 8) heap + JFR, U5 patched direct. **Cluster (B3):** one node, 12 GiB heap; one partition of N rows × 1 MiB read with paging off; stock N = 1000, 2600, 1800, 400; patched N = 200, 400. |
| **Audit bottom line** | **Ready after amendments** (2026-11-29) |

### 1.1 Design audit

Estimate: **positive**. `MAX_ARRAY_SIZE` (`Integer.MAX_VALUE − 8` = 2,147,483,639) is a hard-coded constant; the claim (B1) is that no growable `DataOutputBuffer` grows above it: growth is clamped to it (`DataOutputBuffer.java:124`) and the next growth fails with `BufferOverflowException` (`:153`), never `IllegalArgumentException` from the given line `:131`; with a smaller rebuilt constant the buffer stops at the smaller value.

Citations spot-checked against the pinned source (`systems/cassandra/source/`, `cassandra-5.0.9`, `git status` clean; the node's `cassandra-base` copies of `DataOutputBuffer.java`, `BufferedDataOutputStreamPlus.java` and `ReadResponse.java` have the same md5 as the repository's):
- `DataOutputBuffer.java:48` (`DOUBLING_THRESHOLD`, a runtime `static final long`, not a compile-time constant), `:53-92` (scratch buffer, recycle-or-trim on `close()`, `DIRECT` default), `:57` (initial 128), `:118` (the constant), `:121-133` (the two casts; the given line `:131`), `:149-155`, `:158-172`, `:174-188` — all as A3 states.
- `BufferedDataOutputStreamPlus.java:127-138` (`write(ByteBuffer)` fills the remainder and calls `doFlush(rest)`), `:141-147` (`write(int)` → `doFlush(1)`).
- `MAX_ARRAY_SIZE` is referenced by no other class under `src/java` (`JVMStabilityInspector.java:202` is a comment), so recompiling `DataOutputBuffer.java` alone changes it for the node (A1's claim holds; checked by `grep`).
- `ReadResponse.java:181-209` (`LocalDataResponse.build` serializes into one `new DataOutputBuffer()`), `StorageProxy.java:2197-2253` (`LocalReadRunnable` → `createResponse`; a throwable reaches `handler.onFailure(…, UNKNOWN)` and is rethrown).
- `bin/cassandra.in.sh:31-43` puts only `build/apache-cassandra-*.jar` (not `build/classes/main`) on the node's classpath, so B3a's `jar uf` of the patched classes is what the node loads.
- `Config.java:285` (`native_transport_max_frame_size` 16 MiB is read only by the inbound `Envelope.Decoder`, `Envelope.java:197`), `:1399` (`native_transport_timeout` is a real key), `conf/jvm-server.options:137` (`-XX:+PerfDisableSharedMem`), `conf/cassandra-env.sh:229` (`LOCAL_JMX=yes`), `:307` (`JVM_EXTRA_OPTS` appended).

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: capacity in bytes of one DOB's backing `ByteBuffer`, heap or direct. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Partly (constant: 2 values + operand sweep) | A1: not settable. B2b/B3b vary it by a rebuild (stock and 256 MiB − 8) and sweep the operand across each cap (cluster N = 200/400 patched, 400/1000/1800/2600 stock); the growth-policy control (U3) is a third arm. Two constant values plus the operand sweep answer "does it cap?"; noted, not blocking. |
| A. Core question | real resource measured, not only the counter | Met | B2d: `heapDelta` after GC, JFR allocation sizes, the JVM's direct pool; B3d: JFR allocation sizes on the node and heap used. Gap named (B2d/B3d): the copy window in `expandToFit` is inferred. |
| A. Core question | usage driven to the limit and past it | Met | B2c: writes until the throw; B3c: N = 2600 (S ≈ 2.73 GB > cap) and patched N = 400 (0.42 GB > 268 MB). |
| B. Logic | mapped "How this verifies" block | Met | Hypothesis B1; test B2b–e / B3b–e; prediction B2f / B3f; refuted-if = B2g rows 2, 3, 6 and B3g rows 2, 3. |
| B. Logic | prediction in numbers | Met | Exact final capacities (2,147,483,639; 268,435,448), the exact growth sequence, JFR sizes with header, the throwing line. |
| B. Logic | every plausible outcome has a row | Met | Rows for confirmed, bypass, patch not effective, line 131 fired, OOM first, growth-policy dependence, positive control failing, timeout cancellation (B3g). |
| B. Logic | confirmation needs ceiling and direct disallow evidence | Met | B2g/B3g row 1: final capacity at the constant **and** BOE from `:153`. |
| B. Logic | alternatives and their controls | Met | B2h/B3h: U3 (growth policy), stock vs patched (constant vs JVM array limit), below-cap reads (positive control), `javap -constants` check, the first-line check of the loaded constant (found defective in run 1, D1). |
| C. Specific | a human can follow it | Met | A3 step list, B1. |
| C. Specific | an AI can run it without re-deriving | Met | Probe, reader, load/read scripts and commands are given verbatim. |
| C. Specific | values, commands, observables exact | Partly → Met | B3d's `jstat` cannot attach to a Cassandra node (`-XX:+PerfDisableSharedMem`): replaced by a JMX sampler of the same quantity (amendment 2). B3e/B3h disagreed on whether stock N = 400 is optional: run (amendment 4). |
| D. Runnable | prerequisites exist or are listed | Partly → Met | `ms0604`: JDK 11.0.33, Ant 1.10.12, a built `/mydata/s4/cassandra-base` with `src/`. No `python3 -m venv` (no `ensurepip`): the bundled driver of the same version is used (amendment 3). |
| D. Runnable | workload arithmetic | Met | Unit: ≤ 3.7 GB heap or direct per JVM in a 10 GiB heap / 6 GiB direct cap; cluster: 12 GiB heap, stock-2600 transient ≈ 3.9 GB; disk ≈ 6 GB of SSTables (incl. drop snapshots) + ≤ 2 GB commit log + JFR, against 30 GB free; node 62 GiB RAM, 8 cores. |
| D. Runnable | load-bearing citations spot-checked | Met | All match (list above). |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | B2a: paths on the node and the pre-built copy (`cp -a /mydata/s4/cassandra-base`, then `ant jar`). | Applied, amendment note in B2a | Environment mapping. |
| 2 | B3d: sample heap used with a JMX client (`HeapPoll.java`, 500 ms, `java.lang:type=Memory` `HeapMemoryUsage.used`) instead of `jstat`. | Applied, amendment note in B3d | `jstat` cannot attach (`conf/jvm-server.options:137`); same observable. |
| 3 | B3a: the client uses the bundled `cassandra-driver` 3.29.0 (`lib/cassandra-driver-internal-only-3.29.0.zip`) on `PYTHONPATH`. | Applied, amendment note in B3a | No `venv` on the node; same driver version. |
| 4 | B3e: stock list `1000 2600 1800 400` (both optional runs done), patched `200 400`. | Applied, amendment note after B3e | B3h needs stock 400 as the same-N control. |
| 5 | B3f: record the source-derived growth on the read path (first growth to 1 MiB + header; stock 1000 ends ≈ 1,146.7e6, stock 1800 reaches the cap and fits, stock 2600 grows 1,720.0e6 → cap → BOE; patched 200 ≈ 226.5e6, patched 400 → 268,435,448 → BOE). | Applied as an informational note; no prediction or row changed | All inside the filed intervals; it sharpens the self-check. |
| 6 | Stage 3: a probe compiled against the stock classes inlines a `static final int` constant; read it reflectively when the run swaps the class (found as D1). | Not applied (stage 3 method note) | General. |
| 7 | Stage 3: with only two values of a hard-coded constant, add a third patched value (e.g. 1 GiB − 8) if a dose-response is wanted. | Not applied (stage 3) | The two-value design plus the operand sweep answers the question. |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-29 19:21–20:25 MST (2026-11-30 02:21–03:25 UTC), node lock held throughout |
| Node (CloudLab name and type) | `ms0604` = `node2.jason92-326377.misconfiguration-pg0.utah.cloudlab.us`, Utah m400, **aarch64**, 8 cores, 62 GiB RAM |
| OS and kernel | Ubuntu 22.04.1 LTS, `5.15.0-191-generic` |
| JDK | OpenJDK 11.0.33+9-post-1ubuntu1-22.04.1 |
| Ant | 1.10.12 |
| Local source copy | `cp -a /mydata/s4/cassandra-base` (from the repository's `systems/cassandra/source/`, `cassandra-5.0.9`; three relevant files md5-checked against repo HEAD `bd3b62711`), `ant jar` `BUILD SUCCESSFUL` in 33 s |
| Case-file commit / harness | case file at `fbf13e8c0` + the amendments of `case-amended.md` (versions in §1); harness outside the repo (§1) |
| Storage for node data | `/mydata/jingsong-cass-s4/o173/{u,c}/` on the node's local `/mydata` (39 GB volume, 30 GB free at start) |
| Client | Python 3.10.12 with Cassandra's bundled `cassandra-driver` 3.29.0 (pure Python), native protocol v4 (D3) |
| Full logs | node: `/mydata/jingsong-cass-s4/o173/` (1.4 MB of logs left; bulk data, source copies and JFR files deleted); copies: `~/writeup-ext/out/o173/run1/` (`unit/`, `cluster/` incl. the six node JFR files of ≈ 0.5 MB, `cluster/attempt1/`, `cluster/attempt2/`, `cluster/clientcheck/`) |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| D1 | run 1, unit attempt 1 | B2a probe / B2e first-line check, B2g row 3 | `DataOutputBuffer.MAX_ARRAY_SIZE` is a compile-time constant; javac inlined the stock value into `DobCapProbe`, so U4/U5 printed `MAX_ARRAY_SIZE=2147483639` although the patched class was loaded (their `finalCap` was 268,435,448) — B2e's "void unless the first line shows 268435448" could never pass (`run1/unit/attempt1/`). | Read the constant reflectively, print the class's code source, use it for the L131 sanity call. | Applied 2026-11-29; B2f/B2g unchanged; **unit tier restarted from the copy and build** | sha256 `3a0ead47…501a` |
| D2 | run 1, cluster attempt 1 | B3c `read.py` | Stock N = 1000 (the positive control): the node completed the read (JFR DOB growth to 1,146,649,584 B, no BOE, no `ERROR`) but the client failed after 91 s with `ConnectionShutdown('Connection heartbeat timeout after 30 seconds')` (`run1/cluster/attempt1/read-src-1000.log`). | `idle_heartbeat_interval=0` in `read.py`. | Applied 2026-11-29; B3f/B3g unchanged; cluster tier restarted | `22386a06…7630` |
| D3 | run 1, cluster attempt 2 | B3c `read.py` | With D2, the stock-1000 read was still decoding in the client after 18 min at 100 % CPU (node side again complete: `run1/cluster/attempt2/jfrdob-src-1000.txt`, max 1,146,649,584, no BOE); stopped. Instrument check on the same node (`clientcheck.py`, separate keyspace): 64 MiB read 0.5 s at v4 / 5.3 s at v5; 256 MiB 2.1 s at v4 / 208.4 s at v5 — quadratic at v5 in the pure-Python driver. | `protocol_version=4` in `read.py` (client framing only; the node's read path does not depend on it). | Applied 2026-11-29; B3f/B3g unchanged; cluster tier restarted (attempt 3 = run 1) | `d39e096b…b365` |

## 4. Run 1

**Scope:** unit tier U1–U5 (attempt 2, after D1) and cluster tier stock N = 1000, 2600, 1800, 400 and patched N = 200, 400 (attempt 3, after D2 and D3), all at the frozen versions in §1. **Command logs:** `run1/unit/unit-driver.log`, `run1/cluster/cluster-driver.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/u1.log` … `u5.log`; first line of each: the loaded constant and its code source)

| Run | Loaded constant | Growths (after 128) / last sizes | Outcome | Memory | Evidence |
|---|---|---|---|---|---|
| U1 stock heap + JFR | 2147483639 (`build/classes/main`) | 27; … 1,019,215,872, 1,528,823,808, **2,147,483,639** (the `allocs` list = the values passed at `:178`) | `BOE at …validateReallocation(DataOutputBuffer.java:153)`, `written=2147483639`, `finalCap=2147483639` | `heapDelta=2,147,478,688`; JFR `MAX_ALLOCATION_SIZE=2147483656`, 15 DOB growth events, none larger | `u1.log` |
| U2 stock direct | 2147483639 | 27, same sizes; every GROW line has `direct` = capacity | BOE at `:153`, `written=2147483639` | `directDelta=2147483639` at END; after `close()` `cap=128 directDelta=128` | `u2.log` |
| U3 stock heap, threshold 4096 | 2147483639, `DOUBLING_THRESHOLD_MB=4096` | 24; … 536,870,912, 1,073,741,824, **2,147,483,639** | BOE at `:153`, `written=2147483639` | `heapDelta=2,151,690,104` | `u3.log` |
| U4 patched heap + JFR | **268435448** (`u/patched/`) | 22; … 134,217,728, 201,326,592, **268,435,448** | BOE at `:153`, `written=268435448` | `heapDelta=272,628,096`; JFR `MAX_ALLOCATION_SIZE=268435464` (10 events) | `u4.log` |
| U5 patched direct | 268435448 (`u/patched/`) | 22, same sizes; `direct` = capacity on every GROW line | BOE at `:153`, `written=268435448` | `directDelta=268435448`; after close 128 | `u5.log` |
| all | — | — | `L131 direct: IAE as expected` in all five; no run ended with `IAE (line 131 fired)` or `OOM` | — | `u1`–`u5.log` |

**Cluster tier** (`run1/cluster/`; one node, 12 GiB heap; every read on `ReadStage-2`)

| Variant, N | S (SSTable bytes added) | Max DOB `allocationSize` (JFR) | DOB growth sizes above 50 MB | Read (client) | system.log | Heap used (500 ms JMX), baseline → max | Evidence |
|---|---|---|---|---|---|---|---|
| stock 1000 | 1,048,697,938 | **1,146,649,584** | 67.1e6 … 764.4e6, 1,146.6e6 | `READ_OK rows=1000 bytes=1048576000 secs=9.1` | BOE lines Δ 0, IAE Δ 0 | 3.22e9 → 8.96e9 | `read-src-1000.log`, `jfrdob-src-1000.txt`, `heap-src-1000.log` |
| stock 2600 | 2,726,608,629 | **2,147,483,656** (= 2,147,483,639 + 17 B header/alignment) | … 1,146.6e6, 1,719.97e6, **2,147.48e6** | `READ_FAIL ReadFailure … code=1300 … failures: UNKNOWN from localhost/127.0.0.1:7000 secs=4.0` | **1 BOE**: `ERROR [ReadStage-2] … RuntimeException … PartitionSerializationException … at ReadResponse$LocalDataResponse.build(ReadResponse.java:201) … StorageProxy$LocalReadRunnable.runMayThrow(StorageProxy.java:2211) … Caused by: java.nio.BufferOverflowException at DataOutputBuffer.validateReallocation(DataOutputBuffer.java:153) ← calculateNewSize(:171) ← expandToFit(:178)`; IAE Δ 0 | 5.64e9 → 9.62e9 (rise 3.98e9) | `read-src-2600.log`, `jfrdob-src-2600.txt`, `boe-full-src.txt`, `heap-src-2600.log` |
| stock 1800 | 1,887,655,920 | **2,147,483,656** | … 1,146.6e6, 1,719.97e6, 2,147.48e6 | `READ_OK rows=1800 bytes=1887436800 secs=16.5` | BOE Δ 0, IAE Δ 0 | 4.41e9 → 11.25e9 | `read-src-1800.log`, `jfrdob-src-1800.txt` |
| stock 400 | 419,492,147 | **509,622,048** | 67.1e6 … 339.7e6, 509.6e6 | `READ_OK rows=400 secs=3.6` | BOE Δ 0, IAE Δ 0 | 11.02e9 → 12.34e9 | `read-src-400.log`, `jfrdob-src-400.txt` |
| patched 200 | 209,749,991 | **226,498,696** | 67.1e6, 100.7e6, 151.0e6, 226.5e6 | `READ_OK rows=200 secs=1.9` | BOE Δ 0, IAE Δ 0 | 1.38e9 → 2.55e9 | `read-src-patched-200.log`, `jfrdob-src-patched-200.txt` |
| patched 400 | 419,492,115 | **268,435,464** (= 268,435,448 + 16) | 67.1e6 … 226.5e6, 268.4e6 | `READ_FAIL ReadFailure … code=1300 … secs=0.5` | **1 BOE**, same stack (`ReadResponse.java:201`, `DataOutputBuffer.java:153`); IAE Δ 0 | 3.54e9 → 4.85e9 | `read-src-patched-400.log`, `jfrdob-src-patched-400.txt`, `boe-full-src-patched.txt` |

Both variants: `OutOfMemoryError` appears only in the logged JVM arguments (`-XX:+HeapDumpOnOutOfMemoryError`), `QueryCancelledException` count 0 in `debug.log`, the only `ERROR` line is the BOE (`errwarn-src*.txt`); node stopped with `nodetool stopdaemon`, "nothing left" checked (`cluster-driver.log`).

### 4.2 Conclusion and logic

1. **Validity.** Unit: each run loaded the intended constant [observed: first line of `u1`–`u5.log`, code source `build/classes/main` or `u/patched/`], ran to the throw [observed: END lines], and the JVM limits were not reached (no OOM) [observed]. Cluster: the stock and patched jars hold 2147483639 and 268435448 [observed: `javap` in `cluster-driver.log`]; each partition reached its intended size S [observed: `du` deltas = N × ≈ 1.0486e6]; reads ran with the 600 s timeouts and no cancellation [observed: `QueryCancelledException` 0]; flush before each read and one read at a time [observed: driver log]. The over-cap reads (stock 2600, patched 400) drove the buffer to its cap [observed: JFR max at the cap]. **Valid.**
2. **Readings.** Nothing contradicts another reading. Heap used includes uncollected garbage (500 ms samples of `used`), so the B3f heap clause is only roughly checkable: stock 2600 rise 3.98e9, inside the predicted 3.6–4.3 GB; patched 400 rise 1.31e9 against "≈ 0.2 + 0.27 GB read-attributable" — the excess is consistent with young-generation garbage from reading 400 × 1 MiB cells [inferred: heap `used` is not read-attributable]; this clause is not a B3g row condition. U1 `heapDelta` is 4,951 B below 2,147,483,639 (baseline noise) [observed].
3. **Matched rows.** **B2g row 1** "Final capacity = constant value (stock and patched), BOE from line 153, no allocation above it": final capacity 2,147,483,639 (U1–U3) and 268,435,448 (U4, U5) [observed], BOE at `DataOutputBuffer.java:153` in all five [observed], JFR max = constant + header in U1/U4 and `allocs` never above the constant [observed]. **B3g row 1** "stock 2600 and patched 400 stop at exactly their constant and fail with BOE; below-cap runs succeed": max DOB allocation 2,147,483,656 and 268,435,464 = constant + header [observed: `jfrdob-src-2600.txt`, `jfrdob-src-patched-400.txt`], one BOE each through `LocalDataResponse.build` and `DataOutputBuffer.java:153` [observed: `boe-full-src*.txt`], client `ReadFailure` [observed]; below-cap stock 1000, 1800, 400 and patched 200 read OK with no BOE [observed].
4. **Excluded rows.** B2g: row 2 (bypass) — no GROW or JFR size above constant + header; row 3 (patched stops at stock or keeps growing) — U4/U5 stop at 268,435,448 with the patched constant loaded; row 4 (IAE from 131) — none; row 5 (OOM) — none; row 6 (U3 ≠ U1) — both 2,147,483,639; row 7 (no growth) — 27/22 growths. B3g: row 2 (allocation > constant + 24 B) — max 2,147,483,656 and 268,435,464; row 3 (stock 2600 reads OK) — `ReadFailure`; row 4 (IAE from 131) — IAE Δ 0; row 5 (OOM) — none; row 6 (timeout cancellation) — 0; row 7 (no DOB allocations in stock 1000) — 14 events up to 1,146,649,584.
5. **Observed vs. inferred.** Inferred: (a) the JFR `expandToFit` allocation is the DOB's new backing array, so its size − header is the capacity (supported by the known-answer check and by U1/U4, where the `allocs` list and JFR agree); (b) the cluster-tier BOE and the max allocation belong to the same read (one read at a time, both on `ReadStage-2`, BOE timestamp within the read window); (c) heap-used excess is garbage, not read-held data (item 2).
6. **Deviations and gaps.** Three runbook defects (§3), each fixed without changing a prediction or row, each tier restarted. Environment mapping (amendments 1, 3). Node is aarch64, not x86. The transient overlap of old and new buffers inside `expandToFit` is not observed directly (only the sizes, and a stock-2600 heap rise of 3.98e9 that matches 1.72e9 + 2.15e9). Line 131 was never observed firing on any path, as A3 predicted; it is reachable only by direct call (the L131 sanity call threw IAE).
7. **Core question.** The constant caps the capacity of one growable `DataOutputBuffer`, and usage follows it: with 2,147,483,639 the buffer stops there in a test JVM (heap and direct) and on a real node's read path, and with 268,435,448 it stops at 268,435,448 under the same workloads (parts 3, 4); the disallow branch is the BOE at `DataOutputBuffer.java:153`, whose effect on the node is a failed read (part 3); the growth policy does not change the cap (U3). The cap is per buffer; the node's heap during the stock-2600 read rose ≈ 4 GB, about 1.85× the cap, because of the last copy (part 6).

**Conclusion (one line):** unit B2g row 1 — confirmed; cluster B3g row 1 — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read the first lines of `u1`–`u5.log` (constant + code source), the two `javap` lines and the `du` lines in `cluster-driver.log`, the `QueryCancelledException`/`OutOfMemoryError` counts (the single OOM match is the JVM-arguments line, checked in both `system.log`s). |
| 2. Readings | yes | Re-computed heap baselines/maxima from the six `heap-*.log` files; the patched-400 heap excess is recorded as not decidable, not as support. |
| 3. Matched row | yes | Re-read the END lines (`finalCap`, BOE frame, `allocs`), the JfrDob summaries in `u1.log`/`u4.log`, `jfrdob-src-2600.txt`/`-patched-400.txt` (max lines), `boe-full-src.txt`/`-patched.txt` (stack: `ReadResponse.java:201`, `StorageProxy.java:2211`, `DataOutputBuffer.java:153/171/178`), and the six `read-*.log` lines. |
| 4. Excluded rows | yes | Each refuting row has its reading above; U3's `allocs` list re-read (pure doubling to 1,073,741,824, then the clamp). |
| 5. Observed vs. inferred | yes | (a) known answer 16,777,232 = 16,777,216 + 16 in `check.log`, and U1 JFR max 2,147,483,656 vs `allocs` last 2,147,483,639; (b) one read per window, the stock-2600 read started at 03:12:32.7 UTC (driver ms 1796008352724) and failed after 4.0 s; the BOE is logged at 03:12:37.8 UTC; (c) labelled as inferred and not used. |
| 6. Deviations and gaps | yes | §3 defects re-checked against `attempt1/`, `attempt2/`, `clientcheck/`; none changed B2f/B2g/B3f/B3g. |
| 7. Core question | yes | Ceiling follows the constant (two values, both tiers) and the disallow branch fired (BOE at `:153`) — the two things B2g/B3g row 1 require. |

### 5.2 Run 2?

**No** (2026-11-29). The conclusion rests on observed readings (exact capacities and exception frames), every §5.1 part holds, and the result confirms the case without a bypass.

## 6. Run 2

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, both tiers `caps`.

**Claim tested (B1):** no single growable `DataOutputBuffer` reaches a capacity above `MAX_ARRAY_SIZE` (2,147,483,639, or the patched value); a workload needing more stops at exactly that capacity and the next growth fails with `BufferOverflowException` from `DataOutputBuffer.java:153`, never `IllegalArgumentException` from line 131; with a smaller patched constant the buffer stops at the smaller value.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1 (final capacity = 2,147,483,639 stock / 268,435,448 patched, heap and direct, BOE at `:153`, growth policy irrelevant) | caps | run 1 + self-check | 2026-11-29 |
| Cluster | **Confirmed** — B3g row 1 (stock 2600 → 2,147,483,656 B allocation then BOE and `ReadFailure`; patched 400 → 268,435,464 then BOE; stock 400/1000/1800 and patched 200 read OK) | caps | run 1 + self-check | 2026-11-29 |

**Positive control:** not required (positive estimate); the below-cap reads and the GROW sequences moved usage as predicted.

**Notes for the index:** the given line 131 is a redundant guard that never fired on any path (as the case says); the binding enforcement is lines 124 + 152-153. The cap is per buffer and allows a transient ≈ 1.72e9 + 2.15e9 B during the last growth.

**Feedback filed:** section D of the amended copy `~/writeup-ext/out/o173/case-amended.md` (dated 2026-11-29), with amendments 1–5 (audit) and D1–D3 (runbook defects) next to the text they change. Final sha256 with section D: `9d507a229d8e590b4d90f81c5dca72e13b600b17a7d7fb6dd57fd22cace2b640`. Nothing was written to the repository (by instruction); `_INDEX.md` §4, the row in `_INDEX.md`, `writeup-set-ext.csv` order 173 and HANDOFF are left for the caller.

