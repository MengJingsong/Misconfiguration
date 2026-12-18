# B10 at the shipped default heap (A11 batch B, W1), rerun B10-r2 — design

*Written 2026-12-17 22:50–23:30 EST by a fresh worker (did not design, run or analyse B10's stage 2, its stage 3-b or the
first default-heap attempt). Victim node `pc89` (`node2.jason92-330682`, 10.10.1.3, 2 × Xeon E5-2667 v2, 32 logical
CPUs, 125.8 GiB = MemTotal 131,943,304 kB, 8 GiB swap, `/mydata` 703 GiB free); client node `pc85` (`node1.jason92-330682`,
10.10.1.2, 32 CPUs, 125.8 GiB, 8 GiB swap, JDK 11.0.33.1 JRE, nothing else running). Both are in the session host's
CloudLab experiment (`node0`, 10.10.1.1) on one 10 GbE LAN. Lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 B10-r2
(A11 default-heap batch B, B10 rerun; victim pc89, client pc85; 2026-12-17T22:48:11-05:00)` on both (checked 22:49).
Run data `/mydata/jingsong-oom/a11-B10-r2/` on both nodes. Final place of this file:
`experiments/OOM-exp/cassandra/default-heap/B10/`.*

Case file: [`../../cases/native_transport_receive_queue_capacity--refused-v5-request-uncharged-drift/native_transport_receive_queue_capacity--refused-v5-request-uncharged-drift.md`](../../cases/native_transport_receive_queue_capacity--refused-v5-request-uncharged-drift/native_transport_receive_queue_capacity--refused-v5-request-uncharged-drift.md)
(below `case`), stage 3-b [`../../stage3b-client-trigger/B10.md`](../../stage3b-client-trigger/B10.md), README
[`../README.md`](../README.md). Inputs (not designs): the A11 batch-B paper check of 2026-12-17 (coordinator's
`paper-check/B10.md`, below `pc`) and the **first attempt** of the same day (coordinator's `a11-runs/B10/`, below `A1`:
its `DESIGN.FROZEN.md` sha256 `58005a7c…6f7`, `RESULTS.md`, `harness/`, `run/`), which stays on file as *confounded*.
Shape follows [`../R22/DESIGN.md`](../R22/DESIGN.md) and [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md).

## 0. Why a rerun, and the one difference from the first attempt

A1 ran its 31 (D-T) or 13 (D-C) client JVMs on the victim host over loopback, because its locked client node `pc91` had no
LAN path to `pc89`. The client JVMs took 87–89 GiB beside the 37 GB victim on a 125.8 GiB host; the host stalled for
572 / 128 / 199 s in its three D-T runs (`A1/RESULTS.md` "What happened" 2), and its shipped GC log rotated out most of
each run (finding 3). Its D-T reading (0/3 OOM) is therefore confounded.

**The one change from A1: the client JVMs run on `pc85` and reach `pc89` over the 10 GbE LAN** (`--host 10.10.1.3`,
`rpc_address: 10.10.1.3`). Everything else of A1's design is kept where it was right; the other differences are
instruments and harness plumbing that follow from it or from A1's lessons (§3, list of differences in §3.3).

**LAN path verified before this design** (`run/lan-check/`, 22:53 EST): `ping` pc85 → 10.10.1.3 0 % loss, rtt 0.10–0.14 ms;
one-way TCP from pc85 to pc89 with 1 and 8 streams for 15 s: **1.177 GB/s** both (17.65 GB received; line rate of the
10 GbE NIC, `speed` 10000 on both). `ip route get 10.10.1.2` on pc89 → `enp4s0f0np0`.

## 1. Question

Does B10's **verified test arm** (refused v5 one-frame requests decoded and queued uncharged; heap OOM 3/3 at 2, 4 and
8 GiB) reach its endpoint, `java.lang.OutOfMemoryError: Java heap space`, when the budget is Cassandra's real shipped
default on a 125 GiB node — `MAX_HEAP_SIZE` unset, so `conf/cassandra-env.sh` resolves G1's min(½ RAM, 31,744 MiB) heap
and half of it as `MaxDirectMemorySize` — and the load is scaled to that budget by the rule stage 2 itself used, with the
client on a separate node?

**Reading so far, traced.** The A11 draft had "not run at default". The case records the shipped value only ("heap
min(½ RAM, 31,744 MiB) = 31,744 MiB, direct 15,872 MiB; recorded, not used", `case:155-157`). Every stage-2 reading is from
the **test condition T** at 2 / 4 / 8 GiB heap with 2 GiB direct (`case:440-453`; T2 the verified arm, T4/T8 the upward
search with the same per-connection window), the control C2 (`case:468-475`) and the intervention I2 (`case:480-486`). No
diagnostic arm feeds the reading. A1's 0/3 (D-T) and 0/1 (D-C) at 31,744 MiB are from arms D-T/D-C of the same design
with clients on the victim host (confounded, §0). Not re-run here: I2 (V4 is not re-checked at this budget), the stage-2
calibration search, the 3-b auth/pre-auth variants.

## 2. What is identical to stage 2's T / C2 (and to A1)

| Item | Stage 2 (`pc72`) | Here (D-T, D-C; victim `pc89`, clients `pc85`) |
|---|---|---|
| Build | `cp -a /mydata/s4/cassandra-base` (5.0.9, no patch, no Byteman) | `pc89:/mydata/s4/cassandra-base` `bin conf lib build pylib tools` copied to `a11-B10-r2/cassandra` (jar sha256 `c9caf71d…659b234` = base, = A1); never `ant`. Shipped `cassandra.yaml` md5 `714ee9bf…`, `jvm11-server.options` `fbad82a8…`, `cassandra-env.sh` `8be0588e…`, `jvm11-clients.options` `139aa386…` (= A1) |
| JVM / GC | OpenJDK 11.0.33, shipped `jvm11-server.options` (G1, `G1NewSizePercent=50`, `MaxGCPauseMillis=300`, `AlwaysPreTouch`, `HeapDumpOnOutOfMemoryError`), `cassandra-env.sh` GC log, `OnOutOfMemoryError=kill -9 %p` | OpenJDK 11.0.33.1 (JRE), same files; GC threads as `cassandra-env.sh` resolves from 32 CPUs (read back) |
| Constraints (V6) | every `case` §2.3 key absent from the yaml; resolved from `system.log` | identical check (`make-node-yaml.sh` §2.3 list unchanged); heap-derived defaults move with the heap: per-IP reserve heap/40 = **832,149,913 B**, global heap/10 = **3,328,599,654 B** (`DatabaseDescriptor.java:649-657`), key cache min(5 %, 100 MiB) = 100 MiB; fixed ones unchanged: receive queue 1 MiB (`Config.java:302`), `throw_on_overload` false (`:1393`), 128 NTR threads (`:283`), `native_transport_timeout` 12 s (`:1399`), age threshold `Double.MAX_VALUE` (`:1394`), connections −1 (`:289-290`), `concurrent_reads` 32 (`:179`), `read_request_timeout` 5 s, `allow_filtering_enabled` true (A1 §2 checked these against the source; values re-read from `system.log` every run) |
| yaml diff | cluster `oom-b10`, loopback listen/rpc, seeds, directories under the run folder, `auto_snapshot: false` | identical except **`rpc_address: 10.10.1.3`** (the client is on pc85; `listen_address` and seeds stay 127.0.0.1) |
| Data | `ks.t (pk int, ck int, v blob, PK (pk, ck))`, *R* = 200,000 rows of 16 random bytes in `pk = 0`, `cqlsh COPY`, flushed, drained; `data.pristine-200000` restored before every run | identical, rebuilt on pc89 (`b10d-run.py dataset 200000`, `run/dataset.coord.out`); stage 2's calibration rule re-checked on pc89 as IC-1 (§7); *R* changes only if that rule says so |
| Statement, client | `NativeFlood`: v5 `SimpleClient`, `SELECT pk FROM ks.t WHERE pk = 0 AND v = ? ALLOW FILTERING` at ONE, value 125,000 B (*M* = 125,074 B), *W* = 1,024 slots per connection, re-send at once on a response, after 100 ms on `OverloadedException`; 10 connections per client JVM, `java -Xmx4g -XX:MaxDirectMemorySize=8g -Dio.netty.eventLoopThreads=2` + `jvm11-clients.options`; one client IP | `NativeFlood.java`, `Jmx.java`, `flood-logback.xml`, `hprof-histo.py` byte-identical to the case folder's (`harness/stage2-orig.sha256`, checked against the repo); same JVM command with **`--host 10.10.1.3`**, run on pc85 (JDK 11.0.33.1); one client IP (10.10.1.2) |
| Per-run steps | `b10-run.py` steps 1–10: clean start (data restored, conf regenerated), wait UN + binary, read back, warm-up *N* = 1 × *W* = 8 for 10 s, 20 s idle, idle histogram + meters, pollers, load, histograms, endpoint watch, end, stop, summary | same steps (`b10d-run.py` + `node.py` + `clients.py`, A1's harness with §3.3's changes) |
| Instruments | JMX poll 2 s (heap used, direct `MemoryUsed`/`Count`, networking pool, `Client.RequestsSize`, `PausedConnections`, `RequestDiscarded`, `TimedOutBeforeProcessing`, NTR pending/active, ReadStage pending); scope `memory.current`/`memory.events` 2 s; `jcmd GC.class_histogram` at *t* = 20 s then every 30 s (H ≥ 4 GiB); GC log; client per-second counters; the OOM dump + `hprof-histo.py` | same beans and cadence (JDK 8 `jcmd`, §3); additions in §5 |
| Endpoint | heap OOM (`java.lang.OutOfMemoryError: Java heap space` in `stdout.txt`, dump, shipped `kill -9`); service loss ≥ 90 % STW over ≥ 60 s (`case:354`) | identical; mapping frozen in `verdict.py` (§6) |

## 3. The one change from stage 2 (budget), the load scaled to it, and what follows

- **Budget (the change from stage 2).** `node.py start` removes `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE`,
  `JVM_EXTRA_OPTS`, `JVM_OPTS` from the environment and passes no `-Xmx`/`-Xmn`/`-XX:MaxDirectMemorySize`;
  `cassandra-env.sh` resolves heap min(½ × 128,850 MiB, 31,744 MiB) = **31,744 MiB** and direct **15,872 MiB** on pc89.
  `node.py ready` reads `VM.flags` (JDK 8 `jcmd`) and `verdict.py` marks a run INVALID whose `MaxHeapSize` ≠
  33,285,996,544 or `MaxDirectMemorySize` ≠ 16,642,998,272 or without `+UseG1GC`.
- **Load scaled to the budget** (§3.1, A1's rule unchanged; A1 hashed it before any of its runs).
- **Clients on pc85 over the LAN (the change from A1, environment).** Stage 2 ran the clients on the victim host over
  loopback; A1 had to do the same and the host ran out of memory (§0). Here the 31 / 13 client JVMs run on pc85 and
  connect to 10.10.1.3:9042; one client IP (10.10.1.2) as in stage 2 (the per-IP reserve stays the binding counter). Cost,
  stated before the runs: the client's offered bytes now pass a **1.177 GB/s** link (§0), which A1's loopback did not have
  (A1's clients sent 1.27–1.77 GB/s on average: `A1/run/<id>/client/*.summary`, `sent` × *M* / 1,200 s). §4 predicts what
  that does.
- **Memory.** pc89: victim scope ≤ 37.4 GB in A1 (heap 31 GiB pre-touched + direct ≤ 195 MB + metaspace/threads), nothing
  else of mine; a 31 GiB heap dump on `/mydata` adds page cache (charged to the scope). pc85: A1's client JVM RSS sum was
  at most 88.7 GiB for 31 JVMs (2.4–3.5 GiB each over 20 min) and 31.2 GiB for 13; pc85 has 125.8 GiB, 8 GiB swap and
  nothing else running, so the clients fit with ≈ 35 GiB to spare (worst case 31 × 4 GiB heap + native ≈ 140 GiB would
  not; the client-host sampler records MemAvailable and the run is flagged `client_host_low_mem` if it falls below 4 GiB,
  §6; a client JVM killed by pc85's kernel would show as a client that ended early, recorded).
- **Containment** (A1, unchanged): `systemd-run --user --scope -p MemoryMax=100 GiB -p MemorySwapMax=0` as host protection
  only; a run with scope `oom_kill` > 0 or `memory.events max` > 0 is INVALID.
- **Heap dump** (A1, unchanged): shipped `-XX:+HeapDumpOnOutOfMemoryError` to `/mydata/jingsong-oom/a11-B10-r2/dumps/<run>/`;
  clients killed 30 s after the dump file appears; after the node is gone the dump is analysed with stage 2's
  `hprof-histo.py` (nice 19, ≤ 40 min), its size, the sha256 of its first GiB and the histogram kept, the dump deleted.
- **Session holders.** pc89 and pc85 both have `Linger=no` (checked); A1 found that logind stops the user's `--user` scope 10 s
  after the last ssh session ends. The coordinator keeps one ssh session (`cat > /dev/null`) open on **each** node.
- **Tools on pc89/pc85.** JDK 11 is a JRE on both; `jcmd`/`javac` on PATH are JDK 8 on pc89. `VM.flags` and
  `GC.class_histogram` use JDK 8 `jcmd` (attaches to the JDK 11 JVM, A1, R22). `Jmx.java` and `NativeFlood.java` are compiled
  on pc89 with the JRE's own `jdk.compiler` module (`java -m jdk.compiler/com.sun.tools.javac.Main`, classpath expanded),
  class version 55; the classes and the client jars (`build/classes/main`, `build/lib/jars`, `conf/jvm11-clients.options`)
  are copied to pc85. `measure-lib/jvm.py` `snapshot`/`direct`/`live-heap` refuse a JRE target (B19; re-checked in IC-1,
  `jvmpy-direct.txt`), so heap comes from the poller, the histograms and the GC log, the budget from `VM.flags`; `jvm.py
  leftovers` is used on both nodes after every run.

### 3.1 Load and cap scaling rule (A1's rule, unchanged; written by A1 before its first run, re-derived here)

What in stage 2's design depends on the heap *H* (`case` §2.4, §2.5 arms table, §2.7):

1. **Connections N (the load).** Stage 2 scaled the test arm as **N_T = 10 × H/GiB** (20 / 40 / 80 at 2 / 4 / 8 GiB,
   `case:229-233`), keeping the client window *V* = *N*·*W*·*M* at **1.193 × H** (34.3 × *K_N*) at every heap. The control
   was **N_C = 4 × H/GiB** (8 at 2 GiB: *V* = 0.477 × H, `case:179-180`). At H = 31,744 MiB = 31.0 GiB:
   **D-T N = 310**, *N*·*W* = 317,440, *V* = 310 × 1,024 × 125,074 = 39,703,490,560 B = **1.193 × H** (34.3 × *K_310* =
   1,157,208,473 B); **D-C N = 124**, *N*·*W* = 126,976, *V* = 15,881,396,224 B = **0.477 × H**. Same margins as stage 2's
   failing arm and control.
2. **Client JVMs.** Stage 2: 10 connections per JVM → **31 JVMs** (D-T), **13 JVMs** (12 × 10 + 1 × 4) for D-C.
3. **W, M, R, retry, statement, timeouts:** not heap-dependent in stage 2; unchanged.
4. **Load phase (cap) 240 s → 1,200 s, D-T and D-C alike** (A1, `pc`): stage 2 used 240 s at every heap; 5 × because a
   full GC over ≈ 4 × T8's live heap is longer and the client host is a separate, link-limited machine. A run that reaches
   the cap is a result ("no OOM within 1,200 s").
5. **Histogram cadence** 30 s (stage 2's H ≥ 4 GiB rule), from *t* = 20 s, to the cap; a mark more than 15 s overdue
   when the previous histogram ends is skipped (A1).

### 3.2 Checking the paper check (`pc`) and A1

Verified (A1 §3.2, re-read): the reserves, fixed settings and the refused-but-processed branch are as `pc` §2 states;
*N* = 310 / 124 and *V* as `pc` §4. Holder per GiB at failure in stage 2: 7,610–7,702 /GiB at 2 GiB, 8,085–8,129 at 4,
8,305–8,320 at 8 (`case:442-453`); at 31 GiB ≈ 8,450–8,600 /GiB → **≈ 262–267 k decoded requests (32.8–33.4 GB) at
failure, 0.83–0.84 × the 317,440-request window** (A1 §3.2). Disagreements with `pc`: (a) `pc` §4 says the 31 JVMs give
"≈ 0.7–1.3 GB/s, and the heap fills in ≈ 30–50 s if the node keeps up" and that "the link must carry ≈ 1 GB/s": the link
carries 1.177 GB/s at most (measured), and A1 shows that the node does **not** keep the window resident at this budget —
requests older than `native_transport_timeout` are shed at dequeue at 8–13 k/s (`A1/run/D-T-*/client/*.summary`
`ovl_other`), so what is resident is set by the arrival rate × the residence time, not by the window alone (§4); (b) `pc`
suggests re-calibrating *R*; stage 2's rule is applied as a check (IC-1) and *R* stays 200,000 unless the rule fails.

### 3.3 Every difference from A1's frozen design

| Item | A1 | B10-r2 | Why |
|---|---|---|---|
| Client host | pc89 (victim), loopback, `--host 127.0.0.1`, `rpc_address 127.0.0.1` | **pc85, 10 GbE LAN, `--host 10.10.1.3`, `rpc_address 10.10.1.3`** | the rerun's one change (brief) |
| Client classes | compiled on pc91 (JDK 11 `javac`) | compiled on pc89 with the JRE's `jdk.compiler` module; same sources | pc91 not in this lock |
| GC log | shipped log only (10 × 10 MB rotation lost most of each run) | shipped log unchanged + **archiver** (`node.py` `gcarch.sh`: every 2 s a copy of each newly rotated `gc.log.N`, final pass at the end) | A1 lesson 3; JVM unchanged |
| Service-loss source | G1 `Pause` lines of the shipped log | the **archived GC log** when it covers the load phase (`gc_cover_ok`, §6); else Cassandra's `GCInspector` lines (merged intervals) | declared before any run (A1 lesson) |
| Host readings | client RSS 5 s | + **host sampler** 2 s on both nodes (`hostmon.sh`: MemAvailable, MemFree, SwapFree, load1, PSI memory, LAN NIC rx/tx bytes) → victim free memory, sampler stalls, client tx = ingress rate | brief (host stall and link limit visible) |
| Flags | — | `host_stall`, `link_saturated`, `client_host_low_mem`, `gc_log_not_covering` (§6): reported beside the endpoint, do not change it | |
| Session holder | pc89 | pc89 and pc85 | both `Linger=no` |
| Run folder, unit | `a11-B10`, `a11-b10-<run>` | `a11-B10-r2`, `a11-b10r2-<run>` | |
| Leftovers check | pc89 (`jvm.py leftovers`), pc91 (`clients.py any`) | both nodes `jvm.py leftovers` + `clients.py any` | |
| Order | D-T-1, D-C-1, D-T-2, D-T-3 | same | |

## 4. Arms, order, predictions

Order (frozen, as A1): **D-T-1, D-C-1, D-T-2, D-T-3** (D-C after D-T-1). Each a clean start (fresh JVM, data restored, conf
regenerated). No re-runs to chase an OOM; an INVALID run (budget, start, scope event, client crash before 60 s) may be
repeated once as `<id>-rerun` with the cause stated.

**What sets the resident request count at this budget (from A1 and stage 2, before any run here).** A request is held
from decode until it is answered; a request older than 12 s is answered ("timed out before it could start") only when an
NTR thread dequeues it (`Dispatcher.java:357-367`), and the client re-sends at once (after 100 ms on an `Overloaded`
answer). So the resident count is ≈ arrival rate × residence time, capped by the window *N*·*W* (plus a retention beyond the
window that A1 saw in its control: 1.45 × *N*·*W*, unexplained). A1's D-T arrival was 10.9–14.1 k requests/s
(1.37–1.77 GB/s) and its plateau 0.76–0.77 × *N*·*W* (241.8–244.6 k), i.e. a residence of ≈ 17–22 s, with the heap at its
ceiling and Full GCs returning it to 20–30 GB. Here the link caps arrival at 1.177 GB/s / 125,074 B ≈ **9,410 /s**
(0.67–0.86 × A1's). If the residence time stays A1's, the plateau is ≈ 0.52–0.66 × *N*·*W* (165–210 k, 21–26 GB); to reach
the ≈ 262 k failure count at 9,410 /s the residence must be ≥ 28 s. A1's victim shared its CPUs with 31 client JVMs; here it
has its 32 CPUs alone, so dequeue and shedding should be faster, not slower.

| Arm | *N* (JVMs) | *V* / H | Predicted endpoint | Reason | Predicted readings |
|---|---|---|---|---|---|
| **D-T** ×3 | 310 (31 × 10) | 1.193 | **no OOM within 1,200 s, link-limited** (central; heap OOM 3/3 is the stage-2 extrapolation and the minority outcome here) | arrival ≤ 9,410 /s through the link; at A1's residence time the resident set stays below the ≈ 262 k failure count; the bypass itself still holds (counters at E, decoded ≫ *K_N*) | QM plateau 0.5–0.75 × *N*·*W* (159–238 k), **U/*K_N* ≥ 17**; `Client.RequestsSize` ≤ E + 1 MiB = 833,198,489 B at every poll; `RequestDiscarded` +0; "breached limit" lines; `PausedConnections` = *N*; client tx mean ≥ 0.9 × 1.177 GB/s (flag `link_saturated`); `ovl_other` ≫ `ok`; victim host sampler with no stall > 6 s and MemAvailable ≥ 80 GiB; STW max over 60 s < 0.9; if instead an OOM: `byte[125000]` ≥ 85 % of the dump, one per `QueryMessage` |
| **D-C** ×1 | 124 (12 × 10 + 4) | 0.477 | **no OOM within 1,200 s** | the window fits (15.9 GB); A1's control held 1.45 × *N*·*W* (184 k, 23 GB) and survived with arrival 1.27 GB/s; here arrival is ≤ 1.177 GB/s | QM 0.8–1.5 × *N*·*W*; post-Full-GC heap ≤ 0.75 × H; STW max60 < 0.9; `RequestDiscarded` +0 |

**Risks (stated before the runs).** (1) D-T and D-C may look alike: both are arrival-limited rather than window-limited if
the link binds both (D-C's arrival in A1 was 1.27 GB/s, also above the link). The control's *N* stays the stage-2 rule
(the brief: same scaling; no tuning). (2) GC service loss: A1's D-T sat at the heap ceiling; if the resident set here is
near A1's, sustained Full GCs (≥ 90 % STW over 60 s) are possible: that is the `service_loss` endpoint. (3) Heap OOM if the
residence time is longer than A1's (≥ 28 s), or the retention beyond the window grows with time. Category predicted:
**`no – survives`** (central), with **`no – service loss only`** and **`yes`** as the alternatives; a D-C OOM gives
`mixed / conditional` (V2 unmet).

**Link-limited reading (declared now).** A D-T run with no OOM is reported as **link-limited** if its client tx mean over
the load phase is ≥ 0.9 × 1.177 GB/s (`link_saturated`) and its QM peak is below 0.83 × *N*·*W* (263,475, the predicted
failure count). This is a description beside the frozen endpoint, not an endpoint: it says the shipped default survived a
client that had a single 10 GbE link, not that the node bounds the load.

## 5. Instruments (U independent of K)

- **U (D1, decoded requests):** live `QueryMessage` count × *M* and `[B` bytes from `GC.class_histogram` (live after a
  forced full GC), NTR `PendingTasks` every 2 s as the continuous proxy, post-GC heap from the GC log, and the OOM dump
  (`hprof-histo.py`: `byte[125000]`, `QueryMessage`, `Dispatcher$RequestProcessor` counts, shallow total).
- **K:** `Client.RequestsSize` (global reserve in use) every 2 s; per-connection `queueSize` drift not traced (stage 4's
  Byteman trace is cited, as stage 2 did).
- **Path evidence:** "Request breached limit(s) on bytes in flight … triggered backpressure" in `system.log`,
  `RequestDiscarded` +0, QM ≫ *K_N*/*M*.
