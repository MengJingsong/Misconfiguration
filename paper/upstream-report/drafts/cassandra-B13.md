# Cassandra B13 — protocol v5 stalled client: response frames overflow the networking pool  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Owner decision 2026-12-17 (O2):** sent from the owner's own university address and signed with the real name
  (replaces the pseudonym); plain-text version for pasting in [`outbox/`](outbox/README.md) (regenerate after edits).
  Pre-send re-check of issues and code done 2026-12-17 (`outbox/README.md`).

- **2026-12-10, client-certificate TLS run (pc26, shipped heap, `require_client_auth: true`;
  `../../../experiments/OOM-exp/cassandra/client-cert-tls/README.md`):** a client holding a valid certificate but no role reached the same direct-buffer OOM 3/3; the node was killed 2/3 (in run 3 the attack client stopped sending after one reset, the node kept serving with direct memory 94 % full). A client with no certificate is stopped at
  the TLS handshake 3/3. The report body's "not tested under client-certificate TLS" line should be replaced by this result.

- **Owner review 2026-12-12 (O2):** body updated — shipped-heap 3/3 (A17, `experiments/OOM-exp/cassandra/default-heap/B13/RESULTS.md`)
  added as its own section; the "not run: TLS" line replaced by the client-cert TLS result above; x86_64 noted.
  Decided: affected version stays "5.0.9 only" (4.0/4.1 not checked, not claimed); CASSANDRA-19535 stays (hedged).
  Still to do on the day of sending: re-check the `isWritable()` claim on `cassandra-5.0` / trunk and that
  CASSANDRA-11082 is still open.

