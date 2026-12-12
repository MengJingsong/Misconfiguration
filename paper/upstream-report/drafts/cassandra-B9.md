# Cassandra B9 — v4 request frames held in Netty direct memory before the in-flight check  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **2026-12-12 (owner, O2): not sent on its own.** Its path (a) (after `STARTUP`) and the `OPTIONS` path are merged into
  [`cassandra-U2.md`](cassandra-U2.md), which is the one email to security@ for both. This file stays as source material.

- **2026-12-10, client-certificate TLS run (pc26, shipped heap, `require_client_auth: true`;
  `../../../experiments/OOM-exp/cassandra/client-cert-tls/README.md`):** U2 (same thread) was run under it: a client holding a valid certificate but no role took the node down 3/3 (Netty direct OOM at ~83 s, k* = 830–833, new connections 0 %, kill -9). A client with no certificate is stopped at
  the TLS handshake 3/3. The report body's "not tested under client-certificate TLS" line should be replaced by this result.

- **Channel and address / JIRA project:** private security report, email to `security@apache.org` (Cassandra
  `SECURITY.md`; `paper/upstream-report/security-policies.md` §1). Not to public JIRA or GitHub until a fix release.
- **Built from:** `paper/upstream-report/README.md` (§2, §3), `paper/upstream-report/security-policies.md`;
  `experiments/OOM-exp/cassandra/cases/_INDEX.md` (row B9);
  `experiments/OOM-exp/cassandra/cases/native_transport_max_request_data_in_flight--v4-frames-per-connection/native_transport_max_request_data_in_flight--v4-frames-per-connection.md`
  (case file: design §2, runs §3, verdict §4);
  `experiments/OOM-exp/cassandra/stage3-jira-check/B9.md`; `experiments/OOM-exp/cassandra/stage3b-client-trigger/B9.md`
  (code-reading walk and the 3-b confirm with authentication on); source lines checked in `systems/cassandra/source`
  (`build.xml` base.version 5.0.9).
- **Claims to double-check before sending:**
  - Stage-2 numbers (3/3 test, 0/3 control, 0/3 intervention, first error +2.26–2.40 s, Netty counter 1,280 MiB,
    in-flight counter 75–180 MiB, 0 paused connections): case file §3.4, §4.
  - Auth-on results (`PA-1`, `OPT-1`, `HS-auto`, each n = 1; times +0.65 s / +0.61 s / +6.24 s; victim 8.3 % / 10.0 % /
    62.4 % during, 0 % after): `stage3b-client-trigger/B9.md` "3-b confirm", Runs and Victim view tables.
  - The half-sent frame held 60 s with no server close (`SHAKE-hold`, 8 connections, ΔU 160 MiB flat): same file, Runs table.
  - The intervention tested only a **client-side** connection bound (same 128 requests over 8 connections); no server
    patch and no server-side connection limit was run (case file §2.8, §3.4). The other fix ideas in the report are
    marked untested; they are my wording, not from the files.
  - "5.0 branch head and trunk still check the limit after decode": `stage3-jira-check/B9.md` "Reason" (history read to
    2026-11-21). Earlier branches (4.0, 4.1) were **not** checked; the report says only "probably".
  - Permalink line numbers were checked against the local 5.0.9 tree; spot-check two or three on GitHub at tag
    `cassandra-5.0.9` before sending.
- **Open questions for the owner:**
  - **Platforms differ between the two run sets.** The 3/3 stage-2 runs (with control and intervention) were on an
    8-core aarch64 node with the shipped `AllowAllAuthenticator`; the auth-on runs were on a 40-core x86_64 node, n = 1
    each, with no control or intervention under auth. The report states both; keep or drop the aarch64 detail?
  - **Client TLS with client certificates** (`client_encryption_options` with `require_client_auth`) was not tested.
    By code it would stop a network actor without a certificate before any CQL frame is read; the Cassandra security
    model's baseline is described in our notes for internode, not client, mutual TLS (`security-policies.md` §1, read
    from a summary). If the team answers "out of scope without client mTLS", this is the point to discuss.
  - Direct budget: the 3/3 burst result needs `MaxDirectMemorySize` ≤ ≈ 1,280 MiB (set explicitly beside a 4 GiB heap);
    only the half-sent-frame variant (n = 1) reached the auto limit (15,872 MiB). The report says so; fine to lead with
    the half-sent variant as the main finding?
  - Sending from a non-identifying address (README §4, double-blind): confirm which account sends.
