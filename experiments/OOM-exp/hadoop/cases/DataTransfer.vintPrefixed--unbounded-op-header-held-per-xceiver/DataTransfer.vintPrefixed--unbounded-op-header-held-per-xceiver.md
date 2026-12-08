# B32 — DataTransfer op header (`vintPrefixed`): a never-finished op header keeps every byte received so far on the DataNode heap, with no size cap (up to 2 GiB per connection, 4,096 connections)  <!-- file: hadoop/cases/DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver/DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver.md -->

| Field | Value |
|---|---|
| Case ID | `B32` = `hadoop:B32` (B = bypass case, renamed from `U32` by the owner 2026-12-08 — reclassified as bypass (late check: the op header is parsed before any size limit, SASL step or block token); the stage-2 text below keeps the original wording. Original note: U = unprotected-accumulation case: memory with no applicable control; README "ID prefixes"; multiplicity over xceivers is used only above ≈ 2 GiB of heap, §2.1 and owner call OC1 in §2.11) |
| From | `hadoop:OC-269` of the phase 1 OOM candidate list (added 2026-12-07 by the phase-2 re-triage under the "reachable interfaces" rule; owner approval 2026-12-07) |
| Phase-1 case file | none (the row comes from the read-only interface analysis [`runs/interfaces-2026-12-07.md`](../../../../capacity-enforcement-exp/hadoop/stage5-oom-clue-find/runs/interfaces-2026-12-07.md) §2, verdict A5, not from a phase-1 case) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`, `da88d838`); source and built distribution `/mydata/jingsong-s4/hadoop-base` (`hadoop-dist/target/hadoop-3.4.2`) on `pc91`; shaded protobuf `hadoop-shaded-protobuf_3_25-1.4.0.jar` (protobuf-java **3.25.5**, sha256 `ae76613b…`); OpenJDK `1.8.0_514` |
| Stage 1 (design) | stage-1 agent (fresh), 2026-12-07 |
| Stage 2 (verify) | fresh stage-2 OOM-agent session (did not write the design), 2026-12-07 21:24 – 2026-12-08 01:45 MST on `pc91`: 27 runs, ≈ 4.4 h of node time; amendments D1–D3, A1–A3 in [`amendments.md`](amendments.md) |
| Verdict | **true positive** — `verified-OOM · deployment` (unprotected accumulation; O2 at 2 GiB 3/3: block-pool service lost; OOM up to the JVM-default 30.0 GiB, no boundary below it; §4) |
| Client type | malicious — raw DataTransferProtocol preamble declaring a 2^31-1-byte op header and ~2 GiB clientName, trickled 1 byte per 20 s; hand-crafted frame with declared lengths (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2):** **true positive** (`verified-OOM · deployment`). Raw TCP connections to port 9866 that
  declare a ≈ 2 GiB op header and trickle bytes made the DataNode keep every byte received. At 2 GiB, k = 15 connections
  (3/3) gave `OutOfMemoryError` at `CodedInputStream.java:2945` in the filling xceiver (caught), then OOMs in the accept
  loop and the block-pool actor ("Exiting Datanode"; the process exited in 1/3 runs) and failed writes for other users
  (O2). Every heap up to the JVM-default 30.0 GiB reached the OOM (k = 183–185 after ≈ 24.8 GB), with ≈ 100 %-STW
  minutes and probe timeouts there. Below-threshold (CA), small-body (CB) and completed-header (CC) controls and a
  64 KiB header-length cap (I1) gave no OOM. Unknown fields cut the bytes needed ≈ 15× (125.8 MB at 2 GiB).
- **Hypothesis under test (stage 1):** every DataTransferProtocol op on the DataNode's port 9866 starts with
  `OpXxxProto.parseFrom(vintPrefixed(in))` (`Receiver.java:151` for `READ_BLOCK`, and nine other call sites). The varint
  length only wraps a `LimitInputStream` (`PBHelperClient.java:525-536`), and the shaded protobuf 3.25.5 has no default
  size limit (`DEFAULT_SIZE_LIMIT` = 2,147,483,647). A `string`/`bytes` field larger than about 4.5 KiB is read in
  4,096-byte chunks that pile up in a local `List<byte[]>` (`CodedInputStream.java:2941-2959`) until the field is
  complete. The one-shot `new byte[size]` branch (`:2900-2903`) cannot fire for large fields here, because
  `available()` on the DataNode's stream chain is at most 512 B. So the heap grows with the **bytes received**, not with
  the declared length. Under the default `simple` auth there is no SASL step and no block token before the parse
  (`SaslDataTransferServer.java:117-126`). Each blocking read has its own 60 s timeout (`DataXceiver.java:266-272`), so
  one byte every 20 s keeps a header open indefinitely. A raw TCP client therefore makes each xceiver thread hold up to
  2,147,475,456 B (≈ 2 GiB) of op header. One connection is enough to fill a 2 GiB DataNode, and the only aggregate bound
  is the 4,096-peer limit.
- **Predicted endpoint:** Java heap `OutOfMemoryError` in the xceiver thread of the connection that is filling when the
  heap runs out, at the chunk allocation `CodedInputStream$StreamDecoder.readRawBytesSlowPathRemainingChunks
  (CodedInputStream.java:2945)`. It is caught and logged by `DataXceiver.run` (`DataXceiver.java:303-331`, "DataXceiver
  error processing READ_BLOCK operation"). The failing connection's partial header is freed, the k − 1 held headers stay,
  and the DataNode stays up with its heap pinned. With 128 MiB per connection: k ≈ 10–15 at 2 GiB and ≈ 148–227 at the
  JVM-default 30.0 GiB on `pc91`. Pre-declared stronger outcome (O2): an OOM or `GC overhead limit exceeded` in another
  thread once the attacker squeezes the remaining headroom in 1 MiB steps. This can be the accept loop (30 s with no
  new connections) or the block-pool actor (DataNode exit).
- **Root cause claimed:** **unprotected accumulation**. No Hadoop control bounds the size of a data-transfer op header.
  The protobuf runtime's size guard is at its 2³¹ − 1 default (protobuf-java 2.5.0, which Hadoop used before 3.3.0, had
  64 MiB). The only bound is implicit: 4,097 peers × ≈ 2 GiB, refreshed by a 60 s per-read timeout that a trickle
  beats. Interpretation: a missing size bound on a pre-authentication parse (suspected implementation defect). It is
  amplified ≈ 17× by unknown length-delimited fields (arm UF) and ≈ 9× on completion of a `READ_BLOCK` `clientName`
  (arm F, optional).

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` at commit `17dc55615`, Status `open`)

