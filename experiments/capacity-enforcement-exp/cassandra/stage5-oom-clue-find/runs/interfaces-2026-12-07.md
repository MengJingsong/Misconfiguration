# Cassandra: the internode port under the "reachable interfaces" rule (2026-12-07)

This is a read-only source analysis by one agent working as Jingsong. It applies the owner's rules of 2026-12-07 in
[`../../../../OOM-exp/README.md`](../../../../OOM-exp/README.md): "malicious users are in scope", "harm to others only" and
"reachable interfaces". The playbook now records this position as its own level, **network peer (no credentials)**
([`../../../../OOM-exp/oom-agent-playbook.md`](../../../../OOM-exp/oom-agent-playbook.md), "Threat model", widened
2026-12-07). It re-checks OC-86, OC-93 and OC-512, which are marked "internode path under review (owner 2026-12-07)".
It also looks for other internode-only OOM paths that a forged peer can drive. The earlier re-triage is
[`retriage-2026-12-07-malicious-user.md`](retriage-2026-12-07-malicious-user.md).

**Advisory only.** I ran nothing on any node. I did not edit `phase1-oom-candidates.md` and did not commit. OC numbers
were free when I checked at the end (last row OC-737).

**Source.** `systems/cassandra/source/` (`build.xml:36` base.version 5.0.9, the version of the OOM-exp cases). Paths
are relative to `src/java/org/apache/cassandra/` unless they start with `conf/`.

## Verdicts

| Item | Verdict | Proposal |
|---|---|---|
| Internode port reachable and unauthenticated at shipped defaults | **yes**, once `listen_address` is routable (a bring-up setting for any multi-node cluster) | — |
| OC-86 (`ByteBufferUtil.readWithVIntLength` / `readWithLength`, `new byte[length]` before the data) | **positive candidate:** a forged `READ_RSP` of ~10 bytes reaches it as the first payload read | `open (re-triage 2026-12-07: reachable internode port, owner rule)` |
| OC-93 (same holder; `Batch` `new ArrayList<>(count)`) | **positive**, same holder as OC-86 | `duplicate of OC-86 (re-triage 2026-12-07: reachable internode port)`, or `open (…)` if kept separate |
| OC-512 (same up-front `byte[]` at sites that skip `max_value_size`) | **positive**, same holder as OC-86 | `duplicate of OC-86 (re-triage 2026-12-07: reachable internode port)`, or `open (…)` if kept separate |
| New: message-header params and gossip digests allocate from a declared count **before** the size check and the reserves | **positive candidate** | proposed **OC-738** |
| New: every forged `from` address creates a per-peer `InboundMessageHandlers` with 14 JMX-registered gauges, never removed | **positive candidate** (size per peer to be measured) | proposed **OC-739** |
| New: forged gossip `ACK2` installs fake endpoint states (values up to 64 KiB each), replicated to every node | **possible**, lower confidence; also a membership attack | proposed **OC-740** |
| C1 (receive queue × peers) | existing true positive; the rule lets **one** host play all N peers | note for C1's 3-b record, no row |
| Streaming connections (`initiate.type.isStreaming()`) | not examined | — |

## 1. Reachability and what a forged peer can send

- **Port and bind.** `storage_port: 7000` (`conf/cassandra.yaml:960`), `listen_address: localhost` (`:981`). At the
  literal shipped yaml the port is loopback-only. Every multi-node cluster must set `listen_address` (or
  `listen_interface`) to a routable address to come up. That is the same footing as `rpc_address: localhost` (`:1090`)
  for the native port, so I treat it as a bring-up setting. **Network position:** any host that can open TCP to a
  node's listen address on port 7000.