- **Attachments to prepare (private report only):** prepared 2026-12-10, shared with U2, in [`attachments/cassandra-B9-U2/`](attachments/cassandra-B9-U2/): scrubbed `v4_frames_client.py`, `cql_v4.py`, `prelogin_stall_client.py`, optional `v4_preauth_probe.py`, and `README.txt`; `SCRUB-NOTES.md` there lists every change and is **not** to be attached. Report body renamed to match (2026-12-10).

---

**To:** security@apache.org
**Subject:** Apache Cassandra: unauthenticated client can exhaust Netty direct memory with v4 frames read before any check (node killed)

Hello Cassandra security team,

I am reporting a resource-exhaustion problem in the native transport (CQL protocol v4) of Apache Cassandra. A client
that has no credentials can make a node run out of Netty direct memory; Cassandra then forces a heap
`OutOfMemoryError` and the shipped `-XX:OnOutOfMemoryError="kill -9 %p"` kills the JVM. It holds with
`PasswordAuthenticator` and `CassandraAuthorizer` enabled.

**Summary**

On protocol v4, a request frame of up to `native_transport_max_frame_size` (16 MiB) is accumulated whole in Netty's
pooled direct memory before Cassandra looks at it: before authentication, before the connection-stage check, and
before `native_transport_max_request_data_in_flight` is charged. Connections are unlimited by default, and there is no
idle timeout by default, so a client can hold about 16 MiB of direct memory per connection for as long as it wants.
Enough connections fill Netty's direct-memory counter (its limit is `MaxDirectMemorySize`).

**Affected version**

Tested: 5.0.9 (unmodified build of tag `cassandra-5.0.9`). By source reading, the 5.0 branch and trunk check the
in-flight limit at the same point, after the frame has been read; earlier branches with the same v4 pipeline are
probably affected but were not checked. Every capacity setting was at its shipped default
(`native_transport_max_concurrent_connections[_per_ip]` −1, `native_transport_idle_timeout` 0,
`native_transport_max_frame_size` 16 MiB, `native_transport_max_request_data_in_flight[_per_ip]` heap/10 and heap/40,
rate limiting off, `native_transport_allow_older_protocols: true`).

**Who can trigger it**

Anyone who can open TCP connections to the native port. With `authenticator: PasswordAuthenticator` and
`authorizer: CassandraAuthorizer` (all else shipped), a client with no role and no password reached the failure in two
ways: (a) frames sent after `STARTUP` → `AUTHENTICATE` without ever answering the challenge, and (b) `OPTIONS` frames
with a large body sent before `STARTUP`. Both were run, not only argued from the code. Client TLS with client
certificates was not tested; by code it would stop clients without a certificate before any frame is read.

**What was run**

1. *Burst, authentication on* (40-core x86_64 node, 125 GiB RAM, OpenJDK 11, single node, client on loopback; heap
   4 GiB, `MaxDirectMemorySize` set to 1,280 MiB): 128 connections from 16 source addresses, after `STARTUP` →
   `AUTHENTICATE`, each sent one ≈ 15 MiB EXECUTE frame at the same moment. Netty `OutOfDirectMemoryError` 0.65 s into
   the burst, forced heap OOM at 1.39 s, JVM killed at 2.87 s (1/1). The same burst as ≈ 15 MiB `OPTIONS` frames before
   `STARTUP` gave the same result (1/1, error at 0.61 s); there the in-flight counter never left 0, and the connections
   did not appear in `ConnectedNativeClients`.
