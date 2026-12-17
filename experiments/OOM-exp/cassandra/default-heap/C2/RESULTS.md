# C2 at the shipped default budget (A11 batch A1, W1) — results

| Field | Value |
|---|---|
| Case | C2 — [case file](../../cases/convergence/coordinator_read_size_fail_threshold-concurrent-reads/coordinator_read_size_fail_threshold--concurrent-reads.md), condition **S-A** (shipped defaults, read thresholds off; 64 v4 connections, 3.5 MiB single-partition reads, each socket drained at 2 MiB/s; encoded responses wait in Netty pooled direct memory) |
| Node | `pc89` (2 × Xeon E5-2667 v2, 32 logical CPUs, 128,850 MiB, kernel 5.15.0-203, OpenJDK 11.0.33.1 JRE, JDK 8 `jcmd`); lock `jingsong-a11 C2` (checked before every lifetime, untouched) |
| Date | 2026-12-17, 09:31–10:10 EST; instchecks 09:38–09:43, frozen 09:45, runs 09:45:56–09:59:18 EST ([`run/queue.log`](run/queue.log)) |
| Budget resolved | **heap 31,744 MiB / direct 15,872 MiB** from the running JVM in every run: `MaxHeapSize = 33285996544`, `MaxDirectMemorySize = 16642998272`, `UseG1GC = true` ([`run/DT-1/V-flags.txt`](run/DT-1/V-flags.txt), same in DT-2, DT-3, DC-1, IC-1, IC-2); launch environment without `MAX_HEAP_SIZE`/`HEAP_NEWSIZE`/`MAX_DIRECT_MEMORY_SIZE` ([`run/DT-1/V-launch-env.txt`](run/DT-1/V-launch-env.txt)); Netty counter `max: 16642998272` in every OOM line |
| D-T | **3/3** Netty `OutOfDirectMemoryError` in `Message.encode` (`NETTY-ENC`) at **24.8–24.9 s** after load start, 4,096 outstanding reads |
| D-C | **0/1** (`NONE` through 240 s of load + 25 s; 512 outstanding, NMT *Other* 3.1–3.8 GiB = ≤ 24 % of D, 8,704 responses, 0 errors) |
| Category | **yes** (`verdict.py`: [`run/verdict.json`](run/verdict.json)) |
| Frozen design sha256 | `6142179ed809460e8b9d9f226768189be0ef6f62ce7f6cf7f053432afe24f4f5` ([`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), [`run/design-freeze-sha256.txt`](run/design-freeze-sha256.txt)); no amendment, no owner call |

Design: [`DESIGN.md`](DESIGN.md). Harness: [`harness/`](harness/) (stage-2 originals in `harness/stage2-orig/`; sha256 in
[`run/harness-sha256.txt`](run/harness-sha256.txt), identical on the node). Excerpts: [`run/`](run/). Full run data:
`pc89:/mydata/jingsong-oom/a11-C2/runs/<run>/` (47 MB; `system.log`, `debug.log`, `gc.log`, `stdout.log`, full histograms,
`samples.csv`, `nmt.csv` gzipped there).

## Scaling used (frozen before the first run, DESIGN §4)

Every stage-2 S-A quantity sized to the direct limit × f = 15,872 / 3,982 = 3.986, rounded up per connection:
outstanding per connection 16 → **64** (4,096 total), step time 120 → 479 s, cap 150 → 598 s; control M-S-A 2 → **8** per
connection (512), 60 → 240 s, cap 70 → 280 s. Connections (64), drain (2,048 KiB/s each), page (3.5 MiB) and data
unchanged. The 4,096 were sent as four stage-2-sized bursts of 1,024 at 0/8/16/24 s (`16:8,32:8,48:8,64:455`) so no
request could exceed the 12 s queue age (`Dispatcher.java:364-368`); the control as one burst, as M-S-A.

## Per-run table

t = seconds after `LOAD_START` (written by `arm.sh` just before `slowread.py`; its connections were ready ≈ 0.1 s later and
its steps run from there). NMT *Other* (committed) = Netty no-cleaner chunks + JDK direct + other; base = median of the
12 s before load. Sources: each run's [`readings.json`](run/DT-1/readings.json), `first-oom.txt`, `hist-at-oom-select.txt`,
`heaputils-hist-select.txt`, `nmt-at-oom.txt`, `forced-heap-oom.txt`, `gcwin.txt`, `client.csv`, `ctl.out` under `run/<run>/`.

| Run | Outstanding (sent) | Class | t endpoint | First error thread | Netty used / max (B) | NMT *Other* base → last before endpoint (t) | at OOM (`nmt-at-oom.txt`) | Held responses at t = 24.0 s (NTR completed − 64 STARTUP − client responses) | Histogram at failure: `PoolChunk` / `ChannelOutboundBuffer$Entry` | Heap old post-GC max / heap used max | max STW per 60 s | Client responses before endpoint, errors | After endpoint |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DT-1 | 4,096 | **NETTY-ENC** | **24.9** | `Native-Transport-Requests-144` | 16,642,998,272 / 16,642,998,272 | 722 → 13,909 MiB (23.8 s) | 15,925 MiB | 3,008 (4.38 MiB each) | **992 / 7,576** | 120 MiB / 14,457 MiB (eden) | 1 % | 832, 0 | 623 OOM lines; HeapUtils histogram, forced heap OOM +0.55 s, `kill -9`; JVM gone ≤ 11.7 s |
| DC-1 | 512 | `NONE` | — (load 240 s, window to 265 s) | — | — | 626 → 3,780 MiB peak (239 s); 3,076–3,780 during load, mean 3,277 (5–60 s) → 3,680 (180–240 s) | — | 448 | end (clients closed, after GC): 133 / 896 | 132 MiB / 18,964 MiB | 0 % | 8,704 (36.3/s), 0 | alive; stopped by the harness |
| DT-2 | 4,096 | **NETTY-ENC** | **24.8** | `Native-Transport-Requests-12` | same | 593 → 13,909 MiB (23.8 s) | 15,924 MiB | 3,008 (4.43) | **992 / 7,596** | 123 MiB / 15,243 MiB | 1 % | 832, 0 | 611 lines; forced heap OOM +0.59 s, `kill -9`; gone ≤ 11.8 s |
| DT-3 | 4,096 | **NETTY-ENC** | **24.9** | `Native-Transport-Requests-117` | same | 626 → 13,941 MiB (23.8 s) | 15,925 MiB | 3,008 (4.43) | **992 / 7,572** | 126 MiB / 14,721 MiB | 1 % | 832, 0 | 617 lines; forced heap OOM +0.52 s (`Native-Transport-Requests-6`), `kill -9`; gone ≤ 11.7 s |

All four: arm A confirmed per lifetime (pk 1000's oversize read returned 72 rows / 4,718,592 B, pk 0 56 rows / 3,670,016 B,
no warnings: [`run/DT-1/control-reads.txt`](run/DT-1/control-reads.txt)); 1 SSTable of 240,955,00x B live
(`tablestats.txt`; stage 2: 2 SSTables, 240,960,055 B — flush timing); 0 "timed out before it could start" lines and 0
client errors; no kernel OOM-kill (`oomkill.txt` empty); JDK `java.nio` direct ≤ 53 MiB throughout (the holder is Netty's
no-cleaner pool, invisible to that MBean). NMT *Other* trajectory in D-T (`nmt-rel.txt`): ≈ 5.0 / 9.1–9.5 / 13.0–13.7 GiB
after the 0 / 8 / 16 s steps, 15,924–15,925 MiB at 26 s (the limit + JDK direct) — identical ±70 MiB across the three runs.

**First error, all three D-T runs** ([`run/DT-1/first-oom.txt`](run/DT-1/first-oom.txt), DT-2, DT-3):
`ERROR [Native-Transport-Requests-144] … JVMStabilityInspector.java:70 - Exception in thread …` /
`org.apache.cassandra.transport.messages.ErrorMessage$WrappedException: io.netty.util.internal.OutOfDirectMemoryError: failed
to allocate 16777216 byte(s) of direct memory (used: 16642998272, max: 16642998272)` at `ErrorMessage.wrap:486` ←
`Message.encode:423` ← `PreV5Handlers$LegacyDispatchHandler.toFlushItem:95` ← `Dispatcher.processRequest:462`; cause
`PlatformDependent.incrementMemoryCounter:880` ← `allocateDirectNoCleaner:809` ← `PoolArena$DirectArena.newChunk:693` ←
… ← `Message.encode:367` — the stage-2 stack line for line (case file §3.3, and the 7,936 MiB run's `used = max` form). Then
`HeapUtils` logged the class histogram from the failing thread ([`run/DT-1/heaputils-hist-select.txt`](run/DT-1/heaputils-hist-select.txt):
992 `PoolChunk`, 7,576 `Entry`, the same as the watcher's `jcmd` histogram, done 0.4 s after the line), `JVMStabilityInspector`
"Force heap space OutOfMemoryError in the presence of" ([`run/DT-1/forced-heap-oom.txt`](run/DT-1/forced-heap-oom.txt)),
HotSpot `java.lang.OutOfMemoryError: Java heap space` → `kill -9` ([`run/DT-1/stdout-tail.txt`](run/DT-1/stdout-tail.txt)).
No VM-limit line in any run.

**Prediction check (DESIGN §5).** D-T: class, stack, `used = max = 16,642,998,272`, `PoolChunk` ≈ 990–1,060 (992), Entry
5,400–7,900 (7,572–7,596), time 15–35 s (24.8–24.9 s, 0.8 s into the fourth step), old post-GC ≤ 1 GiB (≤ 126 MiB), STW
≤ 10 % (1 %), 0 errors: all met. My threshold estimate R* ≈ 2,800–3,700 held responses was low: the counter filled with
≈ 3,600–3,800 held (3,008 at 24.0 s plus part of the fourth burst; ≈ 3.8 responses per 16 MiB chunk, stage 2 3.45–3.70),
still under the 3,968 packing bound, so the frozen 4,096 crossed it by ≈ 8–13 %, about the stage-2 margin (1,024 vs 851–906
held). D-C: NONE, 0 errors, STW 0 % as predicted; NMT *Other* rose to +3.15 GiB = 19.9 % of D, just above the predicted
14–19 % (per-held direct cost grows under churn: ≈ 4.2 MiB right after a burst, 5.8–7.0 MiB after minutes of closed-loop
refill; IC-2 and DC-1), with a slow drift (mean 3,277 → 3,680 MiB from the first to the last minute) — far from D.

## V-items met at this budget

| | Met | Evidence |
|---|---|---|
| V1 Repetition | yes | DT-1..3 `NETTY-ENC` 3/3 from clean lifetimes (fresh node dir, fresh data, fresh JVM), 24.8–24.9 s ([`run/verdict.json`](run/verdict.json)) |
| V2 Matched control (single, A11 brief) | yes, 0/1 | DC-1: same build, budget, data, connections, drain, client, instruments; stage-2 M-S-A scaled by the same rule (8 per connection = 1/8 of the test, as 2/16 in stage 2); no OOM, 8,704 responses (10.5 × D-T's 832 before failure) at the same drain-limited 36.3/s, NMT *Other* ≤ 24 % of D ([`run/DC-1/readings.json`](run/DC-1/readings.json), [`run/DC-1/client.csv`](run/DC-1/client.csv)). Stage 2's ×3 controls were at 3,982 MiB |
| V3 Measurement | yes | U (Netty counter) = 992 chunks × 16 MiB = the whole 15,872 MiB limit (OOM line; 992 `PoolChunk` in both histograms; NMT *Other* 15,924–15,925 MiB at failure), held by ≈ 3,600–3,800 outstanding responses; K per read = 3,670,016 value bytes (control reads), no per-query or aggregate control at defaults (`V-nodeconf.txt`). `ChannelOutboundBuffer$Entry` counts include Netty-recycled idle entries (896 with no client connected at DC-1's end, `hist-end-select.txt`), so they bound held responses (≤ 3,798) rather than count them |
| V4 Intervention | not part of this arm | stage 2's I-S-A (client cap 512, 0/3 at 3,982 MiB) stands; not re-run (A11 brief) |
| V5 Initiating failure | yes | first error and stack above; class histogram at failure from Cassandra's own `HeapUtils` (failing thread) and from the watcher (`jcmd`, done +0.4–0.6 s after the first OOM line, `oom-detect.txt`); no heap dump (design §2) |
| V6 Default constraints | yes | yaml diff = the five directories only ([`run/DT-1/V-yaml.diff`](run/DT-1/V-yaml.diff)); `cassandra-env.sh`, `jvm-server.options`, `jvm11-server.options` identical ([`run/DT-1/V-env.diff`](run/DT-1/V-env.diff) empty); resolved settings ([`run/DT-1/V-nodeconf.txt`](run/DT-1/V-nodeconf.txt)): `read_thresholds_enabled=false`, both read-size fail thresholds null, `native_transport_max_threads=128`, `concurrent_reads=32`, in-flight limits null (heap-derived), `native_transport_timeout=12s`, rate limiting off, connections −1, idle timeout 0 |
| V7 Acceptable budget | yes | the budget is the shipped default as `cassandra-env.sh` resolves it on a 125 GiB node (flags above) |

## What differs from stage 2's reading at the lower budget

- **Nothing in the mechanism.** Same first error, stack, thread pool and exit path (Netty counter full → `OutOfDirectMemoryError`
  in `Message.encode` → forced heap OOM → `kill -9`); the 8× larger heap than stage 2's 2 GiB (4× the auto 7,965 MiB) plays no
  part (old post-GC ≤ 126 MiB; the 14–19 GiB "heap used" peaks are eden before young GCs).
- **The load must scale with the direct limit, and nothing else does.** The counter's limit is `MaxDirectMemorySize`
  (`max: 16642998272`, 4.0 × stage 2's 4,175,429,632), so the failing outstanding count scales 4× (1,024 → 4,096) while the
  connection count, drain and page stay. The unscaled stage-2 load says nothing here: pre-freeze instcheck IC-2 (1,024
  outstanding, 30 s, not a reading) peaked at 6,277 MiB NMT *Other* (≈ 40 % of D) and survived ([`run/IC-2/readings.json`](run/IC-2/readings.json)).
- Holder counts ×4: 248 → 992 chunks; Entry 1,702–1,812 → 7,572–7,596; responses per chunk 3.45–3.65 → ≈ 3.8.
- Time to endpoint 24.8–24.9 s instead of +10–11 s: set by the stepped send (the fourth 1,024-burst at 24 s; OOM 0.8 s later),
  not by the budget. pc89 completes ≥ 500 reads+encodes/s (IC-2: a 1,024 burst done in < 2 s) against ≈ 176–300/s on apt140,
  so the 12 s queue age never bound (0 timeouts); the paper check's ≈ 2,100-per-burst ceiling was apt140's rate.
- Client on the victim node over loopback (as 3-b) instead of a second host; 1 SSTable instead of 2 (flush timing); x86_64
  pc89 with 64 Netty direct arenas (2 × 32 CPUs) instead of apt140's 32.
- **Correction to the case file:** it calls 7,936 MiB "the largest direct limit `cassandra-env.sh` can resolve" (§1.4, §3.2,
  also 3-b); under the shipped G1 it resolves 15,872 MiB on any node with ≥ 62 GiB RAM, and the S-A endpoint holds there too.

## Where I disagree with the paper check

- It proposed 64 × 80 = 5,120 outstanding (1.4 × its threshold) and a control of 2,048 (the I-S cap × 4). The A11 brief asks
  for the stage-2 margin and the stage-2 matched control, so the frozen rule gave 4,096 and 512 (M-S-A × f). 4,096 sufficed
  3/3; the measured held count at failure (≈ 3,600–3,800) sits between its estimate (3,670) and the packing bound (3,968), so
  its "only 6 % margin" warning was about right, and a control of 2,048 (≈ 55 % of the held count) was not run.
- Its 12 s ceiling (≈ 2,100 responses per burst at 176/s) does not hold on pc89 (≥ 500/s); stepping cost nothing and removed
  the question.
- Its other numbers held: Netty counter limit = 15,872 MiB, `Dispatcher.java:364-368` 12 s check, no fixed bound below the
  limit, GC service loss not plausible (≤ 1 % STW), one node enough (victim RssAnon 32.4–43.4 GiB in the 10 s readings,
  `readings.csv`; `MemAvailable` 123 GiB before and after every lifetime, `args.txt`).

## Lessons

- Size a direct-endpoint load from the direct limit and the per-chunk packing bound (here ≤ 4 responses per 16 MiB chunk),
  not from the heap: the bound gives a threshold that cannot be undershot by fragmentation.
- Netty's per-held direct cost grows under closed-loop churn (≈ 4.2 → 5.8–7.0 MiB per held 3.5 MiB response over minutes;
  more arenas on bigger nodes); controls should be sized with that headroom.
- `ChannelOutboundBuffer$Entry` instances are recycled; a histogram count bounds, not measures, the pending writes.
- On pc89's JRE, `-Dcassandra.printHeapHistogramOnOutOfMemoryError=true` works (it falls back to JDK 8 `jcmd` on PATH) and
  gives the holder histogram from the failing thread before the forced heap OOM; `-XX:-HeapDumpOnOutOfMemoryError` avoids
  a 31 GiB dump and the JVM is gone ≈ 12 s after the first error. `c2peaks.py` looked for that histogram only in the first
  4,000 log lines after its header; ≈ 600 interleaved OOM stack traces pushed it further, so the frozen script used the
  watcher's histogram (identical counts in all three runs; recorded, not changed).

## What was not run

Nothing planned was skipped: 4/4 runs, first attempts, no reruns; two pre-freeze instchecks (IC-1: 64 outstanding; IC-2:
the unscaled stage-2 load), not readings. No intervention arm, no extra controls, no S-B/F arms, no auth variant (outside
the A11 brief).
