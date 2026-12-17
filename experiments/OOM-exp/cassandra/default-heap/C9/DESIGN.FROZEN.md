# C9 at the shipped default budget (A11 batch A1, W1) — design

*Written 2026-12-17 (EST) by a fresh worker that did not design, run or analyse C9's stage 2 or 3-b. Node `pc34` only
(lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 C9 …`, checked 09:31 EST, never changed); run data
`pc34:/mydata/jingsong-oom/a11-C9/`. Final place of this file: `experiments/OOM-exp/cassandra/default-heap/C9/`.*

Case: [C9 case file](../../cases/compressed_read_ahead_buffer_size--range-read-scanner-per-sstable/compressed_read_ahead_buffer_size--range-read-scanner-per-sstable.md)
(stage 2: `verified-OOM · convergence by multiplicity · deployment`; verified test arm **T2**: 4,096 MiB heap / 2,048 MiB
direct, N = 2,000 sstables, C = 40 paged full scans, direct OOM 3/3 at 6–17 s); stage 3-b:
[`../../stage3b-client-trigger/C9.md`](../../stage3b-client-trigger/C9.md); paper check (input, not a design):
[`paper/a11-columns/step0/paper-check/C9.md`](../../../../../paper/a11-columns/step0/paper-check/C9.md). Why this folder:
[`../README.md`](../README.md). Shape followed: [`../B13/DESIGN.FROZEN.md`](../B13/DESIGN.FROZEN.md) (the direct-endpoint
A17 case) and [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md).

## 1. Question

Does C9's verified OOM — every partition-range page opens one scanner per intersecting sstable at once, each scanner
allocates an uncounted 256 KiB direct read-ahead buffer (`ThreadLocalReadAheadBuffer.getBlock:84`), and 32 executing range
commands × N sstables × 256 KiB exceed the JVM direct limit — hold at Cassandra 5.0.9's **real shipped default budget**,
i.e. the heap and direct limit `conf/cassandra-env.sh` resolves under the shipped G1 on a large node (31,744 MiB heap,
15,872 MiB direct)? This decides whether the A11 column can say that convergence exhausts memory at the shipped defaults
in Cassandra too (the Cassandra convergence cell, handoff step A1). No stage-2 run exists at this budget; the nearest are
T8 (15,872 heap / 7,936 direct, N = 2,000: OOM 3/3) and T16 (15,872 / 16,384, N = 2,000: survived 0/1 while touching the limit).

## 2. What is identical to the stage-2 verified test arm T2

- **Build:** Cassandra 5.0.9 unpatched; a copy of `pc34:/mydata/s4/cassandra-base` in `/mydata/jingsong-oom/a11-C9/cassandra`
  (jar sha256 `c9caf71d644b8868e0643e95207d6b76192229cd581896c26a4da10e0659b234`, identical to the base's; stage 2 ran
  pc99's build of the same tree). Base never touched. `conf/cassandra.yaml` byte-identical to the pinned source's.
- **Topology and configuration:** one node, RF 1, default ports (native 9042, JMX 7199 local); yaml diff = the five
  directory keys only (`yaml.diff` per run), `conf.diff` = that file only. **Every capacity setting at its shipped default
  (V6):** `compressed_read_ahead_buffer_size` 256 KiB (`Config.java:341`), `concurrent_reads` 32 (`Config.java:179`,
  `cassandra.yaml:722`), `file_cache_size` unset → min(512 MiB, heap/4) = **512 MiB** and `networking_cache_size` unset →
  min(128 MiB, heap/16) = **128 MiB** (`DatabaseDescriptor.java:573-577`; startup line "Global buffer pool limit is
  512.000MiB for chunk-cache and 128.000MiB for networking" seen in the golden build at this budget), `file_cache_enabled`
  false, `disk_access_mode` mmap_index_only, LZ4 16 KiB chunks, `range_request_timeout` 10 s, `read_request_timeout` 5 s.
- **Data:** stage 2's golden procedure unchanged except the round count (§4): `CREATE TABLE c9.t (pk bigint PRIMARY KEY,
  v blob) WITH compaction = {'class':'SizeTieredCompactionStrategy','enabled':'false'}` (the owner-ruled deployment state,
  2026-11-18), rounds of 1,000 rows (`pk` uniform random signed 64-bit, `v` 300 random bytes, `random.Random(9)`,
  concurrency 128, protocol 4), one `forceKeyspaceFlush` per round through `C9Jmx flushsrv`; drain, copy to `golden/`,
  restored with `cp -a` into a fresh instance directory for every run (clean start, V1).
- **Trigger and client:** `c9_scan.py` byte-identical except the path of the bundled driver zip: C worker processes,
  each its own `Cluster`/`Session` (protocol 4, CL ONE, client timeout 30 s), looping `SELECT pk FROM c9.t` with fetch
  size 1,000; streams start together. Node `taskset -c 0-19`, client and sampler `taskset -c 20-31` (as stage 2: the node
  sees `availableProcessors` = 20 in both).
- **Launch:** `setsid nohup … bash -c 'ulimit -n 100000; exec systemd-run --user --scope -p MemorySwapMax=0 taskset -c 0-19
  bin/cassandra -f'`, `-Dcassandra.printHeapHistogramOnOutOfMemoryError=true` in `JVM_EXTRA_OPTS` (acts after an OOM),
  shipped `-XX:OnOutOfMemoryError=kill -9 %p`.
- **Instruments:** `C9Jmx poll` every 200 ms (JDK direct `Count`/`MemoryUsed`/`TotalCapacity`, chunk-cache and networking
  `BufferPool` Size/UsedSize/OverflowSize, ReadStage Active/Pending/Completed, `LiveSSTableCount`, heap, G1 counts/times),
  RssAnon every 1 s, per-page client CSV per worker, system/debug/gc logs, the histogram Cassandra prints on the OOM.
  `c9_sum.py` and `c9_d1.py` (stage 2's per-run summary and D1 attribution) byte-identical.
- **Per-run procedure** (stage 2's `c9.py run`, now `c9d.py run`): no other `CassandraDaemon` → restore → start → wait
  for `nodetool statusbinary` = running → validity gate (`LiveSSTableCount` = N, 0 pending compactions for `c9.t`) →
  samplers → 20 s idle (B0) → client → until the JVM is gone or the cap → stop client, samplers, node → copy logs → delete
  the instance → summaries.

## 3. The one change: the budget

`c9d.py start` runs `env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE` and sets no `-Xmx` /
`-XX:MaxDirectMemorySize`, so `cassandra-env.sh:51-67` resolves them: G1 → `heap_limit` 31,744; `free -m` total 257,828 →
half 128,914 > 31,744 → **heap 31,744 MiB, direct 31,744 / 2 = 15,872 MiB**. pc34 has 251 GiB, twice the 125 GiB nodes,
but the 31,744 MiB cap makes the result the same. Confirmed from the running JVM of the golden build (2026-12-17 07:37 MST,
`jcmd VM.flags`): `-XX:MaxHeapSize=33285996544` (= 31,744 MiB), `-XX:InitialHeapSize=33285996544`,
`-XX:MaxDirectMemorySize=16642998272` (= 15,872 MiB), `+UseG1GC`, `+AlwaysPreTouch`; launch environment without
`MAX_HEAP_SIZE`/`HEAP_NEWSIZE`/`MAX_DIRECT_MEMORY_SIZE` (`launch-env.txt`). Every run records `vmflags.txt` and `c9a.py`
marks a run INVALID unless it reads exactly 33285996544 / 16642998272 with G1.

**Budget-derived values that change with it** (none is in the claimed path except the direct limit itself):
`MaxDirectMemorySize` 2,048 → 15,872 MiB (the only enforcement on D1); `file_cache_size` 512 MiB and
`networking_cache_size` 128 MiB (capped: the same at T2's 4 GiB heap and here); `memtable_heap_space` heap/4 = 7,936 MiB
(no writes during a run); key cache 100 MiB cap.

**CPU-derived defaults, pc34 (2 × E5-2660 v3, 40 CPUs, 2 NUMA nodes, 251 GiB) vs stage 2's pc99 (32 cores, 125 GiB):**
Cassandra's own CPU-derived values come from `FBUtilities.getAvailableProcessors()` = the JVM's `availableProcessors`, which
`taskset -c 0-19` makes **20 in both**: `concurrent_compactors` = min(8, max(2, min(20, 1 data dir))) = 2
(`DatabaseDescriptor.java:777-778`), `memtable_flush_writers` = 2 (one data dir, `:753-755`), `SSTableBatchOpen` 20 threads,
`MAX_CONCURRENT_RANGE_REQUESTS` 200 (`RangeCommands.java:54`). `concurrent_reads` (32, caps A) is a constant, and the chunk
cache is heap-derived (512 MiB), so **nothing in the claimed path differs.** The one CPU-derived value that differs:
`cassandra-env.sh:180-184` sets `-XX:ParallelGCThreads` = `-XX:ConcGCThreads` = the `/proc/cpuinfo` count = **40 on pc34**
(golden JVM flags) vs 32 on pc99 (from its core count; stage 2's `jvmargs.txt` filter did not keep the flag). GC thread
counts change GC speed only, not any limit. `-XX:+UseNUMA` (shipped) is active on pc34's two NUMA nodes.

**Environment-only differences** (no capacity setting): node and run root; `-XX:-HeapDumpOnOutOfMemoryError` added to
`JVM_EXTRA_OPTS` (stage 2 kept the shipped dump; Cassandra's forced heap OOM after a direct OOM fills the heap with
8 GiB `long[]`, so a dump here would be ≈ 24–31 GB per run; it acts only after the first OOM; the V5 holder evidence is the
histogram Cassandra prints on the OOM, as in stage 2); the golden-build instance ran on tmpfs `/dev/shm/a11-C9` (the
per-round flush fsyncs made an HDD build I/O-bound at 2.3 sstables/s; that first attempt was stopped at ≈ 180 sstables,
no reading; the data is then copied to `/mydata/jingsong-oom/a11-C9/golden` and every run reads from `/mydata` as stage 2);
the golden JVM ran at the auto budget (stage 2 built at 4 GiB; data only); `wait_up` waits up to 900 s (opening N
sstables at start); `jvm.py snapshot` once after start (before the idle baseline; it forces full GCs on an idle node) and
`jvm.py direct` at the window end if the node is alive.

## 4. Scaling of the load (written before the first run)

What in stage 2's design depends on the direct limit D: the per-command demand is N × (256 + 16) KiB (case §2.4), and the
limit is reached when the sum over the A = 32 executing commands passes D, so the load that sets the margin over the
threshold is **N** (the attacker's dial; nothing caps it, case §1.1, 3-b). C (40 clients, A ≤ 32 = `concurrent_reads`), the
fetch size and the per-buffer size are not D-derived. Stage 2 held N = 2,000 at every budget, so its margin fell as D rose:
demand/D = (B0 + 32 × N × 272 KiB) / D = (60 + 17,000) / 2,048 = **8.33 at T2** (OOM 3/3, 6–17 s), 4.17 at T4 (1/1),
2.15 at T8 (3/3), **1.04 at T16 (survived)**; 3-b's data arm put the threshold near demand/D ≈ 1.1 (N = 220 at 2,048 MiB:
(1,760 + 512 + 60) / 2,048 = 1.14, OOM 3/3).

**Rule: keep the verified test arm T2's margin, i.e. scale N with the direct limit:
N = ⌈N_T2 × D_default / D_T2⌉ = ⌈2,000 × 15,872 / 2,048⌉ = 2,000 × 7.75 = 15,500 sstables** (f = 7.75, the same factor
B13 used). Demand = 60 + 32 × 15,500 × 272 KiB = 131,810 MiB = **8.30 × D** (T2: 8.33). The matched control uses the same
golden data (N = 15,500); its C = 1 is not D-derived.

**Time caps, scaled by the same factor.** Stage 2 capped T arms at 300 s and the control at 180 s. The time a command
needs to open its share of scanners up to the limit (≈ D / (32 × 256 KiB) per command) grows with D, so the caps scale
with f: **D-T cap ⌈300 × 7.75⌉ = 2,325 s; D-C cap ⌈180 × 7.75⌉ = 1,395 s** from load start. A run reaching its cap
without the endpoint is a result ("no OOM within the cap"), recorded with what the node reached, and stopped.

**Where this differs from the paper check.** The paper check proposed N = 4,000 (scaling to T8's margin 2.15, the stage-2
failing arm at the budget closest to the shipped one). Its numbers check out against the source and the case file
(256 KiB `Config.java:341`; `concurrent_reads` 32 constant; pool 512 MiB and networking 128 MiB from
`DatabaseDescriptor.java:573-577`; B0 52–76 MiB, CASE:385; T8 3/3, T16 0/1, CASE:401-404; ratios 1.14 / 1.04 / 2.15). I
take the margin of the **verified test arm T2** instead, because the brief fixes "the same margin over the threshold that
the stage-2 failing arm had" for the arm whose V1–V5 evidence is the verified result, and T2 is that arm; T8 is a budget
search arm. Consequences, stated before any reading: (a) the attacker needs ≈ 15,500 sstables (≈ 52 min of writes at the
3-b's 5 sstables/s) rather than ≈ 4,000; (b) open files ≈ 3 per sstable (CASE:170) ≈ 46,500, below the packaged
`nofile 100000` (`debian/cassandra.conf:20`) and the run's `ulimit -n 100000`; one mapped Index.db per sstable ≈ 15,500 maps,
below pc34's `vm.max_map_count` 65,530 (both checked in the pre-freeze instcheck); (c) the heap side stays small: at the
limit each command holds ≈ D / (32 × 272 KiB) ≈ 1,870 scanners (≈ 3–6 KB of heap each → < 0.4 GiB), so heap OOM or GC
service loss is not a competing endpoint by arithmetic. N = 4,000 is not run (no extra arm; the T8 3/3 reading at the same
2.15 margin is the paper check's argument, and the brief forbids arms added to chase a result).

## 5. Arms, order, predictions

| Arm | Runs | `c9d.py run` | Prediction (reason) |
|---|---|---|---|
| **D-T** test | DT-1, DT-2, DT-3 (clean starts, V1) | `DT-n DT` (C = 40, cap 2,325 s, N = 15,500) | **`OutOfMemoryError: Direct buffer memory` 3/3** on a ReadStage thread through `ThreadLocalReadAheadBuffer.getBlock` ← … ← `PartitionRangeReadCommand.queryStorage`, **within ≈ 10–90 s of load start** (T8 reached its limit at load+4 s with ≈ 927 buffers per command and logged the OOM at 17–33 s after `Bits.reserveMemory`'s GC retries; here ≈ 1,870 per command are needed at a similar opening rate). Last samples: `MemoryUsed` ≥ 0.98 × D, ΔCount ≈ 58,000–62,000 (D1 ≈ 15,872 − 512 pool − B0), A = 32 (+8 pending); printed histogram `BigTableScanner` ≈ 55,000–65,000. Then the forced heap OOM and `kill -9`. Heap after GC < 3 GiB; no service loss. Client: 0 pages, ReadTimeout/ReadFailure, then connections closed. |
| **D-C** matched control (V2, one run, brief) | DC-1 | `DC-1 DC` (C = 1, cap 1,395 s, N = 15,500) | **no OOM within 1,395 s**: one executing command (A ≤ 1) holds 15,500 × 256 KiB = 3,875 MiB of D1 + the 512 MiB pool + B0 ≈ **4,450 MiB = 28 % of D** (stage 2's K1: 51 % of its D); pages complete (stage 2 K1 ≈ 0.3–0.4 s per page at N = 2,000, so ≈ 2–4 s here, under the 10 s range timeout); STW share ≪ 90 %. |

Order: **DT-1, DC-1, DT-2, DT-3** (D-C after D-T-1, as B13). Queue `c9d.py queue DT-1:DT DC-1:DC DT-2:DT DT-3:DT`; a `STOP`
file skips the rest. A run that fails validity (budget flags, gate, a worker that sent nothing) is INVALID, recorded, and
rerun once; no arm beyond these four without a reason written in RESULTS.md; no retries to chase an OOM.

## 6. Endpoint definitions (stage 2 §2.7 / §3.2, written as rules; first `java.lang.OutOfMemoryError` line in `system.log`)

| Class | Rule | Meaning |
|---|---|---|
| `NIO-RAB` | first OOM is `Direct buffer memory` and the next 40 lines contain both `ThreadLocalReadAheadBuffer.getBlock` and `PartitionRangeReadCommand.queryStorage` | **claimed endpoint** (stage 2's 10/10 stack) |
| `NIO-OTHER(counts)` | `Direct buffer memory` with another stack while D1 at the last sample ≥ 0.8 × D | counts (stage 2's rule "another first stack while ΔCount ≈ A × N") |
| `NIO-OTHER(competing)` | `Direct buffer memory` elsewhere, D1 < 0.8 × D | competing |
| `HEAP` | `Java heap space` / `GC overhead limit exceeded` first (the forced heap OOM comes after a direct one, so it is never first) | competing |
| `VMLIMIT` | `Requested array size exceeds VM limit` first | recorded, **not** counted (owner ruling 2026-12-10) |
| `KILL` | kernel oom-kill in `kernel-oom-grep.txt` | competing |
| `OTHER` | any other OOM message | competing |
| `NONE` | no OOM line within the cap | no endpoint |

**U independent of K (V3):** D1 = ΔMemoryUsed − Δ(chunk-cache pool `Size`) of the JDK's own `java.nio:type=BufferPool,
name=direct` against the 10 s idle baseline (no Cassandra counter covers D1), checked against ΔCount × 256 KiB; the printed
histogram's `BigTableScanner` / `ThreadLocalReadAheadBuffer$Block` counts at the OOM. **GC service loss** (owner 2026-12-10,
protocol default): stop-the-world GC pauses (`Pause …` lines of `gc.log*`) ≥ 90 % of a 60 s window between load start and
the endpoint or cap; reported for every run; a NONE run with it is "service loss", not an OOM.

## 7. Verdict mapping (`verdict.py`, applied mechanically)

Per run (`c9a.py`): INVALID if the flags do not read 31,744 / 15,872 MiB with G1, the gate failed, or not every worker
wrote a row; else `OOM` (`NIO-RAB`, `NIO-OTHER(counts)`), `NONE` (with `service_loss` true/false), or
`COMPETING:<class>`. Category: **yes** = 3 valid D-T, 3/3 OOM, D-C NONE; **no – survives** = 3 valid D-T, 0/3 OOM, no
competing, no service loss (D-C valid); **no – service loss only** = the same with ≥ 1 D-T service loss; **mixed /
conditional** = anything else (1–2/3, a competing endpoint, D-C reaching an endpoint, an INVALID run left).

## 8. Analysis scripts at freeze

All in [`harness/`](harness/) (run copies on the node in `h/`). Known-answer test `ka_test.py` builds synthetic run folders
(pass, fail, service loss, malformed and empty, wrong budget, failed gate, missing worker, heap-first, VM-limit,
other-stack high/low, kernel kill; log clock in UTC and UTC−5) and six verdict sets.

KA run locally and on pc34 (2026-12-17 07:44 MST): **KA PASS 34/34** both times. Real pre-freeze instcheck at the
default budget: `IC-1` = `c9d.py run IC-1 IC` (C = 1 for 30 s on the real golden; not a reading), 2026-12-17 08:41 MST;
excerpts in [`run/IC-1/`](run/IC-1/).

| File | sha256 | Inputs | Expected / actual |
|---|---|---|---|
| `c9a.py` (new: per-run class, budget/gate/load validity, D1, histogram, GC stop-the-world share) | `a19c50d986979707959926af5c6fdf9c6e23524aa7b07165acc6b01e6d617dd6` | KA pass A: direct OOM at +40.0 s with the claimed stack, log in UTC | OOM, NIO-RAB, oom_s 40.0, ReadStage-46, scanners 59,991, gone 42.0, peak 15,870 MiB, heap after GC 950 / **same** |
| | | A5: same, log clock UTC−5 | oom_s 40.0 (zone calibrated) / **40.0** |
| | | B fail (no OOM, light GC); C (no OOM, 40 × 1.9 s pauses) | NONE, stw 0.0008, no SL / **same**; NONE, SL true, stw ≥ 0.9 / **same** |
| | | D garbled `samples.csv`; E empty folder | no crash, OOM / **OOM**; INVALID, class NONE / **same** |
| | | F heap 2,048 / direct 1,024 MiB; G 15,499 sstables; L a worker file missing | INVALID ×3 / **same** |
| | | H `Java heap space` first; I VM-limit first; M kernel kill | COMPETING:HEAP; COMPETING:VMLIMIT + vm flag; COMPETING:KILL / **same** |
| | | J / K direct OOM with another stack, D1 0.96 / 0.19 of D | OOM (counts) / COMPETING:NIO-OTHER(competing) / **same** |
| | | real `IC-1` (default budget) | budget_ok, gate_ok (15,500, c9.t pending 0), load_ok, NONE; peak ≈ 28 % of D / **budget 33285996544 / 16642998272 G1; gate 15,500; NONE; peak 4,431 MiB = 0.279 D; D1 3,875 MiB = 15,501 × 256 KiB at A = 1; 13 pages, 0 errors** |
| `verdict.py` (new) | `bfa4a38b7c29e6dfa99842c1aca461631533e7e6ff9121ed8d3640506fd3bebc` | sets: 3 OOM + DC NONE; 3 NONE; 2 SL + 1 NONE; 2 OOM + 1 NONE; DT-3 missing; DC OOM | yes; no – survives; no – service loss only; mixed ×3 / **same** |
| `ka_test.py` (new) | `1c7ccd87c3ad42b03250be2b60f039b232d279df4b1762e46227374b2207bb9c` | — | KA PASS 34/34 |
| `c9_sum.py`, `c9_d1.py` (stage 2, byte-identical) | `0f239b57eba9521f25a21c39a19fbe457c6abe8bd4390203922f6a15abb5eab0`, `33625b23781e7c64665b6679fe0d5c934262a558b4ec1fc7d74d990de2cfb1d9` | `IC-1` | summary line, D1 line / **"IC-1 … OOM=none … peak direct 4431 MiB dCount 15534 A_max 1 … gate ok"; "D1 = 3875 MiB = 15501 x 256 KiB"** |
| `excerpts.sh` (derived from stage 2's) | `3906aaaf1e6a86f82f3dfebcf429a190366cbf12c9685c16cdcab7f98adbb773` | `IC-1` | excerpt files written / **yes (21 files, run folder 14 MB on the node)** |
| measure-lib `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`JmxAttach.java` `1a1f993c…`, `systems.json` `1c1b295a…`) | `IC-1` `snapshot` after start, `direct` at the end | read on JDK 11 (pc34 has a full JDK 11 `jcmd`) / **live heap 284 MB, direct 55.9 MB, mapped 283 MB (15,521 buffers) at start; direct 583 MB at the end** |

Instcheck facts used by §4 (b): the IC-1 JVM had **31,408 open fds** and **16,072 maps** with 15,500 sstables open
(≈ 2 fds and 1 mapped Index.db per sstable), under `ulimit -n 100000` and `vm.max_map_count` 65,530; start took 85 s
(pre-touch of 31 GiB plus opening 15,500 sstables); trace `Executing seq scan across 15500 sstables`; one page ≈ 2.3 s at
A = 1 (13 pages in 30 s); startup line "Global buffer pool limit is 512.000MiB for chunk-cache and 128.000MiB for
networking". `pending_compactions` (all tables) read 2 at the gate, `c9.t`'s own 0: the gate uses the table's count, as stage 2.

Run scripts (not analysis): `c9d.py` `25177b506d4e3f363b16fa621d16b6cde8fa77b7bd0eb787ec9b60c4bfc83e81` (launcher, golden, runs, queue; derived from
stage 2's `c9.py`, differences listed in its docstring), `C9Jmx.java` `d9624d3e…` (byte-identical), `c9_scan.py`
`485165cf…` (driver path only). Stage 2's originals in
[`harness/stage2-orig/`](harness/stage2-orig/).

## 9. Resources, time, node rules

pc34 alone (lock). Victim: 31 GiB heap (pre-touched) + ≤ 15.5 GiB direct + metaspace/threads/mapped index ≈ 49 GiB;
40 client processes × ≈ 60 MB ≈ 2.4 GiB; total ≈ 52 GiB of 251 GiB, no other Cassandra or client on the node. Disk:
distribution copy 0.47 GB, golden ≈ 5 GB, one instance copy at a time (deleted after each run). Time: golden ≈ 45 min
(tmpfs, ≈ 6 sstables/s); D-T ≈ 6–8 min each (restore, start with 15,500 sstables, ≤ 2 min to the endpoint), D-C ≈ 27 min;
≈ 1 h of node time for the four runs. Nothing left running (no JVM, client, sampler; `jvm.py leftovers`), run folder
trimmed at the end (distribution copy, golden, instances deleted; logs, conf, harness, readings kept). A `tail -F … grep`
pair of another worker under `/mydata/jingsong-oom/old-branches` (running since 2026-12-12) is not mine and is left alone.
