# B13 at the shipped default heap (A17, W1) — design

*Written 2026-12-09/10 (EST) by a fresh worker that did not design or run B13's stage 2. Node `pc91` only (lock
`/mydata/s4/NODE-LOCK/owner` = `jingsong-a17 B13`); run data `pc91:/mydata/jingsong-oom/a17-B13/`. Final place of this
file: `experiments/OOM-exp/cassandra/default-heap/B13/`.*

Case: [B13 case file](../../cases/networking_cache_size--v5-stalled-client-frame-overflow/networking_cache_size--v5-stalled-client-frame-overflow.md)
(stage 2: `verified-OOM · deployment`, heap 2 GiB / direct 2 GiB 3/3; endpoint also at direct 4,096 / 7,936 / 15,872 MiB
with heap 2 GiB); stage 3-b: [`../../stage3b-client-trigger/B13.md`](../../stage3b-client-trigger/B13.md). Why this arm:
[`../README.md`](../README.md). Worked shape followed: [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md).

## 1. Question

Does B13's verified OOM (16 stalled protocol-v5 clients make the node hold every response frame in the `networking`
`BufferPool`'s unchecked `allocateDirect` overflow until `OutOfMemoryError: Direct buffer memory`) hold at Cassandra
5.0.9's **real shipped default budget** on a 125 GiB node, i.e. **heap 31,744 MiB and direct 15,872 MiB** as
`conf/cassandra-env.sh` resolves them under the shipped G1 (`jvm11-server.options:63`)? Stage 2 never ran heap 31,744 MiB:
its largest run (`BA_r1`) was heap 2,048 MiB with the node's auto direct 15,872 MiB (OOM at 286.0 s). The question is whether
the 15× larger heap changes anything (heap-derived defaults, GC behaviour on `Bits.reserveMemory`'s `System.gc()`, or the
exit path), so that the A11 column can read "OOM at the shipped default" or not.

## 2. What is identical to the stage-2 verified test arm (`T_r2`/`T_r3` form)

- **Build:** Cassandra 5.0.9 unpatched, a copy of `pc91:/mydata/s4/cassandra-base` in `/mydata/jingsong-oom/a17-B13/cassandra`
  (jar sha256 `570b5249…0176e` on this x86_64 node; stage 2 ran an aarch64 build `e55f4f29…5a942` on `ms0617`; same tag,
  different machine). Base never touched.
- **Topology and config:** one node on `127.0.0.131` (native 9042, storage 7000, JMX 7313); yaml diff = environment keys only
  (cluster name, listen/rpc/seeds, five directories) — instcheck `IC-1/V-yaml.diff`; `cassandra-env.sh` diff = the JMX port
  only; `jvm11-server.options` and `jvm-server.options` identical to the build's (`IC-1/V-env.diff`). **Every capacity
  setting at its shipped default (V6)**: `networking_cache_size` unset (→ min(128 MiB, heap/16) = 128 MiB at both 2 GiB and
  31 GiB heap; instcheck startup line "128.000MiB for networking"), `file_cache_enabled=false`,
  `native_transport_max_threads=128`, all `native_transport_*` limits unset.
- **Data template:** 64 partitions × 56 rows × 65,536 B over v4 (`B13Load`), 3,584 rows, 2 SSTables, 236,214,828 B live
  (stage 2: 236,216,093 B), built once with the stage-2 `tmpl.sh` (heap 2 GiB; data only, not a reading); restored into every
  lifetime.
- **Trigger and clients:** `stall5.py` unchanged: C = 16 raw v5 sockets, `SO_RCVBUF` 65,536 requested before connect (the kernel
  reports 131,072, as in stage 2), w = 1 request per socket per period = 1 s (λ = 16/s, the stage-2 pacing after its P1 decision),
  `SELECT v FROM b13.t WHERE pk = <(k·4+i) mod 64>` CL ONE (≈ 3,670,300-B response), mode `stall` (never reads), close with
  `SO_LINGER 0` on the stop file. Probe `probe5.py` unchanged (one reading v5 connection, `system.local` once per s, 2 s timeout).
