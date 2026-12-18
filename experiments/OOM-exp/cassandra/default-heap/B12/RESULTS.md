# B12 at the shipped default heap (A11 batch B, W1) — results

| Field | Value |
|---|---|
| Case | B12 `paxos_cache_size--weigher-omits-partition-key` ([case file](../../cases/paxos_cache_size--weigher-omits-partition-key/paxos_cache_size--weigher-omits-partition-key.md); bypass, accounting omission; verified at 2 GiB / 4 GiB on aarch64) |
| Node | `pc34` (x86_64, 40 CPUs, 251 GiB RAM, rotational `/mydata`), single node, client on the same host |
| Date | 2026-12-18, 02:47–05:10 EST (series 03:18–04:50 EST) |
| Budget resolved | **31,744 MiB heap / 15,872 MiB direct**: `cassandra-env.sh` wrote `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M`; `VM.flags` `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, G1, 40 GC threads, in every run ([`run/D-T-1.txt`](run/D-T-1.txt) "resolved flags"; `verdict.json` per run) |
| Data shape | partition key **K = 65,535 B** (owner F4, the protocol maximum) instead of the verified 61,440 B; nothing else of the request changed |
| D-T | **3/3 heap OOM** (`java.lang.OutOfMemoryError: Java heap space`, shipped dump + `kill -9`) at +1,409.4 / +1,584.7 / +1,643.5 s after 374,847 / 416,642 / 429,869 issued keys, each after a GC service-loss phase (STW ≥ 90 % over 60 s) |
| D-C | **0/1** (consistency ONE, same 2,048,000 keys: alive, Snapshot 0, heap after GC ≤ 75 MiB) |
| Category | **`yes`** (`verdict.py category` → `yes`, [`run/category.txt`](run/category.txt)); at the verified 61,440 B shape the claimed holder alone is bounded below the heap (no OOM by its own bound; not run) |
| Frozen design sha256 | `74abb2337ffc54a1c5d9f5a41ef34e6467188e3510b9d8bde2402ca647d68a01` ([`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), [`run/design.sha256`](run/design.sha256)); harness on the node unchanged after the series (sha256 re-checked against [`run/harness-freeze.sha256`](run/harness-freeze.sha256)) |

Order run: D-T-1, D-C-1, D-T-2, D-T-3 (D-C after D-T-1, as frozen; [`run/series.log`](run/series.log)). No run was INVALID,
none was repeated, no rule, band or script was changed after the freeze. Pre-freeze runs (IC1–IC3 at the default budget, SH2 at
2 GiB) are in DESIGN §7.1 and [`run/IC1.txt`](run/IC1.txt), [`run/IC2.txt`](run/IC2.txt), [`run/IC3.txt`](run/IC3.txt),
[`run/SH2.txt`](run/SH2.txt); they are not readings.

## 1. Per-run table

Times are seconds after the client's start (t0); "load" excludes milestone pauses. Sources: `run/<run>.txt` (excerpt: summary,
verdict, client lines, milestones, Full GCs, OOM lines), `run/<run>.verdict.json`, `run/<run>.analyze.txt` (dump),
`run/<run>.histo-near.txt` (live histogram at the first Full GC leaving ≥ 90 % of the heap).

