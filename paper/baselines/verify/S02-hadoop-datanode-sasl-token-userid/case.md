# S02-hadoop — WritableUtils.readString: a SASL token identifier that claims a 2 GiB string makes the DataNode's IPC reader allocate it before any check, and the Error ends the DataNode  <!-- file (if filed): hadoop/cases/WritableUtils.readString--datanode-sasl-token-claimed-length-ends-reader/WritableUtils.readString--datanode-sasl-token-claimed-length-ends-reader.md (BL1 verification; kept under ~/bl1-verify/S02-hadoop/) -->

| Field | Value |
|---|---|
| Case ID | `S02-hadoop` (BL1 verification case, DESIGN.md §3.4; direction label of the design: U = unprotected accumulation, the single-claimed-allocation kind of `hadoop:U3`; README "ID prefixes") |
| From | BL1 claim(s) `B040` (hadoop-b2-06; kit B, BL1-b code-paths prompt, ruled P by a1 and a2 with the holder rule) |
| Phase-1 case file | none (no phase-1 case has `WritableUtils.readString` or `readCompressedString` as its check; the phase-1 rows on `WritableUtils.java:124`, `:167`, `:183` are `3-reserve` rows of `stage3-ai-deep-read/queue-d.csv` without a case file). Related, not matching: `capacity-enforcement-exp/hadoop/stage3-ai-deep-read/cases/DEFAULT_MAX_LEN-readFields-maxLength--autonomous.md`, whose cap protects the NameNode's sibling parse on the same SASL path (§1.3) |
| System / pinned source | Hadoop 3.4.2 (`/mydata/baselines/src/hadoop`, `pom.xml:21` `<version>3.4.2</version>`); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on the pc nodes (node-requirements.md); OpenJDK 1.8.0 (1.8.0_514 recorded on `pc91` by B32) |
| Stage 1 (design) | phase-2 OOM agent, stage 1 only (BL1 verification brief `paper/baselines/prompts/VERIFY-STAGE1-BRIEF.md`), 2026-12-18; nothing run, no node logged in to |
| Stage 2 (verify) | pending (a fresh session) |
| Verdict | `pending` (design: designed; estimated positive) |
| Client type | malicious — an unauthenticated network client sends a hand-made 6-byte block-token identifier whose `userId` length field claims 2,147,483,632 bytes, inside an otherwise ordinary SASL DIGEST-MD5 exchange on the DataNode IPC port; a crafted declared length that no stock client produces (owner rule 2026-12-08) |

## Summary

- **Conclusion:** pending (stage 2). Designed, not excluded: the claimed holder has a reachable path into a shared
  daemon at shipped defaults with no credentials.
- **Hypothesis under test:** `WritableUtils.readString` reads a 4-byte length and runs `new byte[length]` before
  reading any byte of the string (`WritableUtils.java:123-126`), with no bound but the `int` range. Under the default
  `simple` authentication the DataNode's IPC server (port 9867) still offers SASL `TOKEN` (DIGEST-MD5) authentication,
  because it is always built with a `BlockPoolTokenSecretManager` (`DataNode.java:1937-1938`, `:1548`;
  `Server.java:3482-3486`). During the DIGEST-MD5 exchange, before any password is checked, the server decodes the
  client-chosen identifier with `BlockTokenIdentifier.readFields`. An identifier whose first byte is `0x00` takes the legacy
  branch, whose third field is `userId = WritableUtils.readString(in)` (`BlockTokenIdentifier.java:229-232`, `:242`).
  So a 6-byte identifier (`00 00 7F FF FF F0`) makes the DataNode request one 2,147,483,632-byte array.
- **Predicted endpoint:** at DataNode heaps up to about 3 GiB, `OutOfMemoryError: Java heap space` at
  `WritableUtils.readString(WritableUtils.java:125)` on thread `Socket Reader #1 for port 9867`. Every handler on the
  way catches only `IOException` or `Exception`, so the Error reaches the reader loop's `catch (Throwable)`, which logs
  "Bug in read selector!" and calls `ExitUtil.terminate(1, …)` (`Server.java:1522-1524`). The DataNode process exits
  with status 1 a few seconds after one ≈ 200-byte exchange, and other users' reads from it fail.
- **Root cause (as claimed, to be tested):** unprotected amplification: a client-chosen length drives one heap
  allocation of up to 2 GiB from a few bytes sent (≈ 10⁷ ×). No control covers it: `ipc.maximum.data.length` charges
  frame bytes, and the 1 MiB `Text.DEFAULT_MAX_LEN` cap that guards the NameNode's delegation-token identifiers on the
  same SASL path does not apply to `BlockTokenIdentifier`. The capped variant `WritableUtils.readStringSafely`
  (`:484-497`, HADOOP-6224) exists, but this caller does not use it. Interpretation: suspected implementation defect.

## 1. Candidate

### 1.1 The claim (quoted from `~/bl1-verify/S02-hadoop/input.md`)

> ## Claim B040 (hadoop-b2-06)
>
> - constraint: (none named)
> - location: WritableUtils.java:125
>
> Claim text, as the analysis wrote it:
>
> > `WritableUtils.readCompressedString` and others | `WritableUtils.java:125`