- **Instruments unchanged:** `B13Sample` (JMX 500 ms: JDK direct `MemoryUsed`/`Count`, `networking` pool `Size`/`UsedSize`/
  `OverflowSize`, `chunk-cache` `Size`, `Client.*`, `BytesSent`, NTR active/pending), `nmt.sh` (NMT Other every 2 s; RssAnon,
  `memory.current`, `oom_kill` every 1 s), `ss.sh` (Σ Send-Q every 2 s), OOM watcher every 1 s with `jcmd GC.class_histogram`
  → `hist-at-oom.txt`, `VM.native_memory` → `nmt-at-oom.txt`, `ss` → `ss-at-oom.txt` at the first OOM line; `first-oom.txt`.
  JVM extras as stage 2 `T_r2`/`T_r3`: `-XX:NativeMemoryTracking=summary`, `-Dcassandra.printHeapHistogramOnOutOfMemoryError=true`,
  `-XX:ErrorFile`, `-XX:-HeapDumpOnOutOfMemoryError` (DUMP=0: no 31 GiB hprof; the histogram at failure is the V5 holder evidence).
  Shipped `-XX:OnOutOfMemoryError=kill -9 %p` unchanged. Pinning: Cassandra `taskset -c 0-5`, clients/sampler/jcmd on 6–7.
- **Per-lifetime procedure** (`arm.sh`): preflight → fresh `node/` → restore template → start → wait for "Starting listening
  for CQL clients" → samplers + probe → 10 s idle baseline → `stall5.py` → window → stop file, 5 s, collect, stop, wipe data.
  Window rule: until the first OOM line + 20 s, or process death + 5 s, else the cap.
- **Endpoint definitions and outcome classes:** stage-2 §2.6, unchanged (§6 below).

## 3. The one change: the budget

`ctl.sh start` with `XMX=auto DIRECT=auto` unsets `MAX_HEAP_SIZE`, `HEAP_NEWSIZE` and `MAX_DIRECT_MEMORY_SIZE` and sets no
`-Xmx`/`-XX:MaxDirectMemorySize`, so `cassandra-env.sh:51-67` resolves them: G1 → `heap_limit` 31,744; `free -m` total
128,850 → half 64,425 > 31,744 → **heap 31,744 MiB, direct 31,744 / 2 = 15,872 MiB**. Confirmed before the freeze from the
running JVM in the instcheck `IC-1`: `jcmd VM.flags` `-XX:MaxHeapSize=33285996544` (= 31,744 MiB), `-XX:InitialHeapSize=33285996544`,
`-XX:MaxDirectMemorySize=16642998272` (= 15,872 MiB), `+UseG1GC`, `+AlwaysPreTouch` (`IC-1/V-flags-all.txt`); `V-launch-env.txt`
shows no `MAX_HEAP_SIZE`/`HEAP_NEWSIZE`/`MAX_DIRECT_MEMORY_SIZE` in the launch environment. Every run records the same and
`verdict.py` marks a run INVALID unless its flags read exactly 31,744 / 15,872 MiB.

Environment-only differences from stage 2 (none is a capacity setting): node `pc91` (x86_64, 32 cores, 128,850 MiB, kernel
5.15.0-203, OpenJDK 11.0.33, `tcp_wmem` max 4 MiB as on ms0617); run root; the safety scope is a **system** scope via
`sudo systemd-run --scope --uid` (pc91 has no user linger) with `MemoryMax=80G` (stage 2: 48G, which a 31 GiB heap + 15.5 GiB
direct would hit) and `MemorySwapMax=0` — non-binding: the reachable JVM total is ≤ 31 + 15.5 + ≈ 1 (Netty) + ≈ 1 (metaspace,
threads, NMT) ≈ 48.5 GiB; preflight requires `MemAvailable` ≥ 60 GiB (stage 2: 30); `b13peaks.py` calibrates the log's
time zone per run instead of assuming UTC (§8); `jvm.py snapshot` once after start (before the idle baseline; it forces full
GCs on an idle node) and `jvm.py direct` at the window end (no GC); full `VM.flags` kept.

## 4. Scaling of the load (written before the first run)

Stage 2 sized the load from the **direct budget D** (case §2.4: demand to fill D ≈ (D − idle) / 3.5 MiB per held response;
T sends ≈ 2.2 × that, M ≈ 0.55 ×; the window 110 s ≈ 2.9 × the expected time to endpoint). With shipped defaults D = heap / 2,
so this is "load the stage-2 design scales with the heap". Rule: multiply every D-derived quantity by
**f = D_default / D_stage2 = 15,872 / 2,048 = 7.75**, rounding up to an integer:

| Quantity | Stage 2 (D 2,048) | Rule | This arm (D 15,872) |
|---|---|---|---|
| Requests per connection, test | 80 (1,280 total ≈ 4,400 MiB = 2.15 × D) | 80 × f | **620** (9,920 total ≈ 34,200 MiB = 2.15 × D) |
| Requests per connection, control | 20 (320 ≈ 1,100 MiB = 0.54 × D) | 20 × f | **155** (2,480 total ≈ 8,560 MiB = 0.54 × D) |
| Window cap from `LOAD_START` (time/load cap) | 110 s | ⌈110 × f⌉ | **853 s** |
| C, λ, response size, idle baseline, +20 s after the OOM line | 16, 16/s, 3.67 MB, 10 s, 20 s | not D-derived | unchanged |