2. *Half-sent frames, authentication on, automatic direct limit*: with `MaxDirectMemorySize` left to `cassandra-env.sh`
   (15,872 MiB on that node), about 1,000 connections each sent an ≈ 15 MiB frame minus its last byte and then stayed
   silent. Netty's counter was full (`used: 16642998272, max: 16642998272`) 6.24 s after the start and the JVM was
   killed at 8.98 s (1/1). No timing is involved: a separate check held 8 half-sent frames for 60 s, the server kept
   all 8 connections and the memory (about 160 MiB) the whole time.
3. *Service impact*: a separate legitimate role, writing and reading its own table at 20 operations/s on the same node,
   had 99–100 % success before each run, 8.3 % / 10.0 % / 62.4 % during runs 1a / 1b / 2, and 0 % after the kill until
   an operator restarts the node. It was never refused by authentication; its requests waited behind the event loops
   and then the process was gone.
4. *Repeated runs with matched control and a bounded-connection arm* (8-core aarch64 node, 62.7 GiB RAM, OpenJDK 11,
   shipped `AllowAllAuthenticator`, a normal driver client with a prepared INSERT of a 15 MiB blob; heap 4 GiB,
   `MaxDirectMemorySize` 1,280 MiB):
   - 128 connections × 1 request: Netty `OutOfDirectMemoryError` 2.26–2.40 s into the burst, JVM killed, **3/3**.
     At the last sample before the failure the in-flight counter (`RequestsSize`) held only 75–180 MiB, below its
     409.6 MiB limit, and no connection had been paused: the memory that failed was never charged.
   - Control, same frames over 32 connections: survived **3/3**, all writes OK.
   - Same 128 requests over 8 connections: survived **3/3**; the in-flight limit paused the connections as designed
     (peak 210 MiB) and all 128 requests completed.

At the automatic direct limit the full burst of 128 complete frames did not fail (1 run); only the half-sent variant
did. Untested: a node with exactly the `cassandra-env.sh` defaults of a small machine (e.g. 2,048 MiB direct on 8 GiB
RAM), and more than one node.

A reproduction script is attached (`v4_frames_client.py` with its helper `cql_v4.py`, Python standard library only; modes for the
burst, the half-sent frames and single-connection probes). I have not included it in this message body.

**Impact**

Availability. One client host that can reach the native port can kill any node it connects to, one after another or
at once, without credentials. Nothing is logged before the failure (no warning; `AuthFailure` and `ProtocolException`
do not move; requests refused for being in the wrong connection stage are not logged), and afterwards the log names
only source addresses. With RF 3 and QUORUM a cluster survives one killed node; killing two replicas of a range makes
it unavailable.

**Root cause** (permalinks at `cassandra-5.0.9`)

