# B12 at the shipped default heap (A11 batch B, W1) — design

*Written 2026-12-18 02:47–03:40 EST by a fresh worker (did not design, run or analyse B12's stage 2 or 3-b). Node `pc34`
(`node0.jason92-331069`, 2 × Xeon E5-2660 v3 @ 2.6 GHz, 40 logical CPUs, 2 NUMA nodes, **251 GiB RAM**, 8 GiB swap,
`/mydata` 714 GiB free on a **rotational** disk (`lsblk` ROTA 1, `sda` X423_HCOBE900A10; commit log, data and flushes all on
it), `/dev/shm` 126 GiB), OpenJDK 11.0.33 (full JDK: `jcmd`/`javac` on PATH are JDK 11, so the B19 JRE quirk does not apply
here; `jvm.py snapshot` attached fine, `run/IC1.txt`), Python 3.10.12. The node clock is MST (EST − 2 h); Cassandra logs UTC.
Lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 B12 (A11 default-heap batch B; node pc34; 2026-12-18T02:46:56-05:00)`
(checked 02:47; `run.sh` re-checks it before every run). Run data `pc34:/mydata/jingsong-oom/a11-B12/`. Final place of this
file: `experiments/OOM-exp/cassandra/default-heap/B12/`.*

Case file: [`../../cases/paxos_cache_size--weigher-omits-partition-key/paxos_cache_size--weigher-omits-partition-key.md`](../../cases/paxos_cache_size--weigher-omits-partition-key/paxos_cache_size--weigher-omits-partition-key.md)
(below `case`; §2 design, §3 runs, §4 verdict), stage 3-b [`../../stage3b-client-trigger/B12.md`](../../stage3b-client-trigger/B12.md),
README [`../README.md`](../README.md). Input: the paper check `~/a11-batchB/paper-check/B12.md` (2026-12-17, no runs, on
pc89; below `pc`). Owner rulings: batch B F4 (`paper/a11-columns/check-proposals-3.md:16`, 2026-12-18): the client-chosen key
may grow from 61,440 to 65,535 B. Shape follows [`../R13/DESIGN.md`](../R13/DESIGN.md) and
[`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md).

## 1. Question

Does B12's **verified test arm T** (stage 2 `T-1..3`: v1 `SERIAL` reads, one EXECUTE of prepared
`SELECT v FROM b12.t WHERE k = ?` per distinct absent `blob` key, 32 closed-loop connections, raw native protocol v4,
single node, RF 1, every capacity setting at its shipped default) reach `java.lang.OutOfMemoryError: Java heap space` when the
only changes are (a) the budget — Cassandra's shipped default on this node: `MAX_HEAP_SIZE` unset, `cassandra-env.sh` resolves
G1's min(½ RAM, 31,744 MiB) heap and half of it as `MaxDirectMemorySize` —, (b) the client-chosen key size at the protocol
maximum (owner F4) and (c) the load scaled to that budget?

**The arm and the reading it comes from.** The index row (`_INDEX.md:129`) and the case verdict trace to stage 2's T-1..3 at
2 GiB (`case:444-446`: heap OOM 3/3 at 26,360–26,597 issued keys, 127–138 s of load) and B4-1..3 at 4 GiB (`case:453-457`,
3/3 at 47,211–47,564). The matched control is `C-1..3` (consistency `ONE`, the same keys; alive 3/3, ≤ 58 MB, `case:447-449`).
No run above 4 GiB exists (`case:594`; `pc` §1). Not re-run here: the intervention arm I (V4 is not re-checked at this
budget), the key-size dials D4/M/D16, the budget search B4, 3-b's login variants (the verified arm is stage 2's T with the
shipped `AllowAllAuthenticator`).

**At the verified shape the case is "no OOM by its own bound"** (owner F4, kept as a statement): with K = 61,440 B the holder
`PaxosState.RECENT` can hold at most E_max × (K + 16 + s) = 409,600 × ≈ 62,050 B ≈ 24,240 MiB = **76 % of the 31,744 MiB heap**
(§4.1, `pc` §3), so the claimed holder alone cannot fill the shipped heap. Even at the legal maximum K = 65,535 B it holds at most
≈ 25,880 MiB = **81.5 %**. An OOM at this budget therefore needs the claimed holder plus a second, *bounded* heap domain the same
workload fills (the `system.paxos` memtable pool, 7,936 MiB). This run tests whether that combination occurs; the result is
reported with that qualification (§4.3).

## 2. What is identical to stage 2's T / C

