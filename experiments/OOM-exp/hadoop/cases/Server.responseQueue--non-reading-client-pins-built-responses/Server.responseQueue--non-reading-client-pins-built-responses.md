# U6 — Server.responseQueue: a client that pipelines `getListing` calls and never reads its socket makes the NameNode keep every built response (≈ 0.79 MB of heap per ≈ 150-byte request)  <!-- file: hadoop/cases/Server.responseQueue--non-reading-client-pins-built-responses/Server.responseQueue--non-reading-client-pins-built-responses.md -->

| Field | Value |
|---|---|
| Case ID | `U6` = `hadoop:U6` (U = unprotected-accumulation case: memory with no applicable control; README "ID prefixes") |
| From | `hadoop:OC-28` of the phase 1 OOM candidate list (triage rank 6 of 2026-12-03); duplicate `hadoop:OC-29` (already closed as a duplicate of OC-28, owner 2026-12-06; its holder is fully covered here, its SASL-wrap remark is not, §1.2) |
| Phase-1 case file | [`ipc.server.max.response.size-setupResponse-maxRespSize--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/ipc.server.max.response.size-setupResponse-maxRespSize--autonomous.md) (Jingsong, order 8; its A3 names "every queued unsent response in each connection's `responseQueue`" as unbounded by the key) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`, `~/hadoop-3.4.2`); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc91`/`pc82`/`pc72`/`pc75`/`pc99`; OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-06 (work notes outside the repository: `~/writeup-hadoop/oom/OC-28/`) |
| Stage 2 (verify) | pending (a fresh OOM-agent session) |
| Verdict | `pending` (stage 1) |

## Summary

- **Conclusion (stage 2):** pending.
- **Hypothesis under test (stage 1):** every Hadoop IPC server queues each finished call on its connection's
  `responseQueue`, a plain `LinkedList<RpcCall>` with no count or byte bound (`Server.java:2016`, `:2086`, `:1927-1938`).
  When the client does not read, the first partial write registers the socket for `OP_WRITE` and every later response
  waits behind it (`:1888-1901`). A queued `RpcCall` keeps both the fully serialized response `byte[]` (`rpcResponse`,
  `:3593`, `:3561`; nulled only after its last byte is written, `:1876`) **and** the returned protobuf message (`rv`,
  `:1175`, set at `:1210`/`:1262` and never cleared). Nothing on the read side limits calls outstanding per connection
  (`rpcCount` is only counted, `:2969`); the call queue (10 handlers × 100) bounds only calls *waiting for a handler*
  (`:3116`). A connection with outstanding calls is never idle-closed (`:2147-2149`, `:4142`); the only release is the
  Responder purge, which closes it once a queued call is older than `ipc.server.purge.interval` = 15 min, checked at most
  once per interval (`:1757-1783`, `:1827-1838`): a 15–30 min window. So one TCP connection, opened under the default
  `simple` auth with any user name, that pipelines `getListing` on a world-readable directory of 1,000 entries with
  255-byte names (`dfs.ls.limit` = 1000, the per-response cap that holds) and never reads, pins about 316 kB of
  serialized response plus about 468 kB of protobuf objects per ≈ 150-byte request: ≈ 2,100–2,800 requests fill a
  2 GiB NameNode heap within seconds.
- **Predicted endpoint:** `java.lang.OutOfMemoryError` (Java heap space or GC overhead limit exceeded) first thrown in an
  `IPC Server handler N on default port 8020` thread, either inside the listing build (caught by `RpcCall.run`'s
  `catch (Throwable)`, `:1246-1249`) or at `new byte[length + 4]` (`:3593`, caught by `setupResponse`, `:3528-3539`,
  WARN "Error serializing call response"). The OOM is **caught**: the NameNode is predicted to stay up with the heap
  pinned by the attacker's queue until the attacker closes or the purge fires, with sustained full-GC service loss for
  other users while it holds (≥ 90 % STW over 60 s, predicted, not claimed). A process exit is possible if a small
  allocation fails first in the Reader (`:1522-1524` → `ExitUtil.terminate(1)`, the C1 path) — recorded as O2.
- **Root cause claimed:** unprotected accumulation (backlog for a slow consumer): no control applies to the per-connection
  response queue; the only bound is implicit (purge interval × handler rate), and the per-response cap (`dfs.ls.limit`)
  does not bound the number of responses held. Interpretation: design gap of the asynchronous Responder (HADOOP-1841,
  0.16.0) plus a retention detail (`rv` kept alive with the serialized copy, ≈ 2.5× the bytes that will be sent). Known
  open upstream for a slow-network trigger (HADOOP-18389, §1.4).

## 1. Candidate

### 1.1 The candidate rows (quoted from `phase1-oom-candidates.md` on 2026-12-06)

> | OC-28 | 2026-11-25 | `ipc.server.max.response.size-setupResponse-maxRespSize--autonomous` | autonomous | Hadoop IPC Server (for example the NameNode client RPC server on ProtobufRpcEngine2): fully built response byte[]s sitting in a connection's responseQueue (RpcCall.rpcResponse) when the client reads its socket slowly or not at all [details](runs/p1-hadoop-2026-11-24.md#oc-28) | — | open |

> | OC-29 | 2026-11-25 | `ipc.server.max.response.size-setupResponse-maxRespSize--autonomous` | guided | IPC Server per-connection responseQueue (Server.Connection.responseQueue, a LinkedList of RpcCall, each holding call.rpcResponse = the fully serialized response byte[]) on every Hadoop RPC server (NN client/service RPC, DN IPC, RM, NM, JHS) [details](runs/p1-hadoop-2026-11-24.md#oc-29) | CP-5, CP-4, CP-6, CP-7, CP-8 | duplicate of OC-28 (triage 2026-12-03; owner 2026-12-06) |

Details (`runs/p1-hadoop-2026-11-24.md#oc-28`), in short: `ipc.server.max.response.size` only logs (`Server.java:3557-3559`);
each response is a full new `byte[length+4]` (`:3593`); `doRespond` appends to the unbounded `responseQueue`; a partial
write puts the call back at the head and registers `OP_WRITE`; `rpcResponse` is nulled only after its last byte;
`rpcCount` is only counted; the call-queue cap only limits calls waiting for a handler; `ipc.server.max.connections` = 0;
the idle scan skips connections with `rpcCount` > 0; the only release is `doPurge` after 15 min, checked once per
interval, "so responses can stay held for about 15–30 min". Size: "a NameNode getListing is capped at dfs.ls.limit=1000
entries … ~0.3 MB per response … 10,000 calls (about 1 MB sent) … hold about 3 GB". OC-29 adds: "Request intake is
throttled only by the shared callQueue.put", "With SASL privacy, wrapWithSasl adds 2-3 transient copies", "The Responder
itself catches OutOfMemoryError and sleeps 60 s".

