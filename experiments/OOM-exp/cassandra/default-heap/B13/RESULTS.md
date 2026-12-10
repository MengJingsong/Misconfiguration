# B13 at the shipped default heap (A17, W1) — results

| Field | Value |
|---|---|
| Case | B13 — [case file](../../cases/networking_cache_size--v5-stalled-client-frame-overflow/networking_cache_size--v5-stalled-client-frame-overflow.md) (protocol-v5 stalled client, response frames in the `networking` pool's unchecked overflow) |
| Node | `pc91` (`pc91.cloudlab.umass.edu`, x86_64, 32 cores, 128,850 MiB, kernel 5.15.0-203, OpenJDK 11.0.33); lock `jingsong-a17 B13` |
| Date | 2026-12-09 23:38 – 2026-12-10 ≈ 00:25 EST; runs 23:46:52 – 00:18:55 EST ([`run/queue.log`](run/queue.log)) |
| Budget resolved | **heap 31,744 MiB / direct 15,872 MiB** from the running JVM in every run: `-XX:MaxHeapSize=33285996544`, `-XX:MaxDirectMemorySize=16642998272`, `+UseG1GC` ([`run/DT-1/V-flags.txt`](run/DT-1/V-flags.txt), same in DT-2, DT-3, DC-1, IC-1); launch environment without `MAX_HEAP_SIZE`/`HEAP_NEWSIZE`/`MAX_DIRECT_MEMORY_SIZE` ([`run/DT-1/V-launch-env.txt`](run/DT-1/V-launch-env.txt)) |
| D-T | **3/3** JVM direct-buffer OOM (`NIO-NET`) at **285.3–285.5 s** |
| D-C | **0/1** (`NONE` through the 853 s cap; U_F flat at 8,637 MiB = 54 % of D) |
| Category | **yes** (`verdict.py`: [`run/verdict.json`](run/verdict.json)) |
| Frozen design sha256 | `4de04db786a87192d59468bd52fbcde2f5dc8930d4401705e1de7f0eea6f808b` ([`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), [`run/design-freeze-sha256.txt`](run/design-freeze-sha256.txt)); no amendment, no owner call |

Design: [`DESIGN.md`](DESIGN.md). Harness: [`harness/`](harness/) (stage-2 copies in `harness/stage2-orig/`). Excerpts: [`run/`](run/).
Full run data: `pc91:/mydata/jingsong-oom/a17-B13/runs/<run>/` (13 MB; `samples.csv`, gc, launch and debug logs gzipped there —
`gunzip` `samples.csv` before re-running `b13peaks.py`).

## Per-run table

U_F = JDK direct `MemoryUsed` peak − idle median; K = `networking` `Size − OverflowSize`; produced = ΔBytesSent / 3,670,300;
t = seconds after `LOAD_START`. Sources: each run's `readings.json`, `args.txt`, `hist-at-oom-select.txt`, `forced-heap-oom.txt`,
`gc-pauses.txt`, `probe.csv` under `run/<run>/`.

| Run | R/conn (sent) | Class | t endpoint | Idle direct | U_F peak | K peak | Overflow peak | Last sample: `MemoryUsed`/D (`UsedSize`/D) | Produced | Σ Send-Q | ΔU_N peak | Heap after young GC before t | Histogram at OOM: `ChannelOutboundBuffer$Entry` / `BufferPoolAllocator$Wrapped` / `DirectByteBuffer$Deallocator` | After endpoint | Probe ok/timeout/err (load → endpoint; after) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DT-1 | 620 (4,768) | **NIO-NET** | **285.5** | 49.5 | 15,822.5 | 128.0 | 15,704.4 | 1.000 (0.997) | 4,576 | 38.7 | 288 | 130–169 MiB | 131,142 / 131,142 / 128,679 | forced heap OOM (`ReadStage-3`) +2.5 s, JVM gone +12.1 s; 18 "A task raised" | 282/2/0; 0/5/6 |
| DC-1 | 155 (2,480, `SENT_ALL` 155.0 s) | `NONE` | — (cap 853 s) | 57.5 | 8,636.7 | 128.0 during load (one 140.1 read after the clients closed, non-atomic gauges) | 8,515.7 | 0.548 at peak (flat 8,694.1 MiB from ≤ 180 s to 840 s) | 2,480 | 38.7 | 208 | 115–121 MiB | — | alive; `jvm.py direct` at window end 9,116,472,266 B, 69,159 buffers | 854/0/0 |
| DT-2 | 620 (4,816) | **NIO-NET** | **285.3** | 57.5 | 15,814.5 | 128.0 | 15,698.9 | 1.000 (0.997) | 4,638 | 38.7 | 528 | 140–152 MiB | 131,076 / 131,077 / 128,615 | forced heap OOM (`ReadStage-27`) +5.9 s, gone +16.1 s; 39 | 282/2/0; 0/6/7 |
| DT-3 | 620 (4,768) | **NIO-NET** | **285.5** | 57.5 | 15,814.5 | 128.0 | 15,696.1 | 1.000 (0.997) | 4,565 | 38.7 | 288 | 138–149 MiB | 131,076 / 131,076 / 128,614 | forced heap OOM (`ReadStage-7`) +2.8 s, gone +12.1 s; 24 | 282/2/0; 0/5/6 |

All four: `RequestsSize` 0.0 MiB, `TimedOutBeforeProcessing` 0, no `oom_kill` in the scope (`cg.csv` max 0), `chunk-cache`
`Size` ≤ 16 MiB, Σ client Recv-Q 1.2 MiB, "Maximum memory usage reached (128.000MiB) for networking buffer pool" logged
([`run/DT-1/max-usage-lines.txt`](run/DT-1/max-usage-lines.txt)). Trajectory (`samples-every5s.csv`): direct `MemoryUsed`
3,366 / 6,726 / 10,086 / 13,447 / 15,688 MiB at 60 / 120 / 180 / 240 / 280 s in DT-1 (≈ 56 MiB/s, as stage 2), and the same
±25 MiB in DT-2, DT-3 and DC-1 up to DC-1's 155 s stop.

**First error, all three D-T runs** ([`run/DT-1/first-oom.txt`](run/DT-1/first-oom.txt), DT-2, DT-3):
`WARN [epollEventLoopGroup-5-{3,4,11}] AbstractEventExecutor.java:168 - A task raised an exception. Task:
org.apache.cassandra.transport.Flusher$ImmediateFlusher` / `java.lang.OutOfMemoryError: Direct buffer memory` at
`Bits.reserveMemory:175` ← `ByteBuffer.allocateDirect` ← `BufferPool.allocate(BufferPool.java:238)` ← `LocalPool.get:923` ←
`FrameEncoder$Payload.<init>:64` ← `FrameEncoderCrc` ← `Flusher.flushLargeMessage:173` ← `processFramedResponse:154` — the
stage-2 stack. Then a `ReadStage` read (`ThreadLocalReadAheadBuffer.getBlock` → `BufferType.allocate`, the probe's
`system.local` read) failed to reserve direct memory → `JVMStabilityInspector` "Force heap space OutOfMemoryError in the
presence of … Direct buffer memory" ([`run/DT-1/forced-heap-oom.txt`](run/DT-1/forced-heap-oom.txt)) → `kill -9`. NMT at the
OOM: Other committed 16,515,248–16,548,014 KB (JDK direct 15,872 MiB + Netty) ([`run/DT-1/nmt-at-oom.txt`](run/DT-1/nmt-at-oom.txt)).

## V-items met at this budget

| | Met | Evidence |
|---|---|---|
| V1 Repetition | yes | DT-1..3 `NIO-NET` 3/3 from clean lifetimes, 285.3–285.5 s ([`run/verdict.json`](run/verdict.json)) |
| V2 Matched control (single, per A17 brief) | yes, 0/1 | DC-1: same build, budget, data, connections, pacing, stall, instruments; a quarter of the requests (155/conn); U_F 8,637 MiB = 54 % of D (margin 45 %), K = 128 MiB, no OOM in 853 s, probe 854/854 ([`run/DC-1/readings.json`](run/DC-1/readings.json)). Stage 2's ×3 control was at 2 GiB |
| V3 Measurement | yes | U_F (JDK `java.nio` direct `MemoryUsed`, independent of the pool) 15,815–15,823 MiB ≫ C = 128 MiB; K = 128 MiB ≤ C; histogram counts match the held frames (≈ 4,520 held responses × 29 frames ≈ 131,000 `Entry`/`Wrapped`; 128,615–128,679 `DirectByteBuffer$Deallocator`, slightly more than the ≈ 125,600 overflow frames that `OverflowSize` 15,700 MiB / 131,070 B gives; the ≈ 3,000 extra were not explained, stage 2 at 2 GiB had 15,048 against ≈ 14,990) |
| V4 Intervention | not part of this arm | stage 2's `I_r2`–`I_r4` (2 GiB) stand; not re-run (A17 brief) |
| V5 Initiating failure | yes | first error and stack above; `jcmd GC.class_histogram` taken ≈ 1 s after the first OOM line in each run ([`run/DT-1/hist-at-oom-head.txt`](run/DT-1/hist-at-oom-head.txt), DT-2, DT-3); no heap dump (design §2) |
| V6 Default constraints | yes | yaml diff = environment keys only ([`run/DT-1/V-yaml.diff`](run/DT-1/V-yaml.diff)); `cassandra-env.sh` diff = JMX port only, both `jvm*-server.options` identical ([`run/DT-1/V-env.diff`](run/DT-1/V-env.diff)); `networking_cache_size=null`, `file_cache_enabled=false`, `native_transport_max_threads=128` ([`run/DT-1/V-nodeconf.txt`](run/DT-1/V-nodeconf.txt)); "128.000MiB for networking" resolved at the 31,744 MiB heap ([`run/DT-1/V-bufferpool.txt`](run/DT-1/V-bufferpool.txt)) |
| V7 Acceptable budget | yes | the budget is the shipped default itself as resolved by `cassandra-env.sh` on a 125 GiB node (flags above) |

## What differs from stage 2's reading at the lower budget

- **Nothing in the mechanism.** Same first error and stack, same K = 128 MiB (`networking_cache_size` resolves to
  min(128 MiB, heap/16) = 128 MiB at both heaps), same 56 MiB/s growth, same exit path (`ReadStage` direct allocation →
  forced heap OOM → `kill -9`). Time to endpoint = D / 56 MiB/s: stage 2 heap 2 GiB / D 2,048 MiB 37.7–38.2 s; heap 2 GiB /
  D 15,872 MiB (`BA_r1`) 286.0 s; here heap 31,744 MiB / D 15,872 MiB **285.3–285.5 s** — the heap size does not move it.
- Holder counts scale with D: `ChannelOutboundBuffer$Entry` 16,545–16,547 at D 2,048 → 131,076–131,142 here (×7.9 for D ×7.75).
- The 15× larger heap plays no part: heap after young GC stayed 115–169 MiB in every run (`gc-pauses.txt`); sampled heap
  "peaks" of 15.9 GiB before the endpoint are eden filling before a young GC, and the later 16.5–24.9 GiB are
  `JVMStabilityInspector`'s forced heap OOM filling the heap after the direct OOM (DT-1 `gc-pauses.txt`: "Pause Full (G1
  Humongous Allocation) 16539M->16536M" after the "Pause Full (System.gc()) 6697M->122M" of `Bits.reserveMemory`).
- Process exit 12.1–16.1 s after the first OOM line (stage 2 at 2 GiB: 4.9–8.9 s; `BA_r1` 13.7 s); the probe failed from the
  endpoint on in every run, as in stage 2.
- Machine: x86_64 `pc91` instead of aarch64 `ms0617`; Σ Send-Q 38.7 MiB in both.

## Lessons

- At the shipped default budget a Cassandra JVM reaches ≈ 48 GiB (31 GiB pre-touched heap + 15.5 GiB direct): stage 2's
  48 GiB safety scope would have been binding; this arm used 80 GiB and a `MemAvailable` ≥ 60 GiB preflight.
- pc91 has no user linger; a `systemd-run --user` scope started from an ssh session can die with the session. A system scope
  via `sudo systemd-run --scope --uid` worked.
- Log time zones differ between nodes (stage 2 assumed UTC); `b13peaks.py` now calibrates the offset per run from the
  "Starting listening" line (0 h on pc91).
- Heap readings after a direct OOM include `JVMStabilityInspector`'s deliberate heap fill; report heap after GC before the
  endpoint.

## What was not run

Nothing planned was skipped (4/4 runs, one pre-freeze instcheck `IC-1`, not a reading). No intervention arm and no extra
control runs (outside the A17 brief).