Adjudicator a1 ruled P:

> Location is WritableUtils.readString's new byte[length] (WritableUtils.java:125), reached from Client.java:1929-1930 (malicious server) and Writable RPC; no cap. (readCompressedString itself goes through :37-48, also uncapped.)

Adjudicator a2 ruled P:

> WritableUtils.readString allocates new byte[in.readInt()] before readFully (WritableUtils.java:123-126); readCompressedString goes through readCompressedByteArray (:37-42); no cap.

Paths: the adjudicators' rulings are the two quoted blocks above, as `input.md` records them (kit B, BL1-b,
holder rule).

### 1.2 What the claim names, checked against the pinned source

Paths: common = `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/`.

- **The holder (claim location):** common `io/WritableUtils.java:122-128`, `readString`: `int length = in.readInt();`
  (`:123`), `-1` → null (`:124`), `byte[] buffer = new byte[length];` (`:125`) **before** `in.readFully(buffer)` (`:126`).
  `readCompressedString` (`:87-91`) goes through `readCompressedByteArray` (`:36-52`): `new byte[length]` at `:39` before
  `readFully` at `:40` (and a second `new byte[length]` at `:42`, reached only if `:40` succeeds). Neither has a bound;
  a negative length gives `NegativeArraySizeException` (an `Exception`). The capped sibling
  `readStringSafely(in, maxLength)` (`:484-497`) exists and is used only by `ShuffleHeader.java:66`.
- **The claim names no constraint and no caller.** Stage 1 therefore had to find a caller through which the holder is
  reachable in a shared daemon at shipped defaults. Every non-test caller of the `readString` /
  `readCompressedString` family in 3.4.2 was read:

| Caller (`file:line`) | Input | Reachable from a client in a shared daemon at defaults? |
|---|---|---|
| `BlockTokenIdentifier.readFieldsLegacy` (`hadoop-hdfs-client/.../security/token/block/BlockTokenIdentifier.java:242`, `:243`, `:262`) | a token identifier | **yes: DataNode IPC SASL `TOKEN` (DIGEST-MD5), pre-auth** (§2.1). The other DataNode parses are off at defaults: `DataNode.checkBlockToken`/`DataXceiver` parse only `if (isBlockTokenEnabled)` (`DataNode.java:2506`, `:3568`; `dfs.block.access.token.enable` = false, `hdfs-default.xml:634-635`); `SaslDataTransferServer` only with `dfs.data.transfer.protection` set. **Chosen path.** |
| `Client.java:1929-1930` (a1's path) | the first response a server sends to an IPC **client** (pre-v9 error, `length == -1`) | the victim is whichever process connects to an attacker-run server. A shared daemon connects only to cluster daemons whose addresses it gets from the cluster (RM `AMLauncher` → NM; DN → NN and other DNs). Reaching it means first registering a fake NodeManager or DataNode and getting work routed to it. That is a chain the claim does not describe; **not designed** (§1.5). |
| Writable RPC (a1's path) | `RPC_WRITABLE` requests | the server accepts `RPC_WRITABLE` only if `WritableRpcEngine` was initialised in that JVM (static block `WritableRpcEngine.java:64-82` → `Server.registerProtocolEngine`; else "Unknown rpc kind", `Server.java:2872-2880`). Every NN/DN/RM/NM/JHS protocol sets `ProtobufRpcEngine2` (e.g. `DataNode.java:1535`); the only engine fallback to `WritableRpcEngine` is `RPC.getProtocolEngine` for a protocol with no engine set (`RPC.java:221-229`), which no daemon protocol uses. Its parameters also go through `ObjectWritable`/`UTF8`, not `WritableUtils.readString`. **Not designed**; optional probe P-W (§2.8) checks the rpc kind is refused. |
| `Configuration.readFields` → `readCompressedStringArray` → `readCompressedString` (`conf/Configuration.java:3950-3962`, `:3957`) | a serialized `Configuration` | RM `BuilderUtils.parseTokensConf` (`hadoop-yarn-server-common/.../BuilderUtils.java:515-527`), called only inside `if (UserGroupInformation.isSecurityEnabled())` (`RMAppManager.java:393-399`, `RMAppImpl.java:1126-1133`): needs Kerberos, a non-default security setting (node-requirements.md). FedBalance / RBF balance are optional tools. **No default path for `readCompressedString`.** |
| `AbstractDelegationTokenSecretManager.DelegationTokenInformation.readFields` (`:750-758`, `:757`) | token-store records | written by the daemon itself (state store / fsimage), not by a client: out of scope (README). |
| `FSDirErasureCodingOp.java:476`, `ContentSummaryComputationContext.java:188` | the `system.hdfs.erasurecoding.policy` xattr value | written by the NameNode itself; no user, the superuser included, may set a `system.` xattr (`XAttrPermissionFilter.java:64-94`; constant `HdfsServerConstants.java:392-393`). Out of scope. |
| MapReduce `JobInfo`, `TaskReport`, `TaskCompletionEvent`, `QueueAclsInfo`, `FileSystemCounterGroup`; `EnumSetWritable`; distcp `CopyListingFileStatus`; streaming `TypedBytes*`; mawo `TaskStatus`; `PBImageTextWriter` | Writable MR records, job-side tools, optional apps, the offline image viewer | the job's own processes or offline tools: self-limited / not a shared daemon (README rule 2026-12-07). |

### 1.3 Phase-1 case and stage 4

- No phase-1 case file has this check. The rows `WritableUtils.java:124#1` (`readString`, `length == -1`),
  `:167#1`, `:183#1` are `3-reserve` rows of `queue-d.csv` (lines 2275-2277) with no case file. Row 74 of
  `queue-abc.csv` (`readStringSafely`, `length > maxLength`, a calibration anchor) is the capped variant.
- Related phase-1 case `DEFAULT_MAX_LEN-readFields-maxLength--autonomous` (constraint `Text.DEFAULT_MAX_LEN` = 1 MiB).
  Its scope names the SASL DIGEST token path (`SaslRpcServer.java:197`) for **delegation-token** identifiers, where
  `AbstractDelegationTokenIdentifier.readFields` caps owner/renewer/realUser. Its stage 4 measured the NameNode. It does
  not cover `BlockTokenIdentifier`, which the DataNode decodes on the same SASL path through the uncapped
  `WritableUtils.readString`. The optional arm P-NN (§2.8) uses that capped sibling as a protected-path comparison.

### 1.4 Relation to the verified cases (`paper/baselines/reference-2026-12-17.csv`, `set` = `R`, hadoop)

- **No verified case shows this holder.** The closest is **`hadoop:U3`** (`Token.readFields--amlauncher-claimed-token-length-halts-rm`):
  the same *shape* (a client-claimed length allocated before the bytes are read, on a thread where an Error ends the
  daemon). But its holder is `Token.java:311` / `Text.java:331` in the ResourceManager's AM launcher, reached by a job
  submitter. This case's holder is `WritableUtils.java:125`, in the DataNode's IPC reader, reached by an unauthenticated
  client. The two share no allocation site, daemon, interface or Error handler.
- **`hadoop:C1`** (`ipc.maximum.data.length--stalled-frame-per-connection`): its holder is the IPC frame buffer
  `Server.Connection.data` (bounded by `ipc.maximum.data.length`). Here the frames are about 100–300 B, and the claimed
  array is outside that cap's charge. Isolation: the intervention changes only `WritableUtils.readString` and leaves
  `ipc.maximum.data.length` at its default; the harness records the bytes sent per run.
- **`hadoop:B32`** (`DataTransfer.vintPrefixed--unbounded-op-header-held-per-xceiver`): the same daemon (DataNode), but
  port 9866 (DataTransferProtocol), protobuf `CodedInputStream` chunks held per xceiver. Isolation: the harness opens
  no DataTransferProtocol connection. Only the victim probe client reads normally through 9866, the same in every arm.
- `hadoop:U6`, `U31` (NameNode `Server` response queue / Responder): the response side, not involved (the connection
  ends before any call or response). The other verified Hadoop cases (U2, U4, C5, C7, B8, B9, B10, S1, B30, U11, B13,
  U12, B33, U34) concern other holders and daemons.

### 1.5 Not designed (recorded so stage 2 and the owner can see them)

- a1's `Client.java:1929-1930` path (a shared daemon as the victim client of a fake NM/DN), §1.2.
- Arrays of a claimed count on the same parse that are **not** `WritableUtils.java:125` and not the claim:
  `new StorageType[length]` and `new String[length]` in `BlockTokenIdentifier.readFieldsLegacy` (`:252-253`,
  `:259-260`), and `handshakeMsg = new byte[handshakeMsgLen]` (`:266-268`). Also `WritableUtils.readStringArray`'s /
  `readCompressedStringArray`'s `new String[len]` (`:165-172`, `:181-188`). A reference array of 2³¹−1 entries is
  about 8 GiB, so these could reach larger heaps. That is a mechanism the claim does not make: if stage 2 sees one of them
  in a dump, propose it to the owner as a new holder (playbook stage 2, step 5).

### 1.6 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-18, public REST API `https://issues.apache.org/jira/rest/api/2/search`, requests made one after
another (≥ 2 s apart), scope `project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P`) unless noted.

| # | JQL | Hits | On point |
|---|---|---|---|
| q1 | `P AND text ~ "WritableUtils.readString"` | 9 | none on point; related: HDFS-15191 (EOF reading the legacy `BlockTokenIdentifier`, fixed 3.3.0/3.2.2), HDFS-11026 (protobuf `BlockTokenIdentifier`, the legacy/protobuf first-byte switch, fixed 3.0.0-alpha4), HDFS-16644 (a misread legacy identifier gives a bogus SASL QOP that crashed DataNodes; fixed 3.4.2 by validating the QOP); off point: HADOOP-6498, HADOOP-7456, HDFS-7866, MAPREDUCE-7430, HADOOP-9151, HDFS-11072 |
| q2 | `P AND text ~ "BlockTokenIdentifier" AND (text ~ OutOfMemoryError OR text ~ OOM OR text ~ "heap space")` | 1 | none (HDFS-2246, short-circuit reads) |
| q3 | `P AND text ~ "Bug in read selector"` | 3 | none (HDFS-918, HADOOP-13836, HDFS-7915) |
| q4 | `P AND (text ~ "SaslRpcServer" OR text ~ "getIdentifier" OR text ~ "DIGEST-MD5") AND (text ~ OutOfMemoryError OR text ~ OOM OR text ~ "denial of service" OR text ~ DoS)` | 6 | none (HADOOP-9421, HDFS-15651, HDFS-779, HDFS-5124, HADOOP-19415, HADOOP-12563) |
| q5 | `P AND summary ~ "WritableUtils"` | 5 | **HADOOP-6224** related (added `readStringSafely`, a bounded read, for MAPREDUCE-318, fixed 0.21.0; `readString` unchanged, other callers not discussed); HADOOP-12465, HADOOP-4154, HADOOP-6381, HADOOP-2469 off point |
| q6 | `project in (HADOOP, HDFS) AND text ~ "readFieldsLegacy"` | 2 | HDFS-15191, HDFS-11026 (related, as q1) |
| q7 | `project in (HADOOP, HDFS) AND summary ~ "DataNode" AND summary ~ "token" AND summary ~ (OOM/OutOfMemoryError/crash/exit/shutdown)` | 0 | — |

One further query (a nested `readFieldsLegacy OR block-token` JQL) returned HTTP 400 and is not counted.
**Stage-1 prior-art verdict: `new`.** No issue reports a claimed-length allocation in `WritableUtils.readString` or in
the DataNode's SASL token-identifier parse. HADOOP-6224 shows the bounded read was known and added for one caller.
HDFS-16644 shows that a misparsed legacy block-token identifier has crashed DataNodes before, by a different mechanism
(QOP). Picked as a normal candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation — amplification of one claimed allocation**, as `hadoop:U3`; technique note: `bypass-playbook.md` "accounting mismatch" for the claim-vs-bytes ratio only; no multiplicity, §2.4)

