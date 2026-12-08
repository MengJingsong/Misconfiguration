# U31 — `Server.Responder` write selector × kept-open connections: the NameNode keeps the whole protobuf response of each connection's last Responder-written call after it has been sent (≈ 7.6 MB per legal 10,000-block `getBlockLocations`, one per open connection)  <!-- file: hadoop/cases/Server.Responder.writeSelector--written-response-proto-kept-per-open-connection/Server.Responder.writeSelector--written-response-proto-kept-per-open-connection.md -->

| Field | Value |
|---|---|
| Case ID | `U31` = `hadoop:U31` (U = unprotected-accumulation case: memory with no applicable control; README "ID prefixes"; number reserved by the owner's session on 2026-12-07 for this row, clear of the wave-2 rank numbers) |
| From | `hadoop:OC-267` (Agent `phase-2 (S1)`), found by S1's post-verdict diagnostic A4. Not a retry (no retry row). |
| Phase-1 case file | none (the holder has no capacity constraint; no phase-1 case or stage-4 result) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`; read at `systems/hadoop/source/` of this repository, unmodified; `Server.java` sha256 `78672081…`, identical to GitHub's `rel/release-3.4.2` and to `pc85`'s source tree); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc85`; OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-07 (read-only inspection of `pc85`; nothing run) |
| Stage 2 (verify) | OOM-agent stage-2 session working as Jingsong (fresh), 2026-12-07 17:15–22:47 MST, node `pc85`; 20 node runs (§3) |
| Verdict | **true positive** — `verified-OOM · deployment` (§4) |
| Client type | malicious — ~3,210 kept-open raw-socket connections each sending pipelined getBlockLocations for a 10,000-block file and reading slowly; a careless stock client over a real network may also hit it (not run) (owner rule 2026-12-08) |

**Domain:** NameNode Java heap (one budget; no direct memory, no container). **Direction:** unprotected accumulation ·
retention (no capacity control covers the memory; the multiplier, open connections, ships unlimited). **Interpretation:**
suspected implementation defect — a **regression** of HADOOP-8986 (fixed 2012), reintroduced by HDFS-13665 (3.3.0) (§1.4).
**Regime:** default (shipped `*-default.xml`, bring-up settings only; legal data). **Main budget:** the **JVM-default heap**
(no `HADOOP_HEAPSIZE_MAX`; 30.0 GiB on `pc85`), the strongest claim; 2 / 8 GiB supporting rungs.

## Summary

- **Conclusion (stage 2): true positive, `verified-OOM · deployment`.** At the JVM-default 30.0 GiB heap the NameNode took
  `OutOfMemoryError: GC overhead limit exceeded` (IPC handlers, caught; process up, service lost) at k = 3,209 / 3,212 / 3,209
  answered-and-kept connections (3/3; predicted [2,750, 3,700]), each holding one 7.28 MiB response tree through the Responder's
  write-selector attachment; T-8G k = 847, T-2G k = 209; controls CB (2,246 connections) and CA (closed after the answer) 0/3 and
  0/3; intervention I1 (`call.rv = null` after the last byte) 0/3 with every response delivered (§3, §4).
- **Hypothesis under test (stage 1).** When an IPC handler cannot write a whole response in one non-blocking pass, it
  registers the connection with the Responder's write selector **with the `RpcCall` as the key's attachment**
  (`Server.java:1900-1901`). The Responder finishes the write, nulls only `rpcResponse` (`:1876`, the HADOOP-8986 fix) and
  sets `interestOps(0)` (`:1810`): the key stays registered for the connection's life with its attachment, and the
  attached `RpcCall.rv` (`:1175`, set at `:1210`/`:1262`, never cleared) keeps the **whole response protobuf tree** of a
  call that has been **fully sent and read**. One tree per connection (the next Responder-written response on the same
  connection replaces it); released after close only at the Responder's next `select` (another connection's partial write,
  or the 15-min `ipc.server.purge.interval` timeout). Connections are unlimited (`ipc.server.max.connections` = 0) and idle
  ones are never closed below 4,000 open connections (`ipc.client.idlethreshold`). So **one user (any name, `simple`
  auth) who opens ≈ 2,750–3,700 connections, makes on each one ordinary `getBlockLocations` of a legal 10,000-block file
  (≈ 2.94 MB on the wire, ≈ 7.6 MB of retained tree), reads the answer slowly and then keeps the connection open and idle,
  drives the JVM-default 30.0 GiB NameNode heap to `OutOfMemoryError`** — no concurrency beyond 32 connections in flight,
  every call answered and read in full, every file within `max-blocks-per-file`.