- **Channel and address:** private email to `security@apache.org` (Cassandra's SECURITY.md; `security-policies.md` §1).
  Owner decision 2026-12-10 (`README.md` status line and §2 "Channel"): private report that **cites** CASSANDRA-11082;
  no comment or reproduction goes on the public issue.
- **Built from:** `paper/upstream-report/drafts/BRIEF.md`; `paper/upstream-report/README.md` (§2, §3);
  `paper/upstream-report/security-policies.md`; `experiments/OOM-exp/cassandra/cases/_INDEX.md` (B13 row);
  `experiments/OOM-exp/cassandra/cases/networking_cache_size--v5-stalled-client-frame-overflow/networking_cache_size--v5-stalled-client-frame-overflow.md`
  (Summary, §1, §2.1, §2.8, §3.1, §3.2, §4); `experiments/OOM-exp/cassandra/stage3-jira-check/B13.md`;
  `experiments/OOM-exp/cassandra/stage3b-client-trigger/B13.md` (analysis and "3-b confirm" sections);
  source at `systems/cassandra/source` (`build.xml` `base.version` = 5.0.9). Every permalink line was checked there.
- **Claims to double-check before sending:**
  - Pre-auth arm: 2/2 direct OOM at +346.5 s / +345.3 s, 33.4 M / 33.2 M refused requests, ≈ 96 k/s offered over 16
    connections, ≈ 63 B held per refusal, refusal text `Unexpected message QUERY, expecting SASL_RESPONSE` —
    `stage3b-client-trigger/B13.md`, "Arms and runs" (PA-2, PA-3) and the claims table.
  - Login role with no grants 2/2 (+232–233 s, `system_schema.columns`, 31,343-B reply, 320 requests/s); SELECT-only role
    1/1 (+41.0 s) — same table (L-AUTH-2/3, T-AUTH-1).
  - Security settings of the 3-b runs: `PasswordAuthenticator` + `CassandraAuthorizer`, every capacity setting at default,
    heap 2 GiB, direct 2 GiB — `stage3b-client-trigger/B13.md` "Setup".
  - Default-auth runs: 3/3 at 37.7–38.2 s; matched control (320 instead of 1,280 requests) 0/3 at 52.5 % of the direct
    limit; intervention 0/3, direct use ≤ 32.7 MiB; also OOM at 4,096 / 7,936 / 15,872 MiB direct (1/1 each, 73.8 /
    143.3 / 286.0 s) — case file §3.2 and §4.
  - Holder at failure: 16,545–16,547 `ChannelOutboundBuffer$Entry`, pool at 128 MiB, overflow ≈ 1,873 MiB — case file §3.2/§4.
  - Victim tenant 0 % success from the first OOM, node stays down (5/5 endpoint runs) — 3-b "Victim tenant's view".
  - Pre-auth requests are dispatched and refused in `Dispatcher.processRequest` → `ServerConnection.validateNewMessage`
    (`Dispatcher.java:412`, `ServerConnection.java:69-72`): read in the source for this draft; the report's statement
    that the tested patch also covers the pre-auth form is **by code only** (the intervention was run only with the
    data-read form, under default auth).
  - "No `isWritable()` in `org.apache.cassandra.transport` on `cassandra-5.0` head and trunk" — `stage3-jira-check/B13.md`
    (checked 2026-11-24); re-check on the day of sending.
- **Open questions for the owner:**
  - **Affected versions.** Only 5.0.9 was run. The draft says "5.0.9 tested; same code on `cassandra-5.0` head and trunk
    by inspection". 4.0/4.1 also speak protocol v5 but were not checked in our files; add them only after checking.
  - **Cassandra's security model baseline** also lists TLS. Our runs used no client-to-node TLS
    (`client_encryption_options` not set in either case file). By reasoning the pre-auth form does not depend on TLS
    (an attacker can complete a TLS handshake without credentials unless client certificates are required), but this
    was **not run**; decide whether to say so (the draft states it as untested).
  - **"Repeatable on every node"** is analysis only (all runs single-node); the draft says so.
  - **Small disagreement between files:** the 3-b file's analysis header still says label `data role` and "Stage 3-a:
    pending"; its later "Updated label" (pre-auth, confirmed) and the `_INDEX.md` row supersede it. The draft uses the
    confirmed pre-auth label.
  - **Test machine:** stage 2 and 3-b ran on aarch64 nodes (8 cores, 64 GiB RAM). Described generically; no x86_64 run
    of the OOM endpoint exists (the phase-1 stage-4 x86 run saw the held frames but never approached the limit).
  - **Identity in the attachments:** the scripts carry internal labels (case ID `B13` in docstrings and environment
    variable names, "stage-4", "3-b confirm", "case 9c", a default `~/cassandra-run3` path in `driver_path.py`). Strip or rename
    them before attaching.
  - Whether to mention CASSANDRA-19535 at all (closed Cannot Reproduce; only "possibly" the same mechanism). The draft
    mentions it once, hedged.
- **Attachments to prepare (private report only):** prepared 2026-12-10 in [`attachments/cassandra-B13/`](attachments/cassandra-B13/): scrubbed `v5_nonreading_client.py` (was `v5_nonreading_client.py`), `v5_preauth_check.py` (was `v5_preauth_check.py`), `driver_path.py` (was `driver_path.py`) and `README.txt`; `SCRUB-NOTES.md` there lists every change and is **not** to be attached. Rename the files in the report body to match.

---

**To:** security@apache.org
**Subject:** Apache Cassandra 5.0.9: unauthenticated native-protocol v5 client can exhaust direct memory and stop a node (outbound frames held without limit for a non-reading client)

Hello Cassandra security team,

We would like to report a resource-exhaustion issue in Cassandra's native transport. It is related to the public issue
CASSANDRA-11082 (open since 2016), but that issue describes it as a slow-reader problem of authenticated clients with
large responses. We found that it can be triggered **before authentication**, with `PasswordAuthenticator` and
`CassandraAuthorizer` enabled, by a client that holds no credentials and needs no schema or data. That is why we are
reporting it privately rather than adding to the public ticket.

**Summary**

Over native protocol v5, every response is copied into frames taken from the `networking` `BufferPool`. Frames are
written to the channel at once; nothing in `org.apache.cassandra.transport` checks `Channel.isWritable()`, and the
request's in-flight capacity is returned as soon as the response is framed. If a client keeps sending requests but
never reads its socket, every response frame stays in the channel's Netty outbound buffer. Once the pool reaches
`networking_cache_size` (128 MiB at default), each further frame is an unpooled `ByteBuffer.allocateDirect` buffer that
no limit checks. The only bound is `-XX:MaxDirectMemorySize`. When it is reached, the node throws
`OutOfMemoryError: Direct buffer memory`, `JVMStabilityInspector` forces a heap OOM, and the shipped
`-XX:OnOutOfMemoryError="kill -9 %p"` ends the process.

On an unauthenticated connection the server still answers every `QUERY` with a small error
(`Unexpected message QUERY, expecting SASL_RESPONSE`) and keeps the connection open. Those error replies are framed and
held in exactly the same way, so a client that never logs in can fill direct memory with refusals alone.

**Affected version**

Tested: Apache Cassandra 5.0.9, unmodified. By inspection, the `cassandra-5.0` branch head and trunk still contain no
writability check in `org.apache.cassandra.transport` (checked 2026-12-17); the recent `channel.isOpen()` checks in
`Flusher` on `cassandra-5.0` release frames only for closed channels, while here the channel stays open. Other branches and releases were not checked.

**At the shipped heap**

With no heap or direct-memory setting (`cassandra-env.sh` resolved heap 31,744 MiB and direct memory 15,872 MiB on a
32-core, 125 GiB x86_64 node, OpenJDK 11, G1), every capacity setting at its shipped default and the shipped
`AllowAllAuthenticator`, 16 non-reading v5 clients reached `OutOfMemoryError: Direct buffer memory` and the node was
killed in **3/3** runs, at 285.3–285.5 s. A matched control with a quarter of the requests stayed at 54 % of the direct
limit with no OOM. The pre-authentication form at the shipped heap is in the next section (client-certificate TLS).

**Who can trigger it (with authentication and authorization on)**

Configuration: `authenticator: PasswordAuthenticator`, `authorizer: CassandraAuthorizer`, every capacity setting at its
shipped default (`networking_cache_size` unset → 128 MiB, `native_transport_max_threads` 128, connection limits and
rate limiting off, `native_transport_timeout` 12 s), heap 2 GiB, `MaxDirectMemorySize` 2 GiB (a smaller budget, so each
run ends within minutes). Single node, clients on the same host over loopback. Test machine: an 8-core, 64 GiB aarch64
Linux node, OpenJDK 11, G1 with the shipped JVM options. The shipped-heap runs above and below were on x86_64 nodes.

What was run (16 protocol-v5 connections, each with a 64 KiB receive buffer, never reading after the handshake):

| Client privilege | Requests | Result |
|---|---|---|
| **None (pre-authentication):** `STARTUP` → `AUTHENTICATE`, never answered | `QUERY` messages, each refused with the 64-byte error above; ≈ 96 k/s offered in total | `OutOfMemoryError: Direct buffer memory`, node killed, **2/2** runs, at ≈ 345–347 s, after ≈ 33 million refused requests (≈ 63 bytes held per refusal) |
| Login role with **no permissions** | unpaged `SELECT * FROM system_schema.columns` (31,343-byte reply; readable by every role), 320/s in total | same endpoint, **2/2**, at ≈ 232–233 s |
| Role with `SELECT` on one table only | `SELECT` of a 3.5 MiB partition, 16/s in total | same endpoint, **1/1**, at ≈ 41 s |

In every run that reached the endpoint, a separate client on its own role and table, running 20 requests/s on the same
node, went from 100 % success to 0 % from the first OOM, and the node stayed down until restarted. The pre-auth
connections appear in `system_views.clients` with `username null` and `request_count` 1 however many messages were
refused, and the refusals write nothing to `system.log` or `debug.log`. Client metrics see nothing
(`Client.RequestsSize` ≈ 0, no paused connections). The networking pool logs
"Maximum memory usage reached (128MiB) for networking buffer pool" once.

With client-to-node TLS and client certificates required (`client_encryption_options.enabled: true`,
`require_client_auth: true`, same authenticator and authorizer, shipped heap 31,744 MiB / direct 15,872 MiB, 40-core
x86_64 node): a client that holds a valid certificate but no role sent the same pre-authentication traffic and the node
reached `OutOfMemoryError: Direct buffer memory` in **3/3** runs (≈ 2,700 s); the node was killed in 2/3, and in the
third the client stopped sending after one connection reset and the node kept serving with direct memory about 94 %
full. A client without a certificate was refused at the TLS handshake in 3/3 runs. So requiring client certificates
limits the trigger to certificate holders, but no Cassandra credential is needed.

Not run: multi-node clusters. The coordinator the client connects to is the one that fails; by code, the same client
can do this to every node it can reach.

The time to failure scales with the direct limit: with default authentication and the 3.5 MiB response we also reached
the endpoint at 4 GiB (74 s), 7.75 GiB (143 s) and 15.5 GiB (286 s, the shipped value; 3/3 in the runs above).

**Impact**

Availability: any host that can reach the native transport port can make that node's JVM run out of direct memory and
be killed, without credentials. All clients of that coordinator lose service, and the node needs an operator restart.
Under the shipped `AllowAllAuthenticator` the same holds for every client.

**Reproduction (prose; scripts attached)**

1. Start one node of 5.0.9 with `PasswordAuthenticator` and `CassandraAuthorizer`, all other settings default,
   `-Xmx2G -XX:MaxDirectMemorySize=2G`.
2. Open 16 TCP connections to port 9042 with a small receive buffer; on each, send `STARTUP` at protocol v5, receive
   `AUTHENTICATE`, and do not answer it.
3. On each connection, keep sending v5 `QUERY` messages and never read from the socket.
4. Watch JDK direct `MemoryUsed` and the networking pool's `OverflowSize` climb; at the direct limit the node logs
   `OutOfMemoryError: Direct buffer memory` from `BufferPool.allocate` on an event loop, then is killed.

A reproduction script is attached (`v5_nonreading_client.py` with its helper `driver_path.py`, which loads the Python driver bundled in the
Cassandra distribution; `v5_preauth_check.py` shows the refusal on a single connection). With a login role, sending large
reads instead of refused queries reaches the same point much sooner.

Matched control (default authentication, 3.5 MiB responses): the same 16 non-reading clients sending 320 instead of
1,280 requests held 1,076 MiB (52.5 % of the 2 GiB limit), flat, and did not fail (0/3), while 1,280 requests failed at
37.7–38.2 s (3/3). With clients that read, the same 1,280 responses were all delivered with direct use at most 48.6 MiB above idle. The
held memory follows the number of unread responses, not time.

**Root cause (source at the 5.0.9 tag)**

- The server sets a write-buffer water mark but only Netty reads the resulting flag; no transport code checks it:
  [`PipelineConfigurator.java#L139`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/PipelineConfigurator.java#L139).
- Large responses are cut into frames and each is written and flushed at once:
  [`Flusher.java#L163-L199`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Flusher.java#L163-L199)
  (`flushLargeMessage`),
  [`Flusher.java#L201-L206`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Flusher.java#L201-L206)
  (`writeAndFlush`); small replies (such as the pre-auth refusals) are packed into frames in
  [`Flusher.java#L294-L314`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Flusher.java#L294-L314)
  (`FlushBuffer.finish`).
- Frame buffers come from the `networking` pool:
  [`FrameEncoder.java#L64`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/FrameEncoder.java#L64).
- The request's capacity is returned right after framing, so inbound backpressure never engages:
  [`Flusher.java#L225-L250`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Flusher.java#L225-L250)
  → [`CQLMessageHandler.java#L500-L512`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/CQLMessageHandler.java#L500-L512).
- The pool refuses another slab at `networking_cache_size`
  ([`BufferPool.java#L443-L450`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/utils/memory/BufferPool.java#L443-L450)),
  and the caller then allocates the buffer unpooled
  ([`BufferPool.java#L923`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/utils/memory/BufferPool.java#L923)
  → [`BufferPool.java#L233-L239`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/utils/memory/BufferPool.java#L233-L239));
  the overflow counter is compared with nothing. The yaml describes the setting as the "Maximum memory to use for
  inter-node and client-server networking buffers"
  ([`cassandra.yaml#L730-L738`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/conf/cassandra.yaml#L730-L738);
  default in [`DatabaseDescriptor.java#L573-L574`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/config/DatabaseDescriptor.java#L573-L574)).
- Before authentication, a `QUERY` is still dispatched to the request executor and answered with an error, and the
  connection stays open:
  [`Dispatcher.java#L412`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Dispatcher.java#L412)
  → [`ServerConnection.java#L69-L72`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/ServerConnection.java#L69-L72).
- No connection limit per address or in total at default:
  [`Config.java#L289-L290`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/config/Config.java#L289-L290).

At failure (default authentication, 3.5 MiB responses) the heap held 16,545–16,547
`io.netty.channel.ChannelOutboundBuffer$Entry` objects; the pool was at 128 MiB and its overflow at ≈ 1,873 MiB, which
matches the ≈ 15,048 live unpooled 131,070-byte frame buffers.

**Fix we tested (offered as a suggestion)**

A diagnostic patch (not a proposed final design) in `Dispatcher.RequestProcessor.run()`
([`Dispatcher.java#L304`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/transport/Dispatcher.java#L304)):
if the channel is active and not writable, re-schedule the request 100 ms later instead of processing it. Under the
same load (default authentication, 16 non-reading clients, 1,280 requests of 3.5 MiB) it removed the failure in 3/3
runs: only the first response per connection was produced, direct memory use stayed at most 32.7 MiB above idle with no pool overflow,
and a reading client on the same node was served normally. The deferred requests stayed queued until the clients
closed, and were then answered `Overloaded`. Because the pre-auth refusals are produced on the same path
(`Dispatcher.java#L412`), the same check should cover them; we did not run the patch against the pre-auth client. A
real fix would also need to bound how long such requests wait. Independently, it may be worth closing or limiting a
connection that keeps sending non-authentication messages before authenticating.

**Related public issues**

- **CASSANDRA-11082** (Open since 2016-01-28), "netty's level hadn't prevent OOM when receiver handle slow": same holder
  (the channel outbound buffer of a non-reading client) and same missing `isWritable()` check. It predates protocol v5
  and does not cover the `networking` pool's unchecked overflow, which is why `networking_cache_size` does not bound
  this. More importantly, it assumes a client that can issue real requests; it does not say that an
  **unauthenticated** connection's error replies are enough. Its priority was lowered for lack of evidence.
- **CASSANDRA-15013** (fixed in 3.0.19, 3.11.5, 4.0) bounds request bytes in flight, not response bytes; its capacity is
  returned at framing, so it does not engage here.
- **CASSANDRA-19535** (Resolved, Cannot Reproduce), "Running with default configuration OOMs under light load": the same
  `OutOfMemoryError: Direct buffer memory` at `BufferPool.allocate(BufferPool.java:238)` on a native event loop at
  default settings. It may be a field instance of this mechanism; we cannot tell from the report.

We can provide the full run logs and are happy to test a candidate patch. We have not shared this outside this report.

Best regards,
Jingsong Meng
The Ohio State University
