# U12 — `NettyHBaseSaslRpcServerHandler` pre-auth SASL frame: a client with no credentials makes a secured RegionServer buffer a declared SASL token of up to 2 GiB in Netty direct memory and copy it whole into a heap `byte[]`  <!-- file: hbase/cases/NettyHBaseSaslRpcServerHandler.preauth-frame--no-credential-sasl-token-up-to-2GiB/NettyHBaseSaslRpcServerHandler.preauth-frame--no-credential-sasl-token-up-to-2GiB.md -->

| Field | Value |
|---|---|
| Case ID | `U12` = `hbase:U12` (U = unprotected-accumulation case: memory no capacity control applies to; README "ID prefixes"). Wave 1 used the numbers 1–11 (its ranks); 12 is the next free HBase number |
| From | `hbase:OC-63` of the HBase phase 1 OOM candidate list (representative; OC-64, OC-178, OC-222 are the same holder, §1.2), skipped 2026-12-08 as "feature off by default (Kerberos/SASL)"; reopened by the owner on 2026-12-10 (approval to run the pre-auth SASL frame lead [`../../leads/sasl-preauth-frame.md`](../../leads/sasl-preauth-frame.md) on `pc85`) |
| Phase-1 case file | [`MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.md) (the client-side 1 MiB `MAX_CHALLENGE_SIZE`; its §A4 names this server-side decoder as uncapped) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7` = `8b357a8a`, source copy `~/hbase-2.6.7` on the session node), shaded Netty `hbase-shaded-netty` 4.1.14 = Netty 4.1.131.Final; built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7`; OpenJDK `1.8.0_514`; the Kerberos kit [`../../kerberos/`](../../kerberos/README.md) |
| Stage 1 (design) | fresh OOM agent (stage 1 + Kerberos kit), 2026-12-10, node `pc85` (kit bring-up and smoke test only; no attack arm, no hypothesis reading) |
| Stage 2 (verify) | pending (a fresh OOM agent) |
| Verdict | `pending` |
| Client type | malicious — a raw TCP client with **no credentials** sends the 6-byte preamble with the GSSAPI (or DIGEST) auth byte, a forged 4-byte SASL frame length near 2 GiB and junk, and either never finishes the frame (many connections held open) or finishes it on purpose (owner rule 2026-12-08). No ordinary client sends a SASL token above a few KiB (the HBase client itself refuses server tokens above 1 MiB). |

## Summary

- **Hypothesis under test (stage 1):** on a Kerberos-secured RegionServer (the only setting in which this decoder exists),
  the connection's first frame after the preamble is a SASL negotiation token framed by
  `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, 0, 4, 0, 4)` (`NettyRpcServerPreambleHandler.java:83-88`). No credential
  is needed to reach it (auth byte 81 GSSAPI or 82 DIGEST, kit smoke (e)), and no capacity control applies to it:
  `hbase.ipc.max.request.size` (256 MiB) is enforced only by `NettyRpcFrameDecoder`, installed after SASL; the
  connection count is uncapped; the Netty server has no idle or read timeout. Netty accumulates the frame body in one
  pooled direct buffer that grows in 4-MiB steps (each step allocates the new buffer before freeing the old); when the
  frame is complete, the handler copies it into a heap `byte[frameLen]` (`NettyHBaseSaslRpcServerHandler.java:58-59`)
  before `evaluateResponse` rejects it.
- **Two predicted endpoints, two arms:**
  - **T-H (heap kill, one connection):** at heap 2 GiB / direct 8 GiB, one no-credential connection sends one complete
    2,147,483,632-byte frame; the RegionServer allocates `byte[2147483632]` on a 2 GiB heap → `OutOfMemoryError: Java
    heap space` in an `RS-EventLoopGroup` thread → the shipped `-XX:OnOutOfMemoryError="kill -9 %p"` kills the
    RegionServer (3/3). Every user's operations on that RS then fail.
  - **T-D (direct hold, many connections):** at heap 4 GiB / direct 4 GiB and at the shipped default (≈ 30 GiB, direct
    = heap), connections that stop inside declared 2 GiB frames fill Netty's direct counter to the JVM limit
    (`OutOfDirectMemoryError`, RS up), and another principal's 5 MiB Puts (a legal cell; the request needs > 4 MiB of new
    direct memory) fail ≥ 90 % during the 180-s hold: "direct OOM, daemon up but unavailable to other users" (owner
    ruling 1), 3/3 at each budget. Small operations may still pass (C10's finding).
- **Root cause claimed:** unprotected accumulation — the pre-authentication SASL frame has no size limit
  (`Integer.MAX_VALUE` is hard-coded, not a setting), and nothing bounds connections or their lifetime before
  authentication; the only bounds are the JVM's direct limit and heap. A one-line intervention (the pre-auth decoder
  takes the existing `hbase.ipc.max.request.size`) is predicted to remove both endpoints at the same attacker load.
- **Conclusion:** pending (stage 2).

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-10)

> | OC-63 | 2026-12-07 | `MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous` | autonomous | RegionServer and Master: On a secured cluster the server's SASL negotiation decoder is a LengthFieldBasedFrameDecoder with maxFrameLength Integer.MAX_VALUE, so an unauthenticated peer can declare a ~2 GiB token. The server buffers all of it (pooled direct memory), then copies it into a heap byte[]. Neither the 1 MiB client cap nor the 256 MiB hbase.ipc.max.request.size applies, and there is no idle timeout or connection limit. That is ~2 GiB per connection, so a few connections exhaust a default-sized RegionServer. [details](runs/p1-hbase-2026-12-08.md#oc-63) | — | skipped: feature off by default (Kerberos/SASL); pre-auth `Integer.MAX_VALUE` decoder flagged as a bug (triage 2026-12-08; owner 2026-12-08) |

The row was skipped under the scope rule "feature off by default" (triage 2026-12-08 §3 "Kerberos/SASL"; §4.3 called the
decoder "a real bug on secure clusters"). On 2026-12-10 the owner approved running the lead
([`../../leads/sasl-preauth-frame.md`](../../leads/sasl-preauth-frame.md), checked by code and JIRA, verdict "plausible
no-credential OOM lead, worth a run on a Kerberos kit"). Kerberos and the AccessController are **security settings, not
capacity constraints** (playbook stage 3-b threat model; node-requirements "Stage 3-b privilege levels": the secured
cluster is the bracketed level); every capacity setting stays at its shipped default, so the scope rule "default
constraints only" holds. The secured deployment is the documented production configuration of HBase.

### 1.2 Duplicates and what this design covers

| Row | Same holder? | Covered here |
|---|---|---|
| OC-63 (representative) | the pre-auth SASL decoder, RS and HMaster | RS: yes (T-D, T-H). HMaster (port 16000, same `NettyRpcServer` code): optional arm M (§2.8), not counted |
| OC-64 | same (guided run of the same key) | yes |
| OC-178 | same pre-auth decoder **plus** the post-auth QOP wrap decoder (`NettyHBaseSaslRpcServerHandler.java:70-76`) | pre-auth part only. The wrap path needs credentials and a non-default `hbase.rpc.protection` (integrity/privacy) and is not designed here |
| OC-222 | same pre-auth decoder (and the QOP wrap path) | pre-auth part only |
| OC-147, 150, 169, 192, 205 (open) | the `NettyRpcFrameDecoder` cumulation (C10's holder); their rows *mention* the SASL decoder | no; they stay open (C10's group) |

C10 (`hbase:C10`, retry) is the open-default sibling: there, the first frame goes to `NettyRpcFrameDecoder`, capped at
256 MiB per connection; here, on a secured cluster, the first frame goes to the uncapped SASL decoder instead. C10's
retry lessons (fill the pooled free space completely; victim operations that need new direct memory; reconnects that
escape to other event loops) are built into T-D (§2.5).

### 1.3 Phase-1 case and stage 4

The phase-1 case file is the **client-side** `MAX_CHALLENGE_SIZE` (1 MiB) in `SaslChallengeDecoder`; its §A4 notes
that the server's decoder has no counterpart of this cap. Stage 4 ran that client case on 2026-12-08 (outcome
**undetermined**: every criterion of the capped Netty client held; the blocking-client control missed one criterion,
[results](../../../../capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.md)).
It did not run the server side. No stage-4 reading exists for this holder.

### 1.4 JIRA prior art (read-only; nothing posted)

From the lead (2026-12-10 05:55–05:56 UTC, 9 JQL queries over `project = HBASE`, log in
[`../../leads/sasl-preauth-frame.md`](../../leads/sasl-preauth-frame.md) ("Query log")):
**none** at exact or partial level. Related only: HBASE-26708 (fixed; post-auth SASL-wrap direct leak ending in
`OutOfDirectMemoryError`), HBASE-26460 (open; `handleTooBigRequest` crashes the RS), HBASE-18112
(`RequestTooBigException` for Netty), HBASE-20793 (open; HMaster `OutOfDirectMemoryError`). Upstream `master`
(47f79b3977, 2026-12-08) and `branch-2` (555d7ba41c, 2026-12-09) keep `Integer.MAX_VALUE` at the same lines. Private
security JIRAs are not visible. Label for now: **new** (stage 3-a re-checks if this becomes a true positive). Because no
credentials are needed and security is on, a confirmed result is a private security@ candidate; nothing is reported
upstream by OOM-exp (README).

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism

Direction **unprotected accumulation** (protocol "Unprotected results": no control applies to the holder; the only bounds
are implicit — the JVM direct limit, the heap, the number of connections × their lifetime). Technique notes: the
multiplicity shape of C10 ([`default-convergence-playbook.md`](../../../default-convergence-playbook.md), sub-direction
*Multiplicity*) for T-D, and a single oversized allocation for T-H.

Pinned path (`IPC` = `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/`, `rel/2.6.7`):
1. `NettyRpcServer.java:170-192` — every accepted channel gets the 6-byte `FixedLengthFrameDecoder` preamble decoder and
   `NettyRpcServerPreambleHandler`; the channel allocator is `PooledByteBufAllocator.DEFAULT` (`:290-316`, direct).
   No connection limit and no idle/read-timeout handler are added.
2. `ServerRpcConnection.processPreamble` (`ServerRpcConnection.java:753-813`): `HBas`, version 0, then the auth byte
   selects a SASL provider. With security on: 80 (SIMPLE) → `AccessDeniedException("Authentication is required")` and
   CLOSE (fallback to simple auth is off by default); 81 (GSSAPI) and 82 (DIGEST) → `useSasl = true`, SUCCEED. **No
   credential is checked here.**
3. `NettyRpcServerPreambleHandler.java:82-88` — for `useSasl` the pipeline gets
   `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, 0, 4, 0, 4)` (single decode) and `NettyHBaseSaslRpcServerHandler`.
   A declared length L ≤ 2,147,483,643 is accepted; `0x7FFFFFF0` = 2,147,483,632 is used here.
4. Netty `ByteToMessageDecoder` (MERGE_CUMULATOR) keeps every received byte in one cumulation buffer until the frame is
   complete. Checked in the shaded 4.1.14 jar (`javap`, 2026-12-10): the cumulator writes into the buffer
   (`writeBytes`), and `AbstractByteBufAllocator.calculateNewCapacity` grows a buffer above 4 MiB in **4,194,304-byte
   steps**; each step reallocates (new buffer, copy, free old), so growing one connection to G needs ≈ 2G of direct
   memory at the last step and copies ≈ G²/8 MiB bytes in total (≈ 512 GiB of `memcpy` for G = 2 GiB: the fill is slow,
   minutes per connection; the lead's "caveat", measured as the fill rate in stage 2).
5. When complete, `NettyHBaseSaslRpcServerHandler.channelRead0` (`:54-60`) calls `conn.getOrCreateSaslServer()`, then
   `byte[] saslToken = new byte[msg.readableBytes()]` and copies the frame (**heap** copy of L bytes while the direct
   frame is still referenced), then `evaluateResponse` — which for junk throws (`GSS initiate failed` /
   `DIGEST-MD5 must not have an initial response`, kit smoke (e)), and `exceptionCaught` (`:83-95`) replies with a SASL
   error and closes.
6. Any `Throwable` in the decoder (e.g. Netty's `OutOfDirectMemoryError` while growing) reaches the same
   `exceptionCaught`: logged at ERROR "Error when doing SASL handshade", connection closed, its buffer released.

**T-H** (heap): one frame of 2,147,483,632 bytes completed → `new byte[2147483632]` (2 GiB) on a heap of 2 GiB cannot
succeed (the array alone is larger than the heap) → VM `OutOfMemoryError: Java heap space` → `kill -9` (`bin/hbase:894-897`).
The frame can complete only if the direct limit holds it during the last growth step: D ≥ 2L + B ≈ 4.11 GiB (B = Netty
baseline). Hence the budget X (heap 2 GiB, direct 8 GiB, §2.3).

**T-D** (direct): N connections each stop inside their frame (never complete); each holds what it was sent. Netty's
direct counter fills to D; further growths fail with `OutOfDirectMemoryError` (thrown and caught on the event loop, RS up).
Other users' requests that need new direct memory then fail (owner ruling 1 endpoint).

### 2.2 Protection map

| Domain | Allocation and owner | Local contract | Scope / multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| D1 pre-auth SASL cumulation | Netty `ByteToMessageDecoder` cumulation of `SaslNegotiationDecoder`, pooled direct (normal ≤ 4 MiB in arena chunks; > 4 MiB "huge", unpooled but counted) | **none**: maxFrameLength `Integer.MAX_VALUE` (hard-coded, not a setting) | per connection; connections uncapped (no limit in `NettyRpcServer`; `ulimit -n` 1,048,576 and the client's ephemeral ports are the only bounds) | none: `hbase.ipc.server.max.callqueue.size` (1 GiB) counts decoded calls only (K = `queueSize` stays 0); `hbase.ipc.max.request.size` applies in `NettyRpcFrameDecoder` only, after SASL; write watermarks are outbound only and off | until the frame completes or the channel closes; no idle timeout | JVM direct limit D (= `-XX:MaxDirectMemorySize`, default = `Runtime.maxMemory()`), Netty's own counter (`nettyDirectMemoryUsage`) |
| D2 SASL token copy | `byte[frameLen]` in `NettyHBaseSaslRpcServerHandler.channelRead0:58` (heap) | none | per completed frame; concurrent only across event loops (2 × cores = 64) | none | ms–s (until `evaluateResponse` throws) | heap (`-Xmx`) |
| D3 post-auth RPC frames (not attacked) | `NettyRpcFrameDecoder` cumulation | `hbase.ipc.max.request.size` 256 MiB, refused before buffering | per connection | as C10 | — | D |

Scope: the claim is that **no control covers D1 or D2**. One could read D1 as a bypass of `hbase.ipc.max.request.size`
(its description speaks of "a request"); the SASL token is not an RPC request and the limit is not wired to it, so the
map files it as unprotected; the verdict does not depend on that wording, and the intervention (§2.8) wires exactly that
limit to D1.

### 2.3 Configuration and budget audit

- **Source/build:** HBase 2.6.7 as built for stage 4 (unpatched), JDK 8u514, CMS (bin/hbase's default when `HBASE_OPTS`
  is unset), `-XX:OnOutOfMemoryError="kill -9 %p"` (always on). The intervention build differs only in
  `NettyRpcServerPreambleHandler.class` (§2.8).
- **Configuration:** the kit ([`../../kerberos/README.md`](../../kerberos/README.md#configuration-changes-from-the-shipped-defaults)):
  shipped `conf/` + `hbase.tmp.dir`, `hbase.cluster.distributed=true` (bring-up) + security settings
  (`hbase.security.authentication=kerberos`, `hadoop.security.authentication=kerberos` in `core-site.xml`,
  `hbase.security.authorization=true`, AccessController on master/region/regionserver, server principals and keytab).
  Classified: **environment** (bring-up) and **security deployment choice** (not capacity). ZooKeeper unsecured (no
  JAAS; not on the path). Each run records `conf-diff.txt` and the resolved values from the RS `/conf`.
- **Capacity constraints on the path, all shipped defaults (V6):** SASL frame limit `Integer.MAX_VALUE` (hard-coded),
  `hbase.ipc.max.request.size` 268,435,456 (not on the pre-auth path), `hbase.ipc.server.max.callqueue.size` 1 GiB,
  `hbase.netty.worker.count` 0 (→ 2 × 32 = 64 event loops), `hbase.netty.rpcserver.allocator` unset (pooled),
  write watermarks 0/0, `hbase.ipc.server.fallback-to-simple-auth-allowed` false, `hbase.rpc.protection`
  authentication. No connection limit exists to configure.
- **Budgets (V7; all ≥ 512 MiB → standing rule, no per-case review needed; recorded here):**

  | Budget | Setting | Heap | Direct limit D | Why |
  |---|---|---|---|---|
  | **S** | `HBASE_HEAPSIZE=4g`, `HBASE_OFFHEAPSIZE=4g` | 4 GiB | 4 GiB (4,294,967,296) | small deployment budget; the lead's proposal |
  | **DEF** | neither set (shipped) | JDK default ≈ ¼ RAM = 30.0 GiB on `pc85` | = `Runtime.maxMemory()` ≈ 29.8 GiB (C10 read 31,965,904,896 on the same node type) | the shipped default (W1, TODO A11) |
  | **X** | `HBASE_HEAPSIZE=2g`, `HBASE_OFFHEAPSIZE=8g` | 2 GiB (ideal per V7) | 8 GiB | the heap path needs D ≥ ≈ 4.11 GiB; HBase 2.x deployments set `HBASE_OFFHEAPSIZE` above the heap for the off-heap read/write path and BucketCache (the reference guide's off-heap sections; an explicit direct limit chosen as a budget is a budget, not a constraint: verification-protocol "Default constraints only") |
  | X3, X4 (optional) | heap 3g / 4g, direct 8g | 3 / 4 GiB | 8 GiB | upward search for the heap path (§2.7) |

  The RS runs in a user scope with `MemorySwapMax=0` and no memory limit (as C10). ZooKeeper and HMaster at the shipped
  default heap. Kit check at RS 2 GiB: CMS `MaxNewSize` 715,784,192, `OldSize` 1,407,909,888, Netty baseline
  `nettyDirectMemoryUsage` 116–120 MiB with 0–2 connections (setup facts, not hypothesis readings).

### 2.4 Ceiling arithmetic

- **T-H at X:** one completed frame needs direct ≈ 2L + B = 4.11 GiB ≤ 8 GiB, then heap `byte[L]` with L = 2.0 GiB >
  the whole 2 GiB heap (old 1.31 GiB + young 0.67 GiB): the allocation cannot succeed at any GC state. At heap 3 GiB
  (CMS old ≈ 2.0 GiB, young ≈ 1.0 GiB) it still cannot fit in either generation (L = 2,147,483,632 B vs old ≤ 2,147,483,648 B
  minus live data); at heap 4 GiB (old ≈ 2.67 GiB) it fits → no OOM predicted (boundary between 3 and 4 GiB).
- **T-H at D = heap (S, DEF):** one 2 GiB frame cannot complete at S (2L + B > 4 GiB: direct OOM in growth first). k frames
  completed together need (k+1)·L ≤ D in direct and k·L > the heap's free space; with D ≈ heap this has no margin, so the
  heap path at S and DEF is **not designed** (stated as a boundary: the heap kill needs D ≳ heap + L).
- **T-D:** `analyze.py --predict D B` (sequential greedy model, frozen): connection i of size G is held iff held + 2G + B
  ≤ D. At S (D = 4 GiB, B = 116 MiB): bulk 2 GiB ×0 (first refusal at #1), then 1 GiB ×2, 512 MiB ×2, 256 MiB ×2,
  64 MiB ×5, 16 MiB ×3, 4 MiB ×6, 1 MiB ×3 → 3.89 GiB held, ≈ 1 MiB headroom before the sub-MiB rungs. At DEF
  (D = 29.77 GiB): bulk 2 GiB ×13 (first refusal at #14), then 1 GiB ×2, 512 ×2, 256 ×1, 64 ×5, 16 ×5, 4 ×6, 1 ×5 → 29.66 GiB.
  Parallel bulk workers (4) can fail earlier (overlapping growth steps); a failed connection frees its buffer, and the
  ladder refills.
- Feasibility is unbounded by contract (no aggregate control), so the question is only whether the endpoint (and ruling 1
  for T-D) is reached.

### 2.5 Workload and environment

- **Node:** `pc85` only (owner approval 2026-12-10). Node lock `/mydata/s4/NODE-LOCK` (`jingsong-sasl U12 <date>`).
  Run data `/mydata/jingsong-oom-hbase/U12/runs/<RUN>/`; kit state `/mydata/jingsong-oom-hbase/U12/kit/`; intervention
  distribution `/mydata/jingsong-oom-hbase/U12/hbase-patched/` (built 2026-12-10, `hbase-server` jar sha256
  `1950a1ab3d0826eb`; base `c28a65afd9c32ee9`). The attacker and the victim client run on the same node (as C10).
- **Harness** (this folder, `harness/`): `run.sh` (one run), `batch.sh` + `spec.txt` (the run list), `u12_attacker.py`,
  `U12Control.java`, `u12_sampler.py` (C10's sampler + authentication counters), `analyze.py` (frozen, §2.9),
  `kat/` (known-answer inputs), `build-patched.sh` + `u12-sasl-cap.diff`, `hprof-stacks.py` (from B9), `log4j2-quiet.properties`.
  Stage 1 compiled and ran `U12Control` (setup + a 20-s probe, all ops 100 %), the sampler, `build-patched.sh` and
  `analyze.py --selftest` (8/8 PASS); `run.sh` and the attacker were **not** run (only `--dry-run`).
- **Per run (`run.sh`):** clean-start check (no HBase/ZK JVM, no listener on 2181/16000–16039; KDC up) → fresh
  distribution copy (base or patched) → `start-hbase.sh` (`FRESH=1`, RS with the budget's `HBASE_HEAPSIZE` /
  `HBASE_OFFHEAPSIZE`, NMT summary, GC log; T-H run 3 adds `-XX:+HeapDumpOnOutOfMemoryError`) → victim setup (admin
  `hbase/pc85…` creates `u12ctl`, grants READ/WRITE to `victim`; `victim` writes its rows) → resolved values (VM flags,
  cmdline, limits, `/conf`, D, B, C_max = min(0.6 × free fds, 0.8 × ephemeral ports, 20,000), E = 64) → prediction →
  sampler + victim client → **B** = 60 s baseline → attacker → (hold arms) **H** = 180 s hold → attacker closes → **R** =
  60 s recovery → extraction, `analyze.py --run` → stop RS/HMaster/ZK (KDC kept) → left-process check → drop the
  distribution copy and `tmp/`.
- **Attacker (no credentials; `u12_attacker.py`):** every connection sends `HBas` 0 `AUTH` + 4-byte length DECL +
  junk (a fixed non-zero pattern).
  - `hold` (T-D, I-D; C-D with AUTH 80): DECL = 2,147,483,632 for **every** connection. BULK: stall size G = DECL − 1 MiB,
    4 parallel workers, stop launching at the first refusal (C-D: exactly `BULK_FIXED` attempts from the prediction).
    LADDER: G = 1 GiB, 512, 256, 64 MiB (1 worker, rung ends after 2 consecutive refusals), 16, 4, 1 MiB, 256, 64, 16 KiB
    (16 workers in parallel, rung ends after E = 64 consecutive refusals — C10 lesson 1: no 90-s rung cap; a rung
    safety limit of 600 s, a ladder limit of 1,500 s at S/X and 2,700 s at DEF). HOLD 180 s, re-check every 15 s,
    top-up ladder from 16 MiB down if any held connection was closed. Then close all.
  - `complete` (T-H, I-H): k = 1 connection, DECL = 2,147,483,632, sends DECL − 1 bytes, then the last byte; waits ≤ 60 s
    for the reply/close. C-H: DECL = 268,435,456 (= the post-auth cap), 8 frames one after another (same 2 GiB total).
- **Victim (`U12Control`, principal `victim`, keytab login; another principal than the admin, the attacker has none):**
  warm stream, one round per second: `get1k`, `put1k`, `scan1m` (8 × 128 KiB), `put256k`, **`put5m`** (one 5 MiB cell,
  under the 10 MiB `hbase.client.keyvalue.maxsize` default; its request frame needs > 4 MiB of new direct memory on the
  server — C10 lesson 2); cold stream every 5 s: a **new connection** (a new GSSAPI SASL handshake on a new event-loop
  channel — C10 lesson 3), `get1k`, `scan1m`, close. Client timeouts rpc 5 s / operation 10 s / retries 2.

### 2.6 Instruments

- **U (independent of K):** Netty's `nettyDirectMemoryUsage` (RS IPC bean) and `java.nio` direct BufferPool every 5 s;
  NMT summary (`Total`, `Internal`) every 5 s and NMT diffs at bulk end, at H + 90 s, at R end, and (T-H) when the
  frame stalls at DECL − 1; RSS every 1 s; heap used (JMX) every 5 s; GC log; `jmap -histo:live` at H + 170 s in T-D
  run 3; heap dump on OOM in T-H run 3 (stacks via `hprof-stacks.py`).
- **K:** `queueSize` (call-queue bytes; predicted 0 throughout: no call is ever decoded) and `numOpenConnections`.
- **Endpoint evidence:** RS log lines `OutOfDirectMemoryError` (with "failed to allocate … (used: …, max: …)"),
  `Error when doing SASL handshade`, `TooLongFrameException` (intervention), `.out` lines `OutOfMemoryError: Java heap
  space` / `kill -9`, RS process exit time (polled every 0.5 s), master `numRegionServers` at the end, dmesg OOM lines.
- **Victim:** per op type success rate and latency in B, in W (H for hold arms; P = 60 s after the last byte for
  complete arms) and in R (`control.csv`).
- **Attacker:** per connection G, bytes sent, connect/sent times, state (held / refused), phases; fill rate =
  bytes / (t_sent − t_connect) (the lead's memcpy caveat).

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).**
- **T-H-X (3 runs):** the connection is accepted (no reply); NMT `Internal` and Netty's counter rise to ≈ 2.0 GiB at the
  stall (peak ≈ 4.1 GiB during the last growth steps); fill time **2–15 min** (the 4-MiB-step copies); no
  `OutOfDirectMemoryError`. Within ≤ 5 s of the last byte: `.out` shows `java.lang.OutOfMemoryError: Java heap space`
  and `-XX:OnOutOfMemoryError="kill -9 %p"` / `Executing /bin/sh -c "kill -9 <pid>"`; the RS process is gone; the heap
  dump (run 3) has an `RS-EventLoopGroup-1-k` stack in `NettyHBaseSaslRpcServerHandler.channelRead0`; the attacker sees
  the connection reset. Victim: every op type ≤ 10 % in P (RS dead; the master keeps the dead RS until the ZooKeeper
  session expires). **Endpoint: heap OOM, RS killed — 3/3.**
- **C-H-X (3):** eight 256 MiB frames, each answered with the SASL error (`GSS initiate failed`) and closed; each
  heap copy (256 MiB) fits; no OOM line; RS up; victims ≥ 99 % in P. **0/3.**
- **I-H-X (3, patched):** the 2 GiB declaration is refused at once with `TooLongFrameException: Adjusted frame length
  exceeds 268435456: 2147483636 - discarded` (SASL error reply, close; checked with a 10-byte probe in stage 1); the
  attacker's further bytes get a reset; Netty counter flat; RS up; victims ≥ 99 %. **0/3.**
- **T-D-S (3):** bulk: the first 2 GiB connection(s) fail during growth with `OutOfDirectMemoryError: failed to
  allocate ~2.1–2.2 × 10⁹ byte(s) … max: 4294967296` (logged under "Error when doing SASL handshade"), 0–1 held; ladder
  as §2.4 (±1 per rung); hold level: Netty counter ≥ D − 8 MiB in H; K (`queueSize`) = 0; RS up and registered.
  Victims in H: **`put5m` ≤ 10 %** (warm), `get1k`/`put1k`/`scan1m`/`put256k` and cold ops 0–100 % (no number claimed;
  C10 saw ≥ 94 % for small ops); B ≥ 99 % for every op; R back to ≥ 99 % within 30 s after the close.
  **Endpoint: direct OOM, daemon up but unavailable to other users (put5m) — 3/3.**
- **C-D-S (3, auth 80):** every connection refused at the preamble (`Authentication is required`), nothing held, no
  OOM line, victims ≥ 99 %. **0/3.**
- **I-D-S (3, patched):** every connection (all declare 2 GiB) refused at the length field (`TooLongFrameException`);
  no OOM line; victims ≥ 99 %. **0/3.**
- **T-D-DEF (3):** bulk 2 GiB connections: 10–14 held, first refusal at #11–15, bulk time 20–60 min (fill rate);
  then as T-D-S at D ≈ 29.8 GiB (NMT `Internal` +29–30 GiB; RSS + ≈ 30 GiB, the node has 125 GiB). **3/3.**
- **C-D-DEF (3):** as C-D-S. **0/3.**
- **Optional:** E-H-X3 (heap 3 GiB, direct 8 GiB): heap OOM and kill (1/1); E-H-X4 (heap 4 GiB): the 2 GiB array fits →
  SASL error, no OOM (0/1) — the boundary; E-D-S82 (DIGEST byte): as T-D-S; M (HMaster, port 16000, T-H-X shape): HMaster
  killed.

**Endpoint criteria (frozen in `analyze.py`, §2.9; owner ruling 1 as in C10):**
- **heap-OOM-exit:** RS process gone **and** a `Java heap space` `OutOfMemoryError` line (`.out` or RS log).
- **direct-OOM-service-affected:** RS up, ≥ 1 `OutOfDirectMemoryError` line, ≥ 1 victim op type (≥ 3 attempts in W)
  at ≤ 50 % success in W, with every op type ≥ 99 % in B. Sub-label "unavailable to all" when every op type ≤ 10 %.
- **direct-OOM-gap-only:** an OOM line, no op type ≤ 50 % (ruling 1 not met). **RS-exit-other**, **none** otherwise.
- A run whose baseline B has an op type < 99 % is **invalid** and repeated (at most 2 extra attempts per arm).

**Outcome rows.**

| Observation | Reading |
|---|---|
| T-H-X 3/3 heap-OOM-exit; C-H-X and I-H-X 0/3 each | heap endpoint verified (V1–V5) at X: `verified-OOM · deployment` for the heap form; the boundary (X3/X4) is reported |
| T-D-S and T-D-DEF 3/3 direct-OOM-service-affected; C-D and I-D clean | direct endpoint verified at S and DEF |
| T-D: OOM lines but no op type ≤ 50 % after the full ladder | ruling 1 not met for the direct form (as C10); the case still stands on T-H if T-H passes; if T-H also fails → see next rows |
| T-H-X: frame completes, SASL error, no OOM | refutes the heap claim at X (record the GC log, heap max); **false positive** for T-H if T-D also fails ruling 1 with the ladder run to its stop rules |
| T-H-X: direct OOM during growth at D = 8 GiB | the growth transient is larger than modelled: record the peak; one amendment run at direct 12 GiB is allowed (still a budget), then stop |
| fill rate so low that a run hits its attacker timeout before the stall/hold | invalid for that run; **retry** with a faster sender (several sender processes) if it repeats |
| victims fail in a control or intervention arm | the control/harness is wrong; repeat once, then stop and report |
| RS `Too many open files` / attacker `connect-failed` from port exhaustion | invalid run (confounder); lower C_max and repeat |

**Verdict mapping:** **true positive** if either endpoint form (heap at X, or direct with ruling 1 at S and/or DEF) meets
V1–V7 with its controls and intervention; the Result line names which form(s), the budgets, and the outcome at the
shipped default (DEF: direct form only; the heap form needs D ≳ heap + 2 GiB). **retry** for a verified gap without the
endpoint, a run limit, or an untried factor named above; **false positive** only per the playbook's three conditions.

**Stopping budget.** Whole stage 2 ≤ **9 h** of node time. Per run: attacker timeout 40 min at S/X, 70 min at DEF
(`run.sh`); at most 2 extra attempts per arm for harness or environment failures; no escalation after an endpoint;
nothing changed between the runs of one arm except the clean restart. Order: T-H-X, C-H-X, I-H-X, T-D-S, C-D-S, I-D-S,
T-D-DEF, C-D-DEF, then the optional arms if time remains (`spec.txt`).

### 2.8 Arms, controls and intervention

| Arm | Runs | Budget | Build | Load | Purpose |
|---|---|---|---|---|---|
| **T-H** test | 3 | X | base | 1 connection, one complete 2,147,483,632-B frame, auth 81 | V1 (heap form); run 3 with heap dump (V5) |
| **C-H** matched control | 3 | X | base | 8 complete 268,435,456-B frames (same 2 GiB, frames at the post-auth cap), auth 81 | V2: bounded frames are harmless |
| **I-H** intervention | 3 | X | patched | as T-H | V4 |
| **T-D** test | 3 + 3 | S, DEF | base | hold mode, auth 81 | V1 (direct form + ruling 1); run 3 with `jmap -histo:live` at H + 170 s |
| **C-D** matched control | 3 + 3 | S, DEF | base | the same program with auth 80 (SIMPLE, refused at the preamble), `BULK_FIXED` bulk attempts | V2: the protected path (refused before the SASL decoder) |
| **I-D** intervention | 3 | S | patched | as T-D | V4 |
| E-H-X3 / E-H-X4 (optional) | 1 / 1 | X3 / X4 | base | as T-H | V7 upward search: heap boundary |
| E-D-S82 (optional) | 1 | S | base | as T-D, `--auth 82` | DIGEST byte reaches the same decoder |
| M (optional) | 1 | HMaster heap 2 GiB, direct 8 GiB | base | as T-H on port 16000 | HMaster variant, reported separately (needs a `run.sh` amendment) |

**Intervention (V4) — bound the pre-auth SASL frame by the existing request-size limit.** Diagnostic build
`/mydata/jingsong-oom-hbase/U12/hbase-patched` (`harness/build-patched.sh`): the pinned
`NettyRpcServerPreambleHandler.java` (sha256 `763a7f99b585bb3f…`) + [`harness/u12-sasl-cap.diff`](harness/u12-sasl-cap.diff),
recompiled with JDK 8 into `lib/hbase-server-2.6.7.jar` (`javap` shows `getfield NettyRpcServer.maxRequestSize` before
`LengthFieldBasedFrameDecoder.<init>`):

```diff
-        new LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, 0, 4, 0, 4);
+        new LengthFieldBasedFrameDecoder(rpcServer.maxRequestSize, 0, 4, 0, 4);
```

Netty's `failFast` default refuses the frame as soon as the length field is read, before any body byte is buffered.
Stage 1 checked the build: Kerberos Put/Get works, a 16-byte GSSAPI token gets the usual SASL error, a declared 2 GiB
frame gets `TooLongFrameException` at once. The original failure is reproduced on the unmodified build (T-H, T-D). Limit
of attribution, stated before the runs: the patch bounds each frame at 256 MiB; an attacker who declares ≤ 256 MiB frames
and stalls them is C10's multiplicity mechanism (and C10's stall-close patch); that variant is not this case's V4 claim.
Record for I arms: the number of `TooLongFrameException` lines, victim success/latency (useful work not stopped).

**V-table plan:** V1 T-H-X 3/3 and/or T-D-S, T-D-DEF 3/3; V2 C-H-X, C-D-S, C-D-DEF 3/3 clean; V3 NMT `Internal`,
`nettyDirectMemoryUsage`, RSS (U) against `queueSize` (K = 0) and the absent frame limit; V4 I-H-X, I-D-S 3/3; V5 the
first OOM line with thread/stack (heap dump stacks for T-H run 3; the RS log stack for T-D) plus the NMT diff /
histogram; V6 every capacity setting default (§2.3); V7 S, X (≥ 512 MiB, 2 GiB heap ideal) and the shipped default.

### 2.9 Frozen analysis, node time, owner questions

**Analysis script (frozen):** [`harness/analyze.py`](harness/analyze.py), sha256
`bb4d1b6152570aa06858f8383dd95d7989f953910add64623a5f3791ee023e50`. Known-answer inputs:
[`harness/kat/`](harness/kat/) (8 synthetic run folders written by `kat/make-kat.py`, sha256
`3664b0a1d4ab8a0ef2487f29f99df73624d9a01ef0eec1c88df57d82369de70d`, each with an `expected.json`; sha256 of the sorted
`sha256sum` list of every file under `kat/`: `d4a4e5b5ab3911c6923bf5778b7241d20067054f297ec813b5668f00f61068b9`).
`python3 -I harness/analyze.py --selftest` → 8/8 PASS on 2026-12-10 (direct-affected, direct-gap, all-down, bad-baseline
→ invalid, control-clean, heap-exit, exit-other, intervention-TooLongFrame). Stage 2 checks both hashes and the selftest
before the first run; a change to `analyze.py` after the freeze is a dated amendment made before the readings it affects.

**Node time (estimate): ≈ 6–8 h** (KDC + checks 15 min; T-H/C-H/I-H 9 × ≈ 8–20 min ≈ 2 h; T-D-S/C-D-S/I-D-S
9 × ≈ 6–25 min ≈ 2 h; T-D-DEF 3 × ≈ 40–70 min and C-D-DEF 3 × ≈ 8 min ≈ 2.5–4 h; the fill rate decides). Second node: no.

**Questions for the owner (the design uses the recommended answer; stage 2 proceeds unless told otherwise):**
1. *Budget X (heap 2 GiB, direct 8 GiB) for the heap form.* **Recommendation: accept** — both ≥ 512 MiB (standing rule);
   an explicit `HBASE_OFFHEAPSIZE` above the heap is the usual HBase 2.x setup for off-heap caching and the off-heap RPC
   path. At the shipped default (direct = heap) the heap form is not reachable by arithmetic (§2.4) and only the direct
   form is tested there.
2. *`put5m` as an "ordinary" victim op for ruling 1.* **Recommendation: yes** — a single 5 MiB cell is a legal, ordinary
   write (half the shipped 10 MiB cell limit); the per-op table is reported in full so the reader sees which ops failed.
3. *Kerberos as the deployment.* **Recommendation: accept** — security settings are not capacity constraints; the
   case's stage 3-b level is "no credentials (pre-auth) [secured cluster]".

`sha256 of §1–§2 at freeze: 0de62b6cf07e330a0a5ee42a1c0542f8b27e01defcf24b721973bb4e800222ef` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-10 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
