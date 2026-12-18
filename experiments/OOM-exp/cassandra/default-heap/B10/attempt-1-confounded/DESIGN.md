# B10 at the shipped default heap (A11 batch B, W1) — design

*Written 2026-12-17 20:30–21:06 EST by a fresh worker (did not design, run or analyse B10's stage 2 or 3-b); first draft
with the scaling rule of §3.1 hashed at 20:39 EST before any node run (`run/design-draft-before-any-run.txt`); pre-freeze
amendments of 20:55–21:10 EST (client host, dump directory, session holder; §3) follow from the instchecks, not from a
reading. Victim node `pc89` (`node2.jason92-330682`, 2 × Xeon E5-2667 v2 @ 3.3 GHz, 32 logical CPUs, 2 NUMA nodes,
125.8 GiB, `/mydata` 703 GiB free); the client JVMs also run on pc89 (§3). `pc91` (`node0.jason92-326665`) was locked as
the client node but has no usable link to pc89 (§3) and ran only a known-answer test. Lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 B10 (A11 default-heap batch B; victim
pc89, client pc91; …)` on both (checked 20:27). Run data `/mydata/jingsong-oom/a11-B10/` on both nodes. Final place of this
file: `experiments/OOM-exp/cassandra/default-heap/B10/`.*

Case file: [`../../cases/native_transport_receive_queue_capacity--refused-v5-request-uncharged-drift/native_transport_receive_queue_capacity--refused-v5-request-uncharged-drift.md`](../../../cases/native_transport_receive_queue_capacity--refused-v5-request-uncharged-drift/native_transport_receive_queue_capacity--refused-v5-request-uncharged-drift.md)
(below `case`; stage 2 §2 design, §3 runs, §4 verdict), stage 3-b [`../../stage3b-client-trigger/B10.md`](../../../stage3b-client-trigger/B10.md),
README [`../README.md`](../README.md). Input (not a design): the A11 batch-B paper check of 2026-12-17 (coordinator's
`paper-check/B10.md`, below `pc`). Shape follows [`../R22/DESIGN.md`](../R22/DESIGN.md) and
[`../../../hadoop/kerberos/C1/DESIGN.md`](../../../../hadoop/kerberos/C1/DESIGN.md).

## 1. Question

Does B10's **verified test arm** (refused v5 one-frame requests decoded and queued uncharged; heap OOM 3/3 at 2, 4 and
8 GiB) reach its endpoint, `java.lang.OutOfMemoryError: Java heap space`, when the budget is Cassandra's real shipped
default on a 125 GiB node — `MAX_HEAP_SIZE` unset, so `conf/cassandra-env.sh` resolves G1's min(½ RAM, 31,744 MiB) heap
and half of it as `MaxDirectMemorySize` — and the load is scaled to that budget by the rule stage 2 itself used?

**Reading so far, traced.** The A11 draft has "not run at default". The case only records the shipped value ("heap
min(½ RAM, 31,744 MiB) = 31,744 MiB, direct 15,872 MiB; recorded, not used", `case:155-157`). Every stage-2 reading is
from the **test condition T** at 2 / 4 / 8 GiB heap with 2 GiB direct (`case:440-453`; T2 is the verified arm, T4/T8 the
upward search with the same per-connection window), the control C2 (`case:468-475`) and the intervention I2
(`case:480-486`). No diagnostic arm feeds the A11 reading. Not re-run here: I2 (V4 is not re-checked at this budget),
the calibration, the 3-b auth/pre-auth variants.

## 2. What is identical to stage 2's T / C2

| Item | Stage 2 (`pc72`) | Here (D-T, D-C; `pc89` victim and clients) |
|---|---|---|
| Build | `cp -a /mydata/s4/cassandra-base` (5.0.9, no patch, no Byteman) | `pc89:/mydata/s4/cassandra-base` `bin conf lib build pylib tools` copied to `a11-B10/cassandra` (jar sha256 `c9caf71d…659b234` = base); never `ant`. Shipped `cassandra.yaml` md5 `714ee9bf…`, `jvm11-server.options` `fbad82a8…`, `cassandra-env.sh` `8be0588e…` (= the 3-b record of stage 2's files) |
| JVM / GC | OpenJDK 11.0.33, shipped `jvm11-server.options` (G1, 16 MiB regions, `G1NewSizePercent=50`, `MaxGCPauseMillis=300`, `AlwaysPreTouch`, `HeapDumpOnOutOfMemoryError`), `cassandra-env.sh` GC log, `OnOutOfMemoryError=kill -9 %p` | OpenJDK 11.0.33.1 (JRE), same files; GC threads as `cassandra-env.sh` resolves from the CPU count (pc72 40, pc89 32: read back) |
| Constraints (V6) | every `case` §2.3 key absent from the yaml; resolved from `system.log` | identical check (`make-node-yaml.sh` §2.3 list unchanged); heap-derived defaults move with the heap: per-IP reserve heap/40 = **832,149,913 B**, global heap/10 = **3,328,599,654 B** (`DatabaseDescriptor.java:649-657`, `Runtime.maxMemory()`), key cache min(5 %, 100 MiB) = 100 MiB; fixed ones unchanged: receive queue 1 MiB (`Config.java:302`), `throw_on_overload` false (`:1393`), 128 NTR threads (`:283`), `native_transport_timeout` 12 s (`:1399`), age threshold `Double.MAX_VALUE` (`:1394`), connections −1 (`:289-290`), `concurrent_reads` 32 (`:179`), `read_request_timeout` 5 s, `allow_filtering_enabled` true |
| yaml diff | cluster `oom-b10`, loopback listen/rpc, seeds, directories under the run folder, `auto_snapshot: false` | identical (`make-node-yaml.sh` takes `rpc_address` as a parameter, set to stage 2's 127.0.0.1; the generated yaml equals stage 2's lines) |
| Data | `ks.t (pk int, ck int, v blob, PK (pk, ck))`, *R* = 200,000 rows of 16 random bytes in `pk = 0`, `cqlsh COPY`, flushed, drained; `data.pristine-200000` restored before every run | identical (`b10d-run.py dataset 200000`), built on pc89; the stage-2 calibration rule is re-checked on pc89 before the freeze (§7, IC-1); *R* changes only if that rule says so |
| Statement, client | `NativeFlood` (stage-4 copy): v5 `SimpleClient`, `SELECT pk FROM ks.t WHERE pk = 0 AND v = ? ALLOW FILTERING` at ONE, value 125,000 B (*M* = 125,074 B), *W* = 1,024 slots per connection, re-send at once on a response, after 100 ms on `OverloadedException`; 10 connections per client JVM, `java -Xmx4g -XX:MaxDirectMemorySize=8g -Dio.netty.eventLoopThreads=2` + `jvm11-clients.options`; one client IP | `NativeFlood.java`, `Jmx.java`, `flood-logback.xml`, `hprof-histo.py` byte-identical (`harness/stage2-orig.sha256`); same JVM command, `--host 127.0.0.1`, clients on the victim host as in stage 2; one client IP (127.0.0.1) |
| Per-run steps | `b10-run.py` steps 1–10: clean start (data restored, conf regenerated), wait UN + binary, read back, warm-up *N* = 1 × *W* = 8 for 10 s, 20 s idle, idle histogram + meters, pollers, load, histograms, endpoint watch, end (clients killed 30 s after node death; else ≤ 150 s drain), stop, summary | same steps (`b10d-run.py` + `node.py` + `clients.py`, §3) |
| Instruments | JMX poll 2 s (heap used, direct `MemoryUsed`/`Count`, networking pool, `Client.RequestsSize`, `PausedConnections`, `RequestDiscarded`, `TimedOutBeforeProcessing`, NTR pending/active, ReadStage pending); scope `memory.current`/`memory.events` 2 s; `jcmd GC.class_histogram` (live `QueryMessage` count, `[B` bytes) at *t* = 20 s then every 30 s (H ≥ 4 GiB); GC log; client per-second counters; the OOM dump + `hprof-histo.py` | same beans and cadence (`node.py`; JDK 8 `jcmd`, §3); additions in §5 |
| Endpoint | heap OOM (`java.lang.OutOfMemoryError: Java heap space` in `stdout.txt`, dump, shipped `kill -9`); service loss ≥ 90 % STW over ≥ 60 s (`case:354`) | identical; mapping frozen in `verdict.py` (§6) |

## 3. The one change, and what had to follow from it

- **Budget (the change).** `node.py start` removes `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE`,
  `JVM_EXTRA_OPTS` from the environment and passes no `-Xmx`/`-Xmn`/`-XX:MaxDirectMemorySize`; `cassandra-env.sh`
  resolves heap min(½ × 128,850 MiB, 31,744 MiB) = **31,744 MiB** and direct **15,872 MiB** on pc89 (`MemTotal`
  131,943,308 kB). `node.py ready` reads `VM.flags` (JDK 8 `jcmd`) and the coordinator aborts a run whose `MaxHeapSize` ≠
  33,285,996,544 or `MaxDirectMemorySize` ≠ 16,642,998,272 or without `+UseG1GC` (`verdict.py`: INVALID).
- **Load scaled to the budget** (§3.1, written before any run on pc89).
- **Clients on the victim host, as stage 2 (environment).** The brief and `pc` §4 placed the 31 client JVMs on pc91 to
  spare pc89's memory. The first instcheck showed pc91 cannot serve: its `10.10.1.1` is the LAN of a different CloudLab
  experiment (pc89's `10.10.1.x` LAN holds the session host and pc89; `ping 10.10.1.3` from pc91: 100 % loss; client JVM
  `Connection refused`, `run/IC-1-attempt2-pc91-nolink/`), and the only common path is the 1 GbE control network (`eno1`
  1,000 Mb/s, ≤ 0.12 GB/s, ≈ 1/2 of stage 2's T8 loopback fill rate and ≈ 1/10 of what the scaled window needs to arrive
  in stage 2's time). So the clients run on pc89 over loopback, which is stage 2's own topology (`case:186-191`; one client
  IP 127.0.0.1, `rpc_address` 127.0.0.1). Memory on pc89 (IC-2, §7): client JVM RSS ≤ 1.47 GiB per 10-connection JVM → 31
  JVMs ≈ 46 GiB; victim scope ≤ 35.3 GB; together ≈ 81 GiB of 125.8 GiB during the load. A 31 GiB heap dump on `/dev/shm`
  would add 31 GiB of RAM, so **the dump goes to `/mydata/jingsong-oom/a11-B10/dumps/<run>/`** (disk), and the client JVMs
  are killed **30 s after the dump starts** (stage 2: 30 s after the node is gone; the node stays alive for the whole
  dump, ≈ 10–16 min at pc89's disk rate). CPU: victim and 31 client JVMs share 32 CPUs (stage 2: ≤ 8 JVMs and the victim
  on 40 cores), recorded. pc91's only use: the `hprof-histo.py` known-answer test (it has a JDK 11 `jcmd`).
- **Coordination.** The per-run steps are driven from the session host (`b10d-run.py`, under `setsid nohup`, logged),
  calling `node.py` and `clients.py` on pc89 over ssh (written when pc91 was to be the client host; pc89 cannot ssh to
  pc91). Node-side samplers (cg poll 2 s, node-gone and dump-file watch 1 s, JMX poll 2 s, client RSS 5 s) run on pc89
  itself, so only histogram start times carry ssh latency (≤ 0.5 s). *t* = 0 is the first client `start ms=` (pc89 clock,
  same host as the node files); session-host offsets are recorded in `meta.json`.
- **Session holder (environment).** pc89 has `Linger=no` and logind's `UserStopDelaySec` 10 s: when the user's last ssh
  session closes, systemd stops the user manager and with it the node's `--user` scope (IC-1 attempt 1: the node received
  SIGTERM and ran its shutdown hook 10 s after a 24-s gap between ssh calls, `run/IC-1-attempt1-logind.coord.out`). The
  coordinator keeps one ssh session (`cat > /dev/null`) open on pc89 from start to stop and restarts it if it exits.
- **Tools on pc89.** JDK 11 there is a JRE; `jcmd`/`javac` on PATH are JDK 8. `VM.flags` and `GC.class_histogram` use JDK 8
  `jcmd` (attaches to the JDK 11 JVM; R22, C2 on this node); `Jmx.java` and `NativeFlood.java` are compiled with pc91's JDK 11
  `javac` against a copy of pc89's build (classes copied to pc89). `measure-lib/jvm.py` `snapshot`/`direct`/`live-heap` refuse a
  JRE target (B19), so heap comes from the poller, the histograms and the GC log, the budget from `VM.flags`; `jvm.py
  leftovers` is used for the end-of-run check.
- **Containment.** Stage 2's scope (`systemd-run --user --scope -p MemoryMax=<H + 6 GiB> -p MemorySwapMax=0`) is kept as
  host protection, with **MemoryMax 100 GiB** here: heap 31 GiB (pre-touched) + direct ≤ 15.5 GiB (stage 2 ≤ 196 MB) +
  metaspace/threads ≈ 1 GiB + the page cache of the ≈ 31 GiB heap dump, which is charged to the scope (T8's dump page
  cache filled a +6 GiB scope, `case:389-391`). Not a budget: a run with scope `oom_kill` > 0 or
  `memory.events max` > 0 is INVALID (stage 2's rule).
- **Heap dump.** The shipped `-XX:+HeapDumpOnOutOfMemoryError` stays on. The dump is written to `/mydata/…/dumps/<run>/`
  (see above), analysed by stage 2's `hprof-histo.py` after the node is gone (nice 19, ≤ 40 min, before the next run) and
  **deleted**; its size, the sha256 of its first GiB and the histogram are kept. Histograms stop once the dump has started
  (stage 2: a histogram during a dump hangs or reads the post-dump heap).
- **Histogram scheduling.** Stage 2 took a histogram at each 30-s mark and, after one that ran long, the next at once. At
  31 GiB a forced full GC can last longer, so a mark more than 15 s overdue when the previous histogram ends is **skipped**
  (logged); cadence and command are stage 2's.

### 3.1 Load and cap scaling rule (written before the first run on pc89)

What in stage 2's design depends on the heap *H* (`case` §2.4, §2.5 arms table, §2.7), and the rule here:

1. **Connections N (the load).** Stage 2 scaled the test arm as **N_T = 10 × H/GiB** (20 / 40 / 80 at 2 / 4 / 8 GiB,
   `case:229-233`), keeping the client window *V* = *N*·*W*·*M* at **1.193 × H** (34.3 × *K_N*) at every heap. The control
   was **N_C = 4 × H/GiB** (8 at 2 GiB: *V* = 0.477 × H, `case:179-180`). At H = 31,744 MiB = 31.0 GiB:
   **D-T N = 310**, *V* = 310 × 1,024 × 125,074 = 39,703,490,560 B = **1.193 × H** (34.3 × *K_310* = 1,157,208,473 B);
   **D-C N = 124**, *V* = 15,881,396,224 B = **0.477 × H**. Same margins as stage 2's failing arm and control.
2. **Client JVMs.** Stage 2: 10 connections per JVM (`case:229-233`) → **31 JVMs** (D-T), **13 JVMs** (12 × 10 + 1 × 4) for
   D-C (stage 2's C2 was one JVM of 8). Pre-declared contingency (environment only; written for pc91, applied to pc89
   with the victim's 35 GiB added): if 31 × the IC-2 per-JVM peak RSS + 35 GiB exceeded 112 GiB, D-T would pack 20
   connections per JVM. IC-2: 31 × 1.47 + 35.3 ≈ 81 GiB → **not triggered**, 10 per JVM as stage 2.
3. **W, M, R, retry, statement, timeouts:** not heap-dependent in stage 2; unchanged.
4. **Load phase (cap) 240 s → 1,200 s, for D-T and D-C alike.** Stage 2 used 240 s at every heap (≈ 1.3 × its 180 s OOM
   prediction at 2 GiB; T8's slowest OOM 45.5 s). Its fill time did not grow with H because the client rate grew with *N*.
   At 31 GiB two terms do not scale: the client host (as drafted: a 10 GbE link, ≤ 1.17 GB/s; as run: 31 JVMs sharing
   pc89's 32 CPUs with the victim, vs 8 JVMs on 40 cores at 8 GiB) and the length of each full GC over a live heap ≈ 3.9 ×
   T8's. 1,200 s (the `pc`
   value, 5 × 240 s) is ≥ 4 × the slowest D-T time predicted in §4. A run that reaches the cap is a result ("no OOM within
   1,200 s").
5. **Histogram cadence** 30 s (stage 2's H ≥ 4 GiB rule), from *t* = 20 s, to the cap.

### 3.2 Checking the paper check (`pc`)

Verified against the source on pc89 and the case readings: the reserves (`DatabaseDescriptor.java:649-657`), the fixed
settings (Config lines above), `LARGE_MESSAGE_THRESHOLD` (`CQLMessageHandler.java:83`), the refused-but-processed branch
(`:223-224`, `:245-250`) and `release` (`:506-510`) are as `pc` §2 states; *N* = 310 / 124 and *V* as `pc` §4. Holder per
GiB at failure: 15,220–15,404 at 2 GiB = 7,610–7,702 /GiB; 32,341–32,516 at 4 GiB = 8,085–8,129; 66,441–66,557 at 8 GiB =
8,305–8,320 (`case:442-453`) — `pc`'s 7,610–8,320 is right, and the rate rises with H as the fixed baseline shrinks; at
31 GiB ≈ 8,450–8,600 /GiB → **262–267 k decoded requests (≈ 32.8–33.4 GB) at failure, 0.83–0.84 of the 317,440-request
window** (stage 2 at 8 GiB: 0.81). Disagreements: (a) `pc` puts the clients on pc91; pc91 has no usable link to pc89 (§3), so they run on pc89 as in stage 2; (b) `pc` suggests re-calibrating
*R* on the new node; stage 2's rule is applied as a check (IC-1) and *R* stays 200,000 unless the rule fails; (c) the dump on `/mydata`
takes ≈ 12–16 min as `pc` says (≈ 33–41 MB/s), which the node-gone time includes; the OOM time is the dump's start.

## 4. Arms, order, predictions

Order (frozen): **D-T-1, D-C-1, D-T-2, D-T-3** (D-C after D-T-1, so the control is not the last run of the day and an
early systematic failure of the harness shows on both). Each a clean start (fresh JVM, data restored). No re-runs to
chase an OOM; an INVALID run (budget, start, scope event, client crash before 60 s) may be repeated once as `<id>-rerun`
with the cause stated.

| Arm | *N* (JVMs) | *V* / H | Predicted endpoint | Reason | Predicted readings |
|---|---|---|---|---|---|
| **D-T** ×3 | 310 (31 × 10) | 1.193 | **heap OOM 3/3 at *t* ≈ 40–300 s** (central ≈ 60–120 s) | nothing in the chain is fixed-size: the per-connection capacity and both heap-derived reserves are bypassed, the 128 NTR / 32 read threads bound the drain, not the queue; the client keeps its window resident (stage 2: outstanding = *N*·*W* to the end), and the window is 1.19 × H, ≈ 1.2 × what the heap can hold | NTR pending ≥ 0.5 × *N*·*W* (158,720) within 120 s; histogram `QueryMessage` ≥ 0.6 × *N*·*W* (190,464) before the endpoint, so **U/*K_N* ≥ 20** (≈ 28 at the failure count of §3.2); `Client.RequestsSize` ≤ E + 1 MiB = 833,198,489 B at every poll; `RequestDiscarded` +0; "breached limit … triggered backpressure" lines in `system.log`; dump: `byte[125000]` ≥ 85 % of the shallow heap, one per `QueryMessage`/`Dispatcher$RequestProcessor` (within 1 %); direct `MemoryUsed` < 0.5 × D1 (stage 2 ≤ 196 MB); scope `oom_kill` 0 |
| **D-C** ×1 | 124 (12 × 10 + 4) | 0.477 | **no OOM within 1,200 s** | the same bypass holds the whole window (stage 2 C2: 8,192 = *N*·*W*), and the window fits: ≈ 15.9 GB + baseline ≤ 0.6 × H | `QueryMessage` plateau 126,976 ± 10 %; post-Full-GC heap ≤ 0.675 × H = 22.5 GB (stage 2's P5 bound 1.45 GB at 2 GiB, scaled); STW over every 60 s window < 0.9 (excl. the histograms' own pauses); `RequestDiscarded` +0; `warned` > 0 likely (stage 2 C2 155–181) |

**IC-2 observation (pre-freeze, not a reading; the predictions above were not changed).** With *N* = 40 (*V* = 0.154 × H)
for 60 s, the histogram at *t* = 50.6 s held **135,272** live `QueryMessage` = `Dispatcher$RequestProcessor` = `FutureTask`,
i.e. **3.3 × *N*·*W*** (21.8 GB of `byte[]`, 25.8 GB live, 78 % of the heap), while NTR `PendingTasks` read 40,832 = *N*·*W*
− 128 throughout and the client's outstanding count stayed *N*·*W* (closed loop); at *t* = 21 s the count was exactly
40,960. So at this budget on pc89 decoded requests stay reachable beyond the client window and beyond the NTR queue (the
excess is not explained here; client errors in 60 s: `ReadTimeoutException … received only 0 responses` 94,092, "Query
timed out before it could start" 108,699). Stage 2 saw at most 1.03 × *N*·*W* (C2-r3 8,466). Consequence, stated before
the runs: the D-C prediction ("the window fits") rests on the window bound; if the excess grows with time, **D-C may reach
the heap OOM too**, which the frozen mapping reads as `mixed / conditional` (V2 unmet). The control's *N* stays the
stage-2 rule (brief: the control gets the same scaling; no tuning).

**Risk (stated before the runs).** A full GC over ≈ 31 GB of live 125 KB arrays takes far longer than at 8 GiB, and on the
8-core 3-b node the 2 GiB arm ran 127 Full GCs before its OOM (`3b:128`); MX-2 ended in service loss without OOM in 240 s.
So the second outcome for D-T is **GC service loss** (STW ≥ 90 % over ≥ 60 s, no OOM by the cap). Category prediction:
**`yes`** (D-T 3/3 heap OOM, D-C 0/1); minority risk **`no – service loss only`** or **`mixed / conditional`**.

## 5. Instruments (U independent of K)

- **U (D1, decoded requests):** live `QueryMessage` count × *M* and `[B` bytes from `GC.class_histogram` (live after a
  forced full GC), NTR `PendingTasks` every 2 s as the continuous proxy, post-GC heap from the GC log, and the OOM dump
  (`hprof-histo.py`: `byte[125000]`, `QueryMessage`, `Dispatcher$RequestProcessor` counts, shallow total).
- **K:** `Client.RequestsSize` (global reserve in use) every 2 s; the per-connection `queueSize` drift is not traced (stage
  4's Byteman trace is cited, as stage 2 did).
- **Path evidence:** "Request breached limit(s) on bytes in flight … triggered backpressure" in `system.log`
  (`Overload.BYTES_IN_FLIGHT`), `RequestDiscarded` +0, QM ≫ *K_N*/*M*.
- **Added (no perturbation):** dump-file appearance time (1 s poll of the dump directory on pc89 → OOM time ± 1 s), node-gone
  time (1 s, on pc89), client JVM RSS every 5 s (`client-rss.csv`), clock offsets, `VM.flags`.
- **Perturbation:** each histogram forces a full GC (G1 cause `Heap Inspection Initiated GC`); these pauses are counted
  separately and excluded from the service-loss criterion (they are the instrument, not the system); the inclusive figure
  is reported beside it.

## 6. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`, inputs from `harness/analyze.py`)

Per run (first rule that applies):
**INVALID** — `DONE` missing or not `OK`; `VM.flags` not `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`,
`+UseG1GC`; yaml check not `yaml ok`; no client output; scope `oom_kill` > 0 or `memory.events max` > 0; client JVMs died
before *t* = 60 s with the node alive.
**heap_OOM** — the first `OutOfMemoryError` banner in `stdout.txt` is `java.lang.OutOfMemoryError: Java heap space` and the
node is gone. **OOM_vm_limit** — first banner `Requested array size exceeds VM limit` (recorded, **not counted**: owner
ruling 2026-12-10). **OOM_direct** — `Direct buffer memory` / Netty `OutOfDirectMemoryError` (not the claimed endpoint).
**OOM_other** — another banner. **dead_other** — node gone without a banner.
**service_loss** — node alive at the cap and STW (G1 `Pause` lines, histogram pauses excluded) ≥ 90 % over some 60 s
window of the load phase. **none** — alive at the cap otherwise.
OOM time = dump-file appearance (pc89, 1 s), else node-gone − the dump's own duration.

**Category** (brief): D-T heap_OOM 3/3 and D-C not heap_OOM → **`yes`**; D-T all `none`, D-C not OOM → **`no – survives`**;
D-T 0/3 heap OOM, ≥ 1 `service_loss`, the rest `none` → **`no – service loss only`**; any other combination of 3 valid D-T
and a valid D-C (including a D-C OOM) → **`mixed / conditional`**; fewer valid runs → `incomplete`.

Reported per run beside the endpoint: QM peak and U/*K_N*, K max vs E + 1 MiB, NTR pending max, STW before the OOM (60 s,
all / excl.), max 60-s STW, Full-GC count and post-Full-GC heap, dump counts, direct max, client totals and RSS, scope max.

## 7. Analysis scripts at freeze

Stage 2's `NativeFlood.java`, `Jmx.java`, `flood-logback.xml`, `hprof-histo.py` are byte-identical to the case folder's
(`harness/stage2-orig.sha256`); `make-node-yaml.sh` differs by the `rpc_address` line only. New: `node.py`, `clients.py`,
`b10d-run.py` (run steps), `analyze.py` (summary), `verdict.py` (endpoint/category), `kat.py` (synthetic known answers),
`KAHprof.java` + `kat-hprof.sh` (a real JDK 11 dump with known content). Pre-freeze runs (not readings): IC-1 = stage 2's
calibration rule on pc89 at the default budget (*N* = 4, *W* = 1,024, 60 s, `--calib`), IC-2 = *N* = 40 (4 JVMs), 60 s
(client RSS, histogram duration on a loaded heap). Both ran with the clients on pc89 and the dump directory still on
`/dev/shm` (no OOM, so no dump); the two later edits (dump directory, kill clients 30 s after the dump start) touch only
the OOM branch of the run script and are not exercised by an instcheck.

### 7.1 Analysis scripts at freeze (2026-12-17 21:06 EST)

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `analyze.py` (new) | `66c3717cf01c4ff1d68ad95c3f136b41ac49273c510c9b0a984a11c715acbbc2` | `kat.py`: 19 synthetic run folders (the files `node.py`/`clients.py` write; node clock 250 ms ahead of t0's) | on `T_heap_oom`: QM max 260,000, U 32,519,240,000 B, *K_310* 1,157,208,473 B, OOM t 95.0 s (dump-file appearance), node gone 180.0 s, 3 Full GCs, 2 client JVMs, K max 832,000,000; `T_service_loss` STW max60 0.95 with a ≥ 60 s run of ≥ 90 % windows; NA (`ERR`) poll rows skipped; a missing GC log tolerated | 8/8 + 1/1 ✓ (`run/kat-prefreeze.txt`, on pc89; the same 37/37 on the session host) |
| `verdict.py` (new) | `53224bf17f1775aaf9ca29a8feed4a229e846e60080654524ec6c1eea9cccda6` | the 19 fixtures: heap OOM with dump-seen / without (OOM t = gone − dump secs = 120.0) / VM-limit banner / `Direct buffer memory` / Netty `OutOfDirectMemoryError` / dead without banner / alive / 64 × 950 ms Full GCs / the same pauses as `Heap Inspection Initiated GC` / 40 × 950 ms (too short) / 15,872 MiB budget / no DONE / a §2.3 yaml key / scope `oom_kill` / client died at 30 s / NA rows / no GC log / control alive / control OOM; a malformed `run.json` | heap_OOM ×2 / OOM_vm_limit / OOM_direct ×2 / dead_other / none / service_loss / none / none / INVALID ×5 / none / none / none / heap_OOM; malformed → INVALID | 20/20 ✓ |
| `verdict.py category` | same | 3 OOM + C alive / 3 alive + C / SL, alive, SL + C / OOM, alive, SL + C / 2 OOM + VM-limit + C / 3 OOM + C OOM / an INVALID D-T / no valid C | yes / no – survives / no – service loss only / mixed ×3 / incomplete ×2 | 8/8 ✓ |
| `hprof-histo.py` (stage 2, unchanged) | `e1674243952f6be34c322244b3ce90da29a5b86d3d45e076c2e48cf5e20bdfaf` | a real JDK 11 dump of `KAHprof.java` (300 × `byte[125000]` held, 7 × `byte[124999]`, 2,000 × `byte[125000]` garbage; `jcmd GC.heap_dump`, live) on pc91; a 300 kB truncated copy | `byte[125000] count 300`; truncated: not the full answer | 300 (37,504,800 B) ✓; truncated rc 1 (`struct.error`) ✓ (`run/kat-hprof/`) |
| real instcheck IC-1 (default budget, calibration rule, *N* = 4, 60 s; not a reading) | — | `b10d-run.py run IC-1 IC 4 200000 --seconds 60 --calib` → `analyze.py` → `verdict.py` | valid, alive, flags 31,744 / 15,872 MiB; stage 2's rule (a) `ok` ≤ 1,000/s, (b) NTR pending ≥ 2,867 at 30–60 s, (c) idle filtering read − cqlsh start-up ≤ 400 ms, (d) `warned` > 0 | `none` (alive); `MaxHeapSize` 33,285,996,544, `MaxDirectMemorySize` 16,642,998,272, G1, 32 GC threads; (a) 5,828 ok in 60 s = 97/s ✓; (b) 3,968 ✓ (stage 2: 3,968); (c) 1,045 / 675 ms − 697 ms ≤ 0 ✓; (d) **`warned` 0, no "breached limit" line**: the 4 × 1,024 × 125 KB = 512 MB window is below this heap's per-IP reserve (heap/40 = 794 MiB; K max 508 MB), so the refused path cannot be reached at *N* = 4 — a budget effect, not a data-shape one; stage 2's rule changes *R* only on (a)/(b)/(c), so **R = 200,000 stays**; QM 4,096 = *N*·*W*; histograms 0.43–0.47 s |
| real instcheck IC-2 (default budget, *N* = 40, 4 JVMs, 60 s; not a reading) | — | same pipeline | valid, alive; client RSS per JVM; histogram duration | `none` (alive at 60 s); K max 832,074,072 B ≤ E + 1 MiB = 833,198,489 ✓; 1 "breached limit" line; `RequestDiscarded` 0; NTR pending ≤ 40,832; QM 40,960 (21 s) → **135,272 (50.6 s)** (§4 note); histograms 0.67 / 2.68 s; STW max60 0.06; client RSS ≤ 1.47 GiB per JVM; victim scope ≤ 35.3 GB; leftovers clean |

Frozen harness (pc89 copies identical; `md5sum` per run in `harness-md5.txt`): `node.py` `e3bdd890ad17…c5a8b`,
`clients.py` `3544834bb19d…43bd`, `b10d-run.py` `9b85976ab125…dd19`, `make-node-yaml.sh` `b9080fb23cc5…8a9b`, `kat.py`
`4924dfc07298…1e0f`, `KAHprof.java` `e886a5e35ed4…dc19`, `kat-hprof.sh` `58712b673ee7…6e1b`; stage 2's `NativeFlood.java`
`22d7bf081704…dd7c`, `Jmx.java` `6d482a067a4d…4b38`, `flood-logback.xml` `2505fa72d313…fc03` (= `harness/stage2-orig.sha256`).
measure-lib `jvm.py` `7905186297cf…ab287`, `JmxAttach.java` `1a1f993cd366…78ee`, `systems.json` `1c1b295a696…f6f5` (only
`leftovers` used). Fixes before the freeze (no reading existed): the client-presence check used `pgrep -f` inside `ssh`
and matched its own shell (stage 2's `C2-r1` artefact; now `/proc` argv[0]); the `rpc_address` read-back matched
`broadcast_rpc_address`; the session holder; the client host and dump directory (§3).

Run plan: `b10d-run.py run D-T-1 D-T 310 200000`, then `D-C-1 D-C 124 200000`, `D-T-2`, `D-T-3` (each 1,200 s), one at a
time, each started after the previous run's `DONE`, dump analysis and leftovers check.

## 8. Freeze

After §7.1 is filled: `sha256sum DESIGN.md` recorded in `run/design-freeze-sha256.txt`, RESULTS.md and `filing.json`;
read-only copy `DESIGN.FROZEN.md`. After a reading exists, a change to a rule, cap, script or mapping is an owner call
(frozen output kept beside the new one, listed in `filing.json` `owner_calls`).
