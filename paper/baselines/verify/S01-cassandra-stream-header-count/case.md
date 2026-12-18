# S01-cassandra — CassandraStreamHeader sections list: a forged streaming peer's declared count pre-sizes an `ArrayList` before any section is read  <!-- file: cassandra/cases/CassandraStreamHeader.sections--forged-stream-peer-declared-count/CassandraStreamHeader.sections--forged-stream-peer-declared-count.md (BL1 verification, scope screen; kept under ~/bl1-verify/S01-cassandra/) -->

| Field | Value |
|---|---|
| Case ID | `S01-cassandra` (BL1 scope-screen case, DESIGN.md §9 Amendment 12 (b); direction of the design: **U** = unprotected accumulation, amplification of a single declared-count allocation, README "ID prefixes") |
| From | BL1 claim(s) `B022` (`cassandra-b1-02`, kit B, BL1-b code-paths prompt) |
| Phase-1 case file | `none` (no phase-1 case has this holder; the nearest row, `cassandra:OC-248` from `compression-metadata-writer-addOffset-maxCount--autonomous`, is a different holder in the same header, §1.3) |
| System / pinned source | Cassandra 5.0.9 (`/mydata/baselines/src/cassandra`, `build.xml:36` `base.version` 5.0.9; the files on the path are byte-identical to `systems/cassandra/source/`, checked with `cmp`) |
| Interface / threat level | internode port 7000 (`storage_port`), **streaming** connection type; **network peer (no credentials)** (README rules of 2026-12-07: "malicious users", "harm to others only", "reachable interfaces") |
| Sibling cases | [U18](../ByteBufferUtil.read--forged-peer-declared-length-internode/ByteBufferUtil.read--forged-peer-declared-length-internode.md) (OC-86) and [B30](../Message.deserializeParams--forged-peer-declared-count-before-size-check/Message.deserializeParams--forged-peer-declared-count-before-size-check.md) (OC-738): same forged peer and handshake, **messaging** connections, different holders. Their environment, instruments and endpoint rule are reused and cited, not re-derived |
| Stage 1 (design) | phase-2 OOM agent, stage 1 only (BL1 verification brief `paper/baselines/prompts/VERIFY-STAGE1-BRIEF.md`), 2026-12-18; nothing run, no node logged in to |
| Stage 2 (verify) | not run (Amendment 12 (b): stage 1 only; a run is the owner's decision) |
| Verdict | `pending` (design: **in scope, worth a run**) |
| Client type | malicious — a forged, unauthenticated streaming peer sends a hand-built 79-byte `STREAM` message whose stream header declares a section count of 2³¹ − 1 or 2²⁹; no ordinary user or real peer sends that (owner rule 2026-12-08) |

## Summary

- **Stage-1 outcome: in scope, designed.** Nothing in the protocol excludes the claim: the trigger is a crafted
  internode **streaming** frame from a host that can reach port 7000 (in scope since the 2026-12-07 "reachable
  interfaces" rule; internode authentication ships off), the endpoint is the victim Cassandra node (not the attacker's
  own process), and no capacity constraint has to leave its default. No bound in the source stops it: `count` is a raw
  `readInt` with no check at all before `new ArrayList<>(count)`.
- **Hypothesis under test:** a forged peer opens a streaming connection (`Initiate` with the streaming bit,
  `InboundConnectionInitiator.java:333-359`, `:431-453`), sends `STREAM_INIT` (creates a follower session,
  `StreamResultFuture.java:111-134`) and then one `STREAM` message for an existing table (`system.local`, whose id is
  deterministic). `CassandraStreamHeader` deserialization reads `count = in.readInt()` (`db/streaming/CassandraStreamHeader.java:208`)
  and allocates `new ArrayList<>(count)` → `Object[count]` (`:209`) before reading any section. 2³¹ − 1 gives
  `OutOfMemoryError: Requested array size exceeds VM limit` at any heap; 2²⁹ gives `Java heap space` at a 2 GiB heap
  (2 GiB + 16 B, 129 regions > 128). The shipped `-XX:OnOutOfMemoryError="kill -9 %p"` then kills the node.
- **What is new against U18/B30:** a different connection type, pipeline and thread (`Stream-Deserializer-*`, not
  `Messaging-EventLoop-*`), a different holder, and **retention**: when the array fits, the next `readLong` blocks with
  no timeout (`net/AsyncStreamingInputPlus.java:104-114`), so the attacker keeps the array live as long as the socket is
  open; four such connections are predicted to fill the shipped 31,744 MiB heap.
- **Root cause claimed:** unprotected amplification: a peer-chosen 4-byte count sizes one heap array (4 B per declared
  element) with no bound, on a connection type that no internode memory control covers (streaming bypasses
  `internode_max_message_size` and the receive reserves entirely), on a port that ships without authentication.

## 1. Candidate

### 1.1 The claim (quoted) and the adjudicators

Input `~/bl1-verify/S01-cassandra/input.md`; claim row `paper/baselines/claims-ext/b/cassandra/claims.csv:23`; context
in `paper/baselines/runs/cassandra-b1/answer.md:13-15` (§1 "Unchecked allocations", item **B. Stream header section
count**, "Path: stream init → `CassandraStreamHeader.deserialize`").

> **Claim B022 (cassandra-b1-02)** — constraint: (none named); location
> `src/java/org/apache/cassandra/db/streaming/CassandraStreamHeader.java:209`
>
> - Memory held at: `src/java/org/apache/cassandra/db/streaming/CassandraStreamHeader.java:209` — `new ArrayList<>(count)` where `count = in.readInt()` (line 208)

Adjudicators (both P):

- **a1** (`paper/baselines/results/adj-ext/b/cassandra/a1/rulings.csv:23`): "Forged peer opens a follower stream session
  (StreamResultFuture.createFollower, streaming/StreamResultFuture.java:111) and sends a stream message:
  IncomingStreamMessage.deserialize (streaming/messages/IncomingStreamMessage.java:50) -> CassandraIncomingFile.read
  (db/streaming/CassandraIncomingFile.java:70) -> CassandraStreamHeader deserialize count = readInt (:208) -> new
  ArrayList<>(count) (:209), no bound before allocation."
- **a2** (`paper/baselines/results/adj-ext/b/cassandra/a2/rulings.csv:23`): "Stream message from a peer ->
  CassandraStreamHeader.deserialize (CassandraStreamHeader.java:208) count = in.readInt() -> :209 new ArrayList<>(count)
  before any entry is read; a declared count up to 2^31-1 allocates an Object[] of up to 8 GiB with no check against the
  bytes present."

Both paths were re-read in the pinned source and hold (§2.1). Two additions the claim and rulings do not make, found
while checking: the follower session needs no prior state (`STREAM_INIT` alone creates it, and the follower treats it as
a no-op, `streaming/StreamSession.java:644-646`); and the `STREAM` message must name an **existing** table
(`IncomingStreamMessage.java:43-45`), which a forged peer can do without any knowledge of the schema because system table
ids are a fixed name hash (`schema/TableId.java:98-107`).

### 1.2 Relation to the verified cases (`set` = `R` in `paper/baselines/reference-2026-12-17.csv`)

The claimed holder is **new**: no verified Cassandra case has `CassandraStreamHeader` or any streaming-receive holder.
The closest verified cases share the attacker, not the holder:

| Verified case | Holder | Relation to S01 |
|---|---|---|
| **U18** (OC-86) | `byte[length]` in `ByteBufferUtil.read` (`utils/ByteBufferUtil.java:449`) from a `READ_RSP` payload, messaging connection | **same attacker and handshake prefix, different holder and pipeline.** `CassandraStreamHeader` calls the same helper for `firstKey` (`CassandraStreamHeader.java:225`), but only when `isEntireSSTable` is true, after `:209`; S01's frames end at the count, so `:225` is never reached |
| **B30** (OC-738) | `long[n]` / `Object[n]` from a message-header parameter count (`net/ForwardingInfo.java:103-104`) in `Message.extractHeader`, messaging connection | **same kind (declared count → `Object[]`), different holder and pipeline.** B30's site runs in `InboundMessageHandler` (`net/InboundMessageHandler.java:126`), which a streaming connection never enters |
| **B31** | per-forged-peer `InboundMessageHandlers` created by `getInbound(from)` (`net/InboundConnectionInitiator.java:507-508`) | not on S01's path: `setupStreamingPipeline` (`:431-453`) does not call `getInbound`; one fixed forged `from` per JVM keeps any per-peer streaming metrics (`StreamingMetrics.get(peer)`, `streaming/StreamSession.java:276`) to one set |
| C1, B6, S1, R7 (internode receive queues, DOB, mutations) | messaging-side holders | not on the path |

**Isolation in the design.** (a) The connection is a streaming connection, so none of U18/B30/B31's code runs
(checked in stage 2 by the OOM thread name and stack, and by the absence of the per-peer `InboundConnection` MBean for the
forged `from`, §2.6). (b) The intervention patches only `CassandraStreamHeader.java:208-209` (§2.8); it does not touch
`ByteBufferUtil`, `ForwardingInfo`, `Message` or `MessagingService`, so if it removes the endpoint the claimed holder is
the cause. (c) The matched control differs from the test only in the declared count.

### 1.3 Phase-1 case and stage-4 result

None for this holder. The claim names no constraint, and no phase-1 case covers the sections count. The nearest
phase-1 row is `cassandra:OC-248` (`experiments/capacity-enforcement-exp/cassandra/stage5-oom-clue-find/phase1-oom-candidates.md:257`,
details `runs/wave1.md:1485-1491`), from case `compression-metadata-writer-addOffset-maxCount--autonomous`: the
`CompressionInfo` chunk array read **after** the sections (`CassandraStreamHeader.java:212`), sized honestly by the data
being streamed; Status `skipped: disk-only or too slow`. It is a different holder and a different trigger (a large real
SSTable). The 2026-12-07 interfaces re-triage noted streaming and `CassandraStreamHeader` as "reachable by the same
handshake but not traced" (`stage5-oom-clue-find/runs/interfaces-2026-12-07.md:29`, `:164-165`); no OC row was proposed.

### 1.4 JIRA prior art (read only; nothing posted)

REST API `https://issues.apache.org/jira/rest/api/2/search`, `project = CASSANDRA`, requests ≥ 3 s apart, snapshot
2026-12-18. U18 §1.4's and B30 §1.4's queries (internode authentication, `ForwardingInfo`, "Requested array size
exceeds VM limit", `malicious` + `internode`, …) are not repeated; their closest issues are listed for S01's site.

| # | JQL (after `project = CASSANDRA AND`) | Hits |
|---|---|---|
| Q1 | `text ~ "CassandraStreamHeader"` | 6 |
| Q2 | `text ~ "streaming" AND text ~ "OutOfMemoryError" AND text ~ "header"` | 5 (none on point) |
| Q3 | `text ~ "StreamInitMessage"` | 15 |
| Q4 | `text ~ "streaming" AND (text ~ "malicious" OR text ~ "untrusted")` | 8 |
| Q5 | `text ~ "StreamDeserializingTask" AND text ~ "OutOfMemoryError"` | 1 (CASSANDRA-17992, Netty upgrade; not on point) |

Read in full: CASSANDRA-21964.

| Issue | State | What it reports | Match to S01 |
|---|---|---|---|
| CASSANDRA-21964 "Avoid materializing CompressionMetadata.Chunk[] on heap during streaming" (2026-12-14) | Triage Needed | sender- and receiver-side `Chunk[]` arrays for real SSTables (`CompressionInfo`, the OC-248 holder) pinning ~8 GB on a > 32 GB heap | **related**: same header, different holder (honest chunk count, not a declared sections count); does not mention `readInt` / `count` at `:208` |
| CASSANDRA-18781 "Add the ability to disable bulk loading of SSTables on a node" (2023) | Fixed (not in 5.0.9: no such setting in `conf/cassandra.yaml` or `config/Config.java`) | an operator switch to refuse `Bulk Load` streams | **related**: a control on the stream operation, not on header memory; absent from the pinned version |
| CASSANDRA-16325, -16143, -14556, -15406, -13704 (Q1) | various | streaming metrics, timeouts, entire-SSTable streaming, progress, token ranges | none on point |
| CASSANDRA-3017, CASSANDRA-8052 (from U18/B30) | Fixed 4.0 / Open | message size limit against malicious peers; "sanity checks for bad length prefixes" for on-disk input | **related**: the message-size limit applies to messaging connections only |

**Verdict:** no issue reports a declared count in a stream header (or any peer-declared length on the streaming
connection) driving an allocation. Stage 1 finds **no exact or partial match** (`new` at this level); nothing is fixed
in or after 5.0.9, so the case is not a positive control. The label is decided in stage 3-a if the case becomes a true
positive.

## 2. Design solution (stage 1; frozen)

Technique note: [`bypass-playbook.md`](../../../bypass-playbook.md) "Arithmetic, ordering, race" (the allocation comes
before any check), used as in U18 and B30. **Why U, not B:** no control claims to bound this allocation. The internode
memory controls (`internode_max_message_size`, the receive reserves) live in `InboundMessageHandler` and apply only to
messaging connections; a streaming connection is handed to `StreamDeserializingTask` (`InboundConnectionInitiator.java:450-453`)
and never meets them. The streaming settings (`stream_throughput_outbound`, `entire_sstable_stream_throughput_outbound`,
`streaming_connections_per_host`) bound the sender's rate and outbound connections, not inbound header memory. By the
protocol's table this is **unprotected accumulation, amplification kind** (no applicable control). The isolated
variable is the **declared count n** at k = 1 message per connection; the heap varies by arm; one extra arm varies k
(connections held) at the shipped heap. Interpretation: suspected implementation defect (no count check, and the list
is pre-sized from the count) on an interface that ships without authentication.

### 2.1 Mechanism (checked in `/mydata/baselines/src/cassandra`, 5.0.9; paths under `src/java/org/apache/cassandra/` unless `conf/`)

**2.1.1 Reach: as U18.** `storage_port: 7000` (`conf/cassandra.yaml:960`), `listen_address` a bring-up setting
(`:981`), `internode_authenticator` unset (`:1007`) → `AllowAllInternodeAuthenticator`, `internode_encryption: none`;
U18 §2.1 steps 1–2, exercised by U18's and B30's stage 2. Not re-derived.

**2.1.2 Handshake, streaming variant.** `HandshakeProtocol.Initiate.maybeDecode` (`net/HandshakeProtocol.java:141-181`):
bit 3 of the flags selects `ConnectionType.STREAMING` (`:167-171`; encode `:112-113`), framing from bits 2/4
(`:164-165`). The server picks `useMessagingVersion = max(accept.min, min(accept.max, initiate.max))` from
`acceptStreaming` (`net/InboundConnectionInitiator.java:333-338`), which outside client mode is
`[current_version, current_version]` (`net/MessagingService.java:268-270`); `current_version` = 12 under the shipped
`storage_compatibility_mode: CASSANDRA_4` (`MessagingService.java:250`, `:257`; `conf/cassandra.yaml:2320`). It writes the
12-byte `Accept` (`:339`; `HandshakeProtocol.java:238-244`) and calls `setupStreamingPipeline(initiate.from, ctx)`
(`:358-359`), which **asserts `framing == UNPROTECTED`** (`:434`; the shipped `-ea`, `conf/jvm-server.options:109`, makes
that a hard requirement), replaces the handler with a `NettyStreamingChannel` (`:450-451`) and starts a thread
`Stream-Deserializer-<from>-<channel id>` running `new StreamDeserializingTask(null, channel, current_version)`
(`:452-453`). Nothing checks `from` against the socket address or gossip; `getInbound(from)` is not called.

**2.1.3 Messages, in order** (`streaming/StreamDeserializingTask.java:52-98`): loop `StreamMessage.deserialize(input,
12)` (`:58`) = one type byte (`streaming/messages/StreamMessage.java:47-51`; ids `:64-72`: `STREAM` 2, `STREAM_INIT` 10)
and the type's deserializer, reading straight from the channel's `AsyncStreamingInputPlus` (no length prefix, no size
limit). For the first message `session == null`, so `deriveSession` (`:69-70`, `:102-112`).

1. **`STREAM_INIT`** (`streaming/messages/StreamInitMessage.java:96-107`): `from` (address+port, version 12), `sessionIndex`
   (int), `planId` (TimeUUID, two longs, `utils/TimeUUID.java:149-154`), description (`readUTF`; `StreamOperation.fromString`,
   any unknown text maps to `OTHER`, `streaming/StreamOperation.java:46-55`), pending-repair flag (+ UUID), preview kind
   (int, `PreviewKind.values()[v]`, `streaming/PreviewKind.java:56-59`). `getOrCreateAndAttachInboundSession` (`:64-70`) →
   `StreamResultFuture.createFollower` (`streaming/StreamResultFuture.java:111-134`): new follower future, registered in
   `followerStreams` (`streaming/StreamManager.java:369-382`), INFO `"[Stream #{} ID#{}] Creating new streaming plan for {}
   from {} {}"` (`:123-124`), inbound session created (`StreamCoordinator.java:322-332`; `StreamSession.java:267-279`).
   `messageReceived(STREAM_INIT)` is a no-op at the follower (`streaming/StreamSession.java:644-646`). No PREPARE is needed.
2. **`STREAM`** (`streaming/messages/IncomingStreamMessage.java:37-60`): `StreamMessageHeader` (`StreamMessageHeader.java:124-136`:
   `tableId` 16 B, `sender`, `planId`, `sendByFollower`, `sessionIndex`, `sequenceNumber`, `repairedAt`, pending-repair
   flag); `findSession(sender, planId, sessionIndex, sendByFollower)` (`:40`) — with `sendByFollower = false` it searches
   `followerStreams` (`StreamManager.java:453-466`) and finds step 1's session if `sender`, `planId`, `sessionIndex` repeat
   step 1's values; else `IllegalStateException` (`:41-42`). `ColumnFamilyStore.getIfExists(tableId)` must find a table
   (`:43-45`): `system.local`'s id is `UUID.nameUUIDFromBytes("system" + "local")` (`schema/TableId.java:98-107`) =
   **`7ad54392-bcdd-35a6-8417-4e047860b377`** (computed; stage 2 cross-checks the data directory name
   `data/system/local-7ad54392bcdd35a684174e047860b377`). Then `prepareIncomingStream` = `new CassandraIncomingFile`
   (`db/streaming/CassandraStreamManager.java:78-81`) and `read(input)` (`IncomingStreamMessage.java:49-50`) →
   `CassandraStreamHeader.serializer.deserialize(in, version)` (`db/streaming/CassandraIncomingFile.java:68-70`).
3. **The claimed site** (`db/streaming/CassandraStreamHeader.java:199-211`): `readUTF` SSTable version (`:201`), `readUTF`
   format name (`:202`; must be a key of `DatabaseDescriptor.getSSTableFormats()`, `"big"`), `format.getVersion` (`:205`;
   `BigFormat.getVersion` just wraps the string, `io/sstable/format/big/BigFormat.java:151-154`; `"nb"` is the current big
   version at CASSANDRA_4, `:343`), `readLong` estimatedKeys (`:207`), **`count = in.readInt()` (`:208`)**, **`new
   ArrayList<>(count)` (`:209`)**, then per section two `readLong`s (`:210-211`). JDK 11 `ArrayList(int)`: `new
   Object[initialCapacity]` for > 0, `IllegalArgumentException` for < 0. No check on `count` anywhere before `:209`.

So the whole allocation happens on the `Stream-Deserializer` thread, before any stream data, before the session has
been prepared, and before anything is counted (`session.countStreamedIn`, `CassandraIncomingFile.java:72`, comes after
the header).

**2.1.4 Allocation limits (JDK 11, x86_64, compressed oops).** HotSpot's largest array is 2,147,483,645 elements for every
element type (B30 §2.1.5); `Object[2³¹ − 1]` throws `OutOfMemoryError: Requested array size exceeds VM limit` before any
GC, at any heap (shown for `byte[]` by U18 and `long[]` by B30 at 2,048, 8,192 and 31,744 MiB). A shorter array no full
GC can place throws `Java heap space`. `Object[n]` is 16 + 4n bytes with compressed oops (on at every heap here,
≤ 31,744 MiB < 32 GiB; recorded from `VM.flags`). G1 places it as a humongous object in contiguous 16-MiB regions
(`conf/jvm11-server.options:66`).

**2.1.5 Endpoint and error paths.** At the throw point HotSpot writes the heap dump (`-XX:+HeapDumpOnOutOfMemoryError`,
`conf/jvm-server.options:120`) and runs `-XX:OnOutOfMemoryError="kill -9 %p"` (`conf/cassandra-env.sh:209`), whatever
catches the error afterwards (U18's and B30's T-VM runs: exit 137). Here the error is caught and wrapped
(`IncomingStreamMessage.java:54-59`), then `StreamDeserializingTask` calls `JVMStabilityInspector.inspectThrowable`
(`:80`) and `session.onError` (`:81-83`); none of that runs before the kill. **When the array fits**, the next `readLong`
(`:211`) finds the queue empty and **blocks in `AsyncStreamingInputPlus.reBuffer` → `queue.take()` with no timeout**
(`net/AsyncStreamingInputPlus.java:91-124`): the array stays reachable from the parked thread's frame for as long as the
peer keeps the socket open. When the peer closes, `channelInactive` → `close()` → `requestClosure()`
(`streaming/async/NettyStreamingChannel.java:192-205`, `:222-224`) puts the sentinel, `reBuffer` throws
`ClosedChannelException` (`:116-120`), it is wrapped as `StreamReceiveException` and `session.onError` fails the session
(`streaming/StreamSession.java:704-743`: ERROR from `logError`, session `FAILED`); the array becomes garbage and the node
stays up.

### 2.2 Protection map (fixed before readings)

| Domain | Allocation and owner; release | Local contract (C) | Counter (K) | Scope and multiplicity | Lifetime | At the limit |
|---|---|---|---|---|---|---|
| **D1 sections array (claimed)** | `Object[count]` inside `ArrayList` (`CassandraStreamHeader.java:209`), local of the header parse on `Stream-Deserializer-*`; garbage when the parse throws or the peer closes | **none**: `count` is a raw `int` (`:208`) | none: the stream is not counted until after the header (`CassandraIncomingFile.java:72`); `SessionInfo` sizes stay 0 (no PREPARE) | one per `STREAM` message; one message per connection; connections unlimited (no inbound streaming connection limit) | allocation + zero-fill; **then held while the peer keeps the socket open** (blocking read, §2.1.5) | JVM refuses → OOM → `kill -9` |
| D2 messaging limits (not applicable) | `internode_max_message_size` 128 MiB; receive reserves 4 MiB / 128 MiB / 512 MiB (`config/Config.java:256-261`) | — | — | messaging connections only (`InboundMessageHandler`) | — | **never run on a streaming connection** |
| D3 streaming throughput / connections | `stream_throughput_outbound`, `entire_sstable_stream_throughput_outbound`, `streaming_connections_per_host` | sender-side rate and outbound connection count | — | outbound | — | do not bound inbound header memory |
| D4 admission | handshake, `AllowAllInternodeAuthenticator`, encryption none | admits any host reaching 7000 | — | any host | — | admits the forged peer (U18 D6) |
| D5 netty inbound buffers (not claimed) | `ByteBuf`s queued in `AsyncStreamingInputPlus` (`:70-78`) | `MaxDirectMemorySize` | — | per connection | ≤ 142 B per connection here | not claimed |
| D6 error handling | `OnOutOfMemoryError=kill -9 %p`; `JVMStabilityInspector` | not a control: one refused allocation ends the node | — | per node | — | — |

Aliases: none (the array is never published beyond the local list). A dump at OOM in the refused arms shows no array of
the claimed size; in a held arm, the histogram shows it.

### 2.3 Configuration and budget audit

**Node and build: as U18/B30.** An x86_64 node of the current allocation with `/mydata/s4/cassandra-base` (U18 and B30
ran on `pc82`, 40 cores, 125 GiB RAM, LAN `10.10.1.2`; root `HANDOFF.md` "Nodes and access"). Stage 2 re-checks which
node is free and records it; never an aarch64 node in one case's matched arms. All `conf/` shipped except the two
bring-up edits `listen_address: <node LAN IP>` and `seeds: "<node LAN IP>:7000"` (U18 §2.3); `yaml.diff` and the md5 of
every `conf/` file saved.

| Setting | Class | Value |
|---|---|---|
| internode limits, streaming settings, every capacity constraint | capacity | shipped defaults (no change in any test arm) |
| `storage_compatibility_mode` | non-capacity (shipped) | `CASSANDRA_4` → messaging/streaming version 12 |
| GC | shipped | G1, 16-MiB regions, `AlwaysPreTouch`, `-ea`, `HeapDumpOnOutOfMemoryError`, `OnOutOfMemoryError="kill -9 %p"`, shipped GC log |
| `MAX_HEAP_SIZE` | **budget** | per arm (`-Xms = -Xmx`): 2,048 MiB (V arms), ladder 4,096 → 8,704 MiB, shipped default 31,744 MiB |
| `MaxDirectMemorySize` | budget (resolved) | as `cassandra-env.sh` resolves it on the node (15,872 MiB on `pc82`); recorded from `VM.flags`; not a budget of this case |
| `UseCompressedOops` | JVM default | recorded; expected on at every heap used. If off at 31,744, element = 8 B: recompute §2.4 (T-multi-def k = 2) |
| Instrumentation | instrumentation | heap dumps **on only at the 2,048 MiB T arms** (small: the refused array is never allocated); `-XX:-HeapDumpOnOutOfMemoryError` via `JVM_EXTRA_OPTS` everywhere else; JFR via `jcmd JFR.start` in C, I and ladder-survivor arms |
| Intervention property | intervention arms only | `JVM_EXTRA_OPTS=-Dcassandra.s01.cap_sections_capacity=true` on the separate patched build (§2.8) |

**Shipped default heap.** `cassandra-env.sh` resolves min(½ RAM, 31,744 MiB with G1) → **31,744 MiB** on a 125 GiB node
(U18 §2.3 derivation). **V6:** no capacity constraint changes in any test arm. **V7 (written before readings):** 2,048 MiB
is the ideal budget (what `cassandra-env.sh` resolves for a 4 GiB node) and carries every V arm; ≥ 512 MiB needs no
review; 8,192 MiB is a common explicit `MAX_HEAP_SIZE`; 31,744 MiB is the node's own default. The ladder searches upward
for the largest failing heap. No container limit is a budget (the optional `systemd-run --user --scope -p
MemorySwapMax=0` wrapper is a guard, as U18). **Endpoint rule:** owner ruling 2026-12-06 (a single allocation the JVM
refuses is an OOM endpoint, both flavours labelled), applied to Cassandra in U18 and B30; the `Java heap space`
flavour at 2,048 MiB meets V7 by the standing rule on its own.

### 2.4 Ceiling arithmetic

Sizes: `Object[n]` = 16 + 4n B; regions r = ⌈size / 16 MiB⌉.

| Declared n | `Object[n]` | Regions | Use |
|---|---|---|---|
| 2³¹ − 1 = 2,147,483,647 (`7F FF FF FF`) | refused (> 2,147,483,645 elements) | — | **T-VM**, any heap |
| 2,147,483,645 (`7F FF FF FD`, largest allowed) = n_max | 8,589,934,596 B (8 GiB + 4 B) | 513 | ladder, T-multi-def |
| **2²⁹ = 536,870,912** (`20 00 00 00`) | 2,147,483,664 B (2 GiB + 16 B) | **129** | **T-heap** at 2,048 (128 regions) |
| 2²⁶ = 67,108,864 (`04 00 00 00`) | 268,435,472 B | 17 | **C-fit** (0.125 × the 2 GiB heap) |
| 1 (`00 00 00 01`) | 24 B (TLAB) | — | **C-1** |

- **C (contract) for D1:** none. Implicit bounds: `int` range and the JVM element limit.
- **K:** the `STREAM` message is **79 B** (type 1 + `StreamMessageHeader` 57 + `"nb"` 4 + `"big"` 5 + estimatedKeys 8 +
  count 4); the whole connection is **142 B** (Initiate 19 + `STREAM_INIT` 44 + `STREAM` 79). Nothing on the node counts
  them. U/K at T-heap = 2,147,483,664 / 79 ≈ 2.7 × 10⁷; at n_max ≈ 1.1 × 10⁸.
- **Baseline B:** live heap after a histogram-forced full GC, idle node, forged streaming connection open but before
  `STREAM` (R0). U18 measured 87.2 MiB (6 regions) at 2,048 MiB on the same build.
- **Single message, per heap H (n = n_max unless stated):**

  | Heap H (regions) | Predicted |
  |---|---|
  | 2,048 (128), n = 2²⁹ | **OOM `Java heap space`** at `:209`: 129 > 128 regions, independent of B and fragmentation |
  | 2,048, n = 2³¹ − 1 | **OOM `Requested array size exceeds VM limit`** at `:209`, no GC |
  | 4,096 (256), 8,192 (512) | OOM `Java heap space`: 513 > H regions, independent of B |
  | 8,448 (528) | survive if 513 + ⌈B/16 MiB⌉ + f ≤ 528 (f = regions lost to compaction); boundary side |
  | 8,704 (544) and up, 31,744 (1,984) | survive: allocated, then the thread parks at `:211`, array held until the peer closes |

  Predicted boundary H\* ≈ 16 MiB × (513 + ⌈B/16 MiB⌉ + f) ≈ 8,320–8,450 MiB; largest failing heap ≈ 8,192–8,320 MiB.
- **Held multiplicity at the shipped heap (T-multi-def, 31,744 MiB = 1,984 regions):** k connections, each holding one
  `Object[n_max]` (513 regions): k = 3 → 1,539 + ⌈B/16 MiB⌉ ≤ 1,984 → alive (**C-multi-def**); **k = 4 → 2,052 > 1,984 →
  OOM `Java heap space`** on the fourth allocation, independent of B. With 8-B elements (oops off) k = 2.
- **C-fit at 2,048:** 17 + 6 ≤ 128 regions with large margin → allocated, held, released on close.

### 2.5 Workload, environment and procedure

**Lock, layout, preflight: as U18 §2.5**, with S01 names. Run root `/mydata/s4/bl1-s01/`: `cassandra/` (= `cp -a` of
the base, the two yaml edits), `cassandra-iv/` (§2.8), `harness/`, `runs/<run-id>/`. Never modify `cassandra-base` or
other cases' folders. Lock `mkdir /mydata/s4/NODE-LOCK` with an `owner` file (`S01-cassandra stage 2, <session>, <start
EST>`); if held, poll every 60 s for ≤ 60 min, then stop and report `blocked`. Driver PID in `/mydata/s4/DRIVER-s01.pid`.
Preflight before every run as U18 (no `CassandraDaemon`, ports 7000/7199/9042 free, `/mydata` ≥ 60 GiB free,
`MemAvailable` ≥ 40 GiB at 2–8 GiB heaps and ≥ 45 GiB at 31,744 MiB; `uname -a`, `java -version`, `free -m`, `nproc`,
`swapon --show`, jar md5s). Every run starts clean (`rm -rf <build>/data`, fresh `runs/<run-id>/`). Start, readiness
(`Starting listening for CQL clients`, ≤ 300 s) and `jcmd VM.flags` / `VM.command_line` exactly as U18 §2.5.

**Forged peer `harness/s01peer.py`** (Python 3 standard library only, run with `python3 -I`), built from U18's verified
[`harness/u18peer.py`](../ByteBufferUtil.read--forged-peer-declared-length-internode/harness/u18peer.py) (Initiate and
`Accept` handling, CRC32 helper `zlib.crc32(b'\xfa\x2d\x55\xca' + data)`, address encoding) and changed as below. It
connects to `<node IP>:7000` and claims **`from` = 192.0.2.101:7000** (TEST-NET-1; distinct from U18's .86 and B30's .19;
the same in every run). All integers big-endian; `readUTF` = 2-byte length + bytes; an address+port at version 12 =
`06` + 4 address bytes + 2 port bytes (`locator/InetAddressAndPort.java:399-425`, U18 §2.5 A).

*A'. `Initiate` (19 B)* = U18's layout with flags **`0x0C0C0C08`**: bits 0–1 = 0, **bit 3 = 1 (streaming)**, bits 2/4 =
0/0 → framing `UNPROTECTED` (required by the assert at `InboundConnectionInitiator.java:434`), legacy version 12, min 12,
max 12; `from` = `06 C0 00 02 65 1B 58`; CRC32 over bytes 0–14 computed by the client. Read the 12-byte `Accept`
(`HandshakeProtocol.java:238-244`) and **check it says version 12** (else `invalid`: the node is not at CASSANDRA_4). No
framing follows: stream messages go raw on the socket.

*B. `STREAM_INIT` (44 B)*: `0A` · from `06 C0 00 02 65 1B 58` · sessionIndex `00 00 00 00` · planId = a fresh
`uuid.uuid1()` per connection (16 B, msb then lsb) · `00 09` + `Bulk Load` · pending-repair `00` · preview kind
`00 00 00 00` (`NONE`).

*C. `STREAM` (79 B)*: `02` · tableId `7A D5 43 92 BC DD 35 A6 84 17 4E 04 78 60 B3 77` (`system.local`) · sender = the
same 7 bytes as `from` · planId = B's · sendByFollower `00` · sessionIndex `00 00 00 00` · sequenceNumber `00 00 00 00` ·
repairedAt 8 × `00` · pending-repair `00` · `00 02` + `nb` · `00 03` + `big` · estimatedKeys 8 × `00` · **count (4 B)** per
arm (§2.4). **Nothing follows the count.**

*D. Hold and close.* After C the client keeps the socket open for the arm's hold time (T arms: until the node dies, at
most 60 s; C and I arms: 30 s, during which the instruments of §2.6 run), discards anything the node writes, then closes.
For T-multi-def / C-multi-def it opens connections one after another, each with its own planId, and sends the next only
when `jcmd <pid> GC.heap_info` (non-forcing) shows the previous array's ≈ 8 GiB in use or the PID is gone (poll 1 s,
≤ 30 s per step).

**Victim probe:** U18's `u18probe.py` unchanged (a second, ordinary CQL client: success rate and p50/p99 latency every
500 ms from 30 s before the payload to 30 s after; "other users").

**Arms (all on the stock build `cassandra/` unless marked iv).** Order at 2,048 MiB: R0, then the six V arms
round-robin × 3 (T-VM, T-heap, C-1, C-fit, I-VM, I-heap), each from a clean start; then the 31,744 MiB arms, the ladder,
and the optional arms.

| Arm | Build, heap | Payload | Runs |
|---|---|---|---|
| R0 (gate, not a reading) | stock, 2,048 | A'+B only, hold 30 s; histogram-forced full GC → B; cross-check `ls data/data/system/` shows `local-7ad54392bcdd35a684174e047860b377` | 1 |
| **T-VM** | stock, 2,048 | A'+B+C, count 2³¹ − 1 | 3 |
| **T-heap** | stock, 2,048 | count 2²⁹ | 3 |
| **C-1** (well-formed count) | stock, 2,048 | count 1, hold 30 s, close | 3 |
| **C-fit** (matched payload, fitting count) | stock, 2,048 | count 2²⁶, hold 30 s, close | 3 |
| **I-VM** | iv + property, 2,048 | count 2³¹ − 1, hold 30 s, close | 3 |
| **I-heap** | iv + property, 2,048 | count 2²⁹, hold 30 s, close | 3 |
| **T-VM-def** | stock, 31,744 | count 2³¹ − 1 | 3 |
| **T-multi-def** | stock, 31,744 | k = 1, 2, … connections each with count n_max, held; stop at the node's death or k = 6 | 3 |
| **C-multi-def** (matched) | stock, 31,744 | k = 3 such connections held 30 s, then all closed | 3 |
| T-heap ladder | stock, 4,096 / 8,192 / 8,448 / 8,704 (refine by 128 MiB between the last failing and first surviving) | count n_max | 1 each; 3 at the largest failing heap |
| I-P0 (optional) | iv **without** property, 2,048 | count 2³¹ − 1 | 1 |
| I-load (optional, throughput) | iv + property and stock, 2,048 | a real bulk load: `cqlsh` creates `ks.t` (RF 1) and writes 100,000 rows, `nodetool flush`, the sstables are copied out, `TRUNCATE`, then `bin/sstableloader -d <node IP> <dir>/ks/t`; count rows after | 1 per build |

### 2.6 Instruments (U independent of K)

| What | How | When | Independent of K? |
|---|---|---|---|
| **Endpoint** | `stdout.log` OOM banner and HotSpot's `Executing /bin/sh -c "kill -9 <pid>"`, `exit.txt` (137), PID gone (50 ms poll), `system.log` without a shutdown sequence; t_death − t_send | every run | — |
| **Reach (S-checks)** | S0: `Accept` version 12; S1: INFO `streaming connection established` naming `192.0.2.101:7000` (`InboundConnectionInitiator.java:455-464`); S2: INFO `Creating new streaming plan for Bulk Load from /192.0.2.101:7000` (`StreamResultFuture.java:123-124`); S3 (C and I arms): `jstack` during the hold shows `Stream-Deserializer-*` parked in `AsyncStreamingInputPlus.reBuffer` ← `readLong` ← `CassandraStreamHeader$CassandraStreamHeaderSerializer.deserialize(CassandraStreamHeader.java:211)` ← `CassandraIncomingFile.read(:70)` ← `IncomingStreamMessage$1.deserialize(:50)` ← `StreamMessage.deserialize(:50)` ← `StreamDeserializingTask.run(:58)` | every run (S0–S2), C/I arms (S3) | — |
| **U, the allocation** | JFR `jdk.ObjectAllocationOutsideTLAB` (U18's `JfrAlloc.java`): `allocationSize` 16 + 4n, class `java.lang.Object[]`, thread `Stream-Deserializer-*`, top frames `ArrayList.<init>` ← `CassandraStreamHeader…deserialize(:209)`; and `jcmd GC.class_histogram` during the hold (forced full GC, allowed in these arms: the array is live, so it shows as one `[Ljava.lang.Object;` instance of 268,435,472 B in C-fit, of 8,589,934,596 B per held connection in survivors) | C-fit, C-multi-def, ladder survivors, I arms (no event ≥ 1 MiB at `:209`) | yes |
| **U at OOM** | 2,048 MiB T arms: heap dump → U18's `hprof_oome_thread.py` (OOM thread `Stream-Deserializer-*`, stack `ArrayList.<init>` ← `CassandraStreamHeader.java:209` ← … as S3) and `hprofhist.py` (no `Object[]` ≥ 1 GiB; used ≈ B). T-multi-def: `GC.heap_info` before each step (k × 8 GiB), banner on the k-th | T arms | yes |
| **GC** | shipped `gc.log` (`Pause Full (G1 Humongous Allocation)` before `Java heap space`; none before the VM-limit flavour) | every run | yes |
| **K** | client byte counts (142 B per connection); JMX `type=Streaming` per-peer `IncomingBytes` (scope = the forged peer's `toString()` with `:` → `.`, `metrics/StreamingMetrics.java:81-82`) and the global `TotalIncomingBytes` (`:43`), both expected unchanged; `nodetool netstats` (one `Bulk Load` session, 0 bytes to receive) | before and during hold (survivors) | the counted side |
| **Isolation from U18/B30/B31** | JMX: no per-peer `InboundConnection` MBean for `192.0.2.101_7000` (the family U18 read; created only with `getInbound(from)`, i.e. no messaging handler, `metrics/InternodeInboundMetrics.java:50`); no `Messaging-EventLoop` frame on the OOM stack | R0, C arms, every dump | — |
| **Service ("other users")** | probe success rate, p50/p99, first failure after t_send | every run | — |

Sampling: the claimed event is a single allocation; per-event records (JFR, dump, log) are used, not polling. The only
forced GCs are R0's histogram and the hold-time histograms in arms that do not die.

### 2.7 Predicted response, outcome rows and stopping budget

| Arm (heap) | Predicted endpoint | Predicted readings |
|---|---|---|
| **T-VM** (2,048) | **OOM-VM 3/3**, killed ≤ 30 s after t_send (dump included) | banner `Requested array size exceeds VM limit`; no GC in between; dump stack through `:209` on `Stream-Deserializer-*`; probe fails from death |
| **T-heap** (2,048) | **OOM-heap 3/3** ≤ 30 s | 1–2 `Pause Full (G1 Humongous Allocation)`, banner `Java heap space`; dump used ≈ B; same stack |
| **C-1** (2,048) | **alive 3/3** | S3 stack at `:211`; on close, ERROR from `StreamSession.logError` / `stream operation … failed` with `ClosedChannelException` (wrapped); session `FAILED`; heap flat; probe ≥ 99 % |
| **C-fit** (2,048) | **alive 3/3** | JFR one `Object[]` of 268,435,472 B at `:209`; histogram during hold shows it live (U = 256 MiB vs K = 79 B); S3 at `:211`; released on close; probe ≥ 99 % |
| **I-VM**, **I-heap** (2,048, iv) | **alive 3/3** each | no JFR event ≥ 1 MiB at `:209`; S3 at `:211` (the list starts at 1,024 and waits for sections); close as C-1; probe ≥ 99 % |
| **T-VM-def** (31,744) | **OOM-VM 3/3** ≤ 5 s | banner, exit 137 |
| **T-multi-def** (31,744) | **OOM-heap 3/3 at k = 4** | `GC.heap_info` ≈ B + 8 / 16 / 24 GiB after k = 1–3; `Java heap space` on the 4th allocation |
| **C-multi-def** (31,744) | **alive 3/3** | three 8 GiB arrays live (histogram), all released on close; probe latency recorded |
| ladder | OOM-heap at 4,096 and 8,192; boundary ≈ 8,320–8,450; alive above | survivors as C-fit with 8 GiB |
| I-P0 | OOM-VM | the patched jar is stock without the property |
| I-load | rows restored = 100,000 on both builds | legitimate streaming unaffected by the cap |

**Outcome rows.**

| # | Observation | Reading |
|---|---|---|
| O1 | T arm: banner of the arm's flavour, exit 137, OOM stack through `CassandraStreamHeader.java:209` on `Stream-Deserializer-*` | mechanism confirmed; endpoint OOM + node loss |
| O2 | S2 passes but the `STREAM` message is refused before `:209` (ERROR `unknown stream session`, `CF … was dropped`, `Unknown SSTable format`) | harness error unless a shipped check is shown to refuse any forged session: fix the bytes (planId/sessionIndex/sender, table id, format) and rerun once; if a check the source did not show refuses it at defaults, record it with `file:line` |
| O3 | T-VM: no OOM, array allocated | refuted for that flavour: record `VM.flags` |
| O4 | OOM thrown but the process stays up | record `JVMStabilityInspector` lines and whether the node dies later; the OOM endpoint stands |
| O5 | first OOM on a thread other than `Stream-Deserializer-*` | record it; check S2/S3 and the sent bytes |
| O6 | S0/S1 fail (no `Accept`, handshake closed, assertion error on framing) | `invalid`: fix the harness, rerun |
| O7 | a control (C-1, C-fit, C-multi-def) or an I arm reaches OOM | attribution fails: retry unless a recorded harness error explains it |

**Stopping budget.** Per run: the endpoint or the hold (≤ 60 s after t_send; T-multi-def ≤ 6 steps × 30 s), plus the 30 s
probe tail; start ≤ 300 s; ≤ 6 min wall per 2–8 GiB run, ≤ 10 min per 31,744 MiB run. A run classed `invalid` or
`other` is rerun once; a second failure of the same arm slot is reported, not retried. Whole stage 2: ≤ 50 runs,
≤ 5 h of node time (plus ≈ 15 min for the patched build). No escalation after an OOM beyond the listed arms. Drop order
if short of time: (1) I-P0, I-load; (2) ladder refinement and its two repeats; (3) C-multi-def and T-multi-def. R0, the
six 2,048 MiB V arms and T-VM-def are never dropped; if they cannot all run, the verdict is `retry`.

**Verdict rules (playbook).**
- **True positive:** T-heap and/or T-VM at 2,048 MiB reach OOM 3/3 (O1) with the stack through `:209`; C-1 and C-fit
  alive 3/3; I-VM and I-heap alive 3/3; S0–S3 passed; V1–V7 hold. T-heap alone meets V7 by the standing rule; T-VM
  (and T-VM-def at the node's default heap) counts under the 2026-12-06 ruling as in U18/B30. T-multi-def with
  C-multi-def adds the `Java heap space` flavour at the shipped default heap.
- **False positive:** the reach is proven (S0–S2, and C-fit's JFR event at `:209`) and neither T arm reaches OOM at
  2,048 MiB; or a shipped check refuses every forged streaming session before `:209` at defaults (O2 with `file:line`).
- **Retry:** anything else (O7, persistent `invalid`, an OOM that cannot be attributed).

**Cleanup.** Stop every process the runs started (daemon, peer, probe, JMX readers, build), checked with
`ps -u $(id -un) -o pid=,args=` filtered with `awk`; remove `/mydata/s4/DRIVER-s01.pid` and `/mydata/s4/NODE-LOCK`; trim
`/mydata/s4/bl1-s01/` to small logs and `harness/`, delete `cassandra/`, `cassandra-iv/`, every `data/`, dump and `.jfr`.
Copy excerpts and the harness into this case's folder outside the repository (the session that launched stage 2 copies
them in). Nothing left running.

### 2.8 Controls and intervention

- **C-1 (well-formed count, V2):** the same peer, handshake, `STREAM_INIT` and `STREAM` bytes with count 1. It shows the
  forged streaming session is accepted and the header parsed to the claimed line (S3), and that nothing about the peer
  alone harms the node.
- **C-fit (matched payload, V2):** the same 79 bytes with count 2²⁶ at the same heap: the array is allocated (U by JFR and
  histogram), held, and released on close. It isolates the declared count relative to free heap as the cause, everything
  else equal.
- **C-multi-def (matched multiplicity, V2 for T-multi-def):** k = 3 instead of 4 at the same heap.
- **Intervention I (do not pre-size from the declared count, V4):** patched build in a separate tree; the exact diff is
  saved as `harness/s01-iv.diff` (sha256 `b61ed99d9f7c3267e8d7a6b8a233e357c352869683d99eec5c90294c950eb6f1`; checked with
  `patch -p1 --dry-run` against the pinned file):

  ```diff
  --- a/src/java/org/apache/cassandra/db/streaming/CassandraStreamHeader.java
  +++ b/src/java/org/apache/cassandra/db/streaming/CassandraStreamHeader.java
  @@ -157,6 +157,10 @@
   
       public static class CassandraStreamHeaderSerializer implements IVersionedSerializer<CassandraStreamHeader>
       {
  +        // S01 diagnostic (intervention I, BL1 claim B022): do not pre-size the sections list from the peer-declared count
  +        private static final boolean S01_CAP = Boolean.getBoolean("cassandra.s01.cap_sections_capacity");
  +        private static final int S01_MAX_INITIAL = 1024;
  +
           public void serialize(CassandraStreamHeader header, DataOutputPlus out, int version) throws IOException
           {
               out.writeUTF(header.version.toString());
  @@ -206,7 +210,8 @@
   
               long estimatedKeys = in.readLong();
               int count = in.readInt();
  -            List<SSTableReader.PartitionPositionBounds> sections = new ArrayList<>(count);
  +            int initialCapacity = (S01_CAP && count > S01_MAX_INITIAL) ? S01_MAX_INITIAL : count;
  +            List<SSTableReader.PartitionPositionBounds> sections = new ArrayList<>(initialCapacity);
               for (int k = 0; k < count; k++)
                   sections.add(new SSTableReader.PartitionPositionBounds(in.readLong(), in.readLong()));
               CompressionInfo compressionInfo = CompressionInfo.serializer.deserialize(in, version);
  ```

  The list then grows only as real sections arrive (16 B on the wire each), so memory follows bytes received; a negative
  count still throws as before; a legitimate header (a handful of sections) behaves the same. The property defaults to
  false, so the patched jar without it is stock (I-P0). Only `CassandraStreamHeader` changes: no verified case's site is
  touched. **Build (stage 2, as U18 §2.8):** `cp -a /mydata/s4/cassandra-base /mydata/s4/bl1-s01/cassandra-iv`;
  `patch -p1 < harness/s01-iv.diff`; `rm -f build/classes/main/org/apache/cassandra/db/streaming/CassandraStreamHeader*.class`;
  `ant jar > build-iv.log 2>&1` (never in `cassandra-base`); the two yaml edits; check `javap -p -c -classpath
  build/apache-cassandra-5.0.9-SNAPSHOT.jar 'org.apache.cassandra.db.streaming.CassandraStreamHeader$CassandraStreamHeaderSerializer'
  | grep -c S01_CAP` ≥ 1 in iv and 0 in stock; record both jar md5s. Fallback as U18 (`javac -g --release 11 -cp
  'build/apache-cassandra-5.0.9-SNAPSHOT.jar:lib/*'` of the one file, `jar uf` its classes). The original failure (T
  arms) runs on the unmodified `cassandra/`.
  **I prediction:** no allocation ≥ 1 MiB at `:209`; the thread parks at `:211`; on close the session fails as in C-1; the
  node stays up and the probe ≥ 99 %. **Throughput check:** I-load restores all 100,000 rows on the iv build as on stock.
- **Classification by measurement (D1):** C = none; U = 16 + 4n (refused at 2³¹ − 1; 2 GiB + 16 B refused at 2 GiB;
  256 MiB in C-fit and 8 GiB per held connection measured live); K = 79 B per message, counted by nothing → **unprotected
  accumulation (amplification)**, U/K ≈ 2.7 × 10⁷ (T-heap) to 1.1 × 10⁸ (n_max).
- **V mapping:** V1 = T-VM 3/3, T-heap 3/3, T-VM-def 3/3 (T-multi-def 3/3); V2 = C-1 3/3, C-fit 3/3 (C-multi-def 3/3);
  V3 = JFR events and live histograms (C-fit, survivors) and dumps at OOM vs the absent streaming counters; V4 = I-VM 3/3,
  I-heap 3/3 with probe and I-load; V5 = banner, `exit.txt`, OOM-thread stack, GC log; V6 = defaults (§2.3); V7 =
  2,048 MiB up to the shipped 31,744 MiB (VM limit; heap space via T-multi-def) and up to the measured H\* for one message.

### 2.9 Threat model (stage 3-b note) and open owner calls

- **3-b:** privilege **network peer (no credentials)**; network position: a host that can open TCP to the node's
  `listen_address:7000`. Reach: **alone**: one 142-byte connection, no schema (the target table is `system.local`, present
  on every node, id fixed by name), no gossip state, no prior stream session. Blast radius: the node it connects to dies
  for every client and replica set it serves; repeatable on every node in turn (no state, no rate limit). Visible to an
  operator beforehand: only the INFO `streaming connection established` / `Creating new streaming plan for Bulk Load from
  /192.0.2.101:7000` lines naming the forged address. The held variant (array kept while the socket stays open) also lets
  a few connections pin most of a large heap without killing it (k = 3 at 31,744 MiB holds ≈ 24 GiB), which stage 2
  records as probe latency.
- **Owner calls:** (1) whether this scope-screen case gets a stage 2 at all (Amendment 12 (b) is stage 1 only; node time
  stays with A11). (2) The label: U (chosen; streaming has no inbound memory control, unlike B30's late messaging checks)
  or B if the owner reads the internode limits as meant to cover every connection on port 7000. (3) Whether T-multi-def
  (the held arrays at the shipped heap) is counted as a condition of this case or reported as exploratory as U18's O-multi.

`sha256 of §1–§2 at freeze: 57d3b83dd31b7a577b01916284ef7721bacdf87579ccb9f8d9f5e206640348ce` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-18 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