- The child channel allocator is a pooled direct allocator:
  [`CBUtil.java#L60`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/CBUtil.java#L60),
  [`PipelineConfigurator.java#L138`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PipelineConfigurator.java#L138).
  The shipped `-Dio.netty.allocator.maxOrder=11`
  ([`conf/jvm11-server.options#L145`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/conf/jvm11-server.options#L145))
  makes a nearly 16 MiB frame occupy one 16 MiB chunk.
- `Envelope.Decoder.decode` rejects only frames above the maximum frame size, and otherwise returns `null` until the
  whole body has arrived, so Netty's `ByteToMessageDecoder` keeps growing the cumulation buffer:
  [`Envelope.java#L428-L442`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Envelope.java#L428-L442).
  This decoder runs before `STARTUP` in
  [`InitialConnectionHandler.decode`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/InitialConnectionHandler.java#L67-L71)
  (an `OPTIONS` frame of any size up to the limit is read whole and answered, and the connection stays open,
  [`#L78-L96`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/InitialConnectionHandler.java#L78-L96)),
  and after `STARTUP` in the legacy pipeline
  ([`PipelineConfigurator.java#L391`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PipelineConfigurator.java#L391)).
- The connection-stage check runs only after the frame is complete and decoded:
  [`ServerConnection.validateNewMessage`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/ServerConnection.java#L61-L83),
  called at
  [`Dispatcher.java#L412`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Dispatcher.java#L412).
  The in-flight limit is charged after decode as well:
  [`PreV5Handlers.java#L82-L88`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PreV5Handlers.java#L82-L88),
  [`#L178-L187`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PreV5Handlers.java#L178-L187).
- Protocol v5 has a guard for exactly this (multi-frame messages are refused before the connection is READY,
  "This guards against being swamped with oversize messages from unauthenticated clients"):
  [`CQLMessageHandler.java#L537-L548`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/CQLMessageHandler.java#L537-L548).
  v4 has no counterpart, and v4 is accepted by default.
- No connection limit and no idle timeout by default:
  [`Config.java#L289-L290`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/config/Config.java#L289-L290),
  [`Config.java#L139`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/config/Config.java#L139);
  the handlers are added only when configured:
  [`PipelineConfigurator.java#L239-L250`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PipelineConfigurator.java#L239-L250).
- The `OutOfDirectMemoryError` from the event loop goes to `JVMStabilityInspector.inspectThrowable`
  ([`PreV5Handlers.java#L368`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PreV5Handlers.java#L368)),
  which forces a heap OOM
  ([`JVMStabilityInspector.java#L193-L206`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/utils/JVMStabilityInspector.java#L193-L206)),
  and `cassandra-env.sh` ships `-XX:OnOutOfMemoryError="kill -9 %p"`
  ([`conf/cassandra-env.sh#L209`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/conf/cassandra-env.sh#L209)).

The failing stack in every run: `PlatformDependent.incrementMemoryCounter` ← `PoolArena$DirectArena.newChunk` ←
`PoolArena.reallocate` ← `AbstractByteBuf.ensureWritable` ← `ByteToMessageDecoder$1.cumulate` ←
`ByteToMessageDecoder.channelRead` ← `EpollStreamUnsafe.epollInReady`, with
`failed to allocate 16777216 byte(s) of direct memory`.

**Fix suggestions**

Tested: bounding the number of connections that read a frame at once removes the failure. The same 128 requests over
8 connections instead of 128 survived 3/3 at the budget that failed 3/3, with all requests delivered (this was done on
the client side; a server-side connection limit was not run). Note that a per-IP limit alone would not be enough: the
runs used 16 and up to 138 source addresses.

Not tested, offered for discussion:
- a v4 counterpart of the v5 pre-READY guard: refuse (and close) frames above a small size before the connection is
  READY, which covers both unauthenticated paths;
- reserve a frame's declared body length against the in-flight limits when its header is read, before the body is
  buffered, and stop reading the channel if the reservation fails;
- a non-zero default `native_transport_idle_timeout` or a read timeout for a partially received frame, which ends the
  half-sent variant;
- a finite default for `native_transport_max_concurrent_connections`.

**Related public issues**

- CASSANDRA-15013 (fixed 3.0.19/3.11.5/4.0) introduced the v4 bytes-in-flight limit and pause; it is charged after
  decode, which is the gap here.
- CASSANDRA-20052 (fixed 4.1.8/5.0.3) bounds message size in the v5 path; v4 is a different path.
- CASSANDRA-12034 (fixed 3.8) routes Netty direct OOMs to `JVMStabilityInspector`; it explains why the node dies but
  not the holder.
- CASSANDRA-4265 (Won't Fix) is the same per-connection buffer × unlimited connections shape in the removed Thrift
  server.
- CASSANDRA-8670 (fixed 2.2) and CASSANDRA-21556 (open) concern Netty pool retention for large values and Netty memory
  metrics.

None of them reports request frames held in direct memory before any check, or a pre-authentication path to it.

Please let me know if you need more detail or the run logs.

Best regards,