Triage (`runs/triage-2026-12-03.md`, rank 6): "default-reachable: yes (stage 4 measured 2,600,064 B per call retained)";
single node; daemon NN (any IPC server); lowest 3-b level "any user name"; "pipelined `getListing` (1000 entries) calls
on one connection whose client never reads … about 0.1–0.3 MB per response, and 10,000 calls (about 1 MB sent) hold about
3 GB. Connections are unlimited. Run: minutes. Larger responses (OC-141, OC-30) multiply it." Duplicate group: OC-29;
"Combines with OC-141 and OC-30". Notes 3: the IPC `Server` "is the same code in the NameNode, ResourceManager,
NodeManager, DataNode IPC, JournalNode and JobHistoryServer".

**Checked against the source (§2.1), three corrections to the rows:**
- **Retention is about 2.5× the serialized size, not 1×.** The queued `RpcCall` also keeps `rv`, the
  `RpcWritable.ProtobufWrapper` around the `GetListingResponseProto` that the response was serialized from
  (`Server.java:1175`, `:1210`, `:1262`; never set to null; `ProtobufRpcEngine2.java:640`). For 1,000 entries with
  255-byte names that tree is ≈ 468 kB (one `HdfsFileStatusProto`, one path `ByteString` with its own 255-byte copy and one
  `FsPermissionProto` per entry; owner and group `ByteString`s are cached and shared, `PBHelperClient.java:2377-2383`,
  `ShadedProtobufHelper.java:96-115`) next to the ≈ 316 kB `byte[]`. 10,000 queued calls are then ≈ 7.9 GB, not 3 GB.
- **"Stage 4 measured 2,600,064 B per call retained"** (triage) is the per-call *allocation* of the response array (JFR,
  `dfs.ls.limit` raised to 10,000 for that phase-1 test, JDK 11 daemons); stage 4 never held a client from reading and did
  not measure the queue (§1.3).
- **Purge timing.** Queued calls keep their receive time as `responseTimestampNanos` (`:1004-1005`), but the head call's is
  reset to the time of its first partial write (`:1894`); the purge loop looks only at connections registered with the
  write selector and runs only when `select(15 min)` returns ≥ 15 min after the last check (`:1733-1734`, `:1757-1759`).
  The 15–30 min window of the rows holds.

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-28` | per-connection `responseQueue` of built responses, client reads slowly or not at all, any IPC server | yes (primary: NameNode client RPC port 8020, `getListing`) |
| `OC-29` | same holder, same trigger, "every Hadoop RPC server"; adds the SASL-privacy wrap copies and the Responder's OOM sleep | holder and trigger yes. The SASL wrap (`wrapWithSasl`, `:1931-1933`) needs `hadoop.rpc.protection=privacy` with Kerberos (non-default security, node-requirements.md): **not covered**. The Responder's OOM handler (`:1784-1792`) is an outcome row (O4), not a claim |
| `OC-141`, `OC-30` (combine, triage) | larger responses: `LocatedBlocks` for a concat-built file of N blocks; the unpaged snapshot diff report (admin) | **no**: different response builders; they would raise the per-call size R, not change the holder. A later stack case |
| other IPC servers (RM, NM, DN IPC, JN, JHS) | same `Server` class | **no run**: shown by code only (same `Server.java`); HADOOP-18389 reports the holder on a JournalNode (§1.4) |

Stage 1 changes no Status in the repository; the filing session marks `OC-28` `picked: U6` (`OC-29` is already closed as a
duplicate).

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** `ipc.server.max.response.size-setupResponse-maxRespSize--autonomous` (constraint
  `ipc.server.max.response.size` = 1048576, check `Server.java:3557`). Estimate `negative`: the key only decides whether
  "Large response size" is logged; both branches go on to `call.setResponse(ByteBuffer.wrap(response))` (`:3561`). Its A3
  notes "up to N responses of any size can be in flight, plus every queued unsent response in each connection's
  `responseQueue`. None of this is bounded by the key." OC-28 was found from that remark.
- **Stage 4** (`stage4-runtime-verification/jingsong/results/ipc.server.max.response.size-setupResponse-maxRespSize--autonomous.md`,
  2026-11-25, `pc91`): **true negative** (does not cap) on both tiers. Relevant priors for this design: the cluster tier
  listed a 10,000-entry directory of 199-character names (with `dfs.ls.limit=10000`, a phase-1 setting, not used here):
  response length L = 2,600,042 B (WARN), JFR array allocation 2,600,064 B per call at every K, i.e. **260.0 B per entry**
  at 199-byte names; the supplementary diagnostic found "10001 `HdfsFileStatusProto` + 10001 `FsPermissionProto` still
  live" after a listing — the protobuf tree of one listing outliving its call, consistent with the `rv` retention named in
  §1.1. The client cap `ipc.maximum.response.length` rejected the response on the client side only. Stage 4 read every
  response (`hdfs dfs -ls`): it did not test a non-reading client or measure the queue.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-06 (18:54–19:00 UTC), public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P` below), requests ≥ 3 s apart. Raw JSON in `jira/` here