- **Evidence already on file (S1 A4, a diagnostic, not this case's verdict):** root path `IPC Server Responder` →
  `EPollSelectorImpl.fdToKey` → `SelectionKeyImpl.attachment` → `Server$RpcCall.rv` → response proto, every retained tree
  dominated by the attachment (h2, h3); one tree per connection whatever the handler count (h3: 12 connections, 7
  handlers); release after close only at the next Responder select (h3: 15 min); `OutOfMemoryError` at the JVM-default heap
  on the 32nd sequential call of a slow reader with 31 kept-open connections, each holding one 1,000,000-block batched
  response (h5); at 2 GiB on the 11th (h4t); controls closed-after-answer (h4c1) and read-at-once (h4c2) did not OOM.
- **Predicted endpoint:** `java.lang.OutOfMemoryError` (GC overhead limit exceeded or Java heap space) at
  k ∈ [2,750, 3,700] answered-and-kept connections at 30.0 GiB (3/3), first taken by whichever thread allocates (an IPC
  handler building the next `getBlockLocations`, caught by `RpcCall.run`, or a Jetty/daemon thread); full-GC class histogram
  at the endpoint: `LocatedBlockProto` ≈ k × 10,001, ≥ 80 % of the live heap. Controls: the same calls with each connection
  closed after its answer (CA), 0.7 k₁ connections (CB); intervention `call.rv = null` after the write (I1): no OOM 3/3 each.
- **Root cause claimed:** the Responder's write-selector key outlives the write it was registered for and keeps the call
  that registered it; since HDFS-13665 that call carries its full response object (`rv`) for its whole life, so the release
  HADOOP-8986 added (`rpcResponse = null`) no longer frees the response. Nothing bounds the number of such keys except the
  number of open connections, which ships unlimited.

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-07, before this session's write-back)

> | OC-267 | 2026-12-07 | none | phase-2 (S1) | NameNode IPC Responder keeps the protobuf response of the last answered large call on each connection: when the handler cannot write a response in one non-blocking pass it registers the connection with the Responder's write selector with the `RpcCall` as the key's attachment (`Server.java:1900-1901`); after the write only `rpcResponse` is nulled (`:1876`), the key stays (`interestOps(0)`, `:1810`) and `RpcCall.rv` (never cleared, `:1175`, `:1210`) keeps the whole response tree (≈ 760 B per located block, ≈ 2.6 × the serialized size). Released only by a later Responder-written response on the same connection, or after close at the Responder's next select (another partial write, or `ipc.server.purge.interval` = 15 min, `:1733`); connections are unlimited (`ipc.server.max.connections` = 0) and idle ones are not closed below 4,000 (`:4138`). Root path `IPC Server Responder` → `EPollSelectorImpl.fdToKey` → `SelectionKeyImpl.attachment` → `Server$RpcCall.rv` → response proto. Any user, legal data, one call at a time: 31 kept-open connections of a slow-reading client × one 1,000,000-block `getBatchedListing` response (100 × a legal 10,000-block file, 0.76 GB tree each) reach `OutOfMemoryError` at the JVM-default 30 GiB heap (S1 A4 run h5); 10 × 196,608 blocks at 2 GiB (h4t). An amplifier in S1 (CC near miss, I3). Found in S1's post-verdict diagnostic (owner-approved follow-up, 2026-12-07); not designed. [details](../../../OOM-exp/hadoop/cases/dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo/amendments.md) | CP-14, CP-7, CP-12 | open |

Checked against the pinned source (§2.1): every line reference holds. Two precisions to the row: (1) the retained object is
the response **message** (`RpcWritable$ProtobufWrapper.message`); the serialized `byte[]` is released (`:1876`), so per tree
only ≈ 760 B per located block stays, not R + P as in U6's queue; (2) the attachment is set only by a **handler's** partial
write (`processResponse(…, inHandler=true)`, `:1888-1901`); a Responder-side write (`inHandler=false`) never re-registers, so
with several responses queued on one connection the attached call is the one that first went to the Responder, not the
last one written (§2.1 step 4).

### 1.2 What this design covers, and how it differs from U6, S1 and B30

**Distinct from U6 (`Server.responseQueue--non-reading-client-pins-built-responses`).** Same `Server` class, same `rv` field,
a different holder path, state, multiplier, release and fix:

| | U6 (verified true positive) | U31 (this case) |
|---|---|---|
| Holder path | `Connection.responseQueue` (a `LinkedList<RpcCall>`) → each queued `RpcCall` (`rpcResponse` `byte[]` **and** `rv`) | the write selector's `SelectionKeyImpl.attachment` → **one** `RpcCall` → `rv` only (`rpcResponse` already `null`) |
| State of the response | built, **not yet written** (the client does not read) | **fully written and read** by the client; the call is finished (`rpcCount` back to 0, queue empty) |
| Per connection | unbounded number of queued calls (31,319 on one connection at 30 GiB) | exactly one (replaced by the next Responder-written response on that connection) |
| Multiplier | calls pipelined on one connection | number of open connections |
| Client behaviour | never reads | reads every byte, only later than the handler writes (a 2 s pause), then stays connected and idle |
| Release | the client reads or closes (then the Listener's accept key keeps the closed `Connection` until the next accept, U6 A1), or the purge after 15–30 min | a later partial write on the same connection, or, after close, the Responder's next `select` (another connection's partial write, or the 15-min timeout); a new accepted connection releases nothing (A4 h2, h3) |
| U6's intervention (I1: 64 MiB bound on queued response bytes) | removes U6 | no effect: the queue is empty (0 queued bytes) |
| U31's intervention (`call.rv = null` after the last byte, §2.8) | no effect on U6 (queued calls are not yet written) | removes U31 |

**U6 A1 (the Listener accept key) is not this path:** that key's attachment is the last accepted `Connection`
(`Listener.doAccept`, `Server.java:1636`), which holds a closed connection's *queue*; here the attachment is an `RpcCall` on
the Responder's **write** selector, its connection is open and its queue empty, and accepting new connections released
nothing in A4 (h2 step a5, h3 step b3). A shared root: `rv` is the field U6 §1.1 named for 60 % of its queued bytes; U6's
optional I2 (`rv = null` after serialization, not run) would remove both retentions.

**S1 and B30.** In S1, OC-267 was an amplifier (the trees of answered calls stayed live beside the builds: CC near miss, I3,
§3.11 item 4); B30's frozen design lists the same retention as an unclaimed confound (its D7) and separates it by
answered-call counts. U31 isolates it: the per-call response is a **protected-path** response (one `getBlockLocations` of a
file at the `max-blocks-per-file` contract; no batched listing, no per-path budget, no `concat` past the limit), and the
endpoint needs no concurrent build (≤ 32 connections in flight). B30 is in stage 2 on `pc89`; U31 neither touches it nor
depends on its result. One supporting arm (TB, §2.8) reuses A4's h5 shape (batched amplifier) only to answer the
file-descriptor question (§2.9 call 1).

### 1.3 Phase-1 case, stage 4 and the evidence on file

- **Phase-1 case and stage 4:** none. No capacity constraint governs the holder: `ipc.server.max.response.size` (1 MiB) only
  logs (`Server.java:3557-3559`; phase-1 true negative, U6 §1.3); `ipc.server.max.connections` ships 0 (disabled);
  `ipc.client.idlethreshold` (4,000) is a connection-lifetime rule, not a memory bound.
- **S1 A4 (post-verdict diagnostic on `pc85`, 2026-12-07 15:55–16:50 MST; [S1 amendments.md](../dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo/amendments.md),
  harness [`harness/holder/`](../dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo/harness/holder/),
  logs [`logs/holder/`](../dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo/logs/holder/)).**
  Readings used here for sizing only (a diagnostic, not a verdict; stage 2 re-measures):
  - h1: a client that reads at once on loopback → every response (14–43 MB) "Wrote N bytes" whole by the handler: nothing
    retained. h2: the same with a 2 s wait → partial write → one tree retained per connection, replaced by a later slow
    call on the same connection, not by a fast one or a small one; root path through the Responder's write selector.
  - h3: 12 kept-open connections, one slow batched call each → 12 trees (7 handlers, 1 reader): per connection; 6 closed →
    still 12 until a slow call on a new connection (then 7); all closed at 16:08:39 → still 7 until **16:20:47–16:22:48**
    (last Responder write 16:07:12 + 15 min). Dump d3: 7 trees + their 7 `RpcCall`s reachable **only** through
    `SelectionKey.attachment`. A slow `getBlockLocations` on `big` (49,152 blocks) retained one tree of 49,153
    `LocatedBlockProto` (≈ 738 B per block from that histogram).
  - h4t (2 GiB): 1 tree of 196,608 blocks per call (≈ 142 MiB, 759 B/block); the 11th sequential call took `OutOfMemoryError:
    GC overhead limit exceeded` (handler 0, `createLocatedBlock`). h4c1 (closed after each answer): ≤ 1 tree. h4c2 (reads at
    once): calls 1–13 written whole, call 14 partial → 1 tree: retention needs a reader slower than the handler.
  - h5 (JVM default, 30.0 GiB, `legal` × 100 per batched call, 1,000,000 blocks, 297,026,040 B response): 728 MiB = 764 B per
    block per tree; linear to 30 trees = 22,305 MiB; **call 32 took `OutOfMemoryError: GC overhead limit exceeded`** in a
    handler after 281 s of thrash; end histogram 31 trees, 23,033.7 MiB live (0.75 H with the failing build).
  - h4t-v1 (artifact): a "wait before reading" client degraded into an immediate reader when the build outlasted the wait —
    the reason this design pins the client's pause **after** the server starts writing (§2.5).

### 1.4 JIRA and git prior art (read-only; nothing posted)

Snapshot 2026-12-07 (≈ 19:00–19:05 MST), `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (`P`), requests ≥ 3 s apart. Raw JSON in [`jira/`](jira/) (`q1.json`–`q15.json`,
issue files `<KEY>.json`); scripts [`scripts/jq.sh`](scripts/jq.sh) (search) and [`scripts/ji.sh`](scripts/ji.sh) (one issue),
copied from S1. Git evidence (GitHub REST API and `raw.githubusercontent.com`, read only; the history clone of
node-requirements.md is not on this node): [`jira/git-12eb3b8-HADOOP-8986.json`](jira/git-12eb3b8-HADOOP-8986.json),
[`jira/git-e27708c-HDFS-13665.json`](jira/git-e27708c-HDFS-13665.json), [`jira/git-history.txt`](jira/git-history.txt).

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "attach" AND text ~ "Responder"` | 622 | (stemming matches "attachment" everywhere) HADOOP-2789 (Responder race), HADOOP-10300 (deferred responses) — related; nothing on retention |
| q2 | `text ~ "writeSelector"` | 4 | HADOOP-7146 (selector fd leak), HADOOP-2789, HADOOP-16700, HADOOP-16266 — related |
| q3 | `text ~ "RpcCall" AND (text ~ "leak" OR text ~ "retain" OR text ~ "retained")` | 10 | none on point |
| q4 | `text ~ "\"Responder\"" AND (text ~ "\"memory leak\"" OR text ~ "leak")` | 7 | HADOOP-7146 — related |
| q5 | `text ~ "SelectionKey" AND (text ~ "attachment" OR text ~ "attach")` | 12 | **HADOOP-8986**; HADOOP-2789, HADOOP-18024 (Listener `doAccept` channel), HADOOP-13219, HADOOP-1841 — related |
| q6 | `text ~ "never released" AND (text ~ "Call" OR text ~ "response")` | 213 | **HADOOP-8986**; rest off point |
| q7 | `text ~ "setResponseFields" OR text ~ "\"Server.RpcCall\"" OR text ~ "RpcCall.rv"` | 3 | **HDFS-13665** (introduced `rv`), HDFS-13399, HDFS-17337 — related |
| q8 | `summary ~ "Responder" AND (text ~ "memory" OR text ~ "heap" OR text ~ "OutOfMemoryError" OR text ~ "OOM")` | 4 | none (DataNode PacketResponder, WebHDFS) |
| q9 | `text ~ "HADOOP-8986"` | 1 | HADOOP-8986 itself: no later issue cites it (no reopen, no follow-up) |
| q10 | `("slow reader"/"slow client"/"slow clients") AND (Responder/IPC/RPC)` | 13 | HADOOP-1841 (asynchronous Responder), HADOOP-2909 (idle management) — related |
| q11 | `text ~ "\"ipc.server.max.connections\""` | 0 | — |
| q12 | `(summary ~ "IPC" OR summary ~ "RPC") AND summary ~ "leak"` | 9 | HADOOP-637, HADOOP-6460, HADOOP-6833, HADOOP-7146 (fixed, other holders), HADOOP-13436, HADOOP-18800 (open; client connections / scan interval) — related |
| q13 | `text ~ "\"Wrote partial\"" OR text ~ "\"partial write\""` | 8 | none |
| q14 | `text ~ "getBlockLocations" AND (OutOfMemoryError/OOM) AND (connections/Responder)` | 3 | none |
| q15 | `(summary ~ NameNode/Namenode) AND (summary ~ heap/memory/OOM) AND text ~ "protobuf"` | 3 | none |

Closest issues, read in full:

| Issue | State | Match (stage 3-a scale, stage-1 reading) | What it says |
|---|---|---|---|
| **HADOOP-8986** "Server$Call object is never released after it is sent" (2012-10-26) | Closed, Fixed 2.0.3-alpha / 0.23.5 | **exact holder and trigger** | "When an IPC response cannot be returned without blocking an Server$Call object is attached to the SelectionKey of the write selector. However the call object is never removed from the SlectionKey. So for a connection that rarely has large responses but is long lived there is a lot of data." Robert Evans: an MR AM with 3,000 reducers, peak heap 500 → 285 MB with the fix. **Fix (commit `12eb3b8`):** two lines in `processResponse`: `//Clear out the response buffer so it can be collected` / `call.rpcResponse = null;` — today's `Server.java:1875-1876`. The call stays attached (the key is not cleared); only its buffer is freed. |
| **HDFS-13665** "[SBN read] Move RPC response serialization into Server.doResponse" (2018-06-08) | Resolved, Fixed 3.3.0 (branch HDFS-12943) | introduces the regression (not about memory) | Commit `e27708c` (authored 2018-07-11, on trunk 2018-12-24 with the Observer-read branch): replaces `bufferedRv`, which was kept only when an `AlignmentContext` was set, with `private Writable rv` set for **every** call (`setResponseFields(value, responseParams)` in `RpcCall.run`, serialization deferred to `doResponse`); nothing clears it after serialization or after the write. |
| HADOOP-1841 (fixed 0.16.0) | Fixed | related | origin of the asynchronous Responder and its write selector |
| HADOOP-7146 (fixed 0.22.0) | Fixed | related | the Responder's selector was never closed (fd leak), a different resource |
| HADOOP-18389 (open), HADOOP-6460, HADOOP-637, HADOOP-6833 | various | related | U6's queue (18389), the handler response buffer (6460), direct buffers per call (637), client call parameters (6833): other holders |

**Git history** ([`jira/git-history.txt`](jira/git-history.txt)): `Writable rv;` is absent from `Server.java` at
`rel/release-2.8.0`, `2.9.0`, `3.0.0`, `3.1.0`, `3.2.0` (there the response value is a local of `RpcCall.run`) and present at
`2.10.0`, `3.3.0`, `3.3.1`, `3.3.6`, `3.4.0`, `3.4.2` and trunk; `rpcResponse = null` (the HADOOP-8986 fix) is present in all.
Trunk (`Server.java` head commit `5c0d1c71bbf`, 2026-11-24, HADOOP-20085) has no `rv = null` and no `attach(null)`: the
retention is unchanged after 3.4.2.

Documented? `ipc.server.purge.interval` (`core-default.xml:2561-2565`, "Define how often calls are cleaned up in the
server"), `ipc.server.max.connections` (`:3848`), `ipc.client.idlethreshold` (`:2386`) say nothing about response memory
held by finished calls. Not `documented`.

**Stage-1 prior-art verdict: regression** — the exact holder was reported and fixed in HADOOP-8986 (2012) by freeing the
attached call's response buffer; HDFS-13665 (3.3.0, also in 2.10.0) gave every call a field holding the whole response
object, which that fix does not cover, so the retention came back (≈ 2.6× the bytes the 2012 fix freed). No issue reports
the return; not fixed on trunk. Not picked as a positive control (the pinned 3.4.2 contains the old fix **and** the
retention); stage 3-a decides between `regression` and `known-fixed (incomplete)`.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation — retention per open connection**; technique notes: [`default-convergence-playbook.md`](../../../default-convergence-playbook.md) "multiplicity" (vary the number of memory-holding owners, here connections, at a fixed per-owner footprint), [`bypass-playbook.md`](../../../bypass-playbook.md) "ownership / release defect" for the release rule and the intervention)

All lines are `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java` at 3.4.2 unless named.

1. **Connect as any user, as often as wanted.** Under `hadoop.security.authentication` = `simple` (`core-default.xml:119`)
   a client sends the 7-byte connection header and a context frame naming any `effectiveUser`. No connection limit applies:
   `ipc.server.max.connections` = 0 (`core-default.xml:3848`; `isFull()` false when ≤ 0, `:4089-4090`); per-user counts
   (`userToConnectionsMap`) are only counted. One Reader thread (`ipc.server.read.threadpool.size` = 1) serves all.
2. **An ordinary legal call with a few-MB answer.** `getBlockLocations(src, 0, Long.MAX_VALUE)` (stock API:
   `DistributedFileSystem.getFileBlockLocations(p, 0, len)` → `DFSClient.getBlockLocations`) → `NameNodeRpcServer.getBlockLocations`
   (`NameNodeRpcServer.java:788-797`) → `FSNamesystem.getBlockLocations` (`FSNamesystem.java:2186-`, read lock) →
   `FSDirStatAndListingOp.getBlockLocations` (`FSDirStatAndListingOp.java:145-200`; length clipped to the file size,
   `createLocatedBlocks(…)` for every block, `:182-184`). For a file at the `dfs.namenode.fs-limits.max-blocks-per-file`
   contract (10,000 blocks, `hdfs-default.xml:485`; enforced on `addBlock`) the answer is 10,000 `LocatedBlock`s + the last
   block. The translator converts them into one `GetBlockLocationsResponseProto` (`ClientNamenodeProtocolServerSideTranslatorPB.java:464-479`,
   `PBHelperClient.convert(LocatedBlocks)`, `PBHelperClient.java:2268`): ≈ 10,001 `LocatedBlockProto` trees, ≈ 760 B of heap
   per block (A4: 738–764 B), serialized ≈ 294 B per block (S1 R0: 294.4) → **R ≈ 2.94 MB, tree P_t ≈ 7.6 MB**.
3. **The tree is kept as `rv`; the bytes are written.** `RpcCall.run` stores the return value with `setResponseFields(value,
   …)` (`:1262`, `:1208-1212`) before `sendResponse()`; `doResponse` serializes `call.rv` into `new byte[length + 4]`
   (`:1321-1326`, `:3550-3561`, `:3593`) and hands the call to `Responder.doRespond` (`:1927-1938`). `rv` is never set to
   `null` (its only writes are `:1181` (copy constructor) and `:1210`).
4. **A handler's partial write attaches the call to the write selector.** With the connection's queue empty the handler
   writes what the socket takes (`processResponse(…, true)`, `:1870`; 8 KiB chunks, `:3911`, `:3923-3931`). If bytes remain
   (`:1882-1901`) it re-queues the call, then `writeSelector.wakeup()` and `channel.register(writeSelector, OP_WRITE, call)`
   — **the call is the key's attachment** (`:1900-1901`); for an already registered channel `register` replaces the
   attachment. The Responder (`doAsyncWrite`, `:1795-1820`) writes the rest as the client drains; when the queue is empty it
   sets `key.interestOps(0)` (`:1810`) and leaves the key **registered with its attachment**. A Responder-side write
   (`inHandler` = false) never registers, so the attachment is always the call whose handler first found the socket full.
5. **The written call is released only of its buffer.** On the last byte `processResponse` nulls `call.rpcResponse`
   (`:1875-1876`, HADOOP-8986) and decrements `rpcCount` (`:1877`); the `RpcCall` (with `rv`) stays reachable from the key:
   `IPC Server Responder` → `EPollSelectorImpl.fdToKey` → `SelectionKeyImpl.attachment` → `RpcCall.rv` →
   `RpcWritable$ProtobufWrapper.message` (A4 root path). Retained per connection: **one P_t**.
6. **When it goes.** (a) A later handler partial write on the same connection replaces the attachment (A4 h2). (b) After the
   connection closes, its key is cancelled but stays in the selector — with the attachment — until the Responder's next
   `select` deregisters it; that `select` (`:1733-1734`) returns on a wakeup (another connection's partial write,
   `:1900`), on a write-ready key, or after `ipc.server.purge.interval` = 15 min (`core-default.xml:2561`,
   `CommonConfigurationKeysPublic.java:513`, `:562-569`). (c) Nothing else: not a small call on the connection (written whole,
   never registers), not a new accepted connection, not the purge loop (`doPurge` only looks at queued calls, `:1827-1838`;
   the queue is empty).
7. **Open connections are not closed for being idle.** After the drain `rpcCount` = 0 (idle, `:2147-2149`), but the idle scan
   (`closeIdle(false)` every `ipc.client.connection.idle-scan-interval.ms` = 10 s) stops as soon as fewer than
   `ipc.client.idlethreshold` = 4,000 connections are open (`:4138`, `core-default.xml:2386`); above that it closes at most
   `ipc.client.kill.max` = 10 per scan, and only connections idle for 2 × `ipc.client.connection.maxidletime` = 20 s
   (`:4014`, `:4142-4145`). Below 4,000 open connections a kept-open idle connection lives as long as the client keeps it.
8. **Bound.** Retained ≈ (open connections that had a handler partial write + connections closed since the Responder's last
   `select`) × the size of their attached responses. Nothing counts it; no metric shows it (`SentBytes` counts what left;
   `NumOpenConnections` counts sockets).
9. **Failure path** (as U6 §2.1 step 7 and S1 §3.11 item 3): under Parallel-GC thrash the next allocating thread takes the
   error — an IPC handler inside `getBlockLocations` or `setupResponse` (caught, `:1246-1249`, `:3528-3539`, an error
   response), a Jetty thread, a daemon monitor; the Reader's `Bug in read selector!` → `ExitUtil.terminate(1)`
   (`:1522-1524`); the Responder catches OOM and sleeps 60 s (`:1784-1792`), stalling every pending write.
10. **Client side (why the slow reader).** Whether the handler's write is partial depends on the socket: on loopback (MTU
    65,536) a reader that drains at once lets the handler write tens of MB whole (A4 h1, h4c2); a client that reads later
    than the handler writes (a slow reader, or a real network with a small send buffer on a fresh connection) makes every
    response larger than the kernel's socket buffers (≈ 2.5 MB measured in U6 R0: 2,462,336 B unsent server-side +
    101,760 B in the client's queue) go through the Responder. The design pins the client (§2.5).

**Why unprotected accumulation, not bypass.** No capacity control's contract claims this memory: `ipc.server.max.response.size`
only logs; there is no per-connection or server-wide count or byte bound on retained responses; the multiplier's own limit
(`ipc.server.max.connections`) ships disabled — an unprotected configuration of the multiplier, not a bypassed control.
The cause is a release defect (a regression, §1.4), which is the case's interpretation, not its direction by measurement
(*Classification by measurement*: no applicable control → unprotected). The isolated variable is the **number of
kept-open connections n**, at a fixed per-connection footprint P_t (one legal response tree).

### 2.2 Protection map

| Domain / control | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 retained written response** (`RpcCall` attached to the write selector key → `rv` → `GetBlockLocationsResponseProto` tree) | built in the handler (`:1262`, translator); attached at `:1901`; `rpcResponse` freed at `:1876`; `rv` freed only when the key is replaced or deregistered (§2.1 step 6) | **none** | **one per connection** that had a handler partial write; connections unbounded (D4) | **none**: no counter, no metric | standing while the connection is open; after close until the Responder's next `select` (≤ 15 min) | NameNode heap |
| **D2 per-response size** `max-blocks-per-file` | `FSDirWriteFileOp` `addBlock` check | 10,000 blocks per file, **hard; holds** (legal file) | per call: ≤ 10,001 located blocks (P_t ≈ 7.6 MB, R ≈ 2.94 MB) | does not bound how many responses stay | — | — |
| **D3 in-flight calls** (built responses not yet fully read) | handler stack, `rpcResponse` + `rv` until the client drains (U6's holder, transient here) | none (U6) | ≤ 2 per connection in flight × ≤ P connections in flight (the attacker's parallelism, §2.5) | — | ≤ the 2 s pause + drain | heap (≤ P × 21 MB) |
| **D4 connection count** `ipc.server.max.connections` | `ConnectionManager.register` (`:4089-4090`) | **0 = disabled** | per server | not a memory control | — | — |
| **D5 idle close** `ipc.client.idlethreshold` / `kill.max` / `maxidletime` | `closeIdle(false)` every 10 s (`:4130-4149`) | only above 4,000 open connections, ≤ 10 per scan, idle ≥ 20 s | per server | not a memory control; inactive below 4,000 | — | — |
| **D6 purge** `ipc.server.purge.interval` | Responder `select` timeout and `doPurge` (`:1733-1783`, `:1827-1838`) | 15 min; `doPurge` acts on queued calls only | per server | releases D1 of **closed** connections at the latest after 15 min; never an open one | — | — |
| **D7 response-size log** `ipc.server.max.response.size` | `setupResponse` (`:3557-3559`) | 1 MiB: logs "Large response size" (each 2.94 MB response logs a WARN) | per call | none | — | — |
| **D8 kernel socket buffers** | `tcp_wmem` 4096 16384 4194304, `tcp_rmem` 4096 131072 6291456 on `pc85` (checked) | ≈ 2.5 MB absorbed per stalled connection (U6) | per connection | outside the heap | while the client pauses | not the heap |
| **D9 file descriptors** (environment) | the NameNode process's `nofile` limit | 65,536 in every arm (as S1/U6/A4; §2.3, §2.9 call 1) except TB (1,024) | per process | caps D4 | — | — |
| **D10 OOM handlers** | `RpcCall.run` `:1246-1249`, `setupResponse` `:3528-3539` (caught); Reader `:1522-1524` (terminate); Responder `:1784-1792`, Listener `:1573-1580` (sleep 60 s) | not controls | — | — | — | — |

### 2.3 Configuration and budget audit

- **Node:** `pc85` (`pc85.cloudlab.umass.edu`; read-only check 2026-12-07 17:00 MST): 32 cores (Xeon E5-2667 v2), 125 GiB RAM,
  Ubuntu 22.04.2, kernel `5.15.0-203-generic`, cgroup v2; an 8 GiB swap partition (`/dev/sda99`, unused) → the NameNode runs in a
  transient systemd scope with `MemorySwapMax=0` (as S1 N3, A4 `hrun.sh`); `/mydata` 707 GB and 50.1M inodes free; idle (no Java
  process, load 0.00); `/mydata/s4/` exists and is empty (no lock); leftovers `/mydata/jingsong-oom/S1/` (326 MB) and
  `/mydata/jingsong-oom/S1-holder/` (140 MB, A4's golden name directory and runs) — not used by U31 (fresh golden, §2.5);
  `/mydata/jingsong-s4/hadoop-base` present (hdfs jar sha256 `87f1a7ae…` = S1's base; `hadoop-common-3.4.2.jar` `b049c9e2…`; source
  `Server.java` `78672081…` = the pinned file). PATH `java` is OpenJDK 11: every daemon and tool runs with
  `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64` (`1.8.0_514`). Network: `lo` MTU 65,536; `net.ipv4.tcp_rmem` 4096 131072 6291456,
  `tcp_wmem` 4096 16384 4194304, `net.core.somaxconn` 4096, ephemeral ports 32768–60999. Login `nofile` soft 1,024 / hard 1,048,576.
- **Build:** the node's 3.4.2 distribution copied per run (`/mydata/jingsong-oom/U31/runs/<run>/hadoop`), unpatched in every arm
  except I1 (diagnostic build 1, §2.8).
- **JDK and GC:** JDK 8 Parallel GC (`UseParallelGC` true, `UseGCOverheadLimit` true); no `-Xmx` → `MaxHeapSize`
  **32,210,157,568 B = 30.0 GiB**, `MaxNewSize` 10,736,369,664 (checked on `pc85`). No `-Xms`. Record `jcmd <pid> VM.flags` per run.
- **Capacity constraints (all shipped defaults; V6), recorded with `hdfs getconf -confKey` per run:** `ipc.server.max.connections` 0;
  `ipc.client.idlethreshold` 4000; `ipc.client.kill.max` 10; `ipc.client.connection.maxidletime` 10000;
  `ipc.client.connection.idle-scan-interval.ms` 10000; `ipc.server.purge.interval` 15; `ipc.server.max.response.size` 1048576;
  `ipc.server.read.threadpool.size` 1; `ipc.server.listen.queue.size` 256; `ipc.server.handler.queue.size` 100;
  `ipc.maximum.data.length` 134217728; `dfs.namenode.handler.count` 10; `dfs.namenode.fs-limits.max-blocks-per-file` 10000 (holds);
  `dfs.namenode.fs-limits.min-block-size` 1048576; `dfs.ls.limit` 1000; `dfs.batched.ls.limit` 100 (TB only);
  `dfs.namenode.accesstime.precision` 3600000; `dfs.block.access.token.enable` false; `hadoop.security.authentication` simple;
  `dfs.permissions.enabled` true. None derives from the heap except the NameNode's hash tables (part of B).
- **Bring-up (environment):** `fs.defaultFS=hdfs://pc85.cloudlab.umass.edu:8020`, `hadoop.tmp.dir`, name/data directories under the
  run folder, `dfs.replication=1` (one DataNode; the conservative choice: replication 3 adds two `DatanodeInfoProto` per block and
  enlarges P_t). Full `*-site.xml` diffs in the run folder (S1's `mkconf.sh`). The IPC DEBUG logger
  (`log4j.logger.org.apache.hadoop.ipc.Server=DEBUG`, as A4) **only in R0** (it shows "Wrote partial" per call); every counted arm
  runs the shipped log level.
- **File descriptors (environment, D9):** the NameNode, DataNode and attacker shells run `ulimit -n 65536` (as S1 `run.sh`,
  U6 and A4 `hrun.sh`; Hadoop's scripts set none, `hadoop-functions.sh` only records `ulimit -a` in the `.out`); arm TB alone
  starts the NameNode with `ulimit -n 1024` (the OS default soft limit). Record `/proc/<pid>/limits`.
- **Client side (the attacker's own process; client behaviour, not a NameNode setting):** a raw-socket client (§2.5) with JVM
  defaults; arm ST uses the stock Hadoop client with unchanged client defaults.
- **Data state (workload, not a constraint), built once (step G, §2.5):** under `/user/attacker` (owner `attacker`, created by the
  superuser as for any user): **`c/legal`** — a closed file of exactly **10,000 one-byte blocks** (1 + one `concat` of 9,999 one-byte
  sources; S1/A4's `legal`; within `max-blocks-per-file`, no limit error); **`w/wide`** — a closed file of exactly **10,000 blocks of
  1 MiB** written with one ordinary output stream, no `concat` (B30's `w/wide`; R0 shows its responses match `legal`'s); `/user/victim`
  for the probe; `/tmp` 1777. Checked each run: `BlocksTotal` = 20,000, `MissingBlocks` = 0.
- **Instrumentation flags (every arm, as S1 after A2/A3):** `-Xloggc:<run>/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps
  -XX:+PrintGCApplicationStoppedTime`; `-XX:OnOutOfMemoryError=onoom.sh` (first-OOM timer, S1 A2); `-XX:+HeapDumpOnOutOfMemoryError
  -XX:HeapDumpPath=<run>/` in every T arm, ST and TB (S1 A3: `hprof-oome.py` names the throwing thread; the dump is then deleted, size and
  sha256 prefix kept; at ≤ 2 GiB also `hprof-paths.py`, §2.6).
- **Budget (V7):** the NameNode heap, labelled *explicit deployment budget* when set with `HADOOP_HEAPSIZE_MAX`
  (`hadoop-env.sh:79`, applied by `hadoop-functions.sh:1494-1498`): **the JVM default** (no `HADOOP_HEAPSIZE_MAX`, as shipped:
  30.0 GiB on the 125 GiB node) is the **main condition** (V1–V5) and the largest budget; **2 GiB** (the standing rule's ideal) and
  **8 GiB** are supporting rungs; R0 runs at 4 GiB (diagnostic). Direct memory: not involved (heap objects; NIO writes use ≤ 8 KiB
  temporary direct buffers, `:3911`). Container: none.
- **DataNode** (bystander): `HADOOP_HEAPSIZE_MAX=2g` on the golden data directory (≈ 20,000 replicas).

### 2.4 Ceiling arithmetic

Per located block (JDK 8, compressed oops, one replica, a 23-character `pcNN.cloudlab.umass.edu` hostname): retained tree
**p = 720–800 B** (A4: 759 B (h4t), 764 B (h5), 738 B (h3's `getBlockLocations` on `big`)); serialized **r = 285–305 B** (S1 R0:
294.4). R0 re-measures both on `legal` and `wide` (pre-registered rule, §2.5).

- **Per connection:** P_t = 10,001 × p = **7.2–8.0 MB** (centre 7.6 MB); R = 10,001 × r ≈ **2.85–3.05 MB** (centre 2.94 MB, one
  "Large response size" WARN per response). In flight per connection (both responses built, before the drain) ≤ 2 × (P_t + R) ≈ 21 MB.
- **Baseline B** (fresh NameNode + DataNode with 20,000 blocks, live heap after full GC; A4/h5 452 MB at 30.0 GiB with 59,152 blocks
  — the heap-derived hash tables dominate — h1 73 MB at 4 GiB): **≈ 0.40–0.48 GB** at 30.0 GiB, 0.12–0.18 GB at 8 GiB, 0.07–0.10 GB at
  4 GiB, 0.05–0.08 GB at 2 GiB. R0 and every run's `histo-base` measure it.
- **Live heap at the endpoint** (Parallel GC, JDK 8; U6 0.77 H at every budget, h5 0.75 H with the failing build, h4t ≈ 0.84 H, S1
  0.70–0.80): **f = 0.72–0.85 × H**.
- **Prediction of k** = attacker connections whose both responses were fully read and that are still open at the first OOM:
  k = (f·H − B − in-flight) / P_t, in-flight = P × 21 MB with P the attacker's parallelism.

| H | P | f·H (GB) | B (GB) | in flight (GB) | **predicted k** | memory if all k held (GB) | N_cap (connections) |
|---|---|---|---|---|---|---|---|
| 2 GiB (2.147 GB) | 2 | 1.55–1.83 | 0.05–0.08 | 0.04 | **175–245** | 1.3–1.9 | 600 |
| R0: 4 GiB | — | — | 0.07–0.10 | — | no endpoint (≤ 41 connections) | ≤ 0.33 | 41 |
| 8 GiB (8.590 GB) | 8 | 6.18–7.30 | 0.12–0.18 | 0.17 | **725–975** | 5.8–7.0 | 2,000 |
| **default 30.0 GiB (32.21 GB)** | 32 | 23.2–27.4 | 0.40–0.48 | 0.67 | **2,750–3,700** | 22.0–26.3 | **3,950** (+ E to 6,000, §2.7) |

  (Low end: f = 0.72, the high B, p = 800 B; high end: f = 0.85, the low B, p = 720 B.) Centre at 30.0 GiB: (0.77 × 32.21 − 0.45 −
  0.67) / 0.0076 ≈ **3,120**. Every predicted k at 30.0 GiB is below the idle-scan threshold (4,000 open connections, including the
  DataNode's and the probe's); the cap 3,950 leaves ≥ 250 connections of margin above the upper prediction.
- **Ratios to counted quantities:** per connection ≈ 300 B received (handshake + two ≈ 120-byte requests) and ≈ 5.9 MB sent, against
  ≈ 7.6 MB retained after the connection has gone quiet: U/K ≈ 1.3 × the bytes the server counted as sent and ≈ 2.5 × 10⁴ × the bytes
  received; the retained heap rises while `SentBytes` and `RpcProcessingTimeNumOps` grow only with completed calls and
  `NumOpenConnections` is the only counter that tracks it (one socket = one tree). Per file K = 10,000 = C of `max-blocks-per-file`.
- **Controls (§2.8) at 30.0 GiB:** CA (each connection closed after its answer): retained ≤ the connections closed after the
  Responder's last `select` ≤ P = 32 trees ≈ 0.24 GB at any quiet moment; CB (0.7 k₁ ≈ 1,930–2,590 kept open): ≈ 14.7–19.7 GB live,
  0.46–0.61 H (below the 0.72 H at which a Parallel-GC NameNode failed in the cases on file); I1: ≈ B + n × (≈ 3–10 kB of connection
  state) ≈ B + 0.04 GB.
- **Time:** per connection ≈ 2.15 s (send the pair, ≈ 0.05–0.1 s to the first byte, the 2 s pause, ≈ 10 ms drain) → ≈ 15 connections
  per second at P = 32: k ≈ 3,100 after ≈ 210 s plus the two 45 s histogram pauses; then GC thrash before the first OOM (h5: 281 s;
  U6 T-def: 5–9 min; S1: 453–557 s in total).

### 2.5 Workload and environment

- **Node and layout:** `pc85` (§2.3), lock `/mydata/s4/NODE-LOCK` (HANDOFF rules), run data under `/mydata/jingsong-oom/U31/`,
  never `/proj`. Single node: NameNode + 1 DataNode (`hdfs --daemon start …`, never `start-dfs.sh`); builder, attacker and probe on
  the same node against the FQDN (routed over `lo`). One measured experiment on the node at a time.
- **Harness** (copied into this folder's `harness/` and adapted; every change listed in stage 2's notes): from S1's
  [`harness/`](../dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo/harness/) `run.sh` / `batch.sh`
  (driver), `mkconf.sh`, `golden.sh` (build only `c/legal` and `w/wide`), `BuildConcat.java`, `NnProbe.java`, `onoom.sh`,
  `hprof-oome.py`, `gcstw.py` (S1 N5's fixed version), `summarize.py`, `mkdiag.sh` (adapted to `org/apache/hadoop/ipc/Server.java`
  and `share/hadoop/common/hadoop-common-3.4.2.jar`); from A4's [`harness/holder/`](../dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo/harness/holder/)
  `hrun.sh` (step file driver: `H` histogram, `D` dump + `hprof-paths.py`, `T` thread dump), `HolderClient.java` (framing),
  `hprof-paths.py` (targets `GetBlockLocationsResponseProto`, `GetBatchedListingResponseProto`, `Server$RpcCall`; the
  `LocatedBlockProto` unit set to 10,001; add for each attached `RpcCall`: `rpcResponse == null`, its connection's
  `responseQueue` size and `rpcCount`). New: **`KeepConn.java`** (the attacker, below) and **`StockKeep.java`** (arm ST).
- **Golden state (step G, once, diagnostic):** format; NameNode at `HADOOP_HEAPSIZE_MAX=4g` + DataNode 2 GiB; create
  `/user/attacker/{c,w}` (owner `attacker`), `/user/victim` (owner `victim`), `/tmp` 1777; builder as `HADOOP_USER_NAME=attacker`
  (stock `FileSystem`, P = 64 threads, `dfs.client.block.write.locateFollowingBlock.initial.delay.ms=20` as B9/S1): `c/legal` (S1's
  `BuildConcat … legal 10000 9999`: `getLen()` = 10,000, every concat SUCCESS, no "maximum number of blocks" error) and `w/wide`
  (one stream, block size 1,048,576 = `min-block-size`, 10,485,760,000 bytes, `close()`); `hdfs fsck` of both: HEALTHY, 10,000 blocks
  each; `BlocksTotal` 20,000. Then `-safemode enter`, `-saveNamespace`, `-safemode leave`, stop; keep `golden/name`, `golden/data`.
  **Each run** restores a fresh copy of `golden/name`, starts a fresh NameNode JVM with the arm's heap and the DataNode on
  `golden/data` (the workload writes no blocks), waits for safe mode OFF and checks `BlocksTotal` = 20,000, `MissingBlocks` = 0.
- **Attacker `KeepConn.java`** (plain `java.net.Socket`, no Hadoop `Client`; frames built with Hadoop's generated protobuf classes as
  `HolderClient`/`BatchFlood`: `hrpc` + `9,0,0`, context frame `effectiveUser="attacker"`, `protocol=ClientProtocol`; calls
  `getBlockLocations{src=<path>, offset=0, length=Long.MAX_VALUE}`). **Per connection (one worker):** open (default socket options,
  `TCP_NODELAY`), handshake, **send two identical `getBlockLocations` call frames back to back** (call ids 0, 1: a pipelined pair, as a
  stock multi-threaded client sharing one connection produces), then, in **`slow` mode** (all T arms, CA, CB, I1): read **exactly the
  first 4 bytes** of the first response with an **unbuffered** read (i.e. wait until the server has started writing; no user-space
  read-ahead), **pause 2,000 ms**, then read both responses in full into a fixed 1 MiB buffer (discarded), parsing each
  `RpcResponseHeaderProto` (status, call id) and checking the frame length; in **`fast` mode** (CR) read both at once through a 1 MiB
  `BufferedInputStream` (A4 h1/h4c2's reader). Then **keep** the socket open and silent (default) or **close** it (`--close-after`, CA).
  **Parallelism:** P workers (32 / 8 / 2 at 30.0 / 8 / 2 GiB), each looping open → pair → slow read → keep, until N_cap connections are
  answered, the stop file appears, or the driver signals the endpoint. **Why the pair:** two 2.94 MB responses (5.9 MB) exceed any
  socket-buffer absorption on this kernel (≤ 4 MB `tcp_wmem` max + the client's unread 128 KiB), so at least one of the two is a handler
  partial write on **every** connection, independent of autotuning; a single 2.94 MB response is only ≈ 15 % above the ≈ 2.5 MB U6
  measured (R0(c) measures the single-call case). **Why the 4-byte trigger:** A4's h4t-v1 showed that a fixed wait before reading
  turns into an immediate read when the build outlasts the wait (under GC pressure near the endpoint); reading the length prefix first
  pins the pause to the server's first write. **Pauses for histograms:** at 1,000 and 2,000 answered connections (30.0 GiB; 100 at
  2 GiB, 400 at 8 GiB) the workers stop opening for 45 s (the driver takes `H c<n>` 15 s in). **Endpoint:** when the driver sees the
  first OOM (`oom-first.txt` from `onoom.sh`, or an `OutOfMemoryError` in the `.out`/`.log`, or a response with
  `exceptionClassName` `java.lang.OutOfMemoryError`) it signals the attacker, which stops opening, keeps everything open for the
  **300 s hold**, then closes all sockets. **Logs** (JSON, one line per connection): open/first-byte/end epoch ms, local port, both
  lengths and statuses, mode; every 100 connections a summary (answered, open, errors). Parameters: `--host --port --user --path
  --mode slow|fast --pause-ms --conns N_cap --par P --close-after --pause-at n1,n2 --pause-s 45 --hold-s 300 --cmd-dir`.
- **Extension E (pre-registered, T-def only, applied only if needed):** if a T-def run has N_cap = 3,950 answered connections and no
  OOM 300 s later, the same run continues: a keep-alive thread sends `getFileInfo("/")` on every open attacker connection every 10 s
  (read at once; a ≈ 0.4 kB response never goes to the Responder, A4 h2/h3) so no connection is idle for 20 s, and the workers resume
  opening up to **6,000** connections. Every later T-def run and the I1 runs then use E from the start. Predicted: `NumOpenConnections`
  = opened (the idle scan closes none).
- **Victim probe** `NnProbe` (`HADOOP_USER_NAME=victim`; stock client): every 1 s `getFileStatus("/")`, `mkdirs`, `delete` under
  `/user/victim`; epoch ms, latency, outcome. Starts 30 s before the attacker, ends after the recovery window.
- **Sequence per run:** restore → NN (+ DN) → safe mode OFF, block check → sampler, `jstat`, probe → 30 s → `histo-base` (= B) → attacker
  → (pauses with histograms) → endpoint or cap → 300 s hold → attacker closes all → **120 s recovery window** → `histo-afterclose` →
  **kick**: one new connection, one slow pair (as the attacker's) whose handler partial write wakes the Responder's `select` → 30 s →
  `histo-afterkick` → post-run checks (`BlocksTotal`, handler threads alive) → stop everything, copy small logs.
- **R0 reachability and calibration (1 run, 4 GiB, IPC DEBUG log, diagnostic, before any counted arm):** (a) 1 connection, `fast`, one
  `getBlockLocations` of `c/legal` and one of `w/wide`: SUCCESS, frame lengths R_legal, R_wide, the first decodes to 10,000 located
  blocks + last block (`isLastBlockComplete`), every block one location; (b) 20 connections, `slow` pair on `c/legal`, kept open;
  15 s later `H b`: `LocatedBlockProto` = 20 × 10,001 (± 1 tree) above `histo-base`, P_t = Δlive / 20, and in the IPC DEBUG log ≥ 1
  "Wrote partial" per connection by an `IPC Server handler`; (c) 20 more connections, **single** call, `slow`, kept open → `H c`: how many
  of the 20 kept a tree (the single-call boundary; recorded, not used by any arm); `ss -tmi` on two attacker connections during the pause
  (server `notsent`, client `Recv-Q`); (d) `D d`: `jmap -dump:live` (≈ 0.4 GB) → `hprof-paths.py`: every attacker tree reachable **only**
  through `SelectionKey.attachment`, root path through `"IPC Server Responder"`, each attached `RpcCall` with `rpcResponse` = null and
  its connection's `responseQueue` empty (U6's holder absent), its `Connection` open; dump deleted (size, sha256 prefix); (e) 5 connections,
  `slow` pair on `w/wide`, kept open → `H e` (P_t for `wide`); (f) close all 45 attacker connections; 60 s later `H f` (predicted:
  unchanged ± 1 tree — no Responder `select` yet); kick; 30 s later `H g` (predicted: B + ≤ 2 trees). **Pre-registered rules:**
  if (b) keeps fewer than 19 of 20 trees, or the dump shows the trees held by anything but the attachment, **stop** (O5/O9; owner); if P_t
  or R differs from §2.4 by more than 25 %, re-derive §2.4's k table (dated amendment) before any T run; if `wide`'s P_t differs from
  `legal`'s by more than 10 %, record it (no change of arm data).

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, holder count** | full-GC class histograms (`jcmd GC.class_histogram`): `HdfsProtos$LocatedBlockProto`, `ClientNamenodeProtocolProtos$GetBlockLocationsResponseProto`, `Server$RpcCall`, `Server$Connection`, `SelectionKeyImpl`, total live; trees = (LBP − LBP_base) / 10,001 | base, the attacker's pauses, endpoint (`histo-endpoint`, right after the first OOM, timeout 600 s, as S1 A1), hold end, after close, after kick | yes |
| **U, holder identity** | R0 dump (`hprof-paths.py`: root paths, dominance by `SelectionKey.attachment`, `rpcResponse`/queue/`rpcCount` of each attached call); T-2G's OOM dump through `hprof-paths.py` if it completes in ≤ 20 min | R0; T-2G at OOM | yes |
| **U, heap** | `gc.log` (heap and old generation after each GC, STW pauses); `jstat -gc <pid> 1000` | each GC / 1 s | yes |
| **U, process** | `/proc/<pid>/status` VmRSS | 1 s | yes |
| **K, counters** | JMX `RpcActivityForPort8020`: `NumOpenConnections`, `SentBytes`, `ReceivedBytes`, `RpcProcessingTimeNumOps`, `CallQueueLength`, `NumDroppedConnections`; `NameNodeActivity`: `GetBlockLocations`; no metric of retained responses exists | 1 s | it is K |
| **Attacker** | per-connection JSON (times, lengths, statuses); answered/open counts; at the endpoint: k = connections with both responses read before the first-OOM epoch ms and still open, plus the in-flight count | per connection | — |
| **Endpoint** | `onoom.sh` first-OOM epoch ms (S1 A2); the `.out` and `.log`: first `OutOfMemoryError`, thread, stack; `hprof-oome.py` on the OOM dump (S1 A3: the throwing thread's frames); handler deaths, `Bug in read selector!`, `Exiting with status`, "Out of Memory in server select"; process alive or exit code; `dmesg` | at the endpoint / after | — |
| **Service** | probe success, latency p50/p99, first failure; GC STW share per 60 s window (`gcstw.py`, S1 N5 version) | 1 s / per window | — |
| **Kernel buffers** (R0 only) | `ss -tmi` on two attacker connections during the pause | 1 s during R0(c) | yes |
| **Release rule** | `histo-afterclose` vs `histo-afterkick` (and R0(f)/(g)) | per run | yes |

Clocks: all on one node; sampler and client write epoch ms.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).**

- **R0 (4 GiB):** R_legal = 2.94 MB ± 4 % (one "Large response size" WARN per response), R_wide within 2 % of R_legal; P_t = 7.6 MB
  ± 6 % (720–800 B per block) for both; (b) 20/20 trees retained, each connection with ≥ 1 handler "Wrote partial"; (c) single call:
  between 10 and 20 of 20 retained (recorded only); (d) every attacker tree dominated by its key's attachment, `rpcResponse` = null,
  queue 0, `rpcCount` 0; (f) after close, trees unchanged (± 1); (g) after the kick, B + ≤ 2 trees.
- **T-def (30.0 GiB), 3/3:** trees in `H c1000` and `H c2000` = 1,000 ± 32 and 2,000 ± 32 (one per answered connection; ≤ P in
  flight), live heap ≈ B + n × 7.6 MB (≈ 8.0 and 15.6 GB); `NumOpenConnections` = answered + in-flight + ≤ 3 (DataNode, probe);
  `SentBytes` ≈ 5.9 MB per answered connection, flat while no call is made; no server-side close of any attacker connection. Then GC
  thrash (≥ 90 % STW over ≥ 60 s) and the first `java.lang.OutOfMemoryError` (GC overhead limit exceeded or Java heap space) at
  **k ∈ [2,750, 3,700]** (centre ≈ 3,120), ≈ 4–15 min after the attacker starts; `histo-endpoint`: trees ≈ k + in-flight, D1 ≥ 80 %
  of the live heap; the first thread an IPC handler in `getBlockLocations`/`createLocatedBlocks`/`PBHelperClient.convert` (caught →
  the attacker sees `RemoteException(OutOfMemoryError)` responses) or a Jetty/daemon thread (S1 §3.11 item 3). NameNode process stays
  up (caught OOMs); the probe fails or hangs on most calls during the thrash and the hold (< 50 % success). After the attacker closes
  all connections the heap stays full through the 120 s window (no Responder `select`; or threads killed by the OOM, as in U6) and the
  probe does not recover; the kick, if answered, releases the closed connections' trees (heap after GC back to B ± 0.5 GB within 30 s).
- **Ladder:** T-2G k ∈ [175, 245] (≈ 2–5 min); T-8G k ∈ [725, 975]. The largest failing budget is the JVM default (V7).

| # | Observation | Reading |
|---|---|---|
| O1 | first OOM (any thread), k in range, `histo-endpoint` trees ≈ k (+ in-flight), D1 ≥ 80 % of live heap | **mechanism confirmed; Java heap OOM** → with V1–V7: `verified-OOM · deployment` → true positive (a caught OOM counts, owner 2026-12-06) |
| O2 | NameNode process exits (Reader `Bug in read selector!`, `RedundancyMonitor` → `ExitUtil`) | OOM with process loss (the stronger endpoint); record thread, first error, k |
| O3 | handlers die (uncaught Error on the error path), RPC dead, process up | OOM endpoint with service loss; record dead handlers |
| O4 | the Responder logs "Out of Memory in server select" and sleeps 60 s | OOM in that thread: every pending partial write stalls 60 s; record; not the claimed first error unless first |
| O5 | no retention: trees per answered kept-open connection < 0.9 (R0(b) or a T pause histogram), or the trees are held by something other than the attachment | mechanism refuted at defaults → stop; false positive if the load was reached |
| O6 | ≥ 90 % STW over ≥ 60 s up to N_cap (and E) without any OOM event | `verified-gap · service-loss` → retry |
| O7 | k outside the predicted range, holder confirmed | O1 with the arithmetic corrected (record P_t, B, f, in-flight) |
| O8 | the server closes or refuses attacker connections before k (idle scan, `NumDroppedConnections` > 0, listen-queue drops, `Too many open files`) | invalid load for that run: record; E or a rerun within the budget |
| O9 | the slow reader fails to produce handler partial writes (R0(b) < 19/20, or "Wrote partial" missing) | client design invalid → stop, owner (no T run) |

**Stopping budget.** Per run: the attacker to N_cap (T-def: 3,950, then E to 6,000 if pre-registered conditions hold; T-2G 600;
T-8G 2,000); after the cap, ≤ 15 min waiting for the endpoint; after the endpoint the 300 s hold, the close, the 120 s recovery window
and the kick; ≤ 40 min per run. Whole stage 2: **≤ 24 runs, ≤ 6.5 h of node time** (estimate ≈ 4.4 h, §2.8). No escalation beyond
the listed budgets (the JVM default is the largest). After every run: no Hadoop daemon, attacker, probe or sampler left (`ps -u`),
heap dumps analysed then deleted (size, sha256 prefix, findings kept).

### 2.8 Controls and intervention

All at the **JVM-default heap** (the main condition) unless named, same build (except I1), same golden state, same flags, same
`c/legal` file, same P = 32 and the same pipelined pair per connection; fresh NameNode per run; probe running. **k₁** = k of T-def-1
(from its attacker log at the first-OOM epoch ms), fixed and recorded after that run, before any control.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-def** test (V1) | 3 | defaults, no `HADOOP_HEAPSIZE_MAX` (30.0 GiB) | `slow` pair, kept open, P = 32, N_cap 3,950 (+ E) | O1 3/3, k ∈ [2,750, 3,700] |
| **CB** low multiplicity (V2) | 3 | defaults, 30.0 GiB | `slow` pair, kept open, **n_B = ⌊0.7 × k₁⌋** connections, then hold 300 s | no OOM; trees = n_B ± 32 at the hold end; live heap B + n_B × P_t ± 5 %, flat over the hold (< 1 % change); STW < 50 % in every 60 s window; probe ≥ 95 %; **after close: unchanged ± 1 tree; after the kick: B + ≤ 2 trees** (the release rule) |
| **CA** closed after the answer (V2, attribution) | 3 | defaults, 30.0 GiB | `slow` pair, P = 32, **each connection closed after its drain**, 3,950 connections (T-def's load and more) | no OOM; trees ≤ 32 + in-flight at every pause histogram and at the end (≤ B + 0.3 GB), not growing with the connection count; every response SUCCESS; probe ≥ 95 % |
| **I1** intervention (V4) | 3 | diagnostic build 1, 30.0 GiB | as T-def (kept open, N_cap 3,950, + E if T-def used it) | no OOM; trees ≤ in-flight at every histogram (≤ 2 × 32), live heap ≤ B + 0.3 GB at 3,950 open connections; **all 7,900 responses SUCCESS with R_legal bytes** (the fix stops no useful work); probe ≥ 95 % |
| **T-2G** ladder + V5 detail | 1 | defaults, 2 GiB | as T-def, P = 2, N_cap 600, pause at 100 | O1, k ∈ [175, 245]; OOM dump → `hprof-oome.py` (thread) and `hprof-paths.py` if ≤ 20 min (D1 dominated by attachments) |
| **T-8G** ladder | 1 | defaults, 8 GiB | as T-def, P = 8, N_cap 2,000, pause at 400 | O1, k ∈ [725, 975] |
| **CR** reads at once (supporting: the loopback race) | 1 | defaults, 30.0 GiB | **`fast`** pair, kept open, 3,950 connections | no OOM; retained trees ≤ 10 % of connections (recorded: the fraction of answers that went through the Responder with an immediate reader on loopback) |
| **ST** stock client (supporting: the loopback race with the shipped client) | 1 | defaults, 2 GiB | `StockKeep`: 300 UGIs (`UserGroupInformation.createRemoteUser("attacker")` each, so 300 connections), 8 at a time; per UGI two threads call `fs.getFileBlockLocations(c/legal, 0, 10000)` at once (a pipelined pair on its connection), then a `getFileStatus("/")` every 5 s keeps it open (stock `ipc.client.connection.maxidletime` = 10 s); hold 300 s | no OOM; retained trees ≤ 30 of 300 (recorded; if ≥ 200 the stock client triggers it on loopback too — then an OOM at ≈ 200 is possible and is recorded as O1-ST, not claimed) |
| **TB** batched amplifier at `nofile` 1,024 (supporting, §2.9 call 1) | 1 | defaults, 30.0 GiB, NameNode `ulimit -n 1024` | A4 h5's shape: per connection one `getBatchedListing{paths = c/legal × 100, needLocation}` (1,000,001 blocks, ≈ 297 MB), `slow` (4-byte trigger + 2 s pause), kept open, sequential, ≤ 60 connections | O1 at k ∈ [28, 34] (h5: 32) with ≤ 60 attacker sockets: the default-heap endpoint does not need more file descriptors than an OS-default NameNode has |

**Diagnostic build 1 (I1)** — a separate distribution copy whose `share/hadoop/common/hadoop-common-3.4.2.jar` carries a patched
`org/apache/hadoop/ipc/Server*.class` (S1's `mkdiag.sh` method: the one source file copied from the node's tree, sha256 checked =
`78672081…`, patched by `harness/i1/apply-i1.py`, `javac -source 8 -target 8` against the distribution's classpath, `jar uf`; the
diff saved as `harness/i1/i1-Server.java.diff`, jar sha256 recorded). The patch, in `Responder.processResponse` at `:1875-1876`:

```java
            //Clear out the response buffer so it can be collected
            call.rpcResponse = null;
            // DIAG-I1 (OOM-exp U31): drop the response object too once its last byte is written
            call.rv = null;
```

One line, restoring the release HADOOP-8986 intended; `rv` has no reader after `doResponse` (§2.1 step 3). It removes exactly the
claimed bytes and leaves the attachment itself in place (an `RpcCall` shell per connection), so a remaining retention would show
in I1's histograms. Not a proposed upstream fix (an alternative is `key.attach(null)` after `:1810`, not run). The unpatched build must
still give O1 (T-def).

**Not run (and why):** a one-connection control (all calls on one connection: A4 h2 already shows the replacement, and 3,950 slow
pairs on one connection would take ≈ 2.4 h); a two-host stock-client arm (needs a second free node; §2.9 call 3).

**V-mapping:** V1 = T-def 3/3 at the JVM default; V2 = CB 3/3 and CA 3/3 (CR, ST supporting); V3 = trees per open connection from
full-GC histograms (U) against `NumOpenConnections`/`SentBytes`/`GetBlockLocations` (K), R0's dump (dominance, `rpcResponse` = null,
empty queue), the release rule (after close vs after kick); V4 = I1 3/3 with every response delivered; V5 = first-OOM timer + thread
from the OOM dumps (`hprof-oome.py`) + `histo-endpoint` + GC log; V6 = every capacity setting default in T and C arms (`getconf.txt`);
V7 = the JVM-default heap on the 125 GiB node (shipped behaviour), 2/8 GiB supporting.

**Run list and node time (estimate):** G (≈ 10 min, incl. the 10 GiB `wide` write) + I1 build (≈ 5) + R0 (15) + T-def ×3 (≈ 20 each)
+ CB ×3 (≈ 15) + CA ×3 (≈ 9) + I1 ×3 (≈ 9) + T-2G (≈ 25 with the dump analyses) + T-8G (15) + CR (9) + ST (12) + TB (15) ≈ **4.4 h,
19 runs** including G (cap 6.5 h, 24 runs). Order: G → I1 build → R0 → T-def-1 (fix k₁) → T-def-2, -3 → CB ×3 → CA ×3 → I1 ×3 → T-2G →
T-8G → CR → ST → TB (the supporting arms last; drop from the end if the cap nears, recording which).

### 2.9 Owner calls and open points (not design changes)

1. **File-descriptor limit (an environment setting, D9).** Every arm except TB runs the NameNode with `nofile` 65,536 (as S1, U6 and
   A4; Hadoop's scripts set none; vendor deployment guides set ≥ 32,768 for HDFS daemons). With the OS default soft limit of 1,024
   (these nodes' login default) the `getBlockLocations` shape tops out at ≈ 1,000 trees ≈ 7.6 GB, i.e. below the default heap (an
   8 GiB-class boundary); TB shows whether the default heap is still reached at 1,024 with larger legal responses (batched listing,
   which also exercises B30's per-path budget). Recommended: accept 65,536 as the deployment value; TB as supporting.
2. **Data file.** T arms use `c/legal` (10,000 one-byte blocks via `concat` within the limit, A4's file); R0 shows whether `w/wide`
   (10,000 × 1 MiB blocks written without `concat`) gives the same responses (predicted within 2 %). The NameNode's response does
   not depend on how the file was made; the owner may still prefer `w/wide` for the T arms (no other change).
3. **Client.** The trigger is a raw-socket slow reader (a malicious user, in scope under the 2026-12-07 rule): it reads every byte,
   only 2 s later than the server writes. ST measures the stock client on loopback, where an immediate reader usually wins the race
   (A4 h1). On a real network the server's send buffer on a fresh connection is small (≈ 2 × cwnd × MSS ≈ 30–90 kB at MSS 1,448), so
   ordinary responses of a few MB are expected to go through the Responder with the stock client and no slow reading at all; not
   tested here (needs a second node) — proposed for stage 3-b confirm.
4. **Pipelined pair.** Each attacker connection sends two concurrent identical calls (what a multi-threaded stock client sharing one
   connection does) so that a handler partial write is certain on every connection; the attached call is then the first one sent to
   the Responder (§1.1 precision 2). R0(c) records the single-call rate.
5. **Direction U vs B.** Filed U (no control covers the memory; the multiplier's limit ships disabled); the cause is a release
   regression (HADOOP-8986 → HDFS-13665). If the owner reads the HADOOP-8986 release as the control being bypassed, the same design
   files as `B31` with no other change.
6. **Other IPC servers.** The same `Server` class serves the ResourceManager, NodeManager, DataNode IPC, JournalNode and JobHistory
   server; not run (shown by code only).
7. **B30 and S1.** U31 accounts for S1's §3.11 item 4 and B30's unclaimed D7; neither case changes (B30 is in stage 2 on `pc89`).

`sha256 of §1–§2 at freeze: c3a3dbe558b98dee0a396bcb19fbf6e56e2a0567af10dbb955db78b4f579449e` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-07 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2: a fresh OOM-agent session working as Jingsong, 2026-12-07 17:15 – 22:47 MST (write-up after), node `pc85`, lock `mkdir
/mydata/s4/NODE-LOCK` taken 17:16:13 (removed 22:46:52). Freeze hash checked before any run: `c3a3dbe5…` = the recorded
value. Every deviation and the owner answers are dated in [`amendments.md`](amendments.md) (A1–A6). Harness:
[`harness/`](harness/); small excerpts per run: [`logs/<run>/`](logs/) (run log, summary, histogram tops, attacker log
excerpt, sampler every 5 s, probe errors, full-GC tail, endpoint report, OOM-thread report, getconf, VM flags).

### 3.1 Environment (as §2.3; checked per run)

- `pc85.cloudlab.umass.edu`, 32 cores, 125 GiB, kernel `5.15.0-203-generic`, cgroup v2; NameNode in a transient scope with
  `memory.max` max and `memory.swap.max` 0; OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64` for every daemon,
  tool and client); Parallel GC; no `-Xmx` → `MaxHeapSize` 32,210,157,568 (T-def, CB, CA, I1, CR, TB), 2 GiB / 8 GiB / 4 GiB via
  `HADOOP_HEAPSIZE_MAX` (T-2G and ST / T-8G / R0). NameNode `Max open files` 65,536 in every counted arm (1,024 in TB; R0 1,048,576,
  amendment A2). Distribution: a fresh copy of `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` per run (common jar
  `b049c9e2…`, hdfs jar `87f1a7ae…`; I1: common jar `a8dc0fd4…`, diagnostic build 1). `getconf.txt` of every run: every value of §2.3's
  list at its shipped default (`ipc.server.max.connections` 0, `ipc.client.idlethreshold` 4000, `ipc.client.kill.max` 10,
  `ipc.client.connection.maxidletime` 10000, idle-scan 10000, `ipc.server.purge.interval` 15, `ipc.server.max.response.size` 1048576,
  read threads 1, listen queue 256, handler queue 100, `ipc.maximum.data.length` 134217728, handlers 10, `max-blocks-per-file` 10000,
  `min-block-size` 1048576, `dfs.ls.limit` 1000, `dfs.batched.ls.limit` 100, access-time precision 3600000, block tokens false, `simple`
  auth, permissions true; `dfs.replication` 1 = bring-up).
- Golden state (step G, 17:18:48–17:21:15; amendment A3): `c/legal` 10,000 one-byte blocks (1 + one concat of 9,999), `w/wide`
  10,000 × 1 MiB in one stream; `fsck` HEALTHY; `BlocksTotal` 20,000, `MissingBlocks` 0 at the start of every run.
- Diagnostic build 1 (17:18:49): the one-line patch of §2.8 (`harness/i1/i1-Server.java.diff`), 18 `Server*.class` replaced.

### 3.2 R0 — reachability and calibration (4 GiB, IPC DEBUG log; diagnostic; 17:23–17:29)

| Step | Reading | Prediction (§2.7) |
|---|---|---|
| (a) | `fast`, one call each: `c/legal` SUCCESS, **R_legal = 2,960,215 B**, decoded 10,000 located blocks + last block (`isLastBlockComplete` true, not under construction), 1 location each, file length 10,000; `w/wide` SUCCESS, **R_wide = 3,014,709 B** (+1.8 %), 10,000 blocks, 1 location each, 10,485,760,000 B; both written whole by the handler ("Wrote 2960215 bytes", "Wrote 3014709 bytes"); in (b) a typical handler partial write was "Wrote partial 2564096 bytes"; histogram after: 0 trees | R 2.94 MB ± 4 %; wide within 2 % — **hold** |
| (b) | 20 connections, `slow` pair on `c/legal`, kept: all 40 responses SUCCESS (first byte p50 90 ms, open→end p50 2.10 s); `H b` 15 s later: `LocatedBlockProto` 200,021 = **20 × 10,001 + 20 → 20/20 trees**; live 215.6 MiB vs 70.1 MiB → **P_t = 7.28 MiB = 7.63 MB = 763 B per block**; IPC DEBUG: one handler "Wrote partial" per connection | 20/20, P_t 7.6 MB ± 6 % — **hold** |
| (c) | 20 more connections, **single** call, `slow`, kept: **20 of 20 kept a tree** (`H c` 400,041 = 40 trees); `ss -tmi` during the pause: server-side `Send-Q`/`notsent` 2,462,336–2,507,392 B per stalled connection, client `bytes_sent` side 122,240 B unread — a 2.96 MB response is ≈ 0.4 MB more than the loopback socket buffers absorb (recorded; no arm uses it) | 10–20 of 20 |
| (d) | `jmap -dump:live` 563,361,797 B (sha256 `688fc703…`, analysed in 106 s, deleted): 7,481,189 objects; `LocatedBlockProto` 400,041 = 40.00 trees; **all 40 `GetBlockLocationsResponseProto` trees (10,001 `LocatedBlockProto`, 180,044 objects, ≈ 8.8 MB dump bytes each) reachable only through `SelectionKey.attachment`** (none reachable without it); root path of every one: `"IPC Server Responder"` (Java-frame root) → `EPollSelectorImpl.fdToKey` → `HashMap$Node.value` → `SelectionKeyImpl` → `SelectionKey.attachment` → `Server$RpcCall` → `.rv` → `RpcWritable$ProtobufWrapper.message` → the response (each hop one referrer besides the call's own `ResponseParams.this$1`); of 82 `RpcCall`s, **40 attached to a key, all 40 with `rv` set, `rpcResponse` null, `responseQueue` size 0, `rpcCount` 0, channel open**; the other 42 are `Connection.authFailedCall` placeholders (`rv` null) | dominance by the attachment; `rpcResponse` null, queue 0, `rpcCount` 0 — **hold** (O5/O9 not met) |
| (e) | 5 connections, `slow` pair on `w/wide`, kept → 45 trees; P_t (wide) = 7.30 MiB (+0.3 % of legal) | within 10 % — **hold** |
| (f) | all 45 attacker sockets closed (17:27:51); 60 s later `H f`: still 45 trees, 397.7 MiB (keys of the closed connections: `SelectionKeyImpl` 93 → 48 instances, trees unchanged) | unchanged ± 1 — **hold** |
| (g) | kick (one new connection, slow pair, answered SUCCESS in 2.3 s) → 30 s later `H afterkick`: **1 tree** (the kick's own), 77.0 MiB (B + 7 MiB) | B + ≤ 2 trees — **hold** |

IPC DEBUG over R0: 46 "Wrote partial", all by `IPC Server handler` threads (20 + 20 + 5 attacker connections + the kick), 81
"Wrote N bytes". Probe 315/315 OK. Every pre-registered rule passed; §2.4 stands (amendment A4).

### 3.3 T-def — test at the JVM-default heap (30.0 GiB), 3 runs

Each: fresh NameNode (`MaxHeapSize` 32,210,157,568, no `-Xmx`, `nofile` 65,536), B (`histo-base`) = **450.2–450.3 MiB**; attacker
`slow` pair on `c/legal`, P = 32, N_cap 3,950, pauses at 1,000 and 2,000; OOM heap dump on. E was never reached (every run
took its first OOM below the cap).

| Run | `H c1000` trees / live | `H c2000` trees / live | last answer (s after start) | **first OOM** (s after start) | **k** (connections, both responses SUCCESS and read, open) | in flight | `histo-endpoint` trees / live | first OOM thread (dump, `hprof-oome.py`) | OOM dump |
|---|---|---|---|---|---|---|---|---|---|
| T-def-1 (17:31) | 1,000 / 7,730.4 MiB | 1,999 / 15,013.2 | 810 | **890** (17:46:13) | **3,209** | 32 | 3,209 / 23,883.3 MiB (0.78 H) | `IPC Server handler` in `getBlockLocations` → `PBHelperClient.convert` → `convertLocatedBlock` → `LocatedBlockProto$Builder.build` (`GC overhead limit exceeded`; logged by handler 5, caught by `RpcCall.run`) | 34,586,787,464 B in 221 s, `6588722d…`, deleted |
| T-def-2 (18:05) | 1,000 / 7,730.5 | 2,000 / 15,020.6 | 812 | **867** (18:19:44) | **3,212** | 32 | 3,211 / 23,889.4 (0.78 H) | `IPC Server handler` in `Server.setupResponseForProtobuf` (`Server.java:3593`, serializing a `getBlockLocations` response; "Error serializing call response" ×2 logged first, then handler 6) | 34,585,849,017 B in 254 s, `e83b5452…`, deleted |
| T-def-3 (18:39) | 1,000 / 7,730.6 | 2,000 / 15,020.6 | 818 | **879** (18:53:50) | **3,209** | 32 | 3,207 / 23,880.4 (0.78 H) | `IPC Server handler` in `getBlockLocations` → `PBHelperClient.convert(DatanodeInfo)` → `DatanodeInfoProto$Builder.buildPartial` (handlers 1, 5 first in the log) | 34,591,829,587 B in 233 s, `b8df5745…`, deleted |

- **Per-tree footprint** (pause histograms): (7,730.5 − 450.3) / 1,000 = **7.28 MiB** and (15,020.6 − 450.3) / 2,000 = 7.29 MiB
  per kept-open connection — exactly R0's P_t; `Server$RpcCall` = 2 × connections + 2 (one attached call + one `authFailedCall` per
  connection), `SelectionKeyImpl` = 2 × connections + 3 (the read key and the write key of each connection). At the endpoint
  live = B + 3,209 × 7.29 MiB + the 32 in-flight builds ≈ **0.78 H**; D1 = 3,209 × 7.28 / 23,883 = **98 % of the live heap**.
- **Counters (K):** `NumOpenConnections` tracked the answered connections + in-flight + 2 (DataNode, probe) to the last sample
  (3,221 / 3,229 / 3,237); `NumDroppedConnections` 0; `SentBytes` 1.887–1.897 × 10¹⁰ B at the first OOM = 5.88 MB per answered
  connection (two responses); `GetBlockLocations` 6,401–6,425; no server-side close of any attacker connection (attacker errors
  only for the 32 in-flight connections it closed itself at the end).
- **The endpoint:** k ∈ [3,209, 3,212] against the predicted [2,750, 3,700] (centre 3,120; O1, not O7); first OOM 867–890 s after
  the attacker started, 60–80 s after the last answer (32 pairs in flight, none answered): GC thrash **100 % STW in the 60 s before
  the first OOM** (`gcstw2.py`); 101–120 full GCs per run. `OutOfMemoryError: GC overhead limit exceeded` in 1 / 5 / 5 logged
  handler calls (all caught; error responses never reached the stalled attacker); no `Bug in read selector!`, no "Out of Memory in
  server select", no `ExitUtil`, no thread death: **the NameNode process stayed up** with 10 live handlers, the Responder, Reader and
  Listener (O1, not O2/O3), heap pinned at 23.1–23.9 GiB to the run end.
- **Service:** probe 100 % before the attacker; its first hung call started 17:40:19 / 18:14:58 / 18:49:59 (4.8–5.9 min before the
  first OOM, at 3,130–3,164 answered connections) and from then on every probe call timed out after 120–305 s: 0 / 2 / 2 of 8 calls OK between the first
  OOM and the run end (≈ 25 min). `MissingBlocks` = 20,000 at the end of T-def-2 and -3: the DataNode's heartbeats were not processed
  for > 10.5 min, it was declared dead (`removeDeadDatanode: lost heartbeat`), and every block of the file system read as missing
  (T-def-1's end check got no JMX answer).
- **Release rule after the endpoint:** the attacker closed all sockets after the 300 s hold; 120 s later `histo-afterclose` still
  3,207 / 3,211 / 3,207 trees, the probe 0 calls OK in the window; the kick got no answer in 300 s (its socket closed by the
  harness); `histo-afterkick` 3,207 / 3,106 / 3,207 trees. As predicted, the closed connections' trees stay while the Responder does not
  select; under the thrash nothing reached the Responder (the prediction's "if answered" branch did not occur).

### 3.4 CB — low multiplicity, n_B = ⌊0.7 × k₁⌋ = ⌊0.7 × 3,209⌋ = **2,246** kept-open connections, 3 runs (30.0 GiB)

k₁ = 3,209 fixed from T-def-1's attacker log before any control (amendment A5). Same build, flags, file, P = 32, pauses at 1,000 and
2,000; then the 300 s hold.

| Run | trees at `H c1000` / `H c2000` / `H cap` (15 s after the cap) / `H capend` (hold end) | live MiB at cap → hold end | OOM | STW worst 60 s without / with the histogram pauses | probe | after close (120 s) | **after the kick** |
|---|---|---|---|---|---|---|---|
| CB-1 (19:12) | 1,000 / 2,000 / 2,246 / 2,246 | 16,814.0 → 16,814.6 (+0.004 %) | none | 35 % / 94 % | 675/675 | 2,246 trees, 16,814.6 MiB | **1 tree, 449.6 MiB** (= B) |
| CB-2 (19:27) | 1,000 / 2,000 / 2,246 / 2,246 | 16,813.8 → 16,814.4 | none | 32 % / 92 % | 677/677 | 2,246, 16,814.5 | **1, 449.6** |
| CB-3 (19:42) | 997 / 1,997 / 2,243 / 2,243 | 16,792.2 → 16,792.8 | none | 30 % / 85 % | 679/679 | 2,243, 16,792.5 | **1, 449.6** |

All 4,492 responses per run SUCCESS (2,960,215 B), all connections answered in ≈ 260 s, `NumOpenConnections` 2,248, `SentBytes`
1.330 × 10¹⁰, `NumDroppedConnections` 0. Live heap = B + n × 7.28–7.29 MiB = **0.55 H**, flat over the hold. CB-3 kept 3
fewer trees: 3 of its 2,246 connections had both responses written whole by the handler (the loopback race of R0(c)). Prediction
(§2.8): no OOM, trees n_B ± 32, flat, STW < 50 % (read without the 45–60 s pauses of the harness's own histograms, amendment A3),
probe ≥ 95 %, unchanged after close, B + ≤ 2 trees after the kick — **all hold 3/3**. The release rule is shown in every CB run:
closing 2,246 connections releases nothing for 120 s (only the read keys go, `SelectionKeyImpl` 4,495 → 2,249); one new partial
write (the kick) wakes the Responder's select and 2,245 trees go at once.

### 3.5 CA — each connection closed after its answer, 3,950 connections, 3 runs (30.0 GiB)

| Run | trees at `H c1000` / `H c2000` / `H cap` / `H capend` | live MiB | responses | OOM | STW worst 60 s | probe | after close / after kick |
|---|---|---|---|---|---|---|---|
| CA-1 (19:57) | 1 / 1 / 1 / 1 | 448.1–448.3 | 7,900 SUCCESS | none | 2 % | 800/800 | 1 / 1 |
| CA-2 (20:12) | 1 / 1 / 1 / 1 | 448.1–448.4 | 7,900 SUCCESS | none | 2 % | 801/801 | 1 / 1 |
| CA-3 (20:27) | 1 / 1 / 1 / 1 | 448.1–448.7 | 7,900 SUCCESS | none | 2 % | 800/800 | 1 / 1 |

The attacker's load is T-def's and more (3,950 connections, every pair answered in p50 2.05 s, 344 s in all); at most one tree is
live at any histogram (the last closed connection's, released at the next connection's partial write). `NumOpenConnections` ≤ 34.
Prediction: no OOM, ≤ 32 + in-flight trees, not growing, every response SUCCESS, probe ≥ 95 % — **holds 3/3**.

### 3.6 I1 — intervention (diagnostic build 1: `call.rv = null` after the last byte), 3 runs (30.0 GiB)

Same load as T-def (slow pair on `c/legal`, kept open, P = 32, N_cap 3,950, pauses at 1,000 and 2,000) and then 300 s after the
cap (T-def's wait before E); `hadoop-common-3.4.2.jar` `a8dc0fd4…` (`jars.sha` of each run).

| Run | trees at `H c1000` / `H c2000` / `H cap` / `H capend` | live MiB (B 450.6) | `Server$RpcCall` at the cap | `NumOpenConnections` | responses | OOM | STW worst 60 s | probe |
|---|---|---|---|---|---|---|---|---|
| I1-1 (20:42) | 0 / 0 / 0 / 0 | 443.6 / 446.3 / 451.8 / 452.4 | 7,902 | 3,952 | **7,900 SUCCESS, 2,960,215 B each** | none | 2 % | 801/801 |
| I1-2 (20:57) | 0 / 0 / 0 / 0 | 443.7 / 446.3 / 451.7 / 452.3 | 7,902 | 3,952 | 7,900 SUCCESS | none | 2 % | 802/802 |
| I1-3 (21:12) | 0 / 0 / 0 / 0 | 443.7 / 446.3 / 451.8 / 452.4 | 7,902 | 3,952 | 7,900 SUCCESS | none | 2 % | 801/801 |

With 3,950 connections answered and kept open (23 % more than T-def's k), the live heap stayed at B + ≤ 2 MiB: no response tree is
left; the attached `RpcCall` shells are still there (`Server$RpcCall` 2 × 3,950 + 2, `SelectionKeyImpl` 2 × 3,950 + 3), which costs
≈ 1.5 kB per connection. Every response was delivered whole and identical to T-def's (the fix stops no useful work); the attacker's
pace was T-def's (open→end p50 2.05 s, all 3,950 in 344–345 s). Prediction (§2.8): no OOM, trees ≤ in-flight, live ≤ B + 0.3 GB at
3,950 open connections, all 7,900 responses SUCCESS, probe ≥ 95 % — **holds 3/3**. The unpatched build reached O1 at 3,209–3,212 (T-def).

### 3.7 T-2G — ladder at 2 GiB (`HADOOP_HEAPSIZE_MAX=2g`), 1 run, with the dump analysis (V5 detail)

21:27–21:48. B = 43.6 MiB; P = 2, N_cap 600, pause at 100: `H c100` 100 trees, 772.3 MiB ((772.3 − 43.6) / 100 = 7.29 MiB per
tree). **First OOM 289 s after the start (21:33:25) at k = 209** (predicted [175, 245]), 2 in flight; `histo-endpoint` 210 trees,
1,580.6 MiB = **0.77 H**, D1 = 209 × 7.28 MiB = 96 % of the live heap. First thread (dump): an `IPC Server handler` in
`getBlockLocations` → `PBHelperClient.convertLocatedBlock` → `LocatedBlockProto$Builder.addAllStorageIDs` (`GC overhead limit
exceeded`; handlers 8 and 2 logged it, caught; a Jetty connector thread also logged one). The two in-flight connections were
answered after the OOM (one with `RemoteException(java.lang.OutOfMemoryError)`); the NameNode stayed up and, unlike at 30 GiB, kept
serving the probe (698/698 OK over the run: the 2 GiB heap's full GCs are short) while every new `getBlockLocations` of the file
failed: the kick's pair got one SUCCESS and one `OutOfMemoryError` response, so no tree was released (`afterclose` = `afterkick`
= 210 trees, 1,573.5 MiB). Worst 60 s STW before the OOM 46 % (84 % in the 60 s after it, without the histogram pauses).

**OOM dump through `hprof-paths.py`** (2,313,208,781 B written in 15 s, analysed in 391 s ≤ 20 min, `73842905…`, deleted):
38,547,091 objects; `LocatedBlockProto` 2,108,487 = 210.83 × 10,001 (209 kept trees + the builds of the failing calls); **all
209 attached `RpcCall`s have `rv` set, `rpcResponse` null, an empty `responseQueue`, `rpcCount` 0 and an open channel** (of 427
`RpcCall`s; the rest are `authFailedCall` placeholders and the in-flight calls); every response tree shown (5 of 5, `--max 5`) is
reachable only through `SelectionKey.attachment`, root path identical to R0(d) (`"IPC Server Responder"` → `fdToKey` →
`SelectionKeyImpl.attachment` → `RpcCall.rv` → the response). Report: [`logs/t2g/paths-oom.txt`](logs/t2g/paths-oom.txt).

### 3.8 T-8G — ladder at 8 GiB, 1 run

21:48–22:03. B = 132.6 MiB; P = 8, N_cap 2,000, pause at 400: `H c400` 400 trees, 3,038.6 MiB (7.27 MiB per tree). **First OOM
332 s after the start (21:55:07) at k = 847** (predicted [725, 975]), 8 in flight (answered after the OOM, 2 of them with an
`OutOfMemoryError` response); `histo-endpoint` 849.6 trees, 6,360.9 MiB = **0.78 H**; worst 60 s STW before the OOM 90 %. First
thread (dump, 9,229,977,844 B in 60 s, `36630a17…`, deleted): an `IPC Server handler` in `getBlockLocations` →
`PBHelperClient.convert(DatanodeInfo)` (the `DatanodeInfo` → proto cache, `LocalCache.recordRead`); handlers 4 and 9 logged it,
caught. NameNode up; probe 492/493 OK. **Release after the endpoint:** the attacker closed its 855 sockets; 120 s later 848 trees
(6,297.1 MiB); the kick was answered (2 × SUCCESS) and 30 s later **1 tree, 130.1 MiB = B**: one new partial write released every
closed connection's tree at once — the release rule of §2.1 step 6 after an OOM.

### 3.9 CR — the same pairs read at once (`fast`), 3,950 kept-open connections, 1 run (30.0 GiB; supporting)

22:03–22:12. 3,950 connections, 7,900 responses SUCCESS in 135 s (open→end p50 349 ms), all kept open (`NumOpenConnections`
3,952): **0 trees at every histogram** (`H c1000`, `c2000`, `cap`, `capend`: `LocatedBlockProto` 1, live 442.6–448.2 MiB =
B), `Server$RpcCall` = connections + 2 (only the `authFailedCall` placeholders: no call was ever attached to the write selector).
No OOM, probe 411/411. With an immediate reader on loopback **0 of 7,900 responses** went through the Responder (prediction ≤ 10 %):
the retention needs a client that drains later than the handler writes (R0(b), (c)), which is what the 4-byte-then-2 s reader does.

### 3.10 ST — the stock client on loopback, 300 UGIs, 1 run (2 GiB; supporting)

22:12–22:21. `StockKeep` (stock `FileSystem`, unchanged client defaults, `HADOOP_USER_NAME=attacker`): 300
`createRemoteUser("attacker")` UGIs, 8 at a time, each with its own `FileSystem.newInstance` and **two threads calling
`getFileBlockLocations(c/legal, 0, 10000)` at once** (10,000 locations each, all 600 calls OK in 12 s), then `getFileStatus("/")`
every 5 s on every connection (18,378 keep-alive calls, 0 errors). `NumOpenConnections` 302. `H cap` and `H capend` (300 s later):
**75 trees of 300 connections** (750,076 `LocatedBlockProto`; 590.4 → 590.5 MiB, B = 43.6 MiB), unchanged by the keep-alive calls;
no OOM, probe 469/469. After the client closed: 75 trees for 120 s; after the kick: 0 + the kick's 1 (50.6 MiB).

Prediction (§2.8): ≤ 30 of 300 retained, O1-ST possible only from ≥ 200 — the reading is **75 / 300 (25 %)**, above the predicted
loopback rate but far below the O1-ST level: the stock client, which reads in its own receiver thread, loses the race to the handler
on a quarter of its connections when 16 large calls are in flight on one host, and the retention then holds for the connection's
life while the client is busy with small calls. Not claimed (supporting; the verdict rests on the raw-socket client, a malicious user
in scope); it strengthens §2.9 call 3 (the stock client on a real network) for stage 3-b.

### 3.11 TB — batched amplifier with the NameNode at `nofile` 1,024, 1 run (30.0 GiB; supporting, §2.9 call 1)

22:21–22:46. NameNode `Max open files 1024 1024` (`prlimit`, amendment A2), JVM-default heap, B = 449.6 MiB. Per connection one
`getBatchedListing{paths = c/legal × 100, needLocation}` (296,025,940 B, 1,000,100 `LocatedBlockProto` per response), `slow`
(4-byte trigger + 2 s), kept open, one at a time. 31 calls answered (first byte p50 3.1 s, last 285 s after the start); the 32nd
build thrashed and **the first OOM came 678 s after the start (22:34:32) at k = 31** (predicted [28, 34]; S1 A4 h5: 32nd call).
`histo-endpoint` 31.41 batched trees (31,413,000 `LocatedBlockProto`), 23,890.8 MiB = **0.78 H**; 100 % STW in the 60 s before the
OOM. First thread (dump, 34,620,602,789 B in 221 s, `a2dcfbc2…`, deleted): a **Jetty thread serving `/jmx`** (the harness's
sampler request; `MBeanInfoBuilder.newAttrInfo`); the same second handler 0 logged `OutOfMemoryError` in the 32nd `getBatchedListing`
and handler 8 in a probe `delete` (all caught). At most 34 open connections, no "Too many open files". NameNode up; probe 215/222.
After the attacker closed: 31.0 trees (23,034.8 MiB); the kick was answered and 30 s later 1 tree, 448.4 MiB = B. **The default-heap
endpoint does not need more file descriptors than an OS-default NameNode has** (O1 at k = 31 with ≤ 34 sockets) — for the batched
amplifier; with single legal `getBlockLocations` answers 1,024 descriptors cap the retention at ≈ 1,000 × 7.28 MiB ≈ 7.1 GiB
(§2.9 call 1; not run).

### 3.12 Deviations, node time and cleanup

- **Runs:** G + R0 + 18 counted/supporting runs = 20 node runs (≤ 24), every frozen arm run, none dropped: T-def ×3, CB ×3, CA ×3,
  I1 ×3, T-2G, T-8G, CR, ST, TB. Node time 17:16–22:47 MST = 5.5 h (cap 6.5 h). The parent session paused this session (usage
  limit) between ≈ 22:23 and 22:35 MST; the batch driver kept running under its own stop rules and nothing was restarted.
- **Deviations** (all in [`amendments.md`](amendments.md)): A2 the NameNode's `nofile` set with `prlimit` (the shell `ulimit` of
  S1/U6/A4 did not reach the scope; R0 ran at 1,048,576); A3 harness details (pause on tickets, the kick's wait 300 → 120 s from ca-3
  on, STW read without the histogram pauses); A5 k₁, n_B, no E, first-OOM time with a dump on; A6 readings against predictions
  (ST above its predicted loopback rate; the first OOM thread in TB is a Jetty `/jmx` thread).
- **Heap dumps** (all analysed, then deleted; size and sha256 prefix in [`logs/deleted-dumps.txt`](logs/deleted-dumps.txt)):
  R0 `d` 563,361,797 B `688fc703…`; T-def-1 34,586,787,464 `6588722d…`; T-def-2 34,585,849,017 `e83b5452…`; T-def-3
  34,591,829,587 `b8df5745…`; T-2G 2,313,208,781 `73842905…`; T-8G 9,229,977,844 `36630a17…`; TB 34,620,602,789 `a2dcfbc2…`.
- **Left on `pc85`** (checked 22:47 MST): no process of this session (no Hadoop daemon, `KeepConn`, `StockKeep`, `NnProbe`,
  sampler, `batch.sh`); no `.hprof` under `/mydata`; lock `/mydata/s4/NODE-LOCK` removed 22:46:52 (`/mydata/s4/` empty).
  `/mydata/jingsong-oom/U31/` = 115 MB: `runs/` (20 run folders, logs only: name directories, distribution copies and tmp deleted by
  `run.sh`), `golden/` (name directory 7.1 MB + build logs; the 10 GB block data deleted), `harness/`, `build-i1/` (patched source),
  `excerpts/` (= this folder's `logs/`), `batch.log`, `deleted-dumps.txt`. `dist-base`, `dist-i1` (1.1 GB each) and `golden/data`
  (10 GB) deleted; they are recreated from `/mydata/jingsong-s4/hadoop-base` (untouched) with `harness/golden.sh` and `harness/mkdiag.sh`.
  `/mydata/jingsong-oom/S1*/` untouched.


## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md); a caught OOM counts, owner ruling of
  2026-12-06; the claimed endpoint is reached at the shipped JVM-default heap).
- **Protocol status (detail):** `verified-OOM · deployment`. **V1:** T-def 3/3 at the JVM-default 30.0 GiB heap, first
  `OutOfMemoryError: GC overhead limit exceeded` at k = 3,209 / 3,212 / 3,209 answered-and-kept connections (predicted [2,750,
  3,700]; O1), 867–890 s after the attacker started; ladder T-8G k = 847 (predicted [725, 975]) and T-2G k = 209 ([175, 245]); no heap
  boundary up to the largest budget. **V2:** CB 3/3 (2,246 = 0.7 k₁ kept-open connections: 0.55 H, flat over 300 s, no OOM, probe
  100 %) and CA 3/3 (3,950 connections each closed after its answer: ≤ 1 tree, live = B, no OOM); supporting CR (immediate reader:
  0 trees at 3,950 open connections) and ST (stock client on loopback: 75 of 300 connections retained, no OOM at 2 GiB; above its predicted rate, A6). **V3:** full-GC histograms (U): `LocatedBlockProto` = 10,001 × answered-and-kept
  connections at every pause (1,000 / 2,000 ± 3), 7.28–7.29 MiB per connection, 96–98 % of the live heap at the endpoint — against
  `NumOpenConnections` (one socket = one tree, the only counter that moves with U), `SentBytes` (5.88 MB per connection, already
  sent) and `GetBlockLocations` (2 per connection); dumps (R0(d), T-2G's OOM dump): every tree reachable only through
  `SelectionKey.attachment` of the Responder's write selector, each attached `RpcCall` with `rv` set, `rpcResponse` null, an empty
  queue, `rpcCount` 0 and an open channel; release rule (CB ×3, T-8G): closing frees nothing until one new partial write wakes the
  Responder's `select`. **V4:** I1 (`call.rv = null` after the last byte, diagnostic build 1) 3/3: 3,950 answered-and-kept
  connections, 0 trees, live = B + ≤ 2 MiB, all 7,900 responses delivered whole, probe 100 %; the unpatched build reaches O1 (T-def).
  **V5:** first error with thread and stack from each OOM dump (`hprof-oome.py`): an `IPC Server handler` building the next
  `getBlockLocations` response (`PBHelperClient.convert…`, `LocatedBlockProto$Builder`, or `Server.setupResponseForProtobuf`
  `:3593`), caught by `RpcCall.run`; `histo-endpoint` with the trees; GC logs: 100 % STW in the 60 s before the first OOM at 30 GiB.
  **V6:** every capacity constraint at its shipped default (`getconf.txt`; `ipc.server.max.connections` 0, idle threshold 4,000,
  `max-blocks-per-file` 10,000 holds). **V7:** the JVM-default heap (no `HADOOP_HEAPSIZE_MAX`, 30.0 GiB on the 125 GiB node) is
  the main condition; 8 and 2 GiB also fail.
- **Reason:** under the default `simple` authentication, any user name opens ordinary connections to the NameNode and on each
  asks twice for the block locations of a legal 10,000-block file (2.96 MB per answer, every file within `max-blocks-per-file`);
  it reads every byte, only 2 s after the server starts writing, then keeps the connection open and silent. Because the answer is
  larger than the loopback socket buffers take, the IPC handler cannot write it in one pass and registers the connection with the
  Responder's write selector with the `RpcCall` as the key's attachment; the Responder finishes the write and frees only the
  serialized buffer (`rpcResponse = null`, the HADOOP-8986 fix), while the key keeps the call and the call keeps the whole response
  object (`rv`, set for every call since HDFS-13665, never cleared): **7.28 MiB of heap per kept-open connection, after the client
  has read every byte**. No limit applies — connections are unlimited by default and idle ones are not closed below 4,000 — so
  ≈ 3,210 connections (32 in flight at a time) fill the shipped 30.0 GiB default heap (0.78 H, 98 % of it these trees) and every
  `getBlockLocations` handler then fails with `OutOfMemoryError` after ≈ 1 min of 100 % GC; at that heap the NameNode, though its
  process and threads stayed up, served no other user for the rest of the run (probe calls timed out from ≈ 5 min before the OOM)
  and in two runs declared its DataNode dead (all 20,000 blocks missing). Fewer connections (CB), closing each connection (CA) or
  reading at once (CR) leave nothing; dropping `rv` after the write (I1) removes the retention with all responses delivered.
  Interpretation: a release defect (regression of HADOOP-8986 through HDFS-13665, stage-1 prior art; stage 3-a decides), in an
  unprotected multiplier (open connections). Clue pattern **CP-14** (retention past the end of life) covers it: no new pattern.
- **For retry:** not applicable.
- **Owner calls / notes:**
  1. **`nofile` in earlier cases (A2).** The shell `ulimit -n 65536` used by S1 `run.sh`, U6 and A4 `hrun.sh` does not reach a
     NameNode started through `sudo systemd-run --scope`: S1's 25 recorded `vmflags.txt` show 1,048,576. U31 applied the owner's
     65,536 with `prlimit` (TB 1,024). The earlier cases' "65,536" should read 1,048,576 (their results do not depend on it: ≤ a few
     hundred connections); nothing in their folders was changed.
  2. **Service loss depends on the heap.** At the 30 GiB default the NameNode stayed up but served no other user from ≈ 5 min before
     the OOM to the run end (≈ 25 min; probe calls time out) and lost its DataNode (all blocks missing) in 2 of 3 runs; at 2 and 8 GiB
     only the large `getBlockLocations` calls failed and the probe kept ≥ 99 % (short full GCs). The Result line says so.
  3. **Stock client (stage 3-b).** On loopback the stock client left a tree on 75 of 300 connections (ST, 25 %) with 16 large calls
     in flight; on a real network (small send buffers on a fresh connection) most few-MB answers should go through the Responder
     with no slow reading at all (§2.9 call 3, owner answer A1 item 3: stage 3-b). The verdict rests on the raw-socket slow reader
     (malicious users in scope, 2026-12-07).
  4. **Single call vs pair.** R0(c) kept a tree on 20 of 20 connections with **one** 2.96 MB call each (server `notsent` ≈ 2.5 MB):
     the pipelined pair is not needed on this kernel for responses ≥ ≈ 2.6 MB; the arms kept the designed pair (A1 item 4).
  5. **File descriptors (§2.9 call 1, TB).** With the batched amplifier (S1 A4 h5's shape, legal data) the default heap fails at k = 31
     with ≤ 34 sockets under the OS-default 1,024; the single-`getBlockLocations` shape needs ≈ 3,210 sockets (a NameNode limit ≥ 4,096).
  6. **Release defect, stage 3-a.** I1 restores the release HADOOP-8986 intended (`rv` after the last byte); `key.attach(null)` after
     `interestOps(0)` (`:1810`) would also release the `RpcCall` shells (≈ 1.5 kB per connection, I1). Stage 3-a decides `regression`
     vs `known-fixed (incomplete)` (§1.4). Other IPC servers share the code (code-only note, A1 item 6); not run.
  7. **Instrument effects.** A full-GC histogram at 16–24 GiB live stops the NameNode 45–60 s (CB's STW read without it, A3); the
     sampler's JMX request was the first thread to take the OOM in TB (A6).
