# B30 (OC-738) — Message.deserializeParams: a forged internode peer's declared count in the message header is allocated before the size check and the reserves, and the refused allocation kills the node  <!-- file: cassandra/cases/Message.deserializeParams--forged-peer-declared-count-before-size-check/Message.deserializeParams--forged-peer-declared-count-before-size-check.md -->

| Field | Value |
|---|---|
| Case ID | `B30` (B = bypass case, renamed from `U19` by the owner 2026-12-08 — reclassified as bypass (late check: the header's declared count is allocated before `internode_max_message_size` and the reserves apply); the stage-2 text below keeps the original wording. Original note: U = unprotected-accumulation case: memory with no applicable control; README "ID prefixes"). Kind: **amplification of a single declared-count allocation** (no multiplicity). ID reserved by the coordinator |
| From | `cassandra:OC-738` of the phase 1 OOM candidate list |
| Phase-1 case file | `none` (the row came from the phase-2 re-triage of 2026-12-07) |
| System / pinned source | Cassandra 5.0.9 (`systems/cassandra/source/`, `build.xml:36` `base.version` 5.0.9), OpenJDK 11.0.33, x86_64 node `pc82` |
| Interface / threat level | internode port 7000 (`storage_port`), **network peer (no credentials)** (owner rules of 2026-12-07, README "malicious users", "harm to others only", "reachable interfaces") |
| Sibling case | [U18](../ByteBufferUtil.read--forged-peer-declared-length-internode/ByteBufferUtil.read--forged-peer-declared-length-internode.md) (OC-86): same forged peer, same handshake and frame format, a different allocation site later in the message. U18's design is reused and cited, not re-derived |
| Stage 1 (design) | OOM-agent stage-1 subagent, 2026-12-08 00:05–00:52 EST; nothing run on any node |
| Stage 2 (verify) | fresh OOM-agent session (subagent), 2026-12-08 00:57 – 03:10 EST on `pc82` (x86_64); 44 runs, 0 reruns; amendment A1 (post-W wait for a slow header parse) |
| Verdict | **true positive** — `verified-OOM · deployment`: heap-space flavour (n = 2²⁸) 3/3 at 2,048 MiB, fails up to 3,200 MiB, survives from 3,328; VM-limit flavour (n = 2³¹ − 1) 3/3 at 2,048 MiB and 3/3 at the shipped 31,744 MiB (2026-12-06 ruling) |
| Client type | malicious — one 27-byte internode READ_RSP frame from a forged peer whose FORWARD_TO header declares a count of 2^28 or 2^31-1; forged peer and count (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2): true positive, `verified-OOM · deployment`.** On pc82 at defaults (internode auth `AllowAll`, no encryption) one 27-byte `READ_RSP` frame from a forged, unauthenticated internode peer whose `FORWARD_TO` header parameter declares n = 2²⁸ gives `Java heap space` and the shipped `kill -9` 3/3 at 2,048 MiB (fails up to 3,200 MiB, survives from 3,328 MiB); n = 2³¹ − 1 gives `Requested array size exceeds VM limit` and `kill -9` 3/3 at 2,048 MiB, 1/1 at 8,192 MiB and 3/3 at the shipped 31,744 MiB heap (2026-12-06 ruling). The per-peer counters never count the message. Controls (well-formed, smaller count) alive 3/3 each; refusing a count above the bytes left (I) removes both flavours 3/3 and the four secondary sites. Details §3, §4.
- **Hypothesis under test (stage 1):** a host that can open TCP to a node's `listen_address:7000` completes the internode
  handshake without credentials (as in U18) and sends one 27-byte CRC frame whose message header carries one
  `FORWARD_TO` parameter with a declared count n. `InboundMessageHandler.processOneContainedMessage` calls `extractHeader`
  first (`net/InboundMessageHandler.java:126`); it deserializes the header params (`net/Message.java:851`, `:1010-1028`,
  `:982-1008`), and `ForwardingInfo`'s deserializer does `new long[n]` and then `new ArrayList<>(n)` before reading any
  entry (`net/ForwardingInfo.java:101-104`). The message-size check (`inferMessageSize`, `:128`) and the receive
  reserves (`acquireCapacity`, `:140`) run only after that, and even then they would read the parameter's honest 5-byte
  length, not n. n = 2³¹ − 1 gives `OutOfMemoryError: Requested array size exceeds VM limit` at any heap; n = 2²⁸ gives
  `Java heap space` at a 2 GiB heap (the `long[]` alone is 2 GiB + 16 B). The shipped `-XX:OnOutOfMemoryError="kill -9 %p"`
  then kills the node for every client.
- **Root cause claimed:** unprotected amplification: a peer-chosen count in the message header drives one or two heap
  arrays (12 B per declared element) with no bound, before any internode memory control runs, on an interface that ships
  without authentication. The offending message is never counted by the node's internode metrics.

## 1. Candidate

### 1.1 The row (quoted)

Phase 1 OOM candidate list
([`phase1-oom-candidates.md`](../../../../capacity-enforcement-exp/cassandra/stage5-oom-clue-find/phase1-oom-candidates.md),
line 747, read 2026-12-08 00:10 EST; read only, not edited):

> | OC-738 | 2026-12-07 | none | phase-2 (re-triage 2026-12-07) | Internode declared counts allocated before the size check and the reserves: `extractHeader` deserializes the message-header params first (`InboundMessageHandler.java:126`; `Message.java:830-852`, `:982-1003`), before `inferMessageSize` and `acquireCapacity` (`:128`, `:140`). `FORWARD_TO` does `new long[count]` + `new ArrayList<>(count)` from a vint (`ForwardingInfo.java:98-104`); `CUSTOM_MAP` does `newHashMapWithExpectedSize(entries)` and `new byte[length]` before `readFully` (`CustomParamsSerializer.java:62-68`; `ByteArrayUtil.java:260-268`); `SNAPSHOT_RANGES` `new ArrayList<>(readInt())` (`RangesSerializer.java:51-54`). Gossip payloads do the same before any cluster-name check (`GossipDigestSyn.java:64-67`; `GossipDigestAck.java:77-81`; `GossipDigestAck2.java:61-64`). Network peer (no credentials: `AllowAllInternodeAuthenticator`, `internode_encryption: none`, `from` chosen by the sender): one ~20-byte frame with count 2³¹−1 → `Requested array size exceeds VM limit` → `OnOutOfMemoryError=kill -9` at any heap. [details](runs/interfaces-2026-12-07.md#3-new-declared-counts-in-the-message-header-and-gossip-payloads-proposed-oc-738) | — | open |

The proposing analysis
([`runs/interfaces-2026-12-07.md`](../../../../capacity-enforcement-exp/cassandra/stage5-oom-clue-find/runs/interfaces-2026-12-07.md)
§1, §3) was treated as a hypothesis. Every `file:line` below was re-read in `systems/cassandra/source/`. Its claims hold,
with four corrections:
1. `extractHeader` spans `Message.java:830-857` and `deserializeParams` `:982-1008`; the header path enters it through
   `extractParams` (`:1010-1028`), which wraps the frame buffer in a `DataInputBuffer` (`:1020`).
2. `inferMessageSize` spans `:777-820`, size check `:817-818` (as U18 §1.1 already noted).
3. **Gossip is not pre-reserve.** The gossip counts are in the **payload**, which is deserialized in `processSmallMessage`
   (`InboundMessageHandler.java:166`) **after** `inferMessageSize` and `acquireCapacity`. They are bounded by nothing
   either, because the reserves charge the wire size, but they are a separate entry point (U18's position in the message),
   not the header.
4. `GOSSIP_DIGEST_ACK2`'s `new HashMap<>(size)` (`gms/GossipDigestAck2.java:63-64`) allocates no table until the first
   `put`, so a count alone does nothing; it needs one complete `EndpointState` first (§2.1.4). The same holds for the
   `GOSSIP_DIGEST_ACK` map (`GossipDigestAck.java:80-81`); ACK's digest list is the same helper as SYN's.

### 1.2 Relation to other rows and cases

| Row / case | Site | Relation to B30 |
|---|---|---|
| **OC-86 / U18** (row of record; OC-93, OC-512 its duplicates) | `ByteBufferUtil.read` `new byte[length]` (`utils/ByteBufferUtil.java:449`), reached through the `READ_RSP` **payload** | **distinct.** A different allocation site and class (`ForwardingInfo`, `ByteArrayUtil`, `RangesSerializer`, `GossipDigestSerializationHelper`), at a different point of the message: the header params run **before** `inferMessageSize` and the reserves, U18's payload site after them. U18 is the sibling: its peer, frame format, environment and instruments are reused (§2.5) |
| OC-93, second part: `Batch.readEncodedMutations` `new ArrayList<>(count)` from a vint (`batchlog/Batch.java:151-155`; `BATCH_STORE_REQ`, verb 5) | declared count, payload site (after the reserves), `Object[]` | **same kind as B30's gossip arm, not covered.** It is a payload site like `GOSSIP_DIGEST_SYN`, reached only when the peer's version equals `current_version` (`Batch.java:146-147`; 12 here). B30 does not run it; it can be added as one more secondary arm of the same shape (owner call 3, §2.9). U18 §1.2 also left it out |
| OC-739 (per-forged-peer handlers) | `getInbound(from)` | not tested; kept small by one fixed forged `from` per JVM, as U18 |
| OC-740 (forged gossip state) | `GOSSIP_DIGEST_ACK2` apply | not tested; B30's gossip arm stops in deserialization and sends a wrong cluster name in its control, so no state is applied |

### 1.3 Phase-1 case and stage-4 result

None. OC-738 was proposed by the 2026-12-07 re-triage, not by a phase-1 case, so there is no constraint, check or stage-4
measurement to cite. The constraints in reach are the internode limits, read here at their shipped defaults (§2.3).

### 1.4 JIRA prior art (read only; nothing posted)

REST API `https://issues.apache.org/jira/rest/api/2/search`, `project = CASSANDRA`, requests ≥ 2.5 s apart, snapshot
2026-12-08 00:40–00:48 EST. U18 §1.4's general queries (`AllowAllInternodeAuthenticator`, `internode` with
`unauthenticated`, `max_value_size` with `internode`, …) are not repeated; their closest issues are listed below for B30's
site.

| # | JQL (after `project = CASSANDRA AND`) | Hits |
|---|---|---|
| Q1 | `text ~ "ForwardingInfo"` | 5 |
| Q2 | `text ~ "FORWARD_TO" AND text ~ "OutOfMemoryError"` | 12 (none on point) |
| Q3 | `text ~ "deserializeParams"` | 1 |
| Q4 | `text ~ "CustomParamsSerializer"` | 0 |
| Q5 | `text ~ "RangesSerializer"` | 2 |
| Q6 | `text ~ "GossipDigestSyn" AND text ~ "OutOfMemoryError"` | 1 |
| Q7 | `text ~ "\"Requested array size exceeds VM limit\""` | 5 |
| Q8 | `text ~ "internode" AND text ~ "OutOfMemoryError" AND text ~ "header"` | 1 |
| Q9 | `text ~ "extractHeader"` | 1 |
| Q10 | `text ~ "malicious" AND text ~ "internode"` | 6 |
| Q11 | `text ~ "gossip" AND text ~ "malicious"` | 3 |
| Q12 | `text ~ "ArrayList" AND text ~ "OutOfMemoryError" AND text ~ "deserialize"` | 11 |
| Q13 | `text ~ "SNAPSHOT_RANGES"` | 166 (tokenized to "snapshot ranges"; first 12 skimmed, none on point) |
| Q14 | `text ~ "CUSTOM_MAP"` | 152 (tokenized; first 12 skimmed, none on point) |
| Q15 | `text ~ "message" AND text ~ "params" AND text ~ "OutOfMemoryError" AND text ~ "messaging"` | 12 (none on point) |
| Q16 | `text ~ "GossipDigestSerializationHelper"` | 1 |
| Q17 | `text ~ "gossip" AND text ~ "OutOfMemoryError" AND text ~ "digest"` | 3 |
| Q18 | `text ~ "internode" AND text ~ "fuzz"` | 13 |
| Q19 | `summary ~ "gossip" AND text ~ "OutOfMemoryError"` | 3 |
| Q20 | `text ~ "declared count" OR text ~ "untrusted count"` | 79 (malformed: the `OR` escaped the project clause; discarded) |
| Q21 | `text ~ "inter-DC" AND text ~ "forwarding" AND text ~ "OOM"` | 1 |

Read in full (`/rest/api/2/issue/<KEY>`): CASSANDRA-21575, -14096, -16808, -3017.

| Issue | State | What it reports | Match to B30 |
|---|---|---|---|
| CASSANDRA-3017 "add a Message size limit" (2011) | Fixed 4.0 | "protect the server from allocating huge buffers for malformed message … deal with malicious adversaries" | **related**: the control this case passes under. Its 5.0 form, `internode_max_message_size` in `inferMessageSize`, runs after `extractHeader` and reads only the parameter's own length |
| CASSANDRA-14096 "Cassandra 3.11.1 Repair Causes Out of Memory" (2017) | Fixed 3.0.19 / 3.11.5 / 4.0 | an OOM whose stack ends at `GossipDigestSerializationHelper.deserialize(GossipDigestSyn.java:66)` | **related**: the gossip list site appears only as the place an already-full heap failed (repair Merkle trees were the cause) |
| CASSANDRA-21575 "Message ids become negative once the id counter wraps…" (2026-08) | Open (Triage Needed) | includes a "coupled defect in ForwardingInfo": ids read with `readUnsignedVInt32` | **related**: same class, different defect (id width), no allocation issue |
| CASSANDRA-16808 (pre-4.0 `FWD_FRM` serialization) | Fixed 4.0 | serialization format of a header param | related: same header-param area only |
| CASSANDRA-8052 (OOMs from large arrays when deserializing, 2014) | Open | corrupt on-disk lengths; "sanity checks for bad length prefixes" proposed | related: same class of defect, on-disk input |
| CASSANDRA-14433, -12005 (U18's partial matches) | Open | the `ByteBufferUtil.read` holder | related only here (U18's holder, not B30's) |

**Verdict:** no issue reports a declared count in the internode message header (or in a gossip digest list) driving an
allocation, from a peer or otherwise. Stage 1 finds **no exact or partial match** (`new` at this level). Nothing is fixed
in or after 5.0.9, so the case is not a positive control. The label is decided in stage 3-a.

## 2. Design solution (stage 1; frozen)

Technique note: [`bypass-playbook.md`](../../../bypass-playbook.md) "Arithmetic, ordering, race" (the allocation comes
before every check), used as in U18 and Hadoop
[U3](../../../hadoop/cases/Token.readFields--amlauncher-claimed-token-length-halts-rm/Token.readFields--amlauncher-claimed-token-length-halts-rm.md).
**Why U, not B:** no control claims to bound a header parameter's element count. `internode_max_message_size` and the
reserves come after `extractHeader`, and **even in the other order they would not help**: `inferMessageSize` skips a
parameter by its declared value length (`Message.java:1076-1079`), which here is the honest 5 bytes of the count, not
the 12·n bytes the count makes the deserializer allocate. By the protocol's table this is unprotected accumulation of the
amplification kind. The isolated variable is the **declared count n**, with a fixed 17-byte message and k = 1 message per
run; the heap varies by arm. Interpretation: suspected implementation defect (no count-vs-remaining check) on an
interface that ships without authentication.

### 2.1 Mechanism (checked in `systems/cassandra/source`, 5.0.9; paths under `src/java/org/apache/cassandra/` unless `conf/`)

**2.1.1 Reach and handshake: as U18.** Reach (`storage_port: 7000`, `conf/cassandra.yaml:960`; `listen_address` a
bring-up setting, `:981`; `AllowAllInternodeAuthenticator`, `config/DatabaseDescriptor.java:179`;
`internode_encryption: none`) and the handshake (`Initiate` with an attacker-chosen `from`, `Accept`, messaging pipeline
with `FrameDecoderCrc`, `getInbound(from)`) are U18 §2.1 steps 1–2, verified there and exercised by U18's stage 2 (S1
passed in every run so far, U18 `PROGRESS.md` 2026-12-08 00:36). Not re-derived here.

**2.1.2 Per message, in this order** (self-contained frame, `net/AbstractMessageHandler.java:213-243` →
`net/InboundMessageHandler.java:121-154`):
1. **`extractHeader`** (`:126`; `net/Message.java:830-857`): id, created-at, expiry, verb (`Verb.fromId`,
   `net/Verb.java:446-458`, throws on an unknown id), flags, then **`extractParams(buf, index, version)`** (`:851`). If the
   param count is non-zero (`:1012-1015`), it positions the frame buffer at the count and wraps it, **not duplicated**, in a
   `DataInputBuffer` (`:1017-1020`; `io/util/DataInputBuffer.java:43-46`), whose limit is the **end of the frame payload**,
   and calls **`deserializeParams`** (`:1022`, `:982-1008`): `count` (vint, `:984`), then per param the type id (vint,
   `:993`; `ParamType.lookUpById`, `net/ParamType.java:97-104`) and the value length (vint, `:995`). For a **known** type the
   length is **ignored** and the value is read by the type's serializer from the same stream (`:997-999`); only an unknown
   type is skipped by length (`:1003`).
2. `inferMessageSize` (`InboundMessageHandler.java:128`; `Message.java:777-820`): walks the params by their declared value
   lengths (`extractParamsSize`, `:1060-1083`, skip at `:1076-1079`) and rejects a total above 128 MiB (`:817-818`).
3. expiry check (`:130-138`); 4. `acquireCapacity` with the wire size (`:140`); then `receivedCount++` (`:145`).
5. payload deserialization in `processSmallMessage` (`:156-195`) for messages ≤ 64 KiB − 10 (U18 §2.1 step 3.5).

So everything a known header parameter's deserializer allocates is allocated at step 1, on the `Messaging-EventLoop`
thread, before any internode memory control and before the message is counted anywhere.

**2.1.3 Header sites (one primary, two secondary).**

| Site | Param (id) | Deserializer | Allocation, in order | Element size | 2³¹ − 1 gives |
|---|---|---|---|---|---|
| **P (primary)** | `FORWARD_TO` (0; `ParamType.java:45`) | `ForwardingInfo.serializer.deserialize` (`net/ForwardingInfo.java:98-113`): `count = readUnsignedVInt32()` (`:101`) | **`new long[count]` (`:103`)**, then **`new ArrayList<>(count)` (`:104`)** → `Object[count]`; then per entry an address and an id (`:106-110`) | 8 B (`long`) + 4 B (reference, compressed oops) per element; 16-B header each | `long[2147483647]` → VM limit at `:103` |
| S-CM | `CUSTOM_MAP` (14; `:57`) | `CustomParamsSerializer.deserialize` (`net/CustomParamsSerializer.java:62-71`): `entries` vint (`:64`), `Maps.newHashMapWithExpectedSize(entries)` (`:65`), then per entry `readUTF` key and **`ByteArrayUtil.readWithVIntLength`** value (`:68`) | value: **`new byte[length]` (`utils/ByteArrayUtil.java:266`)** before `readFully` (`:267`); length checked only for < 0 (`:263-264`) | 1 B | `byte[2147483647]` → VM limit at `ByteArrayUtil.java:266` |
| S-CM-map (optional) | `CUSTOM_MAP` | same | Guava 32.0.1 `newHashMapWithExpectedSize(2³¹ − 1)` → `HashMap(Integer.MAX_VALUE)`; the table is made at the **first `put`** (after one complete key and value): `Node[2³⁰]` = 4,294,967,312 B | 4 B per slot | `Java heap space` below ≈ 4.2 GiB (257 regions); not the VM-limit flavour |
| S-SR | `SNAPSHOT_RANGES` (15; `:58`) | `RangesSerializer.deserialize` (`utils/RangesSerializer.java:51-63`): **4-byte big-endian `readInt`** (`:53`) | **`new ArrayList<>(count)` (`:54`)** → `Object[count]` | 4 B | `Object[2147483647]` → VM limit |

Any verb carries params, and the verb's handler never runs when step 1 fails. Only `MutationVerbHandler` reads
`FORWARD_TO` (`db/MutationVerbHandler.java:57`; also the outbound `RequestCallbacks.java:297`), so on any other verb a
valid `FORWARD_TO` is parsed and ignored.

**2.1.4 Payload site (secondary arm, a separate entry point).** `GOSSIP_DIGEST_SYN` (id 14, `Verb.java:144`) →
`GossipDigestSynSerializer.deserialize` (`gms/GossipDigestSyn.java:91-98`): `readUTF` cluster name (`:93`), `readUTF`
partitioner (`:95`), then `GossipDigestSerializationHelper.deserialize` (`:96`, `:64-71`): `size = readInt()` (`:66`) and
**`new ArrayList<GossipDigest>(size)` (`:67`)**. This runs in `processSmallMessage` (after steps 2–4, wire size charged)
and before `GossipDigestSynVerbHandler` checks the cluster name (`gms/GossipDigestSynVerbHandler.java:56-60`). The two
strings are arbitrary (≤ 64 KiB each, `DataInputStream.readUTF`). `GOSSIP_DIGEST_ACK` starts with the same helper
(`GossipDigestAck.java:79`), so it is not a separate arm. The ACK/ACK2 maps are not tested (correction 4 of §1.1).

**2.1.5 Allocation limits (JDK 11, 64-bit, compressed class pointers).** HotSpot's largest array length is
2³¹ − 1 − 2 = **2,147,483,645 elements for every element type** (`arrayOopDesc::max_array_length`: `max_jint` minus the
2-word header). A longer request throws `OutOfMemoryError: Requested array size exceeds VM limit` before any GC, at any
heap; U18's stage 2 has shown this for `byte[2147483647]` at 2,048, 8,192 and 31,744 MiB (U18 `PROGRESS.md`, phases C–D).
A shorter one that no full GC can place throws `Java heap space`. G1 places each array ≥ 8 MiB as a humongous object in
contiguous 16-MiB regions (`-XX:G1HeapRegionSize=16m`, `conf/jvm11-server.options:66`).

**2.1.6 Endpoint and error paths.** HotSpot's OOM report writes the heap dump (`-XX:+HeapDumpOnOutOfMemoryError`,
`conf/jvm-server.options:120`) and runs `-XX:OnOutOfMemoryError="kill -9 %p"` (`conf/cassandra-env.sh:209`) at the throw
point (U18 §2.1 step 6; confirmed by U18's T-VM runs: exit 137). When the allocation **fits**, the next read hits the end
of the frame and throws `EOFException`. On a **header** site the exception leaves `processOneContainedMessage` (nothing
catches it in `extractHeader`, `deserializeParams` or `processFrameOfContainedMessages`), goes up through
`FrameDecoder.channelRead` (`net/FrameDecoder.java:281-287`, `:316-332`) to netty, and reaches
`InboundMessageHandler.exceptionCaught` → `fatalExceptionCaught` (`InboundMessageHandler.java:277-301`; the handler is
added after the frame decoder, `net/InboundConnectionInitiator.java:505`, `:516`): `inspectThrowable` (`:293`; an OOM
would be rethrown), ERROR `"{} unexpected exception caught while processing inbound messages; terminating connection"`
(`:298`), and **the connection is closed** (`:300`). `receivedCount` and the error callback are never reached, so the
per-peer counters do not change. On the **gossip** payload site the exception is caught in `processSmallMessage`
(`:176-181`): ERROR `"… unexpected exception caught while deserializing a message"`, `ErrorCount` + 1, the connection
stays open (U18's path). Per-peer counters survive a closed connection (`net/InboundMessageHandlers.java:301-363`,
`:408-415`), so a reconnect under the same `from` keeps counting.

### 2.2 Protection map (fixed before readings)

| Domain | Allocation and owner; release | Local contract (C) | Counter (K) | Scope and multiplicity | Lifetime | At the limit |
|---|---|---|---|---|---|---|
| **D1 declared-count arrays (claimed)** | `long[n]` (`ForwardingInfo.java:103`) then `Object[n]` (`:104`), locals of the header parse on a `Messaging-EventLoop` thread; garbage when the parse throws | **none**: n is only checked to fit an `int` (`VIntCoding.java:269-272`, `:542-548`) | none: the message is not counted (§2.1.6) | one pair per message; k = 1 per run | allocation + zero-fill (≈ 1 s for 3 GiB), both live together, then garbage | JVM refuses → OOM → `kill -9` |
| D1' secondary sites | `byte[length]` (`ByteArrayUtil.java:266`), `Object[count]` (`RangesSerializer.java:54`), `Object[size]` (`GossipDigestSyn.java:67`), `Node[2³⁰]` (S-CM-map) | none | none (header) / wire size (gossip) | one per message | transient | as D1 |
| D2 message size | `inferMessageSize` | `internode_max_message_size` 128 MiB (`Message.java:817-818`) | the param's **declared value length** (5 B) + header | per message | — | runs **after** D1; would not bound n in any order |
| D3 receive reserves | `acquireCapacity` (`InboundMessageHandler.java:140`) | 4 MiB per connection, 128 MiB per endpoint, 512 MiB global (`config/Config.java:256-261`), documented as on-wire size | wire size | per connection / peer / node | until processed | runs **after** D1 (header); before D1' gossip, charged 21 B |
| D4 frame | `FrameDecoderCrc` | < 2¹⁷ B per frame | frame bytes | per frame | — | bounds bytes, not counts |
| D5 admission | handshake, authenticator | `AllowAllInternodeAuthenticator`, encryption none | — | any host reaching 7000 | — | admits the forged peer (U18 D6) |
| D6 error handling | `OnOutOfMemoryError=kill -9 %p`; `JVMStabilityInspector` | not a control: one refused allocation ends the node | — | per node | — | — |
| D7 netty buffers (not claimed) | frame and cumulation buffers | `MaxDirectMemorySize` | — | per connection | ≤ one 27-byte frame | not claimed |

Aliases: none (the arrays are never published; a dump at OOM should show no array of the claimed size).

### 2.3 Configuration and budget audit (shipped defaults on `pc82`)

**As U18 §2.3**, every row: the two bring-up yaml edits (`listen_address: 10.10.1.2`, `seeds: "10.10.1.2:7000"`), all
other `conf/` shipped (`cluster_name: 'Test Cluster'`, `:26`; Murmur3 partitioner, `:389`), messaging version 12
(`storage_compatibility_mode: CASSANDRA_4`, `:2320`), internode limits at their defaults, G1 with 16-MiB regions,
`AlwaysPreTouch`, `-ea`, `HeapDumpOnOutOfMemoryError`, `OnOutOfMemoryError="kill -9 %p"`, the shipped GC log,
`MAX_HEAP_SIZE` per arm (`-Xms = -Xmx`), `MaxDirectMemorySize` resolved to 15,872 MiB on `pc82`. **Shipped default heap on
`pc82` = 31,744 MiB** (U18 §2.3 derivation: `cassandra-env.sh` `heap_limit = 31744` with G1; ½ RAM ≈ 64,000 MiB is larger).
B30 deltas:

| Setting | Class | Value |
|---|---|---|
| `UseCompressedOops` | JVM default (record from `VM.flags`) | on at every level used (≤ 31,744 MiB < 32 GiB) → `Object[]` element 4 B. If `VM.flags` shows it off at 31,744, recompute §2.4 with 8 B (it changes only T-heap-def and O-multi) |
| Instrumentation | instrumentation | heap dumps **on only at 2,048 MiB** test and secondary arms (≤ ≈ 1.2 GB each, analysed then deleted, at most 2 on disk); `-XX:-HeapDumpOnOutOfMemoryError` at every other heap (`JVM_EXTRA_OPTS`); JFR via `jcmd` in the arms of §2.6 |
| Intervention property | intervention arms only | `JVM_EXTRA_OPTS=-Dcassandra.u19.cap_declared_count=true` on the separate patched build (§2.8) |

**V6.** No capacity constraint is changed in any test arm. **V7 (written before readings).** As U18 §2.3: heaps ≥ 512 MiB
need no review; **2,048 MiB** is the ideal budget (what `cassandra-env.sh` resolves for a 4 GiB node) and carries every V
arm; **31,744 MiB** is what this node resolves (the shipped deployment); 8,192 MiB is a common explicit `MAX_HEAP_SIZE`;
the T-heap ladder searches upward for the largest failing heap. Direct memory and containers are not budgets here (the
optional `systemd-run --user --scope -p MemorySwapMax=0` wrapper is a guard, as U18). **Endpoint rule:** owner ruling
2026-12-06 ([`hadoop/node-requirements.md`](../../../hadoop/node-requirements.md) line 49): "A single allocation the JVM
refuses counts as an OOM endpoint (U3): both flavours, labelled — `Requested array size exceeds VM limit` (any heap) and
`Java heap space` for one oversized request." Precedents: Hadoop U3 (above) and Cassandra B19
([`native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed`](../native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed/),
T2, `Java heap space` for one declared length; its VM-limit arm was diagnostic only). Whether the ruling applies to
Cassandra is open (owner call 1, shared with U18). The `Java heap space` flavour at 2,048 MiB meets V7 by the standing rule
on its own.

### 2.4 Ceiling arithmetic

Sizes (16-B headers; `Object[]` 4 B per element with compressed oops; regions r(x) = ⌈x / 16 MiB⌉):

| Declared n | `long[n]` | `Object[n]` | Regions (long + Object) | Use |
|---|---|---|---|---|
| 2³¹ − 1 = 2,147,483,647 | refused (> 2,147,483,645 elements) | — | — | **T-VM**: VM limit at `:103`, any heap |
| 2,147,483,645 (largest allowed) | 17,179,869,176 B (16 GiB) | 8,589,934,596 B (8 GiB) | 1,024 + 513 = 1,537 | T-heap-def at 31,744 (1,984 regions): predicted to **fit** |
| **2²⁸ = 268,435,456** | 2,147,483,664 B (2 GiB + 16 B) | 1,073,741,840 B (1 GiB + 16 B) | **129 + 65 = 194** | **T-heap** |
| 2²⁶ = 67,108,864 | 536,870,928 B | 268,435,472 B | 33 + 17 = 50 | **C-EOF** (0.375 × a 2 GiB heap) |
| 1 | 24 B | 20 B | TLAB | WF (well-formed) |

- **C (contract) for D1:** none. Implicit bound: n ≤ 2³¹ − 1 (the `int`), and the JVM's element limit.
- **K:** the message is 17 B (27-B frame, 46 B on the connection with the 19-B `Initiate`), and **0** messages / 0 bytes
  in the node's per-peer counters (§2.1.6). U/K for T-heap = 3,221,225,504 B / 17 B ≈ 1.9 × 10⁸; T-VM requests
  8 × (2³¹ − 1) B ≈ 16 GiB for 17 B (≈ 1.0 × 10⁹).
- **Baseline B:** live heap after a histogram-forced full GC, idle node, forged connection open (R0). U18 measured
  **B = 87.2 MiB (6 regions) at 2,048 MiB** on the same build (U18 `PROGRESS.md` 23:31); B30's R0 re-measures it.
- **Why T-heap = 2²⁸ (the A1 lesson).** U18's T-heap (one 1.9 GiB `byte[]`, 122 regions) **fit** at 2,048 MiB because B
  left 122 free regions (U18 amendment A1). Here the first array alone, `long[2²⁸]`, is **129 regions, more than the whole
  2,048-MiB heap (128)**, so the 2,048-MiB failure does not depend on B or fragmentation. Surviving needs both arrays live
  at once: 194 regions + ⌈B / 16 MiB⌉ + f, where f counts regions lost to G1's parallel full-GC compaction.
- **Prediction per heap (T-heap, n = 2²⁸; B = 6 regions):**

  | Heap H (regions) | `long[]` (129) fits? | then `Object[]` (65) fits? | Predicted |
  |---|---|---|---|
  | 2,048 (128) | **no** | — | OOM `Java heap space`, OOM frame `ForwardingInfo.java:103` |
  | 2,560 (160) | yes (135) | no (200 > 160) | OOM `Java heap space`, frame `ArrayList.<init>` ← `ForwardingInfo.java:104` |
  | 3,072 (192) | yes | no (200 > 192) | OOM, frame `:104` |
  | 3,328 (208) | yes | yes if f ≤ 2 | boundary side: survive if 200 + f ≤ 208 |
  | 3,584 (224), 4,096 (256), 8,192, 31,744 | yes | yes | survive: both allocated, `EOFException`, connection closed, node up |

  Predicted boundary **H\* ≈ 16 MiB × (194 + ⌈B / 16 MiB⌉ + f) ≈ 3,200–3,328 MiB**; largest failing heap ≈ 3,072–3,200 MiB.
  A failure at 2,560 or 3,072 **at `:104`** shows that the `long[]` stays live while the `Object[]` is allocated (the
  `Object[]` alone, 65 + 6 regions, would fit).
- **C-EOF at 2,048:** 50 + 6 = 56 ≤ 128 regions even with B several times larger: allocated (U by JFR), then
  `EOFException`, connection closed, node up.
- **T-heap-def at 31,744 (n = 2,147,483,645):** 1,537 + ⌈B / 16 MiB⌉ ≤ 1,984 for B up to ≈ 7 GiB: predicted survive. So at
  the shipped heap one message kills the node only in the VM-limit flavour; the heap flavour needs ≥ 2 overlapping
  messages (O-multi, exploratory: 2 × 1,537 = 3,074 > 1,984).
- **Secondary arms:** S-CM (`byte[2³¹ − 1]`), S-SR and S-GS (`Object[2³¹ − 1]`) are refused at any heap (VM limit);
  S-CM-map (`Node[2³⁰]`, 257 regions) fails with `Java heap space` at 2,048.

### 2.5 Workload, environment and procedure

**Node, lock, layout: as U18 §2.5**, with B30 names. `pc82` only (`node1.jason92-326665`, x86_64, 40 cores, 125 GiB RAM,
`/mydata` 715 GiB, LAN IP **10.10.1.2**). Build `/mydata/s4/cassandra-base` (never modified). Run root **`/mydata/s4/u19/`**:
`cassandra/` (= `cp -a` of the base, the two yaml bring-up edits, `yaml.diff`, `conf/` md5s), `cassandra-iv/` (§2.8),
`harness/`, `runs/<run-id>/`. Forged peer, victim probe and instruments run on `pc82` itself; the peer connects to
**10.10.1.2:7000** and claims **`from` = 192.0.2.19:7000** (TEST-NET-1, RFC 5737; distinct from U18's 192.0.2.86 so the two
cases' logs never mix; the same in every run). **Lock:** `mkdir /mydata/s4/NODE-LOCK` with an `owner` file
(`B30 stage 2, <session>, <start EST>`); **U18's stage 2 holds it while this design is written**: poll every 60 s for
≤ 60 min, then stop and report `blocked`. Never run while another case holds the lock. Driver PID in
`/mydata/s4/DRIVER-u19.pid`. Preflight before every run as U18 (no `CassandraDaemon`, ports 7000/7199/9042 free,
`/mydata` ≥ 60 GiB free, `MemAvailable` ≥ 40 GiB; `uname -a`, `java -version`, `free -m`, `nproc`, `swapon --show`, jar md5s,
`/mydata/s4/` listing). Never touch other cases' folders (`/mydata/s4/u18/` included).

**Forged-peer client `harness/u19peer.py`** = U18's verified
[`harness/u18peer.py`](../ByteBufferUtil.read--forged-peer-declared-length-internode/harness/u18peer.py) (stdlib only,
`python3 -I`), copied and changed only as below. U18's `Initiate`/`Accept` (§2.5 A–B), CRC frame (C) and the message layout
(D) are unchanged; the `W` frame is byte-identical to U18's.

*D'. Message with params* (`Message.java:864-874` serialize, `:963-980` params; read side §2.1.2):

| Field | Encoding | Value |
|---|---|---|
| id, created-at, expiresIn | as U18 | 1, 2, 3 … per connection; `time.time()*1000` low 32 bits; 10000 (`A7 10`) |
| verb | unsigned vint | 63 `READ_RSP` (`3F`; `Verb.java:139`) for every header arm; 31 `ECHO_REQ` (`1F`; `:150`) in S-ECHO only; 14 `GOSSIP_DIGEST_SYN` (`0E`; `:144`) in the gossip arms |
| flags | unsigned vint | 0 (`00`): no reply to the forged `from` |
| params count | unsigned vint | 1 (`01`) in header arms; 0 in W and gossip |
| param type id | unsigned vint | 0 `FORWARD_TO` / 14 `CUSTOM_MAP` (`0E`) / 15 `SNAPSHOT_RANGES` (`0F`) |
| param value length | unsigned vint | the **exact** byte length of the value that follows (5, 4, 9; ignored by `deserializeParams` for known types, used by `inferMessageSize`) |
| param value | below | |
| payload size + payload | as U18 | **present only in W, WF and the gossip frames.** The header test frames **end right after the parameter value**: nothing follows the declared count, so a count that fits ends at once in `EOFException` |

*Parameter values and payloads* (vint encoding as U18 §2.5 D; the counts read by `readUnsignedVInt32` are canonical vints;
`SNAPSHOT_RANGES` and the gossip counts are 4-byte big-endian `int`s; `readUTF` strings are a 2-byte big-endian length plus
bytes):

| Kind | Verb | Param value / payload | Server outcome |
|---|---|---|---|
| **W** (pre-W, S2) | 63 | no params; payload `10` + 16 digest bytes (U18's W) | processed (`ProcessedCount` + 1) |
| **WF** (well-formed `FORWARD_TO`) | 63 | `FORWARD_TO` value (9 B): count `01`, target `06 C0 00 02 14 1B 58` (192.0.2.20:7000, `locator/InetAddressAndPort.java:407-425`), id `01`; then U18's W payload | header parsed (`long[1]`, `Object[1]`); `DigestResponse`; `ResponseVerbHandler` finds no callback (`net/ResponseVerbHandler.java:38-45`); processed |
| **FVM** (T-VM) | 63 | `FORWARD_TO` count `F0 7F FF FF FF` (2,147,483,647) | VM-limit OOM at `ForwardingInfo.java:103` |
| **FHEAP** (T-heap) | 63 | count `F0 10 00 00 00` (2²⁸) | §2.4 table |
| **FC** (C-EOF) | 63 | count `E4 00 00 00` (2²⁶) | allocated (768 MiB), then `EOFException` at the first entry's `readByte` (`InetAddressAndPort.java:409`) → connection closed; node up |
| FMAX (T-heap-def) | 63 | count `F0 7F FF FF FD` (2,147,483,645) | 31,744 MiB: allocated (24 GiB), `EOFException`, node up |
| FVME (S-ECHO) | 31 | as FVM | as FVM (the verb does not matter: the handler never runs) |
| CMVM (S-CM) | 63 | `CUSTOM_MAP` value (9 B): entries `01`, key `00 01 6B` ("k"), value length `F0 7F FF FF FF` | VM-limit OOM at `ByteArrayUtil.java:266` |
| CMMAP (S-CM-map, optional) | 63 | entries `F0 7F FF FF FF`, key `00 01 6B`, value length `00` | first `put` → `Node[2³⁰]` → `Java heap space` at 2,048 (`HashMap.resize` ← `CustomParamsSerializer.java:68`) |
| SRVM (S-SR) | 63 | `SNAPSHOT_RANGES` value (4 B): `7F FF FF FF` | VM-limit OOM at `RangesSerializer.java:54` |
| GSVM (S-GS) | 14 | payload (10 B): `00 01 61` ("a"), `00 01 62` ("b"), `7F FF FF FF` | VM-limit OOM at `GossipDigestSyn.java:67`, after D2/D3 charged 21 B |
| GW (C-GW) | 14 | payload (29 B): `readUTF` "u19-not-this-cluster", "b", digest count `00 00 00 00` | processed; WARN `ClusterName mismatch from /192.0.2.19:7000 u19-not-this-cluster!=Test Cluster` (`GossipDigestSynVerbHandler.java:56-60`); no reply, no state |

*F'. Test vectors* (id 1, created-at `0x12345678`, expiresIn 10000). Computed with the reference functions below (U18's
`crc32s`, `crc24`, `uvint`, `frame` unchanged) and read back by an independent reader written from the Java sources
(`FrameDecoderCrc` CRCs, `Message` header and `deserializeParams`, the four deserializers): every CRC matched and every
declared count read back; WF and the gossip frames parsed to the end with 0 bytes left. As a check of continuity, the
reference `initiate('192.0.2.86')` and `W` reproduce U18's vectors byte for byte.
- Initiate (`from` 192.0.2.19:7000, 19 B): `ca552dfa0c0c0c1206c00002131b580bce4824`; Accept(12, 12): `0000000c0000000c26f5673a`
- W (38 B): `1c00027b5a440112345678a7103f00001110000102030405060708090a0b0c0d0e0f43970fab`
- WF (49 B): `2700027a6d6b0112345678a7103f000100090106c00002141b58011110000102030405060708090a0b0c0d0e0f68058050`
- FVM (27 B): `110002de6b770112345678a7103f00010005f07fffffff39595713`
- FHEAP (27 B): `110002de6b770112345678a7103f00010005f0100000007e98ac70`
- FC (26 B): `100002c60b1f0112345678a7103f00010004e40000002bcb3b37`
- FMAX (27 B): `110002de6b770112345678a7103f00010005f07ffffffd153859fd`
- FVME (27 B): `110002de6b770112345678a7101f00010005f07fffffffe95a0a5c`
- CMVM (31 B): `150002b5a4410112345678a7103f00010e090100016bf07ffffffff07cfd01`
- CMMAP (31 B): `150002b5a4410112345678a7103f00010e09f07fffffff00016b0096e4cf71`
- SRVM (26 B): `100002c60b1f0112345678a7103f00010f047fffffff493992ac`
- GSVM (31 B): `150002b5a4410112345678a7100e00000a0001610001627fffffffc83ed258`
- GW (50 B): `280002ef9c880112345678a7100e00001d00147531392d6e6f742d746869732d636c757374657200016200000000b6b82cd1`

```python
# added to u18peer.py's functions (crc32s, crc24, uvint, frame unchanged); initiate() as U18 with ip='192.0.2.19'
def utf(s): b = s.encode(); return struct.pack('>H', len(b)) + b
def addr(ip, port): a = ipaddress.ip_address(ip).packed; return bytes([len(a) + 2]) + a + struct.pack('>H', port)
def message(mid, created_ms, verb, params=(), payload=None, expires_ms=10000):   # payload None: message ends after params
    b = uvint(mid) + struct.pack('>I', created_ms & 0xffffffff) + uvint(expires_ms) + uvint(verb) + uvint(0) + uvint(len(params))
    for ptype, value in params:
        b += uvint(ptype) + uvint(len(value)) + value
    if payload is not None:
        b += uvint(len(payload)) + payload
    return b
FWD, CUSTOM, RANGES = 0, 14, 15; READ_RSP, ECHO_REQ, SYN = 63, 31, 14
W_PAYLOAD = uvint(16) + bytes(range(16))
def kind_msg(k, mid, t):
    if k == 'W':     return message(mid, t, READ_RSP, (), W_PAYLOAD)
    if k == 'WF':    return message(mid, t, READ_RSP, [(FWD, uvint(1) + addr('192.0.2.20', 7000) + uvint(1))], W_PAYLOAD)
    if k in ('FVM', 'FHEAP', 'FC', 'FMAX'):
        return message(mid, t, READ_RSP, [(FWD, uvint({'FVM': 2147483647, 'FHEAP': 268435456, 'FC': 67108864, 'FMAX': 2147483645}[k]))])
    if k == 'FVME':  return message(mid, t, ECHO_REQ, [(FWD, uvint(2147483647))])
    if k == 'CMVM':  return message(mid, t, READ_RSP, [(CUSTOM, uvint(1) + utf('k') + uvint(2147483647))])
    if k == 'CMMAP': return message(mid, t, READ_RSP, [(CUSTOM, uvint(2147483647) + utf('k') + uvint(0))])
    if k == 'SRVM':  return message(mid, t, READ_RSP, [(RANGES, struct.pack('>i', 2147483647))])
    if k == 'GSVM':  return message(mid, t, SYN, (), utf('a') + utf('b') + struct.pack('>i', 2147483647))
    if k == 'GW':    return message(mid, t, SYN, (), utf('u19-not-this-cluster') + utf('b') + struct.pack('>i', 0))
```

*G'. Client modes (deltas from U18 §2.5 G).* `--kind {none,W,WF,FVM,FHEAP,FC,FMAX,FVME,CMVM,CMMAP,SRVM,GSVM,GW}`;
`--from 192.0.2.19:7000`; `--kind WF` and `--kind GW` send 3 frames of that kind (as U18's `--kind W`). **Reconnect for
post-W:** a header failure closes the connection (§2.1.6), so when `PEER_CLOSED` is seen before `--post-delay-s`, the
client opens a **new connection** under the same `from` (new `Initiate`, `Accept` check, 0.2 s) and sends the M post-W
frames there (log `RECONNECT_OK`); if the connection is still open (gossip arms, controls), post-W go on it as in U18.
`--conns k` (O-multi) as U18. Self-test **S0** = `u19peer.py --selftest` reproduces every vector of F' (and U18's `Initiate`
for 192.0.2.86) byte for byte before any node run.

**Self-tests S1–S3** as U18 §2.5, with scope `192.0.2.19_7000` (`org.apache.cassandra.metrics:type=InboundConnection,
scope=192.0.2.19_7000,name=…`). **S3 (R0 only; path attribution)** uses one **FC** frame: `system.log` ERROR
`… unexpected exception caught while processing inbound messages; terminating connection` with `java.io.EOFException` and
frames `InetAddressAndPort$Serializer.deserialize` ← `ForwardingInfo$1.deserialize(ForwardingInfo.java:108)` ←
`Message$Serializer.deserializeParams(Message.java:999)` ← `extractParams(:1022)` ← `extractHeader(:851)` ←
`InboundMessageHandler.processOneContainedMessage(InboundMessageHandler.java:126)`; the client sees `PEER_CLOSED`; JMX
`ReceivedCount`/`ProcessedCount`/`ErrorCount` unchanged at 3/3/0 (the message is counted nowhere); JFR shows two
`jdk.ObjectAllocationOutsideTLAB` events on one `Messaging-EventLoop-*` thread: `long[]` 536,870,928 B at
`ForwardingInfo.java:103` and `Object[]` 268,435,472 B at `ArrayList.<init>` ← `ForwardingInfo.java:104`. After the reconnect,
3 post-W are processed (6/6/0). If S3 fails, the case stops as `blocked (path)`.

**Victim probe** `harness/u18probe.py`, unchanged (native protocol v4 to 127.0.0.1:9042, `SELECT release_version FROM
system.local` every 500 ms).

**Driver `harness/run.sh`** = U18's [`run.sh`](../ByteBufferUtil.read--forged-peer-declared-length-internode/harness/run.sh)
with: `W=/mydata/s4/u19`; the B30 kinds; `from`/scope 192.0.2.19; property `-Dcassandra.u19.cap_declared_count=true` for
`iv`; `POSTW=0` for WF and GW; the post-run JMX line recorded after the reconnect; unit names `u19-…`. Per-run sequence,
preflight, start, 300-s start wait, `VM.flags`, probe, 20-s idle, S1/S2 gate, 50-ms death poll, 60-s hold, 30-s probe tail,
SIGTERM/SIGKILL and the classification rules (**`OOM-VM`**, **`OOM-heap`**, **`alive`**, **`invalid`**, **`other`**; never
match the JVM option echo) are U18's. Reuse U18's `Jmx.java`, `JfrAlloc.java`, `hprof_oome_thread.py`, `hprofhist.py`
(copied, not edited).

**Order of runs** (stock build unless I; heap in MiB; dumps on only where stated):

| Phase | Runs | Arms |
|---|---|---|
| A | — | lock, preflight, layout, conf edit, patched build (§2.8), harness, S0 |
| B | 1 | **R0** (2,048; JFR on; not a reading): S1, S2, S3 (FC), B (histogram-forced full GC, `GC.heap_info`), probe check. Gate for everything below |
| C | 21 | at 2,048, round-robin × 3: **T-VM** (FVM, dump on), **T-heap** (FHEAP, dump on), **C-WF**, **C-EOF** (FC, JFR on), **I-VM**, **I-heap**, **I-WF** (patched, property on) |
| D | 4 | **T-VM-def** × 3 at 31,744 (shipped default heap, dumps off); **T-VM-8G** × 1 at 8,192 (dumps off) |
| E | ≤ 9 | **T-heap ladder** (FHEAP; dumps off; JFR on): 2,560 → 3,072 → 3,328 → 3,584 → 4,096, stopping at the first survivor; one 16-MiB-multiple bisection step between the largest failing and the first surviving heap; then 2 more runs at the largest failing heap (≥ 3 there in all). Plus **T-heap-def** × 1 at 31,744 (FMAX, predicted survive, JFR on) |
| F | 5 | secondary arms at 2,048, one run each, dumps on for the OOM arms (analyse, then delete): **S-CM** (CMVM), **S-SR** (SRVM), **S-GS** (GSVM), **C-GW** (GW), **S-ECHO** (FVME) |
| G (optional, drop first) | ≤ 7 | **I-CM**, **I-SR**, **I-GS** × 1 each (patched, property on, 2,048); **S-CM-map** × 1 (CMMAP, 2,048); **I-P0** × 1 (patched build **without** the property, FVM, 2,048: must reproduce OOM-VM); **O-multi** × 1 at 31,744 (k = 2 connections, FMAX each, back to back; exploratory, not counted for V1–V7) |

Disk: dumps only at 2,048 MiB, at most 2 on disk at a time (analysed then deleted; keep size, sha256 prefix and findings);
JFR files ≤ 50 MiB each; run logs ≤ 100 MiB in all. Stop the queue if `/mydata` free < 60 GiB.

### 2.6 Instruments (U independent of K)

| What | How | When | Independent of K? |
|---|---|---|---|
| **Endpoint** | `stdout.log` OOM banner (and HotSpot's `Executing /bin/sh -c "kill -9 <pid>"`), `exit.txt` = 137, PID gone (50-ms poll), no shutdown sequence in `system.log`; t_death − t_send | every run | — |
| **U, the arrays** | JFR `jdk.ObjectAllocationOutsideTLAB` (`settings=profile`) read with U18's `JfrAlloc.java` (events ≥ 1 MiB: size, class, thread, 8 frames): `long[]` 8n + 16 B at `ForwardingInfo.java:103` and `Object[]` 4n + 16 B at `ArrayList.<init>` ← `:104`, same thread, same millisecond range | R0, C-EOF, ladder survivors, T-heap-def, I arms (none expected) | yes |
| **U at OOM** | 2,048-MiB OOM arms: heap dump → `hprof_oome_thread.py` (OOM thread `Messaging-EventLoop-*`; predicted top frames per arm: T-VM/T-heap `ForwardingInfo$1.deserialize(ForwardingInfo.java:103)` ← `Message$Serializer.deserializeParams(Message.java:999)` ← `extractParams(:1022)` ← `extractHeader(:851)` ← `InboundMessageHandler.processOneContainedMessage(:126)` ← `AbstractMessageHandler.processFrameOfContainedMessages(:240)`; S-CM `ByteArrayUtil.readWithVIntLength(:266)` ← `CustomParamsSerializer.deserialize(:68)` ← `deserializeParams(:999)`; S-SR `ArrayList.<init>` ← `RangesSerializer.deserialize(:54)` ← `:999`; S-GS `ArrayList.<init>` ← `GossipDigestSerializationHelper.deserialize(GossipDigestSyn.java:67)` ← `GossipDigestSynSerializer.deserialize(:96)` ← `Message$Serializer.deserialize(Message.java:761)` ← `processSmallMessage(InboundMessageHandler.java:166)`) and `hprofhist.py` (used heap ≈ B; no array of the claimed size) | T-VM, T-heap, S-* at 2,048 | yes |
| **Ladder attribution** | the failing frame without a dump: not available (dumps off above 2,048). The ladder records the flavour and t_death; the `:103` vs `:104` split is read from the surviving JFR events and from the 2,048 dumps. If stage 2 wants the frame at 2,560 or 3,072, it may turn the dump on for one ladder run there (disk permitting) | E | yes |
| **GC** | shipped `gc.log`: `Pause Full (G1 Humongous Allocation)` (0–2) before `Java heap space`; none before the VM-limit flavour; `GC.heap_info` after R0's histogram (B) | every run / R0 | yes |
| **K** | per-peer JMX `InboundConnection,scope=192.0.2.19_7000`: `ReceivedCount`, `ReceivedBytes`, `ProcessedCount`, `ErrorCount`, `ErrorBytes`, `CorruptFrames*`, before the payload and after the reconnect (survivors); client byte counts (46 B for one header test connection) | every run that survives | the counted side |
| **Service ("other users")** | `u18probe.py`: success rate, p50/p99, first failure after t_send | every run | — |
| **Path (survivors)** | `system.log` ERROR text and stack (§2.1.6; `B30 diagnostic: declared …` in I arms); client `PEER_CLOSED` then `RECONNECT_OK` | C-EOF, ladder survivors, T-heap-def, I arms, C-GW | — |

Sampling: each claimed event is one allocation of ≤ a few seconds, so per-event records (JFR, dump, log) are used; the only
forced GC is R0's histogram, before any payload.

### 2.7 Predicted response, outcome rows and stopping budget

| Arm (heap MiB) | Runs | Predicted endpoint | Predicted readings |
|---|---|---|---|
| **T-VM** (2,048) | 3 | **OOM-VM 3/3**, killed ≤ 30 s after t_send (dump included; U18: 7.0–7.1 s) | banner `Requested array size exceeds VM limit`; no GC between t_send and death; OOM frame `ForwardingInfo.java:103`; probe fails from death on |
| **T-heap** (2,048) | 3 | **OOM-heap 3/3** ≤ 30 s | 0–2 `Pause Full (G1 Humongous Allocation)`, banner `Java heap space`; OOM frame `:103`; heap in dump ≈ B |
| **C-WF** (2,048) | 3 | **alive 3/3** | `ReceivedCount` = `ProcessedCount` = 6 (3 pre-W + 3 WF), `ErrorCount` 0; probe ≥ 99 % |
| **C-EOF** (2,048) | 3 | **alive 3/3** | JFR: `long[]` 536,870,928 B + `Object[]` 268,435,472 B (U = 768 MiB vs K = 0 counted bytes); ERROR "… terminating connection" with `EOFException` at `ForwardingInfo.java:108`; counters unchanged by the FC message; after the reconnect 6/6/0; probe ≥ 99 % |
| **I-VM**, **I-heap** (2,048, patched) | 3 + 3 | **alive 3/3** each | ERROR "… terminating connection" with `java.io.EOFException: B30 diagnostic: declared FORWARD_TO count 2147483647 (or 268435456) exceeds the 0 bytes remaining`; no JFR event ≥ 1 MiB at `ForwardingInfo`; post-W after reconnect processed (6) |
| **I-WF** (2,048, patched) | 3 | **alive 3/3** | as C-WF (6/6/0): the patch does not stop well-formed `FORWARD_TO` |
| **T-VM-def** (31,744) | 3 | **OOM-VM 3/3** ≤ 5 s | banner, exit 137; probe fails |
| **T-VM-8G** (8,192) | 1 | OOM-VM | as above |
| **T-heap ladder** (2,560 → 4,096) | ≤ 8 | OOM-heap up to H\* ≈ 3,200–3,328, alive above | survivors: both JFR events (2,147,483,664 B and 1,073,741,840 B), `EOFException`, reconnect, 6/6/0 |
| **T-heap-def** (31,744, FMAX) | 1 | alive | JFR: 17,179,869,176 B + 8,589,934,596 B |
| **S-CM**, **S-SR**, **S-ECHO** (2,048) | 1 each | OOM-VM | OOM frames of §2.6 |
| **S-GS** (2,048) | 1 | OOM-VM | `ReceivedCount` + 1 before death is not observable; OOM frame `GossipDigestSyn.java:67` |
| **C-GW** (2,048) | 1 | alive | WARN `ClusterName mismatch from /192.0.2.19:7000 …`; `ProcessedCount` 6 (3 pre-W + 3 GW) |
| I-CM / I-SR / I-GS (optional) | 1 each | alive | `B30 diagnostic: declared byte[] length / SNAPSHOT_RANGES count / gossip digest count 2147483647 exceeds the 0 bytes remaining`; I-GS: ERROR "… while deserializing a message", `ErrorCount` 1, connection open |
| S-CM-map (optional) | 1 | OOM-heap | frame `HashMap.resize` ← `CustomParamsSerializer.java:68` |
| I-P0 (optional) | 1 | OOM-VM | the patched build is stock without the property |
| O-multi (optional) | 1 | uncertain (OOM-heap if the two 24-GiB parses overlap) | exploratory |

**Outcome rows.**

| # | Observation | Reading |
|---|---|---|
| O1 | T arm: banner of the arm's flavour, exit 137, dump OOM frame `ForwardingInfo.java:103` (2,048) | mechanism confirmed; OOM endpoint + node loss |
| O2 | T-VM: no OOM; JFR shows a `long[]` allocation | refuted for that flavour (record `VM.flags`) |
| O3 | T-heap at 2,048: no OOM | not predicted (the `long[]` exceeds the heap): record `VM.flags` (`MaxHeapSize`, region size); then the heap-space flavour is a false positive at V7 and the VM-limit flavour stands alone |
| O4 | OOM thrown but the process stays up | record `JVMStabilityInspector` lines and whether the node dies later; the OOM endpoint stands |
| O5 | first OOM on a thread other than `Messaging-EventLoop-*`, or OOM frame outside the claimed site | record it; check S2 and the payload send |
| O6 | S1/S2 fail, corrupt frames, handshake closed before the payload | `invalid`: fix the harness, rerun |
| O7 | a control (C-WF, C-EOF, C-GW) or an I arm reaches OOM | attribution fails: retry unless a recorded harness error explains it |
| O8 | C-EOF: connection not closed, or counters change for the FC message | §2.1.6 wrong; record it (the mechanism claim does not depend on it) |

**Stopping budget.** Per run: the endpoint, or the 60-s hold after t_send (+ reconnect, post-W and the 30-s probe tail);
daemon start ≤ 300 s; ≤ 6 min wall per run. A run classed `invalid` or `other` is rerun once; a second failure of the same
slot is reported, not retried. Whole stage 2: ≤ 50 runs, ≤ 4.5 h of node time after the lock is acquired (≈ 2 min per
2,048-MiB run, ≈ 3 min per 31,744-MiB run, ≈ 15 min for the patched build). No escalation after an OOM beyond the listed
ladder. Drop order if short of time: (1) phase G; (2) the two repeats at the largest failing ladder heap; (3) T-heap-def;
(4) T-VM-8G; (5) S-ECHO, C-GW. Phases B, C, T-VM-def and S-CM/S-SR/S-GS are never dropped; if B, C and T-VM-def cannot all
run, the verdict is `retry`.

**False positive or retry (playbook).**
- **True positive:** T-VM and/or T-heap at 2,048 reach OOM 3/3 (O1), C-WF and C-EOF survive 3/3, I-VM, I-heap and I-WF
  survive 3/3, S0–S3 passed, V1–V7 hold. The heap-space flavour alone suffices under the standing V7 rule; the VM-limit
  flavour (with T-VM-def at the shipped heap) counts under the 2026-12-06 ruling if the owner applies it to Cassandra. The
  secondary arms widen the finding (other params, gossip) but are single runs: they are reported as `1/1`, not as V1.
- **False positive:** with S1–S3 passed and the header parse proven to allocate (C-EOF's JFR events), neither T arm reaches
  OOM at 2,048 (O2 + O3).
- **Retry:** anything else: OOM in a control or I arm (O7), persistent `invalid`, or a T arm whose OOM cannot be attributed
  (O5).

**Cleanup (end of stage 2).** Stop every process the runs started (daemon, peer, probe, JMX readers, background build);
check with `ps -u $(id -un) -o pid=,args=` filtered with `awk`; remove `/mydata/s4/DRIVER-u19.pid` and release
`/mydata/s4/NODE-LOCK` (only if this session holds it). Trim `/mydata/s4/u19/` to `runs/*/` small logs and `harness/`; delete
`cassandra/`, `cassandra-iv/`, every `data/`, dump and `.jfr`. Copy excerpts to this folder's `logs/` and the harness to
`harness/`. Nothing is left running.

### 2.8 Controls and intervention

- **C-WF (well-formed peer, V2):** same forged peer, handshake, frame format and verb, with a valid one-target
  `FORWARD_TO`, which the node parses and ignores (`READ_RSP`), and no reply goes to the forged `from`. `READ_RSP` is the
  carrier, not `ECHO_REQ`, because `EchoVerbHandler` answers `ECHO_RSP` to the forged `from`
  (`service/EchoVerbHandler.java:42`), which would make the node open an outbound connection to 192.0.2.19. The verb does
  not matter to the header site; S-ECHO shows that once.
- **C-EOF (declared count under the limit, V2):** the same 17-byte header-only message shape with n = 2²⁶ (one byte
  shorter vint): 768 MiB (0.375 × the heap) is allocated and released at the `EOFException`; the node stays up. It isolates
  the size of n relative to the free heap as the cause, everything else equal (bytes on the wire, verb, path).
- **C-GW (gossip control):** a well-formed SYN with an empty digest list and a wrong cluster name.
- **Intervention I (bound a declared count or length by the bytes remaining, V4)**, patched build in a separate tree. The
  exact diff (to be saved as `harness/u19-iv.diff`, sha256 `d9c6433392ee187976b07d167c1c5394a9e510c891ef442e4664e3f8e6335bc9`)
  was checked with `git apply --check` and applied to copies of the five pinned files; the result matched the intended
  edit:

  ```diff
  diff --git a/src/java/org/apache/cassandra/gms/GossipDigestSyn.java b/src/java/org/apache/cassandra/gms/GossipDigestSyn.java
  --- a/src/java/org/apache/cassandra/gms/GossipDigestSyn.java
  +++ b/src/java/org/apache/cassandra/gms/GossipDigestSyn.java
  @@ -64,6 +64,7 @@
       static List<GossipDigest> deserialize(DataInputPlus in, int version) throws IOException
       {
           int size = in.readInt();
  +        org.apache.cassandra.utils.ByteArrayUtil.u19CheckDeclared(in, size, "gossip digest count");
           List<GossipDigest> gDigests = new ArrayList<GossipDigest>(size);
           for (int i = 0; i < size; ++i)
               gDigests.add(GossipDigest.serializer.deserialize(in, version));
  diff --git a/src/java/org/apache/cassandra/net/CustomParamsSerializer.java b/src/java/org/apache/cassandra/net/CustomParamsSerializer.java
  --- a/src/java/org/apache/cassandra/net/CustomParamsSerializer.java
  +++ b/src/java/org/apache/cassandra/net/CustomParamsSerializer.java
  @@ -62,6 +62,7 @@
       public Map<String, byte[]> deserialize(DataInputPlus in, int version) throws IOException
       {
           int entries = in.readUnsignedVInt32();
  +        ByteArrayUtil.u19CheckDeclared(in, entries, "CUSTOM_MAP entries");
           Map<String, byte[]> customParams = Maps.newHashMapWithExpectedSize(entries);
   
           for (int i = 0 ; i < entries ; ++i)
  diff --git a/src/java/org/apache/cassandra/net/ForwardingInfo.java b/src/java/org/apache/cassandra/net/ForwardingInfo.java
  --- a/src/java/org/apache/cassandra/net/ForwardingInfo.java
  +++ b/src/java/org/apache/cassandra/net/ForwardingInfo.java
  @@ -99,6 +99,7 @@
           {
               assert version >= VERSION_40;
               int count = in.readUnsignedVInt32();
  +            org.apache.cassandra.utils.ByteArrayUtil.u19CheckDeclared(in, count, "FORWARD_TO count");
   
               long[] ids = new long[count];
               List<InetAddressAndPort> targets = new ArrayList<>(count);
  diff --git a/src/java/org/apache/cassandra/utils/ByteArrayUtil.java b/src/java/org/apache/cassandra/utils/ByteArrayUtil.java
  --- a/src/java/org/apache/cassandra/utils/ByteArrayUtil.java
  +++ b/src/java/org/apache/cassandra/utils/ByteArrayUtil.java
  @@ -257,12 +257,24 @@
           return b;
       }
   
  +    // B30 diagnostic (intervention I, OC-738): refuse a declared count or length above the bytes left in an in-memory buffer
  +    public static final boolean U19_CAP = Boolean.getBoolean("cassandra.u19.cap_declared_count");
  +
  +    public static void u19CheckDeclared(DataInput in, long declared, String what) throws IOException
  +    {
  +        if (U19_CAP && in instanceof org.apache.cassandra.io.util.DataInputBuffer
  +            && declared > ((org.apache.cassandra.io.util.DataInputBuffer) in).available())
  +            throw new java.io.EOFException("B30 diagnostic: declared " + what + ' ' + declared + " exceeds the "
  +                                           + ((org.apache.cassandra.io.util.DataInputBuffer) in).available() + " bytes remaining");
  +    }
  +
       public static byte[] readWithVIntLength(DataInputPlus in) throws IOException
       {
           int length = in.readUnsignedVInt32();
           if (length < 0)
               throw new IOException("Corrupt (negative) value length encountered");
   
  +        u19CheckDeclared(in, length, "byte[] length");
           byte[] bytes = new byte[length];
           in.readFully(bytes);
           return bytes;
  diff --git a/src/java/org/apache/cassandra/utils/RangesSerializer.java b/src/java/org/apache/cassandra/utils/RangesSerializer.java
  --- a/src/java/org/apache/cassandra/utils/RangesSerializer.java
  +++ b/src/java/org/apache/cassandra/utils/RangesSerializer.java
  @@ -51,6 +51,7 @@
       public Collection<Range<Token>> deserialize(DataInputPlus in, int version) throws IOException
       {
           int count = in.readInt();
  +        org.apache.cassandra.utils.ByteArrayUtil.u19CheckDeclared(in, count, "SNAPSHOT_RANGES count");
           List<Range<Token>> ranges = new ArrayList<>(count);
           IPartitioner partitioner = DatabaseDescriptor.getPartitioner();
           for (int i = 0; i < count; i++)
  ```

  `DataInputBuffer.available()` is the buffer's remaining bytes (`io/util/DataInputBuffer.java:64-68`). On the header path
  that is the rest of the frame (`Message.java:1017-1020`), on the gossip path the rest of the message
  (`InboundMessageHandler.java:161-164`). Every element of these lists takes at least one byte, so a count above it can
  only end in `EOFException`: the check refuses nothing well-formed. A header is wholly in the first frame of a large
  message (`Message.java:822-829`), so large messages are not affected; a non-`DataInputBuffer` input (`ChunkedInputPlus`)
  skips the check. The property defaults to false, so the patched build without it is stock (I-P0). `ByteArrayUtil`
  already imports `DataInput` and `IOException`; the other files call the helper by its full name.
  **Build (stage 2, on `pc82`, as U18 §2.8):** `cp -a /mydata/s4/cassandra-base /mydata/s4/u19/cassandra-iv`; in it
  `git apply --recount harness/u19-iv.diff` (or `patch -p1`); `rm -f` the stale classes under `build/classes/main/org/apache/cassandra/`
  (`net/ForwardingInfo*.class`, `net/CustomParamsSerializer*.class`, `utils/ByteArrayUtil*.class`,
  `utils/RangesSerializer*.class`, `gms/GossipDigestSyn*.class`, `gms/GossipDigestSerializationHelper*.class`);
  `ant jar > build-iv.log 2>&1` (never in `cassandra-base`). Same two yaml bring-up edits. Check
  `javap -p -c -classpath build/apache-cassandra-5.0.9-SNAPSHOT.jar 'org.apache.cassandra.net.ForwardingInfo$1' | grep -c u19CheckDeclared` ≥ 1
  and `… org.apache.cassandra.utils.ByteArrayUtil | grep -c U19_CAP` ≥ 1 in the iv tree, 0 in `cassandra/`; record both jar
  md5s. Fallback if `ant` fails (U18 / B19 A2): `javac -g --release 11 -cp 'build/apache-cassandra-5.0.9-SNAPSHOT.jar:lib/*'`
  the five patched files, `jar uf` their classes into the iv jar, delete the stale copies, same `javap` check. Run with
  `JVM_EXTRA_OPTS=-Dcassandra.u19.cap_declared_count=true` (I arms); the original failure (T arms) runs on the unmodified
  `cassandra/`.
  **I prediction:** FVM and FHEAP are refused before `new long[]`; ERROR "… terminating connection" with the `B30
  diagnostic` message; no JFR event ≥ 1 MiB at `ForwardingInfo`; the node stays up. **Throughput check:** I-WF's 3 WF
  frames and the post-W after the reconnect are processed, and the probe stays ≥ 99 %.
- **Classification by measurement (D1):** C = none; U = 12n + 32 B (refused at 2,048 for n = 2²⁸; refused at any heap for
  n = 2³¹ − 1; 768 MiB allocated in C-EOF, measured by JFR); K = 0 counted messages and bytes on the node, 17 B on the wire
  → **unprotected accumulation (amplification)**, U/K ≈ 1.9 × 10⁸ (T-heap).
- **V mapping:** V1 = T-VM 3/3, T-heap 3/3 (2,048) and T-VM-def 3/3 (31,744); V2 = C-WF 3/3, C-EOF 3/3; V3 = JFR events
  (R0, C-EOF, ladder survivors, T-heap-def) and the 2,048 dumps vs the per-peer counters; V4 = I-VM 3/3, I-heap 3/3, I-WF 3/3
  with post-W throughput; V5 = banner, `exit.txt`, dump OOM-thread stack, GC log; V6 = defaults (§2.3); V7 = 2,048 MiB up to
  the shipped 31,744 MiB (VM limit) and up to the measured largest failing heap (heap space).

### 2.9 Threat model (stage 3-b note) and open owner calls

- **3-b:** privilege **network peer (no credentials)**. Network position: a host that can open TCP to the node's
  `listen_address:7000`. Reach: **alone**, one 46-byte connection, no schema, no table, no gossip state, no prior message.
  Blast radius: the node it connects to dies for every client and replica set it serves; it can be repeated against every
  node in turn (no state, no rate limit; a restarted node accepts the same frame). **Less visible than U18:** the offending
  message is never counted by the internode metrics, and nothing is logged before the OOM banner except the INFO
  `messaging connection established` line naming the forged `from`. The gossip arm reaches the same end through a
  different verb that every node must accept.
- **Owner calls:** (1) whether the 2026-12-06 Hadoop ruling (a JVM-refused single allocation is an OOM endpoint, both
  flavours labelled) applies to Cassandra (shared with U18 call 1; B19 treated its VM-limit arm as diagnostic only).
  (2) The label: U (no control claims the count, and the size check would not bound it even if it ran first; chosen) or B,
  ordering gap (if `internode_max_message_size`, CASSANDRA-3017's "malicious adversaries" limit, is read as meant to cover
  header deserialization). (3) OC-93's `Batch` `ArrayList(count)` (`Batch.java:155`): not covered; add it as one more
  secondary arm here (`BATCH_STORE_REQ` payload, the S-GS shape) or leave it to OC-93 / U18. (4) The gossip arm is a payload
  site after the reserves: keep it as a secondary arm of B30 (OC-738 names it) or split it into its own case if it needs V1
  repetitions. (5) The ACK/ACK2 maps (table only at the first `put`) are not tested.

`sha256 of §1–§2 at freeze: c9820e4d8f10d15df0ee5695dd1ca51ffe19cce329ea751ed4fe7255bc779b8a` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-08 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2: a fresh OOM-agent session (subagent; session node `node0.jason92-330682`), 2026-12-08 00:57 –
03:10 EST, on `pc82` only. Freeze hash re-computed at 00:57 and 01:03 EST: `c9820e4d…b779b8a`, **matches**. Node lock
`/mydata/s4/NODE-LOCK` taken at 00:58 (free; U18 had released it) and released at 03:01 EST. **44 runs** (R0 + 21 phase C
+ 4 phase D + 7 phase E + 5 phase F + 6 phase G; 0 reruns: no run was `invalid` or `other`), 01:02 – 03:00 EST of node
time (≈ 2 h, inside the 4.5-h budget and the 50-run cap). Outcome classes: 22 `alive`, 12 `OOM-VM`, 10 `OOM-heap`.

### 3.0 Amendments (dated, each made before the readings it affects)

- **A1 (2026-12-08 01:02 EST, before R0) — post-W timing for header kinds (design §2.5 G').** The frozen client sends the
  post-W at `--post-delay-s 3` after the payload and reconnects only "when `PEER_CLOSED` is seen before" that. A header
  parse that takes longer than 3 s (predicted for FMAX at 31,744 MiB: 24 GiB allocated and zero-filled; possible on the
  ladder near the boundary, where U18 saw 1.4–1.7 s of back-to-back full GCs) would get its post-W on the connection the
  node is about to close, and they would be lost, so the post-run counters would not show the throughput check. Change:
  for the header kinds (FVM, FHEAP, FC, FMAX, FVME, CMVM, CMMAP, SRVM) the client gives an open connection up to
  **15 s more** (`--post-wait-close-s 15`) to close before sending the post-W on it; when it closes, the client reconnects
  under the same `from` as designed, no earlier than 1.5 s after the close (so the driver can read the counters between
  the close and the reconnect, `jmx-mid.txt`, which S3/O8 ask for). Gossip, W/WF/GW kinds unchanged (0 s). It changes no
  payload, heap, build or endpoint rule; the 60-s hold covers it. *Used:* only THEAPDEF_r1 needed it (connection closed
  at t_send + 6.52 s; reconnect at + 8.23 s); in every other surviving header run the close came at + 0.20–0.89 s, before
  the 3-s post-delay, i.e. exactly the frozen behaviour.
- No other amendment. The design was run as frozen (phases A–G, every optional arm included). Deviations that change no
  reading are in §3.5.

### 3.1 Environment (recorded)

| Item | Value |
|---|---|
| Node | `pc82` = node1.jason92-326665, x86_64, 40 cores, `free -m` total 128,850 MiB, swap 8 GiB (0 for the measured scope: `systemd-run --user --scope -p MemorySwapMax=0`), kernel 5.15.0-203-generic, Ubuntu 22.04; clock in MST (all times here EST; `system.log` stamps are UTC) ([`logs/env.txt`](logs/env.txt)) |
| JDK | OpenJDK 11.0.33+9 (Ubuntu); G1, `G1HeapRegionSize` 16,777,216, `AlwaysPreTouch`, **`UseCompressedOops` on at every heap used, 31,744 MiB included** (so `Object[]` elements are 4 B, as §2.3 assumed) |
| Build (T, C, D, E, F, S-CM-map, O-multi) | copy of `/mydata/s4/cassandra-base` (never modified); jar md5 `c560848c966e329bbfdbb143497b1b66` (= base). The 7 source files of the path (`ForwardingInfo`, `CustomParamsSerializer`, `ByteArrayUtil`, `RangesSerializer`, `GossipDigestSyn`, `Message`, `InboundMessageHandler`) are md5-identical to `systems/cassandra/source/` |
| Build (I arms, I-P0) | separate copy, [`harness/u19-iv.diff`](harness/u19-iv.diff) (sha256 `d9c64333…35bc9` = §2.8) applied with `patch -p1` (5 files), the stale classes listed in §2.8 deleted, `ant jar` (14 s, 6 sources compiled; [`logs/build-iv.log`](logs/build-iv.log)); jar md5 `82817bb711ea0a9c4248c00160234a74`; `javap … ForwardingInfo$1 \| grep -c u19CheckDeclared` = 1 and `… ByteArrayUtil \| grep -c U19_CAP` = 3 in iv, 0 and 0 in base; the call is also present in `CustomParamsSerializer`, `RangesSerializer`, `GossipDigestSerializationHelper` (1 each) |
| yaml | only `listen_address: 10.10.1.2` and `seeds: "10.10.1.2:7000"` ([`logs/yaml.diff`](logs/yaml.diff)); every other `conf/` file md5-identical to the base ([`logs/conf-md5.txt`](logs/conf-md5.txt) vs [`logs/conf-md5-base.txt`](logs/conf-md5-base.txt)) |
| Resolved budgets (`VM.flags`) | `MaxHeapSize` 2,147,483,648 at 2,048 MiB; 8,589,934,592 at 8,192; **33,285,996,544 (31,744 MiB) = what `cassandra-env.sh` resolves on this node** (§2.3); ladder heaps as named; `MaxDirectMemorySize` 16,642,998,272 (15,872 MiB) at every heap |
| OOM handling | `-XX:+HeapDumpOnOutOfMemoryError` at 2,048 MiB (phases B, C, F, G except I-P0); `-XX:-HeapDumpOnOutOfMemoryError` in D, E, I-P0, O-multi (confirmed in `VM.flags`); `-XX:OnOutOfMemoryError=kill -9 %p` in every run |
| Handshake (S1) | every run: `HANDSHAKE_OK use=12 max=12` and INFO `/192.0.2.19:7000(/10.10.1.2:…)->/10.10.1.2:7000-SMALL_MESSAGES-… messaging connection established, version = 12, framing = CRC, encryption = unencrypted` |
| JMX scope (S2) | `org.apache.cassandra.metrics:type=InboundConnection,scope=192.0.2.19_7000,name=…` (14 beans, [`logs/runs/R0/jmx-names.txt`](logs/runs/R0/jmx-names.txt)); every run: `ReceivedCount` 3, `ProcessedCount` 3, `ErrorCount` 0, `CorruptFrames*` 0, `ReceivedBytes` 84 before the payload (O-multi: 6/6/0 over 2 connections) |

Raw data on the node: `pc82:/mydata/s4/u19/runs/<run>/` (trimmed to 7.5 MB in all: `driver.txt`, `result.txt`,
`client.log`, `probe.csv`, `stdout.log`, `vm-flags.txt`, `vm-cmdline.txt`, `jmx-*.txt`, `gc-full.txt`, `gc-tail.txt`,
`system-*.txt`, `oome-thread.txt`, `hprofhist.txt`, `jfr-alloc.txt`, `post.txt`), `runs/summary.txt`, `runs/queue.log`.
Both Cassandra trees, all `data/` and `logs/` directories, the 10 heap dumps and every JFR file were deleted after
analysis. Committed excerpts: [`logs/`](logs/) (`logs/runs/summary.txt` = one line per run from
[`harness/summarize.py`](harness/summarize.py); per-run `result.txt`, `client.log`, `driver.txt`, JMX, JFR, GC, system-log
and dump excerpts). Harness: [`harness/`](harness/) (`u19peer.py`, `run.sh`, `post.sh`, `queue.sh`, `ladder.sh`, `chain.sh`,
`summarize.py`, `q-*.txt` (the run lists), `u19-iv.diff`; copied unchanged from U18: `u18probe.py`, `Jmx.java`,
`JfrAlloc.java`, `hprof_oome_thread.py`, `hprofhist.py`).

**S0** (offline, session node and `pc82`): `u19peer.py --selftest` reproduced all 13 vectors of §2.5 F', U18's `Initiate`
for 192.0.2.86 and 6 vint examples byte for byte (`S0 PASS`).

### 3.2 Phase B — R0 (2,048 MiB, FC, JFR on; gate, not a reading)

| Check | Reading |
|---|---|
| S1, S2 | pass; 3/3/0, `ReceivedBytes` 84 (28 B per W message) |
| B | `GC.class_histogram` (forced full GC) then `GC.heap_info`: **used 89,325 KiB = 87.2 MiB → 6 regions** (= U18's 89,326 KiB). §2.4's T-heap boundary prediction is unchanged: H\* = 16 MiB × (194 + 6 + f) = 3,200 MiB + 16f |
| **S3** | one FC frame (26 B): client `PEER_CLOSED` at t_send + 222 ms; ERROR `/192.0.2.19:7000->/10.10.1.2:7000-SMALL_MESSAGES-… unexpected exception caught while processing inbound messages; terminating connection` / `java.io.EOFException` at `RebufferingInputStream.readByte(:180)` ← `InetAddressAndPort$Serializer.deserialize(InetAddressAndPort.java:409)` ← **`ForwardingInfo$1.deserialize(ForwardingInfo.java:108)`** ← `Message$Serializer.deserializeParams(Message.java:999)` ← `extractParams(:1022)` ← `extractHeader(:851)` ← `InboundMessageHandler.processOneContainedMessage(InboundMessageHandler.java:126)` ← `AbstractMessageHandler.processFrameOfContainedMessages(:240)` ([`logs/runs/R0/system-stack.txt`](logs/runs/R0/system-stack.txt)); JMX after the close **3/3/0, `ReceivedBytes` 84, `ErrorBytes` 0** (the message is counted nowhere); JFR `jdk.ObjectAllocationOutsideTLAB` on `Messaging-EventLoop-3-1`: **`long[]` 536,870,928 B at `ForwardingInfo.java:103`** and 65 ms later **`Object[]` 268,435,472 B at `ArrayList.<init>` ← `ForwardingInfo.java:104`**, both ← `Message.java:999` ← `:1022` ← `:851` ← `InboundMessageHandler.java:126`; `RECONNECT_OK` under the same `from`, 3 post-W processed → **6/6/0** → **pass** |
| Probe | 182/182 ok after t_send, max 7 ms |

### 3.3 Phase C — all arms at 2,048 MiB, round-robin × 3 (dumps on)

| Run | Build / n | Endpoint (class) | t_send → JVM gone | Banner / exit | Key readings | Probe after t_send |
|---|---|---|---|---|---|---|
| TVM_r1 | stock / 2,147,483,647 | **OOM-VM** | 7.25 s | `java.lang.OutOfMemoryError: Requested array size exceeds VM limit` → `Dumping heap` (1,177,185,376 B, 6.6 s) → `# … Executing /bin/sh -c "kill -9 …"`; exit 137 | dump OOM thread: `ForwardingInfo$1.deserialize(ForwardingInfo.java:103)` ← `(:63)` ← `Message$Serializer.deserializeParams(Message.java:999)` ← `extractParams(:1022)` ← `extractHeader(:851)` ← `InboundMessageHandler.processOneContainedMessage(:126)` ← `AbstractMessageHandler.processFrameOfContainedMessages(:240)` ← `processIntactFrame(:225)` ← `FrameDecoder.deliver(:322)`; dump: 980 MiB shallow incl. uncollected garbage, all `long[]` together 64.6 MiB (no array of the claimed size); **no GC after t_send** (last pause at uptime 4.2 s, OOM safepoint at 86.2 s) | 0/33, first failure +476 ms |
| TVM_r2 | same | **OOM-VM** | 7.08 s | same; dump 1,165,080,171 B; exit 137 | same stack; 969 MiB shallow; no GC after t_send | 0/33, +468 ms |
| TVM_r3 | same | **OOM-VM** | 7.29 s | same; dump 1,162,600,322 B; exit 137 | same stack; 967 MiB shallow; no GC after t_send | 0/33, +472 ms |
| THEAP_r1 | stock / 2²⁸ | **OOM-heap** | 1.33 s | `Pause Full (G1 Humongous Allocation) 66M->62M`, `62M->59M(2048M)` (`Humongous regions: 0->0`) → `java.lang.OutOfMemoryError: Java heap space` → dump (101,659,351 B, 0.4 s) → `kill -9`; exit 137 | dump OOM thread: **same stack, frame `ForwardingInfo.java:103`** (the 129-region `long[]` cannot be placed in 128 regions, §2.4); dump 75 MiB shallow (≈ B), all `long[]` 9.0 MiB | 0/31, +448 ms |
| THEAP_r2 | same | **OOM-heap** | 1.27 s | same 2 full GCs → 59 MiB; dump 102,787,992 B; exit 137 | same stack `:103` | 0/30, +448 ms |
| THEAP_r3 | same | **OOM-heap** | 1.32 s | same; dump 101,653,353 B; exit 137 | same stack `:103` | 0/31, +458 ms |
| CWF_r1–r3 | stock / WF ×3 | alive 3/3 | — | none (SIGTERM at end, 143) | `ReceivedCount` = `ProcessedCount` = 6, `ErrorCount` 0, `ReceivedBytes` 201 (84 + 3 × 39), `CorruptFrames*` 0; connection open to the end of the hold | 180/180 each, max 55 / 6 / 62 ms |
| CEOF_r1–r3 | stock / 2²⁶ | alive 3/3 | — | none | JFR (3/3): `long[]` **536,870,928 B** at `:103` + `Object[]` **268,435,472 B** at `ArrayList.<init>` ← `:104`, same `Messaging-EventLoop-3-1` thread (U = 768 MiB vs K = 0 counted bytes); ERROR "… terminating connection" with `EOFException` at `ForwardingInfo.java:108`; `PEER_CLOSED` at + 201–202 ms; JMX after the close 3/3/0, `ReceivedBytes` 84; after `RECONNECT_OK` 6/6/0 | 181/181 each, max ≤ 9 ms |
| IVM_r1–r3 | patched + property / 2,147,483,647 | alive 3/3 | — | none | ERROR "… terminating connection" with `java.io.EOFException: B30 diagnostic: declared FORWARD_TO count 2147483647 exceeds the 0 bytes remaining` (3/3); JFR: largest allocation event 1,048,592 B (the memtable slab; nothing at `ForwardingInfo`); mid 3/3/0; post 6/6/0 | 181/181 each, max ≤ 16 ms |
| IHEAP_r1–r3 | patched + property / 2²⁸ | alive 3/3 | — | none | `… declared FORWARD_TO count 268435456 exceeds the 0 bytes remaining` (3/3); same JFR and counters | 181/181 each, max ≤ 11 ms |
| IWF_r1–r3 | patched + property / WF ×3 | alive 3/3 | — | none | 6/6/0, `ReceivedBytes` 201 (the check does not stop a well-formed `FORWARD_TO`) | 181/181 each |

Every phase-C run passed S1 and S2. The six dumps were analysed and deleted (sha256 prefixes `cf3a2066…`, `13532e65…`,
`ecaa339b…` (T-VM); `26b94fa1…`, `8056f31a…`, `5aa79a72…` (T-heap)).

### 3.4 Phases D, E, F, G — budget search, secondary and optional arms

| Run | Heap (MiB) | Kind / n | Endpoint | t_send → JVM gone | Readings |
|---|---|---|---|---|---|
| TVMDEF_r1 | **31,744** (shipped default on `pc82`) | FVM / 2³¹ − 1 | **OOM-VM** | 3.39 s | `# java.lang.OutOfMemoryError: Requested array size exceeds VM limit`, `kill -9`, exit 137; no dump; no GC after t_send; probe 0/31 after t_send (first failure + 476 ms) |
| TVMDEF_r2 | 31,744 | same | **OOM-VM** | 3.41 s | same |
| TVMDEF_r3 | 31,744 | same | **OOM-VM** | 3.45 s | same |
| TVM8G_r1 | 8,192 | same | **OOM-VM** | 1.98 s | same |
| THL_2560 | 2,560 | FHEAP / 2²⁸ | **OOM-heap** | 1.64 s | `Humongous regions: 129->129` through `Pause Young (G1 Humongous Allocation) 2147M->2134M` and 2 × `Pause Full (G1 Humongous Allocation) 2134M->2127M->2124M(2560M)` → `Java heap space`, `kill -9`, exit 137 |
| THL_3072 | 3,072 | same | **OOM-heap** | 1.82 s | same pattern (129 humongous regions live, 2 full GCs → 2,124 MiB) |
| THL_3328 | 3,328 | same | **alive** | — | JFR `long[]` **2,147,483,664 B** at `:103` (+ 0.52 s) and `Object[]` **1,073,741,840 B** at `ArrayList.<init>` ← `:104` (+ 0.83 s), same thread; `PEER_CLOSED` + 0.89 s (`EOFException` at `:108`); mid 3/3/0, post 6/6/0; later GC `Humongous regions: 194->65` (both arrays were live together); probe 181/181, max 105 ms |
| THL_3200 (bisection) | 3,200 | same | **OOM-heap** | 1.77 s | same pattern as 2,560: 129 regions live, 2 full GCs → 2,124 MiB, `Java heap space` |
| THL_3200_r2, _r3 | **3,200** | same | **OOM-heap 3/3** (with THL_3200) | 1.89 / 1.79 s | same |
| THEAPDEF_r1 | **31,744** | FMAX / 2,147,483,645 | **alive** | — | JFR `long[]` **17,179,869,176 B** at `:103` (+ 4.25 s) and `Object[]` **8,589,934,600 B** at `ArrayList.<init>` ← `:104` (+ 6.44 s; §2.4 wrote 8,589,934,596, the JVM rounds to 8 B), same thread; `PEER_CLOSED` + 6.52 s, `RECONNECT_OK` + 8.23 s (A1), 6/6/0; heap used 26.1 GB at the post read; **two JVM-wide stops of 3.37 s and 2.06 s** (`Stopping threads took` 3.37 / 2.03 s: the zero-fill of the 16 GiB array delays the safepoint); probe 173/174 (one 2-s timeout at + 1.23 s, one 1,757-ms reply) |
| SCM_r1 (S-CM) | 2,048 | CMVM | **OOM-VM** | 7.02 s | dump OOM thread `ByteArrayUtil.readWithVIntLength(ByteArrayUtil.java:266)` ← `CustomParamsSerializer.deserialize(CustomParamsSerializer.java:68)` ← `(:34)` ← `Message$Serializer.deserializeParams(Message.java:999)` ← `:1022` ← `:851` ← `InboundMessageHandler.java:126`; dump 1,186,500,794 B (`8bdfbf62…`), deleted; no GC after t_send |
| SSR_r1 (S-SR) | 2,048 | SRVM | **OOM-VM** | 1.16 s | dump OOM thread `ArrayList.<init>(:154)` ← `RangesSerializer.deserialize(RangesSerializer.java:54)` ← `(:35)` ← `Message.java:999` ← `:1022` ← `:851` ← `:126`; dump 111,452,567 B (`8e814b11…`): small because a `CollectForMetadataAllocation` young GC (first class loading on this path, not heap pressure) ran 43 ms before the throw |
| SGS_r1 (S-GS) | 2,048 | GSVM | **OOM-VM** | 7.18 s | dump OOM thread `ArrayList.<init>(:154)` ← `GossipDigestSerializationHelper.deserialize(GossipDigestSyn.java:67)` ← `GossipDigestSynSerializer.deserialize(:96)` ← `(:82)` ← `Message$Serializer.deserialize(Message.java:761)` ← `InboundMessageHandler.processSmallMessage(:166)` ← `processOneContainedMessage(:149)` (the payload path, after `inferMessageSize` and `acquireCapacity`, §2.1.4); dump 1,183,814,791 B (`3e4f83cf…`); no GC after t_send |
| CGW_r1 (C-GW) | 2,048 | GW ×3 | alive | — | WARN `GossipDigestSynVerbHandler.java:58 - ClusterName mismatch from /192.0.2.19:7000 u19-not-this-cluster!=Test Cluster` ×3 on `GossipStage:1`; 6/6/0, `ReceivedBytes` 204; no reply; probe 180/180 |
| SECHO_r1 (S-ECHO) | 2,048 | FVME (verb `ECHO_REQ`) | **OOM-VM** | 7.24 s | dump OOM thread `ForwardingInfo.java:103` (same stack as T-VM): the verb does not matter; dump 1,179,564,139 B (`987165bc…`) |
| ICM_r1 (I-CM, optional) | 2,048, patched + property | CMVM | alive | — | `B30 diagnostic: declared byte[] length 2147483647 exceeds the 0 bytes remaining`, connection terminated, mid 3/3/0, post 6/6/0; no JFR event > 1.1 MiB; probe 181/181 |
| ISR_r1 (I-SR, optional) | same | SRVM | alive | — | `… declared SNAPSHOT_RANGES count 2147483647 …`; same readings |
| IGS_r1 (I-GS, optional) | same | GSVM | alive | — | ERROR `InboundMessageHandler.java:180 … unexpected exception caught while deserializing a message` / `… declared gossip digest count 2147483647 exceeds the 0 bytes remaining`; connection kept open; post 7/6/1, `ErrorBytes` 21 (the payload path counts the message) |
| SCMMAP_r1 (S-CM-map, optional) | 2,048 | CMMAP | **OOM-heap** | 1.27 s | 2 × `Pause Full (G1 Humongous Allocation)` → 59 MiB, `Java heap space`; dump OOM thread `HashMap.resize(HashMap.java:700)` ← `putVal(:625)` ← `put(:608)` ← `CustomParamsSerializer.deserialize(CustomParamsSerializer.java:68)` (the first `put` builds `Node[2³⁰]`); dump 101,656,561 B (`0bf729cd…`) |
| IP0_r1 (I-P0, optional) | 2,048, patched build **without** the property | FVM | **OOM-VM** | 0.63 s | no dump (dumps off); the patched jar is stock without the property |
| OMULTI_r1 (O-multi, optional, exploratory) | **31,744** | 2 connections × FMAX, sent 1 ms apart | **OOM-heap** | 7.94 s | S1 2/2, S2 6/6/0; the two connections were served by `Messaging-EventLoop-3-1` and `-3-2` (parallel parses); `Humongous regions: 1024->1024` (one 16 GiB `long[]` live) through 2 × `Pause Full (G1 Humongous Allocation) 16449M->16447M->16444M(31744M)` → `# java.lang.OutOfMemoryError: Java heap space`, `kill -9`, exit 137; a 4.57-s JVM-wide stop before it; probe 0/33 after t_send |

**T-heap boundary:** largest failing heap **3,200 MiB** (3/3), smallest surviving heap **3,328 MiB** (1/1); the design
predicted H\* ≈ 3,200–3,328 MiB. At 3,200 MiB (200 regions) the live set after the full GCs is 2,124 MiB, i.e. the
129-region `long[]` plus ≈ 60 MiB (4 regions), leaving 67 free regions that do not hold 65 contiguous (f ≥ 3). In every
failing heap above 2,048 MiB the GC log shows the `long[]` held through both full GCs, so the refused request is the
`Object[]` at `ForwardingInfo.java:104` (from the GC log; the OOM frame itself was not recorded there, dumps off as
designed); at 2,048 MiB the dumps show the `long[]` request at `:103`.

### 3.5 Deviations and harness fixes (none changes a reading)

- The client and driver are U18's, extended only as §2.5 G' asks (B30 kinds, params, reconnect, `--conns`) plus A1 and a
  `jmx-mid.txt` read when the client logs `PEER_CLOSED` (for S3/O8); `run.sh` merges U18's `run-o.sh` through `CONNS`.
  The phases were driven by one detached chain (`chain.sh` → `queue.sh` C, D → `ladder.sh` → `queue.sh` F, G); PIDs in
  `/mydata/s4/DRIVER-u19*.pid`; all exited by 03:00 EST.
- In the T-arms at 2,048 MiB JFR was off (as §2.6: a recording dies with the JVM); C-EOF, the ladder survivor and
  THEAPDEF give the JFR reading of the same site.
- The ladder was run as frozen and found its boundary; the optional "dump on for one ladder run" was not used (the GC
  log already shows which array is refused).
- `post.sh`'s `stdout-oom.txt` grep also catches the JVM-argument echo line (`-XX:OnOutOfMemoryError=…`); the classifier
  matches only the `java.lang.OutOfMemoryError: …` banner, as U18's.
- THEAPDEF_r1 and OMULTI_r1 show a side effect the design did not list: zeroing a 16 GiB array on the event loop delays
  safepoints, so the whole JVM stops for 2–4.6 s (`Stopping threads took …`), and the CQL probe saw one timeout in
  THEAPDEF_r1 although the node survived.

### 3.6 Classification by measurement (protection map §2.2)

| Domain | Arm | U (independent) | C (contract) | K (counted by the node) | Class |
|---|---|---|---|---|---|
| D1 `FORWARD_TO` count arrays | T-VM (2,048 / 8,192 / 31,744) | `long[2147483647]` = 16 GiB requested and refused (`Requested array size exceeds VM limit`, OOM frame `:103`) | none | **0 messages, 0 bytes** (`ReceivedBytes` 84 = the 3 pre-W only, R0/C-EOF/I mid reads); 17-B message, 46 B on the connection | **unprotected accumulation (amplification)**, U/K on the wire ≈ 1.0 × 10⁹ |
| D1 | T-heap ≤ 3,200 MiB | `long[2²⁸]` 2 GiB (refused at 2,048, frame `:103`) or `long[]` placed + `Object[]` 1 GiB refused (2,560–3,200) | none | 0 / 17 B | same, U/K ≈ 1.9 × 10⁸ |
| D1 | C-EOF, THL_3328, THEAPDEF | 768 MiB / 3 GiB / 24 GiB allocated (JFR) then `EOFException` | none | 0 / 17 B | same; transient, node survives (THEAPDEF with 2–3 s JVM stalls) |
| D1 × 2 | O-multi 31,744 | 16 GiB `long[]` live + a second 16 GiB request refused | none | 0 / 2 × 17 B | same, with multiplicity (exploratory) |
| D1' `CUSTOM_MAP`, `SNAPSHOT_RANGES` | S-CM, S-SR, S-CM-map | `byte[2³¹−1]`, `Object[2³¹−1]` refused (VM limit); `Node[2³⁰]` refused (heap space) | none | 0 (header path) | same |
| D1' gossip digest count | S-GS | `Object[2³¹−1]` refused, after D2/D3 | none | wire size 21 B (charged by the reserves) | same; the reserves run and charge 21 B |
| D1, D1' under I | I-VM, I-heap, I-CM, I-SR, I-GS | no allocation > 1.1 MiB (JFR) | (patched: count ≤ bytes remaining) | — | refused before allocation |

### 3.7 Verification table

| | VM-limit flavour (T-VM) | Heap-space flavour (T-heap) |
|---|---|---|
| V1 repetition | **3/3** OOM-VM at 2,048 MiB; **3/3** at the shipped 31,744 MiB; 1/1 at 8,192 MiB | **3/3** OOM-heap at 2,048 MiB; **3/3** at 3,200 MiB; 1/1 at 2,560 and 3,072 MiB |
| V2 matched control | C-WF alive 3/3 (same peer, verb, parameter type, well-formed); C-EOF alive 3/3 (same 17-byte header-only message, n one vint byte shorter) | same |
| V3 measurement | U from the OOM-thread frame (`:103`) and the requested size; no array of the claimed size in the dumps; JFR U in R0 and C-EOF (768 MiB), THL_3328 (3 GiB), THEAPDEF (24 GiB) vs K = 0 counted messages/bytes (JMX per peer) and 17 B on the wire | U from the dumps (`:103`, 2 GiB), the GC log (129 humongous regions held, then refused) and JFR at the survivors vs K = 0 |
| V4 intervention | **met**: I-VM alive 3/3, no allocation, post-W processed after the reconnect (6/6/0), probe 100 %; I-WF 3/3 keeps well-formed `FORWARD_TO`; I-P0 OOM-VM 1/1 (the property is the only difference) | **met**: I-heap alive 3/3, same readings |
| V5 initiating failure | HotSpot banner + `kill -9` + exit 137 (7/7); OOM thread `ForwardingInfo.java:103` in `extractHeader` (3/3 dumps); no GC between t_send and death | banner + `kill -9` (8/8 at ≤ 3,200 MiB); `Pause Full (G1 Humongous Allocation)` ×2 before it; OOM thread `:103` (3/3 dumps at 2,048) |
| V6 default constraints | all at shipped defaults; yaml diff = 2 bring-up keys; `internode_max_message_size` and the reserves at their defaults (and not reached: they run after `extractHeader`) | same |
| V7 acceptable budget | 2,048 MiB (ideal) up to the **shipped 31,744 MiB** and 8,192 MiB; endpoint counted under the **2026-12-06 ruling** (single refused allocation, VM-limit flavour, labelled) | **2,048 MiB (the ideal budget, 3/3) up to 3,200 MiB**: meets the standing rule on its own (one oversized request refused as `Java heap space`, labelled per the ruling) |

## 4. Conclusion (stage 2)

**Verdict: true positive.**

| Condition | Protocol status (detail) |
|---|---|
| **T-heap** — one 27-byte `READ_RSP` frame from a forged, unauthenticated internode peer whose `FORWARD_TO` header parameter declares n = 2²⁸ | **`verified-OOM · deployment`** (OOM endpoint `Java heap space` for one oversized request, labelled per the 2026-12-06 ruling and met by the standing V7 rule at the ideal 2,048 MiB budget); 3/3 at 2,048 MiB, 3/3 at 3,200 MiB, 1/1 at 2,560 and 3,072 MiB; survives from 3,328 MiB |
| **T-VM** — the same frame declaring n = 2³¹ − 1 | **`verified-OOM · deployment`** under the 2026-12-06 ruling (flavour `Requested array size exceeds VM limit`, labelled); 3/3 at 2,048 MiB, **3/3 at the shipped default heap 31,744 MiB**, 1/1 at 8,192 MiB |
| Secondary sites (1/1 each, not V1) | `CUSTOM_MAP` value length (`ByteArrayUtil.java:266`), `SNAPSHOT_RANGES` count (`RangesSerializer.java:54`), `ECHO_REQ` carrier (`ForwardingInfo.java:103`) and the gossip SYN digest count (`GossipDigestSyn.java:67`, payload path): OOM-VM at 2,048 MiB; `CUSTOM_MAP` entry count: OOM-heap (`HashMap.resize` ← `CustomParamsSerializer.java:68`); each removed by I (1/1) |
| O-multi (exploratory, not counted) | 2 frames declaring 2,147,483,645 on 2 connections → `Java heap space` and `kill -9` at the shipped 31,744 MiB heap (1/1) |

**Protocol status:** `verified-OOM · deployment`, both flavours. V1 T-heap 3/3 (2,048) + 3/3 (3,200), T-VM 3/3 (2,048) +
3/3 (31,744) + 1/1 (8,192); V2 C-WF 3/3, C-EOF 3/3 alive; V3 JFR / dumps / GC log vs per-peer counters that never see the
message; V4 I-VM 3/3, I-heap 3/3, I-WF 3/3 with throughput, I-P0 reproduces; V5 banner, `kill -9`, OOM-thread stack in
`extractHeader`; V6 shipped defaults; V7 2,048 MiB (heap space, standing rule) and 2,048 → 31,744 MiB (VM limit, ruling).
Outcome rows: O1 for both T arms; no O2–O8 (O8: the connection was closed and the counters did not change, as §2.1.6
said).

**V1–V7 one by one.**
- **V1 (repetition):** T-heap OOM-heap 3/3 at 2,048 MiB and 3/3 at 3,200 MiB; T-VM OOM-VM 3/3 at 2,048, 3/3 at 31,744,
  1/1 at 8,192. 0 invalid, 0 other, 0 reruns in 44 runs.
- **V2 (matched controls):** C-WF (a valid one-target `FORWARD_TO` on the same verb) alive 3/3, 6/6/0; C-EOF (the same
  17-byte message with n = 2²⁶, one vint byte shorter) alive 3/3: 768 MiB allocated and released, connection closed,
  6/6/0 after the reconnect, probe 100 %. The size of n relative to the heap is the only cause left.
- **V3 (U independent of K):** U was read from the OOM-thread frames and requested sizes (dumps), the GC log (129
  humongous regions held) and JFR (536,870,928 + 268,435,472 B; 2,147,483,664 + 1,073,741,840 B; 17,179,869,176 +
  8,589,934,600 B). K: the node's per-peer counters stayed at the 3 pre-W messages / 84 B after the failing message (R0,
  C-EOF, I and ladder mid reads); no internode memory control ran before the allocation.
- **V4 (intervention):** refusing a declared count above the bytes left in the in-memory buffer removed both endpoints
  3/3 (I-VM, I-heap) with the connection closed cleanly, the post-W processed after the reconnect and the probe at 100 %;
  I-WF 3/3 shows well-formed `FORWARD_TO` unaffected; I-P0 (same jar, property off) OOM-VM 1/1. The secondary sites were
  removed too (I-CM, I-SR, I-GS 1/1).
- **V5 (initiating failure):** every T run shows the HotSpot banner of its flavour, `Executing /bin/sh -c "kill -9 <pid>"`
  and exit 137; the dump's OOM thread is `Messaging-EventLoop` in `ForwardingInfo$1.deserialize(:103)` ←
  `Message$Serializer.deserializeParams(:999)` ← `extractParams(:1022)` ← `extractHeader(:851)` ←
  `InboundMessageHandler.processOneContainedMessage(:126)` (6/6 dumps); the VM-limit flavour has no GC between send and
  death; the heap flavour has 2 humongous-allocation full GCs before it. No `JVMStabilityInspector` line precedes the kill.
- **V6 (defaults):** shipped `conf/` except the two bring-up keys; internode limits, reserves, authenticator and
  encryption at their defaults; no capacity constraint changed in any test arm.
- **V7 (budget):** the heap-space flavour fails at the ideal 2,048 MiB heap (3/3) and up to 3,200 MiB, which meets the
  standing V7 rule by itself; the VM-limit flavour fails at every heap tried up to the shipped 31,744 MiB (3/3), counted
  under the 2026-12-06 ruling. At the shipped heap one message of the heap-space shape survives (THEAPDEF) and two
  overlapping ones do not (O-multi, exploratory).

**Reason.** At shipped Cassandra 5.0.9 defaults (only `listen_address`/`seeds` set for bring-up), a process with TCP reach
to `10.10.1.2:7000` sent a 19-byte `Initiate` claiming to be `192.0.2.19:7000`, was accepted without any credential and
had 3 well-formed `READ_RSP` messages processed (S1, S2), then sent one 27-byte CRC frame: a `READ_RSP` header with one
`FORWARD_TO` parameter whose value is a 5-byte vint count and nothing after it. The messaging event loop parsed the header
in `extractHeader` before `inferMessageSize` and the receive reserves, and `ForwardingInfo`'s deserializer allocated
`new long[n]` (`ForwardingInfo.java:103`) and then `new ArrayList<>(n)` (`:104`) before reading any entry. With n = 2²⁸ a
2 GiB heap could not place the 2 GiB `long[]` (`Java heap space` after 2 full GCs, 1.3 s), and heaps up to 3,200 MiB placed
it but not the 1 GiB `Object[]` next to it; with n = 2³¹ − 1 the JVM refused the array outright at every heap,
including the 31 GiB the node resolves by default (3.4 s). In both cases the shipped `-XX:OnOutOfMemoryError="kill -9 %p"`
killed the node (exit 137) and every CQL probe failed from then on, in all 15 T-arm runs that reached the endpoint (7 VM-limit, 8 heap-space). The node's per-peer counters never
saw the message. A valid `FORWARD_TO` and the same message with a 2²⁶ count (768 MiB allocated, then `EOFException` and a
closed connection) left the node serving (3/3 each). Refusing a count larger than the bytes left in the frame removed
both endpoints (3/3 each) without affecting well-formed messages. The same pre-reserve path fails through two other
header parameters (`CUSTOM_MAP`, `SNAPSHOT_RANGES`) and with any verb (`ECHO_REQ`), and the gossip SYN digest count fails
the same way on the payload path, where the reserves charge the 21-byte message (1/1 each).

**Limits of attribution.** Each endpoint is a single refused allocation, not memory accumulated over time: the
heap-space flavour meets the standing rule at 2,048 MiB, and the VM-limit flavour counts as an OOM endpoint only under the
owner's 2026-12-06 ruling (made for Hadoop; applied to Cassandra by the coordinator). One node, x86_64; the forged peer
ran on the victim host and reached it through its LAN address (a real attacker needs TCP reach to port 7000 only); `from`
was a TEST-NET address. The heap-space boundary (3,200 / 3,328 MiB) depends on the idle baseline (87 MiB) and G1 region
contiguity; a loaded node has a higher boundary for the same n, and n can be raised to 2,147,483,645 (24 GiB) by the same
5-byte field. The 3,200 vs 3,328 bracket has one survivor run (as designed). Above 2,048 MiB the refused array (`:104`)
is read from the GC log, not a dump. Secondary arms and O-multi are single runs.

**Owner notes.**
1. **Ruling (owner note, as instructed):** the coordinator applies the 2026-12-06 ruling (a single allocation the JVM
   refuses counts as an OOM endpoint, both flavours, labelled) to Cassandra. **B19 had treated the VM-limit flavour as
   diagnostic only**; B30's verdict does not depend on it (the heap-space flavour meets V7 at 2,048 MiB by the standing
   rule), but the shipped-heap reading (T-VM-def 3/3 at 31,744 MiB) does.
2. Label: U, amplification (chosen; no control claims a header parameter's element count, and `inferMessageSize` would
   read only the parameter's 5-byte length even if it ran first) vs B, ordering gap (if `internode_max_message_size`,
   CASSANDRA-3017's "malicious adversaries" limit, is read as meant to cover header deserialization).
3. Stage 3-b level as designed: **network peer (no credentials)**, alone, one 46-byte connection, nothing logged before
   the OOM banner except the INFO connection line naming the forged `from`; the message is never counted by the internode
   metrics.
4. Run as frozen: the gossip SYN arm stays a secondary arm of B30 (1/1, payload path after the reserves); OC-93's `Batch`
   `ArrayList(count)` path was not tested; the ACK/ACK2 maps were not tested (§2.9 calls 3–5 remain open).
5. Side observation: a survivable declaration still stalls the whole node — zeroing a 16 GiB array on the event loop
   delayed safepoints for 2–4.6 s at the shipped heap (THEAPDEF, O-multi). A possible follow-up on service impact, not
   counted here.

## How an attacker reaches storage_port 7000 (owner 2026-12-08)

*Added 2026-12-08 at the owner's request.* The owner ruled that TCP reach to the storage port is the **network position of
the level `network peer (no credentials)`, not a condition**, and asked how a malicious client gets that position. Line
numbers below are in the stage-2 source copy `systems/cassandra/source` (Cassandra 5.0.9, `build.xml:36`) and were checked
there on 2026-12-08. Items marked *(not checked here)* are general deployment knowledge, not verified in this repository.

**What the shipped configuration leaves open.**

- **No internode authentication.** `internode_authenticator` is commented out in the shipped yaml, which names
  `AllowAllInternodeAuthenticator` (`conf/cassandra.yaml:1005-1008`). The code default is the same class
  (`config/DatabaseDescriptor.java:179`), and it returns `true` for every peer (`auth/AllowAllInternodeAuthenticator.java:30-33`).
- **No internode encryption.** `server_encryption_options.internode_encryption: none` (`conf/cassandra.yaml:1648`) and
  `require_client_auth: false` (`:1671`). The yaml itself calls this default "an insecure configuration" (`:1631`).
- **Only a comment guards the port.** The yaml says of `storage_port: 7000` (`:960`): "you should not expose this port to the
  internet. Firewall it if needed" (`:959`). The shipped security page warns that "an out-of-the-box Cassandra installation
  presents a large attack surface" and that "Malicious users able to access internode communication and JMX ports" can craft
  internode messages (`doc/modules/cassandra/pages/managing/operating/security.adoc:10-20`).
- **The port must be routable in any real cluster.** `listen_address` ships as `localhost` (`conf/cassandra.yaml:981`), but the
  yaml says "You _must_ change this if you want multiple nodes to be able to communicate!" (`:969`). Every multi-node
  cluster therefore binds 7000 to an address that its peers, and anything else that can route to that address, can reach.

**Realistic ways a malicious client gets TCP reach to 7000.**

1. **Flat network or VPC.** Application hosts and the nodes share one subnet, LAN or VPC with no port filtering between
   them; 7000 is then as reachable as the native port 9042. How common this is was not surveyed (deployment-dependent).
2. **Kubernetes with no NetworkPolicy.** Without a NetworkPolicy, any pod in the cluster can open TCP to any other pod, so any
   tenant or application pod reaches the Cassandra pod's 7000 *(Kubernetes default behaviour; not checked here)*.
3. **A compromised or shared application host in the same network.** Whoever controls one application server, or shares a
   multi-tenant host with it, inherits its network position *(not checked here)*.
4. **Hosts that legitimately speak the internode protocol.** `sstableloader` streams to every node's storage port
   (`--storage-port`, "port used for internode communication (default 7000)",
   `doc/modules/cassandra/pages/managing/tools/sstable/sstableloader.adoc:40-41`;
   `doc/modules/cassandra/pages/managing/operating/bulk_loading.adoc:115-116`, sample output to `…:7000` at `:234-241`).
   Bulk-loading and ETL hosts are therefore routinely given 7000, and a user with a shell on such a host has the position.
5. **Cloud security groups that open the cluster's ports to the app tier.** A rule that admits a port range, or all
   traffic from the application security group, includes 7000 alongside 9042 *(not checked here)*. With
   `Ec2MultiRegionSnitch` the yaml tells the operator to "open the storage_port or ssl_storage_port on the public IP
   firewall" (`conf/cassandra.yaml:1535-1540`).

**What blocks it** (none is on by default):

- **Firewall or security-group rules** that admit only the member nodes' addresses to 7000 (and to 7001 where
  `legacy_ssl_storage_port_enabled` is on). The connection never opens.
- **Internode mTLS:** `internode_encryption: all` with `require_client_auth: true` and a truststore holding only the
  cluster's certificates. The server SSL context then requires a client certificate
  (`security/AbstractSslContextFactory.java:187-188`). Encryption with `require_client_auth: false` does not block (any TLS
  client completes the handshake), and `dc`/`rack` encryption is not a reliable block because it trusts the claimed `from`
  (stage-3b B30 and B31, mitigation tables).
- **A non-default internode authenticator:** `MutualTlsInternodeAuthenticator` (ships, opt-in; it requires the mTLS
  settings above, `auth/MutualTlsInternodeAuthenticator.java:216-222`) or a site-written `IInternodeAuthenticator` with an
  address allow-list. The authenticator is asked with the real socket address before the handshake is decoded
  (`net/InboundConnectionInitiator.java:230-262`), so a forged `from` does not help.
- **Not a block:** native-protocol `PasswordAuthenticator` and the authorizers; the internode path never consults them.

**This case (B30).** One connection is enough: a 19-byte handshake, then one 27-byte frame whose header declares the count.
A single short connection from any of the positions above kills the node, and it repeats on every node whose 7000 the
attacker reaches. Stage 2 ran the forged peer on the victim host against its LAN address (`10.10.1.2:7000`, not loopback);
a run from a separate non-member host was not made, but nothing in the admission path looks at the source host (above).
