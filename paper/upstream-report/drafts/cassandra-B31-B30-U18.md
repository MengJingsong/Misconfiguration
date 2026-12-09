# Cassandra B31 + B30 + U18 — a forged internode peer exhausts the heap (one report, three paths)  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Channel and address / JIRA project:** public JIRA, project `CASSANDRA` (issues.apache.org/jira), filed from the
  account without the real name (README status 2026-12-10). Not `security@`: under Cassandra's security model
  (baseline includes `internode_encryption: all` with mutual TLS) this is out of scope, so the report is written as an
  OOM bug reachable under the shipped internode defaults, and says plainly that it does not hold with internode mTLS
  (`security-policies.md` §2, row 1).
- **Built from:** `paper/upstream-report/drafts/BRIEF.md`; `paper/upstream-report/README.md` (§1–§3);
  `paper/upstream-report/security-policies.md`; `experiments/OOM-exp/cassandra/cases/_INDEX.md` rows U18, B30, B31; case
  files `cases/ByteBufferUtil.read--forged-peer-declared-length-internode/…md` (U18; §Summary, §1.4, §2.1, §2.3, §2.8,
  §3.1–§3.7, §4), `cases/Message.deserializeParams--forged-peer-declared-count-before-size-check/…md` (B30; §Summary,
  §1.4, §2.1, §2.8, §3.1, §3.7, §4), `cases/MessagingService.messageHandlers--per-forged-peer-handlers-never-removed/…md`
  (B31; §Summary, §1.4, §2.1, §2.8, §3.1, §3.3, §3.5, §3.6, §4); `stage3-jira-check/{U18,B30,B31}.md`;
  `stage3b-client-trigger/{U18,B30,B31}.md` (mitigation tables, condition, blast radius). Every permalinked line was
  checked in `systems/cassandra/source` (5.0.9).
- **Claims to double-check before sending:**
  - U18 runs: 3/3 kill at 2,048 MiB, 1/1 at 8,192 MiB, 3/3 at 31,744 MiB; controls (well-formed 3/3, 768 MiB declared
    3/3) alive; intervention 3/3 alive — U18 case §3.3, §3.4, §3.7.
  - B30 runs: n = 2²⁸ kills 3/3 at 2,048 MiB and 3/3 at 3,200 MiB, survives from 3,328 MiB; n = 2³¹ − 1 kills 3/3 at
    2,048, 1/1 at 8,192, 3/3 at 31,744 MiB; controls 3/3 + 3/3; intervention 3/3 per flavour; secondary sites 1/1 each —
    B30 case §3.7, §4.
  - B31 runs: 3/3 OOM at 2,048 MiB at 144,520–144,545 claimed peers, 640–681 s; 14,149 B and 14 MBeans per peer;
    controls 367,000 one-peer handshakes 3/3 and 73,000 peers (1,045 MiB, flat) 3/3 alive; intervention 3/3; 8,192 MiB
    alive at the 1-h cap with 314,939 peers (4,263 MiB after GC); shipped heap not run — B31 case §3.3, §3.6, §4.
  - "Holds with TLS but no client auth; refused with `internode_encryption: all` + `require_client_auth: true` or
    `MutualTlsInternodeAuthenticator`; `dc`/`rack` not reliable": **code reading only, no mitigation arm was run** —
    `stage3b-client-trigger/B30.md` "Security settings that stop it", `B31.md` §2, `U18.md` lines 62–64.
  - "Unchanged on `cassandra-5.0`, `cassandra-6.0` and trunk (as of 2026-12-07)" — `stage3-jira-check/U18.md`
    "Fixed in a newer version?", `B30.md` same section, `B31.md` "Version check".
  - The reported times to death (seconds) mix runs with and without a heap dump being written — U18 §3.3 vs §3.4.
