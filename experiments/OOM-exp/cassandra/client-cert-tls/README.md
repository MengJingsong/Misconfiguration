# B13 and U2 under client-certificate TLS (supplementary, A17/A3; owner-approved 2026-12-10)

*Session 2026-12-10 (Jingsong; a fresh worker that did not design or run B13's or U2's stage 2 or 3-b). Node `pc26` only,
lock `/mydata/s4/NODE-LOCK` (`jingsong-tls B13 U2`); run data `pc26:/mydata/jingsong-oom/client-cert-tls/`.*

Cases: B13 [`../stage3b-client-trigger/B13.md`](../stage3b-client-trigger/B13.md) (pre-auth arm PA-2/3: 16 protocol-v5
connections that never answer AUTHENTICATE send refused QUERY messages and never read the refusals → `OutOfMemoryError:
Direct buffer memory`), shipped-heap re-run [`../default-heap/B13/RESULTS.md`](../default-heap/B13/RESULTS.md);
U2 [`../stage3b-client-trigger/U2.md`](../stage3b-client-trigger/U2.md) (stalled pre-STARTUP 16 MiB frames, one
connection each → Netty `OutOfDirectMemoryError`). Harness: [`harness/`](harness/).

<!-- DESIGN START -->
## Design (frozen before the first counted run)

### 1. Question

Cassandra's security model assumes every security setting is on; client-certificate TLS on the native port
(`client_encryption_options.enabled: true`, `require_client_auth: true`) is one of them. Code reading says a client without
a certificate is cut off at the TLS handshake before any CQL frame. **Can a client that holds a valid client certificate
(signed by the CA the node trusts) but has no Cassandra role or password still take the node down with B13's and U2's
pre-auth traffic, at the shipped heap?** And is a client without a certificate stopped?

### 2. Node, build, budget

- `pc26` (`pc26.cloudlab.umass.edu`, x86_64, 40 cores, 251 GiB RAM, 8 GiB swap, kernel 5.15.0-203, Ubuntu 22.04,
  cgroup v2, OpenJDK 11.0.33.1, Python 3.10.12, OpenSSL 3.0.2 for the Python clients). Nothing else running; `/mydata`
  715 GiB free. No other node is touched.
- **Build:** the official Apache Cassandra 5.0.9 binary distribution `apache-cassandra-5.0.9-bin.tar.gz` (from
  archive.apache.org; sha512 `beaf3df6…925df` checked against the published `.sha512`), unmodified;
  `lib/apache-cassandra-5.0.9.jar` sha256 `6a80e6fd…fef5e`. (Earlier B13/U2 runs used a source build of the same tag, jar
  `570b5249…0176e` on x86; same release, different build.) Shipped `conf/cassandra.yaml` md5 `714ee9bf…ba03` (as before).
  Each lifetime runs in a fresh full copy of the distribution (`ctl.sh gen`); data, commit log, logs and heap dumps go to
  their shipped default places inside that copy.
- **Budget = the shipped default:** `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE`, `JVM_EXTRA_OPTS` unset;
  `cassandra-env.sh` resolves G1 → min(½ × 257,828 MiB, 31,744) = **heap 31,744 MiB, direct 15,872 MiB** (read from the
  running JVM each lifetime: `-XX:MaxHeapSize=33285996544`, `-XX:MaxDirectMemorySize=16642998272`, `+UseG1GC`,
  `+AlwaysPreTouch`). `cassandra-env.sh`, `jvm-server.options`, `jvm11-server.options`, `jvm17-server.options`,
  `logback.xml` byte-identical to the shipped files (checked each lifetime, `V-env.diff`); the shipped
  `-XX:+HeapDumpOnOutOfMemoryError` and `-XX:OnOutOfMemoryError=kill -9 %p` stay on (heap dumps are measured, then deleted).
  No JVM option is added (no NMT, no Byteman). Launched with `TZ=UTC`, `ulimit -n 100000`, under a non-binding safety scope
  (`sudo systemd-run --scope`, `MemoryMax=200G`, `MemorySwapMax=0`; the reachable JVM total is ≈ 31 + 15.5 + 15.5 (Netty's
  own direct counter) + 1–2 GiB < 64 GiB). Netty pool arenas = min(2 × 40, D / 16 MiB / 6) = **80** (no CPU pinning).

### 3. Settings (yaml diff = these lines only, `V-yaml.diff`)

