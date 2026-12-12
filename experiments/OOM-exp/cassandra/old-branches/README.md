# U2 and B9 (path a) on Cassandra 4.0.21 and 4.1.12 (supplementary; owner-approved 2026-12-12)

*Session 2026-12-12 (Jingsong; a fresh worker that did not design or run U2's or B9's stage 2 or 3-b). Node `pc34` only,
lock `/mydata/s4/NODE-LOCK` (`jingsong-oldbranches U2 B9`); run data `pc34:/mydata/jingsong-oom/old-branches/`.
Template for design and write-up: [`../client-cert-tls/README.md`](../client-cert-tls/README.md).*

Cases: U2 [`../stage3b-client-trigger/U2.md`](../stage3b-client-trigger/U2.md) (stalled pre-STARTUP ≈ 16 MiB v4 frames,
one per connection → Netty `OutOfDirectMemoryError` → forced heap OOM → `kill -9`; case folder
[`../cases/native_transport_max_concurrent_connections--prelogin-frame-multiplicity/`](../cases/native_transport_max_concurrent_connections--prelogin-frame-multiplicity/));
B9 path (a) [`../stage3b-client-trigger/B9.md`](../stage3b-client-trigger/B9.md), run `HS-auto` (STARTUP → AUTHENTICATE
never answered, then a ≈ 15 MiB EXECUTE minus its last byte, silent). Both were shown on 5.0.9 only. Clients: the scrubbed
report scripts [`../../../../paper/upstream-report/drafts/attachments/cassandra-B9-U2/`](../../../../paper/upstream-report/drafts/attachments/cassandra-B9-U2/)
(README.txt steps 2 and 3), copied unchanged into [`harness/`](harness/) (same sha256). Harness: [`harness/`](harness/).

<!-- DESIGN START -->
## Design (frozen before the first counted run)

### 1. Question