Paths: common = `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/`, hdfs =
`hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/`, client =
`hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/`.

1. **TOKEN auth is on at defaults.** `DataNode.startDataNode` always creates a `BlockPoolTokenSecretManager` ("required to
   create ipc server", hdfs `server/datanode/DataNode.java:1937-1938`) and `initIpcServer` passes it to the IPC server
   (`:1540-1548`) on `dfs.datanode.ipc.address` = `0.0.0.0:9867` (`hdfs-default.xml:141-142`), whether or not block tokens
   are enabled. `Server.getAuthMethods` puts `TOKEN` first whenever a secret manager is set, then the configured `SIMPLE`
   (common `ipc/Server.java:3472-3490`). `dfs.block.access.token.enable` = false (`hdfs-default.xml:634-635`) only leaves
   the manager without keys (`DataNode.java:2116-2124`).
2. **Unauthenticated SASL.** A client connects, sends the connection header with auth protocol SASL (accepted for any
   auth protocol other than an unenabled NONE, `Server.java:2567-2593`), and sends NEGOTIATE. Because `TOKEN` is enabled,
   the server creates the DIGEST-MD5 `SaslServer` and sends its first challenge in the negotiate response
   (`Server.java:2603-2620`; `security/SaslRpcServer.java:98-101`, `:131-133`: protocol `""`, server id `default`). The
   client sends INITIATE with `TOKEN`/`DIGEST-MD5` and a digest-response whose `username` is the base64 of an identifier
   it chose. The server handles it with `processSaslToken` → `saslServer.evaluateResponse` (`Server.java:2347-2376`,
   `:2387-2396`), all on the connection's reader thread (`Listener.doRead` → `readAndProcess` → `processOneRpc` →
   `processRpcOutOfBandRequest` → `saslReadAndProcess` → `saslProcess` → `processSaslMessage`, `:1650`, `:2478`, `:2785-2808`,
   `:2984-3004`, `:2178-2195`, `:2242-2318`, `:2327-2385`).
3. **Identifier decoded before the password is checked.** The JDK's `DigestMD5Server` checks the response format (nonce,
   nc, digest-uri), then calls the callback handler for the password. `SaslDigestCallbackHandler.handle` →
   `getIdentifier(nc.getDefaultName(), secretManager)` (`SaslRpcServer.java:294-317`) → `secretManager.createIdentifier()`
   = `new BlockTokenIdentifier()` (hdfs `security/token/block/BlockPoolTokenSecretManager.java:68-70`) →
   `tokenIdentifier.readFields(new DataInputStream(new ByteArrayInputStream(tokenId)))` (`SaslRpcServer.java:192-204`).
   Nothing about the identifier has been verified at this point. Its length is bounded only by the JDK's 4,096-byte
   digest-response limit.
4. **Allocation from the claim.** `BlockTokenIdentifier.readFields` copies the remaining bytes (`IOUtils.readFullyToByteArray`,
   a few bytes, common `io/IOUtils.java:504-514`), peeks the first byte and takes `readFieldsLegacy` when it is ≤ 0
   (client `security/token/block/BlockTokenIdentifier.java:212-235`). Legacy reads `expiryDate` (vlong, `0x00`), `keyId`
   (vint, `0x00`), then `userId = WritableUtils.readString(in)` (`:239-242`) → `in.readInt()` = L (`WritableUtils.java:123`)
   → `new byte[L]` (`:125`) **before** `readFully` (`:126`). The identifier `00 00 7F FF FF F0` (6 bytes) claims
   L = 2,147,483,632.