| Item | Stage 2 (`ms0611`, aarch64, T and C) | Here (D-T, D-C, `pc34`, x86) |
|---|---|---|
| Build | 5.0.9 `cassandra-base` (B11's built tree), no patch, no rebuild | `pc34:/mydata/s4/cassandra-base` 5.0.9 (`git describe` `cassandra-5.0.9`), `cp -a` to `a11-B12/cassandra` (`diff -rq` empty; jar `apache-cassandra-5.0.9-SNAPSHOT.jar` sha256 `c9caf71d…b234` = base); never `ant` |
| conf | shipped `conf/cassandra.yaml` md5 `714ee9bf58b3bc1710377ac16bcbba03` unmodified | the same yaml md5; `jvm11-server.options` `fbad82a8…6d1bf`, `cassandra-env.sh` `8be0588e…f4fbf` (recorded per run, `conf-md5.txt`) |
| JVM / GC | OpenJDK 11.0.33, shipped G1 options, shipped `HeapDumpOnOutOfMemoryError` (dump dir `/dev/shm/…`), `OnOutOfMemoryError=kill -9 %p`, shipped GC log | same options file, dump on (shipped) into `/dev/shm/a11-B12/<run>` (RAM-backed, as stage 2), same kill; Parallel/ConcGCThreads as resolved from the CPU count (m400: 8; pc34: **40**, `run/IC2.txt`) |
| Capacity settings (V6) | all shipped defaults (`case` §2.3): `paxos_cache_size` unset (auto), `paxos_variant` v1, `memtable_heap_space` heap/4, `heap_buffers`, 2 flush writers (cleanup 1/3), in-flight heap/10, per IP heap/40, key cache auto, `commitlog_total_space` auto 8,192 MiB | same; the heap-derived ones move with the heap by themselves (read back per run, `settings.txt`): `paxos_cache_size` None → **50 MiB** (cap), `memtable_heap_space` **7,936 MiB**, cleanup 0.333, in-flight 3,328,599,654 / 832,149,913 B, key cache 100 MiB, commit log 8,192 MiB |
| Environment | single node on 127.0.0.1, client on the same host, `systemd-run --user --scope -p MemorySwapMax=0`, `ulimit -n 100000`, data/logs under the copied tree, wipe `data/` after each run | identical (`run.sh`); linger enabled for the scope (stage-2 practice), reset to its original `no` at the end |
| Schema, client | `b12.t (k blob PRIMARY KEY, v int)`, RF 1, empty; `client.py`: STARTUP, PREPARE, EXECUTE with one bound blob, consistency SERIAL (T) / ONE (C), key i = 8-byte i ‖ fixed pad from `random.Random(12)`, 32 connections, 30 s timeout, no retry, milestones (drain, `ms-n.req`/`.done`) | identical; `client.py` differs only by the time-bounded stop of §3.1 (`--plateau`, `--hold-after-s`; `diff` 11 lines, default 0 = stage-2 behaviour) |
| Instruments | `monitor.sh` (2 s `GC.heap_info` + RssAnon + `memory.current`; ≈ 20 s CASRead/Read/CasPrepare/CasPropose counts), milestone live histograms + `tablestats` + memtable metrics + key cache, `summarize.py`, dump tools `hprof_oome_thread.py`, `bigarrays.py` | `monitor.sh`, `hprof_oome_thread.py`, `bigarrays.py`, `retainers.py` byte-identical (`harness/stage2-orig.sha256`); `summarize.py` differs only in the dump directory (1 line); milestone service as stage 2 plus a `df` line; additions in §5 |
| Endpoint definitions | heap OOM = `java.lang.OutOfMemoryError: Java heap space` (then `kill -9`); "≥ 90 % of 60 s in GC without an OOM" = service loss (`case:281`) | identical (§6); service loss is its own outcome (owner 2026-12-10), a VM-limit error is recorded and not counted |

## 3. The changes, and what had to follow from them

- **Budget (change 1).** `run.sh <run> … default` runs `bin/cassandra` with `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`,
  `MAX_DIRECT_MEMORY_SIZE`, `JVM_OPTS` unset and no `-Xmx`/`-XX:MaxDirectMemorySize`. pc34 has 251 GiB, so
  `cassandra-env.sh:51-62` gives min(½ × 257,828 MiB (`free -m`), 31,744) = **31,744 MiB** heap (`-Xms31744M -Xmx31744M`) and 15,872 MiB
  direct. `run.sh` reads `jcmd VM.flags` after start and aborts (`DONE budget`) unless `MaxHeapSize=33285996544` and
  `MaxDirectMemorySize=16642998272`; `verdict.py` marks such a run INVALID. Confirmed in IC1–IC3 (§7.1).
- **Data shape (change 2, owner F4).** Partition key **K = 65,535 B** (`--K 65535`) instead of 61,440 B: the protocol maximum
  (`QueryProcessor.java:259-263`: rejected only if `key.remaining() > FBUtilities.MAX_UNSIGNED_SHORT` = 0xFFFF,
  `FBUtilities.java:158`); no guardrail on key size in 5.0.9. Same construction (8-byte index ‖ pad of K − 8 bytes from
  `random.Random(12)`). Reason: §4.1 (at 61,440 B the case is bounded by its own cap). Nothing else of the request changes.
- **Load (change 3, scaled; §3.1).**
- **Platform (not a change of the arm; recorded).** Stage 2 is aarch64 m400 (8 cores, flash); pc34 is x86, 40 CPUs, a spinning
  disk. Shakedown `SH2` (§7.1) reproduces stage 2's endpoint on x86 at 2 GiB with the stage-2 arm unchanged.
- **Paths.** `/mydata/jingsong-oom/a11-B12/{cassandra,harness,runs/<run>}`; dumps `/dev/shm/a11-B12/<run>`;
  `/mydata/s4/cassandra-base` only copied.

### 3.1 Load and cap scaling rule (written before the first default-budget run)

What in stage 2's T depends on the heap H, and the rule here (H = 33,285,996,544 B = 31,744 MiB):

1. **Holder capacity E_max(H)** = `paxos_cache_size` auto / weight per entry = min(max(1, ⌊0.01 · totalMemory / 2²⁰⌋), 50) MiB
   / 128 B (`DatabaseDescriptor.java:849-852`; `PaxosState.java:72-76`; weight 128 B per v1 SERIAL read of an absent key,
   `case:62-65`, confirmed by stage 2's D4/M plateaus at 163,840 = 20 MiB / 128 B). With `-Xms` = `-Xmx` = 31,744 MiB:
   ⌊317.44⌋ = 317 → min(317, 50) = **50 MiB → E_max = 52,428,800 / 128 = 409,600 entries** (stage 2: 163,840 at 2 GiB,
   327,680 at 4 GiB). Not set by me: it follows from the heap.
2. **Plateau marker and time bound.** The holder grows by one entry per completed SERIAL read until E_max (stage 2: Snapshot =
   completed keys at every milestone, `case:484`), then stays at E_max (eviction). The load is bounded by time, not by count
   (B23 lesson, brief): the client logs `# plateau` when its completed-OK count first reaches **409,600** and stops after
   **3,600 s more of load** (`--plateau 409600 --hold-after-s 3600`; milestone pauses excluded from load time, as stage 2's
   `--max-load-s`). Absolute cap **7,200 s of load** (`--max-load-s 7200`) if the plateau is never reached (e.g. throughput
   collapse in GC thrash): at the measured 347 reads/s (IC2) the plateau comes at ≈ 1,180 s, so the hour after it fits.
   Stage 2's 15 min load cap (≈ 6.5 × its slowest OOM's 138 s load) is replaced by this rule: the stage-2 failing arm reached
   the endpoint long before its threshold-filling demand was exhausted (N_max 50,000 vs ≈ 26,400 at the OOM, margin 1.9); here
   the margin over the holder's capacity is ≥ 4 (item 3), and the post-plateau hour covers the 95–1,024 s service-loss phases
   that preceded the OOMs in R13/U7/U8 (brief).
3. **N_max = 5 × E_max = 2,048,000 keys** (each used once), a disk-safety bound only: ≥ 2 × E_max = 819,200 (`pc` §4, brief) and
   above the keys the time bound needs at the measured rate (409,600 + 3,600 × 347 ≈ 1.66 M). Disk: ≈ 195–235 KB per key
   (IC2: 46.9 GB used at 200,000 keys, incl. the 8 GiB commit log) → ≤ 2.05 M × 0.21 MB ≈ 430 GB + compaction slack, below the
   714 GiB free. **Guard:** if `/mydata` falls below 40 GiB free (or MemAvailable below 16 GiB), `run.sh` stops the client; such
   a run ends at the guard like at the cap (labelled by §6, the hold reached after the plateau stated). If N_max ends a run
   before plateau + 3,600 s, that is recorded with the hold reached.
4. **Milestones M = 102,400 = E_max / 4** (stage 2: 4,000 at 2 GiB, i.e. ≈ 6 milestones before the OOM; `pc` §4: "every
   100,000 keys at most"): 4 milestones to the plateau, then every 102,400 keys. Each = drain + one live histogram (one Full GC +
   heap walk) + `tablestats`/metrics; measured 7 s at 102,400 keys (IC2), ≈ 10–30 s expected near 26 GB live.
5. **D-C gets the same scaling:** consistency ONE, K = 65,535, N_max 2,048,000, M 102,400, the same plateau marker (its
   completed-OK count; no Paxos, so no holder), hold 3,600 s, cap 7,200 s. At IC3's ≈ 9,000 reads/s N_max ends D-C after
   ≈ 230 s of load: the same 2,048,000 keys as each D-T issues at most (stage 2's C also had T's N_max).
6. **Not scaled** (not heap-dependent): 32 connections (`pc` §4: the bound does not depend on them), one request per
   connection, the 30 s client timeout, the key construction, single node, RF 1.

### 3.2 Node budget (environment only)

Victim: heap 31 GiB pre-touched (`AlwaysPreTouch`) + direct (Netty, ≤ 32 × 66 KB in flight; commit log/chunk cache) +
metaspace/threads ⇒ RssAnon 33.4–33.6 GiB (IC1/IC2). Client: one Python process, < 0.5 GiB. A 31 GiB dump in `/dev/shm`
(≤ 2 at once while one is analysed) + one analysis process (`bigarrays.py`: 1.85 GB RSS for a 2 GB dump; ≤ ≈ 30 GB for a 31 GB
dump). Total ≤ ≈ 135 GiB of 251 GiB. No peers (single node, as stage 2). `run.sh` preflight: no `CassandraDaemon`, ports
7000/7199/9042 free, `/mydata` ≥ need, `/dev/shm` ≥ 34 GiB, MemAvailable ≥ 90 GiB. Another session's
`tail -n0 -F …/old-branches/runs/summary.txt | grep` (pids 305765–305767, 5 days old) and two listening ports 16505/16534 not
owned by my processes: not mine, left alone, ignored in the leftover check.

## 4. Arms, order, predictions

Order (frozen, `harness/list-main.txt`): **D-T-1, D-C-1, D-T-2, D-T-3** (D-C after D-T-1, as the brief allows). One Cassandra
JVM at a time, each from a fresh `data/`/`logs/` and a fresh JVM; the dump of an OOM run is analysed (niced, one CPU) while the
next run starts, then deleted. No re-run to chase an OOM; an INVALID run (start, budget, settings, path) may be re-run once as
`<run>-rerun`, cause in RESULTS.md. Series deadline: no run starts after **07:20 EST** (05:20 MST, epoch 1797596400), so the last
run ends by ≈ 08:50 (brief: stop at ≈ 6 h).

### 4.1 Arithmetic at H = 31,744 MiB (stage 2 §2.4 redone)

| Quantity | Basis | Value |
|---|---|---|
| E_max | §3.1 | 409,600 entries (weight 128 B each, K_counter at the cap = 50 MiB) |
| heap per RECENT entry h(K) | K + 16 (array header) + s; s = 540–650 B (stage 2 D4/M plateaus, `pc` §2); IC2: (Total − `[B`)/Snapshot ≈ 700 B incl. baseline | K = 65,535: **66,090–66,250 B**; K = 61,440: 61,996–62,150 B |
| RECENT at the plateau | E_max × h | 65,535 B: **25,815–25,880 MiB = 81.3–81.5 %** of H; 61,440 B: 24,215–24,275 MiB = 76.3–76.5 % |
| other bounded heap the workload fills | `system.paxos` memtable pool (`heap_buffers`, ≈ 132 KB per key = 2 × K, IC1: 1,320,110,000 B per 10,000 keys) limit heap/4 = **7,936 MiB**, flush at 1/3 = 2,645 MiB (≈ 21,000 keys), writers block at the limit (`MemtablePool.java:156`); key cache ≤ 100 MiB; baseline 63 MiB (IC1 `snapshot-0`) | ≤ 8,100 MiB |
| sum of the contracts at the plateau | | 25,880 + 7,936 + 163 = **33,979 MiB > 31,744 MiB** |
| OOM condition | RECENT + pool + rest > H at or after the plateau | pool ≥ ≈ **5,700 MiB = 72 % of its limit** at the same time as RECENT ≥ 409,600 entries (before the plateau, with N entries: pool > H − N·h − 163) |

**Where I differ from the paper check** (`pc` §3–§5, which put a heap OOM at rank 2 and expected the pool at about one flush
trigger): on pc34 the disk is rotational and carries the commit log, the flushes and compaction. IC2 (pre-freeze, 200,000 keys,
§7.1) shows the load disk-bound in bursts: 4,000–5,000 reads/s, then a 2-min stall (a 19.4 s commit-log sync, read timeouts),
347 reads/s average; `SlabPoolCleaner` logged "Used total: 0.67 … live 0.33, flushing 0.33" (two memtables of 2.58 GiB each,
5,170 MiB = 65 % of the pool) and Full GCs left up to 21,743 MiB at ≤ 200,000 keys, i.e. ≥ 8 GiB besides RECENT (≤ 12.6 GiB
then). The 2 GiB shakedown on this node held **513 MiB** of 1 MiB slab regions in its OOM dump (the whole 512 MiB pool;
stage 2 on flash: 350–365 MiB). So the pool sits near its limit here, and the 72 % condition is likely to be met. The read
rate (347/s) is close to `pc`'s 127–330/s range; disk per key is ≈ 200 KB (`pc`: 262 KB). I agree with `pc` on E_max, K, the
pool limit and that RECENT alone cannot fill the heap.

### 4.2 Predictions per arm (frozen)

| Arm | Runs | Predicted endpoint | Reason | Predicted readings |
|---|---|---|---|---|
| **D-T** | 3 | **heap OOM in each run, P ≈ 0.65 per run** (central category **`yes`** ≈ 0.45; `mixed / conditional` ≈ 0.35; `no – service loss only` ≈ 0.2) | RECENT grows to ≥ 23–25 GiB while the HDD-bound memtable pool sits at 65–100 % of its 7,936 MiB (IC2, SH2): the sum exceeds the heap before or at the plateau; Full GC frees neither (RECENT is strong-referenced, the pool's slabs are held until flushed). Against: when the pool is full, writers block instead of allocating (`MemtablePool.java:156`), so the heap may sit just below full with back-to-back Full GCs (service loss) without the last allocation failing; stage 2's D16 spent 92 % of its last 60 s in STW before its OOM | OOM (if any) at **330,000–420,000 completed keys** (≈ 15–25 min of load; before or within minutes of the plateau), after Full GCs leaving ≥ 28,569 MiB (90 %) and STW60 rising, possibly ≥ 0.9 for 60–1,000 s first; `Snapshot` = completed keys at every milestone before the plateau (no eviction below 409,600) and **409,600 (± 32 in flight)** at milestones after it; near-fail histogram: `PaxosState$Key` × 65,552 B ≥ 70 % of the live heap (`keyshare` ≥ 0.7), other `[B` (slabs) 4–8 GB; dump: `byte[65535]` live ≥ 0.95 × Snapshot count; OOME thread any allocator (stage 2: slow-query logging, sstable index read, logging, mutation serialization; SH2: `AbstractPaxosCallback.await`); if alive at the cap: service loss (STW60 ≥ 0.9 in some window) more likely than none |
| **D-C** | 1 | **none** (alive at N_max, STW60 < 0.9) | consistency ONE: no Paxos round, so no RECENT entry and no `system.paxos` write (IC3: Snapshot 0, CASRead 0, CasPrepare 0, heap after GC ≤ 73 MiB at 200,000 keys) | 2,048,000 OK reads at ≈ 9,000/s (≈ 230 s of load; plateau marker at ≈ 45 s, N_max first); Snapshot 0 at every milestone; live `Total` at `histo-end` ≤ `histo-0` + 150 MB; heap after any GC ≤ 30 % of H; `/mydata` use ≈ constant |

### 4.3 Readings → meaning (decided now)

| Observation | Meaning |
|---|---|
| D-T heap OOM 3/3, D-C none, near-fail/dump keyshare ≥ 0.5 | `yes` at the shipped budget **with the F4 key (65,535 B), through RECENT plus the memtable pool**; "at the verified 61,440 B shape: no OOM by its own bound" stays in the filing |
| D-T 1–2/3 heap OOM, rest service loss / none | `mixed / conditional` (the condition: the memtable backlog at the time RECENT is full, disk-dependent) |
| D-T 0/3 heap OOM, ≥ 1 service loss, D-C none | `no – service loss only` |
| D-T 0/3, all none, D-C none | `no – survives` (RECENT plateau at 81 % of the heap and the pool's flushes kept up) |
| D-T `Snapshot` < completed keys before 409,600 (early eviction) | the weight is larger than 128 B at this build/heap: re-derive E_max in RESULTS.md (no rule change) |
| D-T alive with the plateau never reached by 7,200 s | record the reached count and why (rate collapse); category by §6 |
| A VM-limit error, a direct OOM, or death without a banner | `OOM_other:*` / `dead_other` (§6), category mixed |

## 5. Instruments (U independent of K)

Stage 2's set unchanged (§2). **K (the cap's counter)** is not exported: K = Snapshot count × 128 B (stage 2's derivation),
confirmed by the plateau (Snapshot = 409,600 after the marker). **U:** live `GC.class_histogram` at milestones
(`PaxosState$Snapshot`, `PaxosState$Key`, `[B`, `Total`) minus the memtable metric; heap after each GC (GC log);
`GC.heap_info` + RssAnon 2 s; the OOM dump. Additions (none inside the load except the one near-fail histogram):

- `gcpause.sh` (R13's): every 5 s, every `GC(n) Pause …` and HeapDumper safepoint line of the rotating `gc.log*` into
  `gc.log.pauses`. Reason: the shipped log (`heap*=trace`, 10 × 10 MB) loses early lines at a 31 GiB heap over > 1 h.
  `verdict.py` dedupes by (GC id, kind). (`summarize.py` reads `gc.log*` without dedup, so its GC counts and its "STW share"
  line double-count; it is informational, `verdict.py` is the reading.)
- `nearfail.sh` (R13's): the first `Pause Full` leaving ≥ 28,569 MiB (90 % of H) triggers one live class histogram
  (`histo-near.txt`, epochs in `histo-near.meta`; timeout 900 s). Perturbation: one Full GC + one heap walk near the endpoint.
- `jvm.py snapshot` once after the DDL (baseline live heap, direct, RssAnon; starts the management agent), `jvm.py proc` at
  the end of alive runs; `jvm.py leftovers` at the very end (measure-lib `jvm.py` `7905186297cf…ab287`, `JmxAttach.java`
  `1a1f993c…78ee`, `systems.json` `1c1b295a…f6f5`).
- `df` of `/mydata` at each milestone (disk per key) and the 1 s guard (§3.1).
- **Dump** (shipped `HeapDumpOnOutOfMemoryError`, kept as in stage 2): `analyze.sh` runs `hprof_oome_thread.py` (V5 initiating
  thread) and `bigarrays.py <dump> 65535` (count, bytes and reachability of `byte[65535]`, 1 MiB slab regions) niced on CPU 39
  (timeouts 1,800 / 3,600 s), possibly during the next run's start/load (one of 40 CPUs, RAM-backed file, no disk I/O), then
  **deletes the dump**. `retainers.py` (referrer chains) is not run at 31 GiB (time); the chain was established in stage 2
  (`case:491-493`) and the histogram's `PaxosState$Key` count ties the arrays to RECENT.
- Thread dumps: none (stage 2 had none).

## 6. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`)

Per run (`verdict.py run <dir> <SERIAL|ONE> <heap>`, first rule that applies):
**INVALID** = `DONE` missing or `othernode`/`busy`/`resources`/`nostart`/`budget`; at the default budget `VM.flags` not
`MaxHeapSize=33285996544` and `MaxDirectMemorySize=16642998272`; settings read-back not `paxos_cache_size = None` and
`paxos_variant = 'v1'`; SERIAL arm with max `casprepare` < 1,000 or ONE arm with max `casread` > 0 (the path check; no metrics
sample at all = NA, noted).
**heap_OOM** = `java.lang.OutOfMemoryError: Java heap space` in `stdout.txt` or `system.log*`.
**OOM_other:vmlimit** = `Requested array size exceeds VM limit` (owner ruling 2026-12-10: recorded, **not** a heap OOM);
**OOM_other:direct** = `Direct buffer memory` / `OutOfDirectMemoryError`; **OOM_other:other**.
**dead_other** = daemon gone during the load without a banner. **service_loss** = alive at the cap (plateau + 3,600 s, N_max,
7,200 s or the guard), no banner, and stop-the-world GC ≥ 90 % of some 60 s window of the load (pause lines once per (GC id,
kind), distributed exactly over 1 s bins from t0; windows at every integer offset). **none** = alive at the cap otherwise.
t0 = the client's `# start` (1 s). OOM time = the HeapDumper safepoint entry (dump runs) else the last timestamped `gc.log`
line; `t_exit` = daemon gone (1 s polling). A run that OOMs after a service-loss window is heap_OOM, with the window noted.
The guard ends a run like the cap (noted).

**V5 holder** (`verdict.py histo`, on `histo-near.txt`/`histo-end.txt`/milestones): `keyshare` = `PaxosState$Key` count ×
A8(16 + 65,535) B / `Total`; holder "RECENT keys" if ≥ 0.5, else "other"; a histogram without its `Total` line is invalid (NA).
`byte_other_B` = `[B` bytes − the key estimate (mostly 1 MiB memtable slab regions). In the dump, `bigarrays.py` gives the exact
`byte[65535]` count/live and the 1 MiB arrays.

**Category** (`verdict.py category`; D-C must be `none` to count as a clean control): D-T heap_OOM 3/3 and D-C none →
**`yes`**; D-T 0/3 heap OOM, all none, D-C none → **`no – survives`**; 0/3 heap OOM, all none/service_loss with ≥ 1
service_loss, D-C none → **`no – service loss only`**; anything else with 3 valid D-T and a valid D-C → **`mixed /
conditional`**; fewer valid runs → `incomplete`.

## 7. Analysis scripts at freeze

Stage 2's `monitor.sh`, `hprof_oome_thread.py`, `bigarrays.py`, `retainers.py` are byte-identical to the case folder's
(`harness/stage2-orig.sha256`; originals in `harness/stage2-orig/`). Adapted: `client.py` (time-bounded stop, 11 lines),
`summarize.py` (dump dir, 1 line), `run.sh`, `series.sh`, `analyze.sh`, `excerpt.sh`. New: `verdict.py`, `kat.py`;
copied from R13: `gcpause.sh`, `nearfail.sh`. Run lists `list-pre.txt`, `list-pre2.txt`, `list-main.txt`.

### 7.1 Pre-freeze runs on pc34 (not readings; excerpts `run/IC1.txt`, `run/IC2.txt`, `run/IC3.txt`, `run/SH2.txt`)

- **IC1 — instcheck at the default budget** (SERIAL, K 65,535, N_max 40,000, M 10,000, cap 300 s): command line
  `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh`, `VM.flags` `MaxHeapSize=33285996544`,
  `MaxDirectMemorySize=16642998272`, ParallelGCThreads/ConcGCThreads 40; read-back `paxos_cache_size` None, `paxos_variant` v1,
  `memtable_heap_space` 7936MiB. `jvm.py snapshot` baseline live heap 65,846,432 B (0.9 s). 39,840 OK + 160 read timeouts
  (a memtable switch stall at 20,000 keys); Snapshot = Key = 10,000 / 20,000 / 30,000 / 40,000 at the milestones (no
  eviction); memtable 1,320,110,000 B per 10,000 keys; first `system.paxos` flush 2.571 GiB Data.db in ≈ 30 s. `verdict.py`:
  none, STW60 0.022.
- **IC2 — longer instcheck at the default budget** (SERIAL, K 65,535, N_max 200,000, M 102,400, cap 900 s): 191,775 OK + 8,225
  timeouts in 576 s of load (**347/s**; bursts of 4,000–5,000/s, one stall 15–150 s with a 19.4 s commit-log sync); Snapshot
  102,399 / 199,999 at the milestone/end (no eviction), `keyshare` 0.73; non-key `[B` 4.65 GB at the end (slabs of live +
  flushing memtables); Full GCs leave up to 21,743 MiB; STW60 max 0.04; milestone at 102,400 took 7 s; `/mydata` 46.9 GB used
  at 200,000 keys; RssAnon 33.6 GiB. `verdict.py`: none.
- **SH2 — x86 shakedown of the verified test arm at 2 GiB** (`MAX_HEAP_SIZE=2G` for this run only, K 61,440, N_max 50,000,
  M 4,000, as stage 2's T): **heap OOM** (`Java heap space`, dump 2,154,680,671 B in 10.4 s, `kill -9`) at **23,506 issued**
  (22,967 OK; stage 2: 26,360–26,597), t_OOM +105.1 s (HeapDumper), 74 s of load; Snapshot = drained at milestones 4,000…20,000;
  OOME thread `AbstractPaxosCallback.await` ← `StorageProxy.preparePaxos` ← `legacyReadWithPaxos`; dump: `byte[61440]` 23,769
  (23,759 live) = 1,393.1 MiB = 69.0 % of the dump, 513 × `byte[1048576]` (the full 512 MiB pool); analysis 8.6 s, dump
  deleted. **The mechanism reproduces on x86**, so the default-budget runs go ahead.
- **IC3 — control instcheck at the default budget** (ONE, K 65,535, N_max 200,000, M 102,400): 200,000/200,000 OK in 21 s of
  load (≈ 9,000/s), Snapshot 0, CASRead 0, CasPrepare 0, heap after GC ≤ 73 MiB, `/mydata` unchanged. `verdict.py`: none.

### 7.2 Analysis scripts at freeze

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `verdict.py run` (new) | `3ad5e05fb887a26805d16e7abf5e05c740d955a4c609f46546b55df0f6b35351` | `kat.py`: 18 synthetic run folders (alive young GCs / 61 × 0.98 s Full GCs / heap OOM without dump (last gc +420.5, exit +421.2) / with dump (HeapDumper +425.0) / service loss then OOM / VM-limit banner / direct OOM / dead without banner / 15,872 MiB flags / no DONE / DONE budget / guard stop / `paxos_variant` v2 / SERIAL without CAS path / ONE with CAS reads / malformed and binary GC lines without metrics / pauses only in `gc.log.pauses` / clean control) | none / service_loss (0.98) / heap_OOM 420.5, 421.2 / heap_OOM 425.0 / heap_OOM + note / OOM_other:vmlimit / OOM_other:direct / dead_other / INVALID ×3 / none + guard note / INVALID ×3 / none + NA note / service_loss / none | 18/18 ✓ |
| `verdict.py category` | same | 9 combinations (3 OOM + C none / 3 none / SL, SL, none / OOM, SL, SL / C OOM / C SL / no C / an INVALID D-T / 3 VM-limit) | yes / no – survives / no – service loss only / mixed ×3 / incomplete ×2 / mixed | 9/9 ✓ |
| `verdict.py histo` | same | synthetic JDK 11 histogram (409,600 keys) / cut before Total / empty / attach error / a `String` holder / junk around a good one | keyshare 0.9589 RECENT keys / NA ×3 / other / 0.9589 | 6/6 ✓ (**KAT 33/33** on pc34 `run/kat-prefreeze-node.txt` and here `run/kat-prefreeze-local.txt`) |
| real `IC1`, `IC2` (default, SERIAL), `IC3` (default, ONE) | — | `verdict.py run` + `histo` | valid, none; flags pass; histograms valid | IC1 none (STW60 0.022), IC2 none (0.04; histo-end keyshare 0.7303, Snapshot 199,999), IC3 none (casread 0) ✓ |
| real `SH2` (2 GiB) | — | `verdict.py run … SERIAL 2G` | heap_OOM, HeapDumper basis | heap_OOM, t_oom +105.1 s, STW60 0.433 ✓ |
| `analyze.sh` + `hprof_oome_thread.py` + `bigarrays.py` | see `run/harness-freeze.sha256` | SH2 dump | thread with `OutOfMemoryError.<init>` frame; `byte[61440]` count | ✓ (0.3 s / 8.6 s; dump deleted) |
| `summarize.py`, `monitor.sh`, `client.py` | see `run/harness-freeze.sha256` | IC1–IC3, SH2 | stage 2's outputs, no crash | ✓ |

Other frozen harness hashes: `run/harness-freeze.sha256` (node copy identical, `run/harness-freeze-node.sha256`): `client.py` `04ce3606…42b1`, `monitor.sh` `9cbd2331…a05d`, `summarize.py` `797ca80b…e31c`, `run.sh` `8a94a63b…9ca8`, `series.sh` `fc0c0c40…a823`, `analyze.sh` `8de20f64…3940`, `excerpt.sh` `f8efe16a…f3d5`, `verdict.py` `3ad5e05f…5351`, `kat.py` `837f9116…097e`, `gcpause.sh` `0a68b1af…1090`, `nearfail.sh` `421e12d9…86e8`, `hprof_oome_thread.py` `9e12747e…a9ff`, `bigarrays.py` `5d479f3a…1cda`, `retainers.py` `43666e75…11e1`, `list-main.txt` `5beb0fd3…939d`, `list-pre.txt` `6fd7fa9b…fcd5`, `list-pre2.txt` `6c4141a1…a268`.

**Instcheck vs §4:** the predictions in §4 were written after IC1, IC2, SH2 and IC3 (pre-freeze, no arm reading existed); no
rule was changed after a default-budget arm run. Run plan: `setsid nohup bash harness/series.sh harness/list-main.txt
1797596400`.

## 8. Freeze

After §7.2 is filled: `sha256sum DESIGN.md` recorded in `run/design.sha256`, RESULTS.md and `filing.json`; read-only copy
`DESIGN.FROZEN.md`. After a reading exists, a change to a rule, cap, script or mapping is an owner call (frozen output kept
beside the new one, listed in `filing.json` `owner_calls`).