- **No internode authentication.** `internode_authenticator` is commented out (`conf/cassandra.yaml:1005-1008`); the
  default is `AllowAllInternodeAuthenticator` (`config/DatabaseDescriptor.java:179`). The pipeline's
  `ClientAuthenticationHandler` (`net/InboundConnectionInitiator.java:135`, `:219-266`) asks it, and it accepts.
  Native-protocol authentication (`PasswordAuthenticator` in the playbook's threat model) does not touch this port.
- **No encryption requirement.** `internode_encryption: none` (`conf/cassandra.yaml:1641-1648`); with `none`, `optional`
  defaults to true, so `isEncryptionRequired` is false (`net/InboundConnectionInitiator.java:320-325`, `:365-368`).
- **Handshake.** `HandshakeProtocol.Initiate.maybeDecode` (`net/HandshakeProtocol.java:141-181`) reads the magic, a
  flags word (messaging versions ≥ 12, framing, connection type) and **`from`, an attacker-chosen
  `InetAddressAndPort`** (`:173`), protected only by a CRC32 the sender computes (`:175-178`). `initiate` checks only
  encryption and version overlap (`InboundConnectionInitiator.java:305-358`). Nothing compares `from` with the socket
  address or with gossip. `setupMessagingPipeline` (`:468-516`) records `versions.set(from, …)` (`:472`), installs the
  frame decoder the attacker chose (LZ4, CRC or unprotected, `:483-505`) and binds the connection to
  `getInbound(from)` (`:507-508`).
- **Frames and messages.** Self-contained frames carry whole messages (up to 128 KiB per frame); larger messages span
  frames. Per message, `InboundMessageHandler.processOneContainedMessage` (`net/InboundMessageHandler.java:121-153`)
  does, in this order:
  1. `extractHeader` (`:126`; `net/Message.java:830-852`), which **deserializes the header params**
     (`extractParams` → `deserializeParams`, `Message.java:851`, `:982-1023`);
  2. `inferMessageSize` (`InboundMessageHandler.java:128`; `Message.java:777-813`), which rejects a declared total above
     `internode_max_message_size` (`:809-810`). The default is min(receive, send endpoint reserves) = 128 MiB
     (`config/DatabaseDescriptor.java:974-995`; `config/Config.java:250-261`);
  3. the expiry check (`:130-138`; the attacker sets `expiresIn`);
  4. `acquireCapacity(endpointReserve, globalReserve, size)` (`:140`): per-connection 4 MiB, endpoint reserve 128 MiB,
     global reserve 512 MiB (`config/Config.java:256-261`), all charged with the **wire size**;
  5. payload deserialization. Small messages (≤ 64 KiB) run on the netty event loop from a `DataInputBuffer` limited
     to the message (`:156-171`). Large ones run in the verb's stage from a `ChunkedInputPlus` (`:207-221`, `:358-362`).
     The payload serializer is chosen by verb alone (`Message.java:757-763`). A response verb is deserialized before
     `ResponseVerbHandler` looks for a callback, so an unsolicited response is fully parsed.
- **OOM behaviour.** A failed deserialization calls `JVMStabilityInspector.inspectThrowable`, which rethrows an
  `OutOfMemoryError` (`utils/JVMStabilityInspector.java:105-131`). Independently, the shipped `cassandra-env.sh` sets
  `-XX:OnOutOfMemoryError=kill -9 %p` (`conf/cassandra-env.sh:209`). Assertions are on (`conf/jvm-server.options:109`).

## 2. OC-86, OC-93, OC-512: now reachable

All three rows name the same holder: `ByteBufferUtil.read(in, length)` does `new byte[length]` and only then
`readFully` (`utils/ByteBufferUtil.java:444-452`). Its callers `readWithLength` / `readWithVIntLength` reject only a
negative length (`:371-389`). Nothing compares the length with the message size, so the bound in step 2 above
(`internode_max_message_size`) limits the frame, not the allocation.

| Row | Concrete path from the socket | Bound before the allocation | Size per message |
|---|---|---|---|
| **OC-86** | `READ_RSP` (verb 63, `net/Verb.java:139`) → `ReadResponse.serializer.deserialize`: the **first** read is `ByteBufferUtil.readWithVIntLength(in)` for the digest (`db/ReadResponse.java:324-327`) → `ByteBufferUtil.java:384-388` → `:449` `new byte[length]`. No table, no callback, no schema needed. | only steps 1–4: wire size of ~10 B charged against the reserves; the vint length (≤ 2³¹−1) is not compared with anything | 2³¹−1 → `Requested array size exceeds VM limit` at any heap; ~1.9 GiB → `Java heap space` at a 2 GiB heap (B19 T2 shape, verified there at 2 GiB) |
| **OC-93** | (a) the same `READ_RSP` site; (b) `BATCH_STORE_REQ` (verb 5, `Verb.java:122`) → `Batch.serializer.deserialize` (`batchlog/Batch.java:137-147`) → `readEncodedMutations`: `new ArrayList<>(count)` from a vint (`:151-155`), then `readWithVIntLength` per entry; (c) `MUTATION_REQ` (verb 0, `Verb.java:116`) → `Mutation` → `PartitionUpdate.serializer.deserialize` (`db/Mutation.java:495-498`) → partition key `readWithVIntLength` (`db/rows/UnfilteredRowIteratorSerializer.java:199`), which needs a known `TableId`; system tables have deterministic ids (`schema/TableId.java:98`). | as OC-86 | (b) `count` = 2³¹−1 → `Object[2147483647]`, VM limit; ~5·10⁸ → 2 GiB reference array |
| **OC-512** | the same partition-key and `ReadResponse` sites as OC-93 (c) and OC-86; plus collection cell paths (`db/marshal/CollectionType.java:368-371`, as cited by the row) through a `MUTATION_REQ` to a system table with a collection column | as OC-86 | as OC-86 |

- **Accumulation.** Each allocation is transient (EOF follows at once), but the VM-limit flavour needs no
  accumulation: one message triggers `OnOutOfMemoryError` → `kill -9`. For the `Java heap space` flavour at large heaps,
  concurrent small messages on different connections land on different event-loop threads, so several ~1.9 GiB arrays
  can be live at once (B19's warning applies: 50 × 64 MiB declarations did not pile up; size each near the heap).
- **Role:** network peer (no credentials). **Endpoint:** the receiving node (any node the attacker connects to).
- **Duplicates.** The three rows name one holder, so I propose OC-86 as the row of record and OC-93 / OC-512 as its
  duplicates. If the owner prefers to keep the earlier split (OC-93's `ArrayList(count)` and OC-512's
  `max_value_size`-skipping sites), mark all three `open (re-triage 2026-12-07: reachable internode port, owner rule)`.
  None duplicates OC-417 (client paging state, bounded by `max_value_size`) or B19 (native LZ4).

## 3. New: declared counts in the message header and gossip payloads (proposed OC-738)

These run **before** `inferMessageSize` and before any reserve (step 1 in §1), on the event loop.

- **Header params** (`Message.deserializeParams`, `net/Message.java:982-1003`; types in `net/ParamType.java:45-60`):
  - `FORWARD_TO` (id 0) → `ForwardingInfo.serializer.deserialize`: `int count = readUnsignedVInt32()`, then
    `new long[count]` and `new ArrayList<>(count)` (`net/ForwardingInfo.java:98-104`). `count` = 2³¹−1 → VM limit;
    2²⁸ → 2 GiB `long[]` + 1 GiB `Object[]`.
  - `CUSTOM_MAP` (id 14) → `CustomParamsSerializer.deserialize`: `Maps.newHashMapWithExpectedSize(entries)`
    (`net/CustomParamsSerializer.java:62-68`; table up to 2³⁰ slots at the first `put`) and per entry
    `ByteArrayUtil.readWithVIntLength` → `new byte[length]` before `readFully` (`utils/ByteArrayUtil.java:260-268`).
  - `SNAPSHOT_RANGES` (id 15) → `RangesSerializer.deserialize`: `new ArrayList<>(in.readInt())`
    (`utils/RangesSerializer.java:51-54`).
  - Any verb carries params, so the cheapest frame is a header with a valid verb id (e.g. `ECHO_REQ`, `Verb.java:150`),
    `params` count 1, type 0 and a 5-byte count: about 20 bytes.
- **Gossip payloads** (deserialized before the verb handler checks the cluster name):
  `GOSSIP_DIGEST_SYN` (`Verb.java:144`) → `GossipDigestSerializationHelper.deserialize`: `new ArrayList<>(in.readInt())`
  (`gms/GossipDigestSyn.java:64-67`, reached at `:91-96`, after two `readUTF`); `GOSSIP_DIGEST_ACK` (`gms/GossipDigestAck.java:77-81`)
  and `GOSSIP_DIGEST_ACK2` (`gms/GossipDigestAck2.java:61-64`): `new HashMap<>(in.readInt())`, table at the first put.
- **Bound that fails:** none applies. `internode_max_message_size` and the reserves come after `extractHeader`; the
  frame decoder bounds only the bytes, not the declared counts.
- **Size:** one ~20-byte frame → `Requested array size exceeds VM limit` → `kill -9` at any heap.
- **Role:** network peer (no credentials). **Duplicates:** not OC-86/93 (different sites; it can run as an arm of the
  same case, but it is pre-reserve and on the header, which no row names). No row cites `ForwardingInfo`,
  `CustomParamsSerializer`, `RangesSerializer` or the gossip serializers.

## 4. New: per-forged-peer inbound handlers kept forever (proposed OC-739)

- `getInbound(from)` (`net/MessagingService.java:670-681`) does `messageHandlers.computeIfAbsent(from, …)` with a new
  `InboundMessageHandlers` for every distinct `from`, which the handshake takes from the attacker (§1).
- Each one builds `InternodeInboundMetrics` (`net/InboundMessageHandlers.java:132`), which registers **14 gauges**
  under a per-peer scope (`metrics/InternodeInboundMetrics.java:53-68`). Each gauge goes into the Codahale registry
  and is registered as its own **JMX MBean** (`metrics/CassandraMetricsRegistry.java:155-160`, `:229-262`). It also holds
  4 counters, 4 callbacks, wait queues, a `CopyOnWriteArrayList` of handlers and an endpoint `Limit`
  (`InboundMessageHandlers.java:45-75`). `versions.set(from, …)` adds one more map entry
  (`InboundConnectionInitiator.java:472`).
- **Never released for a forged address.** `removeInbound` (`MessagingService.java:520-525`, which also releases the
  metrics) has one caller, `Gossiper.removeEndpoint` (`gms/Gossiper.java:743`), for endpoints known to gossip. A
  connection's close does not remove its peer's handlers.
- **Size:** not measured. I estimate 15–50 KB per forged peer (14 MBeans with `ObjectName`s and their strings, registry
  entries, the handler object graph). At 30 KB, a 2 GiB heap holds about 70,000 forged peers. Each costs one TCP
  connection and one ~30-byte handshake; `from` varies over address × port, so there is no shortage of keys. Thousands
  of handshakes per second make this minutes.
- **Bound that fails:** none. No limit on inbound internode connections or on distinct peers; the reserves count bytes
  of messages, not peers.
- **Role:** network peer (no credentials). **Duplicates:** the same holder class (per-name metrics) as the verified
  `per-table-metrics-heap--empty-long-named-table-ddl` case, but a different trigger, key and role; no internode row.

## 5. New, lower confidence: forged gossip state (proposed OC-740)

- `GOSSIP_DIGEST_ACK2` (`Verb.java:146`) → `GossipDigestAck2VerbHandler` applies `epStateMap` with no cluster-name check
  (`gms/GossipDigestAck2VerbHandler.java:34-51`) → `Gossiper.applyStateLocally` (`gms/Gossiper.java:1717-1760`): an
  unknown endpoint goes through `handleMajorStateChange`, which puts it in `endpointStateMap`, marks it alive and
  notifies subscribers (`:1543-1568`).
- Each `EndpointState` holds up to one `VersionedValue` per `ApplicationState` (`gms/EndpointState.java:376-389`). Each
  value is a `readUTF` string of up to 65,535 bytes (`gms/VersionedValue.java:372-377`). That is about 25 states × 64 KiB
  ≈ 1.6 MiB per fake endpoint. Gossip then copies the state to **every** node.
- **Retention:** an endpoint with no tokens is a "fat client", removed after `FAT_CLIENT_TIMEOUT` = `QUARANTINE_DELAY`/2
  (30 s at the default ring delay) of silence (`gms/Gossiper.java:158`, `:1160-1175`). The attacker keeps it with small
  heartbeat bumps, so the held memory is what it sent once. `markAlive` also makes each node open outbound connections
  (with their own metrics) to the fake address.
- **Size:** about 1,300 fake endpoints × 1.6 MiB ≈ 2 GiB **on every node** of the cluster.
- **Why lower confidence:** not traced through `StorageService.onJoin` / `onChange`. A forged `STATUS` with tokens would
  change ownership (an integrity attack the test must avoid). The per-endpoint cost of the outbound side is unknown.

## 6. C1 and other notes

- **C1** (receive queue × peers, verified with 8 real peers) multiplies the 4 MiB per-connection exclusive capacity by
  connections. Under this rule one host can open many connections under forged `from`s, each with its own endpoint
  reserve, up to the 512 MiB global reserve plus N × 4 MiB. That widens C1's network position; it is not a new holder.
  To hold frames the messages must wait in a slow stage, as in C1, so this needs C1's design, not a new row.
- **Streaming** (`setupStreamingPipeline`, `InboundConnectionInitiator.java:358-359`) and `CassandraStreamHeader`
  (an OC-86 caller) are reachable by the same handshake but not traced.

## 7. Proposed rows and status changes

Status changes (for phase 2 / owner):

| OC | Current Status | Proposed Status |
|---|---|---|
| OC-86 | skipped: needs corrupt input (peer/disk-side: …) (re-triage 2026-12-07) — internode path under review (owner 2026-12-07) | `open (re-triage 2026-12-07: reachable internode port, owner rule)` |
| OC-93 | as OC-86 | `duplicate of OC-86 (re-triage 2026-12-07: reachable internode port)` |
| OC-512 | skipped: needs corrupt input (peer/disk-side: sstable and internode) (re-triage 2026-12-07) — internode path under review (owner 2026-12-07) | `duplicate of OC-86 (re-triage 2026-12-07: reachable internode port)` |

New rows (next free numbers when checked: OC-738 to OC-740):

```
| OC-738 | 2026-12-07 | none | phase-2 (re-triage 2026-12-07) | Internode declared counts allocated before the size check and the reserves: `extractHeader` deserializes the message-header params first (`InboundMessageHandler.java:126`; `Message.java:830-852`, `:982-1003`), before `inferMessageSize` and `acquireCapacity` (`:128`, `:140`). `FORWARD_TO` does `new long[count]` + `new ArrayList<>(count)` from a vint (`ForwardingInfo.java:98-104`); `CUSTOM_MAP` does `newHashMapWithExpectedSize(entries)` and `new byte[length]` before `readFully` (`CustomParamsSerializer.java:62-68`; `ByteArrayUtil.java:260-268`); `SNAPSHOT_RANGES` `new ArrayList<>(readInt())` (`RangesSerializer.java:51-54`). Gossip payloads do the same before any cluster-name check (`GossipDigestSyn.java:64-67`; `GossipDigestAck.java:77-81`; `GossipDigestAck2.java:61-64`). Network peer (no credentials: `AllowAllInternodeAuthenticator`, `internode_encryption: none`, `from` chosen by the sender): one ~20-byte frame with count 2³¹−1 → `Requested array size exceeds VM limit` → `OnOutOfMemoryError=kill -9` at any heap. [details](runs/interfaces-2026-12-07.md#3-new-declared-counts-in-the-message-header-and-gossip-payloads-proposed-oc-738) | — | open |
| OC-739 | 2026-12-07 | none | phase-2 (re-triage 2026-12-07) | Per-forged-peer inbound handlers never removed: every distinct handshake `from` (attacker-chosen, `HandshakeProtocol.java:173`) gets a new `InboundMessageHandlers` via `computeIfAbsent` (`MessagingService.java:670-681`) with an `InternodeInboundMetrics` of 14 gauges, each also a JMX MBean (`InternodeInboundMetrics.java:53-68`; `CassandraMetricsRegistry.java:155-160`, `:229-262`). Only `Gossiper.removeEndpoint` removes them (`MessagingService.java:520-525`; `Gossiper.java:743`), so forged addresses stay forever. No limit on internode connections or peers. Network peer (no credentials): est. 15-50 KB per forged peer (to measure), ~70,000 handshakes of ~30 bytes fill a 2 GiB heap. [details](runs/interfaces-2026-12-07.md#4-new-per-forged-peer-inbound-handlers-kept-forever-proposed-oc-739) | — | open |
| OC-740 | 2026-12-07 | none | phase-2 (re-triage 2026-12-07) | Forged gossip endpoint states held and replicated on every node: `GOSSIP_DIGEST_ACK2` is applied with no cluster-name check (`GossipDigestAck2VerbHandler.java:34-51`; `Gossiper.java:1717-1760`, `:1543-1568`); each fake endpoint may carry ~25 `VersionedValue`s of up to 64 KiB (`VersionedValue.java:372-377`; `EndpointState.java:376-389`), ≈ 1.6 MiB, kept while the sender bumps its heartbeat inside the 30 s fat-client timeout (`Gossiper.java:158`, `:1160-1175`), and gossiped to all nodes: ~1,300 fake endpoints ≈ 2 GiB per node. Network peer (no credentials). Lower confidence: subscriber side effects and the outbound connections each node opens to fake endpoints not traced; tokens must not be forged (ownership change). [details](runs/interfaces-2026-12-07.md#5-new-lower-confidence-forged-gossip-state-proposed-oc-740) | — | open |
```

## 8. What needs a node test

1. **Handshake + one frame:** a Python client that sends the 5.0 `Initiate` (CRC framing), then one self-contained
   frame with an `ECHO_REQ` header carrying `FORWARD_TO` count = 2³¹−1 (OC-738); expect `kill -9` from
   `OnOutOfMemoryError`. Same harness: `READ_RSP` with digest length 2³¹−1, then ~1.9 GiB at a 2 GiB heap (OC-86).
2. **OC-739:** loop handshakes with distinct `from` ports, closing each connection; heap histogram every 10k; count
   `InboundConnection` MBeans over JMX; find the per-peer bytes and the count that OOMs a 2 GiB heap.
3. **OC-740:** only with an owner go-ahead (it pollutes membership): one ACK2 with E fake fat clients and large values
   on a 2-node cluster; measure both nodes' heap and the outbound connection objects.
4. **Bind:** confirm the OOM-exp layout sets `listen_address` to the node IP (multi-node cases must), and record the
   network position "LAN host reaching port 7000" in 3-b.