| Run | Label | Endpoint (time; basis) | Keys issued (OK / err) | Load | Snapshot at milestones (drained 102,400 / 204,800 / 307,200 / 409,600) | Service loss before the OOM (STW60 ≥ 0.9) | Heap after Full GC, max | Near-fail histogram (at; Snapshot; keyshare; other `[B`) | Dump (`byte[65535]` live, % of dump; 1 MiB slab arrays) | OOME thread |
|---|---|---|---|---|---|---|---|---|---|---|
| D-T-1 | heap_OOM | `Java heap space` at **+1,409.4 s** (HeapDumper; daemon gone +1,432.2 s) | 374,847 (356,436 / 18,411) | 1,404 s | 102,400 / 205,981 / 305,491 / — | 64 windows from +1,092 s (span 318 s), max 0.912 | 31,400 MiB (98.9 %) | +991.8 s; 322,085; 0.685; 9.42 GB | 379,030 = 23,705.8 MiB, 75.3 %; 7,350 MiB (92.6 % of the 7,936 MiB pool) | logback `AsyncAppender` worker, `String.getBytes` ← `LayoutWrappingEncoder.encode` (debug log) |
| D-C-1 | none | alive; N_max reached (plateau marker at 47 s of load) | 2,048,000 (2,048,000 / 0) | 221 s | 0 at all 19 milestones and at the end | none (STW60 max 0.011) | 75 MiB (0.2 %) | not triggered | no dump | — |
| D-T-2 | heap_OOM | `Java heap space` at **+1,584.7 s** (HeapDumper; gone +1,607.1 s) | 416,642 (396,284 / 20,358) | 1,579 s | 102,400 / 204,800 / 307,200 / **409,280** | 109 windows from +1,113 s (span 168 s), max 0.913 | 31,378 MiB (98.8 %) | +1,004.1 s; 319,785; 0.687; 9.27 GB | 421,543 = 26,354.0 MiB, 83.9 %; 4,545 MiB (57 %) | `MonitoringTask.logSlowOperations` → `StringBuilder.append` (slow-query log line) |
| D-T-3 | heap_OOM | `Java heap space` at **+1,643.5 s** (HeapDumper; gone +1,665.7 s) | 429,869 (408,681 / 21,188) | 1,633 s | 102,401 / 204,801 / 307,200 / **409,352** | 39 windows from +1,546 s (span 98 s), max 0.918 | 31,346 MiB (98.7 %) | +1,059.9 s; 335,681; 0.727; 7.95 GB | 427,878 = 26,750.2 MiB, 85.0 %; 4,196 MiB (53 %) | `MonitoringTask.logSlowOperations` → `StringBuilder.append` |

Errors in D-T are `0x1200` read timeouts (memtable-switch and commit-log stalls on the spinning disk; IC2 showed the same) and the
32 connection resets at the kill ([`run/D-T-1.txt`](run/D-T-1.txt) "first errors"). The client's plateau marker (completed-OK
≥ 409,600) was never logged in D-T: each run died before 409,600 *completed-OK* keys, so the frozen hold (plateau + 3,600 s) and
the 7,200 s cap were not reached. In D-T-2 and D-T-3 the holder itself had reached its cap: Snapshot 409,280 / 409,352 at the
409,600-key milestone (weight 409,280 × 128 B = 52,387,840 B ≤ the 52,428,800 B cap: eviction had begun), live heap after that
milestone's Full GC 31,305 MB / 32,529 MB (94.0 % / 97.7 % of the heap; [`run/D-T-2.txt`](run/D-T-2.txt),
[`run/D-T-3.txt`](run/D-T-3.txt) milestone table). All three OOMs came within the frozen predicted key band (330,000–420,000
completed keys: 356,436 / 396,284 / 408,681). Each OOM was an allocation that G1 failed after its GCLocker retries
(`Retried waiting for GCLocker too often allocating … words` in stdout: 1 / 1 / 15 warnings; D-T-3's 15 from MutationStage, NTR
and ScheduledTasks threads within the last 52 s) with the heap ≥ 98.7 % live after Full GC. The banner is `Java heap space` in all three;
no `Requested array size exceeds VM limit`, no direct OOM.

**D-C-1** ([`run/D-C-1.txt`](run/D-C-1.txt)): the same key bytes and key count at consistency ONE; 2,048,000 / 2,048,000 OK at
≈ 9,300 reads/s; Snapshot 0 at every histogram, `CASRead` 0, `CasPrepare` 0 (no Paxos round); live `Total` 66.9 MB at the
baseline → 79.5 MB at the end (≤ baseline + 150 MB); 24 Full GCs (all milestone histograms), none leaving > 75 MiB; `/mydata`
used 1,802 → 1,827 MB (no `system.paxos` writes).

## 2. What the readings show (V5 holder)