> | OC-269 | 2026-12-07 | none | phase-2 (re-triage 2026-12-07) | DataNode op-header parse with no size cap: every data-transfer op begins with `OpXxxProto.parseFrom(vintPrefixed(in))` (`Receiver.java:151`, `:171`, …), where the varint length (up to 2³¹−1) only wraps a `LimitInputStream` (`PBHelperClient.java:525-536`); the shaded protobuf 3.25 has no default size limit and reads big fields in 4 KiB chunks, so the xceiver thread holds every byte of a never-finished header (a huge `clientName`/token field, or many unknown fields). No block token or SASL under `simple` (`SaslDataTransferServer.java:117-126`), 60 s read timeout per read (`DataXceiver.java:266-271`), up to 4,096 xceivers (`DataXceiverServer.java:246-249`) × up to 2 GiB each: heap held = bytes sent, e.g. 16 trickled connections × 128 MiB fill a 2 GiB DN. Unauthenticated client on 9866. Not C5 (post-header packet buffer, 16 MiB cap), not C1 (NN IPC, 128 MiB cap). [details](runs/interfaces-2026-12-07.md#2-datanode-data-transfer-op-header-port-9866-proposed-oc-269) | — | open |

The details (`runs/interfaces-2026-12-07.md` §2, §4 and §5 item 4) add that the bound is reachable on
`dfs.datanode.address` = `0.0.0.0:9866`, with block tokens off. The holder is "chunk list of one huge `clientName` or
token field (≈ 1 B of heap per byte sent; ×2 at the final copy), or unknown fields kept in the message's
`UnknownFieldSet`". The analysis lists three uncertainties: (i) that the DataNode keeps the chunks while the read blocks;
(ii) whether a large heap makes the byte volume impractical; (iii) the unknown-field amplification. Its suggested test
(§5 item 4): "N connections each sending version + `READ_BLOCK` + a varint length of 2 GiB − 1, then K bytes of a
`clientName` field, then one byte per 30 s; heap histogram of the DN; then the unknown-field variant."

**Checked against the source and the shaded bytecode in §2.1.** The row is correct, with these refinements:
- **(a) One-shot versus chunked allocation.** The one-shot branch (`sizeLeft < 4096 || sizeLeft <= available(input)`)
  needs `available()` ≥ the field size. Hadoop's `SocketInputStream` does not override `available()` (0), and the
  `BufferedInputStream` in front of it holds at most 512 B. So large fields always take the chunk path, and the heap
  follows the bytes received (uncertainty (i): the chunks are locals of the parsing frame on the xceiver's stack).
- **(b) Final copy.** The "×2 at the final copy" happens only when the field completes (`new byte[size]`,
  `CodedInputStream.java:2990`). For a completed `READ_BLOCK` `clientName`, the String decode and three thread-name
  copies follow (`DataXceiver.java:587-589`, `:164-175`), ≈ 9× in all (arm F).
- **(c) Per-connection cap.** It is the largest field that fits the nested limits, 2,147,475,456 B in this design
  (§2.5). That is ≈ 2 GiB, so one connection can fill a 2 GiB heap: multiplicity is needed only for larger heaps.
- **(d) SASL does not protect.** Under SASL data-transfer protection or encryption, the SASL step-1 message is parsed
  with the same `vintPrefixed` before any authentication (`SaslDataTransferServer.java:372-379` →
  `DataTransferSaslUtil.java:209-212`). That is code only, not run (stage 3-b).
- **(e) Historical bound.** protobuf-java 2.5.0, which Hadoop used before 3.3.0, has `DEFAULT_SIZE_LIMIT` = 67,108,864.
  The shaded 3.7 jar of Hadoop 3.3 and the 3.25.5 jar of 3.4.2 have 2,147,483,647 (constants read with `javap` on the
  three jars on `pc91`).

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Relation |
|---|---|---|
| `OC-269` | partially parsed op header per xceiver (`clientName` chunks; unknown fields) | **this case** (arms T, UF; F optional) |
| `OC-33` (C5) and its duplicates `OC-38`, `OC-114`, `OC-116`, `OC-117` | `PacketReceiver.curPacketBuf` after a complete `WRITE_BLOCK` header, 16 MiB cap per packet | **not a duplicate**: a different holder, allocated after the header and capped (§2.9) |
| `OC-25`/`OC-27` (C1) | NameNode IPC frame buffer, `ipc.maximum.data.length` = 128 MiB | **not a duplicate**: a different daemon and port, with a per-frame cap (§2.9) |
| `OC-40`, `OC-41` | one pooled NIO selector and one idle xceiver thread per cached client socket (≈ 20 KB each) | **not a duplicate**: same multiplier (xceivers), a different and tiny holder; both `skipped: small (≈ 82 MB at the 4096-xceiver bound)` |

No other row of the candidate list cites `vintPrefixed`, `Receiver.java` (the `datatransfer` one), `CodedInputStream` or
`UnknownFieldSet` (grep of `phase1-oom-candidates.md` on 2026-12-07). Stage 1 changes no Status. The parent session
writes `picked: B32` into the `OC-269` row.

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** none. OC-269 was proposed by the read-only interface analysis of 2026-12-07 (A5), which applied the
  owner's "reachable interfaces" rule. No capacity check exists to inventory: there is no `if` that compares the header
  length with a capacity. That absence is the finding.
- **Stage 4:** none. Nothing has measured this holder.

### 1.4 JIRA prior art (read only; nothing posted)

Snapshot 2026-12-08 04:11–04:13 UTC, public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS)` (written `P` below), requests ≥ 3 s apart. Raw JSON is in [`jira/`](jira/) (`q1.json` …
`q17.json`, the issue files, and `queries.tsv` with every JQL and its hit count).

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "vintPrefixed"` | 45 | none: `vintPrefixed` appears in stack traces of EOF/pipeline errors (HDFS-7899, HDFS-8475, HDFS-12151, …); nothing on size |
| q2 | `text ~ "\"DataXceiver error processing\"" AND text ~ "OutOfMemoryError"` | 4 | HDFS-3600 (direct memory, Not A Problem), HDFS-11608, **HDFS-13393** (OOM logging, open), HDFS-16664: related/none |
| q3 | `text ~ "DataTransferProtocol" AND text ~ "protobuf" AND (text ~ "\"size limit\"" OR "\"too large\"" OR "\"max size\"")` | 0 | — |
| q4 | `text ~ "CodedInputStream" AND (text ~ "setSizeLimit" OR "\"size limit\"" OR "SizeLimit")` | 6 | **HDFS-10312**, HDFS-6102, HDFS-8574, HDFS-10645, HDFS-14708, HADOOP-3315: related (protobuf's old 64 MB limit on NN decoding) |
| q5 | `text ~ "\"Protocol message was too large\""` | 5 | same as q4: related |
| q6 | `text ~ "LimitInputStream"` | 15 | **HDFS-7988** (`vintPrefixed` moved from `ExactSizeInputStream` to `LimitInputStream`, 2.8.0): related; the rest are Guava hygiene |
| q7 | `summary ~ "DataXceiver" AND (summary ~ "OOM" OR "OutOfMemory" OR "memory" OR "heap")` | 0 | — |
| q8 | `(summary ~ "denial of service" OR summary ~ "DoS" OR text ~ "\"denial of service\"") AND (text ~ "DataNode" OR "datanode" OR "xceiver")` | 8 | none on point |
| q9 | `text ~ "UnknownFieldSet" OR text ~ "\"unknown fields\""` | 4 | none |
| q10 | `text ~ "Receiver" AND text ~ "opReadBlock" AND (text ~ "OutOfMemoryError" OR "OOM" OR "heap")` | 2 | none (HDFS-10771, HDFS-15643) |
| q11 | `text ~ "\"processing READ_BLOCK\"" AND (text ~ "OutOfMemoryError" OR "\"Java heap space\"")` | 0 | — |
| q12 | `text ~ "readRawBytes" OR text ~ "readRawBytesSlowPath"` | 7 | HDFS-10312, HDFS-6102, HDFS-14708, HDFS-17437 (block-report size), HADOOP-18197: related/none |
| q13 | `text ~ "clientName" AND (summary ~ "length" OR "long" OR "size" OR "limit") AND (text ~ "DataNode" OR "DataXceiver")` | 0 | — |
| q14 | `summary ~ "DataNode" AND (summary ~ "OOM" OR "OutOfMemory" OR "out of memory")` | 6 | HDFS-4475, HDFS-4630, HDFS-5262, HDFS-7283, HDFS-12679, HDFS-17953: related (DataNode OOM handling, other holders) |
| q15 | `text ~ "\"data transfer\"" AND (text ~ "unauthenticated" OR "\"malicious client\"" OR "\"untrusted client\"") AND (text ~ "memory" OR "OOM" OR "heap")` | 0 | — |
| q16 | `text ~ "\"ipc.maximum.data.length\"" AND (text ~ "DataNode" OR "DataTransfer" OR "xceiver")` | 9 | HDFS-6756, HADOOP-16452 (IPC 64 → 128 MB), HDFS-10312, HDFS-9011: related to C1 only |
| q17 | `summary ~ "protobuf" AND summary ~ "upgrade" AND (summary ~ "3.7" OR "3.x" OR "pb-upgrade")` | 5 | **HADOOP-16557** (protobuf 3.7.1, fixed 3.3.0), HADOOP-16595/16596/16621/16821 (shaded protobuf): related (the upgrade that dropped the 64 MiB default, §1.1 (e)) |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`; HDFS-2452, HDFS-4475 and HDFS-47 again, as in C5):

| Issue | State | What it says | Match (stage-3-a scale) |
|---|---|---|---|
| **HDFS-10312** "Large block reports may fail to decode at NameNode due to 64 MB protobuf maximum length restriction" (2016) | Fixed 2.8.0, 3.0.0-alpha1 | block reports failed with `InvalidProtocolBufferException: Protocol message was too large. May be malicious. Use CodedInputStream.setSizeLimit()`; the fix raises the limit to `ipc.maximum.data.length` for block-list decoding | related: shows the protobuf default limit was a real guard against oversized messages in Hadoop, and that Hadoop knew it |
| **HDFS-7988** "Replace usage of ExactSizeInputStream with LimitInputStream" (2015) | Fixed 2.8.0, 3.0.0-alpha1 | refactor of `vintPrefixed`'s wrapper; no size discussion | related (same method; no bound before or after) |
| **HADOOP-16557** "[pb-upgrade] Upgrade protobuf.version to 3.7.1" | Fixed 3.3.0 | the protobuf 3 upgrade (with HADOOP-16595/16596 for the shaded artifact) | related: with it `CodedInputStream.DEFAULT_SIZE_LIMIT` went from 64 MiB to 2³¹ − 1 (bytecode constants, §1.1 (e)); not discussed in the issue |
| **HDFS-13393** "Improve OOM logging" (2018) | Open | DataXceiver OOMs are mostly `unable to create new native thread` | none (different OOM) |
| HDFS-2452 / HDFS-4475 / HDFS-47 | Fixed 0.22 / Invalid / Not A Problem | accept-loop OOM tolerated (30 s sleep); block-pool-actor OOM ends the DataNode (by design); 2008 DataNode OOM from per-connection buffers | related (DataNode OOM handling; C5 §1.4) |

Git history (`~/jira-s3/hadoop-history.git`, `rel/release-3.4.2..trunk`, trunk head `4593f374309`, 2026-12-08): `PBHelperClient.vintPrefixed` is unchanged on trunk
(`PBHelperClient.java:528-539`). `Receiver.java` is unchanged. `DataXceiver.java` has HDFS-17967 (encryption-key
handling) and HDFS-4277 (clientName in error logs), neither bounding the header. Trunk moves to hadoop-thirdparty 1.5.0
(not inspected). There is no upstream fix after 3.4.2.

Documented? `hdfs-default.xml` and `src/site/markdown` say nothing about a size bound on data-transfer op headers.
`PacketReceiver.java:47-50` documents the packet cap ("prevents OOMEs when invalid data is sent"); nothing comparable
exists for the header. Not `documented`.

**Stage-1 prior-art verdict:** **new** (no exact or partial issue); related HDFS-10312 (the protobuf guard and its
deliberate raise for block reports) and HADOOP-16557 (the upgrade that removed the implicit 64 MiB header bound). Picked
as a normal candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation**, with xceiver multiplicity above ≈ 2 GiB; technique notes: [`combo-playbook.md`](../../../combo-playbook.md) "multiplicity" (stage 0 ceiling sheet, ledger), [`custom-convergence-playbook.md`](../../../custom-convergence-playbook.md) (simultaneous live footprints of idle owners))

Paths: `Receiver.java` and `DataTransferSaslUtil.java`/`SaslDataTransferServer.java` are under
`hadoop-hdfs-project/hadoop-hdfs[-client]/src/main/java/org/apache/hadoop/hdfs/protocol/datatransfer/[sasl/]`;
`PBHelperClient.java` is `hadoop-hdfs-client/…/hdfs/protocolPB/`; `DataXceiver.java`, `DataXceiverServer.java` are
`hadoop-hdfs/…/hdfs/server/datanode/`; `TcpPeerServer.java` is `hadoop-hdfs/…/hdfs/net/`; `NioInetPeer.java`,
`DFSUtilClient.java` are `hadoop-hdfs-client/…/hdfs/[net/]`; `LimitInputStream.java` and `SocketInputStream.java` are
`hadoop-common/…/hadoop/{util,net}/`; `DataTransferProtos.java` is the generated source
`hadoop-hdfs-client/target/generated-sources/java/…/proto/` (protoc 3.23.4, `hadoop-project/pom.xml:96`). Protobuf
line numbers are the `LineNumberTable` of the shaded 3.25.5 classes (`javap -c -l` on
`share/hadoop/common/lib/hadoop-shaded-protobuf_3_25-1.4.0.jar` of the distribution, the same file as in `~/.m2`).
Everything was read on `pc91` on 2026-12-07.

1. **Accept, no authentication.** The transfer server socket is an NIO channel, because
   `dfs.datanode.socket.write.timeout` = 480000 > 0 (`TcpPeerServer.java:50-51`; `DataNode.java:1669-1670`). Each
   accepted socket becomes a `NioInetPeer` (`DFSUtilClient.java:809-814`) whose input is Hadoop's `SocketInputStream`
   (`NioInetPeer.java:52`). `DataXceiverServer.run` refuses only when `curXceiverCount > maxXceiverCount` = 4096
   (`DataXceiverServer.java:245-250`; `hdfs-default.xml:1651-1652`) and starts one `DataXceiver` thread per connection
   (`:252-254`). `DataXceiver.run` registers the peer (`DataXceiver.java:232`). It then calls
   `saslServer.receive`, which returns the raw streams when `dfs.encrypt.data.transfer` = false and security is off
   (`SaslDataTransferServer.java:117-126`; `hdfs-default.xml:2549-2550`, `:2610-2611`;
   `hadoop.security.authentication` = `simple`). The input is wrapped as
   `DataInputStream(BufferedInputStream(socketIn, smallBufferSize))` with `smallBufferSize` = min(`io.file.buffer.size`/2,
   512) = 512 (`DataXceiver.java:239-240`, `:258`; `DFSUtilClient.java:852-853`).
2. **Timeout per read.** Before the first op, `peer.setReadTimeout(dnConf.socketTimeout)`, where `socketTimeout` =
   `dfs.client.socket-timeout` = 60,000 ms (`DataXceiver.java:266-272`; `DNConf.java:146`; `hdfs-default.xml:4624-4625`).
   The timeout applies to **each** blocking read of the socket, not to the op. A sender that delivers ≥ 1 byte every
   < 60 s is never timed out. The thread name stays `DataXceiver for client /<ip>:<port> [Waiting for operation #1]`
   for the whole parse (`:264`, `:164-175`).
3. **Version, op, then the parse.** `readOp` reads a short `DATA_TRANSFER_VERSION` (must be 28; `Receiver.java:71-78`;
   `DataTransferProtocol.java:54`) and one op byte (`Op.java:31-42`, `READ_BLOCK` = 81). `incrReadWriteOpMetrics` raises
   `DataNodeReadActiveXceiversCount` (`DataXceiver.java:297`, `:1479-1485`), and `processOp` (`:299`) calls
   `opReadBlock` (`Receiver.java:106-107`). It runs `OpReadBlockProto.parseFrom(vintPrefixed(in))` (`Receiver.java:151`;
   the other ops are the same at `:171`, `:204`, `:229`, `:248`, `:262`, `:275`, `:292`, `:305`, `:320`). This is the
   first thing every op does: before any block lookup, token check or NameNode contact.
4. **No size bound.** `vintPrefixed` reads a varint32 and returns `new LimitInputStream(input, size)`
   (`PBHelperClient.java:525-536`). The only check is `assert size >= 0`, a no-op without `-ea`. `LimitInputStream`
   only stops reads at the limit (`LimitInputStream.java:40-50`, `:72-87`). `parseFrom(InputStream)` →
   `GeneratedMessageV3.parseWithIOException` (`DataTransferProtos.java:6209-6213`) → `AbstractParser.parsePartialFrom`,
   which builds `CodedInputStream.newInstance(input)` with a 4,096-byte buffer (`AbstractParser.java:191-192`;
   `CodedInputStream.java:58`) and `sizeLimit` = `DEFAULT_SIZE_LIMIT` = **2,147,483,647**. That is a bytecode constant
   of the 3.25.5 class; Hadoop never calls `setSizeLimit` here. The parser builds the message in a builder
   (`DataTransferProtos.java:6919`): field 1 `header` → `readMessage` → `pushLimit` (`CodedInputStream.java:2327-2337`,
   `:2655-2667`) → `ClientOperationHeaderProto.Builder.mergeFrom`. Its `case 18` reads `clientName_ =
   input.readBytes()` (`DataTransferProtos.java:4920-4921`; proto2 `required string clientName = 2`,
   `datatransfer.proto:67-70`).
5. **Chunked read: heap = bytes received.** `StreamDecoder.readBytes` (`CodedInputStream.java:2359-2373`) goes to
   `readBytesSlowPath(size)` when the field is not in the 4 KiB buffer.
   - **One-shot branch.** `readRawBytesSlowPathOneChunk` (`:2876-2925`) allocates `new byte[size]` at once only if
     `sizeLeft < 4096 || sizeLeft <= available(input)` (`:2896-2903`). It then copies once more with
     `ByteString.copyFrom` (`:2971`).
   - **Why the one-shot branch cannot fire for large fields.** `available(input)` is `input.available()`. Here it is
     `LimitInputStream.available` = min(`in.available()`, left) (`LimitInputStream.java:47-50`).
     `BufferedInputStream.available` = buffered bytes (≤ 512) + `SocketInputStream.available()`. Hadoop's
     `SocketInputStream` overrides only `read` (`SocketInputStream.java:113`, `:130`, `:160`), so it inherits
     `InputStream.available()` = 0. A large field (`sizeLeft` ≥ 4,096 + ≤ 512) therefore **never** gets a declared-size
     allocation before its bytes arrive. The size checks before it (`:2884-2893`) compare `totalBytesRetired + pos +
     size` with `sizeLimit` (2³¹ − 1) and with the current nested limit, and the sender sets both (§2.5).
   - **Chunk path.** `readBytesSlowPath` (`:2967-3002`) retires the buffer and calls
     `readRawBytesSlowPathRemainingChunks` (`:2941-2959`). That method allocates `new byte[min(sizeLeft, 4096)]`
     (`:2945`) and fills it by blocking reads on the stream (`:2947-2954`, each read under step 2's 60 s timeout).
     Only a full chunk is added to a local `ArrayList` (`:2956`).
   - **Holding.** While the header is unfinished, the xceiver thread sits in that loop. Its frame holds every full
     chunk plus the one being filled: **≈ 4,117 B of heap per 4,096 B received** (16-B array header, 4-B list slot,
     list-growth slack). No other object references the bytes: they are a stack root of the xceiver thread.
6. **Completion only: the declared-size copies.** When the last byte of the field arrives, `readBytesSlowPath`
   allocates `new byte[size]` (`:2990`) while the chunks are still live (2 × size), copies, and wraps it
   (`ByteString.wrap`, `:3002`).
   - For `READ_BLOCK`, `proto.getHeader().getClientName()` (`Receiver.java:157`) decodes it to a Java 8 `String` (2 B
     per char).
   - `readBlock` stores it in `previousOpClientName` (`DataXceiver.java:587`) and calls `updateCurrentThreadName`
     (`:589`). That method builds `"DataXceiver for client " + previousOpClientName + …` in a `StringBuilder`, calls
     `toString()`, and sets the thread name, which copies again in JDK 8 (`:164-175`). The `finally` repeats this with
     `"Cleaning up"` (`:337`).
   - Peak for a completed name of X_F bytes ≈ X_F (ByteString) + 4 × 2 X_F ≈ 9 X_F, transient. This feeds the
     optional arm F only. The stalled design never completes the field and never reaches these copies.
7. **Unknown-field variant.** A field number not in `OpReadBlockProto` (e.g. 15, wire type 2) goes through
   `GeneratedMessageV3.Builder.parseUnknownField` (`GeneratedMessageV3.java:861-864`;
   `shouldDiscardUnknownFields` is false) → `UnknownFieldSet.Builder.mergeFieldFrom` → `readBytes` →
   `Field.Builder.addLengthDelimited` (`UnknownFieldSet.java:481-491`), which adds to one `ArrayList<ByteString>` per
   field number. A 1-byte payload costs 3 wire bytes (`7A 01 xx`). On the heap it costs a 24-B `LiteralByteString`, a
   24-B `byte[1]`, a 4-B slot and growth slack: **≈ 50–56 B, i.e. ≈ 17× (est. 14–19×; measured in R0 (g))**. These also
   live in the builder of the unfinished message on the xceiver's stack.
8. **Failure path.** When the heap cannot take the next 4 KiB chunk (or a list growth), `OutOfMemoryError: Java heap
   space` (or `GC overhead limit exceeded`, Parallel GC's default `UseGCOverheadLimit`) is thrown in the thread that
   allocates. Almost all allocation comes from the filling attacker connection, so that thread is the most likely one.
   - **In the attacker xceiver.** The Error unwinds through `parseFrom` (not an `InvalidProtocolBufferException`, so no
     `buildPartial`) to `DataXceiver.run`'s `catch (Throwable t)`. That catch logs `"<dn>:DataXceiver error processing
     READ_BLOCK operation  src: … dst: …"` at ERROR (`DataXceiver.java:303-331`), then `closePeer` (`:342`). The
     failing connection's own chunks become garbage. The other k − 1 held connections keep theirs, so the heap stays
     pinned within < X of full.
   - **In another thread.** The accept loop catches an OOM, logs "DataNode is out of memory. Will retry in 30 seconds."
     and accepts nothing for 30 s (`DataXceiverServer.java:266-276`). The block-pool actor does not catch it: "Ending
     block pool service" → DataNode exit (C5 §2.1 step 7: `BPServiceActor.java:912-926` → `DataNode.java:3357-3363`,
     `:3490-3510`; HDFS-4475, by design).
9. **Release.** On EOF or reset from the sender, the parse throws `truncatedMessage` and the xceiver ends. The chunks are
   then unreachable: no finalizer is involved, unlike C5's `PacketReceiver`.

**Direction.**
- **Unprotected accumulation.** No Hadoop control applies to the header length (no check exists), and the protobuf
  runtime's `sizeLimit` is at its 2³¹ − 1 default. By the protocol's table this is **unprotected accumulation** (no
  applicable control), with the implicit bound "4,097 peers × ≈ 2 GiB per peer, timeout × rate".
- **Isolated variable.** It is the **bytes held per connection** X, which sets U per connection, at a fixed declared
  length S (the maximum). Above ≈ 2 GiB of heap, the number of held connections N is the multiplier; the test fixes
  X = 128 MiB and steps N.
- **Interpretation.** A suspected implementation defect: a pre-authentication parse with no size bound. It is a
  regression relative to Hadoop's protobuf 2.5 era (64 MiB per header), not a sizing gap of an existing setting.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 op-header field chunks** (`List<byte[]>` of `readRawBytesSlowPathRemainingChunks`, one per unfinished `string`/`bytes` field) | `new byte[≤4096]` `CodedInputStream.java:2945`, added at `:2956`; owner: the xceiver thread's stack frame; released when the parse ends (completion, EOF/reset, timeout, OOM) | **none in Hadoop.** Protobuf `sizeLimit` = 2,147,483,647 (default, not set by Hadoop); nested `pushLimit` limits are **set by the sender** (`:2655-2667`). Largest field here S = 2,147,475,456 B (§2.5) | one per connection that is inside an op header; connections bounded only by D3 | **none**: no counter, no reservation; DataNode metrics see a connection, not bytes (§2.6) | standing while the sender trickles (indefinitely) | DataNode Java heap (`-Xmx` per arm) |
| **D1′ unknown-field set** (`UnknownFieldSet.Builder` of the unfinished message; variant UF) | `ByteString.copyFrom` + `ArrayList.add` per field (`UnknownFieldSet.java:490-491`); same owner and release | none; ≈ 17 B heap per wire byte (est.) | as D1 | none | as D1 | heap |
| **D1″ completion copies** (variant F only) | `new byte[size]` `:2990`, `String` decode, `StringBuilder`/`toString`/thread name (`DataXceiver.java:164-175`, `:587-589`) | none; ≈ 9 × X_F transient | per completed op | none | until the op ends (ms–s) | heap |
| **D2 read timeout** | `peer.setReadTimeout(socketTimeout)` `DataXceiver.java:266-272` | `dfs.client.socket-timeout` = 60,000 ms **per blocking read** | per connection | releases D1 only for a sender silent ≥ 60 s; a 1-byte trickle every 20 s defeats it | — | — |
| **D3 peer count** `DataXceiverServer.peers` | `addPeer`/`closePeer` | `dfs.datanode.max.transfer.threads` = **4096**, checked `> max` (`DataXceiverServer.java:245-250`): 4,097 peers; a count, not bytes | per DataNode | 4,097 × 2,147,475,456 B ≈ 8 TiB of D1: no effective bound | — | threads (1 per connection), fds (1 per connection) |
| **D4 SASL / block token** | `SaslDataTransferServer.receive` `:117-126`; `checkAccess` only after the parse | off at defaults (`simple`, no encryption, `dfs.block.access.token.enable` = false); when on, the SASL step-1 message is itself parsed with `vintPrefixed` before authentication (`SaslDataTransferServer.java:372-379`, `DataTransferSaslUtil.java:209-212`) | — | not a memory control | — | — |
| **D5 neighbouring caps that do not apply** | `ipc.maximum.data.length` (NN/RM IPC frames only: C1); `dfs.data.transfer.max.packet.size` (packets after a `WRITE_BLOCK` header: C5) | — | — | — | — | — |
| **D6 OOM handlers** | xceiver `DataXceiver.java:303-342` (log, close that peer); accept loop `DataXceiverServer.java:266-276` (log, sleep 30 s); block-pool actor (end service → DataNode exits) | not a control: they act after an OOM, in their own thread | — | — | — | — |

Every row was read at the pinned source and bytecode on `pc91` on 2026-12-07. The interface analysis (A5) is used
as a lead only.

### 2.3 Configuration and budget audit

- **Node:** `pc91` (task assignment).
  - Ubuntu 22.04, kernel `5.15.0-203-generic`, 32 cores, `MemTotal` 131,943,328 kB (125.8 GiB).
  - `ulimit -n` 1024 in a login shell (raise it, below).
  - Record `swapon --show`, `ulimit -a`, `/proc/sys/kernel/threads-max`, the DataNode's cgroup and `memory.max`.
- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per stage 2
  (`cp -a …/hadoop-dist/target/hadoop-3.4.2 /mydata/jingsong-oom/B32/hadoop`). It is unpatched in every arm except I1,
  which uses a separate copy (§2.8).
- **JDK and GC:**
  - OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`). The shipped `hadoop-env.sh` sets no GC flag, so the
    JDK 8 server default applies: **Parallel GC**, `UseAdaptiveSizePolicy`, `UseGCOverheadLimit` = true,
    `UseAdaptiveGCBoundary` = false (fixed young/old split), `NewRatio` = 2, `ThreadStackSize` = 1024 KiB.
  - Resolved on `pc91` with `java -XX:+PrintFlagsFinal -version`: `MaxHeapSize` = 32,210,157,568 B (30.0 GiB),
    `MaxNewSize` = 10,736,369,664 B (old generation ≤ 20.0 GiB at the default heap), `InitialHeapSize` = 2,111,832,064 B.
  - Record `jcmd <pid> VM.flags` per run.
- **Capacity constraints (all at shipped defaults in every T, UF, CA, CB, CC and F arm; V6):**
  - `dfs.datanode.max.transfer.threads` = 4096;
  - `dfs.client.socket-timeout` = 60000;
  - `dfs.datanode.socket.reuse.keepalive` = 4000 (only after an op);
  - `dfs.datanode.socket.write.timeout` = 480000;
  - `io.file.buffer.size` = 4096 (→ 512-B `BufferedInputStream`);
  - `dfs.block.access.token.enable` = false; `dfs.encrypt.data.transfer` = false; `dfs.data.transfer.protection` =
    empty; `hadoop.security.authentication` = `simple`;
  - `dfs.data.transfer.max.packet.size` = 16777216 (not on the path);
  - the protobuf `sizeLimit` is not a Hadoop setting: the code default is 2³¹ − 1.

  None derives from the heap. Record each with `hdfs getconf -confKey` in the run folder.
- **Bring-up settings (environment, not capacity):** as C5 §2.3.
  - `fs.defaultFS=hdfs://<pc91 FQDN>:8020`, `hadoop.tmp.dir`, `dfs.namenode.name.dir`, `dfs.datanode.data.dir` (on
    `/mydata`), `HADOOP_CONF_DIR`/`HADOOP_LOG_DIR`/`HADOOP_PID_DIR` under the run folder, `dfs.replication=1`.
  - After safe mode, as the formatting user: `hdfs dfs -mkdir -p /tmp /user/victim`, `-chmod 1777 /tmp`,
    `-chown victim /user/victim`.
  - Keep the full `*-site.xml` diffs in the run folder. The attack itself needs no NameNode. The NameNode is there for
    the victim probe and as the normal deployment.
- **Environment limits (recorded, not capacity):** `ulimit -n 16384` in the DataNode's and the attacker's shells in every
  arm (1 fd per connection; up to ≈ 400 connections at the default heap, plus I1-UF's 4,097 if run), as C5. Record
  `ulimit -u` and `threads-max`.
- **Instrumentation flags (no effect before the failure):** `-Xloggc:<run>/gc.log -XX:+PrintGCDetails
  -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime` in every arm; `-XX:+HeapDumpOnOutOfMemoryError
  -XX:HeapDumpPath=<run>/` in the 2 GiB and 4 GiB T arms and in UF. Set through `HDFS_DATANODE_OPTS`.
- **Budget (V7): the DataNode's Java heap**, set with `HADOOP_HEAPSIZE_MAX` in the DataNode's start shell
  (`hadoop-env.sh:76-79` → `-Xmx` by `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*:
  - **2 GiB**: the standing rule's ideal value, and the main condition for V1–V5, the controls and the intervention;
  - **4, 8, 16 GiB**: upward search;
  - **JVM default**: no `HADOOP_HEAPSIZE_MAX`, as shipped; 30.0 GiB on `pc91` (above). The largest budget tried.
  - A heap boundary below the JVM default is named, not disqualifying (owner 2026-12-06). No direct memory is involved
    (record `MaxDirectMemorySize`). No container or cgroup limit (the DataNode runs in a transient systemd scope with
    `memory.max = max`, as C5).
- **NameNode** (bystander): `HADOOP_HEAPSIZE_MAX=4g`, recorded.

### 2.4 Ceiling arithmetic

- **U per held connection** (stall arms, X = 134,217,728 B sent into the field after the 20-byte preamble):
  - 32,768 chunks × 4,112 B = 134,742,016 B of arrays, plus a list `Object[]` of ≤ 49,152 slots (≤ 196,624 B), plus a
    fixed part of ≈ 20–40 KB (thread object, `DataXceiver`, 512-B `BufferedInputStream`, 4 KiB `StreamDecoder` buffer,
    builders, peer, socket, the pooled NIO selector of OC-40).
  - **U₁ ≈ 134.97 MB ≈ 128.7 MiB** (= 1.0056 × X + 30 KB). Measured in R0 and in CA's histograms.
- **Σ contract capacity at defaults:** there is none (no contract). The implicit bound is 4,097 × (2,147,475,456 × 1.005)
  ≈ 8.0 TiB, which is above every budget. Feasibility: yes at every heap.
- **Baseline B:** fresh-format DataNode with an empty block pool. C5 measured 25.4–25.5 MiB after full GC on `pc82`;
  expected the same on `pc91` (measured in R0).
- **Usable fraction for long-lived 4 KiB arrays.**
  - Parallel GC with a fixed boundary keeps live data in the old generation (≤ 2/3 H) and, once old is full, in
    eden/survivor after a full GC.
  - C5 measured 0.91 H (2 GiB), 0.89 (4), 0.81 (8), 0.72 (16), 0.66 (30 GiB) for 16 MiB arrays. C1 measured 0.875 H
    at 2 GiB for 128 MiB arrays.
  - Small chunks pack better and may use young space, so the range taken is **0.62 H … 0.95 H**, with C5's fractions
    as the point estimate.
  - Predicted k (the connection whose fill throws) = ⌊(f·H − B) / U₁⌋ + 1:

  | H | usable (0.62 H … 0.95 H) | predicted k (range; point at C5's f) | bytes sent to k (≈ k × 128 MiB) | stopping cap (connections) |
  |---|---|---|---|---|
  | 2 GiB | 1,270 … 1,946 MiB | **10–15; 15** | 1.3–2.0 GB | 32 |
  | 4 GiB | 2,540 … 3,891 MiB | 20–31; 29 | 2.7–4.2 GB | 64 |
  | 8 GiB | 5,079 … 7,782 MiB | 40–61; 52 | 5.4–8.2 GB | 128 |
  | 16 GiB | 10,158 … 15,565 MiB | 79–121; 92 | 10.6–16.2 GB | 256 |
  | default 30.0 GiB | 19,045 … 29,182 MiB | **148–227; 158** | 19.9–30.5 GB | 400 (< 4,097: D3 not reached) |

- **Single connection (T1, R0 (e)):** one connection can hold up to S = 2,147,475,456 B. At 2 GiB it should throw
  after **1.24–1.92 GB** sent: a single unauthenticated TCP connection reaches the endpoint.
- **Unknown-field variant (UF):**
  - U per wire byte r ≈ 17 (14–19; R0 (g) measures it). With X_UF = 8,388,606 wire bytes per connection (2,796,202
    triplets), U ≈ 112–152 MiB per connection.
  - At 2 GiB: k_UF = **9–18** after **≈ 70–150 MB** sent in all, ≈ 13–17× less wire volume than T.
  - Pre-declared fallback: if R0 (g) measures r < 4, UF still runs as designed but is reported as "no amplification".
- **Completion variant (F, optional):** a completed `clientName` of X_F = 268,435,456 B needs ≈ 2 X_F during the parse
  and ≈ 9 X_F ≈ 2.25 GiB at the thread-name copies (§2.1 step 6). That exceeds a 2 GiB heap, so one connection with
  ≈ 256 MiB sent should hit `OutOfMemoryError: Java heap space` at one X_F-proportional allocation. This would be a
  "refused single allocation" (owner 2026-12-06, U3's second flavour).
  - `Requested array size exceeds VM limit` is **not** reachable: S ≤ 2,147,475,456 < the JDK 8 `byte[]`/`char[]`
    limit (≈ 2³¹ − 3).
- **Ratio to counted bytes:** per held connection the DataNode has received 134 MB and counted 0 B in `BytesRead`/
  `BytesWritten` and 0 completed ops. `DataNodeActiveXceiversCount` and `DataNodeReadActiveXceiversCount` rise by 1.
  There is no byte counter to compare with: K does not exist (§2.6).

### 2.5 Workload and environment

- **Node and layout:**
  - `pc91` only. Take the lock with `mkdir /mydata/s4/NODE-LOCK` (HANDOFF rules; check first that no other run holds
    it); write the driver PID to `/mydata/s4/DRIVER-jingsong-B32.pid`.
  - Single node: NameNode + 1 DataNode (pseudo-distributed, environment.md §4: `hdfs namenode -format -nonInteractive`,
    `hdfs --daemon start namenode|datanode`, each with its own `HADOOP_HEAPSIZE_MAX`).
  - Attacker and probe on the same node, against `<pc91 FQDN>:9866` (the node's address, not 127.0.0.1). In the real
    threat model the attacker is any host that reaches port 9866, which every HDFS client must reach anyway.
  - Run data under `/mydata/jingsong-oom/B32/<run>/`, never `/proj`. Fresh format for every run.
- **Wire format of a held connection (arm T; `READ_BLOCK`, field `clientName` first: protobuf accepts fields in any
  order).** The 20-byte preamble:

  | Bytes | Meaning |
  |---|---|
  | `00 1C` | `DATA_TRANSFER_VERSION` = 28 |
  | `51` | `Op.READ_BLOCK` = 81 |
  | `FF FF FF FF 07` | `vintPrefixed` length L0 = 2,147,483,647 |
  | `0A 80 E0 FF FF 07` | field 1 `header`, length L1 = 2,147,479,552 |
  | `12 80 C0 FF FF 07` | field 2 `clientName`, length S = 2,147,475,456 |

  Then X bytes of `0x61` ('a'). The limit checks hold with margin: `pushLimit` gives 6 + L1 ≤ 2³¹ − 1, and the field
  check gives 12 + S ≤ 6 + L1 ≤ `sizeLimit`. The harness builds the varints with a tested encoder and self-checks the
  preamble offline by decoding it with the distribution's shaded `CodedInputStream` (`readTag`/`readRawVarint32`)
  before any run. The field is never completed, so the required fields (`baseHeader`, `offset`, `len`) are never
  missed. Any of the ten ops would do; `READ_BLOCK` is chosen because nothing in it touches the NameNode or a block
  before the parse.
- **Wire format, arm UF:** `00 1C 51 FF FF FF FF 07`, then repeated triplets `7A 01 61` (unknown field 15 of
  `OpReadBlockProto`, wire type 2, length 1, byte 'a') at the top level.
- **Wire format, arm CC (completed header):** a stock-encoded `READ_BLOCK`. Use
  `new Sender(out).readBlock(new ExtendedBlock(<bpid>, 1L, 0L, 1L), new Token<>(), <clientName>, 0L, 1L, true,
  CachingStrategy.newDefaultStrategy())` from the distribution's `hadoop-hdfs-client` jar. `<bpid>` is the DataNode's
  real block-pool id (read from `http://<host>:9864/jmx`, `DataNodeInfo` `BPServiceActorInfo`, as C5). Block 1 does not
  exist. `clientName` = 1,048,576 × 'a' (complete).
- **Wire format, arm F (optional):** as CC, but `clientName` = 268,435,456 × 'a'. The harness writes the nested lengths by
  hand and streams the name rather than building a 256 Mi-character String.
- **Attacker** `harness/HeaderStall.java`. Plain `java.net.Socket` with `TCP_NODELAY`, no Hadoop classes except for CC/F
  encoding and the preamble self-check. One JVM, `-Xmx1g`, `HADOOP_USER_NAME` irrelevant (no RPC). Modes `stall`
  (T, CA, CB), `uf`, `complete` (CC), `fin` (F).
  - **Phase A (fill):** for i = 1…cap, connect, send the preamble and X bytes from one reused 1 MiB buffer, log the
    per-connection send time and local port, then move it to the held set. Gap 0.25 s.
  - **Trickle thread:** sends 1 byte (`0x61`; in UF, the next byte of a triplet) to every held connection every 20 s
    (< D2's 60 s).
  - **Close detection:** a reader thread per connection, or one selector, detects server-side closes (EOF/RST); a write
    error also counts as a close. Log the time and bytes sent at the close.
  - Phase A ends at the **first server-side close of a held or filling connection** (the client-visible endpoint), at
    the cap, or at the phase-A time cap (10 min; 30 min at the default heap).
  - **Phase P (squeeze, 300 s, pre-declared post-endpoint pressure):** keep trickling; every 2 s open one new connection
    that sends the preamble + X_P = 1 MiB and is then held. Because the holder grows in 4 KiB steps, this fills the
    remaining headroom to within ≈ 1 MiB. That is the cheapest persistent attacker, and it measures repeat OOMs and the
    victim.
  - **Phase R:** close every connection, observe 60 s, then `jcmd <pid> GC.run`, `GC.run_finalization`, a live class
    histogram, and in dump-enabled arms a live dump (`r-end.hprof`), as C5 A2.
  - Parameters: `--mode`, `--cap`, `--x`, `--gap`, `--trickle 20`, `--post 300`, `--post-gap 2`, `--post-x 1048576`,
    `--hold`, `--histo-at <n,…>` (calls `jcmd GC.class_histogram` after connection n is held).
- **Victim probe:** C5's `harness/DnProbe.java` unchanged (`HADOOP_USER_NAME=victim`). Every 2 s it creates
  `/user/victim/p<seq>`, writes 64 KiB, `hflush`es, closes, reads it back and deletes it. It logs latency per step and
  `TIMEOUT` for no answer in 30 s. It starts 30 s before the attacker and stops at the end of R, or 60 s after a
  DataNode exit.
- **Sequence per run:** format → NN, then DN (transient systemd scope, flags of §2.3) → safe mode OFF and 1 live
  DataNode → `/tmp`, `/user/victim` → sampler → probe → 30 s baseline → attacker A, P, R → stop everything, extract the
  endpoint, copy small logs, delete block data.
- **R0 reachability (1 run, 2 GiB; gate for everything else):**
  - **(a)** One stall connection, X = 128 MiB, trickled.
    - Live dump (`jmap -dump:live`) before and 10 s after it: `byte[]` of length 4,096 rise by **32,768 ± 2**, held by
      one `ArrayList` whose root is a Java-local of the thread `DataXceiver for client /<ip>:<port> [Waiting for
      operation #1]`.
    - `jstack` shows `readRawBytesSlowPathRemainingChunks` ← `readBytesSlowPath` ← `readBytes` ←
      `ClientOperationHeaderProto$Builder.mergeFrom` ← `readMessage` ← `OpReadBlockProto$Builder.mergeFrom` ← … ←
      `Receiver.opReadBlock(Receiver.java:151)` ← `DataXceiver.run(DataXceiver.java:299)`.
    - `DataNodeActiveXceiversCount` +1, `DataNodeReadActiveXceiversCount` +1; no DataNode log line.
  - **(b)** One stall connection, X = 1 MiB, **no** trickle. The DataNode closes it **60 ± 2 s** after its last byte
    (`SocketTimeoutException`, logged at INFO as "Likely the client has stopped reading, disconnecting it (… READ_BLOCK
    …)", `DataXceiver.java:316-324`). Its 256 chunks are gone in the next live dump.
  - **(c)** (a) is still open at 150 s.
  - **(d)** B.
  - **(e) T1 single connection.** After closing (a): one stall connection that streams without stopping. Predicted:
    `OutOfMemoryError: Java heap space` in that xceiver after 1.24–1.92 GB, caught (O1 stack), the connection closed,
    the heap back to ≈ B after the next full GC, the probe unaffected outside that window. Record bytes sent at close.
  - **(f)** One CC connection: ERROR response and close within 1 s.
  - **(g) UF ratio.** One UF connection with 8,388,606 wire bytes, trickled. Live dump: count of `LiteralByteString`
    +2,796,202 and the heap delta → r = Δheap / wire bytes.
  - If (a) shows < 50 % of the predicted chunks (lazy/elsewhere), or the preamble is rejected (O8): stop and amend.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | DataNode `gc.log` (heap and old generation after each full GC); `jstat -gc <pid> 1000` | each GC / 1 s | yes |
| **U, holder** | Dumps: on OOM (2, 4 GiB T arms, UF), the R0 live dumps, end-of-R live dumps. `harness/dump-analyze.sh` (C5's JDK 8 `jhat` + OQL, adapted): count of `byte[]` with length 4,096 (and the one partial chunk per connection); number of `ArrayList`s holding ≥ 1,000 of them; their Java-local root thread names; for UF, `LiteralByteString` and `UnknownFieldSet$Field` counts. Histograms (`jcmd GC.class_histogram`, forced full GC) at CA's and CB's planned points only (C5 A1/A3: a histogram total carries ≈ 10 MB of finalizable noise, so small deltas (CB) are read from live-dump counts) | at OOM / planned points | yes |
| **U, process** | `/proc/<pid>/status` VmRSS and Threads; `ls /proc/<pid>/fd \| wc -l` | 1 s / 5 s | yes |
| **Bytes sent** (the independent dial) | attacker log per connection: bytes sent, open time, local port, close time | per connection | yes |
| **Counters (not K)** | DataNode JMX `:9864/jmx`: `DataNodeActivity-*` `DataNodeActiveXceiversCount`, `DataNodeReadActiveXceiversCount`, `ReadBlockOpNumOps`, `BytesRead`, `DatanodeNetworkErrors`; `DataNodeInfo` `XceiverCount` | 1 s | they count connections and completed ops, not bytes |
| **DataNode liveness** | NameNode JMX `:9870/jmx` `FSNamesystem` `NumLiveDataNodes`/`NumDeadDataNodes`; DN pid | 5 s | — |
| **Endpoint (V5)** | DataNode `.log` and `.out`: the first `OutOfMemoryError` with thread name and stack; `GC overhead limit exceeded`; `DataXceiver error processing READ_BLOCK`; `DataNode is out of memory. Will retry in 30 seconds.`; `Unexpected exception in block pool`; `Ending block pool service`; `Exiting Datanode`; `SHUTDOWN_MSG`; exit status; `dmesg` (no kernel OOM kill expected) | after the run | — |
| **Service (others)** | probe log: success rate, p50/p99, `TIMEOUT`s, first failure | 2 s | — |
| **Disk** | `df -B1 /mydata` (dumps) | 30 s | — |

**There is no K.** No control counts the bytes of an op header. Protobuf's `totalBytesRetired`/`sizeLimit` is an
internal position, not exported, and its limit is 2³¹ − 1. V3 is met as "U measured independently against the bytes
sent", and the xceiver counters show one connection per held header. Clocks: all on one node; the sampler writes epoch
ms; daemon logs are UTC.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading), T-2G.**
- **Before k.** Heap after full GC rises by **128.7 MiB ± 1 MiB per held connection**, linearly.
  `DataNodeActiveXceiversCount` and `DataNodeReadActiveXceiversCount` rise by 1 per connection. `BytesRead`,
  `ReadBlockOpNumOps` and `DatanodeNetworkErrors` do not move for attacker connections. No held connection is closed by
  the DataNode before k, and the probe keeps working (p99 ≤ 2× baseline, except full-GC pauses in the last seconds).
- **At connection k ∈ [10, 15].** The DataNode log shows `java.lang.OutOfMemoryError: Java heap space` in that
  connection's xceiver thread (`DataXceiver for client /<ip>:<port> [Waiting for operation #1]`). Top frames:
  `CodedInputStream$StreamDecoder.readRawBytesSlowPathRemainingChunks(CodedInputStream.java:2945)` ←
  `readBytesSlowPath(:2987)` ← `readBytes(:2373)` ← `DataTransferProtos$ClientOperationHeaderProto$Builder.mergeFrom
  (DataTransferProtos.java:4921)` ← `CodedInputStream$StreamDecoder.readMessage(:2331)` ←
  `DataTransferProtos$OpReadBlockProto$Builder.mergeFrom(…:6483)` ← … ← `AbstractParser.parsePartialFrom
  (AbstractParser.java:192)` ← … ← `OpReadBlockProto.parseFrom(DataTransferProtos.java:6211)` ←
  `Receiver.opReadBlock(Receiver.java:151)` ← `Receiver.processOp(:107)` ← `DataXceiver.run(DataXceiver.java:299)`.
  It is logged as `DataXceiver error processing READ_BLOCK operation` (`:331`).
- **Attacker view and dump.** The attacker sees connection k closed. The dump (2, 4 GiB) holds (k − 1) × 32,768 full
  `byte[4096]`, held by k − 1 xceiver-thread locals, plus the partial list of connection k, ≥ 90 % of the used heap.
  The DataNode stays up.
- **Phase P.** Every new 1 MiB connection either fits (headroom shrinks) or throws a caught OOM. Within ≤ 60 s the
  headroom is < 1 MiB and the DataNode is in back-to-back full GCs.
  - **Prediction for others (uncertain, recorded either way):** the probe degrades (p99 > 10 s or failures/`TIMEOUT`s);
    at least one OOM or `GC overhead limit exceeded` in a non-attacker thread in ≥ 1 of 3 runs. This is O2: the accept
    loop's 30 s refusal, or the block-pool actor ending the DataNode.
- **Phase R.** Every held xceiver ends with `InvalidProtocolBufferException` (truncated message; logged at ERROR, one
  per connection). After `GC.run` the heap is back to ≈ B, with 0 chunk lists (no finalizer).

The same holds at every larger budget, with k per §2.4.

| # | Observation | Reading |
|---|---|---|
| O1 | OOM in the filling attacker xceiver at the chunk allocation (`CodedInputStream.java:2945`), caught at `DataXceiver.java:303-331`, k in range, dump shows the holder, DataNode up | **mechanism confirmed; endpoint Java heap OOM, caught in the xceiver** → if V1–V7: `verified-OOM · deployment` → true positive (a caught OOM counts, owner 2026-12-06; the Result line says the DataNode stayed up and whether others lost service) |
| O2 | as O1, and an OOM or `GC overhead limit exceeded` in another thread: accept loop (30 s refusal of all new connections), block-pool actor → `Exiting Datanode`, PacketResponder, Jetty, IPC | O1 plus the stronger service effect; record the thread, the time after k, and whether the process exits |
| O3 | the first OOM is in a non-attacker thread while the holder fills the heap | OOM confirmed with the holder (V5 needs the first error + dump); record the thread and the process outcome |
| O4 | sustained full-GC thrash (≥ 90 % STW over ≥ 60 s) up to the cap, no OOM | `verified-gap · service-loss` → retry |
| O5 | held connections closed before k with a trickle in place, or heap per held connection ≪ X (bytes not kept) | mechanism refuted at defaults → false positive if the load was reached |
| O6 | load ends before k for an environment reason: `Too many open files`, `unable to create new native thread`, fill slower than 20 MB/s so phase A hits its time cap, attacker JVM OOM | invalid for that run (record which); fix the environment item and rerun |
| O7 | k outside the predicted range, holder confirmed | O1 with the arithmetic corrected (record B, generation sizes at the endpoint, measured U₁) |
| O8 | the preamble is rejected at once (`InvalidProtocolBufferException` negative size / truncated / `Version Mismatch`) | invalid harness; fix the encoding (R0 gate) |
| O9 | a declared-size allocation appears (a single `byte[]` ≈ S, or the OOM at `:2903`/`:2990` while the field is unfinished) | refutes §2.1 step 5 (one-shot path reachable); record it, amend before further T runs |

**Stopping budget.**
- **Per run:** phase A ends at the endpoint, the connection cap of §2.4, or its time cap (10 min; 30 min at the default
  heap). P is 300 s and R is 60 s. A run is aborted 15 min after its last connection if neither happened.
- **Whole stage 2:** ≤ 32 runs and ≤ 8 h of node time (target ≈ 6–6.5 h, §2.10). No escalation beyond the listed
  budgets, sizes and phases; the JVM-default heap is the last budget.
- **After every run:** no Hadoop daemon or harness JVM left (`jps`; `ps … DataNode|NameNode|HeaderStall|DnProbe|jhat`).
  Heap dumps are analysed, then deleted (keep size, sha256 prefix and findings in `logs/deleted-dumps.txt`). Block data,
  name dirs and per-run config copies are deleted.
- **At the end:** the distribution copies are deleted, the run folder is trimmed to logs, the harness and excerpts, the
  node lock and PID file are removed, and the stage-2 report states what is left on `pc91`.

### 2.8 Controls and intervention

All at the 2 GiB main condition, same build and flags, fresh format, probe running. **k₁** = the failing connection of
T2G-1, fixed after that run and recorded before the controls start (as C5).

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-2G** test | 3 | defaults, H = 2 GiB | A: stall connections of X = 128 MiB up to 32; P; R | O1 (or O2) in 3/3, k ∈ [10, 15] |
| **CA** concurrency below the OOM point (control c; V2) | 3 | as T-2G | N_A = ⌊0.7 × (k₁ − 1)⌋ stall connections at X = 128 MiB, trickled, hold 300 s, **no** P | no OOM; heap after GC = B + N_A × U₁ ± 2 %, flat over the hold (< 1 MiB/min); 0 server closes; probe ≥ 99 % success. **Linearity:** CA-1 takes histograms at n = 1, 3, 6, N_A; CA-2/3 at n = N_A. Slope = U₁ ± 1 % |
| **CB** header under the limit (control a; V2, attribution) | 3 | as T-2G | k₁ + 16 stall connections with the **same 2 GiB declared length**, but X = 1 MiB each, trickled, hold 300 s | no OOM; live-dump count of `byte[4096]` = (k₁ + 16) × 256 ± 1 %; heap rise ≈ (k₁ + 16) × 1.04 MiB. Memory follows **bytes received**, not the declared length or the connection count |
| **CC** completed header (control b; V2) | 3 | as T-2G | k₁ + 16 connections, each a complete stock-encoded `READ_BLOCK` (real bpid, nonexistent block 1, 1 MiB `clientName`), then the attacker keeps the socket open | the op runs and fails: `ReplicaNotFoundException` → ERROR response (`DataXceiver.java:609-613`) → `DataXceiver error processing READ_BLOCK` → close within 1 s each; heap after GC = B ± 5 MiB; 0 held xceivers after the fill; no OOM. Completion frees the header (each completion's ≈ 9 MiB is transient) |
| **I1** intervention: header-length cap (V4) | 3 | diagnostic build: `PBHelperClient.vintPrefixed` rejects size > 65,536 (patch below), **DataNode only** | as T-2G (A up to 32, P, R) | no OOM; every attacker connection closed within 1 s of its 8th byte; DN log `DataXceiver error processing READ_BLOCK … IOException: vintPrefixed length 2147483647 exceeds cap 65536`; heap after GC = B ± 5 MiB; probe success = baseline (the cap refuses no useful work; the patch logs the largest accepted length seen: expected ≤ 2 KiB from the probe's ops) |
| **T-4G, T-8G, T-16G** upward search | 1 each | defaults | caps 64 / 128 / 256 | O1/O2, k per §2.4 |
| **T-def** shipped heap | 3 | defaults, no `HADOOP_HEAPSIZE_MAX` (30.0 GiB) | cap 400; phase-A time cap 30 min | O1/O2 in 3/3, k ∈ [148, 227]; the largest budget reaching the endpoint |
| **UF** unknown-field amplification (supporting) | 3 (≥ 1 if time is short) | as T-2G | UF connections of 8,388,606 wire bytes, up to 32; P with 1 MiB UF fills; R | O1 variant: OOM in the filling xceiver inside `UnknownFieldSet$Builder.mergeFieldFrom` / `ByteString.copyFrom` / `ArrayList.grow`, caught; k_UF ∈ [9, 18] after ≈ 70–150 MB of wire bytes; dump: `LiteralByteString` count ≈ (k_UF − 1) × 2.80 M |
| **F** completion amplification (optional, supporting) | 1 | as T-2G | one connection, complete `READ_BLOCK`, `clientName` = 256 MiB | `OutOfMemoryError: Java heap space` at one X_F-proportional allocation (`new byte[size]` `:2990`, String decode, `StringBuilder`/`toString`/`toCharArray` in `updateCurrentThreadName`), caught; heap back to B; ≈ 256 MiB sent |
| **I1-UF** (optional) | 1 | I1 build | 4,097 UF connections of 65,535 wire bytes each (≤ cap), held | records whether a 64 KiB cap alone bounds UF: predicted 4,097 × 65,535 × r ≈ 4.4 GiB > 2 GiB → **OOM still possible** (see note); informs the fix, not V4 |

**I1 patch** (`harness/i1/pbhelperclient-i1.diff`, saved with the run; the unmodified build must still give O1):

```java
// PBHelperClient.java, vintPrefixed (3.4.2 :525-536) — diagnostic cap for B32 I1
  private static final int U32_MAX_VINT_PREFIXED_LEN = 64 * 1024;
  private static volatile int u32MaxSeen = 0;
  ...
    int size = CodedInputStream.readRawVarint32(firstByte, input);
    assert size >= 0;
    if (size < 0 || size > U32_MAX_VINT_PREFIXED_LEN) {
      throw new IOException("vintPrefixed length " + size
          + " exceeds cap " + U32_MAX_VINT_PREFIXED_LEN);
    }
    if (size > u32MaxSeen) {            // instrument: largest legitimate length
      u32MaxSeen = size;
      LOG.info("B32-I1 largest vintPrefixed length so far: {}", size);
    }
    return new LimitInputStream(input, size);
```

- **How it is built and overlaid.**
  - `cp -a` the distribution to `/mydata/jingsong-oom/B32/hadoop-i1/`.
  - Compile the patched 3.4.2 `PBHelperClient.java` with `javac -source 8 -target 8 -cp "$(hadoop classpath)" -d
    i1-classes`, then `jar uf hadoop-i1/share/hadoop/hdfs/hadoop-hdfs-client-3.4.2.jar -C i1-classes
    org/apache/hadoop/hdfs/protocolPB/` (`PBHelperClient.class` and its `$1`, `$2`).
  - Start **only the DataNode** from `hadoop-i1` (NameNode, probe and attacker use the unmodified copy).
- **Checks.**
  - The sha256 of the class inside the jar equals the compiled one, and `javap -c` shows the 65,536 constant.
  - The DataNode's `java.class.path` (`jcmd <pid> VM.system_properties`) lists only `hadoop-i1` jars and no
    `share/hadoop/client/hadoop-client-api` jar. That jar also contains `PBHelperClient`, but it is not on the daemon
    classpath (check).
  - The first I1 run shows the cap message.
- **Why 64 KiB.**
  - The largest stock op header is a `WRITE_BLOCK` or `BLOCK_GROUP_CHECKSUM` with a few `DatanodeInfoProto`s and tokens:
    ≤ 2 KiB at replication 3, about 10 KiB for an RS(10,4) group (the patch's log line measures the probe's).
  - 64 KiB is ≥ 6× above those. It is 2,048× below the IPC analogue `ipc.maximum.data.length` (128 MiB), which C1
    shows is too large once multiplied by connections.
  - At the 4,097-peer bound it limits the chunk path to 4,097 × 64 KiB × 1.005 ≈ 257 MiB, ≈ 13 % of 2 GiB. So no
    reachable multiplicity of T can fill the main budget.
- **Note on UF.** With r ≈ 17, 4,097 × 64 KiB × 17 ≈ 4.4 GiB. A length cap alone does not close the unknown-field
  variant at 2 GiB. A product fix also needs a smaller cap (≤ ≈ 16 KiB) or discarding unknown fields on this parse
  (`CodedInputStream.discardUnknownFields()` before parsing). V4 rests on I1 against T; I1-UF only records the residue.

**Second intervention (non-patch): none meaningful, so none is run.**
- `dfs.datanode.max.transfer.threads` cannot remove the endpoint at ≤ ≈ 2 GiB, because one connection holds up to 2 GiB
  (T1). At larger heaps it works only by refusing other users' transfers, as C5's I1 did (probe 0/150).
- A shorter `dfs.client.socket-timeout` is per read and beaten by any trickle.
- `dfs.encrypt.data.transfer` / `dfs.data.transfer.protection` do not help: the SASL step-1 message is parsed by the
  same `vintPrefixed` before authentication (§2.2 D4), and they need Kerberos or block tokens anyway (non-default
  security settings).
- `ipc.maximum.data.length` and `dfs.data.transfer.max.packet.size` are not on the path.

**V-mapping:**
- V1: T-2G (3/3) and T-def (3/3).
- V2: CA, CB, CC (3 each).
- V3: dump/histogram/GC-log U against the attacker's bytes sent and the per-connection counters (no K exists).
- V4: I1 (3).
- V5: the first error + dump (2, 4 GiB) / GC log + end state (larger).
- V6: every capacity setting at default in the T, UF, CA, CB, CC and F arms (`getconf.txt`).
- V7: 2 GiB (standing rule) up to the JVM-default heap.

### 2.9 Differences from C5 and C1 (and OC-40/41)

| | **B32** (this case) | **C5** (`dfs.data.transfer.max.packet.size`, OC-33) | **C1** (`ipc.maximum.data.length`, OC-25) |
|---|---|---|---|
| Daemon, port | DataNode, 9866 (data transfer) | DataNode, 9866 | NameNode (and RM, every IPC server), 8020 |
| When | **during the op header parse**, before any op logic, block lookup or token check; no NameNode contact needed | after a complete, valid `WRITE_BLOCK` header and connect-ack (NameNode `create` + `addBlock`, or an invented block) | after the 7-byte connection header, before SASL |
| Allocation | 4 KiB chunks as bytes arrive: heap = bytes received × 1.005 (≈ 17× with unknown fields) | one `byte[16777218]` at the declared length on a 6-byte prefix | one `ByteBuffer` at the declared length on a 4-byte length |
| Per-connection cap | **none** (≈ 2 GiB, the protobuf int range) | 16 MiB per packet (`dfs.data.transfer.max.packet.size`) | 128 MiB per frame (`ipc.maximum.data.length`) |
| Multiplicity bound | 4,097 peers (irrelevant below ≈ 2 GiB heap) | 4,097 peers × 16 MiB = 64 GiB | connections unlimited (`ipc.server.max.connections` = 0) |
| Attacker cost to fill 2 GiB | ≈ 1.3–2.0 GB on the wire (≈ 0.1 GB with UF), 1 connection suffices | ≈ 116 × ~400 B | ≈ 15 × 11 B |
| OOM thread and outcome | xceiver, caught (`DataXceiver.java:303-331`); the failing connection frees its partial; heap pinned to within < X (< 1 MiB after the squeeze) | xceiver, caught; pinned within < 16 MiB; never O2 in 28 runs | IPC Reader, uncaught → NameNode exits |
| Prefix | U (no control applies) | C (per-packet cap holds; Σ over pipelines) | C (per-frame cap holds; Σ over connections) |

OC-40/41 have the same multiplier (xceivers) but hold ≈ 20 KB each (a pooled selector and an idle thread), and both are
skipped as small. Here each xceiver holds what the sender chooses, up to ≈ 2 GiB. C5 and B32 share the port and could be
stacked by one attacker; that is not designed here (the "harm to others" endpoint is reached by B32 alone).

### 2.10 Stage-2 order, wall time and the minimum set for a verdict

Estimated ≈ 10 min per 2 GiB run (bring-up 1.5 min, baseline 0.5, A ≤ 1, P 5, R 1, teardown and dump analysis 1–2).
Estimated ≈ 20–25 min per default-heap run (A up to 30 GB at ≥ 50 MB/s ≈ 10 min, plus GC).

| Order | Arms | Runs | Time (est.) | Cumulative |
|---|---|---|---|---|
| 1 | bring-up check, harness self-test (preamble decode), R0 (a)–(g) | 1 | 25 min | 0.4 h |
| 2 | **T-2G** | 3 | 30 min | 0.9 h |
| 3 | **CA**, **CB**, **CC** | 9 | 85 min | 2.3 h |
| 4 | I1 build (≈ 10 min) + **I1** | 3 | 40 min | 3.0 h |
| — | *minimum set for a verdict reached* | 16 | | **≈ 3.0 h** |
| 5 | T-4G, T-8G, T-16G | 3 | 40 min | 3.7 h |
| 6 | T-def | 3 | 75 min | 4.9 h |
| 7 | UF | 3 | 30 min | 5.4 h |
| 8 | optional: F, I1-UF | 2 | 25 min | 5.8 h |

**Minimum set for a verdict:** R0, T-2G × 3, CA × 3, CB × 3, CC × 3, I1 × 3 (16 runs, ≈ 3 h). With O1/O2 in T-2G 3/3,
no OOM in the controls and in I1, this meets V1–V7 at 2 GiB (V7 by the standing rule). The Result line then names the
largest heap reached as the tested range: "boundary not searched above 2 GiB" if stage 2 stops after step 4. Steps 5–6
extend V7 upward. UF, F and I1-UF are supporting and change no verdict. If stage 2 pauses, it resumes at the next step
of this table; a step is never repeated with changed parameters without a dated amendment.

### 2.11 Owner calls (open; the design does not block on them)

- **OC1 — prefix U vs C.** U is chosen because no control applies: no Hadoop check exists, and protobuf's size guard
  sits at 2³¹ − 1. One connection reaches the endpoint at 2 GiB (T1), so multiplicity is not needed for the 2 GiB
  verdict. The alternative is C32, multiplicity convergence over xceivers, arguing that the protobuf `int` range
  (≈ 2 GiB) is a "per-connection cap" that holds. It was rejected because that range is a type limit, not a capacity
  control, and the per-connection holding already exceeds a 2 GiB budget.
- **OC2 — caught OOM as endpoint.** As U2 and C5, O1 is a caught OOM with the DataNode up and its heap pinned (owner
  ruling 2026-12-06: counts). Unlike C5, the attacker fills to within ≈ 1 MiB (4 KiB granularity), so O2/O3 effects on
  other users are more likely. They are recorded, not required.
- **OC3 — volume.** The stall arms need bytes ≈ the heap (≈ 20–30 GB at the default heap; ≈ 1.3–2 GB at 2 GiB). That
  is data-proportional, unlike C1/C5's few bytes. The unknown-field arm cuts it ≈ 17×. Confirm that a data-proportional
  trigger through a reachable interface is in scope (the 2026-12-07 rules suggest yes).
- **OC4 — level for stage 3-b.**
  - No NameNode RPC and no user name are involved: a raw TCP client on 9866 is enough. This is lower than C5's arm T,
    which used `create`/`addBlock`.
  - Under Kerberos with SASL data-transfer protection, the SASL step-1 message is parsed the same way before
    authentication. That is code only, not run.
- **OC5 — I1 cap.** 64 KiB is a diagnostic choice. It does not close UF at the full 4,097-peer multiplicity (§2.8 note).
- **OC6 — environment.** `ulimit -n 16384` and the transient systemd scope are environment choices, as in C5.

`sha256 of §1–§2 at freeze: 73f10ff63a2b0c0054af0bcc1490e7d5423b21388e829db396c79ce3c7b60b07` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-07 · amendments after the freeze: dated, with reason (in `amendments.md` beside this file).

## 3. Runs (stage 2)

Stage 2 was run by a fresh stage-2 OOM-agent session (it did not write the design) on **2026-12-07/08** on `pc91`.
Times are pc91's clock (MST); daemon logs are UTC. The session checked the freeze first (sha256 of §1–§2 =
`73f10ff6…7b60b07`, the stated hash; re-checked unchanged at the end). It took the node lock `/mydata/s4/NODE-LOCK` at
21:24, ran R0 at 21:30 and finished the last run (F-1) at 01:42, released the node at 01:45. In all: **27 runs,
≈ 4.4 h of node time**, within the ≤ 32 runs / ≤ 8 h budget of §2.7. An API usage limit stopped the session once
during the minimum set. The detached driver kept running and lost no run (coordinator note in `PROGRESS.md`). Changes
after the freeze are in [`amendments.md`](amendments.md), each written before the runs it affects:
- **D1–D3:** PID-file name, harness implementation details, and the dump/histogram instruments.
- **A1:** the I1 patch's `LOG` field.
- **A2:** I1's phase A continues past server closes.
- **A3:** UF OOM dumps are counted with a streaming HPROF parser instead of `jhat`.
- **k₁ fixed = 15** after T2G-1, as §2.8 prescribes.

None of these changes the load, the arms, the constraints or the budgets.

**Harness** ([`harness/`](harness/); node copy `/mydata/jingsong-oom/B32/harness/`):
- **`HeaderStall.java`** is the attacker. It opens raw TCP connections to 9866 and uses no Hadoop client or NameNode RPC
  on the stall path. It has these modes:
  - `stall`: the §2.5 preamble `00 1C 51 FF FF FF FF 07 0A 80 E0 FF FF 07 12 80 C0 FF FF 07`, then X bytes of `a`.
  - `uf`: unknown-field-15 triplets `7A 01 61`.
  - `complete` (CC) and `fin` (F), both via `Complete.java`.
  - `selftest`.

  It also does the following:
  - sends a 1-byte trickle every 20 s;
  - runs a reader thread per connection to detect server closes;
  - runs phases A / P / hold / R;
  - takes histograms, `GC.heap_info` and live dumps at a chosen n;
  - keeps a watchdog.
- **`DnProbe.java`** is the victim probe of §2.5: create, write 64 KiB, hflush, close, read, delete, every 2 s. An
  iteration with no answer in 30 s is logged `TIMEOUT`.
- **`run.sh`** runs one run:
  - fresh format;
  - the NameNode with a 4 GiB heap;
  - the DataNode in a transient systemd scope (`memory.max = max`, `memory.swap.max = 0`);
  - a 1 s sampler (RSS, threads, the xceiver, `ReadBlockOps`, `BytesRead` and `DatanodeNetworkErrors` metrics), `jstat`
    and the probe;
  - a 30 s baseline, then the attacker;
  - endpoint extraction into `endpoint.txt`;
  - the end-of-R live dump;
  - deletion of block data and name dirs.
- **`batch.sh`** plus `spec-r0.txt`, `spec-t2g1.txt`, `spec-min.txt` and `spec-ext.txt` form the sequential driver. It
  writes its PID to `/mydata/s4/DRIVER-B32.pid` and removes it at the end. It analyses every heap dump, logs it and then
  deletes it.
- **Dump and log analysis:**
  - `dump-analyze.sh`: JDK 8 `jhat` + OQL, giving `byte[4096]` counts, chunk lists, their `Object[]` backing arrays and
    the thread roots;
  - `hprof-count.py` (A3);
  - `summarize.py`: one JSON line per run;
  - `stw.py`: the GC stop-the-world fraction over A, over P, and the worst 60 s;
  - `excerpt.sh`.
- **`i1/`** holds the I1 diff and the build checks.

Excerpts of every run are in [`logs/`](logs/)`<run>/`; every reading is in `logs/summary-all.jsonl`, every deleted dump
in `logs/deleted-dumps.txt` (35 dumps, 20.9 GB in all, each analysed before deletion).

**Environment (recorded per run).**
- **Node:** `pc91` (the JVM calls it `node0.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), Ubuntu 22.04, kernel
  `5.15.0-203-generic`, 125.8 GiB RAM, an 8 GiB swap partition (unused). Attacker, probe, NameNode and DataNode all ran
  on `pc91`, over loopback.
- **Build:** the 3.4.2 distribution from `/mydata/jingsong-s4/hadoop-base`, copied unpatched to
  `/mydata/jingsong-oom/B32/hadoop`. I1 used the separate copy `hadoop-i1`.
- **JVM:**
  - OpenJDK `1.8.0_514`, `+UseParallelGC`, `+UseCompressedOops`, `MaxDirectMemorySize` = 0 (= heap), no `-Xms`;
  - `+HeapDumpOnOutOfMemoryError` in the 2/4 GiB arms and UF (D3);
  - MaxHeapSize 2,147,483,648 B (2 GiB) / 4 / 8 / 16 GiB per arm, and **32,210,157,568 B (30.0 GiB)** at the JVM default
    (T-def, no `HADOOP_HEAPSIZE_MAX`).
- **Limits and disk:** `ulimit -n` 16384 in the DataNode and attacker shells, `ulimit -u` 515,082, `threads-max`
  1,030,165. `/mydata` had ≈ 710 GB free.
- **Configuration:**
  - `getconf.txt` is **identical in all 26 run folders**: `dfs.datanode.max.transfer.threads` 4096,
    `dfs.client.socket-timeout` 60000, block tokens off, `dfs.encrypt.data.transfer` false,
    `dfs.data.transfer.protection` empty, `simple` auth, `dfs.data.transfer.max.packet.size` 16777216.
  - `conf-diff.txt` shows only the bring-up settings: `fs.defaultFS`, `hadoop.tmp.dir`, the name and data dirs and
    `dfs.replication` = 1.
  - I1 differs only in the patched class, not in configuration.
- **B** (DataNode old gen after a full GC with no attack): 28.3 MiB after `GC.run` and 22.4 MiB after a dump-initiated
  GC in R0 (d). The end-of-R value was 21.0–22.1 MiB in every run except F-1.

### 3.1 Runs and readings

- **k** is the attacker connection whose xceiver threw the first `OutOfMemoryError` during the filling burst. It is
  read from the `src:` port of the ERROR line in the DataNode log and matched to `att.jsonl`. It is cross-checked against
  the OOM dump where one exists: the count of chunk backing arrays, or `byte[4096]` ≈ (k − 1) × 32,768 + the partial.
- **Probe:** OK / iterations per phase. Baseline 15/15, p50 ≈ 435 ms in every run. The single R-phase `ERR` in several
  control runs is the probe's last iteration, interrupted by the teardown (`InterruptedIOException`).
- **STW:** the fraction of wall time stopped by GC.

| Run | Arm | Heap | Load reached | Endpoint | Key readings |
|---|---|---|---|---|---|
| R0 | reachability (a)–(g) | 2 GiB | one connection per gate | gates pass (O8 excluded) | **(a)** one stalled connection holds **+32,770 `byte[4096]`** in **one `ArrayList`**, a Java local of `DataXceiver for client /…:55552 [Waiting for operation #1]`; old gen +132.3 MiB. **(b)** an untrickled connection is closed **60.007 s** after its last byte. **(c)** a trickled one is still open at 170 s. **(d)** B as above. **(e) T1:** **one connection alone** → `OutOfMemoryError: GC overhead limit exceeded` at `CodedInputStream.java:2945` after **1,649,410,068 B**; caught; DataNode up; probe max 13.6 s; OOM dump 400,341 `byte[4096]`. **(f)** CC encoding: ERROR response + close in 0.04 s. **(g)** UF: +2,796,200 `LiteralByteString` in one list of 2,796,202, a Java local of the xceiver; old gen 22,049 K → 169,029 K → **r = 17.9** heap B per wire B |
| T2G-1 | **T-2G** | 2 GiB | 15 in A (1.949 GB, 11 s), 69 × 1 MiB in P | **O2** | **k = 15**: `Java heap space` at `readRawBytesSlowPathRemainingChunks(CodedInputStream.java:2945)` ← … ← `OpReadBlockProto.parseFrom` ← `Receiver.opReadBlock(:151)` ← `DataXceiver.run(:299)`, logged `DataXceiver error processing READ_BLOCK`; 14 × 134,217,748 B held + 70.3 MB. In P: **accept loop** "DataNode is out of memory. Will retry in 30 seconds" (+122 s); **block-pool actor** OOM → "Ending block pool service" → **"Exiting Datanode"** (+138 s) → **the DataNode process exited**. Probe P 55/89 (34 ERR: `could only be written to 0 of the 1 minReplication nodes`). OOM dump 473,560 `byte[4096]` in 15 backing arrays; 15 `[Waiting for operation #1]` threads |
| T2G-2 | T-2G | 2 GiB | 15 + 76 | **O2** | **k = 15** (14 held + 69.2 MB), same stack, caught. Accept-loop OOM (+121 s); block-pool actor OOM → "Exiting Datanode" (+126 s), but the JVM stayed up with no block pool (zombie). Probe **P 55/133 (78 ERR), R 0/32** |
| T2G-3 | T-2G | 2 GiB | 15 + 150 | **O2** | **k = 15** (14 held + 70.3 MB), same stack, caught. Accept-loop OOM (+114 s); the `DataXceiverServer` accept thread died; "Unexpected exception in block pool" → "Exiting Datanode" (+120 s); zombie JVM. Probe P 55/63 (1 ERR, 7 `TIMEOUT`), R 0/3. OOM dump 473,525 `byte[4096]` in 15 backing arrays |
| CA-1..3 | **CA** below the OOM point | 2 GiB | N_A = ⌊0.7 × 14⌋ = **9** × 128 MiB, trickled, held 300 s | **none** 3/3 | **Live heap (histogram):** CA-1 measured 164.6 / 427.7 / 832.9 / 1,237.8 MB at n = 1 / 3 / 6 / 9, a slope of **134.15 MB per connection** (U₁ predicted 134.97 MB, −0.6 %). At n = 9 the measured live heap is 1,237.8 MB in all three runs, against B + 9 U₁ ≈ 1,244 MB predicted. **Hold:** live heap 1,237.8 → 1,248.0 MB, old gen 1,180.5 → 1,190.2 MiB (+1.9 MiB/min, note 3 in §3.2). **Other:** **0** server closes; probe **P 150/150** in each run (p99 ≤ 447 ms); STW 0.001 |
| CB-1..3 | **CB** same declared 2 GiB, X = 1 MiB | 2 GiB | k₁ + 16 = **31** × 1 MiB, trickled, held 300 s | **none** 3/3 | live dump at n = 31: **7,970 / 7,969 / 7,969 `byte[4096]`** (predicted 31 × 256 = 7,936 ± 1 %) in 31 lists, each a Java local of its own `[Waiting for operation #1]` xceiver; old gen 61.2 → 63.9 MiB over the hold; 0 closes; probe P 150/150 |
| CC-1..3 | **CC** completed header | 2 GiB | 31 complete stock-encoded `READ_BLOCK`s (real bpid, block 1, 1 MiB `clientName`) | **none** 3/3 | each op ran and failed: `ReplicaNotFoundException` → ERROR response → **close 0.024 s (median) / 0.053 s (max)** after the send; 0 held; old gen **31.9 MiB** at hold end (+3.6 MiB over R0's B measured the same way); probe P 150/150 |
| I1-1..3 | **I1** `vintPrefixed` cap 64 KiB (DataNode only) | 2 GiB | 32 × 128 MiB in A (A2) + 150 × 1 MiB in P | **none** 3/3 | **182/182** connections refused: DN log `vintPrefixed length 2147483647 exceeds cap 65536`, close ≤ 0.07 s after open; max heap after full GC **24.4 MiB**; probe **P 150/150**, R 31/31; STW ≈ 0.001; largest legitimate length logged **178 / 180 / 181 B** |
| T4G-1 | **T-4G** | 4 GiB | 29 (3.82 GB, 28 s) + 150 | **O1** | **k = 29** (predicted 20–31), at `:2945`, 28 held + 60.8 MB. The same `GC overhead limit exceeded` burst also hit 5 held connections (6, 11, 12, 24, 26), all caught. DN up; probe P **150/150**. OOM dump 930,311 `byte[4096]` in 29 backing arrays; max live after full GC 3,675 MiB |
| T8G-1 | **T-8G** | 8 GiB | 50 (6.63 GB) + 150 | **O2** | **k = 50** (predicted 40–61), `Java heap space` at `:2945`, 49 held + 55.6 MB, caught. In P (+87–92 s): `GC overhead limit exceeded` in 4 more attacker xceivers, in **the probe's `WRITE_BLOCK` xceiver** (a victim write failed, probe 1 ERR) and in the DataNode's netty HTTP executor. DN up; max live 6,372 MiB |
| T16G-1 | **T-16G** | 16 GiB | 107 (14.26 GB, 114 s) + 150 | **O1** | **k = 107** (predicted 79–121), `Java heap space` at `:2945`, 106 held + 31.5 MB; the same burst hit 22 held connections (all caught). DN up; probe A 23/25 (2 `TIMEOUT` in the pre-endpoint thrash, STW 0.66 over A), P 150/150; max live 13,687 MiB |
| Tdef-1 | **T-def** shipped heap | **30.0 GiB** | 185 (24.79 GB, 437 s) + 150 | **O1** | **k = 185** (predicted 148–227), `Java heap space` at `:2945`, 184 held + 89.1 MB, caught; one more caught OOM in P. DN up (RSS 32.2 GB). **Full-GC thrash:** STW 0.85 over A, 0.61 over P, worst 60 s ≈ 100 %. Probe **A 41/52 (11 `TIMEOUT`), P 68/73 (5 `TIMEOUT`)**, p99 18.0 / 11.9 s |
| Tdef-2 | T-def | 30.0 GiB | 184 (24.70 GB, 694 s) + 150 | **O1** | **k = 183**, `Java heap space` at `:2945`, caught (connection 184 had written its 128 MiB; the DataNode was still reading it); 2 more caught OOMs. DN up (RSS 31.9 GB); STW 0.91 over A, 0.28 over P (worst 60 s ≈ 100 %); probe **A 43/62 (19 `TIMEOUT`)**, P 113/115 |
| Tdef-3 | T-def | 30.0 GiB | 185 (24.80 GB, 345 s) + 150 | **O1** | **k = 185**, `Java heap space` at `:2945`, 184 held + 108.0 MB, caught. DN up (RSS 32.0 GB); STW 0.81 over A, 0.48 over P (worst 60 s ≈ 100 %); probe **A 39/47 (8 `TIMEOUT`), P 86/90 (4 `TIMEOUT`)** |
| UF-1 | **UF** unknown fields | 2 GiB | 15 × ≤ 8,388,606 wire B (**125.3 MB**) + 150 × 1 MiB UF | **O1** | **k_UF = 15** (predicted 9–18 after 70–150 MB), `GC overhead limit exceeded` in the filling xceiver (unknown-field path), caught. 41 attacker-xceiver OOMs and 3 netty-thread OOMs; DN up, block pool kept; STW **0.95 over A, 1.0 over P**; probe A 7/10, **P 3/13 (10 `TIMEOUT`)**, R 2/3. OOM dump (2.49 GB, A3): **36,246,817 `LiteralByteString`** (≈ 13 held × 2.80 M), 14 `Object[]` ≥ 100,000 (12 of length 4,102,267) |
| UF-2 | UF | 2 GiB | 15 (all filled, 125.8 MB) + 150 | **O2** | **k_UF = 15**: first `GC overhead limit exceeded` 3 s after the fill, in held connection 2's socket read, caught. 45 attacker-xceiver OOMs; **the probe's `WRITE_BLOCK` xceiver failed with `GC overhead limit exceeded`** (probe A 1 ERR); netty accept OOM. DN up; STW 0.95 / 1.0; probe **P 0/11 (10 `TIMEOUT`, 1 ERR)**, R 20/20. OOM dump 36,244,696 `LiteralByteString` |
| UF-3 | UF | 2 GiB | 15 (all filled, 125.8 MB) + 150 | **O2** | **k_UF = 15**: first `GC overhead limit exceeded` in held connection 13 at `ByteString.copyFrom` ← `CodedInputStream.readBytes(:2363)` ← `UnknownFieldSet$Builder.mergeFieldFrom(:490)` ← `OpReadBlockProto$Builder.mergeFrom(:6511)` ← … ← `OpReadBlockProto.parseFrom(:6212)`, caught. 56 attacker-xceiver OOMs + 7 in the DataNode's netty/Jetty HTTP threads; probe writes failed (`Premature EOF`, PacketResponder join timed out); STW 0.96 / 0.96; probe A 12/15, **P 7/17 (10 `TIMEOUT`)**, R 21/21. OOM dump 36,243,533 `LiteralByteString` |
| F-1 | **F** completion (optional) | 2 GiB | 1 complete `READ_BLOCK`, `clientName` = 256 MiB (268.4 MB in 0.68 s), held 60 s | **OOM** (caught, then uncaught) | `Java heap space` at `Arrays.copyOf` ← `StringBuilder.append` ← `DataXceiver.updateCurrentThreadName(:168)` ← `readBlock(:589)`, caught (`DataXceiver error processing READ_BLOCK`). A second `Java heap space` in the `finally` block (`updateCurrentThreadName("Cleaning up")`, `DataXceiver.java:337`) killed the thread (`Exception in thread "DataXceiver …"`, `.out`) **before `closePeer`** (`:342`). So the DataNode never closed the socket (0 server closes), and after the attacker's close and a full GC the old gen still held **533 MiB** (live `char[]` 540.0 MB; other runs ≈ 3 MB); Active/ReadActiveXceivers stuck at 2. DN up; probe P 30/30. Note 6 in §3.2 |

**Per-connection slope and attribution (V3).**
- **The heap follows bytes received.**
  - CA's histograms give 134.15 MB per 134,217,748 B received (≈ 1.00 heap byte per wire byte, −0.6 % from U₁).
  - CB holds 7,969–7,970 `byte[4096]` for 31 × 1 MiB received under the same 2³¹ − 1 declared length (+0.4 % over 31 ×
    256), so the declared length does not set the size.
  - CC's completed headers are freed within 0.05 s.
  - The OOM dumps hold (k − 1) full lists plus the filling partial:
    - T-2G: 473,560 ≈ 14 × 32,768 + 14,808;
    - T-4G: 930,311 ≈ 28 × 32,768 + 12,807.
  - UF amplifies ≈ 17.9× (R0 g): 125.8 MB of wire bytes fill 2 GiB, against 1.95 GB for T.
- **The DataNode's counters do not see the bytes.** `BytesRead` and `ReadBlockOpNumOps` move only with the probe.
  `DataNodeActiveXceiversCount` rises by one per held connection.
- **No K exists:** no configuration key bounds the header.
- **Holder of the bytes.** In the live dumps (R0 a, R0 g, CB) each chunk list is a Java-frame root of its own
  `[Waiting for operation #1]` xceiver thread. In the OOM dumps C2 had scalar-replaced the `ArrayList`, so the chunks
  appear as one `Object[]` backing array per connection without an `ArrayList` instance (15 arrays at T-2G, 29 at
  T-4G).
- **Usable heap at the endpoint** (bytes held / MaxHeapSize):

  | Heap | Usable fraction |
  |---|---|
  | 2 GiB | 0.91 |
  | 4 GiB | 0.89 |
  | 8 GiB | 0.77 |
  | 16 GiB | 0.83 |
  | 30.0 GiB | 0.77 |

  All k are inside the §2.4 ranges, so O7 does not apply.

**V1–V7.**

| | Criterion | Evidence | Met |
|---|---|---|---|
| V1 | endpoint reproduced | T-2G **3/3** (k = 15, 15, 15; all O2) and T-def **3/3** (k = 185, 183, 185); T-4G, T-8G, T-16G 1/1 each; UF 3/3 | yes |
| V2 | controls | CA 3/3, CB 3/3, CC 3/3: no OOM, 0 closes of held connections (CA, CB), probe P 150/150 in all 9 | yes |
| V3 | U against the load | histogram slope and dump counts against bytes sent and per-connection counters (above); no K | yes |
| V4 | intervention removes the endpoint | I1 3/3: 182/182 refused on the length varint, max 24.4 MiB, probe 150/150, largest legitimate length 181 B | yes |
| V5 | first error + holder | first error with thread and stack at `:2945` in every T run; OOM dumps at 2 and 4 GiB (k − 1 lists + partial; at 2 GiB 1,857 MiB of chunks = 99 % of the 1,881 MiB live); GC log and end state at 8–30 GiB | yes |
| V6 | capacity settings at default | `getconf.txt` identical in all 26 run folders; `conf-diff.txt` = bring-up only | yes |
| V7 | budget | 2 GiB (standing rule) up to the JVM-default 30.0 GiB, all reaching the endpoint | yes |

### 3.2 Deviations from the design and notes

1. **O2 at 2 GiB in 3/3, stronger than the O1 baseline.**
   - Every T-2G run lost the accept loop ("DataNode is out of memory. Will retry in 30 seconds") and then the block-pool
     actor ("Exiting Datanode").
   - In T2G-1 the DataNode process exited. In T2G-2/3 the JVM stayed up with no block pool (a zombie), and probe writes
     were refused ("0 of the 1 minReplication nodes").
   - T-8G and UF-2 also lost a victim `WRITE_BLOCK` to `GC overhead limit exceeded` in its own xceiver.
2. **The endpoint burst also hits held connections.**
   - In T-4G, T-16G and UF the `GC overhead limit exceeded` burst hit held connections in the same second as the filling
     one. In UF-2/3 the first OOM in log order is in a held connection, 3 s after the 15th fill.
   - k is reported as the filling connection (T) or the number of filled connections (UF). All are caught in
     `DataXceiver.run`.
   - Tdef-2's k = 183 is the connection the DataNode was still reading when the heap ran out; the client had already
     written connection 184.
3. **CA's "flat over the hold" missed its < 1 MiB/min bound.**
   - Old gen rose +1.9 MiB/min (1,180.5 → 1,190.2 MiB, identical in all 3 runs).
   - The `byte[4096]` count was flat (+145), so the rise is non-chunk `byte[]` (per-thread and selector buffers), not
     header bytes.
   - The heap at n = 9 matches B + 9 U₁ within +0.3 %.
4. **CB heap rise per connection** was ≈ 1.3 MB (61.2 MiB at n = 31 against B ≈ 22–28 MiB), above the ≈ 1.04 MiB of
   §2.8. The chunk count, the prediction that carries the attribution, matched (+0.4 %). The rest is per-xceiver
   overhead (thread, selector, buffers).
5. **R0's T1 gate ended in `GC overhead limit exceeded`** rather than `Java heap space`, after 1.65 GB from one
   connection. It is the same site (`:2945`) and caught. The T arms' first OOMs were `Java heap space` except at 4 GiB
   (GC overhead) and in UF (GC overhead).
6. **F's prediction "heap back to B" was refuted: a leak beyond the connection.**
   - The second OOM, in `DataXceiver.run`'s `finally` (`updateCurrentThreadName("Cleaning up")`, `:337`), killed the
     thread before `dataXceiverServer.closePeer(peer)` (`:342`) and `decrReadWriteOpMetrics`.
   - The socket stayed open on the DataNode side. The `DataXceiver`, which keeps `previousOpClientName` (`:587`) = the
     256 Mi-char name (≈ 512 MiB `char[]`), stayed reachable after the client left: 533 MiB of old gen after a full GC
     at the end of R, with Active/ReadActiveXceivers stuck.
   - Holder by code reading: the `peersXceiver` entry that `closePeer` would remove. F had no end dump, so the holder is
     not confirmed by a dump.
   - This is supporting only and changes no verdict. It shows one complete op can pin ≈ 2 bytes of heap per wire byte
     **after** the connection is gone.
7. **I1-UF (optional) was not run.**
   - With a ≤ 64 KiB declared length (L0 ≤ 65,536) a UF connection is complete after 65,535 wire bytes, so it cannot be
     held: one trickle byte completes the message, and the op runs and closes, so the hold lasts ≈ 60–80 s.
   - Opening 4,097 connections at 0.25 s takes ≈ 17 min, so the §2.8 load (4,097 held) is not reachable as designed.
   - The OC5 residue stays an arithmetic note.
8. **F used 1 run and no OOM dump** (`DUMP` off for F in `spec-ext.txt`); the readings are the log, the `.out` file,
   the histogram and `GC.heap_info` at the end of R.
9. **A test copy of R0 (a)'s live dump** (`test/r0-a.hprof`, 180 MB) was used to check `dump-analyze.sh`. It was
   analysed (`logs/R0/dump-analysis-test-r0-a.txt`) and deleted at clean-up (logged in `deleted-dumps.txt`).
10. **No invalid runs.** No O6 or O8 occurred: no `Too many open files`, no native-thread failure, no attacker OOM, and no
    rejected preamble. No run was repeated.

**Left on `pc91`** (checked 2026-12-08 01:45 MST):
- **Processes:** no process of ours. `ps -u jason92` shows only the systemd user session; `jps` shows only itself; there
  is no DataNode, NameNode, `HeaderStall`, `DnProbe`, `jhat` or driver.
- **Lock and PID files:** `/mydata/s4/NODE-LOCK`, `/mydata/s4/DRIVER-B32.pid` and `DRIVER-B32-chain.pid` were removed.
- **Heap dumps:** all deleted after analysis (35, 20.9 GB).
- **`/mydata/jingsong-oom/B32/`** holds ≈ 55 MB:
  - `runs/`: 26 run folders with logs only (block data, name dirs and per-run conf copies deleted);
  - `harness/`: sources, classes, specs;
  - `i1/`: patch, patched classes, checks;
  - `excerpts/` (= this folder's `logs/`);
  - `batch.log`, `deleted-dumps.txt`.
- **Deleted:** the distribution copies `hadoop/` and `hadoop-i1/` (1.1 GB each) and `test/`.
- **Not touched:** `/mydata/jingsong-s4/hadoop-base`.

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md)). The 2 GiB runs reached
  O2, and the caught-OOM ruling of 2026-12-06 also covers the O1 runs.
- **Protocol status (detail):** `verified-OOM · deployment`.
  - **V1:** T-2G 3/3 (k = 15, 15, 15, all O2) and T-def 3/3 at the shipped heap (k = 185, 183, 185). T-4G, T-8G and
    T-16G reached it 1/1 each (k = 29, 50, 107).
  - **V2:** CA, CB and CC 3/3 each with no OOM.
  - **V3:** histogram and dump bytes ≈ bytes received (134.15 MB per 128 MiB connection; 7,970 chunks for 31 MiB under a
    2 GiB declared length). The DataNode's byte counters do not move.
  - **V4:** I1 (64 KiB `vintPrefixed` cap) 3/3 with no OOM: 182/182 refused, probe 150/150, largest legitimate header 181 B.
  - **V5:** first error and stack at `CodedInputStream.java:2945` under `OpReadBlockProto.parseFrom` ←
    `Receiver.opReadBlock(:151)`, plus OOM dumps at 2 and 4 GiB with k − 1 per-xceiver chunk lists.
  - **V6:** every capacity setting is at its default.
  - **V7:** 2 GiB up to 30.0 GiB.
- **Reason:**
  - **Mechanism.** Every DataTransferProtocol op on port 9866 is parsed with `parseFrom(vintPrefixed(in))`.
    `vintPrefixed` only wraps the stream in a `LimitInputStream` of the declared length, and the shaded protobuf 3.25.5
    has a size limit of 2³¹ − 1. A large field is read in 4 KiB chunks kept in a thread-local list until it is
    complete. Under the default `simple` auth this happens before any SASL step, block token or op logic.
  - **The attack.** A raw TCP client therefore declares ≈ 2 GiB and sends bytes. A 1-byte trickle every 20 s beats the
    60 s per-read timeout. Each xceiver keeps every byte received (≈ 1.00×; ≈ 17.9× with unknown fields).
  - **One connection is enough.** It alone exhausted a 2 GiB DataNode (R0 T1). Fifteen connections (k = 15, 3/3) or
    125.8 MB of unknown-field triplets (UF) did so with headroom to squeeze.
  - **What fails.** The OOM fires in the filling xceiver and is caught there, but the heap stays pinned. At 2 GiB the
    accept loop and then the block-pool actor ran out of memory in 3/3 runs: the DataNode left its block pool (one run
    the process exited, two left a zombie JVM), and other users' writes failed.
  - **Larger heaps.** At 4–30 GiB the endpoint is the same caught OOM with the DataNode up. At 8 GiB and in UF a victim
    write's own xceiver failed. At the shipped 30 GiB default the DataNode spent 81–91 % of the fill and 28–61 % of the
    following 5 min in full GC (worst minute ≈ 100 %), and 12–21 probe iterations per run timed out (partial service
    loss).
  - **Controls.** The same connections below the OOM point (CA), the same declared length with 1 MiB sent (CB) and
    completed headers (CC) give no OOM. A 64 KiB header-length cap (I1) removes it.
  - **Interpretation:** a missing size bound on a pre-authentication parse (unprotected accumulation). The only
    aggregate bound is the 4,096-peer limit, i.e. ≈ 8 TiB of potential headers.
- **Result:**
  - **Largest heap reaching the OOM:** the JVM default **30.0 GiB** (MaxHeapSize 32,210,157,568 B), k = 183–185 after
    ≈ 24.8 GB sent. Every budget tested reached it (2, 4, 8, 16, 30.0 GiB); there is **no boundary below the JVM
    default**.
  - **Loss of service to others:**
    - 2 GiB: **O2 in 3/3**. The block pool was lost ("Exiting Datanode"); the process exited in 1/3; writes failed.
    - 8 GiB and UF at 2 GiB: a victim write's xceiver OOM.
    - 30.0 GiB: probe `TIMEOUT`s under ≈ 100 %-STW minutes.
    - 4 and 16 GiB: none observed after the endpoint.
- **For retry:** not applicable.
- **Owner calls (§2.11), with evidence:**
  - **OC1 (U vs C) — the evidence supports U.** One connection alone reached the endpoint at 2 GiB (R0 T1: 1.65 GB on
    one connection → OOM). The 2 GiB verdict needs no multiplicity, and no capacity control exists on the path (`getconf`
    has no key; protobuf's limit is 2³¹ − 1).
  - **OC2 (caught OOM) — the 2 GiB verdict does not rest on the ruling.** The 2 GiB runs reached O2 in 3/3: the
    block-pool actor ended and, in T2G-1, the DataNode exited. At 4–30 GiB the endpoint is the caught xceiver OOM with
    the DataNode up (the 2026-12-06 ruling applies).
  - **OC3 (volume) — owner to confirm scope.**
    - T needs wire bytes ≈ 0.77–0.91 × the heap: 1.95 GB in 11 s at 2 GiB; 24.7–24.8 GB in 345–694 s at 30 GiB, over
      loopback.
    - UF needs 125.8 MB at 2 GiB (15.5× less).
    - F pins ≈ 2 heap bytes per wire byte even after the client leaves.
  - **OC4 (stage 3-b level) — the lowest level: no user, no NameNode.** The stall and UF connections are raw TCP to 9866:
    no NameNode RPC, no user name, no block or token. The SASL-protected variant is still code only; it was not run.
  - **OC5 (I1 cap) — 64 KiB is ample for legitimate headers; the UF residue is untested.** The largest legitimate header
    in 3 × (300 s of probe traffic) was 181 B, 362× under the cap. Whether 64 KiB bounds UF at 4,097 peers is not tested:
    I1-UF was not run, because a ≤ 64 KiB UF header completes and cannot be held (§3.2 note 7). The arithmetic residue
    (≈ 4.4 GiB at r ≈ 17) stands as a design note.
  - **OC6 (environment) — no run was limited by these settings.** `ulimit -n` 16384 and the transient systemd scope
    (`memory.max = max`, swap 0) were used. T-def held ≤ 335 connections, and no O6 occurred.
- **Node state:** see "Left on `pc91`" in §3.2. The node was clean and unlocked at 2026-12-08 01:45 MST.