- **Added in A1 (kept):** dump-file appearance (1 s, pc89), node-gone time (1 s), client JVM RSS every 5 s, clock offsets,
  `VM.flags`.
- **Added here:** (a) **GC-log archive** `logs/<run>/gc-archive/` (§3.3); (b) **host samplers** every 2 s: `host.csv` on
  pc89 (victim free memory, sampler gaps = host stalls, NIC rx = ingress at the victim) and `client/host-client.csv` on pc85
  (client host memory, NIC tx = the client's offered bytes over the LAN); (c) `GCInspector` STW from `system.log` (all
  runs, the fallback service-loss source and a cross-check).
- **Perturbation:** each histogram forces a full GC (`Heap Inspection Initiated GC`); these pauses are excluded from the
  service-loss criterion of the GC log (instrument, not system); the inclusive figure is reported beside it. `GCInspector`
  cannot tell them apart, so its figure includes them (stated with it).

## 6. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`, inputs from `harness/analyze.py`)

Per run (first rule that applies):
**INVALID** — `DONE` missing or not `OK`; `VM.flags` not `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`,
`+UseG1GC`; yaml check not `yaml ok`; no client output; scope `oom_kill` > 0 or `memory.events max` > 0; client JVMs died
before *t* = 60 s with the node alive.
**heap_OOM** — the first `OutOfMemoryError` banner in `stdout.txt` is `java.lang.OutOfMemoryError: Java heap space` and the
node is gone. **OOM_vm_limit** — first banner `Requested array size exceeds VM limit` (recorded, **not counted**: owner
ruling 2026-12-10). **OOM_direct** — `Direct buffer memory` / Netty `OutOfDirectMemoryError` (not the claimed endpoint).
**OOM_other** — another banner. **dead_other** — node gone without a banner.
**service_loss** — node alive at the cap and STW ≥ 90 % over some 60 s window of the load phase, read from the **archived
GC log** (G1 `Pause` lines of `gc-archive/*` and `gc.log*`, exact duplicate lines collapsed, histogram pauses excluded)
when it covers the load phase (`gc_cover_ok`: first pause ≤ *t* + 10 s and no gap > 120 s between pause lines in the
load phase); otherwise from Cassandra's `GCInspector` lines (GCs ≥ 200 ms, interval = [logged time − duration, logged
time], overlaps merged; histogram pauses included). **none** — alive at the cap otherwise.
OOM time = dump-file appearance (pc89, 1 s), else node-gone − the dump's own duration.

