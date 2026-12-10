# U15 at the shipped default heap (A17, W1) — design

*Written 2026-12-10 ≈ 00:25–00:50 EST by a fresh worker that did not design or run U15's stage 2. Node `pc91` only (lock
`/mydata/s4/NODE-LOCK/owner` = `jingsong-a17 U15 Wed Dec 9 10:21:56 PM MST 2026`); run data
`pc91:/mydata/jingsong-oom/a17-U15/`. Final place of this file: `experiments/OOM-exp/cassandra/default-heap/U15/`.*

Case: [U15 case file](../../cases/ClusteringPrefix-validate--slice-delete-poisoned-flush-write-backlog/ClusteringPrefix-validate--slice-delete-poisoned-flush-write-backlog.md)
(stage 2: true positive, `verified-OOM · deployment`; T 3/3 at 2,048 MiB, 3/3 at 15,872 MiB); stage 3-b:
[`../../stage3b-client-trigger/U15.md`](../../stage3b-client-trigger/U15.md). Why this arm: [`../README.md`](../README.md).
Shape followed: [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md).

## 1. Question

Does U15's verified OOM — two accepted slice `DELETE … ck > <70,000 B>` statements poison two memtable flushes
(`AssertionError` at `StatsMetadata.java:436`), the failed flushes are never released, all 32 MutationStage writers park in
`MemtableAllocator$SubAllocator.allocate`, and 1 MiB local writes queue on MutationStage until `java.lang.OutOfMemoryError:
Java heap space` — hold at Cassandra 5.0.9's **real shipped default budget** on a 125 GiB node, i.e. heap **31,744 MiB** and
direct **15,872 MiB** as `conf/cassandra-env.sh` resolves them under the shipped G1?

**Where the README's "reading so far" comes from (traced before re-running).** README row 4 reads "OOM at 15,872 MiB". In
the case file that is §3.5's budget search, runs `B15872`, `B15872b`, `B15872c`: arm **T** (the verified test arm: same
build, statements, rates, poison 1/s, stop rules) with only `MAX_HEAP_SIZE=15872M` set by hand — heap OOM at W+340.3 /
358.7 / 352.9 s, 3/3. It is not a diagnostic arm. Stage 2 never ran heap 31,744 MiB (its `MaxDirectMemorySize` was already
15,872 MiB in every run, derived from RAM).

## 2. What is identical to the stage-2 verified test arm (arm T)

- **Build:** Cassandra 5.0.9 unpatched: `bin conf lib build pylib tools` of `pc91:/mydata/s4/cassandra-base` copied to
  `/mydata/jingsong-oom/a17-U15/cassandra` (jar `apache-cassandra-5.0.9-SNAPSHOT.jar` sha256 `570b5249…0176e`,
  `ModificationStatement.class` 47,012 B, 2026-11-17 — the same class size stage 2 logged). Base never touched.
- **Harness:** stage-2 `client.py` and `Poll.java` byte-identical (copies in `harness/stage2-orig/`); `run.sh`, `seq.sh`,
  `analyze.py`, `summary.py`, `excerpt.sh` are the stage-2 scripts with the changes listed in §3–§4 and marked `A17` in
  their headers. `hprofhist.py` unchanged.