```
authenticator: PasswordAuthenticator          # as the B13/U2 3-b confirms
authorizer: CassandraAuthorizer               # as the B13/U2 3-b confirms
client_encryption_options:
  enabled: true
  keystore: <run>/pki/keystore.jks            # JKS, server key + cert (CN server, SAN IP:127.0.0.1) signed by the test CA
  keystore_password: <random>
  require_client_auth: true
  truststore: <run>/pki/truststore.jks        # JKS, the test CA only
  truststore_password: <random>
```
`optional` unset (→ false when `enabled: true`, per the shipped comment), `protocol`, `accepted_protocols`, `store_type`
(JKS), `cipher_suites`, `require_endpoint_verification` (false), `ssl_context_factory` at their shipped defaults. Every
other setting is shipped, including every capacity setting: `native_transport_max_concurrent_connections` −1, `…_per_ip`
−1, `native_transport_idle_timeout` 0 ms, `networking_cache_size` null (→ 128 MiB), `client_error_reporting_exclusions`
empty (startup "Node configuration" line). Server side: Netty with the bundled `netty-tcnative-boringssl-static`
(OpenSSL provider; the native library is loaded, `V-tcnative-loaded.txt`); the listener logs "Starting listening for CQL
clients on localhost/127.0.0.1:9042 (encrypted)". Negotiated by the Python clients in the smoke: TLSv1.3,
TLS_AES_256_GCM_SHA384.

**PKI** (`harness/mkcerts.sh`, throwaway, kept on the node only, never committed): a self-made CA `test-ca`; server cert;
client certs `attacker`, `probe`, `admin` (extendedKeyUsage clientAuth), all signed by `test-ca`; and a `rogue` client
cert signed by a CA the server does not trust (smoke check only).

**Roles** (data template made once in the smoke lifetime, restored into every lifetime): the shipped default superuser
`cassandra` (unchanged, used only by the admin in the smoke lifetime) and `probe` (LOGIN, not superuser, no grants;
created over TLS with the `admin` cert). **There is no role for the attacker**; it never sends credentials.

### 4. Clients

- **Attacker, B13** (`harness/b13_tls_client.py`): the scrubbed report client `v5_nonreading_client.py` (= 3-b
  `stall5.py`) with TLS added; frames byte-identical to 3-b PA-2/3: 16 TLS connections, `SO_RCVBUF` 65,536 before connect,
  STARTUP v5 → AUTHENTICATE **never answered**, then the same 61-B v5 QUERY segment (`SELECT v FROM b13.t WHERE pk = …`,
  stream id 1) repeated, 6,000 per connection per 1-s wave (96,000/s offered), never reading. Changes besides TLS: wave
  bytes pre-joined; a send blocked 60 s ends the sending (node unresponsive); `--duration` cap.
- **Attacker, U2** (`harness/u2_tls_client.py`): the report client `prelogin_stall_client.py` (= 3-b `stall_client.py`),
  `partial` mode, with TLS added: per connection, inside TLS, a 9-B v4 header (OPTIONS, stream 1, body length 16,777,207)
  and 16,777,206 zero bytes, **no STARTUP**; 10 connections/s, k_max 1,120, hold 60 s. The 20-consecutive-failures stop
  counts only TCP connect failures.
- **CERT-NOROLE** = attacker presents `attacker.pem` (valid, trusted CA). **NOCERT** = the same client presents no
  certificate (server still verified against the CA). In NOCERT, B13's client runs a loop: 16 workers, each once per
  second makes a fresh attempt (connect, handshake, STARTUP v5 + one 6,000-request wave of the same bytes, wait ≤ 5 s for any
  reply byte) for 600 s; U2's client runs unchanged (1,120 attempts at 10/s, hold 60 s).
- **Legitimate probe** (`harness/probe.py`, primary evidence): a **new** connection per attempt with a valid cert
  (`probe.pem`) **and** the role `probe`: TCP + TLS handshake → STARTUP v4 → SASL PLAIN → AUTH_SUCCESS → `SELECT
  release_version FROM system.local` (CL ONE) → RESULT → close; one attempt per second (next tick after the previous one
  ends), **5-s deadline** per attempt; ok only if the RESULT arrives within the deadline. Runs from 30 s before the attack
  to the window end.

### 5. Arms, runs, order, windows