5. **Fatal error path.** If the JVM cannot create the array it throws `OutOfMemoryError`: "Java heap space" after a full
   GC when L fits the JVM's array limit (HotSpot JDK 8: 2,147,483,645), or "Requested array size exceeds VM limit" above it.
   Nothing on the way catches an `Error`: `DigestMD5Server` wraps only `UnsupportedCallbackException`/`IOException` around
   the callback; `getIdentifier` catches `IOException` (`SaslRpcServer.java:199-202`); `saslProcess` catches `IOException`
   (`Server.java:2253`, `:2295`); `processOneRpc` catches `RpcServerException` (`:2810`); `Listener.doRead` catches
   `Exception` (`:1654`). The Error reaches `Reader.doRunLoop`'s `catch (Throwable re)`: `LOG.error("Bug in read selector!", re);
   ExitUtil.terminate(1, "Bug in read selector!")` (`:1522-1524`) → `System.exit(1)` (common `util/ExitUtil.java:233-272`,
   `:380-382`; `systemExitDisabled` is false in a daemon). The DataNode's single reader thread
   (`ipc.server.read.threadpool.size` = 1, `core-default.xml:2577-2578`; threads named "Socket Reader #1 for port 9867",
   `Server.java:1441-1444`) is the thread that dies, so the IPC server stops even before the process exits.
6. **When the allocation fits** (L below the free old generation): the array is allocated and zeroed, `readFully` throws
   `EOFException` → `InvalidToken` ("Can't de-serialize tokenIdentifier") → `SaslException` → `FATAL_UNAUTHORIZED`; the
   connection is closed and the array becomes garbage. Nothing accumulates, and the single reader serialises connections,
   so claims cannot overlap.

Direction: no control's contract covers this allocation (D1, §2.2). By the protocol this is **unprotected accumulation**,
of the amplification kind (no applicable control; the only bound is implicit: the `int` range and the JVM array limit).
U/K ratio: about 2³¹ claimed bytes against ≈ 6 identifier bytes (≈ 200–300 bytes on the wire). The isolated variable is
the **claimed length L**, at a fixed identifier shape and k = 1 connection; the budget varies by arm.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 claimed string array** | `new byte[L]` at `WritableUtils.java:125` (via `BlockTokenIdentifier.java:242`); owner: the stack frame of `getIdentifier` on the reader thread; garbage when the `EOFException` unwinds | **none**: no length check; implicit bound `int` ≤ 2³¹−1 and the JVM array limit 2,147,483,645 | one array per connection (the first claim stops the parse); one reader thread serialises connections | none | transient (allocation + zeroing, ≈ 0.2–1 s for 2 GiB) | DataNode Java heap (`-Xmx` per arm); not direct memory |
| **D2 request frame** (`ipc.maximum.data.length`, C1's holder) | `Server.Connection` data buffer per frame | 134,217,728 B per frame, hard (`core-default.xml:2585-2586`) | per connection | — | per frame | covers the ≈ 100–300 B SASL frames, **not** D1 (claim ≠ bytes) |
| **D3 DIGEST-MD5 response size** | JDK `DigestMD5Server` | 4,096 B per response | per exchange | — | — | bounds the identifier **bytes** (6 B here), not the claim |
| **D4 `Text.DEFAULT_MAX_LEN`** (phase-1 constraint) | `AbstractDelegationTokenIdentifier.readFields` | 1,048,576 B per Text field | NameNode/RM/JHS delegation-token identifiers only | — | — | does **not** apply to `BlockTokenIdentifier` (listed to show it is not this path; P-NN uses it) |
| **D5 Error handling** | `Reader.doRunLoop` `catch (Throwable)` → `ExitUtil.terminate(1)` | not a control: turns one refused allocation into the loss of the DataNode | per daemon | — | — | — |

Existing verdicts are leads only. Every row was re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`, copied per run
  (`cp -a … /mydata/jingsong-oom/S02-hadoop/<run>/hadoop`); unpatched in test and control arms. I1 uses a separate copy
  with one patched class (§2.8). Record `git -C /mydata/jingsong-s4/hadoop-base rev-parse HEAD`, OS, kernel, `swapon --show`,
  the DataNode's cgroup and `memory.max` (no limit expected).
