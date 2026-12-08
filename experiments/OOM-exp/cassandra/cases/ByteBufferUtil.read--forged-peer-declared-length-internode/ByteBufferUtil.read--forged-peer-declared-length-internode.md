# U18 (OC-86) — ByteBufferUtil.read: a forged internode peer's declared length is allocated before any byte is read, and the refused allocation kills the node  <!-- file: cassandra/cases/ByteBufferUtil.read--forged-peer-declared-length-internode/ByteBufferUtil.read--forged-peer-declared-length-internode.md -->

| Field | Value |
|---|---|
| Case ID | `U18` (U = unprotected-accumulation case: memory with no applicable control; README "ID prefixes"). Kind: **amplification of a single declared-length allocation** (no multiplicity) |
| From | `cassandra:OC-86` of the phase 1 OOM candidate list (row of record; `OC-93` and `OC-512` are its duplicates, same allocation site, §1.2) |
| Phase-1 case file | [`max_value_size-read-maxValueSize--guided`](../../../../capacity-enforcement-exp/cassandra/stage3-ai-deep-read/cases/max_value_size-read-maxValueSize--guided.md) |
| System / pinned source | Cassandra 5.0.9 (`systems/cassandra/source/`, `build.xml:36` `base.version` 5.0.9), OpenJDK 11.0.33, x86_64 node `pc82` |
| Interface / threat level | internode port 7000 (`storage_port`), **network peer (no credentials)** (owner rules of 2026-12-07, README "malicious users", "harm to others only", "reachable interfaces") |
| Stage 1 (design) | OOM-agent stage-1 subagent (Claude Opus 5.5), 2026-12-07 22:50–23:25 EST; nothing run on any node |
| Stage 2 (verify) | fresh OOM-agent session (Claude Opus 5.5, subagent), 2026-12-07 23:23 – 2026-12-08 01:00 EST on `pc82` (x86_64); 33 runs, 0 reruns; amendment A1 (T-heap ladder run downward) |
| Verdict | **true positive** — VM-limit flavour `verified-OOM · deployment` (2026-12-06 ruling; 3/3 at 2,048 MiB, 3/3 at the shipped 31,744 MiB); heap-space flavour OOM 3/3 at 2,032 MiB, alive 3/3 at 2,048 MiB (owner call) |
| Client type | malicious — one 26-byte internode frame from a forged unauthenticated peer declaring a ~2 GiB value length; forged peer and length (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2):** true positive. One 26-byte frame from an unauthenticated forged peer killed the node 3/3 at
  2 GiB and 3/3 at the shipped 31 GiB heap (`Requested array size exceeds VM limit` → `kill -9`); a 768 MiB declaration and
  well-formed messages did not (3/3 each); a length-vs-remaining check removed it (3/3). The 1.9 GiB `Java heap space`
  flavour kills up to a 2,032 MiB heap and not at 2,048 MiB (owner call). Counts as OOM under the 2026-12-06 ruling.
- **Hypothesis under test (stage 1):** any host that can open TCP to a node's `listen_address:7000` can complete the
  internode handshake without credentials (`AllowAllInternodeAuthenticator`, `internode_encryption: none`, a `from`
  address the sender chooses) and send one 26-byte CRC frame holding an unsolicited `READ_RSP`. The node parses the
  payload on a `Messaging-EventLoop` thread; its first field is a digest read with `ByteBufferUtil.readWithVIntLength`,
  which allocates `new byte[length]` for the declared length before reading any byte
  (`utils/ByteBufferUtil.java:382-389`, `:444-452`). The internode limits (`internode_max_message_size`, the receive
  reserves) charge the message's on-wire size (16 bytes), and `max_value_size` is checked only in `AbstractType.read`,
  so nothing bounds the declared length. A length of 2³¹ − 1 gives `OutOfMemoryError: Requested array size exceeds VM
  limit` at any heap; ≈ 1.9 GiB gives `Java heap space` at a 2 GiB heap. Either way the shipped
  `-XX:OnOutOfMemoryError="kill -9 %p"` kills the node for every client.
- **Root cause claimed:** unprotected amplification: a peer-chosen length drives one heap allocation with no bound
  (≈ 1.3 × 10⁸ times the 16 bytes of the message), on an interface that ships without authentication.

## 1. Candidate

### 1.1 The row (quoted)

