# B27 at the shipped default budget (A11 batch B, W1) — design

*Written 2026-12-17 20:25–21:35 EST by a fresh worker that did not design or run B27's stage 2 or 3-b. **Victim `pc75`**
(`node3.jason92-326665`, 40 cores, 125 GiB, kernel 5.15.0-203, OpenJDK 11.0.33 full JDK, LAN `10.10.1.4`, 10 GbE
`enp4s0f0np0`, driver `sfc`); **client node `pc82`** (`node1`, `10.10.1.2`, same class). `pc72` was the assigned victim
and is out (§0). Lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 B27 (A11 default-heap batch B; victim pc72, clients pc75
pc82; …)` on all three (checked by the driver on the nodes in use before every lifetime, and by `clients.sh`). Run data
`/mydata/jingsong-oom/a11-B27/` on each node. Final place of this file: `experiments/OOM-exp/cassandra/default-heap/B27/`.*

## 0. Deviations before the freeze (dated)

| # | Time (EST) | What | Effect |
|---|---|---|---|
| E1 | 20:38, 20:46, 20:53 | **pc72 hard-reset three times** within ≈ 1 s of LAN ingress: twice at the start of instcheck IC-1 (1,500 connections, 1,000 of them from pc75/pc82; the journal stops, no kernel message, node back after ≈ 6 min), and once in a plain TCP test without Cassandra (`harness/netdiag.py`: pc75 + pc82 → pc72, 128 × 64 MB). The same TCP test into **pc75** (pc82 → pc75, 64 × 64 MB) ran at 1.17–1.18 GB/s with pc75 up (`run/NETDIAG-2-sink.txt`). After the third reset pc72 had not come back by 21:40. | pc72 cannot be a victim of a network client (a fault of that host, not of Cassandra). **Victim moved to pc75, clients on pc82** (the only other locked node). Same hardware class, kernel, JDK, build (jar sha256 equal), budget resolution (IC-2 flags). The crashed IC-1 folders are kept as `logs/IC-1-crashed*` (pc72) and not used. |
| E2 | 21:15 | One client node instead of two: 54,250 connections from pc82. At ≤ 500 connections per JVM that is 109 JVMs × ≈ 1.3–1.8 GB (IC-1: 1.34–1.78 GB RssAnon per 500-connection JVM) ≈ 140–190 GB > pc82's 125 GiB. **Client JVMs carry ≤ 2,000 connections each** (`--per-jvm 2000`; IC-2: 3.4 GB per 2,000-connection JVM incl. its unsent window); the JVM command, flags, `NativeFlood` and its per-connection behaviour are unchanged. D-T = 28 JVMs (27 × 2,000 + 250), D-C = 8 JVMs (7 × 2,000 + 1,500). | Client packaging only; the server sees the same connections, window and requests. |
| E3 | 21:15 | **pc82's ephemeral port range** `32768 60999` → `1024 65535` (64,512 ports) with `sudo sysctl` before the first run, restored after the last (`harness/ports.sh`, `run/ports.txt`): 54,250 connections from one source address to one destination, TIME-WAIT within stage 2's 2,232-port headroom. Nothing changed on the victim. | Environment only. |
| E4 | 21:20 | Harness fixes found by the instchecks: the OOM watcher matched the JVM's `CompileCommand: … forceHeapSpaceOomMaybe(Ljava/lang/OutOfMemoryError;)V` line (now excluded, as C2's rule; KA case added); `clients.sh` starts from an empty folder (IC-1 on pc75 picked up a stale start line from pc82's crashed IC-1); the lock check covers the nodes in use. IC-1 on pc75 was aborted for these reasons (`logs/IC-1-aborted`); **IC-2** is the valid instcheck. | none on the mechanism |

Case file: [`../../cases/native_transport_receive_queue_capacity--v5-per-connection-allowance-outside-reserves/native_transport_receive_queue_capacity--v5-per-connection-allowance-outside-reserves.md`](../../cases/native_transport_receive_queue_capacity--v5-per-connection-allowance-outside-reserves/native_transport_receive_queue_capacity--v5-per-connection-allowance-outside-reserves.md)
(below "case file"; stage-2 harness and logs in that folder), stage 3-b [`../../stage3b-client-trigger/B27.md`](../../stage3b-client-trigger/B27.md),
paper check `paper/a11-columns/step0/paper-check/B27.md` (below "paper check"), method [`../README.md`](../README.md); shape
follows [`../C2/DESIGN.FROZEN.md`](../C2/DESIGN.FROZEN.md) and [`../R22/DESIGN.FROZEN.md`](../R22/DESIGN.FROZEN.md).

## 1. Question

Does B27's verified test arm **T** (`verified-OOM · deployment`, convergence by multiplicity, unprotected configuration:
*N* protocol-v5 connections each keeping *W* = 7 slow `ALLOW FILTERING` reads with a 125,000-byte bound value in flight;
each connection stays inside its own 1 MiB `native_transport_receive_queue_capacity`, no reserve is charged, the connection
count is unlimited → `java.lang.OutOfMemoryError: Java heap space`) reach its endpoint at Cassandra 5.0.9's **real shipped
default budget** on a 125 GiB node: heap **31,744 MiB**, direct **15,872 MiB**, as `conf/cassandra-env.sh` resolves them
under the shipped G1 (`jvm11-server.options:63`)?

**What exists.** Stage 2 (pc91, 2026-11-24, case file §3.2): heap OOM 3/3 at 2 GiB / 3,500 connections (46–94 s), 4 GiB /
7,000 (35–97 s), 8 GiB / 14,000 (64–86 s); control 1,000 connections at 2 GiB 0/3. **No run at 31,744 MiB** (case file
§2.3 "recorded, not used"; paper check §1). The README "reading so far" for B27 is none (not in A17's list).

## 2. What is identical to the stage-2 verified test arm (T2/T4/T8) and its matched control (C2)

| Item | Stage 2 (pc91) | Here (victim pc75; client node pc82) |
|---|---|---|
| Build | Cassandra 5.0.9, `cp -a /mydata/s4/cassandra-base`, never rebuilt | same: `a11-B27/cassandra` = `cp -a /mydata/s4/cassandra-base` on each node; jar sha256 `570b5249…0176e` = base on all three nodes; base never touched |
| Harness classes | `Jmx.java`, `NativeFlood.java` (stage-2 version with the refused/`--window 0` changes and `--connect-threads`) compiled with JDK 11 `javac` | **byte-identical** sources (`harness/stage2-orig/`), compiled the same way (on pc72, before E1), the class files copied to pc75 and pc82 |
| Topology | single node RF 1; clients on the victim (one source IP 127.0.0.1) | single node RF 1; **clients on pc82** over the 10 GbE LAN (§0 E1–E3, §4.3: ports and client RAM); the warm-up client on the victim as stage 2 |
| Config | shipped `conf/`; yaml diff = cluster name, addresses, seeds, directories, `auto_snapshot: false` (`make-node-yaml.sh`, fails on any §2.3 key) | same script with one change: `rpc_address` = `10.10.1.4` (the victim's LAN address, so remote clients can connect; `listen_address`, seeds stay `127.0.0.1`). `cassandra-env.sh`, `jvm-server.options`, `jvm11-server.options` identical to the base (`V-env.diff`, per run) |
| Capacity settings (V6) | all at default, read back from `system.log` (case file §3.1): queue capacity 1 MiB, in-flight reserves null (heap/10, heap/40), connection limits −1/−1, `native_transport_max_threads` 128, `native_transport_timeout` 12 s, item-age threshold off, idle timeout 0, rate limiting off, `read_request_timeout` 5000 ms, `concurrent_reads` 32, `allow_filtering_enabled` true | identical; read back per run (`V-nodeconf.txt`, `summary.txt` "resolved" lines). At this heap the reserves resolve to G = 3,328,599,654 B and E = 832,149,913 B |
| Data | `ks.t (pk int, ck int, v blob, PRIMARY KEY (pk, ck))`, 200,000 rows `(0, i, 16 random bytes)` by `cqlsh COPY`, flush, drain → `data.pristine-200000` (5.7 MB), restored before every run | identical procedure (`b27d-run.py dataset`, at the default budget; 200,000 rows in 3.8 s, `count(*)` = 200,000, 5.7 MB) |
| Request | `SELECT pk FROM ks.t WHERE pk = 0 AND v = ? ALLOW FILTERING`, CL ONE, v5, 125,000-byte zero value (never matches), *W* = 7 per connection, re-send on response, overload re-send after 100 ms | identical (`NativeFlood` unchanged) |
| Client JVMs | ≤ 500 connections each (**here ≤ 2,000**, §0 E2), `-Xmx1g -XX:MaxDirectMemorySize=2g -Xss512k -Dio.netty.eventLoopThreads=1` + `jvm11-clients.options`, `ulimit -n 100000`, `--connect-threads 64`, started together, *t* = 0 at the first `start ms=` | identical command (`clients.sh`), all JVMs started within ≈ 1 s; *t* = 0 = the first `start ms=` (clocks NTP-synchronised, `timedatectl` yes on all three nodes) |
| Per-run steps | b27-run.py steps 1–10: clean data, yaml check, start in a `systemd-run --user --scope` (MemoryMax, swap 0, `ulimit -n 100000`), UN + binary, JVM readback, warm-up (1 connection, 10 s) + 20 s idle, idle histogram, JMX poll every 2 s (heap, direct, networking pool, `RequestsSize`, `PausedConnections`, `RequestDiscarded`, `TimedOutBeforeProcessing`, NTR pending/active, ReadStage pending, `connectedNativeClients`), scope/`ss` poll every 2 s, load, `GC.class_histogram` at *t* = 20 s then every 30 s (*H* ≥ 4 GiB rule), endpoint watch, stop, summary | identical (`b27d-run.py`, a copy of `b27-run.py` with the changes listed in its header and in §3–§5); additions, instrument only: `jcmd VM.flags -all` (`V-flags.txt`), measure-lib `jvm.py snapshot` of the idle node, NIC/loopback rx bytes in the 2-s poll, an OOM watcher on `stdout.txt` (0.5 s), per-host client samplers (5 s: client RSS, threads, `MemAvailable`, established, TIME-WAIT) |
| Endpoint evidence | `stdout.txt` "java.lang.OutOfMemoryError: Java heap space", "Dumping heap to", shipped `kill -9`; holder from the hprof (`hprof-histo.py`: `byte[125000]` share, `QueryMessage`/`RequestProcessor` counts) | identical: the shipped `-XX:+HeapDumpOnOutOfMemoryError` is kept (the design needs the dump: live histograms stall in GC thrash, case file D6), analysed on the node by the unchanged `hprof-histo.py`, then deleted (output kept) |
| Containment | scope MemoryMax = H + D + 6 GiB (+ re-run headroom; T8 30 GiB) | MemoryMax **80 GiB** (H + D + 33 GiB: the 31 GiB dump's page cache, D5's lesson). Victim alone on pc75 |

**Not changed:** heap, direct, new-gen, GC, every capacity setting, statement, value, window, re-send, client code, client
JVM sizing, warm-up, histogram schedule, endpoint definition.

**Tools.** pc75 has a full JDK 11 (`/usr/bin/jcmd` → `java-11-openjdk-amd64`), so `jcmd` and measure-lib `jvm.py` attach
directly (no JDK 8 fallback). `jvm.py version` is recorded in `run/jvmpy-version.json`.

## 3. The one change: the budget

`b27d-run.py` removes `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE`, `JVM_EXTRA_OPTS` from the launch environment
(`V-launch-env.txt`) and passes no `-Xmx`/`-Xmn`/`-XX:MaxDirectMemorySize`. `cassandra-env.sh` then resolves G1 →
`heap_limit` 31,744; RAM 125 GiB → half > 31,744 → **heap 31,744 MiB, direct 15,872 MiB**. **Confirmed before the freeze**
in the data-set lifetime and IC-2 on pc75 (`run/IC-2/V-flags.txt`): command line `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M`
written by `cassandra-env.sh`; `VM.flags` `MaxHeapSize = 33285996544`, `MaxDirectMemorySize = 16642998272`, `UseG1GC = true`,
`AlwaysPreTouch = true`, `HeapDumpOnOutOfMemoryError = true`, `G1HeapRegionSize = 16777216`, `ParallelGCThreads = 40`.
The driver aborts a lifetime whose flags differ; `b27class.py` marks it INVALID.

## 4. Scaling of the load (fixed before the first run)

### 4.1 Threshold (from the source and the stage-2 readings)

Held heap U ≈ baseline + R · M_obj, R = decoded requests resident (each a `QueryMessage` + `QueryOptions` + `Envelope` +
`RequestProcessor` + its `byte[125000]` copy, `CBUtil.java:443-450`), released only after the response is flushed
(`CQLMessageHandler.java:500-510`); per connection ≤ 8 × 125,074 B ≤ Q = 1 MiB, so no reserve is charged
(`AbstractMessageHandler.java:418-423`). At every stage-2 OOM the dump held `byte[125000]` = 94.0 / 95.6–95.9 / 96.2–96.3 % of
the shallow heap at 2 / 4 / 8 GiB (case file §3.2). The threshold at this heap is therefore
**R\* ≈ 0.963 × 33,285,996,544 / 125,016 ≈ 256,000 resident requests** (32.05 GB of values; the paper check's 32.05 GB, agreed).

### 4.2 Rule (stage 2's own scaling, unchanged)

Stage 2 scaled the test arm as **N = 1,750 connections per GiB of heap** (3,500 / 7,000 / 14,000 at 2 / 4 / 8 GiB, case file
§2.5 arms table), so the offered window N · W · M was the same multiple of the heap at every budget:
3,500 × 7 × 125,074 / 2³¹ = **1.427** (T4 1.427, T8 1.427). The control was **500 connections per GiB** (C2: 1,000 at 2 GiB):
window 0.408 × heap. The same rule at H = 31,744 MiB = 31 GiB:

| Quantity | Stage 2 T2 / C2 (2 GiB) | Rule | Here (31 GiB) |
|---|---|---|---|
| D-T connections | 3,500 | 1,750 × H_GiB | **54,250** (28 client JVMs: 27 × 2,000 + 250) |
| D-T offered window | 24,500 req = 3.064 GB = 1.427 × heap | N · 7 · 125,074 B | 379,750 req = **47.50 GB = 1.427 × heap** = 1.48 × R\* |
| D-C connections | 1,000 | 500 × H_GiB | **15,500** (8 client JVMs: 7 × 2,000 + 1,500) |
| D-C offered window | 7,000 req = 0.876 GB = 0.408 × heap | same | 108,500 req = **13.57 GB = 0.408 × heap** = 0.42 × R\* |
| Load phase (cap) | 240 s at 2, 4 and 8 GiB alike | not heap-scaled in stage 2 (time to OOM did not grow with the heap: 46–94, 35–97, 64–86 s); I keep its form "≥ 1.3 × the predicted time" and raise it to cover a 54,250-connection connect phase and full GCs of a 31 GiB heap | **600 s** of client load (`--seconds 600`, the paper check's figure), same for D-C; clients then drain ≤ 120 s as in stage 2 |
| *W*, *M*, *R* rows, statement, histogram period (30 s at H ≥ 4 GiB) | 7, 125,074 B, 200,000, … | not heap-derived | unchanged |

### 4.3 Placement (environment, not load)

- **Ports.** One source address has 28,232 ephemeral ports to one destination (`32768 60999`); stage 2's rule is
  TIME-WAIT + planned N ≤ range − 2,232. All 54,250 connections come from pc82 (E1, E2), so on pc82 only
  `net.ipv4.ip_local_port_range` is widened to `1024 65535` (64,512 ports; the driver's check becomes TW + N ≤ 62,280) with
  `sudo sysctl`, before/after in `run/ports.txt`, restored to `32768 60999` after the last run (E3). Nothing changes on the
  victim.
- **Client RAM.** IC-1 (pc72/pc75, crashed/aborted) measured RssAnon 1.34–1.78 GB per 500-connection JVM; IC-2 3.37 GB per
  2,000-connection JVM (`run/IC-2/clients-node1/client-node.csv`: 6.74 GB for 2 JVMs). Model ≈ 1.3 GB + ≈ 1 MB per
  connection (its unsent window): D-T 28 JVMs ≈ 90–95 GB of pc82's ≈ 123 GiB available; D-C 8 JVMs ≈ 27 GB. The victim
  keeps its 125 GiB to itself. A client JVM killed for memory on pc82 is a client failure, recorded (connected/started
  counts), not a victim endpoint.
- **Limits.** pc82: `nofile` hard 1,048,576 (each JVM `ulimit -n 100000` for ≤ 2,000 connections), user-slice `pids.max`
  339,954 vs ≈ 100,000 client threads for D-T (IC-2: 3,564 threads per 2,000-connection JVM), `threads-max` 1,030,165, no
  conntrack, `somaxconn` 4,096. Victim: `ulimit -n 100000` (stage 2) for 54,250 connections, `somaxconn` 4,096.

### 4.4 Where I disagree with the paper check: the 12 s queue age × ingress bandwidth

The paper check (likelihood 4) extrapolates stage 2's loopback runs. One bound it does not consider changes with the
topology: a decoded request that waited longer than `native_transport_timeout` (12 s) in the NTR queue is answered
"timed out before it could start" when dequeued (`Dispatcher.java:357-368`), and its bytes are released; the client re-sends
it 100 ms later (`OverloadedException`, `NativeFlood` retry). Stage 2's control shows this cycle exactly: C2-r1 answered
44,785 such timeouts + 88,578 read timeouts + 7,561 ok in 240 s ≈ 587 responses/s for ≈ 7,000 resident requests, i.e. a
residence time of ≈ 12 s (case file §3.2). So the resident count is bounded by **R ≤ min(N · W, ingress rate × ≈ 12–17 s)**
(12 s queue age, + up to the 5 s read timeout for those being executed). On loopback (stage 2) ingress was never the limit.
Here every byte crosses the victim's single 10 GbE link: ≤ 1.17 GB/s ≈ 9,400 requests/s → **R ≲ 113,000–160,000 =
0.44–0.63 × R\***, below the threshold, while the offered window (379,750) is 1.48 × R\*. Two things can still carry R over
R\*: the request age is counted from decode (`Message.java:206`, `createdAtNanos`), not from the client's send, so bytes
that wait in kernel socket buffers during a long GC pause are decoded afterwards as *fresh* requests; and GC pauses also stop
the drain. Whether that happens is not predictable from the source.

**IC-2 contradicts the bound above in part** (pre-freeze instcheck on pc75, 4,000 connections from pc82, 60 s; not a
reading; `run/IC-2/`). The whole window reached the queue within seconds (`ntr_pending` 27,872 = 4,000 × 7 − 128 from
*t* ≈ 10 s, `jmx-poll.csv`), as §4.4 allows; but the live heap held **more than the window**: `QueryMessage` 28,000 at
*t* = 20 s and **72,933 at *t* = 40 s (18.2 per connection, 2.6 × the window)**, live total 23.2 GB (0.70 × heap), `[B`
19.3 GB (`histo-1.txt`, `histo-2.txt`), while 72,541 requests had been answered "timed out before it could start" and
55,676 read timeouts returned (client totals, `run.json`). So decoded requests stay reachable after their response (read
commands still running or queued after the client's 5 s timeout, tasks of the 12-s answers), and the resident count is
bounded by the *re-send rate × retention time*, not by the window or the 12 s age alone. Outcome `NONE` in 60 s, heap
used max 28.7 GB, max60_all 0.044 (`class.json`). The holders are what the dump will show (stage 2's P5:
`byte[125000]` ≥ 90 % of the shallow heap).

### 4.5 Predictions (fixed before the first run, after IC-2)

| Arm | Prediction (reason) |
|---|---|
| **D-T** (54,250 conns, 600 s) | **`HEAP-OOM` more likely than not**, within ≈ 1–5 min of *t* = 0 (after the connect phase): the queue (≤ ingress × 12 s ≈ 14 GB, §4.4) plus the post-response retention seen in IC-2 (≈ 10–11 GB at 4,000 connections, growing with the re-send rate) exceeds the 31 GiB heap; dump `byte[125000]` ≥ 90 % of the shallow heap; *K* ≤ *M*, no "breached limit" line, `ovl_bytes` = 0, `refused` = 0. **Alternatives:** GC service loss (≥ 90 % STW over 60 s, no OOM line), or `NONE` with live heap plateauing at ≈ 25–30 GB. |
| **D-C** (15,500 conns, 600 s) | **`NONE`, close to the heap** (live 20–29 GB: window 13.6 GB resident + post-response retention as IC-2), max60_excl < 90 %. **Real chance (≈ 40 %) of `HEAP-OOM` or service loss**, which would make the category *mixed / conditional* by §7: at this budget, with remote clients, the stage-2 control ratio (500 connections/GiB) may not be a sub-threshold load, because IC-2 already held 0.70 × heap live at 129 connections/GiB. |

Order: **DT-1, DC-1, DT-2, DT-3**, by `queue.sh` (one detached driver on pc75). A lifetime that fails before load start
(start-up, flags, connect < 0.95 × N) is rerun once (recorded). No arm beyond these four without a reason written in
RESULTS.md; no retries to chase an OOM. Not re-run: the intervention I2, the support arms X2/I2b, the auth variant.

## 5. Instruments

As stage 2 (§2 table) plus: VM.flags; `jvm.py snapshot` (idle, after the warm-up); the victim's NIC and loopback rx byte
counters every 2 s (ingress); per-client-host sampler every 5 s (client RssAnon sum, threads, `MemAvailable`, established
connections to :9042, TIME-WAIT, load); OOM watcher (first `OutOfMemoryError` line of `stdout.txt`, 0.5 s; the endpoint time);
`dmesg` OOM-kill lines. The histograms (each a full GC: instrument overhead, as stage 2) are tagged "Heap Inspection
Initiated GC" in the GC log and excluded from the service-loss rule (both figures reported).

## 6. Endpoint definitions and outcome classes (`b27class.py`)

First `OutOfMemoryError` line in `stdout.txt` (else `system.log`; launch-option echo lines excluded):

| Class | Rule | Meaning |
|---|---|---|
| `HEAP-OOM` | `java.lang.OutOfMemoryError: Java heap space` | **claimed endpoint** (stage 2's) |
| `VMLIMIT` | `Requested array size exceeds VM limit` | recorded, never counted (owner ruling 2026-12-10) |
| `DIRECT-OOM` | `Direct buffer memory` / Netty `OutOfDirectMemoryError` | competing (D4, not the claim) |
| `OTHER-OOM` | any other `OutOfMemoryError` | competing |
| `KILL` | no OOM line; scope `oom_kill` > 0 or `dmesg` kills the victim | competing |
| `DIED` | no OOM line, node gone otherwise | competing |
| `NONE` | node alive at the end of the load | no endpoint; **GC service loss** = ≥ 90 % stop-the-world in some 60-s window of [*t* = 0, end of load] from the GC log's `Pause … ms` intervals, histogram pauses excluded (`max60_excl`); `max60_all` and stage 2's "last 60 s" reported beside it |

Endpoint time = OOM-watcher epoch − *t* = 0 (resolution 0.5 s). A run is **INVALID** if the budget flags differ, `run.json` is
missing, connected < 0.95 × N (client start lines), scope `oom_kill` > 0, or scope `memory.events max` > 0 at a sample before
the first OOM line (after it the dump's page cache may touch the scope; that does not affect the endpoint).

## 7. Verdict mapping (`verdict.py`, applied mechanically)

**yes** = 3 valid D-T `HEAP-OOM` and D-C valid `NONE` without service loss; **no – survives** = 3 valid D-T `NONE`, none
with service loss, D-C valid `NONE`; **no – service loss only** = 3 valid D-T `NONE`, ≥ 1 with service loss, D-C valid
`NONE` without; **mixed / conditional** = anything else (1–2/3, a competing endpoint, D-C reaching an endpoint or service
loss, an INVALID run). If the D-T result is ingress-bound (§4.4), the category is still the mechanical one; RESULTS.md states
the condition (10 GbE, remote clients) beside it.

## 8. Analysis scripts at freeze

Run on pc75 2026-12-17 21:31 EST (Python 3, the node's), measure-lib `jvm.py` version in `run/jvmpy-version.json`; all
harness hashes in `run/harness-sha256.txt` (identical on pc75 and pc82, checked).

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `harness/b27class.py` | `86406a46136bf9410ec199bdd43ab8f2af9e67890f11b987a0eb49366f5a4791` | one run folder (`stdout.txt`, `system.log`, `gc.log*`, `V-flags.txt`, `run.json`, `cg-poll.csv`, `hprof-histo.txt`) | KA A–K, C2, E2, H2, GB: 15 synthetic folders (heap OOM, none, service loss, instrument pauses excluded, VM limit, direct, OOM in system.log only, 2 GiB flags, connected < 0.95 N, garbled `run.json`, empty folder, scope kill, `max` before OOM, died, garbled `gc.log`); real IC-2 → `NONE`, budget_ok, connected 4,000/4,000, max60_all 0.044, max60_excl 0.039, longest pause 285.5 ms, no full GC outside the histograms, invalid [] (expected: `NONE`, no service loss, valid) | 15/15 as expected; IC-2 as expected (`run/ka-test-pc75.txt`, `run/IC-2/class.json`) |
| `harness/verdict.py` | `47534ac0b1869df85e025bfe0d070d2c69d8ba7cca6e5763cbdbfc9541965dfe` | `DT-1=… DT-2=… DT-3=… DC-1=…` class.json files | V1–V9: yes; no – survives; no – service loss only; 2/3 → mixed; D-C OOM → mixed; VM limit not counted → mixed; INVALID → mixed; D-C service loss → mixed; missing file → mixed. IC-2 ×4 → no – survives | 9/9; IC-2 ×4 → no – survives |
| `harness/ka_test.py` | `a00a0d1e5835197d96f84025c4b734dbd75fa497587d19dadfc6db1c66d2efbc` | builds the synthetic folders, runs the two scripts | `KA PASS 24/24` | 24/24 on pc75 (`run/ka-test-pc75.txt`) and locally |
| `harness/hprof-histo.py` | `e1674243952f6be34c322244b3ce90da29a5b86d3d45e076c2e48cf5e20bdfaf` | the shipped OOM dump | stage 2's script, byte-identical to `stage2-orig/` (validated there on 2/4/8 GiB dumps); not re-run before the freeze (IC-2 made no dump) | — |
| `harness/b27d-run.py` | `fb3b4db393a1d3774b2e0325e75a33bbcb73ff6aa243b8e059d97302ccc42bf9` | CLI (`run <id> <arm> --place …`) | IC-2 lifetime complete on pc75: budget check, yaml/env diffs, scope, warm-up, histograms at 20/40 s, clients, stop, `run.json`, class | as expected (`run/IC-2.driver.txt`) |

Run scripts at freeze (sha256): `clients.sh` `57d784ae5128b38b…`; `kill-clients.sh` `f4e2ae53e0fadfb6…`; `make-node-yaml.sh` `0d426ceb20bc3f92…`; `queue.sh` `b27777985a6d9fe9…`; `ports.sh` `b55390bb186419bc…`; `NativeFlood.java` `5db37107ea135984…`; `Jmx.java` `6d482a067a4df78a…`; `flood-logback.xml` `2505fa72d313135c…`.

Any later change to a band, a script or the verdict mapping is an owner call, listed in `filing.json` `owner_calls`.
