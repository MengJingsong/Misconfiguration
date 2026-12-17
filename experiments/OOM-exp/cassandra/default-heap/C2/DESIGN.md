# C2 at the shipped default budget (A11 batch A1, W1) — design

*Written 2026-12-17 09:31–09:55 EST by a fresh worker that did not design or run C2's stage 2 or 3-b. Node `pc89`
(`node2.jason92-330682`, 2 × Xeon E5-2667 v2 @ 3.3 GHz, 32 logical CPUs, 128,850 MiB, kernel 5.15.0-203, OpenJDK 11.0.33.1
JRE + JDK 8 tools), lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 C2 (A11 default-heap batch A1, 2026-12-17T09:30:18-05:00)`
(checked 09:31 and by `arm.sh` before every lifetime). Run data `pc89:/mydata/jingsong-oom/a11-C2/`. Final place of this file:
`experiments/OOM-exp/cassandra/default-heap/C2/`.*

Case file: [`../../cases/convergence/coordinator_read_size_fail_threshold-concurrent-reads/coordinator_read_size_fail_threshold--concurrent-reads.md`](../../cases/convergence/coordinator_read_size_fail_threshold-concurrent-reads/coordinator_read_size_fail_threshold--concurrent-reads.md)
(below "case file"; stage-2 harness and logs in that folder), stage 3-b [`../../stage3b-client-trigger/C2.md`](../../stage3b-client-trigger/C2.md),
paper check `paper/a11-columns/step0/paper-check/C2.md`, method [`../README.md`](../README.md); shape follows
[`../B13/DESIGN.FROZEN.md`](../B13/DESIGN.FROZEN.md) (direct endpoint) and [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md).

## 1. Question

Does C2's verified arm **S-A** (`verified-OOM · deployment`, unprotected configuration: shipped defaults, read thresholds
off; 64 v4 connections keep single-partition 3.5 MiB reads outstanding and drain each socket at 2 MiB/s; every finished
response is encoded into Netty pooled direct memory and waits in the channel's outbound buffer, nothing bounds them →
Netty `OutOfDirectMemoryError` in `Message.encode`) reach its endpoint at Cassandra 5.0.9's **real shipped default budget**
on a 125 GiB node, i.e. heap **31,744 MiB** and direct **15,872 MiB** as `conf/cassandra-env.sh:51-62` resolves them under
the shipped G1 (`jvm11-server.options:63`)?

**What exists.** S-A ran only at heap 2 GiB / direct 3,982 MiB (auto on apt140's 15.6 GiB): direct OOM 3/3 at ≈ +11 s
(case file §3.2). The largest direct limit ever run is 7,936 MiB (`X-S-d7936-1`, **arm B**, heap 2 GiB, 2,048 outstanding,
1/1). The case file calls 7,936 MiB "the largest direct limit `cassandra-env.sh` can resolve" (§1.4, §3.2; also 3-b §Budgets).
**I disagree, with the paper check:** that holds only under CMS (`heap_limit` 15,872 → direct 7,936); under the shipped G1
`heap_limit` is 31,744 and direct = heap_limit / 2 = 15,872 MiB, confirmed below from the running JVM. So the shipped budget
was never run, and the direct limit at it is 4.0 × S-A's.

## 2. What is identical to the stage-2 verified test arm S-A (and its matched control M-S-A)

| Item | Stage 2 S-A (apt140 victim, apt138 client) | Here (pc89, D-T / D-C) |
|---|---|---|
| Build | Cassandra 5.0.9 unmodified (`apt140:~/cassandra-b1`) | copy of `pc89:/mydata/s4/cassandra-base` (`bin conf lib build pylib tools`) in `a11-C2/cassandra`; jar sha256 `c9caf71d…0659b234` (= base); base never touched |
| Topology | single node, RF 1; client on another host | single node, RF 1; client on the same node over loopback, as the 3-b confirm (`3b.md`: same endpoint); the drain is client-throttled, so the outbound backlog forms the same way |
| Config | pristine `conf/`, yaml diff = addresses + directories; arm A adds nothing | pristine `conf/`, yaml diff = the five directories only (`V-yaml.diff`; listen/rpc stay the shipped `localhost`); `cassandra-env.sh`, `jvm-server.options`, `jvm11-server.options` identical (`V-env.diff` empty) |
| Capacity settings (V6) | all default; read thresholds off (arm A) | all default, read back per run from the "Node configuration" line (`V-nodeconf.txt`): `read_thresholds_enabled=false`, `coordinator_read_size_fail_threshold=null`, `local_read_size_fail_threshold=null`, `native_transport_max_threads=128`, `concurrent_reads=32`, `native_transport_max_request_data_in_flight(_per_ip)=null` (heap/10, heap/40), `native_transport_timeout=12s`, `native_transport_queue_max_item_age_threshold=1.797…E308` (off), `native_transport_rate_limiting_enabled=false`, `native_transport_max_concurrent_connections=-1`, `native_transport_idle_timeout=0ms`, `native_transport_receive_queue_capacity=1MiB`, `file_cache_enabled=false`, `networking_cache_size=null` |
| Data, every lifetime | `C2Load` (driver 3.12.1, v4): schema `c2.t (pk int, ck int, v blob, PK (pk, ck))`; 64 partitions × 56 rows × 65,536 B random; pk 1000 × 72 rows; `nodetool flush`; rejection-control reads of pk 1000 and pk 0; `GC.run`; baseline reading | identical (`C2Load.java`, `logback-load.xml` byte-identical; same commands in `arm.sh`). Arm A: pk 1000 returns 72 rows / 4,718,592 B (no per-query cap), as stage 2's 15/15 |
| Client | `slowread.py` (raw v4, 64 connections, STARTUP only, `SELECT v FROM c2.t WHERE pk=<random of 64>`, CL ONE, page size 5000, closed loop, token-bucket drain 2,048 KiB/s per connection, `SO_RCVBUF` 65,536) | `slowread.py` **byte-identical** (sha256 `b9c3f21a…`); same arguments except the steps and cap (§4) |
| Instruments | `C2Sampler` (JMX 1 s: heap, old post-GC, NTR active/pending/completed, ReadStage, `java.nio` direct, clients), NMT *Other* via `jcmd VM.native_memory` every 10 s, GC + safepoint log, `gcwin.py`, OOM excerpt, hprof + `hprofhist.py` | `C2Sampler.java`, `gcwin.py` byte-identical (JDK 8 `javac -source 8 -target 8`, run on JDK 11); NMT readings every 10 s (stage-2 form, `readings.csv`) **plus** a 2 s NMT *Other* series (`nmt.sh` → `nmt.csv`); same GC log option; OOM watcher (`watch.sh`, 0.3 s); class histogram at failure instead of the hprof (below) |
| Endpoint definitions | Java heap OOM, Netty/JVM direct OOM, or ≥ 90 % STW over ≥ 60 s (`gcwin.py`); S-A's endpoint: Netty `OutOfDirectMemoryError` in `Message.encode` on a `Native-Transport-Requests` thread, then `JVMStabilityInspector`'s forced heap OOM and `kill -9` | identical (§6) |
| Per-lifetime procedure | start → ready → data → flush → control reads → `GC.run` → base reading → client → readings until death or client end → (alive: +10 s reading, `GC.run`, reading) → OOM/GC check → stop → wipe node dir | identical (`arm.sh`), plus: preflight (lock line, no other Cassandra, ports 9042/7000/7199 free, `MemAvailable` ≥ 60 GiB), `jcmd VM.flags -all` after ready, kernel OOM-kill check (`dmesg`), window rule: death, or client end, or 120 s after the first OOM line with the JVM still alive |

**Instrument-only JVM additions** (in `JVM_EXTRA_OPTS`, after the shipped options): `-XX:NativeMemoryTracking=summary` and
the `-Xlog:gc…` line (both as stage 2), `-XX:-HeapDumpOnOutOfMemoryError` (no 31 GiB hprof: the forced heap OOM fills the
31 GiB heap with `long[]` before the dump; the holder evidence is the class histogram instead, as B13),
`-Dcassandra.printHeapHistogramOnOutOfMemoryError=true` (Cassandra's own `HeapUtils.logHeapHistogram`, run in the failing
thread before the forced heap OOM; `jcmd` resolves to JDK 8's on PATH), `-XX:ErrorFile`. None is a capacity setting; the
shipped `-XX:OnOutOfMemoryError="kill -9 %p"` is unchanged.

**Tools on pc89.** JDK 11 is a JRE; `jcmd`/`javac` are JDK 8 (`/usr/lib/jvm/java-8-openjdk-amd64/bin`); JDK 8 `jcmd`
attaches to the JDK 11 JVM (checked in IC-1: `VM.flags`, `VM.native_memory`, `GC.run`, `GC.class_histogram` all worked).
`measure-lib/jvm.py` (`version`: `jvm.py 79051862…`, `JmxAttach.java 1a1f993c…`, `systems.json 1c1b295a…`) refuses a JRE
target (B19/R22), so heap/direct come from `C2Sampler`, NMT and `VM.flags`; `jvm.py leftovers` is used for the final clean check.

## 3. The one change: the budget

`arm.sh` unsets `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE` and passes no `-Xmx`/`-Xmn`/`-XX:MaxDirectMemorySize`,
so `cassandra-env.sh` resolves G1 → `heap_limit` 31,744; `free -m` total 128,850 → half 64,425 > 31,744 → heap 31,744 MiB,
direct 31,744 / 2 = 15,872 MiB. **Confirmed before the freeze** in instchecks IC-1 and IC-2: command line
`-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh`; `VM.flags`
`MaxHeapSize = 33285996544`, `InitialHeapSize = 33285996544`, `MaxDirectMemorySize = 16642998272`, `UseG1GC = true`,
`AlwaysPreTouch = true`, `G1HeapRegionSize = 16777216`, `ParallelGCThreads = 32`, `HeapDumpOnOutOfMemoryError = false`
(`run/IC-1/V-flags.txt`); launch environment without the three variables (`V-launch-env.txt`). `arm.sh` aborts a lifetime
whose flags differ (args `done=budget`); `verdict.py` marks it INVALID. Netty's no-cleaner counter limit
(`io.netty.maxDirectMemory` unset) equals `MaxDirectMemorySize`: stage 2's error lines read `max: 4175429632` (3,982 MiB) and
`max: 8321499136` (7,936 MiB), so here `max` should read **16,642,998,272 B = 992 chunks of 16 MiB**.

Heap-derived defaults that move with the heap (none binds in this mechanism, case file §1.2): in-flight request limits
heap/10, heap/40 (request bytes ≈ 60 B per SELECT, released at hand-off), memtable space heap/4 (64 × 3.5 MiB written once).

## 4. Scaling of the load (fixed before the first run)

**Holder and threshold.** Held direct ≈ base + R_out × s, R_out = encoded responses waiting to drain, bounded only by the
client's outstanding count (case §1.2–§1.3, `PreV5Handlers.java:91-97`, no `isWritable()` in `transport/`). Each response
(3,670,016 value bytes + framing) takes one 4 MiB size-class run in a 16 MiB chunk (`maxOrder=11`), i.e. at most 4 per
chunk; stage 2 measured s ≈ 4.4 MiB (NMT ramp, case §3.1) and 3.45–3.70 responses per chunk at failure (§3.4: 851–906
responses in 244–248 chunks at 3,982 MiB; 1,834 in 496 at 7,936 MiB). The Netty counter fails at the 993rd chunk, so the
threshold here is R* ≈ 992 × (3.45–3.70) ≈ 3,420–3,670 responses, and **R* ≤ 992 × 4 − (chunks held at base) < 3,968 under
perfect packing**.

**Rule: every quantity of the stage-2 S-A design that was sized to the direct limit D is multiplied by
f = D_default / D_stage2 = 15,872 / 3,982 = 3.986, rounded up** (per connection, so the 64 connections and their drain stay
unchanged). Stage-2 S-A sent 64 × 16 = 1,024 outstanding against R*(3,982) ≈ 851–906 (margin 1.13–1.20 × R*; 1.03 × the
perfect-packing bound 992); the same rule keeps the margin.

| Quantity | Stage 2 S-A / M-S-A (D 3,982 MiB) | Rule | Here (D 15,872 MiB) |
|---|---|---|---|
| Outstanding per connection, test | 16 (1,024 total) | ⌈16 × f⌉ | **64 (4,096 total)** = 1.12–1.20 × R*, ≥ 1.03 × the packing bound |
| Step time, test (`16:120`) | 120 s | ⌈120 × f⌉ | **479 s** |
| Client cap, test | 150 s | ⌈150 × f⌉ | **598 s** (the client stops at the end of its steps, 479 s, as in stage 2) |
| Outstanding per connection, control M-S-A | 2 (128 total) | ⌈2 × f⌉ | **8 (512 total)** |
| Step time / cap, control (`2:60`, 70) | 60 s / 70 s | ⌈× f⌉ | **240 s / 280 s** |
| Connections, drain per connection, page size, data, `SO_RCVBUF` | 64, 2,048 KiB/s, 3.5 MiB, 64 × 56 × 64 KiB, 65,536 | not D-derived | unchanged |

**How the test load is sent (the 12 s queue age).** `Dispatcher.processRequest` (`Dispatcher.java:355-368`, 5.0.9 on pc89)
answers any request that waited more than `native_transport_timeout` = 12 s in the NTR queue with "Query timed out before it
could start" (a small error). Stage 2's 1,024 burst finished well inside 12 s (≥ 176 completions/s on apt140,
`logs/X-S-d7936-1/samples.csv`), but a single 4,096 burst at that rate would not (≈ 2,100 in 12 s, paper check §3). So the
4,096 are sent as **four stage-2-sized bursts**: steps `16:8,32:8,48:8,64:455` (top every connection up to 16, 32, 48, 64
outstanding at 0, 8, 16, 24 s; total step time 479 s), cap 598 s — `slowread.py`'s own step syntax, unchanged code. Each
step is exactly S-A's burst (1,024); the queue clears between steps if the node completes ≥ 128 requests/s. **IC-2
(pre-freeze, not a reading) checked this assumption on pc89:** one stage-2-sized burst of 1,024 at this budget was
completed within ≈ 2 s (NTR active 128 / pending 99 / completed +798 at +0.9 s, active 5 / completed +1,040 at +1.9 s;
`run/IC-2/samples-head.txt`), i.e. ≥ ≈ 500/s. The control (512) is one burst, as M-S-A.

## 5. Arms, order, predictions

| Arm | Runs | `arm.sh` arguments | Prediction (reason) |
|---|---|---|---|
| **D-T** test | DT-1, DT-2, DT-3 (clean lifetimes, V1) | `<label> 16:8,32:8,48:8,64:455 598` | **NETTY-ENC 3/3 at ≈ 15–35 s after `LOAD_START`.** First error `io.netty.util.internal.OutOfDirectMemoryError: failed to allocate 16777216 byte(s) of direct memory (used: 16642998272, max: 16642998272)` in `Message.encode` ← `PreV5Handlers$LegacyDispatchHandler.toFlushItem` on a `Native-Transport-Requests` thread (stage 2's stack); then "Force heap space OutOfMemoryError" and `kill -9` (no dump). Time: R_out ≈ 1,024 / 2,048 / 3,072 after the 0 / 8 / 16 s steps (production ≥ 500/s, drain 36/s refilled by the closed loop); R* ≈ 2,800–3,700 (IC-2 showed NMT *Other* growing to ≈ 5.6 MiB per held response under churn, stage 2 ≈ 4.4) → OOM during the third or fourth step. NMT *Other* at the last 2 s reading ≥ 0.9 × D (≥ 14,300 MiB); histogram at failure `PoolChunk` ≈ 990–1,060, `ChannelOutboundBuffer$Entry` ≈ 5,400–7,900 (≈ 2 per held response, stage 2: 3,668 at 1,834). Heap old post-GC ≤ 1 GiB (stage 2 ≤ 313 MiB; heap is not the holder); `gcwin` max STW per 60 s ≤ 10 %; client errors 0 before the endpoint |
| **D-C** matched control (M-S-A scaled; one run, A11 brief) | DC-1 | `DC-1 8:240 280` | **NONE** through 240 s of load: R_out ≤ 512 → NMT *Other* ≈ base + 2.2–3.0 GiB (14–19 % of D; 512 × 4.4–5.8 MiB), flat after the first seconds; client ≈ 36 responses/s (≈ 8,600), 0 errors; STW ≤ 5 % |

Order: **DT-1, DC-1, DT-2, DT-3** (D-C after DT-1), run by `queue.sh`. A lifetime that fails before `LOAD START` is rerun
once (recorded). No arm beyond these four without a reason written in RESULTS.md; no retries to chase an OOM. Not re-run:
S-B, F-A/F-B, the interventions I-S/I-S-A (V4 is not re-checked at this budget), the 3-b auth variant.

## 6. Endpoint definitions and outcome classes (stage-2 endpoints; `c2peaks.py`)

First OOM line in `system.log` (lines with "JVM Arguments", `CompileCommand`, `-XX:OnOutOfMemoryError`,
`HeapDumpOnOutOfMemoryError` excluded; `stdout.log` only if `system.log` has none):

| Class | Rule | Meaning |
|---|---|---|
| `NETTY-ENC` | `io.netty.util.internal.OutOfDirectMemoryError` with `Message.encode` within the next 25 lines | **claimed endpoint** (stage 2 S-A) |
| `NETTY-OTHER` | `OutOfDirectMemoryError` elsewhere | same Netty counter: counts as the endpoint, reported separately |
| `COMPETING:NIO` | `java.lang.OutOfMemoryError: Direct buffer memory` (JDK `Bits` counter) | competing |
| `COMPETING:HEAP` | `Java heap space` / `GC overhead limit exceeded` first (the forced heap OOM always comes after the direct one) | competing |
| `COMPETING:VMLIMIT` | `Requested array size exceeds VM limit` | recorded, never counted (owner ruling 2026-12-10) |
| `COMPETING:OTHER-OOM` | any other `OutOfMemoryError` | competing |
| `COMPETING:KILL` | no OOM line, kernel OOM-kill of the JVM pid in `dmesg` | competing |
| `NONE` | no OOM line in the window | no endpoint; `service_loss` = `gcwin.py` "service_loss(all STW)=MET" (≥ 90 % STW over ≥ 60 s) |

Time of the endpoint = the header timestamp of the first OOM line, converted with the log clock offset calibrated per run
(whole hours: `listening_epoch` − the "Starting listening for CQL clients" line read as UTC; IC-1/IC-2: 0 h), minus
`LOAD_START` (epoch written by `arm.sh` just before `slowread.py` starts).

## 7. Verdict mapping (`verdict.py`, applied mechanically)

Per run: **INVALID** if the flags do not read 33,285,996,544 / 16,642,998,272 B, no load was sent, or no valid JMX samples;
else **OOM** (`NETTY-ENC`, `NETTY-OTHER`), **COMPETING:\<x\>**, or **NONE** (+ `service_loss`). Category: **yes** = 3 valid
D-T all OOM and D-C valid NONE without service loss; **no – survives** = 3 valid D-T all NONE, none with service loss, D-C
NONE; **no – service loss only** = the same with ≥ 1 service loss; **mixed / conditional** = anything else (1–2/3, a
competing endpoint, D-C reaching an endpoint, an INVALID run).

## 8. Analysis scripts at freeze

All in [`harness/`](harness/). `ka_test.py` builds synthetic run folders (log clock UTC−7, epochs in `args.txt`) and checks
`c2peaks.py`, `verdict.py` and `gcwin.py`: **KA PASS 35/35** locally and on pc89 (`run/ka-test-local.txt`,
`run/ka-test-node.txt`). Real pre-freeze instchecks at the default budget (not readings): **IC-1** = `arm.sh IC-1 1:20 25`
(64 outstanding, 20 s; 09:38–09:40 EST), **IC-2** = `arm.sh IC-2 16:30 35` (the unscaled stage-2 S-A load, 1,024
outstanding, 30 s; 09:41–09:43 EST).

| File | sha256 | Inputs | Expected / actual |
|---|---|---|---|
| `c2peaks.py` (new) | `1c5bf92a088f38816993730d2954a3377d6e255e77425fad38b687b7940bd770` | pass set A: Netty OOM in `Message.encode` at load + 30.0 s, log UTC−7, histogram in the log | class NETTY-ENC, oom_at_s 30.0, tz offset 7 h, used/max 16,642,998,272, PoolChunk 992 / Entry 7,400 from `system.log (HeapUtils)`, NMT base 500, 180 completions/s, forced heap OOM seen / **same** |
| | | A2: histogram only from the watcher | PoolChunk 990 from `hist-at-oom.txt` / **same** |
| | | fail set B (no OOM); C (gcwin MET) | NONE, service_loss False; service_loss True / **same** |
| | | malformed: garbled `samples.csv`/`client.csv`, no `nmt.csv`; empty folder | no crash; samples 0, load_sent False; class NONE, budget_ok False / **same** |
| | | E heap OOM first; F VM-limit line; G heap 2 GiB flags; H Netty OOM outside encode; I kernel kill | COMPETING:HEAP; COMPETING:VMLIMIT; budget_ok False; NETTY-OTHER; COMPETING:KILL / **same** |
| | | real IC-1 (default budget, 64 outstanding) | NONE, flags 33,285,996,544 / 16,642,998,272, tz 0 h, NMT base ≈ 700 MiB, 0 client errors / **NONE, budget_ok, tz 0.0, NMT base 722.4 MiB, peak 1,315.9, 704 responses, 0 errors, STW max60 1 %** |
| | | real IC-2 (default budget, 1,024 outstanding) | NONE, NTR active 128, 0 errors / **NONE, NTR active max 128, pending max 99, NMT base 657.9 → peak 6,276.6 MiB (+5,619 at ≈ 963 held, 5.8 MiB each), 1,027 responses, 0 errors, old post-GC ≤ 149 MiB, STW 1 %** |
| `verdict.py` (new) | `111880ea69671bdc9b496dfc7379bce1f05f6210943c45f395c4edab5c07d85b` | V1 3 OOM + DC NONE; V2 3 NONE; V3 NONE + service loss; V4 empty DT-2 + DC 2 GiB flags; V5 2/3; V6 DC OOM; V7 NETTY-OTHER; V8 heap + VM limit | yes; no – survives; no – service loss only; INVALID/INVALID mixed; 2/3 mixed; mixed; 3/3 yes; COMPETING:HEAP/COMPETING:VMLIMIT mixed / **all same** |
| `gcwin.py` (stage 2, unchanged) | `b333898318e2d3ed9db040956e78bfc28716d3c7dc77c0f60df1f57f5f3fdae7` | synthetic 95 % STW over 80 s; 3 %; no log; real IC-1/IC-2 `gc.log` | MET; not met; "no pauses"; not met / **same; IC-1 max60 1 %, IC-2 1 %** |
| `ka_test.py` (new) | `e48804a98b1bd1347962a344d2d3dd6f918b5b479c815760bec96cce76e825ce` | — | KA PASS 35/35 |

Run scripts (not analysis): `arm.sh` `cfa22810d848586a991be2385aae334052725e0eae04584c2e2763cf4f9a651b`, `queue.sh`
`949c3ae0a37dd540c6d8dbafa048238412de8c965dda655f42c04205cb005e1e`, `nmt.sh` `99c02607…21ee`, `watch.sh` `6d695b24…ab32`;
`slowread.py` `b9c3f21a…c8ce9`, `C2Load.java` `bd270737…ad32`, `C2Sampler.java` `fd5b09fe…f989`, `logback-load.xml`
`473814af…edf8` byte-identical to stage 2's `harness/` (copies in `harness/stage2-orig/`). Full list: `run/harness-sha256.txt`.

## 9. Resources and time

pc89 alone (lock). Victim ≤ 31 GiB pre-touched heap + 15.5 GiB direct + ≈ 1.5 GiB other ≈ 48 GiB of 125.8 GiB (IC-1: RssAnon
32.5 GiB idle); `C2Load` ≤ 8 GiB heap during data load only; client and samplers < 1 GiB; no cgroup scope (stage 2 had none);
preflight `MemAvailable` ≥ 60 GiB; kernel OOM-kills checked in `dmesg`. Disk: distribution copy 0.29 GB, data 0.24 GB per
lifetime (wiped), no dumps. Time ≈ 3 min per D-T lifetime, ≈ 7 min for D-C → ≈ 20 min of node time.