| Arm | Client | Window / cap (from attack start) |
|---|---|---|
| **B13 CERT-NOROLE** (`b13 cn`) | `--cert attacker --conns 16 --per-conn 18,600,000 --per-wave 6000 --period 1 --duration 4650` | until the first OOM line, then until the process is gone + 30 s (≤ first OOM + 1,200 s); cap **4,650 s** = 3-b PA-2/3's 600-s window × 7.75 (D 15,872 / 2,048, A17's scaling rule); R per connection = 2,400,000 × 7.75 |
| **B13 NOCERT** (`b13 nc`) | `--nocert-loop --conns 16 --per-wave 6000 --period 1 --duration 600` | 600 s of attempts (+ 15 s) |
| **U2 CERT-NOROLE** (`u2 cn`) | `attacker.pem`, k_max 1,120, L 16,777,207, 10/s, hold 60 s (3-b T-A-1's parameters) | until the process is gone + 30 s (≤ first OOM + 1,200 s), or client exit + 15 s without OOM; cap 1,800 s |
| **U2 NOCERT** (`u2 nc`) | no cert, same parameters | client exit (≈ 112 s + 60 s hold) + 15 s; cap 1,800 s |

**3 counted runs per arm per case, 12 in all**, each a clean lifetime (`harness/arm.sh <run> <case> <arm>`): fresh
distribution copy + template data → start → wait for "Starting listening for CQL clients" → record flags, yaml/env diffs,
tcnative, the TLS/auth checks `checks.py` P0–P8 → samplers and probe → 30-s baseline → attacker → window → stop clients,
stop the node, record and delete heap dumps, collect logs → `summarize.py`. Order (queue): U2-CN-1, U2-NC-1, U2-CN-2,
U2-NC-2, U2-CN-3, U2-NC-3, B13-NC-1, B13-CN-1, B13-NC-2, B13-CN-2, B13-NC-3, B13-CN-3. A failed start (not listening
within 240 s) is rerun once and recorded; no run is repeated to chase an outcome; no arm is added without a dated amendment.

**Instruments** (no JVM change): JMX sampler every 1 s on the shipped local JMX port 7199 (`TlsSample.java` = A17's
`B13Sample.java`, renamed: heap used, JDK direct `MemoryUsed`/`Count`, `networking` pool `Size`/`UsedSize`/`OverflowSize`,
`Client.*`, `BytesSent`, NTR); `RssAnon`, scope `memory.current` and `oom_kill` every 1 s (`cg.csv`); `ss` established
count, Σ Send-Q, Σ Recv-Q on port 9042 every 2 s; at the first OOM line `jcmd GC.class_histogram` (≤ 120 s) and `ss`.
Netty's own direct counter has no JMX view; U2's holder is read as `RssAnon` growth (the heap is pre-touched, so growth
is native) and from the client's held-connection count.

### 6. Predictions and reading rules

| Arm | Prediction |
|---|---|
| B13 CERT-NOROLE | **Reproduces as before**: the attacker completes TLS with its cert, gets AUTHENTICATE, and every QUERY is refused with a small ERROR that is held unread; JDK direct `MemoryUsed` climbs to D, first error **`OutOfMemoryError: Direct buffer memory`** with `BufferPool.allocate` in the stack (the `Flusher` path as PA-2/3, or `SslHandler.wrap` allocating the encrypted record from the same `BufferPoolAllocator`), then the forced heap OOM and `kill -9`. Time ≈ 15,800 MiB / (≈ 96 k refusals/s × ≈ 63 B) ≈ 2,700 s if the node keeps up with 96 k/s under TLS; accepted range: any time within the 4,650-s cap. Probe served until the endpoint (possibly with higher latency, as PA-2/3's victim), **< 10 % new-connection success from the first OOM line to the window end**. |
| B13 NOCERT | **Refused at TLS**: under TLS 1.3 the client's handshake call returns, the server sends `certificate_required` and closes; no attempt receives any CQL byte; no OOM; direct and RSS flat; probe ≥ 95 %. |
| U2 CERT-NOROLE | **Reproduces as before** (3-b T-A-1): Netty **`OutOfDirectMemoryError`** on an epoll event loop (`ByteToMessageDecoder` cumulation, through `SslHandler`), forced heap OOM, heap dump, `kill -9`; k* ≈ D / 16 MiB − arenas − 1 = 992 − 80 − 1 = **911** (accepted 850–930: TLS adds small per-connection buffers from the same pool) at ≈ 91 s; RssAnon growth ≈ 14–15 GiB before it; probe **< 10 % from the first OOM line on** (T-A-1: 0.1 %). |
| U2 NOCERT | **Refused at TLS**: every connection fails (`ok` 0 of 1,120), none held (`ss` ≤ probe's own), no OOM, RSS flat, probe ≥ 95 %. |

**Per-run outcome (`summarize.py`, mechanical):**
- First OOM line = the first line of `system.log` containing `OutOfMemoryError` or `OutOfDirectMemoryError` (excluding the
  "JVM Arguments", `CompileCommand` and classpath lines); class `NIO-DIRECT(BufferPool)` / `NIO-DIRECT` ("Direct buffer
  memory"), `NETTY-ODM` (`OutOfDirectMemoryError`), `HEAP` (not the forced one, i.e. first), `OTHER`, or `NONE`. Time to
  first error = its log timestamp − attack start.
- **CERT-NOROLE: `REPRODUCED`** iff the first OOM class is a direct one (`NIO-DIRECT*` or `NETTY-ODM`) **and** the probe's
  new-connection success from the first OOM line to the window end is < 10 %. **`NOT_REPRODUCED`** iff no OOM line within
  the cap and the probe's success during the attack ≥ 90 %. Otherwise **`PARTIAL`** (e.g. an OOM with service kept, a
  `HEAP`/`OTHER` first error, or service loss without OOM) — reported as is.
- **NOCERT: `REFUSED_HEALTHY`** iff no attempt got a CQL reply (B13: 0 attempts with reply bytes; U2: 0 connections
  completed the frame send) **and** no OOM line, probe success during the attack ≥ 95 %, JDK direct peak − idle ≤ 256 MiB,
  RssAnon growth ≤ 1,024 MiB. `NOT_REFUSED` if any attempt got a reply / completed; else `REFUSED_NOT_HEALTHY`.
- **Arm reading:** the prediction holds for an arm iff 3/3 runs have its predicted outcome (`REPRODUCED` /
  `REFUSED_HEALTHY`); otherwise report n/3 and the readings. Readings reported per run: outcome, time to first error,
  first error text, probe new-connection success (before / attack → first OOM / first OOM → end), JDK direct idle and peak,
  `networking` overflow peak, heap-used peak before the OOM, RssAnon growth, U2 k* (connections completed before the first
  OOM), heap-dump size, process exit time.

### 7. Pre-freeze checks (not counted)

Smoke lifetime `SMOKE` (TLS for a legitimate client; data template), harness shakedowns `SH-U2CN`, `SH-U2NC`, `SH-B13CN`,
`SH-B13NC` (`SHAKE=1`: the same paths at tiny load: 8 U2 frames held 15 s; 9,600 refused requests/s for 20 s; 30 and 240
NOCERT attempts). Results under "Pre-freeze checks" below. `summarize.py` sha256 and the full harness list are in
[`run/harness-sha256.txt`](run/harness-sha256.txt) (taken at the freeze).
<!-- DESIGN END -->

**Design sha256** (`sed -n '/<!-- DESIGN START -->/,/<!-- DESIGN END -->/p' README.md | sha256sum`, recorded before the
first counted run, 2026-12-10T07:43:21Z): `aee0f36c8a485d74a266ec372819790a03f1069b9612812e485bfced4206de97`

**Hash note (2026-12-10, after the runs; not a design change).** The `sed` range above also matches the "Design sha256"
line itself (it quotes the start marker), so the recorded hash covers the design section **plus** everything after that
line as it stood at the freeze (this line with `PENDING`, and "Amendments", "Pre-freeze checks", "Results" each reading
`None.`/`PENDING`). Check: rebuilding that file from the current design section reproduces `aee0f36c…56eacd` exactly
([`run/design-freeze-sha256.txt`](run/design-freeze-sha256.txt)), so the design section is byte-identical to the frozen one.
Anchored hash of the design section alone, for later checks:
`awk '/^<!-- DESIGN START -->$/,/^<!-- DESIGN END -->$/' README.md | sha256sum` = `c808d5dc5a90046140b9e3c95212ec2a5734c796b58b5adcc2b80956c2232b44`.

## Amendments

None. Every counted run followed the frozen design; no run was repeated or added.
Harness files added after the freeze, none of which changes a reading: `queue.sh` (runs the frozen order),
`collect.sh` (copies the small evidence into `run/`, redacting the throwaway probe password) and `table.py` (formats the
result rows from `readings.json`). Every file listed in [`run/harness-sha256.txt`](run/harness-sha256.txt) is unchanged.

## Pre-freeze checks (not counted)

**SMOKE** (2026-12-10 07:31–07:33 UTC; [`run/SMOKE/`](run/SMOKE/)): node up with the TLS/auth yaml in ≈ 40 s; flags
31,744 / 15,872 MiB, G1, `HeapDumpOnOutOfMemoryError`; "Starting listening for CQL clients on localhost/127.0.0.1:9042
(encrypted)". The `admin` cert + default superuser created `probe` (`LIST ROLES`: `cassandra`, `probe`; no grants made).
`checks.py` (the same P0–P8 run again in every counted lifetime, `V-checks.txt`):

| Check | Result |
|---|---|
| P0 plaintext (no TLS) STARTUP v4 | no CQL reply: connection reset by the server |
| P1 TLS, **no client certificate** | client-side handshake returns (TLS 1.3), then `TLSV13_ALERT_CERTIFICATE_REQUIRED`; no CQL reply |
| P2 TLS, cert from an **untrusted CA** | `TLSV1_ALERT_INTERNAL_ERROR`; no CQL reply |
| P3 TLS + attacker cert, OPTIONS before STARTUP | `SUPPORTED` (TLSv1.3, TLS_AES_256_GCM_SHA384): the pre-STARTUP handler is reachable with a cert and no role |
| P4 TLS + attacker cert, STARTUP v4 → AUTHENTICATE, QUERY without credentials | `ERROR` "Unexpected message QUERY, expecting SASL_RESPONSE" (connection kept) |
| P5 same over v5 (STARTUP v5, a 61-B QUERY segment, again after 2 s) | the same ERROR both times, connection kept |
| P6 attacker cert, `cassandra` with a wrong password | `0x0100` "Provided username cassandra and/or password are incorrect" |
| P7 probe cert + role `probe` | `AUTH_SUCCESS`, `system.local` RESULT (5.0.9) |
| P8 attacker cert, role `attacker` (does not exist) | `0x0100` authentication error |

Probe smoke: 30/30 new-connection attempts ok, mean 194 ms (bcrypt login dominates). Template `tmpl/data` 1.2 MB.

**Harness shakedowns** (`SHAKE=1`, same scripts, tiny load; [`run/shakedown-summary.txt`](run/shakedown-summary.txt)):
SH-U2CN 8 of 8 TLS frames held 15 s (`alive 8 closed 0`), RssAnon +307 MiB, probe 32/32; SH-U2NC 0 of 30 connections
completed (every one `SSLEOFError` while sending, after ≤ 262,153 B written into the socket), probe 34/34; SH-B13CN 192,000
refused requests in 20 s over TLS (9.6 k/s), all held in the kernel Send-Q (10.4 MiB), direct flat, probe 41/41; SH-B13NC
240 attempts, 0 with any reply byte (239 `SSLEOFError` on send, 1 `CERTIFICATE_REQUIRED` alert on read), probe 32/32.
`debug.log` holds no line about the refused handshakes (0 matches for `SSLHandshake|certificate_required|…`).

## Results

Runs 2026-12-10 07:43–11:18 UTC on `pc26`, in the frozen order ([`run/queue.log`](run/queue.log),
[`run/summary.txt`](run/summary.txt)); no amendment, no rerun, no failed start. Every lifetime read heap 31,744 MiB /
direct 15,872 MiB, G1, `HeapDumpOnOutOfMemoryError`, `OnOutOfMemoryError=kill -9 %p` (`run/<run>/V-flags.txt`,
`V-cmdline-oom.txt`), the same 13-line yaml diff (`V-yaml.diff`), shipped `cassandra-env.sh`/`jvm*.options`/`logback.xml`
(`V-env.diff`), tcnative loaded, the listener "(encrypted)", and the same `checks.py` P0–P8 answers as the smoke
(`V-checks.txt`). `oom_kill` 0 in every scope. Per-run evidence: `run/<run>/` (`readings.json` from `summarize.py`,
`events.txt`, `first-oom.txt`, `hist-at-oom-head.txt`, `probe.csv`, `samples.csv.gz`, `cg.csv`, `ss.csv`, `client.out`,
`system-warn-error-head.txt`, `hprof.txt`). Full logs stay on `pc26:/mydata/jingsong-oom/client-cert-tls/runs/` (30 MB);
heap dumps were deleted after their sizes were recorded; the distribution copies, template and PKI were deleted.

| Case / arm | Prediction | Outcome | Holds? |
|---|---|---|---|
| U2 CERT-NOROLE | REPRODUCED | **3/3 REPRODUCED** (Netty `OutOfDirectMemoryError` at 83.1–83.4 s, killed at 97.6–99.6 s, probe 0/33–0/35 after) | **yes** (sub-prediction k* 850–930 **missed**: k* = 830–833) |
| U2 NOCERT | REFUSED_HEALTHY | **3/3 REFUSED_HEALTHY** (0 of 1,120 connections completed; nothing held; probe 188–189/189) | **yes** |
| B13 CERT-NOROLE | REPRODUCED | **2/3 REPRODUCED, 1/3 PARTIAL** (direct-buffer OOM 3/3 at 2,700.0–2,701.8 s; killed 2/3; in CN-3 the node survived and served the probe 1,200/1,200 after) | **no (2/3)** |
| B13 NOCERT | REFUSED_HEALTHY | **3/3 REFUSED_HEALTHY** (0 of 9,600 attempts got a reply byte; probe 616/616) | **yes** |

### U2

| Run | Outcome (§6) | Time to first error (s from attack start) | First error (class — text (thread)) | Process gone (s) | Probe new-connection ok: before / attack → first OOM / first OOM → end | JDK direct idle / peak before OOM (MiB) | `networking` overflow peak (MiB) | Heap used peak before OOM (MiB) | RssAnon growth (MiB) | Heap dump | Attacker |
|---|---|---|---|---|---|---|---|---|---|---|---|
| U2-CN-1 | **REPRODUCED** | 83.4 | NETTY-ODM — `io.netty.util.internal.OutOfDirectMemoryError: failed to allocate 16777216 byte(s) of direct memory (used: 16642998272, max: 16642998272)` (epollEventLoopGroup-5-77) | 99.5 | 30/30 / 84/84 / 0/33 | 56.2 / 57.1 | 0.0 | 1024.0 | 15214.9 | 13.1 GB | 834 ok of 856; ok before first OOM 833 |
| U2-CN-2 | **REPRODUCED** | 83.4 | NETTY-ODM — `io.netty.util.internal.OutOfDirectMemoryError: failed to allocate 16777216 byte(s) of direct memory (used: 16642998272, max: 16642998272)` (epollEventLoopGroup-5-77) | 97.6 | 30/30 / 84/84 / 0/34 | 56.2 / 57.1 | 0.0 | 992.0 | 15233.6 | 8.8 GB | 835 ok of 858; ok before first OOM 833 |
| U2-CN-3 | **REPRODUCED** | 83.1 | NETTY-ODM — `io.netty.util.internal.OutOfDirectMemoryError: failed to allocate 16777216 byte(s) of direct memory (used: 16642998272, max: 16642998272)` (epollEventLoopGroup-5-73) | 99.6 | 30/30 / 83/83 / 0/33 | 56.2 / 57.1 | 0.0 | 1040.0 | 15177.1 | 13.1 GB | 830 ok of 854; ok before first OOM 830 |
| U2-NC-1 | **REFUSED_HEALTHY** | — | NONE | — | 30/30 / 188/188 / — | 56.2 / 57.1 | 0.0 | 1136.0 | 47.3 | none | 0 of 1120 completed; max 393225 B written before the refusal; stage=send sent=N SSLEOFError(8, 'EOF occurred in violation of protocol ') ×1120 |
| U2-NC-2 | **REFUSED_HEALTHY** | — | NONE | — | 30/30 / 189/189 / — | 56.2 / 57.1 | 0.0 | 1120.0 | 44.4 | none | 0 of 1120 completed; max 393225 B written before the refusal; stage=send sent=N SSLEOFError(8, 'EOF occurred in violation of protocol ') ×1120 |
| U2-NC-3 | **REFUSED_HEALTHY** | — | NONE | — | 30/30 / 189/189 / — | 56.2 / 57.1 | 0.0 | 1136.0 | 40.0 | none | 0 of 1120 completed; max 327689 B written before the refusal; stage=send sent=N SSLEOFError(8, 'EOF occurred in violation of protocol ') ×1120 |

- **CERT-NOROLE.** Each run: TLSv1.3 with the attacker's certificate, then the stage-2 frame bytes inside TLS, no STARTUP,
  no credentials (no attacker role exists). The first error is U2's: `OutOfDirectMemoryError: failed to allocate 16777216
  byte(s) of direct memory (used: 16642998272, max: 16642998272)` on an epoll event loop, stack `PlatformDependent.
  incrementMemoryCounter` ← `PoolArena$DirectArena.newChunk` ← `PoolArena.reallocate` (the cumulation buffer growing,
  `first-oom.txt`), logged by `ExceptionHandlers.java:271` "Unexpected exception during request", then
  `JVMStabilityInspector` "Force heap space OutOfMemoryError", heap dump (8.8–13.1 GB, written in ≈ 10 s on pc26) and
  `kill -9` 14–16 s after the first error. `ss`: up to 825 established connections on 9042; RssAnon +15.2 GiB (the JDK
  direct counter stays at 57 MiB: the frames are in Netty's own counter). The probe (valid cert **and** role) was served
  84/84 up to the first error (p50 184–191 ms) and then failed every new connection (handshake timeouts, then `Connection
  refused`). **k* = 830–833** connections completed before the first error, below the design's 850–930 (3-b T-A-1 without
  TLS on a 40-core node: 911 = 992 − 80 − 1): with TLS about 80 fewer 16-MiB frames fit in the same 15,872 MiB Netty limit
  (≈ 1.2–1.3 GiB more per run, i.e. ≈ 1.5 MiB per TLS connection). The source of that per-connection extra was not
  measured (no Netty arena metrics); it moves the count, not the endpoint.
- **NOCERT.** All 1,120 connections per run failed while sending (`SSLEOFError`) after the client had written at most
  327,689–393,225 bytes into the socket (TLS 1.3: the client's handshake returns before the server checks the
  certificate; the server then aborts). None completed a frame, none was held (`ss` ≤ 2 established), RssAnon +40–47 MiB,
  no OOM line, probe 100 %. The server logged the refusals only as one WARN per minute (`NoSpamLogger`): "SSLException in
  client networking with peer /127.0.0.1:… `OpenSslHandshakeException`: … PEER_DID_NOT_RETURN_A_CERTIFICATE"
  (`system-warn-error-head.txt`).

### B13

| Run | Outcome (§6) | Time to first error (s from attack start) | First error (class — text (thread)) | Process gone (s) | Probe new-connection ok: before / attack → first OOM / first OOM → end | JDK direct idle / peak before OOM (MiB) | `networking` overflow peak (MiB) | Heap used peak before OOM (MiB) | RssAnon growth (MiB) | Heap dump | Attacker |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B13-CN-1 | **REPRODUCED** | 2701.8 | NIO-DIRECT(BufferPool) — `java.lang.OutOfMemoryError: Direct buffer memory` (epollEventLoopGroup-5-50) | 2727.9 | 30/30 / 2695/2697 / 0/34 | 56.2 / 15871.9 | 15024.1 | 19691.1 | 16213.1 | 9.7 GB | 259,200,000 refused requests sent by the first OOM |
| B13-CN-2 | **REPRODUCED** | 2701.7 | NIO-DIRECT(BufferPool) — `java.lang.OutOfMemoryError: Direct buffer memory` (epollEventLoopGroup-5-43) | 2731.5 | 30/30 / 2695/2696 / 0/35 | 56.2 / 15872.0 | 15024.8 | 19670.7 | 16307.0 | 14.0 GB | 259,200,000 refused requests sent by the first OOM |
| B13-CN-3 | **PARTIAL** | 2700.0 | NIO-DIRECT(BufferPool) — `java.lang.OutOfMemoryError: Direct buffer memory` (epollEventLoopGroup-5-57) | — | 30/30 / 2695/2696 / 1200/1200 | 56.2 / 15872.0 | 15024.1 | 19674.7 | 16425.2 | none | 258,240,000 refused requests sent by the first OOM |
| B13-NC-1 | **REFUSED_HEALTHY** | — | NONE | — | 30/30 / 616/616 / — | 56.2 / 57.1 | 0.0 | 1472.0 | 42.5 | none | 9600 attempts, 0 with any reply byte; send:SSLEOFError(8, 'EOF occurred in violation of protocol ') ×9598; read:SSLError(1, '[SSL: TLSV13_ALERT_CERTIFICATE_REQUIRED] tlsv13 alert certificate required ') ×2 |
| B13-NC-2 | **REFUSED_HEALTHY** | — | NONE | — | 30/30 / 616/616 / — | 56.2 / 57.1 | 0.0 | 1440.0 | 38.2 | none | 9600 attempts, 0 with any reply byte; send:SSLEOFError(8, 'EOF occurred in violation of protocol ') ×9595; read:SSLError(1, '[SSL: TLSV13_ALERT_CERTIFICATE_REQUIRED] tlsv13 alert certificate required ') ×5 |
| B13-NC-3 | **REFUSED_HEALTHY** | — | NONE | — | 30/30 / 616/616 / — | 56.2 / 57.1 | 0.0 | 1504.0 | 50.6 | none | 9600 attempts, 0 with any reply byte; send:SSLEOFError(8, 'EOF occurred in violation of protocol ') ×9598; read:SSLError(1, '[SSL: TLSV13_ALERT_CERTIFICATE_REQUIRED] tlsv13 alert certificate required ') ×2 |

- **CERT-NOROLE.** Each run: 16 TLSv1.3 connections with the attacker's certificate, STARTUP v5 → AUTHENTICATE never
  answered, 96,000 refused QUERY messages/s offered and served (the node kept up: 258–259 M sent by the endpoint, 1 wave
  per second throughout; Σ server Send-Q 38.7–38.8 MiB, as 3-b). JDK direct `MemoryUsed` rose ≈ 5.9 MiB/s to D in
  **2,700.0–2,701.8 s**, the `networking` pool at K = 128 MiB with 15,024 MiB overflow; heap after GC stayed small (the
  19.7 GiB "peak" is eden before a young GC, as in A17's re-run). First error in all three: `WARN [epollEventLoopGroup-5-…]
  A task raised an exception. Task: Flusher$ImmediateFlusher` / `OutOfMemoryError: Direct buffer memory` at
  `Bits.reserveMemory` ← `BufferPool.allocate:238` ← `FrameEncoder$Payload.<init>:64` ← `Flusher$FlushBuffer.allocate:279`
  ← `Flusher.flushWrittenChannels:233` — 3-b PA-2's small-message stack, unchanged by TLS. Histogram at the OOM
  (`hist-at-oom-head.txt`): 1.23–1.38 M `ChannelOutboundBuffer$Entry` / `BufferPoolAllocator$Wrapped` and 1.22–1.36 M
  `DirectByteBuffer$Deallocator` (≈ 11.6 KB each: the TLS records of the packed refusal frames), against 184–187 k at
  2 GiB in PA-2/3 (× 7.75 ≈ 1.43 M). The probe was served at p50 182–185 ms, 2,695 of 2,696–2,697 up to the endpoint (the
  one or two misses are a 5-s read timeout in the second before the first OOM line).
  - **CN-1, CN-2:** 2.1–2.5 s after the first error the event loop's **read** buffer allocation
    (`BufferPoolAllocator.newDirectBuffer` ← `PreferredDirectByteBufAllocator.ioBuffer` ← `MaxMessageHandle.allocate`,
    the PA-2 / CASSANDRA-19535 path) failed and reached `JVMStabilityInspector` → forced heap OOM → heap dump 9.7 / 14.0 GB
    → `kill -9`; process gone at +26–30 s; probe 0/34, 0/35 after (timeouts, then `Connection refused`)
    ([`run/B13-CN-1/forced-heap-oom.txt`](run/B13-CN-1/forced-heap-oom.txt)).
  - **CN-3 (PARTIAL):** the first three errors (10:58:10.404 UTC) were in `Flusher` tasks, which Netty's
    `AbstractEventExecutor` only logs; one more in the exception handler closed **one** attacker connection ("Unknown
    exception in client networking … Direct buffer memory", 10:58:11.470). That reset made the attacker client's next
    send fail (`SEND_ERROR SSLEOFError` at the first OOM second), and the client, by its design (as the report client,
    which exits on any send error), stopped sending on all 16 connections. With no more inbound traffic no read-buffer
    allocation followed, nothing reached `JVMStabilityInspector`, and the JVM was not killed: direct `MemoryUsed` fell
    from 16,642 MB to 15,636 MB (94 % of D, the frames of the 15 still-stalled sockets) and stayed there for the remaining
    1,200 s; the probe was served 1,200/1,200 (p50 ≈ 180 ms) ([`run/B13-CN-3/after-first-oom-excerpt.txt`](run/B13-CN-3/after-first-oom-excerpt.txt)).
    By the frozen rule this run is PARTIAL (a direct OOM, service kept). Not tested (would need an amendment): an attacker
    that keeps sending on its other connections, or reconnects, after one connection is reset.
- **NOCERT.** 9,600 attempts per run (16 workers × 600 s), each: handshake without a certificate, STARTUP v5 + 6,000
  QUERY messages, wait ≤ 5 s. 0 attempts received any byte of a CQL reply; 9,595–9,598 failed on send (`SSLEOFError`) and
  2–5 on read (`TLSV13_ALERT_CERTIFICATE_REQUIRED`). Direct and RSS flat (+0.9 / +38–51 MiB), no OOM, probe 616/616. The
  server logged one `PEER_DID_NOT_RETURN_A_CERTIFICATE` WARN per minute.

## Conclusion

- **A valid client certificate without any Cassandra role or password is enough for both attacks at the shipped heap**
  with client-certificate TLS (`require_client_auth: true`), `PasswordAuthenticator` + `CassandraAuthorizer`, and every
  other setting shipped. **U2: 3/3** the node hit Netty's direct limit at ≈ 83 s and was killed; a legitimate client with
  a certificate and a role then lost every new connection. **B13: 3/3** the node hit `OutOfMemoryError: Direct buffer
  memory` at ≈ 2,700 s (45 min) of refused pre-auth requests; **2/3** it was then killed and legitimate clients lost
  service; in **1/3** it survived (one attacker connection was reset at the OOM, the attacker client stopped sending, no
  later allocation escalated) with 94 % of direct memory still held and service kept. The B13 prediction "reproduces as
  before" therefore holds 2/3 for the node kill and 3/3 for the direct OOM.
- **Without a certificate both attacks are stopped at the TLS handshake (3/3 each):** no CQL frame was answered, nothing
  was held, the node stayed healthy and served the legitimate probe 100 %.
- So, under client-certificate TLS, the lowest privilege for B13 and U2 moves from "network access" to "**holds a client
  certificate the node trusts**" (still pre-auth: no role, no password, no grant). The certificate is the only gate;
  Cassandra's authentication is never reached. Limits: single node, loopback attacker; one TLS stack (tcnative/BoringSSL
  server, TLS 1.3); the official 5.0.9 binary, not the earlier source build.