Phase 1 OOM candidate list
([`phase1-oom-candidates.md`](../../../../capacity-enforcement-exp/cassandra/stage5-oom-clue-find/phase1-oom-candidates.md),
line 95, as settled at commit `17dc55615`; full text in
[`runs/wave1.md#oc-86`](../../../../capacity-enforcement-exp/cassandra/stage5-oom-clue-find/runs/wave1.md#oc-86)):

> | OC-86 | 2026-11-17 | `max_value_size-read-maxValueSize--guided` | autonomous | Holder: heap byte[] sized from an on-disk or wire length field by the unguarded siblings ByteBufferUtil.readWithVIntLength/readWithLength. [details](runs/wave1.md#oc-86) | — | open (re-triage 2026-12-07: reachable internode port, owner rule; row of record for the `ByteBufferUtil.read` up-front `byte[]`) |
>
> Holder: heap byte[] sized from an on-disk or wire length field by the unguarded siblings ByteBufferUtil.readWithVIntLength/readWithLength. Why nothing stops it: these paths do not compare the length with max_value_size and allocate new byte[length] before reading any byte (for example the read-response payload, a batchlog entry's encoded mutations, a saved row/key cache key, the StatsMetadata and IndexSummary first/last keys). Rough size at defaults: a corrupt or torn length allocates up to 2 GiB in one array at once.
>
> **Where:** ByteBufferUtil.java:371-389, :444-452; ReadResponse.java:338; Batch.java:157; CacheService.java:408; StatsMetadata.java:648-649

The reachable-interface analysis that reopened it
([`runs/interfaces-2026-12-07.md`](../../../../capacity-enforcement-exp/cassandra/stage5-oom-clue-find/runs/interfaces-2026-12-07.md)
§1, §2, §8) was treated as a hypothesis; every `file:line` below was re-read in `systems/cassandra/source/`. Its claims
hold, with two corrections: `inferMessageSize` spans `net/Message.java:777-820` and its size check is at `:817-818` (the
analysis gives `:777-813`, `:809-810`); and the messaging version at the shipped yaml is **12**, not 13
(`storage_compatibility_mode: CASSANDRA_4`, `conf/cassandra.yaml:2320`, makes `current_version = VERSION_40`,
`net/MessagingService.java:250-257`). The message layout is the same at 12 and 13 (`Message.java:864-874` has no
version branch), so the design works at either.

### 1.2 OC-93 and OC-512: same allocation site, covered here

| Row | Its sites | Allocation | Covered by U18? |
|---|---|---|---|
| **OC-93** (line 102, `duplicate of OC-86`) | `READ_RSP` digest/data (`db/ReadResponse.java:327`, `:335`, `:338`); partition key of internode mutations and read responses (`db/rows/UnfilteredRowIteratorSerializer.java:199`); batchlog entries (`batchlog/Batch.java:156`) | every one is `ByteBufferUtil.readWithVIntLength` → `read` → `new byte[length]` (`utils/ByteBufferUtil.java:388`, `:449`) before `readFully` (`:450`) | **yes**, the same `byte[]` site, reached here through the `READ_RSP` digest |
| OC-93, second part | `Batch.readEncodedMutations`: `new ArrayList<>(count)` from a vint (`batchlog/Batch.java:150-155`, `:154`) | a declared **count** (reference array), not the `byte[]` | **no**: a declared-count site like OC-738's; not tested here |
| **OC-512** (line 521, `duplicate of OC-86`) | collection cell paths (`db/marshal/CollectionType.java:370`), partition keys (`UnfilteredRowIteratorSerializer.java:199`), `ReadResponse` digest/data (`:327-338`) | `ByteBufferUtil.readWithVIntLength` → `read` (`:449`) | **yes**, same site |

The only difference between the rows is the caller that supplies the length. The `READ_RSP` digest is chosen because it
is the **first** field read from the payload and needs no table, schema, callback or table id (§2.1).

### 1.3 Phase-1 case and its stage-4 result

The row names
[`max_value_size-read-maxValueSize--guided`](../../../../capacity-enforcement-exp/cassandra/stage3-ai-deep-read/cases/max_value_size-read-maxValueSize--guided.md).
Its constraint is `max_value_size` (default 256 MiB, `config/Config.java:310`). Its check, `l > maxValueSize` in
`AbstractType.read` (`db/marshal/AbstractType.java:582-601`, check `:594`), dominates every production caller of
`AbstractType.read`, but not the sibling `ByteBufferUtil.readWithVIntLength` / `readWithLength`, which reject only a
negative length. Stage 4
([`results/…--guided.md`](../../../../capacity-enforcement-exp/cassandra/stage4-runtime-verification/results/max_value_size-read-maxValueSize--guided.md),
closed 2026-10-19) **confirmed** the guard at both tiers and recorded the **sibling primitive as bypass**: at the unit
tier `readWithVIntLength` with `l = M + 1` allocated ≥ M + 1 bytes before its `EOFException` at every M tried (1, 4, 8,
256 MiB; its row 116). That run used a unit harness and corrupt on-disk data; no internode peer was used.

### 1.4 JIRA prior art (read only; nothing posted)

REST API `https://issues.apache.org/jira/rest/api/2/search`, `project = CASSANDRA`, requests ≥ 2.5 s apart, snapshot
2026-12-07 23:05–23:12 EST.

| # | JQL (after `project = CASSANDRA AND`) | Hits |
|---|---|---|
| Q1 | `text ~ "readWithVIntLength"` | 13 |
| Q2 | `text ~ "readWithLength" AND text ~ "OutOfMemoryError"` | 8 |
| Q3 | `text ~ "\"Requested array size exceeds VM limit\""` | 5 |
| Q4 | `text ~ "internode" AND text ~ "OutOfMemoryError" AND text ~ "length"` | 2 |
| Q5 | `text ~ "AllowAllInternodeAuthenticator"` | 7 |
| Q6 | `text ~ "internode_authenticator" AND text ~ "OOM"` | 5 |
| Q7 | `text ~ "ReadResponse" AND text ~ "OutOfMemoryError"` | 4 |
| Q8 | `text ~ "ByteBufferUtil" AND text ~ "\"new byte\""` | 12 |
| Q9 | `text ~ "max_value_size" AND text ~ "internode"` | 56 (first 25 read) |
| Q10 | `text ~ "malicious" AND text ~ "internode"` | 6 |
| Q11 | `text ~ "corrupt" AND text ~ "length" AND text ~ "OutOfMemoryError" AND text ~ "message"` | 4 |
| Q12 | `summary ~ "OOM" AND text ~ "vint"` | 0 |
| Q13 | `text ~ "length prefixed" AND text ~ "OOM"` | 5 |
| Q14 | `text ~ "internode" AND text ~ "unauthenticated"` | 2 |
| Q15 | `text ~ "storage_port" AND text ~ "OutOfMemoryError"` | 1 |
| Q16 | `text ~ "\"ByteBufferUtil.read\"" AND text ~ "heap"` | 2 |
| Q17 | `text ~ "digest" AND text ~ "OutOfMemoryError" AND text ~ "response"` | 2 |

Read in full (`/rest/api/2/issue/<KEY>`): CASSANDRA-12005, -8052, -14433, -15214.

| Issue | State | What it reports | Match to U18 |
|---|---|---|---|
| CASSANDRA-14433 "DoS attack through PagingState" (2018) | **Open** | a client forges a paging state whose partition-key length makes `ByteBufferUtil.read` (via `readWithVIntLength`) allocate it → `Java heap space`. Comments: "any length prefixed field can be used to cause an OOM"; a client is trusted once authenticated | **partial**: same holder and the same forged-length trigger, but through the native protocol after authentication, not the internode port |
| CASSANDRA-12005 "Out of memory error in MessagingService" (2016) | **Open** | `Java heap space` at `ByteBufferUtil.read` ← `readWithLength` on a `MessagingService-Incoming` thread (2.2.5), no root cause (large values suspected) | **partial**: this holder on the internode path, no root cause |
| CASSANDRA-8052 "OOMs from allocating large arrays when deserializing" (2014, fix version 3.11.x) | **Open** | corrupt sstable lengths; a committer proposes "a pass [to] add sanity checks for bad length prefixes" | related: same class of defect, on-disk input |
| CASSANDRA-14997 (B19's issue) | Open | native v4 LZ4 declared length | related: another declared length, another interface |
| CASSANDRA-15214 "Internode messaging catches OOMs and does not rethrow" | Fixed 4.0-beta4 | internode OOMs are now rethrown to the JVM handler | context: in 5.0.9 the OOM reaches `OnOutOfMemoryError` (§2.1 step 6) |
| CASSANDRA-17661, -18554 (certificate / mTLS internode authenticators) | Fixed 5.0 | opt-in internode authentication | context: an opt-in mitigation of the reachability, off by default; not a fix of the allocation |

**Verdict:** no issue reports an unauthenticated internode peer killing a node with a declared length. The holder is
**known-open** at the partial level (CASSANDRA-14433, -12005). Nothing is fixed in or after 5.0.9, so the case is not a
positive control. The label is decided in stage 3-a.

## 2. Design solution (stage 1; frozen)

Technique note: [`bypass-playbook.md`](../../../bypass-playbook.md) "Arithmetic, ordering, race" (the allocation comes
before any check) and "Accounting mismatch" (claimed bytes vs counted bytes), used as in Hadoop
[U3](../../../hadoop/cases/Token.readFields--amlauncher-claimed-token-length-halts-rm/Token.readFields--amlauncher-claimed-token-length-halts-rm.md).
**Why U, not B:** no control claims to bound this allocation. The internode limits are documented to charge on-wire
size (`conf/cassandra.yaml:1370-1372`). `max_value_size` covers values passing through `AbstractType.read`, not a
response digest. By the protocol's classification table this is unprotected accumulation of the amplification kind,
like Hadoop U3. B19 T2 was labelled bypass because its frame cap was meant to bound the body it decompressed. The
isolated variable is the **declared length L**, with a fixed 16-byte message and k = 1 message; the heap budget varies
by arm. Interpretation: suspected implementation defect (no length-vs-remaining check) on an interface that ships
without authentication.

### 2.1 Mechanism (checked in `systems/cassandra/source`, 5.0.9; paths under `src/java/org/apache/cassandra/` unless `conf/`)

1. **Reach.** `storage_port: 7000` (`conf/cassandra.yaml:960`). The yaml ships `listen_address: localhost` (`:981`);
   any multi-node cluster must set it to a routable address. That is a **bring-up setting** here
   (`listen_address: 10.10.1.2`, seeds `10.10.1.2:7000`), on the same footing as `rpc_address`. The pipeline's
   `ClientAuthenticationHandler` (`net/InboundConnectionInitiator.java:135`, `:220-269`) asks the internode
   authenticator, which defaults to `AllowAllInternodeAuthenticator` (`config/DatabaseDescriptor.java:179`; yaml
   `:1005-1009` commented). `internode_encryption: none` (`conf/cassandra.yaml:1648`; `optional` defaults to true), so
   `isEncryptionRequired` is false (`InboundConnectionInitiator.java:320-326`, `:365-368`).
2. **Handshake.** `Initiate.maybeDecode` (`net/HandshakeProtocol.java:141-188`) reads the magic, a flags word (legacy
   version ≥ 12, min/max version, framing, connection type) and an `InetAddressAndPort from` that the sender chooses
   (`:173`), protected only by a CRC32 the sender computes (`:175-178`). `initiate()` (`InboundConnectionInitiator.java:312-363`)
   writes an `Accept(use, max)` (`:338-344`) and, when the versions overlap, calls `setupMessagingPipeline(from, …)`
   (`:468-516`). That method installs the chosen frame decoder (`FrameDecoderCrc`, `:491-495`), binds the connection to
   `getInbound(from)` (`:507-508`; `net/MessagingService.java:670-681`), and logs INFO `"{} messaging connection
   established, version = {}, framing = {}, encryption = {}"` (`:510-514`). Nothing compares `from` with the socket
   address or with gossip.
3. **Per message, in this order** (`net/InboundMessageHandler.java:121-153`):
   1. `extractHeader` (`:126`; `net/Message.java:830-857`): id, created-at, expiry, verb, flags, params (count 0 here);
   2. `inferMessageSize` (`:128`; `Message.java:777-820`) rejects a total above `internode_max_message_size` = 128 MiB at
      defaults (`:817-818`; `config/DatabaseDescriptor.java:990-997`). Here the total is **16 bytes**;
   3. the expiry check (`:130-138`; the sender sets `expiresIn`);
   4. `acquireCapacity(endpointReserve, globalReserve, size)` (`:140`), charged with the same 16-byte **wire size**
      (per connection 4 MiB, endpoint 128 MiB, global 512 MiB; `config/Config.java:256-261`);
   5. `size` ≤ `LARGE_MESSAGE_THRESHOLD` (64 KiB − 10, `net/OutboundConnections.java:69-70`) → `processSmallMessage`
      (`:156-195`) on the netty event loop. It wraps the message in a `DataInputBuffer` limited to `size` (`:161-164`) and
      calls `Message.serializer.deserialize(in, header, version)` (`:166`; `Message.java:757-763`), which picks the
      payload serializer by verb alone (`:761`).
4. **Payload.** `READ_RSP` (id 63, `net/Verb.java:139`) → `ReadResponse.Serializer.deserialize`
   (`db/ReadResponse.java:324-340`): the **first** read is `ByteBufferUtil.readWithVIntLength(in)` for the digest
   (`:327`). It is a response verb, so the payload is fully parsed before `ResponseVerbHandler` looks for a callback
   (`net/ResponseVerbHandler.java:36-45`: none found → TRACE log, return).
5. **Allocation before any byte.** `readWithVIntLength` (`utils/ByteBufferUtil.java:382-389`) reads
   `in.readUnsignedVInt32()` (`utils/vint/VIntCoding.java:269-272`: rejects only values outside `int`, `:542-548`),
   rejects only a negative length (`:385-386`), and calls `read(in, length)` (`:444-452`): **`byte[] buff = new
   byte[length]` (`:449`)**, then `in.readFully(buff)` (`:450`), which throws `EOFException` when fewer bytes follow.
   No comparison with the bytes remaining, the message size or `max_value_size`.
6. **Endpoint.** HotSpot refuses the array:
   - L > 2,147,483,645 (the JDK's largest `byte[]` with a 16-byte header) → `OutOfMemoryError: Requested array size
     exceeds VM limit`, before any GC, at **any heap**;
   - L that cannot be placed after a full GC → `Java heap space`. Under G1 with the shipped 16 MiB regions
     (`conf/jvm11-server.options:63`, `:66`), L = 2,040,109,465 B (1.90 GiB) is a humongous object of 122 contiguous
     regions; a 2 GiB heap has 128, so it fails once the live baseline holds more than 6 regions (96 MiB).

   HotSpot's OOM report writes the heap dump (`-XX:+HeapDumpOnOutOfMemoryError`, `conf/jvm-server.options:120`; path
   `conf/cassandra-env.sh:200`) and then runs `-XX:OnOutOfMemoryError="kill -9 %p"` (`conf/cassandra-env.sh:209`, passed by
   `bin/cassandra:195-196`). The JVM dies at the throw point, so Cassandra's own `catch (Throwable)` in
   `processSmallMessage` (`:176-181`) and `JVMStabilityInspector.inspectThrowable` (`utils/JVMStabilityInspector.java:105-131`)
   never run. Had the kill not fired, `inspectThrowable` would rethrow and, for the VM-limit message, force a
   `Java heap space` OOM (`:127`, `:184`, `:193-205`), so either flavour ends the node.
7. **When the allocation fits** (L below the free contiguous heap): the array is allocated and zero-filled, `readFully`
   throws `EOFException`, `processSmallMessage` logs ERROR `"… unexpected exception caught while deserializing a
   message"` with the stack, counts an error (`net/InboundMessageHandlers.java:247-256`) and continues. With flags 0 no
   failure response is sent to the forged `from` (`net/InboundSink.java:81-91`). The array is garbage at once, so
   nothing accumulates.

### 2.2 Protection map (fixed before readings)

| Domain | Allocation and owner; release | Local contract (C) | Counter (K) | Scope and multiplicity | Lifetime | At the limit |
|---|---|---|---|---|---|---|
| **D1 declared-length array (claimed)** | `new byte[L]` at `ByteBufferUtil.java:449`, local to `ReadResponse` deserialization on a `Messaging-EventLoop` thread; garbage when `EOFException` unwinds | **none**: only `L ≥ 0` (`:385-386`); implicit bounds are the `int` range and the JVM array limit | none counts L | one array per message (the first field fails the parse); k = 1 message per run | allocation + zero-fill (≈ 0.1–0.5 s for 1.9 GiB), then garbage | JVM refuses it → OOM → `kill -9` |
| D2 message size | `inferMessageSize` total | `internode_max_message_size` 128 MiB per message (`Message.java:817-818`) | wire size (16 B) | per message | — | `OversizedMessageException`; covers wire bytes only |
| D3 receive reserves | `acquireCapacity` (`InboundMessageHandler.java:140`) | 4 MiB per connection, 128 MiB per endpoint, 512 MiB global (`Config.java:256-261`; documented as on-wire size, `cassandra.yaml:1370-1372`) | wire size (16 B) | per connection / peer / node | until processed | throttle; covers wire bytes only |
| D4 frame | `FrameDecoderCrc` payload | < 2¹⁷ B per frame (`net/FrameEncoderCrc.java:71-72`) | frame bytes | per frame | — | covers bytes only |
| D5 `max_value_size` | `AbstractType.read:594` | 256 MiB per value (`Config.java:310`) | — | value reads through `AbstractType.read` | — | not on this path (§1.3) |
| D6 admission | handshake and authenticator | `AllowAllInternodeAuthenticator`, encryption none | — | any host reaching 7000 | — | not a memory control: admits the forged peer |
| D7 error handling | `OnOutOfMemoryError=kill -9 %p`; `JVMStabilityInspector` | not a control: turns one refused allocation into loss of the node | — | per node | — | — |
| D8 netty buffers (not claimed) | frame and cumulation buffers | `MaxDirectMemorySize` | — | per connection | ≤ one 26-byte frame | not claimed |

Aliases: none (the array is never published; the dump at OOM should show no holder, §2.6).

### 2.3 Configuration and budget audit (shipped defaults on `pc82`)

| Setting | Class | Value (resolved) and source |
|---|---|---|
| `listen_address`, `seed_provider.seeds` | **bring-up** (environment) | `10.10.1.2`, `"10.10.1.2:7000"` (shipped `localhost`, `"127.0.0.1:7000"`; `cassandra.yaml:981`, `:706`). Everything else in `conf/` is shipped, `cluster_name` included |
| `storage_port` | default | 7000 (`cassandra.yaml:960`) |
| internode authenticator | default (security, not capacity) | `AllowAllInternodeAuthenticator` (`DatabaseDescriptor.java:179`) |
| `server_encryption_options.internode_encryption`, `optional` | default | `none`, `true` (`cassandra.yaml:1648-1651`) |
| `storage_compatibility_mode` | default | `CASSANDRA_4` (`cassandra.yaml:2320`) → messaging `current_version` 12 (`MessagingService.java:257`); accepted range 12–12 (`:269`) |
| `internode_max_message_size` | default (absent) | min(receive, send endpoint reserves) = **128 MiB** (`DatabaseDescriptor.java:990-997`) |
| `internode_application_receive_queue_capacity` / `_reserve_endpoint_capacity` / `_reserve_global_capacity` | default | 4 MiB / 128 MiB / 512 MiB (`Config.java:256-261`) |
| `max_value_size` | default | 256 MiB (`Config.java:310`); not on this path |
| `internode_timeout` | default | true (`Config.java:170`): the sender's created-at is used, overridden when > 15 min off (`Message.java:950-954`) |
| internode event loops | default | `-Dcassandra.internode-event-threads` unset → available processors = 40 (`net/SocketFactory.java:86`, `:192`) |
| `LARGE_MESSAGE_THRESHOLD` | default | 65,536 − 10 B (`OutboundConnections.java:69-70`; `CassandraRelevantProperties.java:388`) |
| GC | shipped `jvm11-server.options` | G1 (`:63`), `G1HeapRegionSize=16m` (`:66`), `G1NewSizePercent=50` (`:70`), `MaxGCPauseMillis=300` (`:79`), `InitiatingHeapOccupancyPercent=70` (`:84`); `-XX:+AlwaysPreTouch` (`jvm-server.options:128`); `-ea` (`:109`) |
| OOM handling | shipped | `-XX:+HeapDumpOnOutOfMemoryError` (`jvm-server.options:120`), `-XX:HeapDumpPath=$CASSANDRA_HEAPDUMP_DIR/…` (`cassandra-env.sh:200`), `-XX:OnOutOfMemoryError="kill -9 %p"` (`cassandra-env.sh:209`) |
| GC log | shipped | `-Xlog:gc=info,heap*=trace,age*=debug,safepoint=info,promotion*=trace:file=${CASSANDRA_LOG_DIR}/gc.log…` (`cassandra-env.sh:79-84`) |
| **Heap (budget)** | per arm | `MAX_HEAP_SIZE` env → `-Xms = -Xmx` (`cassandra-env.sh:131-151`). Levels in §2.5 |
| `MaxDirectMemorySize` | budget, not claimed | unset → resolved by `cassandra-env.sh` from RAM: **15,872 MiB** on `pc82` (record from `VM.flags`) |
| Instrumentation (all arms alike unless stated) | instrumentation | `CASSANDRA_LOG_DIR=$R/logs`, `CASSANDRA_HEAPDUMP_DIR=$R`; `JVM_EXTRA_OPTS=-XX:-HeapDumpOnOutOfMemoryError` at heaps > 2 GiB (disk; it changes nothing before the allocation); JFR started with `jcmd` in the arms listed in §2.6 |
| Intervention property | intervention arms only | `JVM_EXTRA_OPTS=-Dcassandra.u18.cap_declared_length=true` on the separate patched build (§2.8) |

**Shipped default heap on `pc82`** (x86_64, 40 cores, 125 GiB RAM, JDK 11.0.33). `cassandra.in.sh:152-162` loads only
lines starting with `-` from `jvm-server.options` and `jvm11-server.options`. `UseConcMarkSweepGC` appears there only
commented (`jvm11-server.options:41`), so `USING_CMS` ≠ 0 (`cassandra-env.sh:99-100`) and `heap_limit = 31744`
(`:53-57`). `free -m` reports ≈ 128,000 MiB, so ½ RAM ≈ 64,000 MiB > 31,744. The node therefore resolves **`-Xms31744M
-Xmx31744M`** and **`-XX:MaxDirectMemorySize=15872M`** (`:60-63`, `:131-134`, `:150-158`). This matches U2's 3-b record on
the same node class. Stage 2 records `free -m` and `jcmd VM.flags`. With `AlwaysPreTouch` the 31 GiB heap is touched at
start (fits in 125 GiB).

**V6.** No capacity constraint is changed in any test arm. The only yaml changes are the two bring-up settings.

**V7 argument (written before readings).** The standing rule accepts heaps ≥ 512 MiB without review; **2 GiB** is the ideal
budget and is what `cassandra-env.sh` resolves for a 4 GiB node. **31,744 MiB** is what it resolves on this very node,
i.e. the shipped deployment, and the largest budget tried. **8 GiB** is a common explicit `MAX_HEAP_SIZE`. Direct memory
is not involved (heap array). No container limit is a budget: the optional `systemd-run --user --scope -p
MemorySwapMax=0` wrapper (as B28) is a guard only. Endpoint rule: **owner ruling 2026-12-06**
([`hadoop/node-requirements.md`](../../../hadoop/node-requirements.md) line 49): "A single allocation the JVM refuses counts
as an OOM endpoint (U3): both flavours, labelled — `Requested array size exceeds VM limit` (any heap) and `Java heap space`
for one oversized request." The ruling was made for Hadoop; applying it to Cassandra is an open owner call (§2.9). The
`Java heap space` flavour at 2 GiB meets V7 by the standing rule on its own.

### 2.4 Ceiling arithmetic

- **C (contract) for D1:** none. Implicit per-message bound: one array of L ≤ 2³¹ − 1 (the vint is read into an `int`);
  above 2,147,483,645 the JVM refuses it outright.
- **K:** the message is 16 bytes (`inferMessageSize`), the frame 26 bytes, the whole connection 45 bytes (19-byte
  Initiate + 26-byte frame). U/K = 2,147,483,647 / 16 ≈ 1.3 × 10⁸.
- **Multiplicity:** one array per message (the parse ends at the first field), transient. k = 1 in every V arm. The
  optional arm O-multi (§2.5) is the only one with k > 1.
- **Baseline B:** live heap after a full GC on an idle node with the forged connection open, measured in R0
  (`jcmd <pid> GC.class_histogram` forces the full GC; `jcmd <pid> GC.heap_info` read right after). Expected 100–300 MiB
  at 2 GiB, i.e. 7–19 regions of 16 MiB.
- **Prediction per budget** (16 MiB regions; L_VM = 2,147,483,647; L_H = 2,040,109,465 → 122 regions):

  | Heap H (regions) | T-VM (L_VM) | T-heap (L_H) |
  |---|---|---|
  | 2,048 MiB (128) | OOM `Requested array size exceeds VM limit`, no GC before it; kill | OOM `Java heap space` after `Pause Full (G1 Humongous Allocation)`: needs 122 free contiguous regions with ≥ 7 live; kill |
  | 2,304 MiB (144) | — | boundary side: survives if 122 + ⌈B/16 MiB⌉ + fragmentation ≤ 144 (B ≤ ≈ 300 MiB with contiguous compaction); otherwise OOM |
  | 2,560 / 3,072 / 4,096 MiB | — | predicted survive: allocated, `EOFException`, node up |
  | 8,192 MiB | OOM VM limit; kill | — |
  | 31,744 MiB (shipped) | OOM VM limit; kill | survive (allocated, `EOFException`) |

  Predicted heap-space boundary: **H\* ≈ 16 MiB × (122 + ⌈B/16 MiB⌉ + f)**, where f counts regions lost to G1's parallel
  full-GC compaction (each worker compacts into its own regions). Expected H\* in (2,048, 2,560] MiB. Stage 2 recomputes
  it from the B measured in R0 before the ladder (§2.5 phase E).
- **Matched control C-768:** L = 805,306,368 (768 MiB, 48 regions) at 2,048 MiB: 48 + 19 ≤ 128 even at the high end of B,
  so the allocation succeeds (U measured by JFR, §2.6) and fails harmlessly; ≈ 0.37 × the heap, inside the 30 % margin
  of the "nearest surviving control" idea.

### 2.5 Workload, environment and procedure

**Node.** `pc82` only (`node1.jason92-326665`, x86_64, 40 cores, 125 GiB RAM, `/mydata` 715 GiB, LAN IP **10.10.1.2**;
root `HANDOFF.md` node table). The forged peer, the victim probe and the instruments run on the same node. The peer
connects to **10.10.1.2:7000**; its socket source address is 10.10.1.2, while the `from` it claims is
**192.0.2.86:7000** (TEST-NET-1, RFC 5737: never a real host; the same fixed `from` in every run, so each JVM creates
exactly one forged-peer handler set, OC-739's holder, and it stays small).

**Lock and preflight.** `mkdir /mydata/s4/NODE-LOCK` with an `owner` file (`U18 stage 2, <session>, <start EST>`). If it
is held, poll every 60 s for ≤ 60 min, then stop and report `blocked`. Record the driver's PID in
`/mydata/s4/DRIVER-u18.pid`. Preflight before every run: no `CassandraDaemon` process (`ps -u $(id -un) -o pid=,args=`
filtered with `awk`, as `HANDOFF.md` advises); ports 7000, 7199, 9042 free (`ss -ltn`); `/mydata` free ≥ 60 GiB;
`MemAvailable` ≥ 40 GiB. Record `uname -a`, `java -version`, `free -m`, `nproc`, `swapon --show`, the md5 of the base
jar, and `pc82:/mydata/s4/` contents. Never touch other cases' folders.

**Layout (run root `/mydata/s4/u18/`, owned by the user; never modify `/mydata/s4/cassandra-base`):**
- `cassandra/` = `cp -a /mydata/s4/cassandra-base` (stock jar `build/apache-cassandra-5.0.9-SNAPSHOT.jar`). In its
  `conf/cassandra.yaml` set only `listen_address: 10.10.1.2` and `seeds: "10.10.1.2:7000"`; save `diff -u` against the
  base yaml as `yaml.diff` and the md5 of every `conf/` file.
- `cassandra-iv/` = the patched build (§2.8).
- `harness/`, `runs/<run-id>/`.
- Every run starts clean: `rm -rf <build>/data` and a fresh `runs/<run-id>/` (logs, dump and JFR go there).

**Start (per run).** `cd <build>; env MAX_HEAP_SIZE=<H> CASSANDRA_LOG_DIR=$R/logs CASSANDRA_HEAPDUMP_DIR=$R
JVM_EXTRA_OPTS="<extra>" setsid nohup bash -c 'bin/cassandra -f > $R/stdout.log 2>&1; echo "exit=$? $(date +%s%3N)" >
$R/exit.txt' < /dev/null &` (optionally inside `systemd-run --user --scope -p MemorySwapMax=0`, as B28's `run.sh`).
Wait ≤ 300 s for `Starting listening for CQL clients` in `stdout.log` (31,744 MiB with `AlwaysPreTouch` takes longer).
Then record `jcmd <pid> VM.flags` and `VM.command_line` (`MaxHeapSize`, `MaxDirectMemorySize`, `G1HeapRegionSize`,
`OnOutOfMemoryError`, `HeapDumpOnOutOfMemoryError`).

**Forged-peer client `harness/u18peer.py`** (Python 3 standard library only: `socket`, `struct`, `zlib`, `ipaddress`,
`time`, `argparse`; run with `python3 -I`). Byte layouts, all from the pinned source:

*A. `Initiate`, client → server, 19 bytes* (`net/HandshakeProtocol.java:107-139` encode, `:141-188` decode):

| Offset | Bytes | Field | Value used | Source |
|---|---|---|---|---|
| 0 | 4 | `PROTOCOL_MAGIC`, big-endian int | `CA 55 2D FA` | `net/Message.java:413`; `HandshakeProtocol.java:128`, `:150` |
| 4 | 4 | flags, big-endian int | `0x0C0C0C12` → `0C 0C 0C 12` | `:107-121`, `:151-171` |
| | | bits 0–1: connection type | 2 = `SMALL_MESSAGES` | `net/ConnectionType.java:28`, `:41-46`; decode `:169-171` |
| | | bit 2 / bit 4: framing id low / high bit | 0 / 1 → framing 2 = `CRC` | `:116`, `:164-165`; `net/OutboundConnectionSettings.java:50-75` |
| | | bit 3: streaming | 0 | `:112-113`, `:167` |
| | | bits 8–15: legacy version (must be ≥ 12) | 12 | `:117`, `:154-155` |
| | | bits 16–23 / 24–31: min / max messaging version | 12 / 12 | `:118-119`, `:157-162` |
| 8 | 1 | address size (IPv4 + port) | `06` | `locator/InetAddressAndPort.java:399-405`, `:407-425` |
| 9 | 4 | forged `from` address | `C0 00 02 56` (192.0.2.86) | `HandshakeProtocol.java:130`, `:173` |
| 13 | 2 | `from` port, big-endian | `1B 58` (7000) | as above |
| 15 | 4 | CRC32 of bytes 0–14, big-endian | `7D 9F 07 0F` | `:131`, `:175-178` |

CRC32 here and in the frame trailer is `java.util.zip.CRC32` seeded with the four bytes `FA 2D 55 CA` (`net/Crc.java:38`,
`:48-54`, `:63-79`), i.e. Python `zlib.crc32(b'\xfa\x2d\x55\xca' + data)`. With min = max = 12 the server picks
`use = max(accept.min, min(accept.max, 12)) = 12` whether the node runs at version 12 or 13
(`InboundConnectionInitiator.java:338`).

*B. `Accept`, server → client, 12 bytes* (`HandshakeProtocol.java:238-246`, sent at `InboundConnectionInitiator.java:339-344`
before the version checks): `max` (BE int), `use` (BE int), CRC32-seeded of those 8 bytes (BE). Expected at the shipped
yaml: `00 00 00 0C 00 00 00 0C 26 F5 67 3A`. The client reads exactly 12 bytes (timeout 10 s), checks the CRC, and requires
`use == 12` (else the run is `invalid`; record it). There is **no third handshake message**: after the Accept the server
installs the messaging pipeline and removes the handshake handler (`:468-526`). The client then sleeps 200 ms (the frame
decoder is activated when the message handler is added, `net/AbstractMessageHandler.java:206-210`) and sends frames.

*C. CRC frame, self-contained* (`net/FrameEncoderCrc.java:48-96`; `net/FrameDecoderCrc.java:30-55`, `:72-146`):

| Offset | Bytes | Field | Encoding |
|---|---|---|---|
| 0 | 3 | `header3b` = payload length n (bits 0–16) \| `1 << 17` (self-contained); bits 18–23 zero | little-endian (`put3b`, `FrameEncoderCrc.java:58-63`) |
| 3 | 3 | CRC24 of `header3b` over its 3 bytes, least significant first (`Crc.crc24(header3b, 3)`, init `0x875060`, poly `0x1974F0B`, `net/Crc.java:81-135`) | little-endian |
| 6 | n | payload: one whole message (n < 2¹⁷) | — |
| 6+n | 4 | CRC32 (seeded `FA 2D 55 CA`) of the payload | **little-endian** (`FrameEncoderCrc.java:81-86`; decoder `FrameDecoderCrc.java:135-140`) |

A bad header CRC closes the connection (`InboundMessageHandler.java:227-233`); a bad payload CRC drops the frame and
counts `CorruptFramesRecovered` (`:234-239`). Either marks the run `invalid` (harness bug).

*D. Message* (`Message.java:699-727` layout, `:864-874` serialize, `:830-857` extract, `:777-820` size):

| Field | Encoding | Value used |
|---|---|---|
| id | unsigned vint | 1, 2, 3, … per connection |
| created-at | 4-byte big-endian int | `int(time.time() * 1000) & 0xFFFFFFFF` (same host, same clock) |
| expiresIn (ms) | unsigned vint | 10000 → `A7 10` |
| verb | unsigned vint | 63 (`READ_RSP`) → `3F` |
| flags | unsigned vint | 0 → `00` (no `CALL_BACK_ON_FAILURE`, so no reply goes to the forged `from`) |
| params count | unsigned vint | 0 → `00` |
| payload size | unsigned vint | the exact payload length P (`inferMessageSize` adds it, `:810-813`; `processSmallMessage` caps the input at it) |
| payload | P bytes | below |

Unsigned vint (`utils/vint/VIntCoding.java:92-110` read, `:287-293`, `:303-327` write): big-endian; the number of leading
1-bits of the first byte is the number of extra bytes. A value v < 2⁷ is one byte; otherwise s = the smallest byte count
in 2…8 with v < 2^(7s), first byte = `((0xFF << (9 - s)) & 0xFF) | (v >> (8 (s - 1)))`, followed by the low `s - 1` bytes of
v. Examples: 10000 → `A7 10`; 16 → `10`; 67,108,864 → `E4 00 00 00`; 805,306,368 → `F0 30 00 00 00`;
2,040,109,465 → `F0 79 99 99 99`; 2,147,483,647 → `F0 7F FF FF FF`.

*E. `READ_RSP` payloads* (`db/ReadResponse.java:324-340`; first field `readWithVIntLength`, `:327`):

| Kind | Payload | P | Server outcome |
|---|---|---|---|
| **W** (well-formed `DigestResponse`) | vint 16 + 16 digest bytes (`00 01 … 0F`) | 17 | digest non-empty → `DigestResponse` (`:328-329`); dispatched; `ResponseVerbHandler` finds no callback and returns; `ProcessedCount` + 1 |
| **T-VM** | `F0 7F FF FF FF` (L = 2,147,483,647) | 5 | `new byte[2147483647]` → VM-limit OOM |
| **T-heap** | `F0 79 99 99 99` (L = 2,040,109,465 = 1.90 GiB) | 5 | `Java heap space` at heaps below H\*; above H\*, allocated, then `EOFException` |
| **C-768** | `F0 30 00 00 00` (L = 805,306,368) | 5 | allocated, then `EOFException`; ERROR logged; node up |
| **C-64** (R0 only) | `E4 00 00 00` (L = 67,108,864) | 4 | as C-768 |

*F. Test vectors* (id 1, created-at `0x12345678`, expiresIn 10000). They were computed with the reference functions below
and decoded by an independent Java port of the decoder logic (`HandshakeProtocol` bit fields, `FrameDecoderCrc` header
and payload CRCs, `VIntCoding.readUnsignedVInt`): every CRC matched and the declared lengths read back.
- Initiate: `ca552dfa0c0c0c1206c00002561b587d9f070f`
- Accept(12, 12): `0000000c0000000c26f5673a`
- W frame (38 B): `1c00027b5a440112345678a7103f00001110000102030405060708090a0b0c0d0e0f43970fab`
- T-VM frame (26 B): `100002c60b1f0112345678a7103f000005f07fffffff06e7ca16`
- T-heap frame (26 B): `100002c60b1f0112345678a7103f000005f07999999904078de8`
- C-768 frame (26 B): `100002c60b1f0112345678a7103f000005f0300000007f8903d5`
- C-64 frame (25 B): `0f0002ffc7270112345678a7103f000004e4000000ece7d2aa`

Reference functions (stage 2 copies them into `u18peer.py`; **self-test S0**, offline: `u18peer.py --selftest` must
reproduce every vector above byte for byte before any node run):

```python
import struct, zlib, ipaddress
SEED = b'\xfa\x2d\x55\xca'
def crc32s(b): return zlib.crc32(SEED + b) & 0xffffffff
def crc24(v, n=3):
    crc = 0x875060
    for _ in range(n):
        crc ^= (v & 0xff) << 16; v >>= 8
        for _ in range(8):
            crc <<= 1
            if crc & 0x1000000: crc ^= 0x1974F0B
    return crc & 0xffffff
def uvint(v):
    if v < 0x80: return bytes([v])
    for s in range(2, 9):
        if v < (1 << (7 * s)): break
    else: return b'\xff' + v.to_bytes(8, 'big')
    return bytes([((0xff << (9 - s)) & 0xff) | (v >> (8 * (s - 1)))]) + (v & ((1 << (8 * (s - 1))) - 1)).to_bytes(s - 1, 'big')
def initiate(ip='192.0.2.86', port=7000, vmin=12, vmax=12, ctype=2, framing=2):
    flags = ctype | ((framing & 1) << 2) | ((framing & 2) << 3) | (vmin << 8) | (vmin << 16) | (vmax << 24)
    a = ipaddress.ip_address(ip).packed
    b = struct.pack('>II', 0xCA552DFA, flags) + bytes([len(a) + 2]) + a + struct.pack('>H', port)
    return b + struct.pack('>I', crc32s(b))
def message(mid, created_ms, payload, verb=63, expires_ms=10000):
    return (uvint(mid) + struct.pack('>I', created_ms & 0xffffffff) + uvint(expires_ms) + uvint(verb)
            + uvint(0) + uvint(0) + uvint(len(payload)) + payload)
def frame(payload):
    h3 = len(payload) | (1 << 17)
    return h3.to_bytes(3, 'little') + crc24(h3).to_bytes(3, 'little') + payload + struct.pack('<I', crc32s(payload))
```

*G. Client modes and output.* `u18peer.py --host 10.10.1.2 --port 7000 --from 192.0.2.86:7000 --pre-w N --kind
{none,W,VM,HEAP,C768,C64} [--post-w M --post-delay-s 3] [--hold-s 60] [--conns k] [--hex]`. Per connection: connect →
send Initiate → read and check Accept → sleep 0.2 s → N W frames, 100 ms apart → **pause; the driver checks S1/S2 (below)
and signals the client through a flag file** → one payload frame of `--kind` → optionally M W frames after
`--post-delay-s` → read the socket until EOF/RST or `--hold-s`. One message per frame; ids increase. Every line carries
the epoch ms: `HANDSHAKE_OK use= max= t=`, `SENT kind= id= L= bytes= t=` (the payload's send time is **t_send**),
`PEER_CLOSED reason= t=`, `FINAL`. `--hex` prints every frame. `--conns k` (O-multi only) opens k connections, completes
every handshake and the W self-test, then sends the k payload frames back to back.

**Self-test (every run; a test arm counts only if it passes).**
- **S0** (once, offline): the test vectors (F).
- **S1** (handshake): `HANDSHAKE_OK use=12`, and `logs/system.log` has the INFO line `… messaging connection established,
  version = 12, framing = CRC, …` naming `192.0.2.86:7000`.
- **S2** (well-formed messages parsed): after the N = 3 pre-W frames, JMX
  `org.apache.cassandra.metrics:type=InboundConnection,scope=192.0.2.86_7000,name=ProcessedCount` = 3 (and
  `ReceivedCount` = 3, `ErrorCount` = 0, `CorruptFramesRecovered`/`Unrecovered` = 0). Read with B28's
  [`Jmx.java`](../tracing_stage_queue_limit--traced-16MiB-query-text-backlog/harness/Jmx.java) (`java -cp $H Jmx 7199 get …`);
  confirm the scope spelling once with `query "org.apache.cassandra.metrics:type=InboundConnection,*"`.
  `SELECT * FROM system_views.internode_inbound` (`db/virtual/InternodeInboundTable.java`) is an equivalent read if
  `cqlsh` works.
- **S3** (R0 only; path attribution): one C-64 frame → `ErrorCount` = 1, and `system.log` has ERROR `… unexpected exception
  caught while deserializing a message` with `java.io.EOFException` and frames `ByteBufferUtil.read` ←
  `ByteBufferUtil.readWithVIntLength` ← `ReadResponse$Serializer.deserialize(ReadResponse.java:327)` ←
  `Message$Serializer.deserialize` ← `InboundMessageHandler.processSmallMessage`. JFR shows one
  `jdk.ObjectAllocationOutsideTLAB` of 67,108,880 B (L + 16) with top frame `ByteBufferUtil.read`. The node stays up and
  S2 passes again after it.

If S1 or S2 fails, no payload is sent and the run is `invalid` (fix the harness, rerun; §2.7). If S3 fails in R0, the case
stops as `blocked (path)`.

**Victim probe `harness/u18probe.py`** (Python 3 stdlib; the "other users"): native protocol v4 to 127.0.0.1:9042
(`rpc_address` stays `localhost`). Frames have a 9-byte header (`0x04`, flags 0, int16 stream, opcode, int32 length).
STARTUP (`0x01`, string map `{CQL_VERSION: 3.0.0}`) → READY (`0x02`); then every 500 ms QUERY (`0x07`, long string
`SELECT release_version FROM system.local`, consistency ONE `0x0001`, flags `0x00`) → RESULT (`0x08`). On failure it
reconnects every 1 s. Log: epoch ms, latency, outcome. It starts 20 s before the peer and stops 30 s after the endpoint
or the hold.

**Per-run sequence.** Lock held → preflight → clean start (above) → `VM.flags` → probe on → (JFR arms: `jcmd <pid>
JFR.start name=u18 settings=profile filename=$R/u18.jfr`) → 20 s idle → peer: handshake, 3 pre-W → driver checks S1/S2 →
payload → watch the PID every 50 ms (`kill -0`) for the hold (60 s) or until death → survivors: post-W ×3 after 3 s
(`ProcessedCount` must reach 6) → JFR arms: `jcmd <pid> JFR.dump name=u18` → probe off → stop the daemon by PID (SIGTERM,
then SIGKILL after 30 s) → collect → classify. Classification: **`OOM-VM`** / **`OOM-heap`** (`stdout.log` matches
`OutOfMemoryError: Requested array size exceeds VM limit` or `OutOfMemoryError: Java heap space`, in either the
`java.lang…` or the `# java.lang…` form; never match the JVM option echo, a B19 lesson), plus the JVM gone and
`exit.txt` = 137; **`alive`**; **`invalid`** (S1/S2 failed, corrupt-frame counters > 0, the daemon did not start, port
busy); **`other`** (anything else; describe it).

**Order of runs** (stock build unless I; heap in MiB):

| Phase | Runs | Arms |
|---|---|---|
| A | — | lock, preflight, layout, conf edit, start the patched build in the background (§2.8), copy the harness, S0 |
| B | 1 | **R0** (2,048; JFR on; not a reading): S1, S2, S3, B (histogram-forced full GC then `GC.heap_info`), probe check. Gate for everything below |
| C | 18 | at 2,048, round-robin × 3: **T-VM**, **T-heap**, **C-W**, **C-768**, **I-VM**, **I-heap** (dumps on, shipped flag) |
| D | 4 | **T-VM-def** × 3 at 31,744 (shipped default heap; `-XX:-HeapDumpOnOutOfMemoryError`); **T-VM-8G** × 1 at 8,192 (same flag) |
| E | ≤ 8 | **T-heap ladder** (dumps off, JFR on): first recompute H\* from R0's B; then 2,304 → 2,560 → 3,072 → 4,096, stopping at the first survivor; one bisection step between the last failing and the first surviving heap (multiple of 16 MiB); then 2 more runs at the largest failing heap if it is above 2,048. Plus **T-heap-def** × 1 at 31,744 (predicted survive) |
| F (optional, drop first) | ≤ 2 | **I-P0** × 1: patched build **without** the property, T-VM payload, 2,048 (it must reproduce OOM-VM); **O-multi** × 1 at 31,744: k = 17 connections, each one T-heap payload, sent back to back (17 × 122 = 2,074 regions > 1,984; exploratory, not counted for V1–V7) |

Disk: dumps only at 2,048 MiB (≤ 9 × ≤ 2 GiB, transient: analyse then delete, keeping size, sha256 prefix and findings);
JFR files ≤ 50 MiB each; run logs ≤ 100 MiB in all. Stop the queue if `/mydata` free < 60 GiB.

### 2.6 Instruments (U independent of K)

| What | How | When | Independent of K? |
|---|---|---|---|
| **Endpoint** | `stdout.log` OOM banner (with HotSpot's `Executing /bin/sh -c "kill -9 <pid>"`), `exit.txt` (137), PID gone (50 ms poll), `system.log` without a shutdown sequence; **t_death − t_send** from the client line and the poll | every run | — |
| **U, the allocation itself** | JFR `jdk.ObjectAllocationOutsideTLAB` (settings `profile`): `allocationSize` = L + 16, `objectClass` `byte[]`, thread `Messaging-EventLoop-*`, top frames `ByteBufferUtil.read` ← `readWithVIntLength` ← `ReadResponse$Serializer.deserialize`. Read with a single-file `harness/JfrAlloc.java` (`jdk.jfr.consumer.RecordingFile`, JDK 11 has no `jfr` tool): events ≥ 1 MiB with size, class, thread and 8 frames | R0, C-768, I arms, T-heap ladder survivors (in the arms that die the recording is lost) | yes |
| **U at OOM** | 2,048 MiB T arms: heap dump → [`hprof_oome_thread.py`](../native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed/harness/hprof_oome_thread.py) (the OOM thread's stack: predicted `ByteBufferUtil.read(ByteBufferUtil.java:449)` ← `readWithVIntLength(:388)` ← `ReadResponse$Serializer.deserialize(ReadResponse.java:327)` ← `Message$Serializer.deserialize(Message.java:761)` ← `InboundMessageHandler.processSmallMessage(InboundMessageHandler.java:166)` ← `processOneContainedMessage(:149)` ← `AbstractMessageHandler.processFrameOfContainedMessages(:240)`) and [`hprofhist.py`](../native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed/harness/hprofhist.py) (used heap, largest `byte[]`: no array of L exists; heap ≈ B for the heap-space flavour) | T-VM, T-heap at 2,048 | yes |
| **GC** | the shipped `gc.log` (`Pause Full (G1 Humongous Allocation)` before `Java heap space`; none before the VM-limit flavour); `jcmd GC.heap_info` after a histogram-forced full GC (B) | every run / R0 | yes |
| **K** | per-peer JMX `InboundConnection,scope=192.0.2.86_7000`: `ReceivedBytes`, `ReceivedCount`, `ProcessedCount`, `ErrorCount`, `ErrorBytes`, `CorruptFrames*`; client byte counts (45 B per connection for one payload) | before and after the payload (survivors) | the counted side |
| **Service ("other users")** | `u18probe.py`: success rate, p50/p99 latency, first failure after t_send | every run | — |
| **Path (survivors)** | `system.log` ERROR with the `EOFException` stack through `ReadResponse.java:327` (stock) or the `U18 diagnostic: declared length …` message (I arms) | C-768, ladder survivors, I arms | — |

Sampling: the claimed event is a single allocation of < 1 s, so per-event recording (JFR, dump, log) is used rather
than polling. JMX reads before and after the payload, plus the 500 ms probe, are not intrusive. The only forced GC is
R0's histogram, taken before any payload.

### 2.7 Predicted response, outcome rows and stopping budget

| Arm (heap) | Runs | Predicted endpoint | Predicted readings |
|---|---|---|---|
| **T-VM** (2,048) | 3 | **OOM-VM 3/3**, node killed ≤ 30 s after t_send (dump time included) | banner `Requested array size exceeds VM limit`; no GC between t_send and death; dump OOM thread = the stack of §2.6; no `byte[]` ≥ 1 GiB; probe fails from death on |
| **T-heap** (2,048) | 3 | **OOM-heap 3/3** ≤ 30 s | `Pause Full (G1 Humongous Allocation)` (1–2) then banner `Java heap space`; dump heap ≈ B; same stack |
| **C-W** (2,048) | 3 | **alive 3/3** | `ProcessedCount` = 6 (3 pre + the 3 W of the arm), `ErrorCount` 0; heap flat; probe ≥ 99 % |
| **C-768** (2,048) | 3 | **alive 3/3** | JFR: one 805,306,384 B `byte[]` at `ByteBufferUtil.read` (U = 768 MiB vs K = 16 B); ERROR `EOFException` at `ReadResponse.java:327`; `ErrorCount` 1; post-W processed (6); probe ≥ 99 % |
| **I-VM** (2,048, patched, property on) | 3 | **alive 3/3** | ERROR with `java.io.EOFException: U18 diagnostic: declared length 2147483647 exceeds the 0 bytes remaining`; no JFR event ≥ 1 MiB at `ByteBufferUtil.read`; post-W processed (6) |
| **I-heap** (2,048, patched) | 3 | **alive 3/3** | as I-VM with 2040109465 |
| **T-VM-def** (31,744) | 3 | **OOM-VM 3/3** ≤ 5 s (no dump) | banner, exit 137; probe fails |
| **T-VM-8G** (8,192) | 1 | OOM-VM | as above |
| **T-heap ladder** (2,304 → 4,096) | ≤ 8 | OOM-heap up to H\*, alive above | survivors: JFR event of 2,040,109,481 B, `EOFException` logged |
| **T-heap-def** (31,744) | 1 | alive | as ladder survivors |
| I-P0 (optional) | 1 | OOM-VM | the patched build is stock without the property |
| O-multi (optional) | 1 | uncertain (OOM-heap if ≥ 17 allocations overlap; else alive) | exploratory |

**Outcome rows.**

| # | Observation | Reading |
|---|---|---|
| O1 | T arm: OOM banner of the arm's flavour, exit 137, dump stack through `ReadResponse.java:327` (2 GiB) | mechanism confirmed; endpoint OOM (VM limit or Java heap space) + node loss |
| O2 | T-VM: no OOM, `EOFException` logged after an allocation (JFR) | mechanism refuted for that flavour (the JVM accepted a 2³¹ − 1 array): record `VM.flags` |
| O3 | T-heap at 2,048: no OOM, allocation logged | boundary below the prediction: record B and fragmentation; report the largest failing heap (if none ≥ 2,048, the heap-space flavour is a false positive at V7, the VM-limit flavour stands alone) |
| O4 | OOM thrown but the process stays up (no kill) | record `JVMStabilityInspector` lines (`OutOfMemory error letting the JVM handle the error`, `Force heap space OutOfMemoryError`) and whether the node dies later; the OOM endpoint stands |
| O5 | first OOM on a thread other than `Messaging-EventLoop-*` | record the thread; check that S2 passed and that the payload was sent |
| O6 | S1/S2 fail, corrupt frames, handshake closed | `invalid`: fix the harness, rerun |
| O7 | a control (C-W, C-768) or an I arm reaches OOM | attribution fails: retry unless explained by a recorded harness error |

**Stopping budget.** Per run: the endpoint, or the 60 s hold after t_send (+ post-W and 30 s probe tail); daemon start
≤ 300 s; ≤ 6 min wall per run. A run classed `invalid` or `other` is rerun once; a second failure of the same arm slot is
reported, not retried. Whole stage 2: ≤ 45 runs, ≤ 4 h of node time (≈ 2 min per 2 GiB run, ≈ 3 min per 31 GiB run, plus
≈ 15 min for the patched build). No escalation after an OOM beyond the listed ladder. Drop order if short of time: (1)
O-multi, I-P0; (2) the two repeats at the largest failing ladder heap; (3) T-heap-def; (4) T-VM-8G. Phases B, C and
T-VM-def are never dropped; if they cannot all run, the verdict is `retry`.

**False positive or retry (playbook).**
- **True positive:** T-VM and/or T-heap at 2,048 MiB reach OOM 3/3 (O1), C-W and C-768 survive 3/3, I-VM and I-heap
  survive 3/3, S0–S3 passed, V1–V7 hold. The heap-space flavour alone suffices under the standing V7 rule; the VM-limit
  flavour, including T-VM-def at the shipped heap, counts under the 2026-12-06 ruling if the owner applies it to Cassandra.
- **False positive:** with S1–S3 passed and the payload proven parsed (C-768's JFR event and `EOFException`), neither T arm
  reaches OOM at 2,048 MiB (the JVM allocates both claims, O2 + O3).
- **Retry:** anything else: OOM in a control or I arm (O7), persistent `invalid`, or a T arm whose OOM cannot be
  attributed (O5 without the S2/payload evidence).

**Cleanup (end of stage 2).** Stop every process the runs started (daemon, peer, probe, JMX readers, background build);
check with `ps -u $(id -un) -o pid=,args=` filtered with `awk`; remove `/mydata/s4/DRIVER-u18.pid` and
`/mydata/s4/NODE-LOCK`. Trim `/mydata/s4/u18/` to `runs/*/` small logs (stdout, system/debug excerpts, gc logs, JFR
summaries, flags, client/probe logs, `exit.txt`) and `harness/`; delete `cassandra/`, `cassandra-iv/`, every `data/`, dump
and `.jfr`. Copy excerpts to this folder's `logs/`, the harness to `harness/`. Nothing is left running.

### 2.8 Controls and intervention

- **C-W (well-formed peer, V2):** the same forged peer, handshake and frame format, three more valid W messages instead of
  the payload. It shows that the forged connection is accepted and processed and that nothing about the peer alone
  harms the node.
- **C-768 (declared length under the limit, V2):** the same 16-byte message shape, L = 768 MiB at the same heap. The array
  is allocated (U measured by JFR) and released at the `EOFException`; the node stays up. It isolates the size of L
  relative to the free heap as the cause, with everything else equal (bytes on the wire, verb, path, counters).
- **Intervention I (bound the declared length by the bytes remaining, V4)**, patched build in a separate tree. The exact
  diff is saved as `harness/u18-iv.diff`. It was checked with `git apply --check` against the pinned file:

  ```diff
  --- a/src/java/org/apache/cassandra/utils/ByteBufferUtil.java
  +++ b/src/java/org/apache/cassandra/utils/ByteBufferUtil.java
  @@ -441,11 +441,19 @@
           in.skipBytesFully(skip);
       }
   
  +    // U18 diagnostic (intervention I, OC-86): refuse a declared length above the bytes left in an in-memory buffer
  +    private static final boolean U18_CAP = Boolean.getBoolean("cassandra.u18.cap_declared_length");
  +
       public static ByteBuffer read(DataInput in, int length) throws IOException
       {
           if (length == 0)
               return EMPTY_BYTE_BUFFER;
   
  +        if (U18_CAP && in instanceof org.apache.cassandra.io.util.DataInputBuffer
  +            && length > ((org.apache.cassandra.io.util.DataInputBuffer) in).available())
  +            throw new EOFException("U18 diagnostic: declared length " + length + " exceeds the "
  +                                   + ((org.apache.cassandra.io.util.DataInputBuffer) in).available() + " bytes remaining");
  +
           byte[] buff = new byte[length];
           in.readFully(buff);
           return ByteBuffer.wrap(buff);
  ```

  `DataInputBuffer.available()` is the buffer's remaining bytes (`io/util/DataInputBuffer.java:64-68`). On this path that
  is the rest of the message, because `processSmallMessage` limits the buffer to the message (`InboundMessageHandler.java:161-164`).
  A length above it can only end in `EOFException`, so the check changes nothing for well-formed input. The other
  `DataInputBuffer` users, such as `FileSegmentInputStream` for commit-log replay, behave the same way. The property
  defaults to false, so the patched build without it is stock (I-P0).
  **Build (stage 2, on `pc82`, as B28's `build.sh`):** `cp -a /mydata/s4/cassandra-base /mydata/s4/u18/cassandra-iv`;
  in it `git apply --recount harness/u18-iv.diff` (or `patch -p1`); `rm -f
  build/classes/main/org/apache/cassandra/utils/ByteBufferUtil*.class`; `ant jar > build-iv.log 2>&1` (never in
  `cassandra-base`). Apply the same two yaml bring-up edits. Check that `javap -p -c -classpath
  build/apache-cassandra-5.0.9-SNAPSHOT.jar org.apache.cassandra.utils.ByteBufferUtil | grep -c U18_CAP` ≥ 1 in the iv
  tree and 0 in `cassandra/`, and record both jar md5s. Fallback if the copy has no `src/` or `ant` fails (B19's A2):
  compile the patched `ByteBufferUtil.java` with `javac -g --release 11 -cp 'build/apache-cassandra-5.0.9-SNAPSHOT.jar:lib/*'`,
  `jar uf` the resulting `ByteBufferUtil*.class` into the iv jar, delete the stale copies under `build/classes/main`, and
  run the same `javap` check. Run with `JVM_EXTRA_OPTS=-Dcassandra.u18.cap_declared_length=true` (I arms); the original
  failure (T arms) runs on the unmodified `cassandra/`.
  **I prediction:** for T-VM and T-heap payloads, `readWithVIntLength` throws before the allocation. The ERROR is logged
  as in §2.1 step 7, `ErrorCount` + 1, no JFR event ≥ 1 MiB, and the node stays up. **Throughput check:** the post-W
  messages in the same run must be processed (`ProcessedCount` 6), and the probe stays ≥ 99 %. The fix does not stop
  legitimate work.
- **Classification by measurement (D1):** C = none; U = L (2³¹ − 1 refused, or 1.9 GiB refused at 2 GiB; 768 MiB
  allocated in C-768); K = 16 B of message (45 B on the connection) counted by D2/D3 → **unprotected accumulation
  (amplification)**, U/K ≈ 1.3 × 10⁸.
- **V mapping:** V1 = T-VM 3/3, T-heap 3/3 and T-VM-def 3/3; V2 = C-W 3/3, C-768 3/3; V3 = JFR allocation events (R0,
  C-768, ladder survivors) and dumps at OOM vs the per-peer counters; V4 = I-VM 3/3, I-heap 3/3 with post-W throughput;
  V5 = banner, `exit.txt`, dump OOM-thread stack, GC log; V6 = defaults (§2.3); V7 = 2,048 MiB up to the shipped 31,744 MiB
  (VM limit) and up to the measured H\* (heap space).

### 2.9 Threat model (stage 3-b note) and open owner calls

- **3-b:** privilege **network peer (no credentials)**. Network position: **a host that can open TCP to the node's
  `listen_address:7000`** (any LAN host, or anything a firewall lets through to the storage port). Reach: **alone**, one
  45-byte connection, no schema, no table, no gossip state. Blast radius: the node it connects to dies, for every client
  and every replica set it serves. It can be repeated against every node in turn: there is no state and no rate limit,
  and the restarted node accepts the same frame again. An operator sees only the INFO `messaging connection established`
  line naming the forged `from`, then the OOM banner.
- **Owner calls:** (1) whether the 2026-12-06 Hadoop ruling (a JVM-refused single allocation is an OOM endpoint, both
  flavours labelled) applies to Cassandra. B19 (2026-11-21) treated its VM-limit arm as diagnostic only. (2) The label: U
  (no control claims the allocation; chosen) or B, ordering gap (B19 T2's framing, if the internode reserves are read as
  meant to bound a message's memory).

`sha256 of §1–§2 at freeze: 7e85ff9bf3494e57b45e5543b8e6c58fea13fed1f7febbe2a652e71b62729e4f` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-07 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2: a fresh OOM-agent session (Claude Opus 5.5, subagent; session node `node0.jason92-330682`), 2026-12-07 23:23 –
2026-12-08 01:00 EST, on `pc82` only. Freeze hash re-computed at 23:23 EST: `7e85ff9b…29e4f`, **matches**. Node lock
`/mydata/s4/NODE-LOCK` taken at 23:24 (free) and released at 00:56 EST. 33 runs (R0 + 18 phase C + 4 phase D + 8 phase E
+ 2 phase F; 0 reruns: no run was `invalid` or `other`), 23:28 – 00:55 EST of node time (≈ 1 h 27 min).

### 3.0 Amendments (dated, each made before the readings it affects)

- **A1 (2026-12-08 00:00 EST) — phase E ladder direction (design §2.5 phase E, §2.7 O3).** T-heap survived at
  2,048 MiB in r1 and r2 (outcome row O3): R0 measured **B = 87.2 MiB (6 regions)**, so 2,048 MiB leaves exactly the
  122 regions L_H needs, and the frozen upward ladder (2,304 → 4,096 MiB, "stop at the first survivor") could only
  produce survivors. To report the **largest failing heap** that O3 asks for, phase E was run **downward** at the same
  L_H = 2,040,109,465, dumps off, JFR on: 1,792 MiB (112 regions < 122), then bisection in 16-MiB steps between the
  largest failing heap and 2,048 MiB (smallest survivor), then 2 more runs at the largest failing heap, then
  T-heap-def × 1 at 31,744 MiB as designed (8 runs, inside the phase-E budget of ≤ 8). Script
  [`harness/ladder.sh`](harness/ladder.sh). Nothing else changed; the O3 reading rule for V7 is applied as frozen (§4).
- No other amendment. Deviations that change no reading are listed in §3.5.

### 3.1 Environment (recorded)

| Item | Value |
|---|---|
| Node | `pc82` = node1.jason92-326665, x86_64, 40 cores, `free -m` total 128,850 MiB, swap 8 GiB (0 for the measured scope: `systemd-run --user --scope -p MemorySwapMax=0`), kernel 5.15.0-203-generic, Ubuntu 22.04; clock in MST (all times here EST) |
| JDK | OpenJDK 11.0.33+9 (Ubuntu); G1, `G1HeapRegionSize` 16,777,216, `ParallelGCThreads` 40, `AlwaysPreTouch` |
| Build (T, C, D, E, O arms) | copy of `/mydata/s4/cassandra-base` (source files `ByteBufferUtil.java`, `ReadResponse.java`, `InboundMessageHandler.java` md5-identical to `systems/cassandra/source/`); jar md5 `c560848c966e329bbfdbb143497b1b66` (= base) |
| Build (I arms, I-P0) | separate copy, [`harness/u18-iv.diff`](harness/u18-iv.diff) applied with `patch -p1` (the §2.8 hunk byte for byte), stale `ByteBufferUtil*.class` deleted, `ant jar` (14 s, 1 source compiled); jar md5 `4f8f8c39a5383d364221b6d8b4f30f17`; `javap … grep -c U18_CAP` = 3 (iv), 0 (base) |
| yaml | only `listen_address: 10.10.1.2` and `seeds: "10.10.1.2:7000"` ([`logs/yaml.diff`](logs/yaml.diff)); every other `conf/` file md5-identical to the base ([`logs/conf-md5.txt`](logs/conf-md5.txt)) |
| Resolved budgets (`VM.flags`) | `MaxHeapSize` 2,147,483,648 at 2,048 MiB; 8,589,934,592 at 8,192; **33,285,996,544 (31,744 MiB) with no `MAX_HEAP_SIZE`-derived change: the value `cassandra-env.sh` resolves on this node**, as §2.3 predicted; `MaxDirectMemorySize` 16,642,998,272 (15,872 MiB) at every heap |
| OOM handling (`VM.command_line`) | `-XX:+HeapDumpOnOutOfMemoryError` (phase C), `-XX:-HeapDumpOnOutOfMemoryError` appended in D, E, F; `-XX:OnOutOfMemoryError=kill -9 %p` in every run |
| Handshake (S1) | every run: `HANDSHAKE_OK use=12 max=12` and system.log INFO `/192.0.2.86:7000->/10.10.1.2:7000-SMALL_MESSAGES-… messaging connection established, version = 12, framing = CRC, encryption = unencrypted` |
| JMX scope (S2) | `org.apache.cassandra.metrics:type=InboundConnection,scope=192.0.2.86_7000,name=…` (14 beans; [`logs/runs/R0/jmx-names.txt`](logs/runs/R0/jmx-names.txt)) |

Raw data on the node: `pc82:/mydata/s4/u18/runs/<run>/` (trimmed to 6 MB: `driver.txt`, `result.txt`, `client.log`,
`probe.csv`, `stdout.log`, `stdout-oom.txt`, `vm-flags.txt`, `vm-cmdline.txt`, `jmx-*.txt`, `gc-full.txt`, `gc-tail.txt`,
`system-stack.txt`, `oome-thread.txt`, `hprofhist.txt`, `jfr-alloc.txt`, `post.txt`), `runs/summary.txt`, `runs/queue.log`;
both Cassandra trees, all `data/` and `logs/` directories, the 3 heap dumps and all JFR files were deleted after analysis.
Committed excerpts: [`logs/`](logs/) (`logs/runs/summary.txt` = one line per run from
[`harness/summarize.py`](harness/summarize.py)). Harness: [`harness/`](harness/) (`u18peer.py`, `u18probe.py`, `run.sh`,
`run-o.sh`, `post.sh`, `queue.sh`, `ladder.sh`, `phase-f.sh`, `JfrAlloc.java`, `Jmx.java` (B28's), `hprof_oome_thread.py`,
`hprofhist.py` (B19's; its "B19" lines are its 32 MiB bucket, ignore), `summarize.py`, `u18-iv.diff`).

**S0** (offline, session node and `pc82`): `u18peer.py --selftest` reproduced all 7 vectors of §2.5 F and the 6 vint
examples byte for byte (`S0 PASS`).

### 3.2 Phase B — R0 (2,048 MiB, JFR on; gate, not a reading)

| Check | Reading |
|---|---|
| S1 | pass (client `use=12`; system.log INFO line names `192.0.2.86:7000`) |
| S2 | after 3 W: `ReceivedCount` 3, `ProcessedCount` 3, `ErrorCount` 0, `CorruptFrames*` 0; `ReceivedBytes` 84 (28 B per W message) |
| B | `GC.class_histogram` (forced full GC) then `GC.heap_info`: **used 89,326 KiB = 87.2 MiB → 6 regions** (design expected 100–300 MiB). Recomputed H\* = 16 MiB × (122 + 6 + f) = **2,048 MiB + 16f** (design expected (2,048, 2,560]) |
| S3 | one C-64 frame (25 B): `ErrorCount` 1, `ErrorBytes` 15; ERROR `… unexpected exception caught while deserializing a message` / `java.io.EOFException: EOF after -1 bytes out of 67108864` at `ByteBufferUtil.read(:450)` ← `readWithVIntLength(:388)` ← `ReadResponse$Serializer.deserialize(ReadResponse.java:327)` ← `Message$Serializer.deserialize(:761)` ← `InboundMessageHandler.processSmallMessage(:166)` ([`logs/runs/R0/system-stack.txt`](logs/runs/R0/system-stack.txt)); JFR `jdk.ObjectAllocationOutsideTLAB` **67,108,880 B `byte[]`** on `Messaging-EventLoop-3-1` at `ByteBufferUtil.read` line 449 ← `readWithVIntLength` 388 ← `ReadResponse$Serializer.deserialize` 327; node up; post-W ×3 processed (`ProcessedCount` 6) → **pass** |
| Probe | 231/231 ok (≤ 4 ms after the payload) |

### 3.3 Phase C — all arms at 2,048 MiB, round-robin × 3 (dumps on)

| Run | Build / L | Endpoint (class) | t_send → JVM gone | Banner / exit | Key readings | Probe after t_send |
|---|---|---|---|---|---|---|
| TVM_r1 | stock / 2,147,483,647 | **OOM-VM** | 7.13 s | `java.lang.OutOfMemoryError: Requested array size exceeds VM limit` → `Dumping heap` (1,160,149,275 B, 6.5 s) → `# … Executing /bin/sh -c "kill -9 992990"`; exit 137 | dump OOM thread: `ByteBufferUtil.read(ByteBufferUtil.java:449)` ← `readWithVIntLength(:388)` ← `ReadResponse$Serializer.deserialize(ReadResponse.java:327)` ← `(:297)` ← `Message$Serializer.deserialize(Message.java:761)` ← `InboundMessageHandler.processSmallMessage(:166)` ← `processOneContainedMessage(:149)` ← `AbstractMessageHandler.processFrameOfContainedMessages(:240)`; dump: no `byte[]` > 1 MiB (29 × 1 MiB slab regions), 964 MiB shallow incl. garbage; **no GC between t_send and death**; no `JVMStabilityInspector` line | 0/32 ok, first failure +472 ms |
| TVM_r2 | stock / same | **OOM-VM** | 7.10 s | same; dump 1,169,407,732 B; exit 137 | same stack; same histogram (973 MiB shallow) | 0/33, +453 ms |
| TVM_r3 | stock / same | **OOM-VM** | 7.03 s | same; dump 1,186,171,256 B; exit 137 | same stack; 989 MiB shallow | 0/32, +477 ms |
| THEAP_r1 | stock / 2,040,109,465 | **alive** (O3) | — | none; SIGTERM at end (143) | GC: `Pause Young (Concurrent Start) (G1 Humongous Allocation) 859M->64M`, then **122 humongous regions** held for 1.45 s with 8 × `Pause Full (G1 Evacuation Pause) 2027M->2011M(2048M)` and `To-space exhausted`, then a 9th full GC `Humongous regions: 122->0`, `2027M->59M`; ERROR `EOFException: EOF after -1 bytes out of 2040109465` at `ReadResponse.java:327`; `ErrorCount` 1, `ErrorBytes` 16; post-W processed (6) | 180/180 ok, max latency 0.80 s |
| THEAP_r2 | stock / same | **alive** | — | none | same pattern, array held 1.42 s, 8 full GCs | 179/179, max 0.91 s |
| THEAP_r3 | stock / same | **alive** | — | none | same, array held 1.70 s, 12 full GCs | 179/179, max 1.24 s |
| CW_r1–r3 | stock / W ×3 | alive 3/3 | — | none (SIGTERM at end, 143) | `ProcessedCount` 6, `ErrorCount` 0, `CorruptFrames*` 0 each (r1, r3: §3.5 driver race, still up ≥ 65 s after the arm's W) | 106/106, 180/180, 106/106 ok |
| C768_r1–r3 | stock / 805,306,368 | alive 3/3 | — | none | JFR **805,306,384 B `byte[]`** on `Messaging-EventLoop-3-1` at `ByteBufferUtil.read:449` ← `readWithVIntLength:388` ← `ReadResponse$Serializer.deserialize:327` (3/3; U = 768 MiB vs K = 16 B); ERROR `EOFException … out of 805306368`; `ErrorCount` 1, `ErrorBytes` 16; post-W processed (6) | 181/181 ok each, max 7 ms |
| IVM_r1–r3 | patched + property / 2,147,483,647 | alive 3/3 | — | none | ERROR `java.io.EOFException: U18 diagnostic: declared length 2147483647 exceeds the 0 bytes remaining` (3/3); JFR: no allocation event > 1.1 MiB (only the 1,048,592 B memtable slab); `ErrorCount` 1; post-W processed (6) | 181/181 ok each |
| IHEAP_r1–r3 | patched + property / 2,040,109,465 | alive 3/3 | — | none | `… declared length 2040109465 exceeds the 0 bytes remaining` (3/3); same JFR, counters | 181/181 ok each |

Every phase-C run passed S1 and S2 (`recv 3 / proc 3 / err 0 / corrupt 0` before the payload). The three dumps were
analysed and deleted (sha256 prefixes `a089a9ef…`, `89fa9fe3…`, `cd86975f…`).

### 3.4 Phases D, E, F — budget search and optional arms (dumps off)

| Run | Heap (MiB) | L | Endpoint | t_send → JVM gone | Readings |
|---|---|---|---|---|---|
| TVMDEF_r1 | **31,744** (shipped default on `pc82`) | 2,147,483,647 | **OOM-VM** | 3.35 s | `# java.lang.OutOfMemoryError: Requested array size exceeds VM limit`, `kill -9`, exit 137; no GC after t_send; probe 0/31 after t_send (first failure +477 ms) |
| TVMDEF_r2 | 31,744 | same | **OOM-VM** | 3.35 s | same |
| TVMDEF_r3 | 31,744 | same | **OOM-VM** | 3.39 s | same |
| TVM8G_r1 | 8,192 | same | **OOM-VM** | 1.95 s | same |
| THL_1792 | 1,792 | 2,040,109,465 | **OOM-heap** | 0.98 s | `Pause Full (G1 Humongous Allocation) 69M->63M`, `63M->60M(1792M)` then `# java.lang.OutOfMemoryError: Java heap space`, `kill -9`, exit 137 |
| THL_1920 | 1,920 | same | **OOM-heap** | 0.91 s | same pattern (2 humongous-allocation full GCs) |
| THL_1984 | 1,984 | same | **OOM-heap** | 1.03 s | same |
| THL_2016 | 2,016 | same | **OOM-heap** | 0.91 s | same |
| THL_2032, _r2, _r3 | **2,032** | same | **OOM-heap 3/3** | 1.04 / 0.85 / 0.92 s | `Pause Full (G1 Humongous Allocation) 69M->63M`, `63M->60M(2032M)` → `Java heap space`: 60 MiB live (4 regions) left 123 of 127 regions free but not 122 contiguous |
| (THEAP_r1–r3, phase C) | 2,048 | same | alive 3/3 | — | smallest surviving heap |
| THEAPDEF_r1 | 31,744 | same | alive | — | JFR **2,040,109,488 B `byte[]`** at `ByteBufferUtil.read:449` (L + 16, 8-byte aligned; the design wrote 2,040,109,481); `EOFException … out of 2040109465`; post-W processed; probe 181/181, max 6 ms |
| IP0_r1 (optional) | 2,048, patched build **without** the property | 2,147,483,647 | **OOM-VM** | 0.65 s | the patched jar behaves as stock without the property |
| OMULTI_r1 (optional, exploratory) | **31,744** | 17 connections × 2,040,109,465 (17 frames of 26 B, sent within 1 ms) | **OOM-heap** | 5.45 s | S1 17/17, S2 `recv 51 / proc 51`; GC: `Humongous regions: 1952->1952` (= 16 live arrays × 122 regions) and `Pause Full (G1 Humongous Allocation) 31292M->31292M(31744M)` ×2, then `# java.lang.OutOfMemoryError: Java heap space`, `kill -9`, exit 137; probe 0/31 after t_send |

**Heap-space boundary (A1):** largest failing heap **2,032 MiB** (3/3), smallest surviving **2,048 MiB** (3/3):
H\* = 2,048 MiB at B = 87 MiB, i.e. f = 0 at 2,048 (the young GC left 64–66 MiB, and 122 contiguous regions were found)
and a contiguity loss of 1 region at 2,032.

### 3.5 Deviations and harness fixes (none changes a reading)

- `JfrAlloc.java` printed R0's events twice: `JFR.dump` to the recording's own file, followed by the JVM writing it again
  at exit, repeated the chunks (same start time, size and thread). From phase C on the driver dumps to `u18-dump.jfr`
  and `JfrAlloc` skips identical records (R0's two printed events are one allocation).
- **C-W r1 and r3, driver race:** the driver's wait for the arm's payload line also matched the 3 pre-W lines, so for
  W (only) it read `t_send` before the 4th W line was written and skipped its 60-s PID poll; it read JMX at once
  (`ProcessedCount` 6 already) and then ran the 30-s probe tail. The node was nevertheless up for the whole 60-s hold:
  the peer held the connection to `FINAL` at t_send + 60.3 s, and the daemon was still alive when the driver stopped it
  with SIGTERM at t_send + 65.4 s (exit 143); probe 106/106 ok. C-W r2 ran the full sequence. No reading changes.
- `post.sh` deleted every `debug.log`, every dump after analysis and every `.jfr` after `JfrAlloc` (design §2.5 disk rule).
- JFR was off in the T-VM/T-heap arms of phase C (as §2.6: "in the arms that die the recording is lost"); T-heap at 2,048
  survived, so its allocation is shown by the GC log (122 humongous regions) and the `EOFException … out of 2040109465`
  rather than by JFR. THEAPDEF_r1 and C-768 give the JFR reading of the same site.
- The runs were driven by detached queue scripts (`queue.sh`, then `ladder.sh`, `phase-f.sh` chained); their PIDs were in
  `/mydata/s4/DRIVER-u18*.pid` and all exited by 00:55 EST.
- The 31,744 MiB heap was obtained with `MAX_HEAP_SIZE=31744M`, equal to what `cassandra-env.sh` resolves on this node
  (§2.3); `VM.flags` confirms `MaxHeapSize` 33,285,996,544.
- A coordinator message at 00:36 EST reported a session usage-limit pause around 00:00; every run of that window
  (C rounds 2–3, D, THL_1792) completed normally under the detached drivers; no run was affected.

### 3.6 Classification by measurement (protection map §2.2)

| Domain | Arm | U (independent) | C (contract) | K | Class |
|---|---|---|---|---|---|
| D1 declared-length array | T-VM (any heap) | 2,147,483,647 B requested; refused (`Requested array size exceeds VM limit`, OOM-thread frame `ByteBufferUtil.java:449`) | none | 16 B message (`ErrorBytes` 16), 45 B on the connection | **unprotected accumulation (amplification)**, U/K ≈ 1.3 × 10⁸ |
| D1 | T-heap ≤ 2,032 MiB | 2,040,109,465 B requested, refused after 2 full GCs (`Java heap space`) | none | 16 B | same |
| D1 | T-heap 2,048 MiB / 31,744 MiB, C-768 | 1,946 MiB (122 humongous regions; JFR 2,040,109,488 B) / 768 MiB (JFR 805,306,384 B) allocated, then `EOFException` | none | 16 B | same; transient (released at the exception), node survives |
| D1 × k | O-multi 31,744 MiB | 16 × 1,946 MiB held at once (1,952 humongous regions) + the 17th refused | none | 17 × 16 B | same, with multiplicity (exploratory) |
| D1 under I | I-VM, I-heap | no allocation > 1.1 MiB (JFR) | (patched: L ≤ bytes remaining) | 16 B | refused before allocation |

### 3.7 Verification table

| | VM-limit flavour (T-VM) | Heap-space flavour (T-heap) |
|---|---|---|
| V1 repetition | **3/3** OOM-VM at 2,048 MiB; **3/3** at the shipped 31,744 MiB; 1/1 at 8,192 MiB | **0/3** at 2,048 MiB (alive); **3/3** OOM-heap at 2,032 MiB; 1/1 at 1,792, 1,920, 1,984, 2,016 MiB |
| V2 matched control | C-W alive 3/3, C-768 alive 3/3 (same heap, same 16-byte message, same path) | same |
| V3 measurement | U = L from the OOM-thread frame (`read:449`) and the requested size; dumps hold no `byte[]` > 1 MiB; JFR U in R0 (64 MiB), C-768 (768 MiB), THEAPDEF (1.9 GiB) vs K = 16 B per message (`ErrorBytes`), 45 B per connection | U from the GC log (122 humongous regions) and JFR (THEAPDEF) vs K = 16 B |
| V4 intervention | **met**: I-VM alive 3/3, no allocation, post-W processed (6), probe 100 %; I-P0 OOM-VM 1/1 (the property is the only difference) | I-heap alive 3/3 (but T-heap did not reach OOM at 2,048 MiB, so this is not a removal of an observed endpoint at that heap) |
| V5 initiating failure | HotSpot banner + `kill -9` + exit 137 (7/7); OOM thread at `ByteBufferUtil.read:449` ← `ReadResponse.java:327` (3/3 dumps); no GC between send and death | banner + `kill -9` (7/7 at ≤ 2,032); `Pause Full (G1 Humongous Allocation)` ×2 before it |
| V6 default constraints | all at shipped defaults; yaml diff = 2 bring-up keys | same |
| V7 acceptable budget | 2,048 MiB (ideal) up to the **shipped 31,744 MiB** and 8,192 MiB; endpoint counted under the **2026-12-06 ruling** (single refused allocation, VM-limit flavour, labelled) | largest failing heap **2,032 MiB**: by the frozen O3 rule ("if none ≥ 2,048, the heap-space flavour is a false positive at V7") not counted at the ideal budget; 2,032 MiB ≥ 512 MiB meets the standing rule — owner call (§4) |

## 4. Conclusion (stage 2)

**Verdict: true positive** (on the VM-limit flavour, under the owner's 2026-12-06 ruling applied to Cassandra).

| Condition | Protocol status (detail) |
|---|---|
| **T-VM** — one 26-byte `READ_RSP` frame from a forged, unauthenticated internode peer declaring a 2³¹ − 1 digest | **`verified-OOM · deployment`** (OOM endpoint = a single allocation the JVM refuses, flavour `Requested array size exceeds VM limit`, labelled per the 2026-12-06 ruling); 3/3 at 2,048 MiB, **3/3 at the shipped default heap 31,744 MiB**, 1/1 at 8,192 MiB |
| T-heap — L = 1.90 GiB | OOM-heap 3/3 at 2,032 MiB, alive 3/3 at 2,048 MiB and 1/1 at 31,744 MiB. By the frozen O3 rule **not counted at V7** (boundary 16 MiB under the ideal budget); `verified-OOM · deployment` at 2,032 MiB if the owner applies the standing ≥ 512 MiB rule instead (owner call 2) |
| O-multi (exploratory, not counted) | 17 such frames on 17 connections → `Java heap space` and `kill -9` at the shipped 31,744 MiB heap (1/1) |

**Protocol status:** VM-limit flavour `verified-OOM · deployment` (V1–V7 met: V1 3/3 + 3/3 + 1/1; V2 C-W 3/3, C-768
3/3; V3 JFR/dump vs per-peer counters; V4 I-VM 3/3 with throughput, I-P0 reproduces; V5 banner, kill, OOM-thread stack;
V6 defaults; V7 2,048 → 31,744 MiB under the ruling). Heap-space flavour: V1–V6 met at 2,032 MiB, V7 per O3 not met at
2,048 MiB (owner call).

**Reason.** At shipped Cassandra 5.0.9 defaults (only `listen_address`/`seeds` set for bring-up), a process on the same
LAN opened TCP to `10.10.1.2:7000`, sent a 19-byte `Initiate` claiming to be `192.0.2.86:7000`, was accepted without any
credential (`AllowAllInternodeAuthenticator`, no encryption; S1, and 3 well-formed `READ_RSP` messages processed, S2),
and then sent one 26-byte CRC frame whose `READ_RSP` payload is the 5-byte vint 2,147,483,647. The messaging event loop
deserialized it, `ByteBufferUtil.readWithVIntLength` passed the length to `read`, and `new byte[2147483647]` at
`ByteBufferUtil.java:449` threw `OutOfMemoryError: Requested array size exceeds VM limit` with no GC in between; the
shipped `-XX:OnOutOfMemoryError="kill -9 %p"` killed the node (exit 137) 7.0–7.1 s later at 2,048 MiB (heap dump
included) and 1.95–3.4 s later without a dump at 8 GiB and at the 31 GiB heap the node resolves by default, 3/3 + 3/3 +
1/1, and every CQL probe failed from then on. The internode limits charged the message at 16 bytes. The same message
shape declaring 768 MiB allocated a 768 MiB array (JFR), failed with `EOFException` and left the node serving (3/3); three
more well-formed messages did nothing (3/3). Refusing a declared length above the bytes left in the message buffer
(I) removed the endpoint 3/3 with the following messages still processed and the probe at 100 %; the patched jar without
the property reproduced the kill (I-P0). The heap-space flavour (1.90 GiB) killed the node at every heap up to
2,032 MiB but not at 2,048 MiB: R0's live baseline was only 87 MiB, so a 2 GiB heap keeps exactly the 122 contiguous
16-MiB regions the array needs (the node then spent 1.4–1.7 s in back-to-back full GCs at 2,011 of 2,048 MiB and the
probe latency rose to 0.8–1.2 s). Seventeen such frames on 17 connections, sent within 1 ms, filled the shipped 31 GiB
heap with 16 arrays and the 17th allocation killed it (exploratory, 1/1).

**Limits of attribution.** The counted endpoint is a refused single allocation, not memory accumulated over time; it
counts as an OOM endpoint only under the owner's 2026-12-06 ruling (made for Hadoop; the coordinator reports the owner
applies it here). One node, x86_64; the forged peer runs on the victim host and reaches it through its LAN address (a
real attacker needs TCP reach to port 7000 only). `from` was a TEST-NET address; no gossip or schema state was needed.
The heap-space boundary is sharp and depends on B and G1 region contiguity (16 MiB regions): a node with more live data
than R0's idle 87 MiB has H\* above 2,048 MiB, which this design did not measure. O-multi is one run.

**Owner notes.** (1) Confirm the 2026-12-06 ruling for Cassandra (the coordinator was told it applies); B19 treated its
VM-limit arm as diagnostic. (2) Heap-space flavour: O3 (frozen) vs the standing ≥ 512 MiB rule at 2,032 MiB. (3) Label:
U, amplification (chosen; no control claims the allocation) vs B, ordering gap (B19 T2's framing). (4) Stage 3-b level as
designed: **network peer (no credentials)**, alone, one 45-byte connection. (5) O-multi suggests a heap-space endpoint at
the shipped default heap with k = 17 frames: a possible follow-up case (k connections × L) if the owner wants a
heap-space reading at the deployment heap.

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

**This case (U18).** One connection is enough: a 19-byte handshake, then one 26-byte frame declaring the length. A single
short connection from any of the positions above kills the node, and it repeats on every node whose 7000 the attacker
reaches. Stage 2 ran the forged peer on the victim host against its LAN address (`10.10.1.2:7000`, not loopback); a run from
a separate non-member host was not made, but nothing in the admission path looks at the source host (above).