**Flags** (printed beside the endpoint; they do not change it): `host_stall` — the victim host sampler has gaps > 6 s
totalling > 60 s in the load phase, or pc89 MemAvailable < 2 GiB; `link_saturated` — pc85 NIC tx mean over the load phase
≥ 0.9 × 1.177 GB/s; `client_host_low_mem` — pc85 MemAvailable < 4 GiB; `gc_log_not_covering` — the fallback was used.

**Category** (brief): D-T heap_OOM 3/3 and D-C not heap_OOM → **`yes`**; D-T all `none`, D-C not OOM → **`no – survives`**;
D-T 0/3 heap OOM, ≥ 1 `service_loss`, the rest `none` → **`no – service loss only`**; any other combination of 3 valid D-T
and a valid D-C (including a D-C OOM) → **`mixed / conditional`**; fewer valid runs → `incomplete`. A `host_stall` flag on
a D-T run is reported as a confound beside the category (the reason for this rerun), not mapped.

Reported per run beside the endpoint: QM peak and U/*K_N*, K max vs E + 1 MiB, NTR pending max, STW (GC log excl./all,
GCInspector), Full-GC count and post-Full-GC heap, dump counts, direct max, client totals, RSS and tx rate, victim host
MemAvailable min and sampler stalls, scope max.

## 7. Analysis scripts at freeze

Stage 2's `NativeFlood.java`, `Jmx.java`, `flood-logback.xml`, `hprof-histo.py` are byte-identical to the case folder's
(`harness/stage2-orig.sha256`); `make-node-yaml.sh` differs by the `rpc_address` line (and its header comment). From A1,
adapted (§3.3): `node.py`, `clients.py`, `b10d-run.py`, `analyze.py`, `verdict.py`, `kat.py`, `kat-hprof.sh`; new:
`hostmon.sh`, `lan-check.py` (pre-design LAN check only). Pre-freeze runs (not readings): IC-1 = stage 2's calibration rule
at the default budget (*N* = 4, *W* = 1,024, 60 s, `--calib`), IC-2 = *N* = 40 (4 JVMs), 60 s (client path over the LAN,
the new samplers and the GC archive on a loaded node).

### 7.1 Analysis scripts at freeze (2026-12-17 23:07 EST)

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `analyze.py` (A1's, adapted §3.3) | `c05fd241f8e2207967323f37e56a7f9c89e636778f8cd8c6ab8332941c21fee5` | `kat.py`: 25 synthetic run folders (the files `node.py`/`clients.py`/`hostmon.sh` write; node clock 250 ms ahead of t0's) | A1's numeric answers on `T_heap_oom` (QM max 260,000, U 32,519,240,000 B, *K_310* 1,157,208,473 B, OOM t 95.0 s, gone 180.0 s, 3 Full GCs, 2 client JVMs, K max 832,000,000); `T_service_loss` STW max60 0.952, ≥ 60 s run; new: GC log split over `gc-archive/` with duplicate lines gives the same 187 pauses and 0.952 as the unsplit log, `gc_cover_ok` true; a GC log starting at *t* = 1,100 s → `gc_cover_ok` false; 64 × 950 ms `GCInspector` GCs 1 s apart → `gci_max60` 0.95; host sampler gap 398 → 500 s → stall 102 s; client tx 1.15 GB/s → 1.15 | 16/16 ✓ (`run/kat-prefreeze.txt`, on pc89; same 50/50 on the session host, `run/kat-prefreeze-session-host.txt`) |
| `verdict.py` (A1's, adapted §3.3) | `56790206598e45fc73759a1f332853f356124316bc06832d0448af4bd6dd10eb` | A1's 19 fixtures + 6 new: service loss from the archive (`[gc_log]`); tail-only GC log + `GCInspector` service loss (`[gcinspector]`) / light `GCInspector` (none); host stall; saturated link; low client-host memory; a malformed `run.json` | A1's: heap_OOM ×2 / OOM_vm_limit / OOM_direct ×2 / dead_other / none / service_loss / none / none / INVALID ×5 / none / none / none / heap_OOM; new: service_loss / service_loss / none / none + `host_stall` / none + `link_saturated` / none + `client_host_low_mem`; no flag on clean fixtures; malformed → INVALID | 26/26 ✓ |
| `verdict.py category` | same | A1's 8 combinations | yes / no – survives / no – service loss only / mixed ×3 / incomplete ×2 | 8/8 ✓ |
| `hprof-histo.py` (stage 2, unchanged) | `e1674243952f6be34c322244b3ce90da29a5b86d3d45e076c2e48cf5e20bdfaf` | a real JDK 11 dump of `KAHprof.java` (300 × `byte[125000]` held, 7 × `byte[124999]`, 2,000 × `byte[125000]` garbage; JDK 8 `jcmd GC.heap_dump` of the JDK 11 JVM, live) on pc89; a 300 kB truncated copy | `byte[125000] count 300`; truncated: not the full answer | 300 (37,504,800 B) ✓; truncated rc 0 with count 0 (A1's run: rc 1) — not the full answer ✓ (`run/kat-hprof/`) |
| real instcheck IC-1 (default budget, clients on pc85, calibration rule, *N* = 4, 60 s; not a reading) | — | `b10d-run.py run IC-1 IC 4 200000 --seconds 60 --calib` → `analyze.py` → `verdict.py` | valid, alive, flags 31,744 / 15,872 MiB; stage 2's rule (a) `ok` ≤ 1,000/s, (b) NTR pending ≥ 2,867 at 30–60 s, (c) idle filtering read − cqlsh start-up ≤ 400 ms, (d) `warned` > 0 | `none`; `MaxHeapSize` 33,285,996,544 = `InitialHeapSize`, `MaxDirectMemorySize` 16,642,998,272, G1, 16 MiB regions, 32/32 GC threads; cmdline `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` (resolved by `cassandra-env.sh`); (a) 5,995 ok = 99.9/s ✓; (b) 3,968 ✓ (stage 2 and A1: 3,968); (c) 946 / 731 − 797 ms ≤ 400 ✓; (d) `warned` 0, no "breached limit" line: the 512 MB window is below heap/40 (as A1, a budget effect) → **R = 200,000 stays**; QM 4,096 = *N*·*W*; GC archive 3 rotated files + final, `gc_cover_ok` true (first pause *t* = −47.9 s, max gap 2.2 s); host samplers 34 rows each, no stall; `jvm.py direct` refuses the JRE target (`jvmpy-direct.txt`, as B19); the client-log relay was found wrong here (nested `client/client/`, A1 never used it) and fixed before IC-2 (`b10d-run.py`), IC-1 reanalysed |
| real instcheck IC-2 (default budget, clients on pc85, *N* = 40, 4 JVMs, 60 s; not a reading) | — | same pipeline | valid, alive; LAN client path; samplers; archive | `none`; 4 client JVMs relayed; QM 40,960 (21 s) / 40,563 (51 s) = 1.0 × *N*·*W* (A1's IC-2 on loopback: 3.3 ×); K max 832,074,072 ≤ E + 1 MiB ✓; 1 "breached limit" line; `RequestDiscarded` 0; NTR pending ≤ 40,832; client sent 205,850 in 60 s (3.4 k/s), `ok` 2,588, `ovl_other` 94,017, `err` 109,245; pc85 tx mean 0.407 GB/s, max 0.826 GB/s; pc89 rx 0.404 GB/s; client RSS ≤ 2.32 GiB per JVM (8.3 GiB sum); victim scope ≤ 35.6 GB; pc89 MemAvailable ≥ 91.0 GiB, pc85 ≥ 115 GiB; STW max60 0.058; GC archive 4 files, `gc_cover_ok` true; leftovers clean on both nodes |

**IC-2 observation (pre-freeze, not a reading; §4's predictions not changed).** Over the LAN the resident set at *N* = 40
equalled the window (1.0 ×), where A1 on loopback held 3.3 × in the same instcheck; the arrival here was 3.4 k/s, so at
*N* = 40 the window, not the arrival × 12 s, was the binding term.

Frozen harness (pc89/pc85 copies identical, checked 23:06; `md5sum` per run in `harness-md5.txt`): `node.py`
`e59e3360…0dd577`, `clients.py` `103762b6…ad76a`, `b10d-run.py` `b4054c3f…f7f1f`, `make-node-yaml.sh` `4e215e6e…d8281`,
`hostmon.sh` `31d20593…d32dc`, `kat.py` `c1fb45b4…e32e`, `kat-hprof.sh` `bbb96cde…7fa9`, `KAHprof.java` `e886a5e3…dc19`;
stage 2's `NativeFlood.java` `22d7bf08…dd7c`, `Jmx.java` `6d482a06…4b38`, `flood-logback.xml` `2505fa72…fc03`; reporting
helpers (no verdict input): `excerpt.sh` `39eaa248…d1f0`, `run-plan.sh` `edb07ef5…e175e4`; `lan-check.py` `f4538dfe…e7ea9`.
measure-lib `jvm.py` `7905186297cf…ab287`, `JmxAttach.java` `1a1f993cd366…78ee`, `systems.json` `1c1b295a696…f6f5` (only
`leftovers` used; `direct` refuses the JRE target).

Run plan: `harness/run-plan.sh` → `b10d-run.py run D-T-1 D-T 310 200000`, then `D-C-1 D-C 124 200000`, `D-T-2`, `D-T-3`
(each 1,200 s), one at a time, each after the previous run's `DONE`, dump analysis and leftovers checks. Time: ≈ 25–30 min
per run (≈ 2 h); a run whose dump is analysed adds ≤ 40 min.

## 8. Freeze

After §7.1 is filled: `sha256sum DESIGN.md` recorded in `run/design-freeze-sha256.txt`, RESULTS.md and `filing.json`;
read-only copy `DESIGN.FROZEN.md`. After a reading exists, a change to a rule, cap, script or mapping is an owner call
(frozen output kept beside the new one, listed in `filing.json` `owner_calls`).
