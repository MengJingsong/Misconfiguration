# R13 at the shipped default heap (A11 batch B, W1) — design

*Written 2026-12-17 22:45–23:30 EST by a fresh worker (did not design, run or analyse R13's stage 2 or 3-b). Node `pc82`
(`node1.jason92-326665`, 2 × Xeon E5-2660 v2 @ 2.2 GHz, 40 logical CPUs, 2 NUMA nodes, 125 GiB RAM, 8 GiB swap,
`/mydata` 650 GiB free, `/dev/shm` 63 GiB), OpenJDK 11.0.33 (full JDK: `jcmd`/`javac` on PATH are JDK 11), Python 3.10.12.
Lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 R13 (A11 default-heap batch B; node pc82; 2026-12-17T22:41:29-05:00)`
(checked 22:42; `run.sh` re-checks it before every run). Run data `pc82:/mydata/jingsong-oom/a11-R13/`. Final place of this
file: `experiments/OOM-exp/cassandra/default-heap/R13/`.*

Case file: [`../../cases/native_transport_max_request_data_in_flight--v5-tiny-value-batch-decode-expansion/native_transport_max_request_data_in_flight--v5-tiny-value-batch-decode-expansion.md`](../../cases/native_transport_max_request_data_in_flight--v5-tiny-value-batch-decode-expansion/native_transport_max_request_data_in_flight--v5-tiny-value-batch-decode-expansion.md)
(below `case`; stage 2 §2 design, §3 runs, §4 verdict), stage 3-b [`../../stage3b-client-trigger/R13.md`](../../stage3b-client-trigger/R13.md),
README [`../README.md`](../README.md). Input: the paper check `~/a11-batchB/paper-check/R13.md` (2026-12-17, no runs; below
`pc`). Shape follows [`../R22/DESIGN.md`](../R22/DESIGN.md) and [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md).

## 1. Question

Does R13's **verified test arm P** (stage 2 `P2-1..3`: a v5 two-partition LOGGED BATCH of 55,000 prepared INSERTs × 52
one-byte/int bound values, 15,785,009 B body, one batch outstanding per connection, one source address per connection,
shipped `AllowAllAuthenticator`) reach `java.lang.OutOfMemoryError: Java heap space` when the only changes are the budget
(Cassandra's shipped default on a 125 GiB node: `MAX_HEAP_SIZE` unset, so `cassandra-env.sh` resolves G1's
min(½ RAM, 31,744 MiB) heap and half of it as `MaxDirectMemorySize`) and the load scaled to that budget?

**The arm and the reading it comes from.** The index row (`_INDEX.md:133`, "fails 3/3 up to 8 GiB, 1/3 at 16 GiB") traces
to stage 2's verified arm P at 2 GiB (`case` §3.3 P2-1..3, heap OOM at +25.0, +23.2, +25.3 s) and its budget search P4/P8/P16
(same payload, N = 8 × heap GiB, `case:310-316`): 4 GiB 3/3, 8 GiB 3/3, 16 GiB OOM 1/3 + GC service loss 2/3
(`case:504-512`). The matched control is `Cp2-1..3` (64-blob body, `--last-delay 2`, 0/3, `case:495,498,501`). No run at
31,744 MiB exists (`case:219-220,588`; `pc` §1). Not re-run here: the intervention arm `IP2` (V4 is not re-checked at this
budget), `ICp2`, 3-b's login/pre-auth variants (the verified arm is stage 2's P with the shipped authenticator).

## 2. What is identical to stage 2's P / Cp

| Item | Stage 2 (`ms0604`, P2/Cp2 and P16) | Here (D-T, D-C, `pc82`) |
|---|---|---|
| Build | `ms0604:/mydata/s4/cassandra-base` 5.0.9, `cp -a` copy, no patch, no rebuild | `pc82:/mydata/s4/cassandra-base` 5.0.9, `cp -a` to `a11-R13/cassandra` (`diff -rq` empty; jar `apache-cassandra-5.0.9-SNAPSHOT.jar` sha256 `570b5249…0176e` = base); never `ant` |
| conf | shipped `conf/` unchanged: `cassandra.yaml` md5 `714ee9bf58b3bc1710377ac16bcbba03`, `jvm11-server.options` `fbad82a853f1b85aea0fa5ea34b6d1bf`, `cassandra-env.sh` `8be0588e87c594a03360751b1dbf4fbf` | the same three md5s on pc82 (checked 22:44; recorded per run in `conf-md5.txt`) |
| JVM / GC | OpenJDK 11.0.33, shipped G1 options (`G1HeapRegionSize=16m`, `G1NewSizePercent=50`, `AlwaysPreTouch`, shipped `HeapDumpOnOutOfMemoryError`, `OnOutOfMemoryError=kill -9 %p`, shipped GC log `-Xlog:gc=info,heap*=trace,…`, 10 × 10 MB) | same options file and log line; ParallelGCThreads/ConcGCThreads as `cassandra-env.sh` resolves from the CPU count (m400: 8; pc82: **40**, read in SH2-P's command line) |
| Capacity settings (V6) | all shipped defaults (`case` §2.3): in-flight global heap/10, per IP heap/40, receive queue 1 MiB, max message min(16 MiB, heap/10, heap/40) = 16 MiB, `batch_size_fail_threshold` 50 KiB, `max_mutation_size` 16 MiB, `native_transport_max_threads` 128, connection and rate limits off | same; the heap-derived ones move with the heap by themselves: global **3,328,599,654 B**, per IP **832,149,913 B** (read from JMX `StorageService` per run, `resolved.txt`) |
| Environment | single node on 127.0.0.1, client on the same host; `systemd-run --user --scope -p MemorySwapMax=0` (no `MemoryMax`), `ulimit -n 100000`, data/logs under the copied tree, `CASSANDRA_HEAPDUMP_DIR` = run dir | identical (`run.sh`; Linger is `yes` on pc82, so the scope needs no kept ssh session) |
| Payloads, client | `client.py`: P body 15,785,009 B (27,500/27,500 key offsets, 121 segments), Cp body 15,784,969 B (32/32), connection i binds `127.1.(i // 250).(1 + i % 250)`, STARTUP → PREPARE → closed loop, one batch outstanding, ≤ 8 connections per process; Cp with `--last-delay 2` (pre-registered pacing rule, `case:431-433`) | `client.py` byte-identical (sha256 `8890df2e…a7a8`); offline `--bodylen` on pc82: P 15,785,009 B 27,500/27,500, Cp 15,784,969 B 32/32, 121 segments each |
| Instruments | `monitor.sh` (JMX `Jmx.java` 5 s: `RequestsSize`, `PausedConnections`, memtables, MutationStage, NTR, direct, heap, write count/timeouts, networking pool; `Thread.print` → `threadcount.py` 5 s; `GC.heap_info` + RssAnon 3 s; df + client CPU 10 s), client per-second and per-response logs, GC log, `summarize.py`, `oomtime.py`, `stw.py` | byte-identical (`harness/stage2-orig.sha256`); additions in §5 |
| Endpoint definitions | heap OOM = `java.lang.OutOfMemoryError: Java heap space` (shipped kill follows); GC service loss = ≥ 90 % stop-the-world over ≥ 60 s without an OOM (`case:375-383`, P16-2/3) | identical (§6) |

## 3. The one change, and what had to follow from it

- **Budget (the change).** `run.sh … default …` runs `bin/cassandra` with `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`,
  `MAX_DIRECT_MEMORY_SIZE`, `JVM_OPTS` unset and passes no `-Xmx`/`-Xmn`/`-XX:MaxDirectMemorySize`. `run.sh` reads
  `jcmd VM.flags` after start and aborts the run (`DONE budget`) unless `MaxHeapSize=33285996544` (31,744 MiB) and
  `MaxDirectMemorySize=16642998272` (15,872 MiB); `verdict.py` marks such a run INVALID. On pc82 `free -g` = 125 GiB, so
  `cassandra-env.sh` gives min(½ × 125 GiB, 31,744 MiB) = 31,744 MiB (confirmed in the instcheck `IC_pre`, §7).
- **Heap dump off at the default budget (instrumentation, stage 2's own P16 precedent, `case:213-215`).**
  `JVM_EXTRA_OPTS=-XX:-HeapDumpOnOutOfMemoryError` (appended last by `cassandra-env.sh:307`; read back in `VM.flags`).
  Reason: a ≈ 33 GB dump takes minutes to write while the JVM keeps thrashing, and stage 2's Python dump tools need
  ≈ 10+ min per 2.4 GB (SH2-P), i.e. hours per 33 GB; the brief asks for a class histogram instead. V5 is taken from a
  live class histogram near failure and at the cap (§5) plus the GC log. The shipped `OnOutOfMemoryError=kill -9 %p` is kept,
  so a heap OOM still ends the node at once. The 2 GiB shakedown keeps the shipped dump (as stage 2's P2).
- **Platform (not a change of the arm; recorded).** Every stage-2 reading is aarch64 m400 (8 cores); pc82 is x86 with 40
  CPUs. Netty's event-loop group (`NativeTransportService.java:69`, 2 × cores) is therefore **80** decode threads here
  (16 on m400), GC threads 40 (8). No CPU pinning: a deployment on this node runs Cassandra on all its CPUs, and the
  thread counts are derived defaults, not settings. Pre-freeze shakedown `SH2-P` (§7) shows the mechanism on x86 at 2 GiB.
- **Paths.** `/mydata/jingsong-oom/a11-R13/{cassandra,harness,runs/<label>}`; `/mydata/s4/cassandra-base` only copied.

### 3.1 Load and cap scaling rule (written before the first default-budget run)

What in stage 2's verified arm depends on the heap H, and the rule here (H = 33,285,996,544 B = 31,744 MiB):

1. **Admitted requests A(H) = ⌊⌊H/10⌋ / charge⌋**, charge = body − 1 MiB = 15,785,009 − 1,048,576 = **14,736,433 B**
   (`case:199-207`; `DatabaseDescriptor.java:649-652`). Stage 2: A = 14 at 2 GiB (N = 16). Here ⌊H/10⌋ =
   3,328,599,654 B → **A = 225** (225 × 14,736,433 = 3,315,697,425 ≤ C < 226 × 14,736,433 = 3,330,433,858). Not set by
   me: it follows from the heap.
2. **Connections N = ⌈(16/14) × A(H)⌉ = ⌈257.14⌉ = 258**: the verified arm's margin over the admission threshold
   (N/A = 16/14 = 1.143, so the in-flight cap is full and a reserve of connections waits on it at every moment). One batch
   outstanding per connection, one source address per connection (127.1.0.1–127.1.0.250 and 127.1.1.1–127.1.1.8): the
   per-IP limit ⌊H/40⌋ = 832,149,913 B = 56 requests never binds, as in stage 2. ≤ 8 connections per client process ⇒
   **33 processes** (32 × 8 + 2).
   *Where I differ from the paper check:* `pc` §4 takes N = 8 × heap GiB = 248, stage 2's budget-search rule (N/A = 1.10
   at 4–16 GiB). The brief asks for the margin of the stage-2 failing arm; the verified arm is P2 (1.143). Both keep K at
   the cap; 258 vs 248 is +4 %.
3. **Cap (time).** Stage 2's verified hold was 180 s at 2 GiB (P4 240 s, P8 and P16 300 s; the 300 s hold cut P16-2/3
   in service loss, `case:511-512`). Stage 2's time to OOM grew ∝ H: scaling every failing stage-2 P run by
   31,744 MiB / its heap gives P2 23.2–25.3 s × 15.5 = 360–392 s, P4 56.5–88.3 s × 7.75 = 438–684 s, P8 128.3–210.8 s
   × 3.875 = 497–817 s, P16-1 ≈ 248 s × 1.94 = 481 s; the slowest is **817 s**. Cap **W_max = 1,800 s** of client hold
   (`client.py --hold-s 1800`, counted from all connections established) = ⌈2.2 × 817 s⌉ rounded up to 100 s: ≥ 2.2 × every
   scaled stage-2 OOM time (stage 2's own P8 hold was 1.42 × its slowest OOM) and 6 × the 300 s that cut P16 short.
   (Scaling the 180 s hold linearly, 180 × 15.5 = 2,790 s, would exceed the node-time budget for four runs; not used.)
   A run that reaches the cap without an OOM is a result ("no OOM within 1,800 s"), never re-run.
4. **D-C gets the same scaling:** Cp, N = 258, `--last-delay 2` (stage 2's pre-registered pacing, applied in all Cp2 runs),
   cap 1,800 s, dump off. Cp charge 14,736,393 B ⇒ also 225 admitted.
5. **Not scaled** (not heap-dependent): payloads, one outstanding batch per connection, per-connection queue 1 MiB,
   16 MiB message cap, the 128 NTR threads, `--last-delay 2`, the 20 s idle baseline, the SIGTERM → 60 s → SIGKILL stop.

### 3.2 Node budget (environment only)

Victim: heap 31 GiB pre-touched (`AlwaysPreTouch`) + direct (frames ≤ ≈ 225–258 × 15.8 MB ≈ 3.6–4.1 GB, networking pool
128 MiB) + metaspace/threads ≈ 1 GiB ⇒ RSS ≈ 36–37 GiB. Client: 33 processes, ≈ 48 MB per connection (`case:259-260`)
⇒ ≈ 12 GiB. Total ≈ 49 GiB of 125 GiB; no peers needed (single node, as stage 2). `/dev/shm` unused. Guard in `run.sh`:
MemAvailable < 8 GiB or `/mydata` < 6 GiB free ⇒ stop the client (recorded `guard`, the run then reads as alive/none).
pc82 checks before the first run (22:42): `ip_local_port_range` 32768–60999 (Ubuntu default), `ulimit -n` soft 1,024 /
hard 1,048,576 (`run.sh` raises it to 100,000 for the daemon as stage 2), no Java process of mine, ports 7000/7199/9042
free. Two old `bash -c until grep … jingsong-oom-hbase/B3 …` loops of another session (pids 1404822, 1419778, 8 days old)
and two listening ports 16505/16534 not owned by my processes: not mine, left alone, ignored in the leftover check.

## 4. Arms, order, predictions

Order (frozen, `harness/list-main.txt`): **D-T-1, D-C-1, D-T-2, D-T-3** (D-C after D-T-1, as the brief allows; interleaved
as stage 2's P2-1, Cp2-1, …). One Cassandra JVM at a time, each from a fresh `data/`/`logs/` and a fresh JVM. No re-run
to chase an OOM; an INVALID run (start, budget, connections, write path) may be re-run once as `<label>-rerun` with the
cause in RESULTS.md. Series deadline: no run starts after 04:15 EST (brief: stop at ≈ 6 h).

**Arithmetic at H = 31,744 MiB (stage 2 §2.4 redone; per-request heap from the P2-1 dump, `case:239-244`).**

| Quantity | Basis | Value |
|---|---|---|
| A (admitted), K at the cap | §3.1 | 225; K = 3,315,697,425 B (P) / 3,315,688,425 B (Cp) |
| decoded heap per P request | 205–239 MB (15.2 × body), + ≈ 132 MB when built on NTR | — |
| demand if every admitted P request is decoded | 225 × 205–239 MB | 46–54 GB = 1.4–1.6 × H (U/K ≈ 14–16) |
| at most mid-decode at once | 80 event loops (2 × 40 CPUs) × ≤ 239 MB | ≤ 19 GB = 0.57 H |
| decoded requests outside the loops | ≤ 225 − 80 = 145 waiting for / on 128 NTR threads | ≤ 145 × (205–371) MB = 30–54 GB |
| Cp demand | 225 × 15.8 MB decoded (1.0 × body) + baseline | ≈ 3.6 GB + < 0.5 GB ≈ 13 % of H |
| U_max/H | `pc` §2 | 1.4–2.5 at every heap: no heap-independent bound caps U below H (`pc` §3, checked against `case:239-260`) |

| Arm | Runs | Predicted endpoint | Reason | Predicted readings |
|---|---|---|---|---|
| **D-T** | 3 | **heap full in 3/3, ending as heap OOM or GC service loss; per run P(OOM) ≈ ⅓–½**, central category **mixed / conditional** (≈ 0.6), `no – service loss only` ≈ 0.3, `yes` ≈ 0.1 | no fixed bound holds U below H (U demand 1.4–1.6 H); but stage 2 already tipped at 16 GiB (1/3 OOM, 2/3 service loss) because more admitted requests finish decode and wait in the build, so each Full GC frees completed requests' garbage; at 31 GiB A = 225 > 128 NTR threads and Full GCs are longer (both favour the stall). Pushing the other way: 80 event loops here (16 on m400) keep more requests mid-decode at once — the holder that failed 3/3 at 2–8 GiB — and SH2-P failed faster on x86 (+15 s vs +23–25 s) | K at the cap (225 × 14,736,433 B) from the first seconds (JMX may fall silent under thrash; then K_client = min(sent_first, 225) × charge); 0 `Batch too large` before the heap fills; first Full GC with ≥ 90 % of the heap after it at +60–300 s; heap after Full GC ≥ 30.5 GiB from then on; STW60 ≥ 0.9 from shortly after; OOM, if any, at +300–1,200 s; near-fail live histogram: decoded-request classes (HeapByteBuffer + Object[] + ArrayList + MD5Digest) ≥ 50 % (with byte[] ≥ 90 %), `Envelope` ≤ 225, `Mutation` small; Thread.print: up to 80 loops in `BatchMessage$1.decode` and tens of NTR threads in `BatchMessage.execute`; direct ≤ 5 GiB; RssAnon ≤ 37 GiB |
| **D-C** | 1 | **none** (alive at 1,800 s, STW60 < 0.9) | 225 decoded 15.8 MB requests ≈ 13 % of the heap; stage 2's Cp2 left ≤ 110 MiB after GC at 2 GiB | K at the cap in every answered sample; ≈ 225/2.15 s ≈ 100 responses/s, all `0x2200`; heap after GC ≤ 6 GiB; no Full GC except the baseline snapshot's; STW60 ≤ 0.2; direct churn high (overflow frames, Cp2 up to 1.4 GiB at 14 admitted): may approach the 15,872 MiB limit between young GCs and trigger `Bits.reserveMemory` System.gc(); a direct OOM would be the competing endpoint O8, recorded |

## 5. Instruments (U independent of K)

Stage 2's set unchanged (§2 table). **U:** heap after each Full GC and young GC (GC log; RssAnon 3 s; `GC.heap_info` 3 s),
the live class histograms below. **K:** JMX `Client.RequestsSize` (5 s; ≤ C by construction) and K_client from the client's
`sent_first` (stage 2's bound when JMX stops answering). Additions (none inside the load except the one near-fail
histogram):

- `gcpause.sh`: every 5 s, every `GC(n) Pause …` line and HeapDumper safepoint line of the rotating `gc.log*` goes into
  `gc.log.pauses` (sorted, unique). Reason: the shipped log (`heap*=trace`) wrote 4.6 MB for 83 GCs at 2 GiB (SH2-P);
  at 1,984 regions the 100 MB of rotation would overwrite early lines in a 30 min run. The analysis scripts glob
  `gc.log*`, so they read it, and dedupe by (GC id, kind).
- `nearfail.sh`: the first time a `Pause Full` leaves ≥ 90 % of `MaxHeapSize` (28,569 MiB at the default; 1,843 MiB at
  2 GiB), one **live class histogram** (`jcmd GC.class_histogram`: one more Full GC plus a heap walk) → `histo-near.txt`,
  trigger/end epochs in `histo-near.meta`. This is the V5 histogram "at or near failure"; perturbation: one Full GC + one
  heap-walk safepoint during the approach to the endpoint, in every arm that reaches the threshold (D-C should not).
- At the cap (alive runs only, after the client has stopped): `jvm.py proc` and `jvm.py direct`, then one live class
  histogram → `histo-end.txt` (V5 for a service-loss run; holder reading for D-C), then SIGTERM.
- `jvm.py snapshot` once after the DDL, before the 20 s baseline (forces ≤ 3 Full GCs on an idle node: baseline live heap,
  direct, RssAnon); `jvm.py leftovers` after each run (informational; final check at the end).
- `VM.flags` budget check; daemon-exit epoch (`daemon-exit-epoch`, 1 s polling) as the upper bound of the OOM time.
- Thread samples taken while the JVM is in back-to-back Full GCs come back empty (stage 2 note, `case:481-482`); they are
  not counted.

## 6. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`, `harness/histsum.py`)

Per run (`verdict.py run <dir> <P|Cp> <heap> <N>`, first rule that applies):
**INVALID** = `DONE` missing or `othernode`/`busy`/`resources`/`nostart`/`budget`; at the default budget `VM.flags` not
`MaxHeapSize=33285996544` and `MaxDirectMemorySize=16642998272`; fewer than N connections established; any `VOID` or
`0x1100 WriteTimeout` response or `ClientRequest Write` count > 1 (O6: the arm reached the write path).
**heap_OOM** = `java.lang.OutOfMemoryError: Java heap space` in `stdout.txt` or `system.log*`.
**OOM_other:vmlimit** = `Requested array size exceeds VM limit` (owner ruling 2026-12-10: recorded, **not** a heap OOM);
**OOM_other:direct** = `Direct buffer memory` / `OutOfDirectMemoryError` (competing endpoint, O8); **OOM_other:other**.
**dead_other** = daemon gone during the load without a banner. **service_loss** = alive at the cap, no banner, and
stop-the-world GC ≥ 90 % of some 60 s window of the load (pause lines once per (GC id, kind), clipped to the window,
windows from t0 in 1 s steps). **none** = alive at the cap otherwise.
t0 = the last client process's `# established` time. OOM time = the HeapDumper safepoint (2 GiB dump runs) else the last
timestamped `gc.log` line (no dump: the shipped `kill -9` follows the first OOME at once); `t_exit` = daemon gone (≤ 1 s
later). A run that OOMs after a service-loss window is heap_OOM, with the window noted.

**V5 holder** (`histsum.py`, on `histo-near.txt` / `histo-end.txt`): decoded-request classes as stage 2's dump reading
(`java.nio.HeapByteBuffer`, `[B`, `[Ljava.lang.Object;`, `java.util.ArrayList`, `MD5Digest`). A histogram cannot split
`byte[]` by length, so `share_lo` (without `[B`) and `share_hi` (all `[B`); holder "decoded requests" if share_lo ≥ 0.50,
"decoded requests (byte[] included)" if only share_hi ≥ 0.50, else "other"; a histogram without its `Total` line is NA.

**Category** (`verdict.py category`; D-C must be `none` to count as a clean control): D-T heap_OOM 3/3 and D-C none →
**`yes`**; D-T 0/3 heap OOM, all none, D-C none → **`no – survives`**; 0/3 heap OOM, all none/service_loss with ≥ 1
service_loss, D-C none → **`no – service loss only`**; anything else with 3 valid D-T and a valid D-C (1–2/3 OOM, any
OOM_other or dead_other, a D-C that is not none) → **`mixed / conditional`**; fewer valid runs → `incomplete`.

## 7. Analysis scripts at freeze

Stage 2's `client.py`, `monitor.sh`, `Jmx.java`, `threadcount.py`, `summarize.py`, `oomtime.py`, `stw.py`, `hprof-histo.py`,
`hprof_oome_thread.py` are byte-identical to the case folder's (`harness/stage2-orig.sha256`). Adapted: `run.sh`,
`series.sh` (paths, default-heap mode, nodump, added instruments, deadline). New: `gcpause.sh`, `nearfail.sh`, `verdict.py`,
`histsum.py`, `kat.py` (known answers for both), `excerpt.sh`, run lists `list-pre.txt`, `list-main.txt`.

### 7.1 Pre-freeze runs on pc82 (not readings; excerpts `run/SH2-P.txt`, `run/IC_pre.txt`, `run/IC_pre_Cp.txt`)

- **SH2-P — x86 shakedown of the verified test arm** (2 GiB set explicitly for this run only, P, N = 16, hold 180 s,
  shipped dump on; 20:47–20:51 MST): **heap OOM** (`java.lang.OutOfMemoryError: Java heap space`, dump, shipped
  `kill -9`), t_OOM **+15.4 s** (`oomtime.py`; HeapDumper entered +30.3 s; daemon gone +56.1 s), stage 2: +23.2–25.3 s.
  K = 206,310,062 B = 14 admitted (JMX, last answered sample at +1.9 s; K_client 14); 14 event loops in
  `BatchMessage$1.decode`, 0 NTR threads in `execute`; 0 `Batch too large`; write count 1, memtables 0; Full GCs leave
  2,014 MiB (of 2,048). OOME-initiating thread (`hprof_oome_thread.py`): **event loop**, `ByteBuffer.wrap` ←
  `CBUtil.readBoundValue:480` ← `readValueList:563` ← `BatchMessage$1.decode:71` ← `CQLMessageHandler.processRequest:390`
  (stage 2's P2-3/P4-2 stack). Dump (2,406,095,116 B, sha256 `4038e92b…`, deleted): `HeapByteBuffer` 24,234,291 /
  1,332,886,005 B, `byte[1]` 23,301,850, `Object[]` 227 MB, `ArrayList` 468,496, `MD5Digest` 466,066 (= 8.5 requests'
  worth), `Envelope` 14 ⇒ decoded-request classes 1,984 MB = **94.1 %** of 2,108 MB (stage 2 P2-1: 93.7 %). Near-fail live
  histogram (+4.6 s, 2.6 s long): share_lo 0.665, share_hi 0.978 → "decoded requests". **The mechanism reproduces on
  x86**, so the default-budget runs go ahead (brief).
- **IC_pre — instcheck at the default budget** (P, N = 8, hold 60 s, nodump): command line `-Xms31744M -Xmx31744M
  -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh`, `VM.flags` `MaxHeapSize=33285996544`,
  `InitialHeapSize` same, `MaxDirectMemorySize=16642998272`, `-XX:-HeapDumpOnOutOfMemoryError`, ParallelGCThreads 40;
  JMX resolved global **3,328,599,654** / per IP **832,149,913** (= ⌊H/10⌋, ⌊H/40⌋); `summarize.py`: admitted by limit
  **225**. Baseline live heap 66,433,128 B (`jvm.py snapshot`, 1.1 s); RssAnon 33.2 GiB at baseline, 33.9 GiB max.
  262 responses, all `0x2200`, latency 1.4–3.7 s (median 1.5 s; m400 N = 1: 3.6–9.2 s); K = 8 × 14,736,433 in every load
  sample; 8 NTR threads in `execute`/`getMutations`, ≤ 6 loops in decode; young-GC "after" up to 23,888 MiB (garbage of
  completed requests in old regions, as stage 2's SH-P), Full GCs leave ≤ 68 MiB; direct ≤ 717 MiB. GC log: 20 GCs wrote
  11.6 MB (rotated once), so `gc.log.pauses` is needed (199 lines kept).
- **IC_pre_Cp** (Cp, N = 8, `--last-delay 2`, 60 s, nodump): 224 responses, all `0x2200`, latency 2.03–2.17 s;
  K = 8 × 14,736,393 in the load samples; heap after GC ≤ 70 MiB; **direct `MemoryUsed` up to 3,424 MiB** with 8 admitted
  (≈ 29 × K; few GCs, so overflow frames wait for a collection). At 225 admitted the same churn would reach the
  15,872 MiB limit between collections, so `Bits.reserveMemory` will force System.gc() Full GCs in D-C (no
  `DisableExplicitGC` in the shipped options). **D-C prediction amended before the freeze** (no arm reading existed):
  D-C `none` ≈ 0.7; a `Direct buffer memory` OOM (O8, competing endpoint → `OOM_other:direct`, category mixed) ≈ 0.3;
  System.gc-driven Full GCs with a small live heap keep STW60 < 0.9. D-T is less exposed (P allocates heap fast, so young
  GCs come every few seconds; IC_pre direct ≤ 717 MiB).

### 7.2 Analysis scripts at freeze (2026-12-17 23:05 EST)

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `verdict.py run` (new) | `6d56769f4164e02674cfa4dc23e5835ef990b02a29ca03b505a3aa0627a60464` | `kat.py` 18 synthetic run folders: alive, young GCs only / 60 × 0.98 s Full GCs in 60 s / heap OOM without dump (last gc line +420.5, exit +421.2) / heap OOM with dump at 2 GiB (HeapDumper +25.0) / service loss then OOM / VM-limit banner / direct OOM in system.log / dead without banner / 15,872 MiB flags / no DONE / DONE `budget` / 6 of 8 connections in one process / a VOID response / write count 5 / NA and `ERR` JMX rows without any GC log / malformed and binary GC lines / pauses only in `gc.log.pauses` / control alive | none / service_loss (STW60 0.98) / heap_OOM 420.5, 421.2, last gc line / heap_OOM 25.0, HeapDumper / heap_OOM / OOM_other:vmlimit / OOM_other:direct / dead_other / INVALID ×6 / none / none / service_loss / none | 18/18 ✓ (`run/kat-prefreeze.txt` on pc82, `run/kat-prefreeze-local.txt` here) |
| `verdict.py category` | same | 3 OOM + C none / 3 none + C / SL, SL, none + C / OOM, SL, SL + C / 3 OOM + C OOM / 3 OOM + C SL / no C / an INVALID D-T / 3 VM-limit + C | yes / no – survives / no – service loss only / mixed ×3 / incomplete ×2 / mixed | 9/9 ✓ |
| `histsum.py` (new) | `ff69b46c48adcc96807a1553ade7296ded902ed26b37b1f6de816518306befdd` | synthetic JDK 11 histogram (stage 2's P2-1 class bytes) / cut before Total / empty / attach error / a 9 GB `String` holder / junk lines around a good histogram | share_lo 0.7492, share_hi 0.9615, decoded / NA ×3 / other / decoded | 6/6 ✓ (KAT total **33/33**) |
| real 2 GiB shakedown `SH2-P` | — | `verdict.py run … P 2G 16`, `histsum.py histo-near.txt` | heap_OOM; holder decoded | heap_OOM (t_oom +30.3 s HeapDumper basis; `oomtime.py` +15.4 s), K 206,310,062; share_lo 0.665 / share_hi 0.978, "decoded requests" ✓ |
| real instcheck `IC_pre` (default) | — | `verdict.py run … P default 8`, `histsum.py histo-end.txt` | valid, none; histogram valid; flags pass | none, STW60 0.045, flags 33,285,996,544 / 16,642,998,272, 8/8 established, write count 1; histo-end valid (72 MB, holder "other": no request in flight after the client stopped) ✓ |
| real instcheck `IC_pre_Cp` (default) | — | same, arm Cp | valid, none | none, 224 responses, K 117,891,144, STW60 0.0 ✓ |
| `summarize.py`, `oomtime.py`, `stw.py`, `threadcount.py`, `hprof-histo.py`, `hprof_oome_thread.py` (stage 2, unchanged) | see `harness/stage2-orig.sha256` | SH2-P (dump), IC_pre, IC_pre_Cp | stage 2's outputs, no crash | ✓ (SH2-P OOME thread and dump histogram above; IC summaries in `run/`) |

Other frozen harness hashes (`run/harness-freeze.sha256`, node copy identical, `run/harness-freeze-node.sha256`):
`run.sh` `8271a7f2…dfaa`, `series.sh` `053364b8…1155`, `gcpause.sh` `3763fc5b…971b`, `nearfail.sh` `4e732181…49da`,
`excerpt.sh` `0c794799…029a`, `kat.py` `7f51059d…cbc8`, `list-main.txt` `740b56e2…ec360`; measure-lib `jvm.py`
`7905186297cf…ab287`, `JmxAttach.java` `1a1f993c…78ee`, `systems.json` `1c1b295a…f6f5`.

Fixes before the freeze (no arm reading existed): `series.sh` gained the per-run `verdict.py`/`histsum.py` calls after
IC_pre; copying it onto the node while the IC_pre_Cp series was running broke that running bash (it read the new
file at the old offset: "rr: command not found" after the run had finished; the run itself completed, its post-analysis
was run by hand). Lesson: never overwrite a script a running `bash` is reading; the frozen files are not changed again.

**Instcheck vs §4:** the D-T predictions were not changed after SH2-P/IC_pre; the D-C direct-memory risk was added after
IC_pre_Cp (above). Run plan: `setsid nohup bash harness/series.sh harness/list-main.txt 1797585300` (deadline 04:15 EST:
no run starts later).

## 8. Freeze

After §7.2 is filled: `sha256sum DESIGN.md` recorded in `run/design.sha256`, RESULTS.md and `filing.json`; read-only
copy `DESIGN.FROZEN.md`. After a reading exists, a change to a rule, cap, script or mapping is an owner call (frozen
output kept beside the new one, listed in `filing.json` `owner_calls`).