At λ = 16/s the test sends for 620 s (OOM expected ≈ 285 s, so the cap is not reached); the control sends 2,480 requests in
155 s and then holds them until 853 s (≈ 700 s of holding, ≥ stage 2's 90 s × 7.75). Stage 2's "one repeat of T with R = 160"
allowance is **not** carried over (A17 brief: no retries to chase an OOM). A run reaching 853 s without the endpoint is a
result ("no OOM within 853 s"): its U_F, heap, GC and probe readings are recorded and it is stopped.

## 5. Arms, order, predictions

| Arm | Runs | `arm.sh` arguments | Prediction (reason) |
|---|---|---|---|
| **D-T** test | DT-1, DT-2, DT-3 (clean lifetimes, V1) | `auto stall 16 620 853` | **`NIO-NET` 3/3 at ≈ 280–292 s** after `LOAD_START`: U_F rises at ≈ 56 MiB/s (16 × 3.45 MiB) to D − idle ≈ 15,814 MiB; stage 2's `BA_r1` (same D, heap 2 GiB) reached it at 286.0 s; the heap is not in the path (held frames are direct; heap peak ≤ ≈ 2 GiB of 31 GiB), `networking_cache_size` resolves to 128 MiB at both heaps, so K = 128 MiB. Last sample before the OOM: `MemoryUsed` ≥ 0.99 × D, overflow ≥ 15.5 GiB, ≈ 4,500–4,700 responses produced. Histogram at failure: `ChannelOutboundBuffer$Entry` and `BufferPoolAllocator$Wrapped` ≈ 4,550 × 29 ≈ 130,000 (stage 2 at D 2,048: 16,546), `DirectByteBuffer$Deallocator` ≈ 15,700 MiB / 131,070 B ≈ 125,000. After the OOM: forced heap OOM via `JVMStabilityInspector` and `kill -9` (as every stage-2 OOM run), or the JVM stays up with repeated "A task raised an exception" — recorded, not part of the class. Probe ok until the endpoint, lost after. |
| **D-C** matched control (V2, one run, A17 brief) | DC-1 | `auto stall 16 155 853` | **`NONE`**: U_F ≈ 2,480 × 3.45 MiB − Σ Send-Q ≈ 8,500 MiB (≈ 0.54 × D, stage 2 M: 0.525), flat from `SENT_ALL` (≈ 155 s) to 853 s; K = 128 MiB; probe ok ≥ 90 %. |

Order: **DT-1, DC-1, DT-2, DT-3** (D-C after DT-1). Queue file `queue-a17.txt`; queue cutoff 2026-12-10 04:30 EST. A
failed start (not listening 180 s after start, one retry inside `arm.sh`) stops the queue; such a run is rerun once and
recorded. No arm beyond these four without a reason written in RESULTS.md.

## 6. Endpoint definitions (stage-2 §2.6, unchanged; first OOM line, "JVM Arguments" and `CompileCommand` lines excluded)

| Class | Rule | Meaning |
|---|---|---|
| `NIO-NET` | `java.lang.OutOfMemoryError: Direct buffer memory` and `org.apache.cassandra.utils.memory.BufferPool.allocate` in the first-OOM excerpt | **claimed endpoint** |
| `NIO-OTHER(counts)` / `(competing)` | `Direct buffer memory` elsewhere; counts only if the last sample has pool `UsedSize` ≥ 0.8 × D | reported separately |
| `NETTY` | `OutOfDirectMemoryError` first | competing |
| `HEAP` | `Java heap space` / `GC overhead limit exceeded` first (not the forced one) | competing |
| `KILL` | `oom_kill` > 0 in the scope's `memory.events` | competing |
| `NONE` | no OOM line in the window | no endpoint |

U_F = JDK direct `MemoryUsed` − idle median (independent of the pool's counters); K = `networking` `Size − OverflowSize`
(the pool's checked counter); C = 128 MiB. Bypass reading: U_F > C and K ≤ C at the endpoint.

## 7. Verdict mapping (`verdict.py`, applied mechanically)

Per run: INVALID if the flags do not read heap 31,744 / direct 15,872 MiB, no load was sent, or no readings; else `OOM`
(`NIO-NET`, `NIO-OTHER(counts)`), `NONE`, or `COMPETING:<class>`. NONE runs also get `service_loss` = probe ok share after
`LOAD_START` < 0.90. Category: **yes** = 3 valid D-T runs, 3/3 OOM, D-C valid and NONE; **no – survives** = 3 valid D-T,
0/3 OOM, no competing, no service loss; **no – service loss only** = same with ≥ 1 service loss; **mixed / conditional** =
anything else (1–2/3, a competing endpoint, D-C reaching the endpoint, an INVALID run).

## 8. Analysis scripts at freeze

All in [`harness/`](harness/). Known-answer test `ka_test.py` builds synthetic run folders and checks both scripts;
run locally and on pc91: **KA PASS 19/19** both times (output kept in `run/ka-test.txt`). Real pre-freeze instcheck at the
default budget: `IC-1` = `arm.sh IC-1 auto stall 2 4 30` (stage 2's `shake` shape; not a reading), 2026-12-09 23:43 EST.

| File | sha256 | Inputs | Expected / actual |
|---|---|---|---|
| `b13peaks.py` (stage-2 copy; only the log time zone is calibrated per run from the "Starting listening for CQL clients" line vs `args.txt`'s `listening` epoch, rounded to hours) | `1e5ae65be1a352bcf29469132cc827b0fd860d5e97ae14d3f25f5685a6ae4de5` | pass set A (3 × OOM at 280 s, log zone UTC−5, U_F 15,800 MiB) | class NIO-NET, oom_at_s 280.0, tz −5, U_F 15,800.0, K 128.0 / **same** |
| | | fail set B (NONE, UTC log) | class NONE / **NONE**; tz not computed without an OOM line / **None** |
| | | malformed: garbled `samples.csv`; empty folder | no crash, readings written / **yes**; empty → class NONE, sent_total 0 / **NONE, 0** |
| | | real instcheck `IC-1` (default budget) | class NONE, D 15,872 MiB, idle direct ≈ 50–60 MiB, K ≤ 128 MiB, 8 sent / **NONE, 15,872, 57.5 MiB, K 24 MiB, 8 sent, 8 produced, probe 32/32 ok** |
| `verdict.py` (new) | `e4e97db9292c198fb9c87a62995bd085e0ebf2c269b40f2d46c75ecdb6aa339c` | A: 3 OOM + DC NONE | 3/3, NONE, yes / **same** |
| | | B: 3 NONE, probe ok | 0/3, no – survives / **same** |
| | | C: 3 NONE, probe timing out | no – service loss only / **same** |
| | | D: DT-2 garbled, DT-3 empty, DC heap 2,048 | DT-3 INVALID, DC INVALID, mixed / conditional / **same** |
| | | E: 2 OOM + 1 NONE | 2/3, mixed / conditional / **same** |
| `ka_test.py` (new) | `c3053b80ce47e0080e959ffc755b0c69d232e9201e8ff7e99762402a4f451678` | — | KA PASS 19/19 |
| `nmt.py` (stage 2, unchanged) | `faed39fe1afa5dc17b5e7eefdf78f6cca366066ebd70187d710fae21a4e767b6` | IC-1 `nmt.csv` | rows parsed / **yes** (dU_N 32.0 MiB) |
| `measure-lib` `jvm.py` | `7905186297cf042449a9bee60a49bd4584b0bd46621e74e31b4aa9916d2ab287` (`JmxAttach.java` `1a1f993c…`, `systems.json` `1c1b295a…`) | IC-1 `snapshot`, `direct` | live heap 68.4 MB, direct 51.9 MB at start / **read** |

Run scripts (not analysis; full list of sha256 in `run/harness-sha256.txt`): `arm.sh` `3c1f83643efc817b0d3464a8108e18103376dd3e6047158929d96fede9aed4fd`,
`ctl.sh` `2e7904d17bb5ca98689dc5800018dfec8b0c1b2b0fb618008b6166ff970feb13`; `stall5.py`, `probe5.py`, `B13Sample.java`, `B13Load.java`,
`nmt.sh`, `ss.sh`, `drv.py` byte-identical to stage 2.

## 9. Resources and time

pc91 alone (lock). Victim ≤ ≈ 48.5 GiB of 125.8 GiB; clients + sampler < 1.5 GiB; disk: distribution copy 0.42 GB, template
0.24 GB, a node copy per lifetime (wiped). Time: DT ≈ 7 min each, DC ≈ 15.5 min → ≈ 40 min of node time. Nothing left
running; the run folder is trimmed at the end (distribution copy, template, data deleted; logs, conf, harness, readings kept).
