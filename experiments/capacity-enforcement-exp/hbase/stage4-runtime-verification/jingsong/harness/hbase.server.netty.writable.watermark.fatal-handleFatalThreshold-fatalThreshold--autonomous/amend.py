#!/usr/bin/env python3
"""Builds case-amended.md from case-as-filed.md by inserting the stage-4 audit amendments (A1-A10, 2026-12-08)
next to the text they change. Usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys

src, dst = sys.argv[1], sys.argv[2]
t = open(src).read()

INS = []  # (anchor, text inserted BEFORE the anchor)

INS.append(('**B2b. Knobs.**', """> **A1 (stage-4 audit, 2026-12-08) — environment and build (B2a, B3a).** Per-case copy of the pinned source made with
> `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/copy-source.sh pc75:<run>/src`, run folder
> `<run>` = `/mydata/jingsong-s4-hbase/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-run1/` on node `pc75`.
> No `mvn install` from the copy (the node's `~/.m2` already holds every `2.6.7` module from the node build; installing from a
> case copy is forbidden). Unit command, Maven online: `mvn -B -pl hbase-server test -Dtest=TestNettyFatalThresholdCap
> -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false` with the module's default
> `${hbase-surefire.argLine}` (-Xmx2200m, no -DargLine). The probe is `harness/TestNettyFatalThresholdCap.java`
> (MediumTests tag, JUnit 5), copied into the run copy only. The cluster tier copies the node's built distribution
> `/mydata/jingsong-s4-hbase/hbase-2.6.7` (the same 2.6.7 build with `-Dhadoop.profile=3.0`, environment.md §3) into
> `<run>/hbase` instead of rebuilding it (B3a's `mvn clean install`/assembly is replaced; same artefact).

"""))

INS.append(('**B2d. Observables and instruments.**', """> **A2 (2026-12-08) — call-queue length (B2c).** `FifoRpcScheduler(conf, 1)` takes its queue limit from
> `hbase.ipc.server.max.callqueue.length`, default `handlerCount × 10` = **10** (`FifoRpcScheduler.java:47-51`,
> `executeRpcCall` `:97-103`). With 128 calls sent at once, about 118 would be rejected with `CallQueueTooBigException`
> (`ServerRpcConnection.java:656-665`) and their small error responses would also enter the outbound buffer. The unit conf
> sets `hbase.ipc.server.max.callqueue.length = 1000`. A rejection is printed (`O49R`) and makes the arm invalid.
>
> **A3 (2026-12-08) — write gate (B2c).** With `valid-bp` (low = 1, high = 512 KiB) and `ignored` (high = 2 MiB) the
> writability handler turns `setAutoRead(false)` once pending > high (`NettyRpcServerChannelWritabilityHandler.java:107-110`),
> so the server could stop reading the remaining requests before pending reaches F: a race, not the traced check. In every
> arm the single handler's first write of a phase waits until every request of that phase has been dispatched (a dispatch
> counter in the test's `FifoRpcScheduler` subclass; phase = all N, or for `online` the first 32 and then all 128). Gate
> timeout 10 s → the arm is invalid. The writes themselves are unchanged (no flush).
>
> **A3b (2026-12-08) — client timeout (B2c), recorded only.** `TestProtobufRpcServiceImpl.newStub` passes `rpcTimeout = 0`
> to `createRpcChannel`, so `hbase.rpc.timeout = 5000` does not apply to the async stub's calls: in the arms that never close
> (`off`, `ignored`) the callbacks do not fire and the test ends the arm after the 30 s latch await (`latchDone=false`,
> recorded only). Nothing is banded on client callbacks.

"""))

INS.append(('**B2e. Procedure.**', """> **A4 (2026-12-08) — sampling without deadlock (B2d (1)).** `NettyServerCall.sendResponseIfReady` and
> `ServerCall.getResponse` are both `synchronized` on the call (`NettyServerCall.java:54-58`, `ServerCall.java:612`). The
> handler thread holds that lock while it waits for the event-loop sample, and the encoder calls `resp.getResponse()` on the
> event loop (`NettyRpcServerResponseEncoder.java:46-47`): a waiting sample deadlocks (seen in the pre-freeze instrument
> check, 2026-12-08, before any reading). The probe therefore writes a delegate `RpcResponse` whose `getResponse()` returns
> the `BufferChain` taken in the handler thread (the same object the encoder would get) and whose `done()` counts and then
> calls the call's `done()`. Bytes, message type and pipeline path are unchanged.
>
> **A5 (2026-12-08) — counter separation (B2d (2), B2h).** Every RPC server whose name does not start with `HMaster`,
> `master`, `HRegion` or `regionserver` shares one metrics source, context `IPC`
> (`MetricsHBaseServerSourceFactory.java:48-55`, `MetricsHBaseServerSourceFactoryImpl.java:39-52`); distinct names do
> **not** separate the counters. The probe reads `maxOutboundBytesExceeded` after `server.start()` and again after the arm,
> and bands the **delta**.
>
> **A6 (2026-12-08) — added observables (B2d).** (5) `server.getWriteBufferFatalThreshold()` (the value stored at line 262,
> `NettyRpcServer.java:497-499`) at start and end of each arm: the effective F. (6) `doneCount`: `done()` calls on the
> written responses before `server.stop()` — direct evidence that the pending responses' buffers were handed back
> (`ServerCall.done()` `:161-170`), the real-resource side of the claim in this tier. (7) `online`: right after
> `onConfigurationChange`, before any further write, one event-loop probe of the channel's pending bytes and `isOpen()`.
> (8) per-arm marker lines `O49MARK start/end <label>` so log lines are attributed to an arm; every sample is printed
> `O49S <label> <i> <pending> <open>` and one summary line `O49U …` per arm. Instrument resolution: the operand is Netty's own
> byte count, exact to the byte; no heap reading is banded in this tier (the cluster tier carries the heap reading).
> Analysis script: `harness/analyze_unit.py` (frozen with this file; known-answer inputs in `harness/known-answer/`).

"""))

INS.append(('**B2g. Readings.**', """> **A6b (2026-12-08) — exact unit predictions and frozen bands (B2f).** R = `samples[0]`; from source the encoded response is
> 4 (frame length) + 3 (delimited `ResponseHeader` with call id < 128) + 65,543 (delimited `EchoResponseProto` of 65,536
> chars) = 65,550 B (`ServerCall.createHeaderAndMessageBytes`/`writeToCOS`), and `totalPendingWriteBytes()` adds Netty's
> per-entry overhead of 96 B to every queued message (`ChannelOutboundBuffer.addMessage`, `pendingSize = size +
> CHANNEL_OUTBOUND_BUFFER_ENTRY_OVERHEAD`, default 96; found when the pre-freeze instrument check read 65,646 against a first
> band of [65,500, 65,600] that left the overhead out — a source fact, applied before any run-1 reading): R = **65,646 B**
> per response in the operand; band R ∈ [65,600, 65,700]. Each open write adds one response:
> step ∈ [R, R + 2] (a call id ≥ 128 adds a varint byte). The closing write fails, and every call still queued after it is
> **skipped** because the connection is gone (`CallRunner.java:91-96`, `disconnectSince() ≥ 0`), so there is **no write
> and no sample after the closing one** (B2f's "samples from index 16 on are 0" becomes: exactly one 0 sample, the last).
> With k = the index of the first sample ≥ F (0-based):
>
> | label | effective F | samples | peak | counter Δ / close WARN | doneCount | open conns after |
> |---|---|---|---|---|---|---|
> | `off` | 0 | 128, increasing, no 0, all open | = samples[127] ∈ [128R, 128(R+2)] (8,402,688) | 0 / none | 0 | (recorded) |
> | `f1m` | 1,048,576 | k + 2 = 17 (k = 15), samples[16] = 0 and closed | samples[15] ∈ [F, F + R + 2] (16R = 1,050,336) | 1 / one WARN, X = peak, threshold = F | = nSamples (17) | 0 |
> | `f4m` | 4,194,304 | k + 2 = 66 (k = 64 − 1 = 63), last = 0 | ∈ [F, F + R + 2] (64R = 4,201,344) | 1 / X = peak | = nSamples | 0 |
> | `ignored` | 0 (line-254 WARN logged) | as `off` | as `off` | 0 / none | 0 | (recorded) |
> | `valid-bp` | 1,048,576 | as `f1m` | as `f1m` | 1 / X = peak | = nSamples | 0 |
> | `online` | 0 at start, 1,048,576 after the change ("Updated … fatal=1048576" logged) | 33: samples[0..31] open (phase 1, no cap), samples[32] = 0 (the **33rd** write, index 32, closes) | samples[31] ∈ [32R, 32(R+2)] (2,100,672) | 1 / X = peak | = nSamples (33) | 0 |
>
> plus, in `online`, the probe after the change: pending = samples[31] and channel open. Every arm: gate not timed out, no
> dispatch rejection, 128 dispatched, samples contiguous. Recorded only: client ok/err counts, `latchDone`, `writes`,
> open connections in `off`/`ignored`.

"""))

INS.append(('**B2h. Controls.**', """> **A6c (2026-12-08) — verdict mapping of the frozen script (B2g).** `Confirmed — caps`: every band above holds. `Refuted`:
> in a capped arm the peak is outside [F, F + R + 2], a write passes once pending ≥ F (a non-zero sample after k, or more than
> k + 2 samples), the counter Δ is not 1 or the WARN X ≠ peak, `doneCount` ≠ nSamples or a connection is left open after
> the close (the close does not release); or `ignored` is capped (row 4). `Not confirmed` (row 3): a validity band fails or
> the `off` control does not reach 128 samples / 128·R. `Partial`: only a non-core band misses (the effective-F reading at
> start of `online`, the online probe, the "Updated" log line). A5 supersedes B2h's "Distinct server names keep the counters
> separate".

"""))

INS.append(('**B3b. Knobs.**', """> **A1 (cluster part, 2026-12-08).** `$RUN` = the run folder above; the distribution is the copied node build
> (`<run>/hbase`), conf in `<run>/conf` (`HBASE_CONF_DIR`), logs `<run>/logs`, pids `<run>/pids`, data `<run>/data`,
> ZooKeeper `<run>/zk`, tmp `<run>/tmp`. `hbase-env.sh` of that conf dir gets the six exports of B3a (heap 2 GiB, direct
> 1 GiB, explicit; `HBASE_OPTS` unset → `bin/hbase` adds CMS on JDK 8). SSH to localhost fails on the nodes, so
> `start-hbase.sh`/`stop-hbase.sh` are replaced by `hbase-daemon.sh --config <run>/conf start zookeeper|master|regionserver`
> and `hbase master stop --shutDownCluster` + `hbase-daemon.sh stop zookeeper` (environment.md §4).

"""))

INS.append(('**B3d. Observables and instruments.**', """> **A8 (2026-12-08) — what the client does before STOP (B3c, B3f).** The pending bytes of the client channel rise whenever the
> server produces responses faster than the one client event loop consumes them, not only after STOP. With K = 256 Gets of
> 1 MiB in flight the steady state itself can push pending past 32 MiB or 128 MiB; the async client then reconnects and
> retries, so **more than one close per arm is possible** (before and after STOP). Predicted: counter Δ = the number of close
> WARN lines in the arm, ≥ 1 (B3f's "1" becomes "≥ 1, equal to the WARN count"); every WARN's X ∈ [F, F + R_MAX). After
> STOP the server answers the calls still queued on the current connection; if they reach F it closes again, otherwise the
> channel stays open with < F pending. A **discarded warm-up arm** (F = 0, K = 256, 10 s run, 20 s hold, then the client is
> killed) runs first so the 1 MiB block is cached, the ByteBuffAllocator pool is created (1920 buffers) and the JIT is warm;
> every baseline is taken after it.

"""))

INS.append(('**B3e. Procedure.**', """> **A7 (2026-12-08) — instruments (B3d).** (a) `ByteBuffAllocatorUsedBufferCount` is the number of pool buffers ever
> **created** (`ByteBuffAllocator.java:376-399`; it never decreases except in `clean()`), not the number in use: it cannot
> show a release and stays at 1920 after the first uncapped arm. It is **recorded only**. (b) The pool holds
> 1920 × 66,560 B = 121.9 MiB of direct buffers that are never returned to the OS (A4 of this file), so the first ≈ 120
> pending 1 MiB responses (16 buffers each) sit in pooled direct memory and only the rest on the heap: heap Δ alone cannot
> show a cap below ≈ 120 responses. The real-resource reading is therefore a **live class histogram** of the RS
> (`jcmd <pid> GC.run`, `GC.run_finalization`, `GC.run`, then `GC.class_histogram`, which forces a full GC: TLAB-free), before
> the client starts (baseline) and at STOP + 45 s: the live count of `org.apache.hadoop.hbase.ipc.NettyServerCall` (each held
> response is one call; resolution 1 call) and the `[B` bytes (Δ vs the baseline; heap-held responses are
> 16 × 66,560 = 1,064,960 B each). `jstat` heap sums are not used. (c) RS JMX (`sub=IPC`: `nettyMaxPendingOutboundBytes`,
> `nettyTotalPendingOutboundBytes`, `maxOutboundBytesExceeded`, `numOpenConnections`; `sub=Server`: the three
> `ByteBuffAllocator*` values) is polled **every 1 s** for the whole arm (`harness/jmxpoll.py`); gauges refresh at each metrics
> snapshot (≈ 10 s), so a stale value can only be an older true value. The counter Δ is the read after the arm minus the read
> before the histogram baseline. (d) The RS log is sliced per arm by line numbers; the close WARN gives X exactly.
> (e) The F = 0 arm (no change, so no "Updated" line) is confirmed from the RS `/conf` servlet. (f) Recorded only:
> `ss -tn` Send-Q at the read, client `ok`/`err` lines, `ByteBuffAllocator*` values, histogram `Total`, "Pool already reached"
> INFO lines. Analysis script: `harness/analyze_cluster.py`.

"""))

INS.append(('**B3f. Predictions**', """> **A10 (2026-12-08) — procedure as run (B3e).** `harness/cluster-run.sh`: `setup` (copy distribution, conf, compile the
> client against `hbase classpath`; run classpath prepends `lib/client-facing-thirdparty/log4j*.jar`), `start` (daemons,
> `create 't49','f'`, one 1 MiB put, `flush`), `run` = warm-up, then arms F = 0, 33,554,432, 134,217,728, 536,870,912 in that
> order, each: apply F online (`update_all_config` after editing `hbase-site.xml`; confirmed by the RS log line, or `/conf`
> for F = 0) → baseline histogram + JMX read → JMX poller on → client K = 256 → 10 s → `kill -STOP` → at STOP + 45 s JMX read,
> `ss`, histogram → at STOP + 60 s `kill -CONT`, `kill` (wait for the pid) → 15 s → JMX read, poller off, log slice. Then
> `stop`, check no JVM and no listener. A pre-freeze instrument check (`instcheck`: F = 0 and 16 MiB, K = 48, 8 s run, 20 s
> hold, read at + 12 s) runs on its own cluster, which is stopped and wiped before run 1.

"""))

INS.append(('**B3g. Readings.**', """> **A9 (2026-12-08) — frozen cluster bands (B3f).** R_MAX = 1,114,112 B (1 MiB value + < 64 KiB of key, codec and header;
> from source R ≈ 1,048,620 B). Bands at STOP + 45 s unless stated:
>
> | F | close WARN / counter Δ | JMX `nettyMaxPendingOutboundBytes` | live `NettyServerCall` | `[B` Δ vs baseline |
> |---|---|---|---|---|
> | 0 (positive control) | none / 0 | at the read ∈ [200 MiB, 272 MiB] | ≥ 190 | ≥ +48 MiB |
> | 32 MiB | ≥ 1, every X ∈ [F, F + R_MAX), threshold = F / Δ = WARN count | every 1 s sample and the read < F + R_MAX | ≤ ceil(F / 1 MiB) + 8 = 40 | ∈ [−20, +40] MiB |
> | 128 MiB | same | < F + R_MAX | ≤ 136 | ∈ [−20, +40] MiB |
> | 512 MiB | none / 0 | ∈ [200 MiB, 272 MiB] | ≥ 190 | ≥ +48 MiB |
>
> Derivations: K = 256 in flight minus ≤ ~15 responses in kernel buffers (`tcp_wmem` max 4 MiB, `tcp_rmem` max 6 MiB on the
> node) and in the client leaves ≥ 200 pending (upper bound 256 × R_MAX = 272 MiB). With ≥ 190 held calls and 120 of them in
> pooled direct buffers, ≥ 70 are on the heap: ≥ 71 MiB, minus a 20 MiB allowance for RS background allocation and
> histogram timing → ≥ +48 MiB. In capped arms at most ceil(F/R) responses can be held (+ 8 calls of allowance for meta or
> admin RPCs); at 32 MiB all fit in the pool (heap Δ ≈ 0), at 128 MiB at most 128 − 120 = 8 heap-held (≈ 8 MiB) → band
> [−20, +40] MiB (20 MiB noise allowance). Validity per arm: F confirmed, client in state T after STOP, client `ok` > 0
> before STOP, JMX readable (≥ 20 polls), both histograms with `[B` and `Total`. Verdict mapping of the frozen script:
> a validity band or an F = 0 band fails → **Not confirmed** (row 3); a capped arm's WARN/X or pending band fails →
> **Refuted** (row 2); a capped arm's call-count or `[B` band fails → **Refuted** (row 4: closes but memory stays high);
> only the counter-equals-WARN band or an F = 512 MiB band fails → **Partial**; all hold → **Confirmed — caps** (row 1).

"""))

for anchor, text in INS:
    n = t.count(anchor)
    assert n == 1, (anchor, n)
    t = t.replace(anchor, text + anchor)

# header note
t = t.replace('## A. Constraint trace', '> **Stage-4 audit amendments A1–A10 (2026-12-08)** are inserted below, next to the text they change '
              '(B2a–B2h, B3a–B3g). The as-filed text is kept unchanged.\n\n## A. Constraint trace', 1)
open(dst, 'w').write(t)
print('ok', len(t))