(`q1.json`–`q14.json`, issue files `<KEY>.json`; also `~/writeup-hadoop/oom/OC-28/jira/`); query script `scripts/jq.sh`.

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "responseQueue"` | 13 | **HADOOP-18389**; HADOOP-1841, HADOOP-2909, HADOOP-15830, HADOOP-16700 related; rest off point |
| q2 | `text ~ "\"ipc.server.purge.interval\""` | 0 | — |
| q3 | `text ~ "doPurge" OR text ~ "\"Checking for old call responses\""` | 5 | none on point (HADOOP-2909 idle management, HADOOP-2789 race, HADOOP-15830 `ArrayList`) |
| q4 | `text ~ "\"ipc.server.max.response.size\""` | 1 | HADOOP-6577 (the key: handler buffer reset threshold) — related |
| q5 | `(summary ~ RPC/IPC/Responder) AND summary ~ "response" AND summary ~ (memory/OOM/OutOfMemory/heap/queue/large)` | 2 | HDFS-365 (response-queue lock while writing; Incomplete), HADOOP-2846 — related |
| q6 | `(text ~ "slow client"/"slow reader"/"slow consumer"/"does not read"/"not reading") AND text ~ (RPC/IPC) AND text ~ (OutOfMemoryError/OOM/heap)` | 1 | none (HDFS-9924 async umbrella) |
| q7 | `summary ~ (stacked/pending/outstanding/in-flight) AND summary ~ (call/calls) AND summary ~ (connection/RPC/IPC)` | 1 | **HADOOP-18389** |
| q8 | `summary ~ (getListing/listStatus) AND summary ~ (OOM/OutOfMemory/memory/heap)` | 3 | none (client-side listing memory: HADOOP-6732, HADOOP-16228, MAPREDUCE-7241) |
| q9 | `text ~ "rpcResponse" AND text ~ (OutOfMemoryError/OOM/heap/memory)` | 4 | none (YARN-7110 shuffle, HADOOP-11245, HDFS-12977, HADOOP-15980) |
| q10 | `(summary ~ "denial of service"/DoS OR text ~ "denial of service") AND text ~ (RPC/IPC)` | 12 | HADOOP-9441, HADOOP-10099, HDFS-945, YARN-1545 (DoS umbrellas), HADOOP-1841 — related |
| q11 | `summary ~ "Responder" OR text ~ "\"Out of Memory in server select\""` | 17 | none on point (2007–2008 Responder races; DataNode/PacketResponder) |
| q12 | `(text ~ "setAsynchronousMode" OR (summary ~ asynchronous AND summary ~ RPC)) AND text ~ (OOM/OutOfMemoryError/memory)` | 1 | HADOOP-12909 (async client; `ipc.client.async.calls.max` = 100) — related. A first run of this query without the outer parentheses escaped the project scope (an IMPALA hit); the saved `q12.json` is the corrected one |
| q13 | `summary ~ (limit/bound/cap) AND summary ~ (response/responses) AND summary ~ (RPC/IPC/server)` | 2 | HADOOP-10940 (client-side response bound), HDFS-12594 — related |
| q14 | `summary ~ (JournalNode/NameNode/Namenode) AND summary ~ (OOM/OutOfMemory/"out of memory") AND text ~ (RPC/IPC) AND text ~ (response/Responder)` | 1 | HADOOP-6460 — related |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match (stage-3-a scale) |
|---|---|---|---|
| **HADOOP-18389** "Limit stacked call of one connection in client to avoid possible oom in server" (2022-08-03) | **Open**, unresolved; 2 comments (bot: PR #4691 closed as stale 2025-11-07) | "we encountered an accident that JN OOM because Server#Connection#responseQueue used 97% memory … there are 2w+ called stacked in one Server#Connection#responseQueue, because the network between NN and JN jitters with some tcp packet loss." Proposes a **client-side** cap on stacked calls per connection. | **exact holder** (`Connection.responseQueue`), same root cause (no server-side bound on queued responses); trigger a slow network between a well-behaved client and a JournalNode rather than a client that does not read. Stage-1 reading: exact or partial (stage 3-a decides); state **open**, no fix merged |
| HADOOP-1841 "IPC server should write responses asynchronously" (2007-09-05) | Closed, Fixed 0.16.0 | Introduced the Responder thread and the per-connection response queue so that "slow or down clients" do not block handlers (Koji Noguchi: one user's overloaded client node "rpc read speed slowed down … Namenode became unresponsive"). | related: the design origin of the holder; the queue it added is bounded only by the purge |
| HADOOP-6460 "Namenode runs out of memory due to memory leak in ipc Server" (2009-12-19) | Resolved, Fixed 0.20.2 (with HADOOP-6577) | NN heap grew from the per-handler response `ByteArrayOutputStream`; fix added the reset threshold that became `ipc.server.max.response.size`. | related: same response bytes, a different holder (handler buffer); origin of the key phase-1 found does not cap |
| HADOOP-12909 "Change ipc.Client to support asynchronous calls" (2016-03-10) | Fixed 2.8.0 / 3.0.0-alpha1 | Async client; outstanding async calls per client capped by `ipc.client.async.calls.max` = 100 (`core-default.xml:2378-2379`). | related: a **client-side** limit only; the server does not enforce it |
| HADOOP-9441, HADOOP-10099 (Open), HDFS-945, YARN-1545 | Open / Duplicate / Open | IPC/NN/YARN denial-of-service umbrellas ("Malicious clients are the real problem", Daryn Sharp on HADOOP-10099) | related |

Git history (`~/jira-s3/hadoop-history.git`, `rel/release-3.4.2..trunk`, trunk head `03257ea625c` of 2026-12-06): 15
commits touch `Server.java` (slow-RPC log user/caller context, thread class and its revert, WritableRPCEngine removal,
token negotiation, access-token header, deferred-call metrics, …); none touches `responseQueue`, `doRespond`,
`processResponse`, `doPurge` or `RpcCall.rv`. Trunk's `Server.java` keeps the same unbounded queue (`:2037-2039`, purge
`:1927-1941`). No fix after 3.4.2.

Documented? `ipc.server.purge.interval` (`core-default.xml:2561-2565`): "Define how often calls are cleaned up in the
server" — no memory warning; `ipc.server.max.response.size` (`:2517-2521`) describes a buffer reset; `ipc.server.max.connections`
is about connections. Not `documented`.

**Stage-1 prior-art verdict:** **known-open** — HADOOP-18389 reports this holder causing a JournalNode OOM (slow-network
trigger), open with its client-side PR closed as stale; no fix in 3.4.2 or trunk. Not known-fixed, so picked as a normal
candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation — backlog for a slow consumer**; technique notes: [`bypass-playbook.md`](../../../bypass-playbook.md) "Periodic/late enforcement" for the purge as the only release, [`combo-playbook.md`](../../../combo-playbook.md) "multiplicity" for the number of queued calls at a fixed per-call size, with a matched reading client)

All lines are `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java` at 3.4.2 unless named.

1. **Connect as any user.** Under `hadoop.security.authentication` = `simple` (`core-default.xml:119-120`) a client sends
   the 7-byte connection header (`hrpc`, version 9, service class 0, auth protocol `NONE` = 0; `:2482-2536`) and a
   connection-context frame naming any `effectiveUser` (`ProtoUtil.makeIpcConnectionContext`, `ProtoUtil.java:91-116`).
   No connection limit applies (`ipc.server.max.connections` = 0, `core-default.xml:3848-3849`).
2. **Pipelined intake.** `readAndProcess` reads one frame per call (`:2538-2557`) and `processRpcRequest` builds an
   `RpcCall` and puts it on the call queue (`:2869-2969`; `callQueue.put` blocks only while the queue is full, `:3116`),
   then `incRpcCount()` (`:2969`). There is no per-connection bound on outstanding calls: `rpcCount` is never compared
   with anything. The call queue holds `dfs.namenode.handler.count` (10, `hdfs-default.xml:970-971`) ×
   `ipc.server.handler.queue.size` (100, `core-default.xml:2508-2509`) = 1,000 calls *waiting for a handler*
   (`:3326-3331`); a handled call leaves it. The Hadoop client's own cap on outstanding async calls
   (`ipc.client.async.calls.max` = 100, `CommonConfigurationKeys.java:355-357`) is client-side and does not bind a
   hand-written client.
3. **Response built in full.** A handler runs the call (`Handler.run` `:3152-3229`, `RpcCall.run` `:1235-1275`).
   `getListing` (`NameNodeRpcServer.java:1192`, `FSNamesystem.getListing`) returns at most `dfs.ls.limit` = 1000 entries
   (`hdfs-default.xml:5113-5114`, `DFSConfigKeys.java:456`, `FSDirectory.java:370`, `FSDirStatAndListingOp.java:249-251`)
   — the per-response cap, which holds. The translator builds a `GetListingResponseProto` with one
   `HdfsFileStatusProto` per entry (`ClientNamenodeProtocolServerSideTranslatorPB.java:759-772`,
   `PBHelperClient.java:2359-2411`, `:2462-2470`; the path is a fresh `ByteString.copyFrom` of the 255-byte local name,
   `ShadedProtobufHelper.java:111-115`). `RpcCall.run` stores it as `rv` (`setResponseFields`, `:1210`, `:1262`) and
   `setupResponseForProtobuf` serializes it into `new byte[length + 4]` (`:3585-3608`, allocation `:3593`), wrapped into
   `rpcResponse` (`:3561`). `ipc.server.max.response.size` (1 MiB) only logs (`:3557-3559`; phase-1 true negative).
4. **Queued, not sent.** `doRespond` appends the call to `connection.responseQueue` (`:1927-1938`). If it is the only
   element, the handler writes as much as the socket takes (`processResponse(…, true)`, `:1870`); a partial write puts it
   back at the head and registers the channel for `OP_WRITE` with the Responder (`:1888-1901`). Every later response
   finds the queue non-empty and is only appended (`:1934-1935`). A client that never reads keeps its receive window at
   zero; once the kernel send and receive buffers are full (Linux autotuning, a few MB; recorded), nothing more leaves.
5. **Retention per queued call.** `rpcResponse` is nulled only after its last byte is written (`:1875-1877`); `rv` is never
   nulled (`:1175`; the copy constructor `:1177-1183` carries it); the `RpcCall` itself is referenced from the queue
   until `removeFirst` after a complete write (`:1863`). Per call: **R** (the `byte[]`) + **P** (the protobuf tree) +
   ≈ 1 kB (`RpcCall`, request, `ProcessingDetails`).
6. **No other release before 15 min.** The idle scan closes only idle connections, and a connection with `rpcCount` > 0
   is not idle (`:2147-2149`, `:4141-4145`; `rpcCount` drops only after a complete write, `:1877`). The only release is
   `doPurge`: the Responder wakes from `select(purgeInterval)` and, at most once per `ipc.server.purge.interval` = 15 min
   (`core-default.xml:2561-2562`, `CommonConfigurationKeysPublic.java:513`, `:562-569`, `:1757-1759`), closes a connection
   whose queued call is older than 15 min (`:1827-1838`). A non-reading connection is therefore held 15–30 min; closing it
   (client close or purge) makes the whole queue garbage (`Connection.close`, `:3082-3094`).
7. **Failure path.** The handlers do almost all the allocation (the listing build, the protobuf tree, the response
   array). An `OutOfMemoryError` inside `call(...)` is caught by `RpcCall.run` (`catch (Throwable)`, `:1246-1249`) and
   turned into an error response; one at `:3593` is caught by `setupResponse` (`:3528-3539`, WARN "Error serializing call
   response for call …") and turned into an error response too. Both error responses join the same queue (a few kB each:
   the stringified stack). If building the error response also fails, the Error leaves `RpcCall.run`; `Handler.run`
   catches only `InterruptedException` and `Exception` (`:3202`, `:3210`), so that handler thread dies (not replaced).
   Other threads: the Reader's small per-request allocations (`:2544`, the header parse) → an Error reaches
   `catch (Throwable)` → `ExitUtil.terminate(1, "Bug in read selector!")` (`:1522-1524`, C1's path); the Responder and
   Listener catch OOM and sleep 60 s (`:1784-1792`, `:1573-1580`). With JDK 8 Parallel GC (`UseGCOverheadLimit` on by
   default) the error may be "GC overhead limit exceeded" in any thread.
8. **Every IPC server.** The same class serves the RM, NM, DN IPC, JN and JHS; HADOOP-18389 saw this holder on a JN.

Direction: no control applies to D1 (§2.2) in count or bytes; the only bound is implicit (purge interval × handler rate),
not enforced as a memory limit. By the protocol's definition this is **unprotected accumulation** (the
`ipc.server.max.response.size` key is not a control on this memory: phase-1 stage 4, true negative). The isolated variable
is the **number of calls queued on one non-reading connection**, n, at a fixed per-call response (one 1,000-entry
listing).

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 queued responses** `Server.Connection.responseQueue` → `RpcCall.rpcResponse` (`byte[]` R) + `RpcCall.rv` (protobuf tree P) | `:3593`/`:3561` and `:1262` in the handler; owned by the connection's queue; released per call after a complete write (`:1863`, `:1876`), or all at connection close (client close, purge `:1833-1834`, output error `:1914-1918`) | **none**: no count, no byte limit; `ipc.server.max.response.size` logs only | per connection; calls per connection unbounded; connections unbounded (D4) | **none**: no reservation, no server-wide counter of queued bytes; `SentBytes` counts only what left | standing while the client does not read, up to 15–30 min (purge) | NameNode Java heap (`-Xmx` per arm) |
| **D2 per-response size** `dfs.ls.limit` | entries per `getListing` | 1000 entries, **hard per response** (`FSDirStatAndListingOp.java:249-251`); name ≤ 255 B (`dfs.namenode.fs-limits.max-component-length`, `hdfs-default.xml:458-459`, `FSDirectory.java:1272`) | per call | does not bound the number of responses held | transient in the handler; then D1 | heap |
| **D3 call intake** call queue | `LinkedBlockingQueue`, capacity handlers × 100 = 1,000 (`:3326-3331`; `ipc.callqueue.impl`, `core-default.xml:2670-2671`; backoff off, `:2649-2650`) | bounds calls **waiting** for a handler; Reader blocks on `put` (`:3116`) | per server | handled calls leave it; their responses count against nothing | transient | — |
| **D4 connection lifetime** idle scan / max connections | `closeIdle(false)` every 10 s, only above 4000 connections and only idle ones (`:4130-4149`); `ipc.server.max.connections` = 0 (disabled) | not a memory control; skips `rpcCount` > 0 | per server | — | — | — |
| **D5 purge** `doPurge` | Responder, once per 15 min (`:1727-1783`, `:1827-1838`) | time-based release, not a memory limit | per connection registered for `OP_WRITE` | — | 15–30 min | — |
| **D6 kernel socket buffers** | server send buffer + client receive buffer (`net.ipv4.tcp_wmem` / `tcp_rmem` maxima; record) | kernel autotuning, a few MB | per connection | outside the Java heap | while the client does not read | not the heap (record, ≈ 10–40 responses) |
| **D7 OOM handlers** | `RpcCall.run` `:1246-1249`, `setupResponse` `:3528-3539` (handler: caught); `Handler.run` `:3202-3218` (Error from the error path kills the thread); Reader `:1522-1524` (terminate JVM); Responder `:1784-1792`, Listener `:1573-1580` (sleep 60 s) | not controls: act after an OOM | — | — | — | — |

Existing verdicts used as leads only: phase-1 stage 4 (§1.3) shows the response key does not cap; it measured the
allocation, not the queue. Every row above was re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per run (`cp -a … /mydata/jingsong-oom/U6/<run>/hadoop`); no patch in test and control arms (patched builds only in I1/I2, §2.8). OS Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM, no swap expected (record `swapon --show`), cgroup v2 with no memory limit on the daemon (record `/proc/<pid>/cgroup` and `memory.max`). Record `sysctl net.ipv4.tcp_rmem net.ipv4.tcp_wmem net.core.rmem_max net.core.wmem_max` (D6).
- **JDK and GC:** OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`); shipped `hadoop-env.sh` sets no GC flag → JDK 8 server default **Parallel GC** with `UseGCOverheadLimit`; record `jcmd <pid> VM.flags` (UseParallelGC, MaxHeapSize, NewSize/OldSize, compressed oops). No `-Xms`.
- **Capacity constraints (all at shipped defaults; V6):** none bounds D1. On the path: `ipc.server.max.response.size` = 1048576 (logs only); `ipc.server.purge.interval` = 15; `dfs.ls.limit` = 1000; `dfs.namenode.fs-limits.max-component-length` = 255; `dfs.namenode.handler.count` = 10; `ipc.server.handler.queue.size` = 100; `ipc.callqueue.impl` = `LinkedBlockingQueue`; `ipc.scheduler.impl` = `DefaultRpcScheduler`; `ipc.backoff.enable` = false; `ipc.server.read.threadpool.size` = 1; `ipc.maximum.data.length` = 134217728; `ipc.server.max.connections` = 0; `ipc.client.idlethreshold` = 4000; `ipc.client.kill.max` = 10; `hadoop.security.authentication` = `simple`; `dfs.permissions.enabled` = true; `fs.permissions.umask-mode` = 022 (`core-default.xml:3399-3400`). None derives from the heap. Record each with `hdfs getconf -confKey <k>` in the run folder.
- **Bring-up settings (environment, not capacity):** `fs.defaultFS=hdfs://<node FQDN>:8020`, `hadoop.tmp.dir`, `dfs.namenode.name.dir`, `dfs.datanode.data.dir`, `HADOOP_CONF_DIR`/`HADOOP_LOG_DIR`/`HADOOP_PID_DIR` under the run folder, `dfs.replication=1` (one DataNode). Full `*-site.xml` diffs kept in the run folder.
- **Data state (workload, not a constraint):** a world-readable directory `/oc28/d` with exactly 1,000 subdirectories whose names are 255 ASCII bytes (`printf '%04d' i` followed by 251 × `x`), created by the NameNode's superuser after safe mode is OFF (default umask → `drwxr-xr-x`); an empty directory `/oc28/e` (CC); `/user/victim` owned by `victim` (probe). This stands for an existing shared dataset directory; the attacker writes nothing (an owner call, §2.9).
- **Instrumentation flags (no effect before the failure):** `-Xloggc:<run>/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime`; `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/` in the 2 GiB and 4 GiB arms only (the JVM dumps once, at the first OOM, caught or not).
- **Budget (V7): the victim's Java heap**, set with `HADOOP_HEAPSIZE_MAX` (`hadoop-env.sh:79`, applied as `-Xmx` by `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*:
  - **2 GiB** — the standing rule's ideal value; main condition for V1–V5.
  - **4, 8, 16 GiB** — upward search.
  - **JVM default** (no `HADOOP_HEAPSIZE_MAX`, as shipped) — resolved to 30.0 GiB (32,210,157,568 B) on these nodes in C1; record `MaxHeapSize`. The largest budget tried.
  - Direct memory: not involved (heap arrays; NIO writes of heap buffers use the JDK's temporary direct buffer cache, capped by `NIO_BUFFER_LIMIT` = 8 KiB per write, `:3911`, `:3926`; record `MaxDirectMemorySize`). Container: none.
- **DataNode** (bystander): `HADOOP_HEAPSIZE_MAX=1g`, recorded.

### 2.4 Ceiling arithmetic

- **Per-response serialized size R** (`HdfsFileStatusProto` of a directory, proto2 wire): file type 2 + path 1 + 2 + 255 +
  length 2 + permission 5 + owner 2 + |owner| + group 12 (`supergroup`) + mtime 7 + atime 2 + replication 2 + blocksize 2
  + fileId 4 + childrenNum 2 + storage policy 3 + flags 3 = 306 + |owner| B, plus 3 B of list framing → **316 B per
  entry** with the 7-character owner used so far (`jason92`); check against stage 4: 199-byte names give 260 B ✓ (§1.3).
  R ≈ 1,000 × 316 + response header ≈ 45 → **≈ 316,050 B**; array ≈ 316,070 B.
- **Protobuf tree P** (JDK 8, compressed oops; ±15 % until R0 measures it): per entry one `HdfsFileStatusProto` (≈ 128 B:
  8 ints, 5 longs, 10 references, header), one path `LiteralByteString` (24 B) and its `byte[255]` (272 B), one
  `FsPermissionProto` (≈ 40 B), one list slot (4 B) = **≈ 468 B**; owner/group `ByteString`s are shared from the fixed
  cache, symlink is `ByteString.EMPTY`. P ≈ 468 kB per call.
- **Per queued call u = R + P + ≈ 1 kB ≈ 785 kB ≈ 0.75 MiB** (range 0.70–0.80 MiB). If `rv` were in fact released
  (refuting §2.1 step 5), u ≈ 0.30 MiB (row O7).
- **Contract capacity:** none (D1 has no limit). Rate-time bound only: 10 handlers at an estimated 2,000–10,000
  listings/s × 0.75 MiB ≈ 1.5–7.5 GiB/s for up to 15–30 min. Feasible at any heap a node can run.
- **Baseline B:** fresh NameNode + 1 DataNode with the 1,002 directories: 41–45 MiB after full GC (U2 measured
  40.9 MiB empty; +≈ 0.5 MiB of inodes). Measured in R0.
- **Kernel-absorbed responses k₀:** ≈ (server send buffer + client receive buffer) / R ≈ 10–40 (D6; measured in R0 from
  `SentBytes` and `ss -tni`).
- **Prediction of k = calls queued in D1 at the first OOM** (Parallel GC, default `NewRatio=2`, `SurvivorRatio=8`; usable
  ≈ 0.85–0.97 H: queued objects end in old gen or are live in eden/survivors at the failure; C1 found 0.96 at 2 GiB and
  0.87 at 30 GiB under the adaptive size policy), minus B, minus ≤ 15 MiB of in-flight handler work, over u:

  | H | usable for D1 (MiB) | predicted k (u = 0.70–0.80 MiB) | calls sent (stopping cap N_cap) |
  |---|---|---|---|
  | 2 GiB | 1,690 … 1,940 | **2,100–2,800** | 8,000 |
  | 4 GiB | 3,430 … 3,920 | 4,300–5,600 | 16,000 |
  | 8 GiB | 6,910 … 7,890 | 8,600–11,300 | 32,000 |
  | 16 GiB | 13,870 … 15,840 | 17,300–22,700 | 64,000 |
  | default 30.0 GiB | 26,050 … 29,740 | 32,500–42,500 | 120,000 |

  N_cap is ≥ 2.8× the upper k, so a refuted P (u ≈ 0.30 MiB, k 2.5× higher) still reaches the endpoint within the cap.
- **Ratio to the counted bytes:** per call ≈ 150 B received (`ReceivedBytes`) and 0 B sent after the first k₀, against
  ≈ 785 kB retained: U/K ≈ 5 × 10³ per request; `SentBytes` plateaus at ≈ k₀ × R (≤ ≈ 13 MB) while U grows to the heap.

### 2.5 Workload and environment

- **Node:** one of `pc91`, `pc82`, `pc72`, `pc75`, `pc99` (32–40 cores, 125 GiB), whichever is free (suggested `pc72` or
  `pc75`, not used by C1/U2); take `/mydata/s4/NODE-LOCK` (HANDOFF rules, node-requirements.md). Single node: NameNode +
  1 DataNode (environment.md §4: `hdfs namenode -format -nonInteractive`, `hdfs --daemon start namenode|datanode`, never
  `start-dfs.sh`); attacker and probe on the same node against the node's FQDN. Run data under
  `/mydata/jingsong-oom/U6/<run>/`, never `/proj`. Fresh format for every run (clean start); data setup after safe mode
  is OFF.
- **Data setup** `harness/MkTree.java` (compiled with `javac -cp $(hadoop classpath)`, run as the NameNode user; one
  `FileSystem`): `mkdirs /oc28/d/<name_i>` for i = 0…999 (names as §2.3), `mkdirs /oc28/e`, `mkdirs /user/victim` +
  `setOwner(victim)`; then checks `listStatus(/oc28/d).length == 1000` and prints the first entry's name length (255).
- **Attacker** `harness/PipeList.java` (compiled against `$(hadoop classpath)`; plain `java.net.Socket`, no Hadoop
  `Client`, so nothing in the client reads or limits): builds frames with Hadoop's own generated protobuf classes exactly
  as `Client` does (`Client.java:982-1028`, `:1159-1183`; `ProtobufRpcEngine2.java:180-198`, `:668-672`):
  - connection header: `hrpc` + `9, 0, 0` (7 bytes);
  - context frame: 4-byte big-endian length + delimited `RpcRequestHeaderProto{rpcKind=RPC_PROTOCOL_BUFFER,
    rpcOp=RPC_FINAL_PACKET, callId=-3, clientId=<16 random bytes>, retryCount=-1}` + delimited
    `IpcConnectionContextProto{userInfo{effectiveUser="attacker"}, protocol="org.apache.hadoop.hdfs.protocol.ClientProtocol"}`;
  - call frame i (i = 0…N−1): 4-byte length + delimited `RpcRequestHeaderProto{…, callId=i, retryCount=-1}` + delimited
    `RequestHeaderProto{methodName="getListing", declaringClassProtocolName="org.apache.hadoop.hdfs.protocol.ClientProtocol",
    clientProtocolVersion=1}` + delimited `GetListingRequestProto{src=<path>, startAfter=<empty>, needLocation=false}`
    (≈ 150 B; the tool prints the exact frame size).

  Parameters: `--path` (`/oc28/d`; CC `/oc28/e`), `--n N`, `--mode noread|read`, `--hold S` (s), `--close-after`
  (default true). A writer thread sends all N call frames back to back through a `BufferedOutputStream` (it blocks only
  while the server is not reading: D3) and logs epoch ms every 500 calls and at the last. In `noread` the program **never
  reads** the socket; after the last frame it holds S seconds, then closes. In `read` (CB, R0a) a reader thread reads
  each response's 4-byte length and body, counts them, records the first 3 lengths, decodes the first one
  (`RpcResponseHeaderProto` status SUCCESS, `GetListingResponseProto` with 1,000 entries, `remainingEntries` 0), and
  discards the rest. Runs as an ordinary process of the node user; claims user `attacker`.
- **Victim probe** `harness/NnProbe.java` (as C1/U2; `HADOOP_USER_NAME=victim`, one long-lived `FileSystem`): every 1 s
  `getFileStatus("/")`, `mkdirs("/user/victim/p<seq>")`, `delete(…)`, logging epoch ms, latency and outcome class (OK,
  `RemoteException(java.lang.OutOfMemoryError)`, other remote error, timeout, connection error). Starts 30 s before the
  attacker; stops at the end of the recovery window (or 30 s after a NameNode exit).
- **Sequence per run:** format → start NN (+ DN) → safe mode OFF → `MkTree` → start sampler → start probe → 30 s baseline →
  attacker → endpoint or cap → hold → attacker closes → 120 s recovery window (heap, probe) → post-run diagnostics (§2.6) →
  stop everything, copy small logs.
- **Steps:**
  - **R0 reachability and calibration (1 run, 2 GiB, diagnostic):** (a) `--mode read --n 100`: 100/100 SUCCESS
    responses, length R ± 1 % of 316,050 B (record the exact value and the owner name length), first response decodes to
    1,000 entries; `GetListingOps` +100; (b) `--mode noread --n 400 --hold 120`; 30 s after the last frame,
    `jcmd <pid> GC.class_histogram` (forces a full GC): `byte[]` instances of length ≈ R + 4 number 400 − k₀ ± 2, live
    `HdfsFileStatusProto` = 1,000 × (400 − k₀) ± 1,000, total live rise ≈ (400 − k₀) × u; this measures R, P, u and
    k₀ (from `SentBytes`/R and `ss -tni` Send-Q/Recv-Q); (c) after the attacker closes, a second histogram: back to
    B ± 5 MiB (release on close). Also measures B, the listing rate (`GetListingOps` per second during (b)) and the
    probe's latency under load. **If (b) shows no retention (live rise < 10 % of (400 − k₀) × R), stop: O5.**
  - **T arms (test):** `--mode noread`, N = N_cap of the budget (§2.4), hold 300 s after the last frame (or after the
    endpoint if later), then close; budgets and repetitions in §2.8.
  - **D-hist (1 run, 2 GiB, diagnostic):** as T-2G, but the attacker pauses after 1,000 frames; 30 s later a
    `GC.class_histogram` (u at n = 1,000 − k₀ on a busy server), then it continues to N_cap. Not a V1 run (forced GC).

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `gc.log` (heap after each GC, full-GC old-gen occupancy, STW times); `jstat -gc <pid> 1000` | each GC / 1 s | yes |
| **U, holder** | 2 and 4 GiB: heap dump at the first OOM → number of `Server$RpcCall` in the attacker connection's `responseQueue`, their `rpcResponse` arrays (length ≈ R + 4) and `rv` → `RpcWritable$ProtobufWrapper` → `GetListingResponseProto` trees; their retained size as a share of the used heap; R0 and D-hist histograms (`byte[]`, `HdfsFileStatusProto`, `LiteralByteString`, `FsPermissionProto`, `Server$RpcCall` counts and bytes) | at OOM / twice | yes |
| **U, process** | `/proc/<pid>/status` VmRSS | 1 s | yes |
| **K, counters** | NameNode JMX `RpcActivityForPort8020`: `ReceivedBytes`, `SentBytes`, `RpcProcessingTimeNumOps`, `CallQueueLength`, `NumOpenConnections`, `NumDroppedConnections`; `NameNodeActivity`: `GetListingOps` (there is no metric of queued responses) | 1 s | it is K |
| **Kernel buffers (D6)** | `ss -tni '( sport = :8020 or dport = :8020 )'`: server-side Send-Q and client-side Recv-Q of the attacker connection | 5 s | yes |
| **Endpoint** | NameNode `.log` and `.out`: first `OutOfMemoryError` with thread name and stack; "Error serializing call response"; handler-thread deaths (`Exception in thread "IPC Server handler …"` in `.out`); `Bug in read selector!` / `Exiting with status 1`; "Out of Memory in server select" (Responder/Listener); process alive or exit code; `dmesg` (no kernel OOM-kill expected) | after the run | — |
| **Service** | probe log: success rate, latency p50/p99, first failure time, during attack / hold / recovery; GC STW share per 60 s window from `gc.log` (C1/U2's `gcstw.py`) | 1 s / per window | — |
| **Attacker** | frame-send timestamps (every 500, last), close time; in `read` mode responses received | per 500 calls | — |

Clocks: all on one node; the sampler writes epoch ms (daemon logs UTC, shell logs local).

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** At H = 2 GiB: in R0(b) the live heap rises by u = 0.70–0.80 MiB per call beyond
k₀ = 10–40, of which R ≈ 316 kB is the `byte[]` and P ≈ 468 kB the protobuf tree. In each T-2G run: `GetListingOps`
climbs at thousands per second; `SentBytes` stops at ≈ k₀ × R; `NumOpenConnections` +1 (the attacker) and no server close
of the attacker connection before the endpoint; heap after GC rises ≈ 0.75 MiB per handled listing; at k ∈ [2,100, 2,800]
queued calls (within seconds of the first frame, plus full-GC time) the NameNode log shows the first
`java.lang.OutOfMemoryError` (`Java heap space` or `GC overhead limit exceeded`) in an `IPC Server handler N on default
port 8020` thread — inside the listing build (logged by `logException` for the `getListing` call) or at
`setupResponseForProtobuf(Server.java:3593)` (WARN "Error serializing call response"). The dump holds k ± 10 `RpcCall`s
in the attacker's `responseQueue` with their `byte[]` and `GetListingResponseProto` trees, ≥ 85 % of the used heap. The
NameNode process stays up; the attacker's remaining calls fail with OOM error responses (queued too); during the 300 s
hold the probe fails or hangs on most calls (< 50 % success) and GC STW is ≥ 90 % of wall time in at least one 60 s
window; within 120 s after the attacker closes, heap after GC returns to B ± 50 MiB and the probe recovers (≥ 90 %
success in the last 60 s). The same at every larger budget with k per §2.4.

| # | Observation | Reading |
|---|---|---|
| O1 | first OOM in an IPC handler, caught; k in range; dump shows D1 ≥ 85 % of used heap; NN stays up; recovery after close | **mechanism confirmed; endpoint Java heap OOM (caught in the handler)** → if V1–V7: `verified-OOM · deployment` → true positive (owner call 1, §2.9) |
| O2 | NameNode process exits (Reader `Bug in read selector!` → status 1, or another thread's OOM path) while D1 fills the heap | OOM confirmed with process loss; record the thread, the first error and k |
| O3 | handler threads die one by one (uncaught Error on the error path, `.out`), RPC on 8020 stops answering, process up | OOM endpoint with service loss; record the number of dead handlers |
| O4 | Responder or Listener logs "Out of Memory in server select" and sleeps 60 s | OOM in that thread; record; not the claimed first error unless it is first |
| O5 | no retention: heap rise per call ≪ R + P, or the server closes the non-reading connection before k | mechanism refuted at defaults → false positive if the load was reached |
| O6 | sustained full-GC thrash (≥ 90 % STW over ≥ 60 s) up to N_cap without any OOM event | `verified-gap · service-loss` → retry (with a larger N or more connections) |
| O7 | k outside the predicted range but the holder confirmed (e.g. u ≈ 0.30 MiB: `rv` released after all) | O1 with the arithmetic corrected (record R, P, B, k₀ and GC space sizes) |
| O8 | the call queue or Reader throttles intake so that fewer than k calls are handled before the cap | invalid load for that run: record the rate; rerun with a larger cap (stopping budget allows ×2 once) |

**Stopping budget.** Per run: N_cap frames sent, then the endpoint or 15 min after the last frame (30 min at the JVM
default heap, where full GCs of tens of GiB take seconds each), whichever first; then the 300 s hold and the 120 s
recovery window. Whole stage 2: ≤ 30 runs, ≤ 6 h of node time. No escalation after an OOM beyond the listed budgets; the
JVM-default heap is the last budget. After every run: no Hadoop daemon left (`jps`, `ps … NameNode|DataNode`), attacker
and probe stopped, heap dumps analysed then deleted (keep size, sha256 prefix, findings).

### 2.8 Controls and intervention

All at the 2 GiB main condition, same build (except I1/I2), same flags, fresh format, same data setup, probe running.
k₁ = the queued-call count at the first OOM of the first T-2G run (from its dump), fixed after that run and recorded before
the controls start.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-2G** test | 3 | defaults, H = 2 GiB | `noread`, N = 8,000 on `/oc28/d`, hold 300 s | O1 in 3/3 |
| **T-4G, T-8G, T-16G** upward search | 1 each | defaults | `noread`, N = 16,000 / 32,000 / 64,000 | O1, k per §2.4 |
| **T-def** shipped heap | 3 | defaults, no `HADOOP_HEAPSIZE_MAX` (≈ 30.0 GiB) | `noread`, N = 120,000 | O1 in 3/3, k ≈ 32,500–42,500; reports the largest budget that reaches the endpoint |
| **CA** low multiplicity (V2) | 3 | defaults, H = 2 GiB | `noread`, N_A = ⌊0.7 × k₁⌋ + k₀, hold 300 s | no OOM; heap after GC = B + (N_A − k₀) × u ± 5 %, flat over the hold (< 1 MiB/min); attacker connection not closed by the server; probe ≥ 99 % |
| **CB** matched reading client (V2, attribution) | 3 | defaults, H = 2 GiB | `read`, N = 8,000 on `/oc28/d` (same calls and pacing), hold 300 s | no OOM; 8,000/8,000 responses received; `SentBytes` ≈ 8,000 × R; heap after GC ≈ B (≤ B + 50 MiB) after the run: the volume of listings alone does not hold memory, the unread queue does |
| **CC** small responses (supporting, 1 run) | 1 | defaults, H = 2 GiB | `noread`, N = 8,000 on the empty `/oc28/e` (response ≈ 60 B) | no OOM; heap rise ≈ 8,000 × ≈ 1.2 kB ≈ 10 MiB: memory follows the response size, not the call count |
| **I1** intervention: bound the queue (V4) | 3 | diagnostic build 1 (below), H = 2 GiB | as T-2G | no OOM; one `DIAG-I1` WARN per run when the attacker's queued bytes pass 64 MiB (≈ 212 queued responses beyond k₀); the attacker's writes then fail (reset/EPIPE); heap peak ≤ B + 250 MiB; probe ≥ 99 % |
| **I1-CB** throughput check | 1 | diagnostic build 1 | as CB | 8,000/8,000 responses, no `DIAG-I1` line: the bound does not stop a reading client's useful work |
| **I2** (optional, attribution of P) | 1–3 if time | diagnostic build 2 (below) | as T-2G with N = 20,000 | still O1, but u ≈ R + 1 kB ≈ 0.30 MiB and k ≈ 5,500–6,500: the `rv` retention is ≈ 60 % of D1 |
| **T-purge** (supporting, the only release) | 1 | defaults, H = 2 GiB | as CA, hold 35 min | the server closes the attacker connection between 15 and 30 min after the stall (attacker sees the close; `NumOpenConnections` −1); heap after GC back to B ± 50 MiB at the next GC; no OOM |

**Diagnostic build 1 (I1)**, a separate distribution copy whose `share/hadoop/common/hadoop-common-3.4.2.jar` is rebuilt
from a patched source copy (`mvn -o -pl hadoop-common-project/hadoop-common package -DskipTests`; the exact diff saved in
`harness/i1/`; the unpatched build must still give O1): add `long queuedRespBytes` to `Server.Connection` (guarded by its
`responseQueue` lock); in `Responder.doRespond`, before `addLast`, add `call.rpcResponse.remaining()` and, if the total
exceeds 64 MiB, log `DIAG-I1 closing <connection>: queued response bytes <n>`, clear the queue and `closeConnection(...)`
(the same lock order as `doPurge`, `:1829-1834`); in `processResponse`, subtract the response's length when its last byte
is written (`:1874-1877`). About 20 lines.

**Diagnostic build 2 (I2, optional):** in `RpcCall.doResponse`'s success branch, set `call.rv = null` after
`setupResponse` (`:1322-1325`). One line; separates P from R, not a fix.

V-mapping: V1 = T-2G (3/3) and T-def (3/3); V2 = CA and CB (3 each; CC supporting); V3 = heap/dump/histograms vs
`SentBytes`/`GetListingOps`/`ReceivedBytes`; V4 = I1 (3/3) with I1-CB for throughput; V5 = first error with thread and
stack + dump (2, 4 GiB) / GC log + D-hist histogram (larger); V6 = every capacity setting default in T arms (§2.3); V7 =
2 GiB (standing rule) up to the JVM default heap.

### 2.9 Owner calls before stage 2

1. **Caught handler OOM as the endpoint** (as U2): the predicted first OOM is caught by the IPC layer and the NameNode stays
   up, with other users losing service while the attacker holds its connection (up to 15–30 min, repeatable by
   reconnecting). The same question U2's verdict carries ("is a caught handler OOM enough") applies here.
2. **Data precondition:** the design lists a world-readable directory of 1,000 entries created by the superuser (an
   existing shared dataset). The alternative is an attacker-written directory in a world-writable `/tmp` (needs the admin
   to have created `/tmp` 1777, as most deployments do). Recommended default: the superuser-created directory (the
   attacker writes nothing, 3-b level "any user name" via a read of a world-readable path).
3. **Hand-written client:** the stock Hadoop client always reads responses and caps async calls at 100 per client; the
   trigger as designed needs a raw-socket client (any user name under `simple` auth). A stalled stock client (HADOOP-18389's
   slow network) reaches the same holder more slowly; not tested here. A note for stage 3-b.

`sha256 of §1–§2 at freeze: 9f7e49fd5d9a63c34a449dbff713b1a21dd56e6ab6eac8fc31227148a56eaa8e` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-06 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