At the OOM the heap held two domains of this workload: the claimed holder `PaxosState.RECENT` (the partition keys it keeps but
does not weigh) and the `system.paxos` memtable pool (bounded, charged, flushed to the spinning disk):

- **RECENT keys:** `byte[65535]` arrays 75.3 / 83.9 / 85.0 % of the dump (23.2–26.1 GiB; `run/D-T-*.analyze.txt`), ≥ the
  Snapshot count at the last milestone (305,491 / 409,280 / 409,352) — the arrays above the Snapshot count are the copies held by
  requests in flight or queued after client timeouts and by the key cache; the referrer chain `byte[] ← HeapByteBuffer ←
  PreHashedDecoratedKey ← PaxosState$Key ← PSMW` is stage 2's (`case:491-493`; `retainers.py` not run at 31 GiB, DESIGN §5).
  Near-fail live histograms: `PaxosState$Key` × 65,552 B = 68.5–72.7 % of the live heap, holder "RECENT keys" by the frozen rule
  in 3/3.
- **Memtable slabs:** 7,350 / 4,545 / 4,196 × `byte[1048576]` (53–93 % of the 7,936 MiB `memtable_heap_space`); "other `[B`"
  in the near-fail histograms 7.95–9.42 GB. `SlabPoolCleaner` lines show the pool at "Used total 0.67 (live 0.33, flushing
  0.33)" during the flush backlog ([`run/D-T-1.txt`](run/D-T-1.txt) "memtable pool cleaner").
- **K** = Snapshot × 128 B ≤ 52.4 MB (at the 50 MiB cap in D-T-2/3) while U(RECENT keys) = 26,354 / 26,750 MiB: U/K ≈ 530.

So the shipped heap failed through the claimed accounting omission (RECENT at its cap holds ≈ 81 % of the heap in keys it
charges at 128 B each) plus the memtable pool, which stayed within its own contract. The shipped contracts sum to more than the
heap only because RECENT's real size is ≈ 530× its counter: with the weigher charging the key (stage 2's intervention), RECENT
would hold ≤ 50 MiB.

## 3. V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 Repetition | yes | heap OOM 3/3 from clean starts (fresh `data/`, fresh JVM; §1) |
| V2 Matched control (single, A11) | yes | D-C-1 (consistency ONE, same build, budget, key bytes, key count, connections, client): none, Snapshot 0, heap after GC ≤ 75 MiB |
| V3 Measurement (U independent of K) | yes | U from live histograms (Snapshot/Key counts, `Total`), heap after Full GC (GC log), dumps (`byte[65535]` = 75–85 %); K = Snapshot × 128 B ≤ 50 MiB, the cap confirmed by the 409,280–409,352 plateau |
| V5 Initiating failure | yes | first error `java.lang.OutOfMemoryError: Java heap space` with its thread from each dump (§1), near-fail histogram and dump attributing ≥ 68 % to RECENT keys; GC log over the service-loss window (`gc.log.pauses`) |
| V6 Default constraints | yes | read-back every run: `paxos_cache_size` None (auto → 50 MiB), `paxos_variant` v1, `memtable_heap_space` 7936MiB, `heap_buffers`, cleanup 0.333, key cache 100 MiB, commit log 8,192 MiB; shipped yaml md5 `714ee9bf…`; the key size is client data within the protocol limit (owner F4), not a constraint |
| V7 Acceptable budget | yes | Cassandra's shipped default on this node (31,744 MiB / 15,872 MiB), no container limit |