- **Topology and config:** one node on loopback, RF 1, ports storage 7720 / ssl 7721 / native 9752 / JMX 7809; yaml diff =
  cluster name, ports, seeds, five directories on `/dev/shm/a17-U15/<run>/` (tmpfs, as stage 2's `/dev/shm/u15`); the GC-log
  line appended to `jvm-server.options`; `cassandra-env.sh` JMX port only. **Every capacity setting at its shipped default
  (V6)**, read back per run from `system_views.settings` (`logs/settings.json`) and checked mechanically by `verdict.py`
  (§7): `heap_buffers`, `memtable_heap_space` = heap/4, `memtable_cleanup_threshold 0.33333334`, 2 flush writers,
  `concurrent_writes 32`, `write_request_timeout 2000ms`, 128 NTR threads, `commitlog_total_space 8192MiB`, segment 32 MiB,
  `max_mutation_size 16384KiB`, frame 16 MiB, rate limiting off, `storage_compatibility_mode CASSANDRA_4`; `-ea`, G1,
  `G1HeapRegionSize=16m`, `HeapDumpOnOutOfMemoryError`, `-XX:OnOutOfMemoryError="kill -9 %p"` as shipped.
- **Trigger and clients (arm T):** 4 data processes bound to 127.0.0.2–.5, open loop 12/s each (48/s), ≤ 32 outstanding
  each, `INSERT INTO u15.t (pk, ck, v)` with ck = `0x01‖seq`, v = one 1,048,576-B random value; poison client on 127.0.0.1,
  `DELETE FROM u15.t WHERE pk = 0 AND ck > <70,000 × 0x00>` 1/s, ≤ 4 outstanding. Protocol 4, CL ONE, no retries, 60 s client
  timeout. **Matched control (arm C):** identical with a 65,000-B bound.
- **Phases:** start → schema → settings read-back → Q (10 s, `GC.class_histogram` L0, 10 s) → W (data + poison together) →
  stall check (applied Δ over 10 s, issued Δ, MutationStage active, one `Thread.print`, `system_views.clients`) → stop rule
  → L1 histogram if alive → stop. Dump (HotSpot's, on OOM) read by `hprofhist.py`.
- **CPU pinning:** node `taskset -c 24-31` (8 CPUs, as stage 2), data clients 12–15, poison 16, poller 17, dump analysis 0–3.
- **Instruments:** `Poll.java` (JMX 1 s), `rss.log` (RssAnon 1 s), GC log, `system.log`, client CSVs, stall-check thread
  dump, L0/L1 histograms, dump histogram.
- **Endpoint definitions and verdict wording:** stage-2 §2.7, unchanged (§6).

## 3. The one change: the budget

`run.sh <label> auto <arm>` writes a per-run `launch.sh` that **unsets `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`,
`MAX_DIRECT_MEMORY_SIZE`** (and `JVM_OPTS`, `JVM_EXTRA_OPTS`) and sets no `-Xmx`/`-XX:MaxDirectMemorySize`, so
`cassandra-env.sh:51-67` resolves: G1 → `heap_limit` 31,744; ½ × 128,850 MiB > 31,744 → **heap 31,744 MiB, direct 15,872
MiB**. Confirmed before the freeze in instcheck `IC-1` from the running JVM: `jcmd VM.flags` `MaxHeapSize=33285996544`
(= 31,744 MiB), `MaxDirectMemorySize=16642998272` (= 15,872 MiB), `+UseG1GC`, command line `-Xms31744M -Xmx31744M
-XX:MaxDirectMemorySize=15872M` (written by `cassandra-env.sh`), `launch-env.txt` with 0 budget variables. `verdict.py` marks
a run INVALID unless its flags read exactly these values.

Heap-derived shipped defaults follow the budget by themselves (not changes, recorded): `memtable_heap_space` = heap/4 =
**7,936 MiB** (L), cleaner trigger ⌈L/3⌉ = 2,645.3 MiB; `native_transport_max_request_data_in_flight` heap/10 ≈ 3,174 MiB,
per IP heap/40 ≈ 794 MiB (not binding: ≤ 32 MiB outstanding per client address).

**Environment-only differences from stage 2 (none is a capacity setting):** node `pc91` (x86_64, 32 CPUs E5-2667 v2,
128,850 MiB, kernel 5.15.0-203, OpenJDK 11.0.33 full JDK — `jcmd` is JDK 11, so `jvm.py` works); `cassandra-env.sh` sets
`ParallelGCThreads = ConcGCThreads = 32` from the host CPU count (stage 2 on 40-CPU pc72: 40; the JVM is pinned to 8 CPUs in
both); run root `/mydata/jingsong-oom/a17-U15`; the safety scope is a **system** scope (`sudo -n systemd-run --scope --uid
--gid -p MemorySwapMax=0`) because pc91 has no user linger (B13's lesson) — no `MemoryMax`, as stage 2 had none;
`jvm.py snapshot` once right after start (live heap, direct; forces full GCs on an idle node, before schema and Q);
`analyze.py` calibrates the `system.log` time zone per run (stage 2 assumed UTC; on pc91 the log is UTC, `IC-1`
`log_tz_hours` 0) and counts failed flushes as `MemtablePostFlush` exceptions whose cause is the 70,000-B `AssertionError`
(`postflush_exc_n`; the raw `assert_65535_n` counts that text twice per failure, wrapper + cause); every dump is read by
`hprofhist.py` and deleted (stage 2 kept one 2 GiB dump; a 31 GiB dump is not kept, brief); the dump wait is 900 s (300).

## 4. Scaling of load and caps (written before the first run)

Stage 2 did **not** scale the load with the heap: the data rate (48 × 1 MiB/s), poison rate (1/s), value and bound sizes
were the same at 2,048, 4,096, 8,192 and 15,872 MiB. So the load is unchanged here. What stage 2 scaled with the heap were
its **time caps**, because every time in the mechanism is proportional to H at a fixed rate (stall ≈ L / 48 MiB/s with
L = H/4; queue room ≈ H − L − baseline): stall check at W+30/60/90/150 s for 2/4/8/15.5 GiB and W_T = 600 s (≤ 4 GiB) /
900 s (8, 15.5 GiB). Rule here: **f = 31,744 / 15,872 = 2** applied to the 15,872 MiB values (the largest stage-2 budget,
same direct limit):

| Quantity | Stage 2 at 15,872 MiB | Rule | This arm (31,744 MiB) |
|---|---|---|---|
| Stall check | W+150 s | 150 × f | **W+300 s** (`run.sh`: ⌈150 × H/15,872⌉) |
| W_T (D-T cap) | 900 s | 900 × f | **1,800 s** (`run.sh`: ⌈900 × H/15,872⌉) |
| W_C (D-C cap) | stage 2 ran C at 2,048 MiB only, W_C = min(600, max(300, ⌈2 × longest T⌉)) = 300 s | same formula with floor/cap × f: min(1,200, max(600, ⌈2 × D-T OOM time⌉)) ≈ 1,200 s predicted; **limited to 900 s** by tmpfs: C flushes every ≈ 55 s and keeps every sstable (unique keys), 1,200 s × 47 MiB/s ≈ 55 GiB + ≤ 8 GiB commit log > the 63 GiB `/dev/shm`; 900 s ≈ 41 GiB + 8 GiB fits | **900 s** (fixed now; ≥ 5 × the predicted stall time 166 s; ≥ the predicted D-T OOM time 640–800 s) |
| Data rate, poison rate, sizes, client limits, Q, hang rule (180 s silent) | 48/s × 1 MiB, 1/s, 70,000 / 65,000 B, ≤ 32 / ≤ 4 outstanding, 10 + 10 s, 180 s | not heap-derived | unchanged |

A run reaching its cap without the endpoint is a result ("no OOM within <cap>"): its heap after GC, backlog, GC share and
applied/timeout counts are recorded and the node is stopped. No retries to chase an OOM.

## 5. Arms, order, predictions (before any reading)

Order: **DT-1, DC-1, DT-2, DT-3** (D-C after DT-1), one at a time by `seq.sh` (no start at/after 05:00 EST or with a STOP
file). Commands: `run.sh DT-n auto T` (W_T 1,800 by rule), `run.sh DC-1 auto C 900`.

Arithmetic (stage-2 §2.4 with the stage-2 15,872 MiB readings × 2): L = 7,936 MiB; switch of M0 at ≈ W+55 s (L/3 at 48
MiB/s; `IC-1` measured 56.2 s, 2,646 MiB enqueued), of M1 at ≈ W+110 s; stall (pool full) at ≈ W+166 s (stage 2: W+83 ×
2); D4 ≤ 160 MiB; baseline ≈ 0.3–0.5 GiB; room for D3 ≈ 31,744 − 7,936 − 160 − 400 ≈ 23,250 MiB; stage-2's dumps held
11,062–11,073 queued writes at 15,872 MiB (≈ 0.93 of that budget's room) → ≈ 21,500–22,500 queued 1 MiB writes at death;
fill at 47.9/s ≈ 450–470 s after the stall; stage 2's late-GC slowdown (death 27–46 s after the constant-rate estimate at
15,872) doubled and widened for Full GCs over a ≈ 30 GiB live set → **OOM at W+640–800 s (central ≈ 700 s)**.

| Arm | Runs | Prediction (reason) |
|---|---|---|
| **D-T** test | DT-1, DT-2, DT-3 (clean starts, fresh tmpfs, V1) | Two `MEMTABLE_LIMIT` flushes of `u15.t` (≈ W+55, ≈ W+110; ≈ 2,646 MiB each) both failing with the 70,000-B `AssertionError` at `StatsMetadata.java:436` (`postflush_exc_n` 2); `Flushing largest` reads flushing 0.33 at the second trigger; **no third `MEMTABLE_LIMIT` flush**; applied writes flat from ≈ W+166 s; stall check at W+300 **stalled=yes**, 32 threads parked in `SubAllocator.allocate`; data writes then `WriteTimeout`; backlog slope ≈ 48/s; MutationStage pending ≈ 21,000–22,500 at the end; **Java heap OOM 3/3 at W+640–800 s** (`java.lang.OutOfMemoryError: Java heap space` + heap dump + `kill -9` in `stdout.txt`); dump: `StorageProxy$4` ≈ 21,500–22,500 with as many `Mutation`/1 MiB `byte[]`, ≈ 70–75 % of the shallow heap; 1 MiB `byte[]` outside the queue ≈ 7,400–7,900 (the three memtables, vs K ≈ 7,936 MiB). **Commit log:** ≈ 8.3 GiB at the stall (stage 2 4,160 MiB × 2) may cross `commitlog_total_space` 8,192 MiB (stage 2 never did): `maybeFlushToReclaim` then asks for flushes of the tables dirty in the oldest segments; the live memtable holds no data from those segments (`mayContainDataBefore` false) and the pinned ones cannot be re-flushed, so **no effect on the stall is predicted**; if a third `u15.t` flush (`COMMITLOG_DIRTY`) is enqueued it is recorded (it would hold poisons too, fail and stay pinned). **Competing risk:** GC service loss (≥ 90 % STW over 60 s) before the OOM — stage 2 reached at most 73.5 % at 15,872 MiB; Full GCs of ≈ 30 GiB on 8 pinned CPUs are longer, so `gc_loss` may be flagged before the OOM line; recorded, the OOM remains the endpoint if it comes within 1,800 s. |
| **D-C** matched control (V2, one run) | DC-1 | 65,000-B bound serializes: ≈ 16 `MEMTABLE_LIMIT` flushes in 900 s (one per ≈ 55 s), all `Completed flushing`, **no `AssertionError`**, `Flushing largest` always flushing 0.00; no stall (applied ≈ 48/s incl. 1 poison/s; stall check stalled=no); 0 data timeouts after warm-up; Old after GC ≤ ≈ 5.5 GiB (≤ ⅓ L live + ⅓ L flushing + baseline); commit log ≤ 8 GiB; **no OOM within 900 s**. |

## 6. Endpoint definitions (stage-2 §2.7, unchanged)

Java heap OOM (first `java.lang.OutOfMemoryError: Java heap space` in `stdout.txt`/`system.log` + dump; **claimed
endpoint**); GC service loss (≥ 90 % STW over ≥ 60 s, from the GC log); write service loss (the stall itself: 0 applied
writes over ≥ 60 s while ≥ 90 % of offered writes are issued — read here as stall check `stalled=yes`); kernel kill (not
expected; `dmesg`/scope events); none. U for D3 independent of any K: dump `StorageProxy$4` / `Mutation` / 1 MiB `byte[]`
counts and the client-side backlog (issued − applied); K for D1+D2: the pool's own `Enqueuing flush … Usage` of the failed
flushes + live at the stall (stage-2 amendment A1).

## 7. Verdict mapping (`verdict.py`, applied mechanically)

Per run: **INVALID** if the flags do not read heap 33,285,996,544 B / direct 16,642,998,272 B / G1, a frozen setting reads
back differently (§2), there is no W window or no data issued, or a D-T run has neither the stall at its check nor an OOM
(stage-2 `invalid-T (no stall)`); else **HEAP_OOM** (stdout `Java heap space` and the window ended by node death),
**COMPETING:**`other-OOM` / `hung` / `death-without-OOM-line`, or **NONE** with flags `write_loss` (stall check
stalled=yes) and `gc_loss` (≥ 90 % STW over 60 s). Category: **yes** = 3 valid D-T, 3/3 HEAP_OOM, D-C valid NONE with no
service loss; **no – survives** = 3 valid D-T, 0/3, no competing, no service loss; **no – service loss only** = same with
≥ 1 service loss; **mixed / conditional** = anything else.

## 8. Analysis scripts at freeze

All in [`harness/`](harness/). Known-answer test `ka_test.py` builds synthetic run folders (set P pass: 3 × heap OOM at
W+700 after a stall at W+166, log zone UTC−7; F fail: 3 × stall standing to the cap; N: no stall, no OOM; M malformed/NA:
garbled `poll.log`/`system.log` and missing client files, wrong budget flags, no `W start`, empty run folder) and checks
`analyze.py` and `verdict.py`: **KA PASS 28/28** locally and on pc91 (`run/ka-test.txt`). `hprofhist.py` checked on a real
dump of a known heap (`KA.java`: 7 × `byte[1,048,576]`, 3 × `byte[70,000]`, 2 × `byte[65,000]`; `run/ka-hprofhist.txt`).
Real pre-freeze instcheck at the default budget: **`IC-1`** = `run.sh IC-1 auto T 70` (2026-12-10 00:28–00:31 EST; not a
reading: W 70 s, before any stall).

| File | sha256 | Inputs | Expected / actual |
|---|---|---|---|
| `analyze.py` (stage 2 + A17: tz calibration, vmflags, `stalled`, `postflush_exc_n`, reasons) | `9cd4ea238f58d48fe2677f69f7f4adeff25295c949a5743ccb4a1c0c516fcc02` | P (DT-1) | oom true, death W+700.0, `postflush_exc_n` 2, stalled yes, flat from W+166, tz −7, OOM line W+699.0, heap flag 33,285,996,544, dump SP4 22000 / **same** |
| | | F (DC-1) | oom false, stalled no / **same** |
| | | M: garbled poll + system.log, no client files; no `W start` | rc 0, tz None, issued 0; `error: no W start` / **same** |
| | | real `IC-1` (default budget) | flags 33,285,996,544 / 16,642,998,272 / G1, ParallelGCThreads 32; tz 0; one `MEMTABLE_LIMIT` switch ≈ W+55; 1 failed flush during W (+1 at the DRAIN on stop) / **flags as expected, tz 0, switch W+56.2 (2,646.0 MiB), `postflush_exc_n` 2 (MEMTABLE_LIMIT at W+55 + DRAIN at stop), applied 46.1/s, 3,348/3,348 data ok, 70/70 poison ok, commit log 3,488 MiB at W+70, RssAnon 33,233 MiB** |
| `verdict.py` (new) | `0e7b6187b12baad7f58befde5ccfaee8220de157d2956e264789862b48f5a82d` | P | HEAP_OOM ×3 + NONE, 3/3, yes / **same** |
| | | F | NONE ×4, write_loss T,T,T,F, no – service loss only / **same** |
| | | N | invalid-T ×3 + NONE, mixed / conditional / **same** |
| | | M | INVALID(no load), INVALID(budget), INVALID(no W) ×2, mixed / conditional / **same** |
| | | real `IC-1` as a D-T run | INVALID(invalid-T: no stall) (no stall check within 70 s) / **same** |
| `ka_test.py` (new) | `69e543a570d0f3eddab91cee2de9e438d4e47078e9a42694d28bfd062afbd049` | — | KA PASS 28/28 |
| `hprofhist.py` (stage 2, unchanged) | `ceac4d6eb1d1508ec52745cbe49a166c13df05a88604c20d5d381005907061f9` | `KA.java` dump | 7 arrays of 1,048,576 B, lengths {70000: 3, 65000: 2} / **same** |
| `summary.py` (stage 2, path only) | `a8e96e0c9355ee11cb1d3498e57d57a5f822b639e03aa36dbd02d3efcad662c5` | `IC-1` | one line / **yes** |
| `KA.java` (new) | `de3c79a2232ec49dc6342c48ac50a07821d147df2134f96ca5e33914daa5109f` | — | — |
| `measure-lib` `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`JmxAttach.java` `1a1f993c…`, `systems.json` `1c1b295a…`) | `IC-1` `snapshot` | live heap 56.7 MB, direct 43.9 MB (BufferPool) right after start / **read** (NMT off, as shipped) |

Run scripts (not analysis): `run.sh` `2e7f2ccd1781c8f23651b55b9d763dd317df8e27f4c39bc0433e1dda2420f472`, `seq.sh`
`5f03d0b1a959920f3bb0dc95c9e3671be88260baa8e4acfc6b88169de29c1f5f`, `excerpt.sh`
`34d71bc46078f6c782b886374063a626feb9186819f23e08540f00491b8b45fd`; `client.py` `69d86bf2…d305` and `Poll.java`
`c54f5b4d…c312` byte-identical to stage 2.

## 9. Resources and time

pc91 alone (lock). D-T: JVM ≈ 33 GiB RSS (pre-touched heap) + tmpfs ≤ 8.5 GiB commit log + one ≈ 31 GB heap dump on tmpfs
(written after death; the JVM is killed after the dump) ≈ 73 GiB peak of 125.8 GiB; clients ≈ 5 × 0.1 GiB, poller 0.1 GiB.
D-C: JVM 33 GiB + tmpfs ≤ 49 GiB ≈ 82 GiB. `run.sh` refuses to start below H + 40 GiB available or 40 GiB free tmpfs.
Time: DT ≈ 1 min start + 0.5 + ≈ 12–14 min W + ≈ 2 min dump and analysis ≈ 16 min each; DC ≈ 17 min → ≈ 65 min of node
time. Stop rule: no start at/after 05:00 EST; everything stopped and written by ≈ 06:15 EST. Nothing left running; the run
folder is trimmed at the end (distribution copy, tmpfs, dumps deleted; logs, conf, harness, readings kept, gz where large).