- **JDK and GC:** OpenJDK 1.8.0 (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`; record `java -version`). The shipped
  `hadoop-env.sh` sets no GC flag and no `-XX:OnOutOfMemoryError`/`ExitOnOutOfMemoryError`, so JDK 8's **Parallel GC**
  applies (`NewRatio` = 2: young max ≈ H/3, old max ≈ 2H/3). Record `jcmd <pid> VM.flags` (`UseParallelGC`, `MaxHeapSize`,
  `MaxNewSize`, `OldSize`).
- **Capacity constraints (all at shipped defaults; V6):** none bounds D1 (§2.2). On the path, recorded with
  `hdfs getconf -confKey`: `hadoop.security.authentication` = `simple`; `hadoop.security.authorization` = false;
  `hadoop.rpc.protection` = `authentication`; `dfs.block.access.token.enable` = false;
  `ipc.server.read.threadpool.size` = 1; `ipc.maximum.data.length` = 134217728; `dfs.datanode.handler.count` = 10;
  `dfs.datanode.ipc.address` = `0.0.0.0:9867`; `ipc.server.max.connections` = 0. None derives from the heap.
- **Bring-up settings (environment, not capacity):** the node-requirements.md one-node layout. One NameNode and one
  DataNode on the victim node, `fs.defaultFS=hdfs://<node>:8020`, `dfs.namenode.name.dir`, `dfs.datanode.data.dir`,
  `hadoop.tmp.dir`, `HADOOP_LOG_DIR`, `HADOOP_PID_DIR` under the run folder, `dfs.replication=1` (one DataNode; topology,
  recorded), `hdfs namenode -format` per run. No YARN. Full `*-site.xml` diffs kept in the run folder.
- **Budget (V7): the DataNode Java heap**, set per arm with `HDFS_DATANODE_OPTS="-Xmx<H>"` (`HADOOP_HEAPSIZE_MAX` unset as
  shipped, `hadoop-env.sh:77-79`), labelled *explicit deployment budget*:
  - **2 GiB**: the standing rule's ideal and a common DataNode heap. Main condition for V1–V5.
  - **3 GiB, 3.5 GiB, 4 GiB**: upward/boundary search for the "Java heap space" flavour (§2.4).
  - **JVM default** (no `-Xmx`, as shipped): ¼ of RAM, 30.0 GiB measured on these nodes by B32/C1 (record
    `MaxHeapSize`). Used for the supporting VM-limit arm only.
  - NameNode heap fixed at `-Xmx2g` in every arm (not the victim; recorded). Direct memory not involved. No container
    limit; the DataNode runs under `systemd-run --user --scope -p MemorySwapMax=0` (HANDOFF "Nodes and access").
- **Instrumentation flags (no effect before the failure):** `-Xloggc:<run>/gc-dn.log -XX:+PrintGCDetails
  -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime`; `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/`
  in the 2 GiB arms; JFR `-XX:+UnlockCommercialFeatures -XX:+FlightRecorder` (only if the JDK needs the unlock flag) with
  `-XX:StartFlightRecording=settings=profile,dumponexit=true,filename=<run>/dn.jfr` for the `jdk.ObjectAllocationOutsideTLAB`
  events (size and stack of D1 when it is allocated). If JFR is not available in the node's JDK, say so and rely on the GC
  log and `jstat` (§2.6).

### 2.4 Ceiling arithmetic

One claimed array per connection, no overlap (one reader thread; the array dies with its parse), so the whole demand is
max(L) + baseline. A 2 GiB array cannot go in the young generation (≤ H/3) and needs one contiguous old-generation
object, so OOM iff L + 16 B > free old generation after a full GC ≈ 2H/3 − B_live, where B_live is the DataNode's live
heap (expected 30–150 MiB on an empty one-DataNode cluster; measured per run before the trigger with `jstat -gcold`).

| Heap H | Old max ≈ 2H/3 | L = 2,147,483,632 (T-HS) | L = 805,306,368 (C-fit) |
|---|---|---|---|
| 2 GiB | 1.33 GiB | OOM ("Java heap space") | fits → allocated, EOF |
| 3 GiB | 2.00 GiB | OOM (2.00 GiB − B_live < 2 GiB) | fits |
| 3.5 GiB | 2.33 GiB | fits → allocated, EOF; no OOM | fits |
| 4 GiB | 2.67 GiB | fits; no OOM | fits |

L = 2,147,483,647 (T-VM) is above the JVM limit: "Requested array size exceeds VM limit" at every heap. Predicted
"Java heap space" boundary for T-HS: H in (3, 3.5] GiB (U3 measured the same boundary for the same array size and GC).

### 2.5 Workload and environment

- **Node:** one of `pc91`, `pc82`, `pc72`, `pc75`, `pc99` (x86, 125 GiB; node-requirements.md). Take the node lock
  `/mydata/s4/NODE-LOCK` and check that nothing else runs there (`jps`, `ps -eo cmd`). Run data under
  `/mydata/jingsong-oom/S02-hadoop/<run>/`, never on `/proj`.
- **Victim:** the DataNode (foreground `hdfs datanode` under the scope above, in a wrapper that records its exit status
  and the time of exit), after the NameNode is up and the DataNode has registered (`hdfs dfsadmin -report` shows 1 live).
  **Fixture:** `/data/f1`, a 64 MiB file written before the trigger, as the probe's target.
- **Attacker harness `S02Trigger`** (≈ 60 lines of Java, compiled with `javac -cp $(hadoop classpath)` and run with
  `-Xmx256m`, log level INFO, from the victim node or another node on the same LAN; record which). Arguments: DataNode
  host:port, L, mode. It builds the 6-byte identifier `00 00` + big-endian `int` L (mode `claim`), or a well-formed legacy
  identifier with `userId` = "u", `blockPoolId` = "BP-none" (mode `small`). It makes
  `Token<BlockTokenIdentifier>(identifier, new byte[20], BlockTokenIdentifier.KIND_NAME, new Text("<host>:9867"))` and adds
  it to `UserGroupInformation.createRemoteUser("mallory")`. Inside `ugi.doAs` it calls
  `new ClientDatanodeProtocolTranslatorPB(addr, ugi, conf, NetUtils.getDefaultSocketFactory(conf)).getDatanodeInfo()`
  (client `protocolPB/ClientDatanodeProtocolTranslatorPB.java:128-131`). A simple-auth client with a token in its UGI tries
  SASL (common `ipc/Client.java:452-456`), `BlockTokenSelector` picks the token by kind (client
  `security/token/block/BlockTokenSelector.java`), and the JDK DIGEST-MD5 client builds a well-formed response with the
  identifier as username. Client-side settings only: `ipc.client.connect.max.retries=0`. The harness never decodes the
  identifier (no `Token.toString`, no DEBUG); if the harness itself throws an `OutOfMemoryError`, the run is invalid.
  It prints the bytes it wrote and read (a counting socket factory or `ss -ti` on the connection) and the exception it got.
  Fallback if the Hadoop client refuses to send the crafted token: a raw-socket driver of the same exchange (connection
  header `hrpc` v9, SASL NEGOTIATE, INITIATE with `javax.security.sasl.Sasl.createSaslClient("DIGEST-MD5", null, "", "default", …)`),
  recorded as an amendment.
- **Victim-user probe (blast radius):** a second client as user `alice` runs `hdfs dfs -cat /data/f1 > /dev/null` every 2 s
  from 30 s before the trigger to 120 s after it, and logs success/failure and latency. On a one-DataNode cluster, losing
  the DataNode makes every read of `/data/f1` fail. The probe is identical in every arm.
- **Multiplicity:** k = 1 connection per run (no concurrency arm: one reader thread, transient array, §2.1 step 6).

### 2.6 Instruments (U independent of K)

- **U (D1):** for a refused allocation, the OOM's own stack in the DataNode log/stdout, which gives the requested site.
  The size is the harness's L, cross-checked from the identifier bytes saved by the harness. For an allocation that fits
  (C-fit, T-HS above the boundary): the JFR `ObjectAllocationOutsideTLAB` event (`byte[]`, size, stack through
  `WritableUtils.readString:125`) and the old-generation step in the GC log / `jstat -gcold <pid> 100` (sampling every 100 ms
  from 10 s before the trigger to the exit or 60 s after).
- **K:** none exists for D1 (no counter). For D2, the bytes sent per connection (harness) are recorded to show the frame cap
  charged ≈ 100–300 B.
- **Process and service:** DataNode PID liveness every 1 s, exit status and time from the wrapper; `jcmd <pid> VM.flags`
  at start; the DataNode log lines "Bug in read selector!", "Exiting with status 1", `SHUTDOWN_MSG`; port 9867/9866 state
  (`ss -ltn`); the probe log; `hdfs dfsadmin -report` 60 s and 120 s after the trigger.
- **Heap dump** (`HeapDumpOnOutOfMemoryError`, 2 GiB arms): written when the allocation fails. Expected to show only the
  baseline (the refused array never exists). It is kept as V5's "dump at failure": it shows that no other holder fills
  the heap (largest classes, total live). Analysed, then deleted (size and sha256 prefix kept).

### 2.7 Predicted response and stopping budget

- **T-HS** (L = 2,147,483,632) at 2 GiB and 3 GiB: within 5 s of the harness's INITIATE,
  `java.lang.OutOfMemoryError: Java heap space` on "Socket Reader #1 for port 9867", stack top
  `WritableUtils.readString(WritableUtils.java:125)` ← `BlockTokenIdentifier.readFieldsLegacy(:242)` ← `readFields(:232)` ←
  `SaslRpcServer.getIdentifier(:197)` ← `SaslRpcServer$SaslDigestCallbackHandler.handle(:316)` ←
  `com.sun.security.sasl.digest.DigestMD5Server…` ← `Server$Connection.processSaslToken` … ← `Server$Listener.doRead(:1650)`.
  Then "Bug in read selector!" and `ExitUtil` "Exiting with status 1: Bug in read selector!", `SHUTDOWN_MSG`, and the
  DataNode process gone (exit status 1) within 35 s (`hadoop.service.shutdown.timeout` 30 s for hooks). The probe fails
  from the trigger on; the harness gets a connection reset or EOF. If the process has not exited 60 s after the Error,
  take `jstack`, record "reader dead, process hung", and stop it. The endpoint is still the OOM on the reader, with the
  IPC server lost.
  At 3.5 GiB and 4 GiB: no OOM. The array is allocated (JFR/GC log ≈ 2 GiB step), the harness gets an `InvalidToken` /
  "Can't de-serialize tokenIdentifier" SASL error, the DataNode stays up, and the probe keeps succeeding.
- **Stopping budget:** each run ≤ 5 min from DataNode start; whole stage 2 ≤ 3 h of node time and ≤ 40 runs; no
  escalation after an OOM (one trigger per run, no retry inside a run); everything the run started is stopped and the node
  lock released after each run.

### 2.8 Arms, controls and intervention

All on the same node, build (except I1), configuration and probe, from clean starts (fresh run folder, NameNode format,
fixture written, DataNode fresh JVM).

| Arm | L / mode | Heap | Runs | Role | Predicted |
|---|---|---|---|---|---|
| **R0** reachability | `small` (well-formed legacy identifier) | 2 GiB | 1 (first) | design step 2: the path is reached | harness gets a SASL error. The DataNode logs at INFO "readAndProcess from client … threw exception [java.lang.IllegalArgumentException: Block pool BP-none is not found]" (`Server.java:1654-1658`; `BlockPoolTokenSecretManager.java:53-58`). That line shows `getIdentifier` parsed the identifier and reached `retrievePassword`. The DataNode stays up. If no such line appears (TOKEN not offered or the client fell back to SIMPLE), stop: the run is invalid and the design needs an amendment (raw driver). |
| **T-HS** test | `claim`, L = 2,147,483,632 | 2 GiB | 3 | V1, V3, V5 | OOM "Java heap space" at `:125`, DataNode exits 1 (§2.7) |
| **T-HS-up** budget search | same | 3 GiB ×3, 3.5 GiB ×3, 4 GiB ×1 | 7 | V7: largest heap reaching the endpoint | OOM at 3 GiB (3/3); none at 3.5 and 4 GiB (boundary (3, 3.5] GiB). If 3.5 GiB also OOMs, continue 4 → 6 → 8 GiB (1 run each) until it stops |
| **C-fit** matched control | `claim`, L = 805,306,368 (768 MiB) | 2 GiB | 3 | V2 (matched payload: same shape and bytes sent, claim below free heap) | allocated (≈ 768 MiB old-gen step, JFR event at `:125`), `InvalidToken`, DataNode up, probe unaffected |
| **C-small** control | `small` | 2 GiB | 3 | V2 (well-formed identifier, same exchange) | as R0; DataNode up |
| **I1** intervention | `claim`, L = 2,147,483,632 | 2 GiB | 3 | V4 | patched `WritableUtils.readString` (below) rejects the length with an `IOException` → `InvalidToken`; no allocation (no JFR event, no old-gen step), DataNode up, probe unaffected |
| *T-VM* supporting | `claim`, L = 2,147,483,647 | 2 GiB ×1, JVM default (30.0 GiB) ×3 | 4 | supporting only: the VM-limit flavour, which the 2026-12-10 ruling no longer counts as a heap OOM; reported separately and flagged because the process is lost | "Requested array size exceeds VM limit" at `:125`, DataNode exits 1 at every heap |
| *P-NN* optional supporting | the same claim encoded for the NameNode's capped sibling: `HDFS_DELEGATION_TOKEN` identifier, version `0x00` then owner length vint 2,147,483,632, sent to the NameNode's 8020 with `ClientProtocol` | NN 2 GiB | 1 | protected-path comparison on the same SASL path (D4) | `Text.readFields(in, DEFAULT_MAX_LEN)` rejects the length; no allocation; NameNode up |
| *P-W* optional probe | one hand-made `RPC_WRITABLE` request header (rpcKind 2) to the DataNode 9867 and the NameNode 8020 | — | 1 each | checks §1.2's Writable-RPC reading | "Unknown rpc kind" fatal response (`Server.java:2872-2880`), nothing deserialised |

- **Intervention I1** (diagnostic patch, separate build; save the exact diff as `harness/I1-WritableUtils.diff`): in
  `WritableUtils.readString`, after `int length = in.readInt();`, add
  `if (length < -1 || length > (1 << 20)) throw new IOException("readString: length " + length + " out of range");`
  (a 1 MiB bound, the same size as `Text.DEFAULT_MAX_LEN`). Compile the one class against the distribution's jars with
  `javac -source 8 -target 8`, replace it in a copy of `share/hadoop/common/hadoop-common-3.4.2.jar` (`jar uf`) in a separate
  distribution copy, and check with `javap -c` that the constant is present and with sha256 that the class in the jar is
  the compiled one. The patch acts only on the claimed holder: `ipc.maximum.data.length` (C1), DataTransferProtocol (B32)
  and `Text.DEFAULT_MAX_LEN` are untouched. The original failure must be reproduced on the unmodified build (T-HS) in the
  same session. Throughput check: in I1 the probe's success rate must match C-small's, so the patch must not stop useful
  work.
- **Order:** R0, T-HS ×3, C-fit ×3, C-small ×3, I1 ×3, T-HS-up, T-VM, then the optional P-NN and P-W.
- **Verdict mapping (playbook):** true positive if T-HS reaches the OOM (V1 ≥ 3 runs at one fixed condition, 2 GiB),
  C-fit and C-small do not (V2), U is shown at `:125` (V3), I1 removes it (V4), the first error and stack are captured (V5),
  V6 (all constraints default; §2.3) and V7 (≥ 512 MiB; 2 GiB ideal; largest heap reported) hold. If R0 shows the path is
  not reached at defaults, the result is a false positive for this caller (and the claim then has no default path, §1.2).
  If T-HS allocates without an OOM at 2 GiB, the result is retry, with the measured old-generation numbers.

`sha256 of §1–§2 at freeze: 5bd1ca5458310dc4b3685cf59ae365af8b58335f198739b393d1d4aaae3735d2` · computed with `awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' case.md | sha256sum` · frozen 2026-12-18 · amendments after the freeze: dated, with reason, below this line.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