V4 (intervention) was not re-run at this budget (stage 2's I arm, `case:503-513`).

## 4. What differs from stage 2's reading at the lower budget

- **The holder alone no longer reaches the heap.** At 2 GiB the 20 MiB cap would have let RECENT grow to ≈ 10 GB (5× the heap,
  `case:91`); at 31,744 MiB the cap is fixed at 50 MiB (409,600 entries), so RECENT tops out at ≈ 25.9 GiB = 81.5 % of the heap
  with 65,535 B keys and ≈ 76 % with the verified 61,440 B keys. **At the verified shape the case is "no OOM by its own bound"**
  (owner F4); it was not run at 61,440 B here. The OOM at the shipped heap needed the maximum legal key and the memtable pool
  holding 4.1–7.2 GiB at the same time.
- **Second domain.** Stage 2's dumps held 350–365 MiB of slabs (2 GiB, flash disk) and 1,083–1,120 MiB (4 GiB); here 4,196–
  7,350 MiB. The pool sits higher on pc34's spinning disk (shared by commit log, flushes and compaction; IC2: a 19.4 s
  commit-log sync and 2-min stalls), as the 2 GiB shakedown on this node already showed (513 MiB, the whole pool, vs stage 2's
  350–365). Whether a node with fast storage keeps the pool low enough to survive at the plateau was not tested.
- **Time.** Stage 2: OOM after 127–138 s of load at ≈ 26,400 keys. Here: 1,404–1,633 s of load at 375–430 k issued keys, each
  after 98–318 s of windows with ≥ 90 % stop-the-world (heap ≥ 98.7 % live after Full GC); a cap of a few minutes after the heap filled
  would have read service loss.
- **Platform.** x86 (40 CPUs) vs aarch64 m400; SH2 reproduced stage 2's endpoint on x86 at 2 GiB (OOM at 23,506 keys, stage 2:
  26,360–26,597; dump 69 % `byte[61440]`).
- **Throwing threads** are again the last allocators into a full heap: slow-query logging of 64 KiB hex keys (`MonitoringTask`,
  as stage 2's T-1/T-3) and the debug-log appender (stage 2's B4: logback), here after G1's GCLocker retry limit.

## 5. Lessons

- For a capped holder whose cap stops scaling with the heap (here 50 MiB above 5 GiB), the paper check's own-bound arithmetic is
  necessary but not sufficient: the second, heap-derived domain the same load fills (memtable pool, heap/4) decides the outcome,
  and its level depends on the disk. Record the node's storage type in the design.
- The time-bounded rule (plateau + 1 h) was not needed here (OOM before the plateau marker), but the OOMs came 23–27 min into
  the load and after up to 5 min of service loss: the stage-2 15 min cap, unscaled, would have stopped every run first.
- The shipped heap dump at 31 GiB is affordable in `/dev/shm`: 33.1 GB written in 17.8–18.6 s; `bigarrays.py` read it in 54–60 s
  with 27–29 GB RSS on one CPU while the next run started; delete it right after.
- Slow-query logging of 64 KiB keys writes ≈ 150–240 MB of `debug.log` per run (partly zipped rotations); trim before filing.
- `summarize.py` double-counts GC lines once `gc.log.pauses` is in the run folder; use `verdict.py` for GC readings.

## 6. Files and what is left

- Here: `DESIGN.md` / `DESIGN.FROZEN.md`, this file, `filing.json`, [`harness/`](harness/) (every script used; stage 2's
  originals in `harness/stage2-orig/` with `harness/stage2-orig.sha256`), [`run/`](run/) (excerpts per run, verdicts, dump
  analyses, near-fail histograms, KAT outputs, hashes, series log, final leftover check; 1.8 MB).
- On the node: `pc34:/mydata/jingsong-oom/a11-B12/` (56 MB: `harness/`, `runs/<run>/` full logs, histograms, GC logs; large
  logs gzipped and `debug.log` trimmed to its first/last 200 KB *after* the readings were taken). The distribution copy, all data
  directories, commit logs, sstables and the four dumps (SH2, D-T-1..3) were deleted (dumps right after their analysis).
- Nothing running: no Cassandra JVM, client, monitor or analysis; ports 7000/7199/9042 free; no `a11b12-*` scope; `jvm.py
  leftovers` lists only the other session's `tail -F …/old-branches/…` pipeline (not mine, left alone)
  ([`run/leftovers-final.txt`](run/leftovers-final.txt)); linger reset to `no` (its state before this work). `/dev/shm/a11-B12`
  removed. No local waiter on the coordinator machine.