Do the official, unmodified Apache Cassandra **4.0.21** and **4.1.12** binary distributions show the two pre-authentication
native-protocol-v4 failures shown on 5.0.9, with `PasswordAuthenticator` + `CassandraAuthorizer` and every other setting
shipped, at the shipped automatic heap/direct budget?
- **Path 1 (U2):** connections that send a v4 header declaring a 16,777,207-B body, then all but the last body byte, never
  send STARTUP and hold → each pins ≈ 16 MiB of Netty pooled direct memory (the decoder's cumulation buffer).
- **Path 2 (B9 path a):** connections that complete STARTUP → AUTHENTICATE, never answer, send a 15,728,684-B EXECUTE
  frame minus its last byte and stay silent.

### 2. Node, builds, JVM, budget

- `pc34` (`pc34.cloudlab.umass.edu`, x86_64, 40 cores, 251 GiB RAM, 8 GiB swap, kernel 5.15.0-203, Ubuntu 22.04.2,
  cgroup v2, Python 3.10.12). Checked idle before the lock (no `java`, load 0.00). No other node is touched.
- **Builds:** `apache-cassandra-4.0.21-bin.tar.gz` and `apache-cassandra-4.1.12-bin.tar.gz` from
  `archive.apache.org/dist/cassandra/<ver>/`; sha512 equal to the published `.sha512` (4.0.21 `4135fe43…1551ef`,
  4.1.12 `cea0acc8…e75dc8`). Unmodified. Both bundle `netty-all-4.1.58.Final` (default `maxOrder` 11 → 16 MiB chunks; no
  `io.netty.allocator.maxOrder` in the shipped options). Each lifetime runs in a fresh full copy of the distribution
  (`ctl.sh gen`, clean data); data, commit log, logs and heap dumps go to the shipped default places inside that copy.
- **JDK** (both already installed on pc34 from Ubuntu packages; nothing installed): **4.0.21 → OpenJDK 8u514**
  (`/usr/lib/jvm/java-8-openjdk-amd64`), as the brief asks. Note: 4.0's `NEWS.txt` (4.0.2) says "Full support for Java 11,
  it is not experimental anymore"; Java 8 is still a supported JVM for 4.0 and is what was asked. **4.1.12 → OpenJDK
  11.0.33.1** (`java-11-openjdk-amd64`): `bin/cassandra`/`cassandra-env.sh` accept 8 or 11 and prefer neither (they use
  `JAVA_HOME`/`PATH`); 4.1 `NEWS.txt` lists full Java 11 support. Selected by `JAVA_HOME` in `ctl.sh`.
- **Budget = shipped automatic:** `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE`, `JVM_EXTRA_OPTS`, `JVM_OPTS`
  unset. `cassandra-env.sh` (both versions) resolves max(min(½ RAM, 1 GiB), min(¼ RAM, 8 GiB)) = **heap 8,192 MiB**
  (`-Xms8192M -Xmx8192M -Xmn2048M`), and sets no `MaxDirectMemorySize`, so the JVM default applies = `Runtime.maxMemory()`
  = **8,375,238,656 B = 7,987.25 MiB** (CMS, `SurvivorRatio` 8: heap minus one 204.75-MiB survivor; read in the pilots
  from JMX `HeapMemoryUsage.max`; `VM.flags`: `MaxDirectMemorySize = 0` {default}). GC: the shipped **CMS**
  (`-XX:+UseConcMarkSweepGC` in both `jvm8-server.options` and `jvm11-server.options`), `+AlwaysPreTouch`. Shipped
  **`-XX:+HeapDumpOnOutOfMemoryError`** (`jvm-server.options`) and **`-XX:OnOutOfMemoryError=kill -9 %p`**
  (`cassandra-env.sh` `JVM_ON_OUT_OF_MEMORY_ERROR_OPT`, passed by `bin/cassandra`) are on in both; both are recorded from
  `/proc/<pid>/cmdline` every lifetime (`V-cmdline-oom.txt`). Heap dumps are measured and deleted. No JVM option is added.
  Launched with `TZ=UTC`, `ulimit -n 100000`, under a non-binding safety scope (`sudo systemd-run --scope`,
  `MemoryMax=200G`, `MemorySwapMax=0`).
- Netty pool arenas (4.1.58: min(2 × cores, maxMemory / 16 MiB / 6)) = min(80, 83) = **80**.

### 3. Settings (yaml diff = these two lines only, `V-yaml.diff`)

```
authenticator: PasswordAuthenticator     # was AllowAllAuthenticator
authorizer: CassandraAuthorizer          # was AllowAllAuthorizer
```
No environment-only key needed changing (cluster name, `listen_address`/`rpc_address` `localhost`, ports, directories
under the distribution copy are the shipped values). `cassandra-env.sh`, `jvm-server.options`, `jvm8-server.options`,
`jvm11-server.options`, `logback.xml` byte-identical to the shipped files (`V-env.diff`, every lifetime). Capacity settings
as shipped and read from the startup "Node configuration" line (`V-config.txt`): `native_transport_max_concurrent_connections`
−1, `…_per_ip` −1, idle timeout 0 (`native_transport_idle_timeout_in_ms=0` / `native_transport_idle_timeout=0ms`), max
frame 256 MiB (4.0.21, `native_transport_max_frame_size_in_mb=256`) / 16 MiB (4.1.12), receive queue 1 MiB;
4.1.12 `client_error_reporting_exclusions` empty, `native_transport_rate_limiting_enabled=false`.

### 4. Clients (Python stdlib only; the report's scripts unchanged)

- **Path 1 / U2 trigger** (`u2`): `prelogin_stall_client.py partial 127.0.0.1 9042 749 16777207 10 60` — 749 connections
  at 10/s from 127.0.0.1, each a 9-B v4 OPTIONS header (stream 1, body length 16,777,207) + 16,777,206 zero bytes, no
  STARTUP, hold 60 s, never the last byte. **749 = ⌈1.5 × D / 16 MiB⌉** (D / 16 MiB = 499.2; cap 1,120 not reached).
- **Path 1 control** (`u2ctl`): the same with **50** connections (≈ 800 MiB of D); the node must survive and the client
  must report `alive 50 closed 0`.
- **Path 2 / B9 (a)** (`b9`): `v4_frames_client.py half --mode exec --conns 749 --per-src 8 --senders 32 --hold 120
  --host 127.0.0.1` — per connection (source 127.0.1.x, 8 per address, 94 addresses) STARTUP v4 → AUTHENTICATE, never
  answered, then the 15,728,684-B EXECUTE (random 16-B id, values [int, 15,728,640 zero bytes]) minus its last byte; silent;
  hold 120 s. 749 by the same rule (each half-sent frame's cumulation is ≈ 16 MiB, as in 5.0.9 `HS-auto`).
- **Victim probe** (`probe.py`, optional evidence, not part of the outcome rule): one new plaintext v4 connection per
  second with the shipped default superuser `cassandra`/`cassandra` (STARTUP → SASL PLAIN → `SELECT release_version FROM
  system.local`), 5-s deadline, from 30 s before the attack to the window end.
- **Checks every lifetime** (`v4_preauth_probe.py --user cassandra --password cassandra`, `V-checks.txt`): P1 OPTIONS
  before STARTUP answered; P2–P4 QUERY refused before login; P5 wrong password `0x0100`; P6 login works; P7 a partial
  16 MiB-declared frame gets no reply and stays open.

### 5. Runs, order, windows

Per version, in this order (`harness/queue.sh`, each a fresh lifetime via `harness/run.sh <run> <kind>`; 4.0.21 first,
then 4.1.12): **U2-1, U2-2, U2-3** (counted trigger, Path 1), **U2-CTL** (matched control), **B9-1** (counted, Path 2).
Each lifetime: fresh distribution copy → start → wait for "Starting listening for CQL clients" (≤ 240 s) → record flags,
cmdline, yaml/env diffs, config, checks → samplers (JMX 1 s: heap used/max, JDK direct `MemoryUsed`; `RssAnon`, scope
`memory.current`/`oom_kill` 1 s; `ss` established count on 9042 every 2 s) and probe → 30-s baseline → attacker → window
→ stop clients, stop the node, record and delete heap dumps, collect logs → `summarize.py`.

**Window / cap** (from attack start): ends 30 s after the process is gone; or 600 s after the first OOM line if it stays
alive; or 15 s after the client exits if no OOM line; caps **900 s** (`u2`, `b9`), **300 s** (`u2ctl`). A failed start is
rerun once and recorded; no run is repeated to chase an outcome; no run is added without a dated amendment.

### 6. Endpoints and reading rules (mechanical, `summarize.py`)

- **First OOM line** = the first line of `system.log` containing `OutOfMemoryError` or `OutOfDirectMemoryError`, excluding
  the `JVM Arguments`, `Classpath`, `CompileCommand`/`CompilerOracle` and `OnOutOfMemoryError=` lines. Class: `NETTY-ODM`
  (`OutOfDirectMemoryError`), `NIO-DIRECT` (`Direct buffer memory`), `HEAP` (`Java heap space` as the first), `OTHER`,
  `NONE`. Time to first error = the timestamp of its log record − attack start.
- **Trigger runs (`u2`, `b9`): `REPRODUCED`** iff the first OOM class is direct (`NETTY-ODM` or `NIO-DIRECT`) **and** the
  process is gone at the window end. **`SURVIVED`** iff no OOM line and the process alive at the window end. Otherwise
  **`PARTIAL`** (direct OOM but alive; a `HEAP`/`OTHER` first error; or the process gone without an OOM line) — reported as is.
- **Control (`u2ctl`): `CONTROL_OK`** iff no OOM line, alive at the window end, and the client held all 50 (`alive 50
  closed 0`); else `CONTROL_FAIL`.
- **Reading per version:** Path 1 **shown** iff 3/3 `REPRODUCED` and `CONTROL_OK`; otherwise report n/3 and the readings.
  Path 2 **shown (n = 1)** iff B9-1 is `REPRODUCED`.
- Recorded per run (not part of the rule): whether `JVMStabilityInspector` logged "Force heap space OutOfMemoryError",
  whether the JVM printed `Executing … kill -9`, process-gone time, connections completed before the first error (U2:
  client `ok` lines with a timestamp ≤ the first error; B9: `partial_sent` at that second), Netty's `max:` in the error
  text, JDK direct peak, `RssAnon` growth, heap-dump size, probe success before / attack → first OOM / after.
- **Predictions (informative, from 5.0.9 and code reading):** Path 1 `REPRODUCED` 3/3 with `NETTY-ODM`
  `failed to allocate 16777216 byte(s) of direct memory (used: …, max: 8375238656)`, k* ≈ D/16 MiB − arenas − 1 =
  499 − 80 − 1 ≈ **418** at ≈ 42 s; control `CONTROL_OK`. Path 2 `REPRODUCED` within seconds of the send start. A miss of
  k* or time is reported; it does not change the outcome.

### 7. Pre-freeze checks (not counted)

One pilot lifetime per version (`run.sh PILOT pilot`): start, flags, diffs, checks, `v4_frames_client.py probe`, and the
same two paths at tiny load (8 U2 frames held 15 s; 8 B9 half-sent EXECUTEs held 20 s, then completed). Results under
"Pre-freeze checks" below. The harness file hashes are in [`run/harness-sha256.txt`](run/harness-sha256.txt) (taken at
the freeze).
<!-- DESIGN END -->

**Design sha256** (`awk '/^<!-- DESIGN START -->$/,/^<!-- DESIGN END -->$/' README.md | sha256sum`, recorded before the
first counted run, 2026-12-12T17:05:16Z): `db78b3fa4383fc2415def5f68fc011a608b189ac72f621c7c3a96e6aaf39c8b3`

## Amendments

**A1 (2026-12-12 17:25 UTC, after 4.0.21 U2-1, before any other run was summarized; reading source only, no
endpoint, category, parameter or run changed).** §6 says "the first line of `system.log`". In 4.0.21 U2-1 the node kept
logging the same `OutOfDirectMemoryError` chain (≈ 140,000 WARN/ERROR records, 822 MB of console output in ≈ 90 s), so
the shipped `SYSTEMLOG` appender rolled over (50 MB files) and the archives were deleted with the distribution copy at the
end of the lifetime; the copied `system.log` held only the last 4 MB, whose first OOM record was at +74.8 s, while the
harness had seen the first one live at +42.3 s. The shipped `STDOUT` console appender has the same `INFO` threshold and
pattern and is captured complete in `launch.log`. From A1 on, the first-OOM line, its time, the "Force heap space" and
"Executing … kill -9" checks are read from `launch.log` (`summarize.py`, `run.sh` excerpts; `log_source` in
`readings.json`); `system.log` only if `launch.log` is missing. Every run, U2-1 included, is summarized with the amended
`summarize.py`. U2-1's outcome is `PARTIAL` under both readings; its time to first error is 41.9 s (not 74.8 s) and its
k* 418 (not 748). U2-2 was already running with the pre-A1 `run.sh` (only its excerpts differ; re-summarized after).
The new `run.sh`/`summarize.py` hashes are appended to [`run/harness-sha256.txt`](run/harness-sha256.txt) as `A1`.

Harness file added after the runs, changing no reading: `collect.sh` (copies the small evidence into `run/`).

## Pre-freeze checks (not counted)

**PILOT 4.0.21** (2026-12-12 16:55–17:00 UTC) and **PILOT 4.1.12** (17:01–17:04 UTC), one lifetime each
([`run/PILOT-4.0.21/`](run/PILOT-4.0.21/), [`run/PILOT-4.1.12/`](run/PILOT-4.1.12/)):
- Up and listening in ≈ 45 s (4.0.21) / ≈ 47 s (4.1.12); default superuser login worked ≈ 16 s after "listening".
  JVM: OpenJDK 8u514 (25.514-b01) / OpenJDK 11.0.33.1. Flags (`V-flags.txt`): `MaxHeapSize` 8,589,934,592,
  `NewSize`/`MaxNewSize` 2,147,483,648, `SurvivorRatio` 8, `UseConcMarkSweepGC` true, `AlwaysPreTouch` true,
  `HeapDumpOnOutOfMemoryError` true, **`MaxDirectMemorySize` 0 (default)**; JMX `HeapMemoryUsage.max` = **8,375,238,656 B**
  in both (= the JVM's default direct limit). Cmdline (`V-cmdline-oom.txt`) has `-XX:OnOutOfMemoryError=kill -9 %p` in both.
- yaml diff = the 2 lines; the five env/options files identical to shipped. Checks P1–P7 identical in both versions:
  OPTIONS before STARTUP → `SUPPORTED`; QUERY before STARTUP → `0x000A … expecting STARTUP or OPTIONS`; STARTUP →
  `AUTHENTICATE org.apache.cassandra.auth.PasswordAuthenticator`; QUERY after STARTUP → `0x000A … expecting SASL_RESPONSE`;
  wrong password → `0x0100`; correct → `AUTH_SUCCESS`; a partial 16 MiB-declared frame → no reply, connection open.
- `v4_frames_client.py probe` (both): a 15 MiB OPTIONS before STARTUP is answered `SUPPORTED` (35–36 ms) and the
  connection stays usable; a 15 MiB EXECUTE after STARTUP is answered "Unexpected message EXECUTE, expecting
  SASL_RESPONSE" (25–27 ms), connection kept; a header declaring 16 MiB + 100 B with 1 MiB sent gets no reply in 5 s.
- Shakedown: 8 U2 frames held 15 s, `alive 8 closed 0`; 8 B9 half-sent EXECUTEs held 20 s (`open 8 closed 0`), then
  completed → 8 × "Unexpected message EXECUTE, expecting SASL_RESPONSE". No OOM line; probe 100 % (30/30 before, 201/201 and
  58/58 during). JDK direct `MemoryUsed` stayed at ≈ 48–49 MiB while 8 × 16 MiB were held in both versions, so on both JDKs
  Netty's pooled buffers are outside the JDK counter (Netty's own counter; reflected in `RssAnon`, +420 MiB).
- Harness fix before the freeze: the OOM-line filter also matched the JVM's startup `CompilerOracle: exclude
  …forceHeapSpaceOomMaybe (Ljava/lang/OutOfMemoryError;)V` line (Java 8 wording of `CompileCommand`) and the kill check
  matched the `JVM Arguments` line; both filters were tightened, the config extract regex fixed, then the hashes taken.

## Results

Runs 2026-12-12 17:05–17:59 UTC (4.0.21) and 18:01–18:18 UTC (4.1.12) on `pc34`, in the frozen order
([`run/queue.log`](run/queue.log), [`run/summary.txt`](run/summary.txt); in `summary.txt` the 4.0.21 U2-1 line is the
pre-A1 reading, superseded by [`run/U2-1-4.0.21/outcome.txt`](run/U2-1-4.0.21/outcome.txt)). No failed start, no rerun.
Every lifetime read heap 8,192 MiB, `MaxDirectMemorySize` default (JMX heap max = Netty `max:` = **8,375,238,656 B**), CMS,
`HeapDumpOnOutOfMemoryError`, `OnOutOfMemoryError=kill -9 %p` (`run/<run>/V-flags.txt`, `V-cmdline-oom.txt`), the 2-line
yaml diff, the shipped env/options files, and the same P1–P7 checks as the pilots. `oom_kill` 0 in every scope. Per-run
evidence: `run/<run>-<ver>/` (`readings.json`, `outcome.txt`, `events.txt`, `first-oom-head.txt`, `launch-oom-lines.txt`,
`client-summary.txt`, flags/diffs/checks). Full logs stay on `pc34:/mydata/jingsong-oom/old-branches/runs/` (≈ 90 MB
compressed); heap dumps were deleted after their sizes were recorded; the distribution copies were deleted.

| Version / path | Outcome (§6) | Shown? |
|---|---|---|
| **4.0.21** (Java 8) Path 1 / U2 | **0/3 REPRODUCED, 3/3 PARTIAL** (Netty `OutOfDirectMemoryError` at 41.8–41.9 s, k* = 418; **node not killed**, served the probe 601/601 after); control **CONTROL_OK** | **no** — direct memory exhausted 3/3, no crash |
| **4.0.21** Path 2 / B9 (a) | **PARTIAL** (`OutOfDirectMemoryError` at 1.2 s; not killed; probe 600/600 after) | **no** (n = 1) — same |
| **4.1.12** (Java 11) Path 1 / U2 | **3/3 REPRODUCED** (`OutOfDirectMemoryError` at 41.7–41.8 s, k* = 417–418, forced heap OOM → `kill -9`, gone at 45.3 s; probe 0/32 after); control **CONTROL_OK** | **yes** |
| **4.1.12** Path 2 / B9 (a) | **REPRODUCED** (`OutOfDirectMemoryError` at 1.1 s, gone at 4.0 s; probe 0/31 after) | **yes** (n = 1) |

### Per run

| Run | Outcome | First error (s) | First error line | Force heap OOM / `kill -9` executed | Process gone (s) | Attacker connections at the first error | Probe ok: before / attack → first OOM / after | RssAnon growth (MiB) | Heap dump |
|---|---|---|---|---|---|---|---|---|---|
| 4.0.21 U2-1 | **PARTIAL** | 41.9 | `ERROR [epollEventLoopGroup-5-33] … ExceptionHandlers.java:200 - Unexpected exception during request` / `io.netty.util.internal.OutOfDirectMemoryError: failed to allocate 16777216 byte(s) of direct memory (used: 8371830784, max: 8375238656)` | no / no | — (alive) | 418 ok (749 ok in all, held to the end: `alive 749 closed 0`) | 30/30 / 42/42 / 601/601 | 7,919 | none |
| 4.0.21 U2-2 | **PARTIAL** | 41.8 | same | no / no | — | 418 (749) | 30/30 / 42/42 / 601/601 | 7,898 | none |
| 4.0.21 U2-3 | **PARTIAL** | 41.8 | same | no / no | — | 418 (749) | 30/30 / 42/42 / 601/601 | 7,891 | none |
| 4.0.21 U2-CTL | **CONTROL_OK** | — | none | — | — | 50 held (`alive 50 closed 0`) | 30/30 / 81/81 / — | 1,413 | none |
| 4.0.21 B9-1 | **PARTIAL** | 1.2 | `ERROR [epollEventLoopGroup-5-71] … ExceptionHandlers.java:200 - Unexpected exception during request; … R:/127.0.1.53:…` / the same `OutOfDirectMemoryError … (used: 8371830784, max: 8375238656)` | no / no | — | ≈ 450 half-sent (all 749 sent by +10 s and held 120 s) | 30/30 / 2/2 / 600/600 | 7,544 | none |
| 4.1.12 U2-1 | **REPRODUCED** | 41.7 | `ERROR [epollEventLoopGroup-5-32] … ExceptionHandlers.java:271 - Unexpected exception during request` / the same `OutOfDirectMemoryError … (used: 8371830784, max: 8375238656)` | yes / yes | 45.3 | 417 | 30/30 / 42/42 / 0/32 | 7,608 | 176 MB |
| 4.1.12 U2-2 | **REPRODUCED** | 41.8 | same | yes / yes | 45.3 | 418 | 30/30 / 42/42 / 0/32 | 7,633 | 153 MB |
| 4.1.12 U2-3 | **REPRODUCED** | 41.8 | same | yes / yes | 45.3 | 418 | 30/30 / 42/42 / 0/32 | 7,626 | 177 MB |
| 4.1.12 U2-CTL | **CONTROL_OK** | — | none | — | — | 50 held | 30/30 / 81/81 / — | 1,402 | none |
| 4.1.12 B9-1 | **REPRODUCED** | 1.1 | `ERROR [epollEventLoopGroup-5-1] … ExceptionHandlers.java:271 - Unexpected exception during request` / the same `OutOfDirectMemoryError` | yes / yes | 4.0 | ≈ 420 half-sent | 30/30 / 1/2 / 0/31 | 7,294 | 143 MB |

(Times in seconds from attack start; "attacker connections at the first error" = U2 client `ok` lines with a timestamp ≤
the first error; B9 `partial_sent` in the client's per-second line covering the first error, so ±1 s. JDK direct
`MemoryUsed` stayed at 48.8–49.1 MiB in every run: the held frames are in Netty's own counter, seen as `RssAnon` growth.)

- **Same first error and stack in both versions** (`first-oom-head.txt`): `PlatformDependent.incrementMemoryCounter` ←
  `allocateDirectNoCleaner` ← `PoolArena$DirectArena.newChunk` ← `PoolArena.reallocate` ← `PooledByteBuf.capacity` ←
  `ByteToMessageDecoder$1.cumulate` on an epoll event loop: the per-connection cumulation buffer of a frame that never
  completes, as on 5.0.9. **k* = 417–418 = D / 16 MiB − arenas − 1 = 499 − 80 − 1**, as predicted, at ≈ 41.8 s (10/s).
  The 50-frame control held all 50 frames for 60 s without an error on both versions.
- **4.1.12: the 5.0.9 chain** (`launch-oom-lines.txt`): `JVMStabilityInspector.java:121` "OutOfMemory error letting the
  JVM handle the error" → `:181` "Force heap space OutOfMemoryError in the presence of" → `java.lang.OutOfMemoryError: Java
  heap space` → heap dump (0.15–0.18 GB in < 1 s) → `# -XX:OnOutOfMemoryError="kill -9 %p"` / `Executing /bin/sh -c "kill -9
  <pid>"`; process gone 3.5 s (U2) / 2.9 s (B9) after the first error; every probe after it failed.
- **4.0.21: the same exhaustion, no kill.** `JVMStabilityInspector.java:102` logs "OutOfMemory error letting the JVM handle
  the error" and rethrows; no "Force heap space" line, no heap OOM, no `kill -9`. Code (`javap` of 4.0.21's
  `JVMStabilityInspector.forceHeapSpaceOomMaybe`): it forces the heap OOM only if the message, lowercased, contains
  `direct buffer memory` or the stack has `java.nio.Bits.reserveMemory` — the JDK's direct-buffer error, not Netty's
  `failed to allocate … of direct memory`. 4.1.12's version forces it for every OOM whose message is not in a small set
  (`Java heap space`, `GC Overhead limit exceeded`, …), so Netty's error qualifies there (and in 5.0.9). On 4.0.21 the
  rethrown error is caught by Netty/Cassandra's handlers per connection, so the JVM's own OOM handling never runs. After the
  first error the node logged the chain again for every read on a stalled connection (≈ 347,000 OOM lines, ≈ 820 MB of
  console log in 93 s for U2, until the client closed its connections; ≈ 9 s and 322,000 lines for B9). Netty's direct
  counter stayed full (`RssAnon` +7.5–7.9 GiB) with all 749 attacker connections open, while new small connections (the
  probe: login + one read) were served 100 % at ≈ 125–150 ms. Not tested here: whether a legitimate client whose request
  needs a new 16 MiB chunk (a large frame) fails on 4.0.21 in that state (expected: it would get the same error).

## Conclusion

- **4.1.12 (official binary, Java 11, shipped settings + `PasswordAuthenticator`/`CassandraAuthorizer`, automatic budget
  8 GiB heap / 7,987 MiB direct): both pre-authentication failures shown on 5.0.9 reproduce.** Path 1 (U2) 3/3: 418
  stalled pre-STARTUP 16 MiB frames fill Netty's direct limit at ≈ 42 s and the node is killed by the shipped
  `kill -9` 3.5 s later; the 50-frame control survives. Path 2 (B9 a) 1/1: half-sent 15 MiB EXECUTEs after an unanswered
  AUTHENTICATE fill it in 1.1 s; killed at 4.0 s.
- **4.0.21 (official binary, Java 8, same settings and budget): Netty's direct memory is exhausted by the same pre-auth
  traffic (Path 1 3/3 at ≈ 42 s with the same k*, Path 2 1/1 at 1.2 s), but the node is not killed**: 4.0's
  `JVMStabilityInspector` does not treat Netty's `OutOfDirectMemoryError` as a direct-memory OOM, so the forced heap OOM and
  the shipped `kill -9` never happen. By the frozen rule these runs are `PARTIAL`. The node keeps serving small new
  connections with Netty's whole direct budget held by unauthenticated sockets and its logs flooded (≈ 0.8 GB in 90 s).
- Limits: single node, loopback attacker; one JDK per version (4.0.21 on Java 11 not run; the escalation difference is in
  Cassandra's code, not the JDK); B9 n = 1 per version.