- **Open questions for the owner:**
  1. **VM-limit flavour as an OOM.** The single-frame kill at the shipped 31,744 MiB heap (U18 and B30) is the
     `Requested array size exceeds VM limit` flavour, counted under the 2026-12-06 ruling (made for Hadoop; applied to
     Cassandra by the coordinator; B19 had treated this flavour as diagnostic). Both case files ask the owner to confirm.
     The report states the facts (the JVM refuses the allocation, the shipped handler kills the node) without the label.
  2. **U18 heap-space flavour.** Kills at ≤ 2,032 MiB but not at 2,048 MiB (owner call 2 in U18 §4). The report mentions
     only the VM-limit flavour and the exploratory 17-frame run at the shipped heap; check you want the latter (1/1,
     exploratory) in a public report.
  3. **Level of detail.** The report names the verb (`READ_RSP`), the header parameter (`FORWARD_TO`) and the field
     (digest length / count) and the declared values, because maintainers need them to locate the bug, but gives no byte
     layout, CRC seed, flags word or handshake encoding. A competent reader could still build the trigger from the source
     in about an hour. If that is too much for a public issue under the defaults framing, replace the verb/parameter
     names with "a response message" / "a header parameter" and offer details on request.
  4. **Stage 3-a labels in the text.** U18 is `known-open (partial)`; the report says so via CASSANDRA-14433 and -12005.
     B30 is `known-fixed (incomplete)` by **owner ruling** (the agent's label was `new`); the report presents
     CASSANDRA-3017 as the fix this path bypasses. B31 is `new`. Check the 3017 wording matches your ruling.
  5. **JIRA commenters.** The stage 3-a files quote named committers (14433, 3017). The report quotes no person; it cites
     issue keys only.
  6. **Separate CPU note.** B31's side finding (`Collections.min` over all versions per handshake, O(n) per handshake,
     ≈ 30 of 32 event loops busy) is mentioned in one paragraph. B31 owner note 3 suggests a separate non-OOM note; drop
     the paragraph if you file it separately.
  7. **Affects Version/s.** Only 5.0.9 was run. The code of all three paths dates from the 4.0 messaging rewrite
     (CASSANDRA-15066; B30's `new long[count]` first appears in `310a48efcf`), so 4.0.x/4.1.x are likely affected but
     were not tested. I put only 5.0.9 in the field and mention trunk/6.0 from the source check.
  8. **Anonymity.** The machines are described generically; the forged `from` addresses are TEST-NET (192.0.2.x), which
     reveal nothing. No hostnames, LAN addresses, paths or names are in the report text.
- **Attachments to prepare (private reports only):** none (public JIRA). Reproduction "on request" only. If asked, the
  scripts would be `harness/u18peer.py` (U18), `harness/u19peer.py` (B30) and `harness/u20flood.py` (B31) from the case
  folders; they should go through a private channel, not as JIRA attachments.

---

**Project:** CASSANDRA
**Issue type:** Bug
**Component(s):** Messaging/Internode
**Affects Version/s:** 5.0.9
**Suggested priority:** Major (Normal severity if the project prefers: only reachable where the storage port is open to
non-members and internode mutual TLS is not configured)

**Summary:** An unauthenticated internode peer can exhaust a node's heap at the shipped internode defaults: unbounded
declared length (`ReadResponse` digest), unbounded declared count (`FORWARD_TO` header param), and per-peer inbound
handlers that are never released

**Description:**

### Summary

With the shipped internode settings (`AllowAllInternodeAuthenticator`, `internode_encryption: none`), any host that can
open TCP to a node's `storage_port` can complete the internode handshake while claiming any `from` address, and then
make the node run out of heap. The shipped `-XX:OnOutOfMemoryError="kill -9 %p"` then ends the process. We found three
independent paths; each has a missing bound in the messaging code, not only a missing authentication step:

1. **Declared length (`ReadResponse` digest).** One small unsolicited `READ_RSP` whose digest length declares close to
   2³¹ bytes makes `ByteBufferUtil.read` allocate the declared size before reading any byte. The internode limits charge
   the message at its 16 bytes on the wire.
2. **Declared count in a header parameter (`FORWARD_TO`).** One small message whose `FORWARD_TO` parameter declares a
   large count makes `ForwardingInfo`'s deserializer allocate `long[count]` and `ArrayList(count)`. This happens in
   `extractHeader`, i.e. **before** `internode_max_message_size` and the receive reserves are checked, and the message is
   never counted in the per-peer inbound metrics.
3. **Per-peer inbound state never released.** Every distinct `from` (address × port) claimed in a handshake creates an
   `InboundMessageHandlers` with 14 metrics registered as JMX MBeans and an `EndpointMessagingVersions` entry. Closing the
   connection releases only the per-connection handler; the per-peer set is released only by `Gossiper.removeEndpoint`,
   which never runs for an address gossip does not know. Handshake-only connections (no message) accumulate this state
   without limit.

To be clear about scope: this needs TCP reach to the storage port and the default internode security settings. We expect
(by reading the code; we did not run it) that all three are refused when `internode_encryption: all` is used with
`require_client_auth: true` and a cluster-only truststore, or with `MutualTlsInternodeAuthenticator`, or when a firewall
limits the storage port to cluster members. We are not reporting a problem with a cluster hardened that way. We report it
because the shipped defaults allow it, and because in each path a single peer can make the node allocate memory that no
internode limit accounts for. A buggy or misconfigured legitimate peer could hit the same paths.

Settings that do **not** stop it (code reading): `internode_encryption: all` with `require_client_auth: false` (any TLS
client completes the handshake and `AllowAll` admits it); `internode_encryption: dc` or `rack`, which decide whether TLS is
required from the *claimed* `from` (5.0.9 itself warns about this in `EncryptionOptions`,
[EncryptionOptions.java#L686-L697](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/config/EncryptionOptions.java#L686-L697));
native-protocol authentication and authorization (`PasswordAuthenticator`, `CassandraAuthorizer`), which are not on this
path.

### Environment

- Cassandra 5.0.9 (release source, built locally), single-node cluster.
- x86_64 Linux nodes (Ubuntu 22.04, kernel 5.15) with 125 GiB RAM, 40 cores (paths 1 and 2) and 32 cores (path 3);
  OpenJDK 11.0.33; G1 with the shipped `jvm11-server.options`.
- Every setting at its shipped default, including every capacity setting (`internode_max_message_size`, the receive
  queue/reserve capacities, `max_value_size`) and the shipped OOM handling. Only `listen_address` and `seeds` were set
  to the node's LAN address (needed for any multi-node cluster).
- Heaps: 2,048 MiB via `MAX_HEAP_SIZE`, plus 8,192 MiB and 31,744 MiB (31,744 MiB is what `cassandra-env.sh` resolves on
  these nodes when no heap is set).
- The forged peer ran on the same host and connected to the node's LAN address (not loopback). It claimed TEST-NET
  addresses (192.0.2.0/24) as `from`. The node never contacted a claimed address (no packets, no outbound connections, no
  DNS lookups were observed).

### Reproduction (outline; a reproduction is available on request)

**Path 1 (declared length).** One connection: handshake claiming one `from`, then one CRC frame (26 bytes) holding an
unsolicited `READ_RSP` whose digest length is 2³¹ − 1 and nothing after it.
- Result: `java.lang.OutOfMemoryError: Requested array size exceeds VM limit` on a `Messaging-EventLoop` thread at
  `ByteBufferUtil.read` ← `readWithVIntLength` ← `ReadResponse$Serializer.deserialize`, then `kill -9` by the shipped
  handler: **3/3 at 2,048 MiB, 1/1 at 8,192 MiB, 3/3 at 31,744 MiB**, within 2–8 s of the frame.
- Controls on the same connection type: three well-formed `READ_RSP` messages → node up (3/3); the same message declaring
  768 MiB → a 768 MiB `byte[]` is allocated, `EOFException` is logged, node up (3/3).
- Without the VM limit: at the 31,744 MiB heap, 17 such messages declaring 1.9 GiB each, on 17 connections sent within
  1 ms, gave `Java heap space` and the kill (1/1, exploratory).

**Path 2 (declared count in `FORWARD_TO`).** One connection: handshake, then one CRC frame (27 bytes) holding a
`READ_RSP` header with one `FORWARD_TO` parameter that declares a count n and contains no entries.
- n = 2²⁸ → `Java heap space` at `ForwardingInfo$1.deserialize` ← `Message$Serializer.deserializeParams` ← `extractHeader`,
  then `kill -9`: **3/3 at 2,048 MiB, 3/3 at 3,200 MiB**; the node survives from 3,328 MiB.
- n = 2³¹ − 1 → `Requested array size exceeds VM limit`, then `kill -9`: **3/3 at 2,048 MiB, 1/1 at 8,192 MiB, 3/3 at
  31,744 MiB**.
- The per-peer `InboundConnection` metrics (`ReceivedCount`, `ErrorCount`, …) do not change; nothing is logged before the
  HotSpot banner.
- Controls: a valid one-target `FORWARD_TO` → node up (3/3); n = 2²⁶ → 768 MiB allocated, `EOFException`, connection
  closed, node up (3/3).
- The same shape fails (1/1 each) through `CUSTOM_MAP` (entry count and value length), `SNAPSHOT_RANGES` (range count),
  with `ECHO_REQ` as the carrier verb, and through the digest count of a `GOSSIP_DIGEST_SYN` payload (which is parsed
  before the cluster name is checked).

**Path 3 (per-peer inbound state).** Repeated handshake-only connections from one host, each claiming a new `from`
(a new port alone is enough), each closed right after the node's `Accept`; no message is sent.
- Each claimed peer kept **14,149 bytes of live heap and exactly 14 MBeans** (measured by heap histogram and MBean count).
- At 2,048 MiB: `Java heap space` on an internode event loop inside `setupMessagingPipeline`, then `kill -9`, **3/3**, at
  144,520–144,545 claimed peers, 640–681 s after the first handshake. Heap dumps at the OOM held ≈ 144,560
  `InboundMessageHandlers`, and 87.7 % of live bytes were in the per-peer metric/JMX classes. CQL requests started failing
  ≈ 535 s in, during back-to-back full GCs.
- Controls: the same 367,000 handshakes claiming one `from` → heap at its 71 MiB baseline, node up (3/3); 73,000 distinct
  peers → 1,045 MiB held, flat through a 300 s hold with no release, node up (3/3).
- At 8,192 MiB the state kept growing at the same rate per peer (314,939 peers, 4,263 MiB after a full GC) until our 1-hour
  run limit; we did not run long enough to reach the OOM at 8 GiB or at 31,744 MiB.
- Side observation (CPU, not memory): `EndpointMessagingVersions.set` recomputes `Collections.min` over all entries on every
  handshake
  ([EndpointMessagingVersions.java#L45-L52](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/EndpointMessagingVersions.java#L45-L52)).
  With ≈ 100,000 claimed peers this kept ≈ 30 of 32 `Messaging-EventLoop` threads busy and slowed the accepted handshake
  rate roughly as 1/N. That is why path 3 takes about 10 minutes at 2 GiB (and would take hours at larger heaps); while it
  lasts, the event loops that serve legitimate internode traffic are saturated.

### Root cause (5.0.9)

**Path 1.** `ReadResponse.Serializer.deserialize` reads the digest first with `ByteBufferUtil.readWithVIntLength`
([ReadResponse.java#L327](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/ReadResponse.java#L327)),
which rejects only a negative length
([ByteBufferUtil.java#L382-L389](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/utils/ByteBufferUtil.java#L382-L389))
and calls `read`, which does `new byte[length]` before `readFully`
([ByteBufferUtil.java#L444-L452](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/utils/ByteBufferUtil.java#L444-L452)).
Nothing compares the length with the bytes left in the message. `internode_max_message_size`
([Message.java#L817-L818](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/Message.java#L817-L818))
and the receive reserves count the on-wire size, as documented
([cassandra.yaml#L1370-L1372](https://github.com/apache/cassandra/blob/cassandra-5.0.9/conf/cassandra.yaml#L1370-L1372));
`max_value_size` applies only to `AbstractType.read`.

**Path 2.** `InboundMessageHandler.processOneContainedMessage` calls `extractHeader` first, then `inferMessageSize` (the
`internode_max_message_size` check), then `acquireCapacity`
([InboundMessageHandler.java#L126-L140](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/InboundMessageHandler.java#L126-L140)).
`extractHeader` deserializes the header parameters
([Message.java#L851](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/Message.java#L851),
[Message.java#L982-L1000](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/Message.java#L982-L1000));
for a known type the declared value length is ignored and the type's serializer reads the value. `ForwardingInfo`'s
deserializer then allocates from the declared count before reading any entry
([ForwardingInfo.java#L101-L104](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/ForwardingInfo.java#L101-L104)).
Even if the size check ran first, it would see only the parameter's few declared bytes, not the 12 × n bytes the count
makes the deserializer allocate.

**Path 3.** The handshake's `from` is chosen by the sender and checked only by a CRC the sender computes
([HandshakeProtocol.java#L173-L178](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/HandshakeProtocol.java#L173-L178)).
`setupMessagingPipeline` stores a version for it and calls `getInbound(from)` right after writing the `Accept`
([InboundConnectionInitiator.java#L468-L508](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/InboundConnectionInitiator.java#L468-L508)),
which creates an `InboundMessageHandlers` per new key
([MessagingService.java#L670-L681](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/MessagingService.java#L670-L681))
with 14 registered metrics
([InternodeInboundMetrics.java#L53-L68](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/metrics/InternodeInboundMetrics.java#L53-L68)).
On close, only the per-connection handler is removed
([InboundMessageHandlers.java#L165-L170](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/InboundMessageHandlers.java#L165-L170)).
`removeInbound`
([MessagingService.java#L520-L525](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/net/MessagingService.java#L520-L525))
and `versions.reset` are called only from `Gossiper.removeEndpoint`
([Gossiper.java#L740-L743](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/gms/Gossiper.java#L740-L743)),
so a `from` that never joins gossip keeps its state until the JVM exits. Nothing bounds or expires the number of inbound
peers.

**Why the node dies.** The shipped `-XX:OnOutOfMemoryError="kill -9 %p"`
([cassandra-env.sh#L209](https://github.com/apache/cassandra/blob/cassandra-5.0.9/conf/cassandra-env.sh#L209)) runs at
the throw point, so an OOM on the messaging event loop ends the node for every client. The reach comes from the defaults:
`AllowAllInternodeAuthenticator`
([DatabaseDescriptor.java#L179](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/config/DatabaseDescriptor.java#L179)),
`internode_encryption: none` and `require_client_auth: false`
([cassandra.yaml#L1648](https://github.com/apache/cassandra/blob/cassandra-5.0.9/conf/cassandra.yaml#L1648),
[#L1671](https://github.com/apache/cassandra/blob/cassandra-5.0.9/conf/cassandra.yaml#L1671)).

We checked the source of the `cassandra-5.0` and `cassandra-6.0` branches and trunk (as of early December 2026). All three
paths are unchanged there, and the default internode authenticator is still `AllowAllInternodeAuthenticator`.

### Suggested fixes (tested as diagnostic patches)

Each was applied to 5.0.9 behind a system property and run against the same workloads. With the property off, the
patched build reproduced the failure (1/1 per path), so the property is the only difference.

1. **Path 1:** in `ByteBufferUtil.read`, refuse a declared length larger than the bytes left when the input is an
   in-memory `DataInputBuffer` (on this path that is the rest of the message). Result: no large allocation, `EOFException`
   logged, node up **3/3** (2³¹ − 1) and **3/3** (1.9 GiB); later well-formed messages on the same connection were still
   processed. Such a length can only end in `EOFException` anyway, so well-formed input is unaffected. A general fix is the
   one already proposed in CASSANDRA-14433: check that enough input is available before allocating for any length prefix.
2. **Path 2:** the same check for declared counts: refuse a count larger than the bytes left before sizing an array or
   collection in `ForwardingInfo`, `CustomParamsSerializer`, `RangesSerializer` and the gossip digest list. Result: node
   up **3/3** for each flavour, connection closed cleanly, a valid `FORWARD_TO` still accepted (3/3), and each secondary
   site removed (1/1). Another option is to cap the initial capacity, as CASSANDRA-12618 did for collection values.
   Header parameters should also be covered by the message-size bound, or parsed after it.
3. **Path 3:** when the last inbound connection of a peer that gossip does not know closes, do what
   `Gossiper.removeEndpoint` does for that peer (remove its `InboundMessageHandlers`, release its metrics, reset its
   version entry). Result: node up **3/3** with all 367,000 handshakes accepted, at most 53 forged peers held at any time,
   heap back to 73 MiB. A cap on, or expiry of, inbound peers that are not cluster members would also work. Separately,
   `EndpointMessagingVersions.set` could keep `minClusterVersion` without a full scan per handshake.

Turning on internode mutual TLS (or `MutualTlsInternodeAuthenticator`) removes the reach. It does not add the missing
bounds, which still matter for a faulty peer.

### Related issues

- **CASSANDRA-14433** (Open, "DoS attack through PagingState"): same allocation (`ByteBufferUtil.read` via
  `readWithVIntLength`) from a forged length, but through the native protocol by a client. The comments note that any
  length-prefixed field can cause an OOM and propose checking for enough input before allocating; that was never done.
  CASSANDRA-15176 later blocked that issue's own trigger at the `PagingState` caller only; `ReadResponse` (path 1) and
  the other callers are not covered.
- **CASSANDRA-12005** (Open, "Out of memory error in MessagingService"): a heap OOM at the same `ByteBufferUtil.read` site
  on the internode receive path, with no root cause. Path 1 is a way to reach that site with any heap.
- **CASSANDRA-3017** (Fixed in 4.0 through CASSANDRA-15066; in 5.0.9): added a message size limit to protect the node
  from huge allocations requested by a malformed or malicious peer. That limit (`internode_max_message_size`) is checked
  in `inferMessageSize`, after `extractHeader`, and counts bytes. It does not cover path 2 (a count inside a header
  parameter, allocated before the check) or path 1 (a 16-byte message declaring a 2 GiB field).
- **CASSANDRA-15066** (Fixed 4.0): the messaging rewrite that introduced the per-peer inbound handlers and their metrics
  (path 3) and the current header format (path 2). Its discussion of leaked state concerns outbound connections only.
- **CASSANDRA-14888** (Fixed 4.0): MBeans not unregistered after DROP. Same class of defect as path 3 (metrics outliving
  what they describe), for table metrics.
- **CASSANDRA-12618** (Fixed 2.2.9/3.0.10/3.10): a declared count pre-sizing an `ArrayList`, fixed for CQL collections
  by capping the initial capacity; internode serializers were not changed.
- **CASSANDRA-8052** (Open): OOMs from allocating large arrays from bad length prefixes when deserializing on-disk data;
  same class of defect, different input.
- **CASSANDRA-16859 / CASSANDRA-19483** (Fixed): vulnerability scanners routinely connect to the storage port. They
  suppress metrics and log noise; the handshake is still accepted and `getInbound` still runs.
- **CASSANDRA-17661** (Fixed 5.0): `MutualTlsInternodeAuthenticator`, opt-in, which would refuse a forged peer; the
  default stays `AllowAllInternodeAuthenticator`.
- **CASSANDRA-15214** (Fixed 4.0): internode OOMs are rethrown, which is why each path ends in the JVM's OOM handler.

We found no existing issue that reports a peer-declared count in a message-header parameter (path 2), per-peer inbound
handlers kept for addresses that never join gossip (path 3), or path 1's trigger from an unauthenticated internode peer.
We can split this into three issues if that is easier to track.
