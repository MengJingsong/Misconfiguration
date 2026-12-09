# B4 — ServerCall.param: a request frame of repeated empty `QualifierValue` sub-messages is parsed on the RPC event loop into ≈ 30× its wire bytes of heap before any byte check counts it (2 wire bytes → one 56-byte object + a list slot)  <!-- file: hbase/cases/ServerCall.param--repeated-empty-submessages-parse-30x-wire-bytes/ServerCall.param--repeated-empty-submessages-parse-30x-wire-bytes.md -->

| Field | Value |
|---|---|
| Case ID | `B4` = `hbase:B4` (B = bypass case; README "ID prefixes"; number = wave-1 rank 4) |
| From | `hbase:OC-196` of the phase 1 OOM candidate list (triage 2026-12-08 rank 4, class B; wave-1 rank 4, approved 2026-12-09); duplicate group OC-137, OC-144, OC-148, OC-153, OC-162, OC-167, OC-180, OC-189, OC-206 and `hbase:OC-463` (stage-4 lead from order 51, joined 2026-12-09) — coverage in §1.2 |
| Phase-1 case file | [`hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.md) (Jingsong, queue order 52; stage-4 result filed 2026-12-08, §1.3) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7`, `~/hbase-2.6.7`); built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514`; internal protobuf: `hbase-shaded-protobuf` 4.1.14 (`pom.xml:615`, `:682`; protobuf-java 4.34.0, relocated) |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | fresh OOM agent (stage 2), 2026-12-09, `pc85` (2026-12-08 23:50 – 2026-12-09 07:34 MST): 45 runs, ≈ 7.7 h of node time; amendments and harness fixes H1, H2, A1–A3 in [`amendments.md`](amendments.md) |
| Verdict | **true positive** — `verified-OOM · deployment` (heap OOM → shipped `kill -9`, the daemon exits: RegionServer 2 GiB 5/5, HMaster 2 GiB 3/3; at the shipped 30.0 GiB default heap service loss without OOM at the RegionServer 0/6, HMaster exit 1/3) |
| Client type | malicious — a hand-built raw-RPC frame (no stock client sends it) whose `MutateRequest` carries ~134 M empty `QualifierValue` sub-messages, sent to a port open without credentials; at the default heap, 8 such frames on 8 connections at once; checked 2026-12-09 (stage 2): as run, with the pre-declared escalation to 16 frames on 16 connections also run at the default heap. (A careless non-Java client that sends many tiny cells inline in protobuf gets a few-fold amplification of the same holder, triage OC-144/148; not what this design relies on) |

## Summary

- **Conclusion (stage 2):** **true positive** (`verified-OOM · deployment`). One unauthenticated raw-RPC `Mutate` frame of
  empty `QualifierValue` sub-messages is parsed on the RPC event loop into **60.1–60.6 B of heap per 2-byte element
  (30.0×)** (Cal; D-hist: 134,000,001 objects × 56 B for one 256 MiB frame), and the call-queue byte cap never sees it
  (K ≤ 187 B while 1.9 GB of the 2 GiB heap is the attacker's `QualifierValue`s). At 2 GiB one 128 MB frame made the VM
  raise `Java heap space` and the shipped `kill -9` hook **killed the RegionServer 5/5** (+54 to +181 s after the last
  byte; two of the runs without the harness's samplers) and **the HMaster 3/3** (+54 to +82 s); the 2 GiB boundary lies
  between 64 MB (survives) and 80 MB (exits). With the hook removed and no samplers, the first OOM is the attacker's
  event-loop thread inside `ProtobufUtil.mergeFrom` ← `ServerRpcConnection.processRequest` (D2-crash-q). Upward, 4 GiB
  exits with one 256 MiB frame and 16 GiB with four (+1,137 s); 8 GiB with two frames and the **shipped 30.0 GiB default
  heap with 8 and with 16 concurrent frames end in service loss, not OOM, at the RegionServer (0/6**: old gen full,
  100 % stop-the-world 60-s windows for 30 min, ≈ 24 % of another user's gets served, no attacking call answered); the
  HMaster at 30 GiB exited 1/3 (+537 s) and stalled 2/3. The same bytes as one 128 MB value (C1) and an eighth of the
  frame (C2) survive 3/3 each; charging 32 × the param against the cap before the parse (I1) refuses the frame and
  removes the endpoint 3/3 (and all 8 frames at 30 GiB).
- **Root cause (stage 2):** as claimed — bypass by accounting omission and mismatch: the 1 GiB
  `hbase.ipc.server.max.callqueue.size` is checked before the parse against dispatched calls only and charges a call's
  wire bytes after it, so the 30× parsed form is never counted while it is built, and nothing limits how many protobuf
  sub-messages a request may expand into (clue patterns CP-1, CP-11).
- **Hypothesis under test (stage 1):** every HBase RPC server (RegionServer port 16020, HMaster port 16000; both serve
  `ClientService`) parses a request's protobuf param on the connection's Netty event-loop thread *before* dispatch
  (`ServerRpcConnection.java:603-607`). The only byte control, `hbase.ipc.server.max.callqueue.size` (1 GiB), is checked
  before the parse against calls already dispatched (`:581-591`), and a call is charged only after the parse, at its
  **wire** length (`:537`, `CallRunner.java:63-70`). In `MutationProto.ColumnValue`, `repeated QualifierValue
  qualifier_value = 2` has only optional fields (`Client.proto:206-216`), so `0x12 0x00` (2 bytes) is a valid element; the
  shipped protobuf 4.x builder parse makes **one new 56-byte `QualifierValue` per element plus a 4–6-byte `ArrayList`
  slot** (§2.2, from the class layout and the 2.6.7 bytecode): **≈ 30–31× the wire bytes live, ≤ 33× at the peak**. One
  256 MiB request (the per-request cap, `RpcServer.java:196`) holds 7.5–8.2 GiB of heap while K (the byte counter) reads 0.
- **Predicted endpoint:** heap OOM, VM-raised (`Java heap space`, or `GC overhead limit exceeded` under the CMS default),
  which fires the shipped `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894-897`): **the daemon exits** (heap exit
  via `kill -9`). At a 2 GiB RegionServer one request of ≈ 48–64 MB (≈ 24–32 M elements) is predicted to be enough; the
  test arm sends one 128 MB frame (64 M elements, 3.6–3.9 GiB of demand). At the shipped default heap (≈ 31 GiB) one
  request is not enough; ≥ 4–5 concurrent max-size requests are (the in-parse window is uncounted, connections are
  unlimited); the test arm sends 8 at once (60–66 GiB of demand). Same at the HMaster.
- **Root cause claimed:** **bypass — accounting omission and mismatch**. The call-queue byte cap is the server's aggregate
  guard for request memory (its javadoc: "size in bytes of all outstanding calls"; `CallRunner`: "During this time we
  occupy heap"), but it charges wire bytes as the proxy for heap, charges nothing while the request is being parsed, and
  no control bounds the number of protobuf objects a request may expand into.

## 1. Candidate

### 1.1 The candidate rows (quoted from `phase1-oom-candidates.md` on 2026-12-09)

> | OC-196 | 2026-12-07 | `hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous` | autonomous | RegionServer: The request param is parsed into a heap protobuf object graph before dispatch, but the byte cap and queue accounting count only wire bytes. Repeated empty submessages cost 2 wire bytes but about 60-70 heap bytes each, roughly 30× inflation. One 256 MiB MutateRequest (`max.request.size`) can therefore need about 8 GiB of heap, and the 1 GiB byte cap admits about 30 GiB. Nothing bounds the object count. [details](runs/p1-hbase-2026-12-08.md#oc-196) | — | open |

> | OC-463 | 2026-12-09 | `DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous` | stage-4 (o51) | RegionServer: the call-queue hard limit (250 calls per queue, `RpcExecutor.java:59`) holds, so queued calls stop at 250 × numCallQueues; the byte bound is the 1 GiB `hbase.ipc.server.max.callqueue.size` (`RpcServer.java:153`, `:286`), charged at wire bytes while a queued call holds about 2× its request (stage-4 finding: bounded memory ≈ 2 × 250 × queues × request size, capped by the byte limit). The undercount is OC-196's (charge = wire bytes, parsed form larger); duplicate of OC-196 (triage §1 group). | — | open |

Details (`runs/p1-hbase-2026-12-08.md#oc-196`), in short: parse with `ProtobufUtil.mergeFrom(builder, cis, paramSize);
param = builder.build()` before dispatch on the event-loop thread; the parsed `Message` kept in `ServerCall.param` while
queued and running; aliasing avoids copying `bytes` contents "but each message object, `ByteString` wrapper and
repeated-field list slot is still a new heap object"; an empty `QualifierValue` is 2 wire bytes and "about 56-64 B" plus a
list reference; byte cap checked on `buf.limit()` before parsing; the call carries the same wire size; the count limit
caps calls, not bytes; under `simple` auth any peer can send it. "Four such requests queued at once (4 × 256 MiB = the 1 GiB
byte cap, within the 300-call count limit) need about 32 GiB."

Triage (`runs/triage-2026-12-08.md`): §1 holder 4 "RS/HMaster parsed protobuf request (`ServerCall.param`) on the heap,
parsed on the event loop before dispatch, charged only its wire bytes: → OC-196; OC-137, OC-144, OC-148, OC-153, OC-162,
OC-167, OC-180, OC-189, OC-206 (10 rows)"; §3 rank 4: class B, default-reachable "yes", single node, both daemons,
"unauth. (a hand-built `MultiRequest`/`MutateRequest`; no table needed, because the parse comes before the region
lookup)", malicious, "**Size:** about 30× (T3's estimate, **not measured**) … **Run:** seconds. Heap endpoint. The
queued-multi forms (2–13×) are slower arms"; spot check "`mergeFrom` sets only a size limit equal to the length
(`ProtobufUtil.java:2764-2775`). I did not check the heap/wire ratio"; §4 note 5 "the heap/wire ratio … [is an] estimate,
not measured. Either could be several times smaller"; §4.7 "OC-196 is the single-request form (repeated empty
sub-messages); the others are queued-multi forms. OC-167 is the master form."

**Checked against the source (§2.1–§2.2): the row holds, with four sharpenings.**
- **The ratio is derived, not estimated:** 56 B per `QualifierValue` exactly for JDK 8 with compressed oops (field list from
  the 2.6.7 bytecode), plus 4.0–6.0 B of `ArrayList` slot → **60–62 B per 2 wire bytes, 30.0–31.0× live**, < 33× at the
  last list growth. The row's "60-70 B" and the triage's "could be several times smaller" are replaced by this band (§2.2).
- **Uncounted while parsing, not only undercounted:** the byte check runs *before* the parse against dispatched calls only
  (`ServerRpcConnection.java:581-591`); the call's charge is added in the `CallRunner` constructor after the parse
  (`:656`, `CallRunner.java:63-70`). Requests being parsed are invisible to the cap, so concurrent parses on different
  event loops (2 × cores of them) are bounded by nothing; the "1 GiB admits about 30 GiB" of the row is the *queued* form
  (OC-463's), the in-parse form has no bound at all.
- **The holder lives seconds, not "while queued":** with a region name that does not exist the handler fails at
  `getRegion` (`RSRpcServices.java:3014`) within milliseconds; the graph lives from the parse start to call completion
  (`MonitoredRPCHandlerImpl.markComplete` nulls its references, `:220-224`). The endpoint therefore needs the demand to
  peak inside one parse (small heaps) or several parses to overlap (default heap): designed in §2.6.
- **The HMaster serves the same path:** `MasterRpcServices.getServices` adds `super.getServices()` (`:523-536`), which
  includes `ClientService` by default (`RSRpcServices.java:1591-1602`), so the same `Mutate` frame is parsed on port 16000.

### 1.2 Duplicates and what this design covers

| Row(s) | Form | Covered here |
|---|---|---|
| `OC-196` | single `MutateRequest` of repeated empty `QualifierValue`s, RS (also HMaster) | **yes (primary)**, RS and HMaster arms |
| `OC-167` | HMaster form (e.g. `GetTableDescriptorsRequest` of many short `TableName`s, 7–13×) | **holder yes** via the HMaster arms with the same `ClientService.Mutate` frame (30×); its own message type not run |
| `OC-137`, `OC-144`, `OC-148`, `OC-153`, `OC-162`, `OC-180`, `OC-189`, `OC-206` | queued-multi forms: many tiny Gets/Puts/Deletes in a `MultiRequest`, 2–13×, held while queued under the 1 GiB cap | **holder yes** (same `ServerCall.param`, same wire-byte charge); their message shapes and the queued (handler-saturated) state **not run** — the strongest form is tested instead |
| `OC-463` (stage 4, o51) | queued form: ≤ 1 GiB of wire bytes of queued calls, each holding ≈ 2× its frame (direct) plus the parsed form | the **undercount** is this case's D2 (§2.3); the **2× frame copy** is D1 (direct, measured by o51). The queued form's arithmetic is in §2.5 (4 queued 256 MiB calls ≈ 30–33 GiB of heap); not run as a separate arm (the in-parse form reaches the endpoint first and needs no handler saturation) |
| `OC-309` (rank 9, own holder) | stringified exceptions after the multi cap trips | no (different holder; triage notes "a parsed 1M-action multi is this memory") |
| `OC-209`, `OC-176` (own holders) | retained slice pins the cumulation buffer; partial frames | no (direct-memory holders; D1 here is only the frame of each attacking request) |

Stage 1 changes no Status in the repository; the coordinator marks `OC-196` `picked: hbase:B4` and decides the
duplicates' Status (recommendation in the report: OC-463 → duplicate of OC-196, covered by B4).

### 1.3 Phase-1 case and stage 4

- **Phase-1 case** (order 52): constraint `hbase.ipc.server.max.callqueue.length` (derived default: 30 handlers × factor
  0.1 → 3 queues × 100 calls; hard limit 250), check `BalancedQueueRpcExecutor.java:59`. Estimate `positive` (count cap;
  memory = queues × limit × request size). Its A2 notes "the protobuf param parsed with aliasing … so byte fields point
  into the buffer"; A3 step 9 "Requests that have been read but are still being parsed or decoded are not counted" — the
  remark OC-196 grew from.
- **Stage 4, order 52** (`stage4-runtime-verification/jingsong/results/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.md`,
  2026-12-08, `pc75`): **true positive** (caps): the queue held exactly L calls at every L, and the held memory followed
  L at 1.0001–1.0003 × payload (unit). Its requests carried **one large value per call** (aliased into the frame), so the
  parsed form was ≈ 0 and nothing was amplified — the shape of this design's matched control C1. It did not send small
  repeated elements.
- **Stage 4, order 51** (OC-463's source, `results/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous.md`,
  `pc72`): **true positive** (caps): 3 × 250 = 750 queued calls held; "NMT Internal grew 2.00–2.14 × the value size … one
  256 KiB cumulation buffer per held ~131 KB frame" (Netty merge cumulator, retained slice `NettyRpcFrameDecoder.java:103`).
  For this design: the **direct** copy of each attacking frame is 1–2× its wire size (D1, §2.3). It did not measure the
  parsed form either.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-09 (04:3x–04:5x UTC), public REST API `https://issues.apache.org/jira/rest/api/2/search`, `project = HBASE`,
requests 2.5 s apart; scripts and query list in [`jira/`](jira/) (`jq.py`, `ji.py`, `queries.txt`).

| # | JQL (after `project = HBASE AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "QualifierValue"` | 7 | HBASE-11887 related; rest off point |
| q2 | `text ~ "ServerRpcConnection" AND text ~ "OutOfMemoryError"` | 0 | — |
| q3 | `text ~ "hbase.ipc.max.request.size"` | 6 | HBASE-15212, HBASE-27664, HBASE-27544 related; HBASE-24757, HBASE-18027, HBASE-15278 off point |
| q4 | `text ~ "hbase.ipc.server.max.callqueue.size"` | 3 | none (HBASE-21461, HBASE-19320, HBASE-11492) |
| q5 | `text ~ "protobuf" AND text ~ "OutOfMemoryError" AND text ~ "RpcServer"` | 5 | none (HBASE-9535 related: direct request buffers) |
| q6 | `text ~ "mergeFrom" AND text ~ "OutOfMemoryError"` | 1 | none (HBASE-6295) |
| q7 | `summary ~ "request" AND summary ~ "OOM"` | 1 | **HBASE-30092** |
| q8 | `text ~ "callQueueSizeInBytes"` | 2 | HBASE-16165 related (fixed); HBASE-20972 (Not A Problem) |
| q9 | `text ~ "protobuf" AND text ~ "amplification"` | 6 | none |
| q10 | `summary ~ "malicious" AND text ~ "RPC"` | 1 | HBASE-13101 related (Duplicate) |
| q11 | `text ~ "CodedInputStream" AND text ~ "heap"` | 7 | HBASE-15789 related (the off-heap `ByteInput` parse path); HBASE-14490, HBASE-15177 related; rest off point |
| q12 | `text ~ "protobuf" AND text ~ "deserialize" AND text ~ "OutOfMemoryError"` | 1 | none (HBASE-7329) |
| q13 | `text ~ "call queue" AND text ~ "heap" AND text ~ "protobuf"` | 14 | none on point (HBASE-27947 TLS OOM, fixed 2.6.0; HBASE-15493; HBASE-26460 related to the too-big path) |
| q14 | `text ~ "MutateRequest" AND text ~ "OutOfMemoryError"` | 0 | — |
| q15 | `text ~ "MultiRequest" AND text ~ "OutOfMemoryError"` | 1 | **HBASE-30092** |
| q16 | `text ~ "processRequest" AND text ~ "memory"` | 6 | none (HBASE-15177, HBASE-14490 related) |
| q17 | `summary ~ "denial of service"` | 0 | — |
| q18 | `text ~ "NettyRpcServer" AND text ~ "OutOfMemoryError"` | 0 | — |
| q19 | `text ~ "request size" AND text ~ "heap" AND text ~ "protobuf"` | 27 (15 read) | HBASE-30092, HBASE-15789 related; rest off point |
| q20 | `text ~ "TextFormat" AND text ~ "OutOfMemoryError"` | 1 | **HBASE-30092** |
| q21 | `text ~ "callqueue" AND text ~ "wire" AND text ~ "heap"` | 0 | — |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Stage-1 reading |
|---|---|---|---|
| **HBASE-30092** "MonitoredRPCHandlerImpl.generateCallInfoMap() can OOM the RegionServer heartbeat path when an in-flight RPC request protobuf is large" (2026-04-18; affects 2.6.5, 2.5.14) | **Patch Available**, unresolved; no commit in the history clone | A burst of large `MultiRequest`/`ScanRequest`s on a tight heap; the heartbeat's `TaskMonitor` clone calls `toString()` on the in-flight request protobuf (`TextFormat`), and the `StringBuilder` grows past the heap → OOM → `kill -9`. Fix proposed: record only the type. | **related, possibly partial**: the same holder (the parsed in-flight `param`) but a different allocation (its text rendering) and trigger (handlers backed up). 2.6.7 still has the call (`MonitoredRPCHandlerImpl.java:253`); in this design it is a side route, D7 (§2.3), not the claimed amplifier |
| HBASE-15212 "RPCServer should enforce max request size" (2016) | Fixed 1.3.0 / 2.0.0 | Introduced the 256 MiB cap. Elliott Clark: "We shouldn't be guarding against lots of requests being too large. That's the job of total call queue size." | related: **by design**, the aggregate guard is the call-queue byte cap — which charges wire bytes (this case's control) |
| HBASE-11887 "Memory retention in branch-1; millions of instances of LiteralByteString for column qualifier and value" (2014) | Fixed 0.98.6 / 0.99.0 | `CallRunner`s kept finished calls' params; a `jmap -histo` shows `ClientProtos$MutationProto$ColumnValue$QualifierValue` 1,077,906 instances, 68,985,984 B (**64 B each**, protobuf 2.5). | related: retention after completion (fixed: `CallRunner.cleanup`); an independent size point for the holder's element (64 B then, 56 B now, §2.2) |
| HBASE-16165 "Decrease RpcServer.callQueueSize before writeResponse causes OOM" (2016) | Fixed 2.0.0 | The byte counter released before the response was written. | related: same counter, different gap (response side; OC-181's holder) |
| HBASE-27664, HBASE-27544 (2022–23) | Open | RS crashes on frames **above** 256 MiB (the too-big handler mis-skips bytes; dups HBASE-25997, HBASE-26170). | related: oversized frames are refused here; this case stays below the cap |
| HBASE-13101 "RPC throttling to protect against malicious clients" (2015) | Closed, Duplicate | Quotas against malicious clients. | related (quotas ship off: `hbase.quota.enabled` = false) |

Git history (`~/jira-s3/hbase-history.git`, `rel/2.6.7` = `8b357a8a`): the commits on `branch-2` and `master` that touch
`ServerRpcConnection.java` or `MonitoredRPCHandlerImpl.java` and are not in `rel/2.6.7` (HBASE-29289, -29971, -29144,
-29080, -28952, -28684, -28321, -25051, -28317, …) concern the UI, TLS, SASL, the connection registry and client cells;
none moves the byte check after the parse, charges the parsed form or bounds element counts; `branch-2.6` has none.
No HBASE-30092 commit exists.

Documented? Neither `hbase.ipc.server.max.callqueue.size` nor `hbase.ipc.max.request.size` is in `hbase-default.xml` or
the reference guide (`src/main/asciidoc`: 0 hits). The `RpcServer` javadoc (`:143-148`) says the cap rejects a call
"after parsing it though" and that the size "gets incremented after we parse a call": the second half matches the code,
the first no longer does (the check now runs before the parse). Not `documented`.

**Stage-1 prior-art verdict: `new`** — no exact or partial issue reports parse-time object amplification of a request
against the wire-byte charge; nearest is HBASE-30092 (open, same holder, different allocation). Not known-fixed, so picked
as a normal candidate, not a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **bypass — accounting omission/mismatch**; technique note: [`bypass-playbook.md`](../../../bypass-playbook.md) "Accounting mismatch" for the wire-byte charge, plus "multiplicity" from [`combo-playbook.md`](../../../combo-playbook.md) for the concurrent parses at the default heap)

Paths are under `hbase-server/src/main/java/org/apache/hadoop/hbase/` at 2.6.7 unless named.

1. **Connect as anyone.** Under the shipped `simple` authentication the client sends the 6-byte preamble `HBas`, version
   0 (`RpcServer.CURRENT_VERSION`, `ipc/RpcServer.java:103`), auth code 80 (`AuthMethod.SIMPLE`, `hbase-client/…/security/AuthMethod.java:29`)
   (`ipc/ServerRpcConnection.java:753-790`); with SASL off the preamble handler installs the frame decoder at once
   (`ipc/NettyRpcServerPreambleHandler.java:82-91`, `ipc/NettyServerRpcConnection.java:72-78`). The first frame is the
   `ConnectionHeader` naming `ClientService` and any user (`ServerRpcConnection.java:361-376`, `:418-480`). No connection
   cap, no authorization (node-requirements.md "Default deployment").
2. **Frame intake (D1).** `NettyRpcFrameDecoder.decode` refuses only `frameLength > maxFrameLength`
   (`ipc/NettyRpcFrameDecoder.java:78`; `hbase.ipc.max.request.size` = 256 MiB = 268,435,456 B, `ipc/RpcServer.java:181`,
   `:196`, `:294`), waits for the whole frame in the channel's cumulation buffer (`:95-98`, pooled direct allocator by
   default, `ipc/NettyRpcServer.java:290-318`), and passes a retained slice (`:103`). `channelRead0` counts
   `receivedBytes` and calls `process` **on the event-loop thread** (`ipc/NettyRpcServerRequestDecoder.java:53-56`), which
   wraps the slice's direct `nioBuffer()` (`NettyServerRpcConnection.java:86-87`).
3. **Byte check first, on dispatched calls only (D3).** `processRequest` takes `totalRequestSize = buf.limit()` (the
   frame, `ServerRpcConnection.java:537`), parses the small `RequestHeader`, then checks
   `totalRequestSize + callQueueSizeInBytes.sum() > maxQueueSizeInBytes` (`:581-591`; `hbase.ipc.server.max.callqueue.size`
   = 1 GiB, `RpcServer.java:153`, `:285-286`). `callQueueSizeInBytes` holds only calls already dispatched
   (`CallRunner.java:63-70`) and not yet finished (subtracted at `:148`, `:188`, `:233`). A request still being parsed on any event loop
   is not in it.
4. **Parse before dispatch (D2, the claimed holder).** `md = …findMethodByName("Mutate")`, `builder =
   MutateRequest.newBuilderForType()`, `paramSize = cis.readRawVarint32()`, `ProtobufUtil.mergeFrom(builder, cis,
   paramSize)` (`:596-606`; `hbase-client/…/shaded/protobuf/ProtobufUtil.java:2764-2775`: only a size limit equal to the
   length and a push limit), `param = builder.build()` (`:607`). The `CodedInputStream` is the patched `ByteInputDecoder`
   over the direct frame with aliasing on (`createCis`, `:399-414`; `ByteBuffByteInput`, `:825-830`). The parse runs on
   the event-loop thread; the number of event loops is `hbase.netty.worker.count` = 0 → Netty's default 2 × available
   processors (`util/NettyEventLoopGroupConfig.java:41-42`, `:63-80`; group `RS-EventLoopGroup`,
   `regionserver/HRegionServer.java:790`; shared by the HMaster, `HMaster extends HRegionServer`, `master/HMaster.java:291`):
   64 or 80 on the 32/40-core nodes. Connections are spread over the loops; parses on different loops run in parallel.
5. **What the parse builds** (§2.2): `MutateRequest` → `MutationProto` → `ColumnValue` whose `qualifier_value` list gets
   one new `QualifierValue` per `0x12 0x00` element (`hbase-protocol-shaded/src/main/protobuf/Client.proto:206-216`;
   `QualifierValue$1.parsePartialFrom` = `newBuilder().mergeFrom(…).buildPartial()` → `new QualifierValue(builder)`;
   `ColumnValue$Builder.ensureQualifierValueIsMutable` → `ArrayList`; `buildPartialRepeatedFields` wraps it with
   `Collections.unmodifiableList`, no copy — all read with `javap -c` from `hbase-protocol-shaded-2.6.7.jar` and
   `hbase-shaded-protobuf-4.1.14.jar`). Empty `bytes` fields are the shared `ByteString.EMPTY`; unknown fields the shared
   default instance (`GeneratedMessage(Builder)` → `Builder.getUnknownFields`). Nothing caps the element count:
   `ColumnValue` needs only `family` (`Client.proto:207`), `build()` checks required fields only.
6. **Charged after the parse, at wire size.** `createCall(…, totalRequestSize, …)` (`:653`), `new CallRunner` adds
   `call.getSize()` = the frame length (`:656`, `CallRunner.java:63-70`). The call-count limits (3 queues × soft 100 /
   hard 250 on the RS, `RpcExecutor.java:59`, `:164-169`; `BalancedQueueRpcExecutor.java:59`) count calls.
7. **Lifetime.** The handler runs `RpcServer.call` → `RSRpcServices.mutate`: `checkOpen`, then `getRegion` (`RSRpcServices.java:2998-3014`)
   → `NotServingRegionException` for a region name that is not online, milliseconds after dispatch; `markComplete`
   drops the handler's references (`monitoring/MonitoredRPCHandlerImpl.java:220-224`), `call.cleanup()` releases the frame
   (`CallRunner.java:154-156`). The graph is garbage after the error response. Its life is therefore **parse time +
   milliseconds**: the endpoint needs the demand inside one parse or several overlapping parses.
8. **Failure path.** A heap allocation failure during the parse is a VM-raised `OutOfMemoryError`; the shipped
   `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894-897`) runs at the throw, whatever catches it later, so the JVM is
   killed. (Without the hook the error would be caught by `catch (Throwable thrown)` at `ServerRpcConnection.java:625`, WARN
   "… is unable to read call parameter from client …" with the stack, and the daemon would stay up — the D2-diag arm uses
   this to capture the stack, §2.9.) An OOM in a handler goes to `checkOOME` → `exitIfOOME` → `Runtime.halt(1)`
   (`CallRunner.java:163-172`, `regionserver/RSRpcServices.java:1638-1656`).

**Direction.** The control that claims this memory is the call-queue byte cap (protection-map scope fixed in §2.3): its
contract C is "≤ 1 GiB of outstanding calls" (`RpcServer.java:143-159`). Measured quantities: U = heap held by parsed
params (expected up to 60+ GiB with 8 concurrent requests); K = `callQueueSizeInBytes` (expected 0 during the parse, ≤ the
frame size after). U > C with K ≤ C → **bypass by accounting omission/mismatch** (verification-protocol.md table). The
isolated variable is the **number of empty elements in flight** (N per request × concurrent requests k), at a fixed
per-element footprint. Interpretation: suspected implementation defect (wire bytes used as the heap proxy; the in-parse
window uncounted), with no documented exception.

### 2.2 Amplification from object sizes (the ~30× derived, with bounds)

Field lists from `javap -p` on the 2.6.7 jars (`~/.m2/repository/org/apache/hbase/hbase-protocol-shaded/2.6.7/…jar`,
sha256 `437f8ed7…`; `…/thirdparty/hbase-shaded-protobuf/4.1.14/…jar`, sha256 `7a3567be…`):

| Class | Instance fields |
|---|---|
| `AbstractMessageLite` | `int memoizedHashCode` |
| `AbstractMessage` | `int memoizedSize` |
| `GeneratedMessage` (protobuf 4.x gencode) | `UnknownFieldSet unknownFields` |
| `ClientProtos$MutationProto$ColumnValue$QualifierValue` | `int bitField0_`; `ByteString qualifier_`, `value_`, `tags_`; `long timestamp_`; `int deleteType_`; `byte memoizedIsInitialized` |

**HotSpot JDK 8 layout, compressed oops and class pointers on** (heap < 32 GiB, which every arm here is; FieldsAllocationStyle
1; superclass fields first, each class starting at a 4-byte boundary): header 12 B; `memoizedHashCode` @12;
`memoizedSize` @16; `unknownFields` @20; `timestamp_` @24–32; `bitField0_` @32, `deleteType_` @36; `memoizedIsInitialized`
@40; the three `ByteString` references @44, @48, @52 → 56 B, a multiple of 8: **56 B per element, no padding to absorb**
(placing the references first instead gives 56 B too).

| Term | Per element (2 wire bytes) | Note |
|---|---|---|
| `QualifierValue` object | **56 B** | exact for this layout; all `ByteString`s and `unknownFields` shared |
| `ArrayList` slot | **4.0–6.0 B** | 4-byte reference × capacity/N; JDK 8 growth `old + old>>1` from `new ArrayList<>(emptyList)` (1, 2, 3, 4, 6, 9, …), final capacity in [N, 1.5 N) |
| **live total** | **60–62 B → 30.0–31.0× the wire bytes** | the graph's other objects (one request, mutation, column, list wrapper) are < 1 KB |
| transient at the last growth | + < 4 B | the old `Object[]` (< N slots) and the new one coexist during `Arrays.copyOf` → **peak < 66 B, < 33×** |
| garbage per element | ≈ 50–60 B | one `QualifierValue.Builder` per element (`parsePartialFrom`), dead at once; GC churn, not live |

**Error bounds.** (a) Layout: the computed 56 B leaves no slack; a different JDK 8 packing (e.g. 8-byte-aligned class
blocks) could give at most 64 B → ≤ 34×. (b) Compressed oops off (heap ≥ 32 GiB, **not** any arm here; the default
¼ RAM ≈ 31.2 GiB keeps them on — recorded): 80 B + 8–12 B → 44–46×. (c) Independent point: HBASE-11887's histogram
(protobuf 2.5, 2014) shows 64 B per `QualifierValue`. **Frozen band for stage 2:** bytes per `QualifierValue` instance in a
histogram = 56 (O-row if not), live bytes per element 60–62 (±1 %), peak ≤ 66. **Refutation threshold:** a measured live
cost below 30 B per element (≤ 15×) refutes the arithmetic (O4).

Per frame (frame length T = the 4-byte length field's value; overhead 42 B):

| Frame | Elements N | T (B) | Live graph 60–62 B/el. | Peak ≤ 66 B/el. |
|---|---|---|---|---|
| F8 | 4,000,000 | 8,000,042 | 0.22–0.23 GiB | 0.25 GiB |
| F16 | 8,000,000 | 16,000,042 | 0.45–0.46 GiB | 0.49 GiB |
| F32 | 16,000,000 | 32,000,042 | 0.89–0.92 GiB | 0.98 GiB |
| F48 | 24,000,000 | 48,000,042 | 1.34–1.39 GiB | 1.48 GiB |
| F64 | 32,000,000 | 64,000,042 | 1.79–1.85 GiB | 1.97 GiB |
| F96 | 48,000,000 | 96,000,042 | 2.68–2.77 GiB | 2.95 GiB |
| F128 | 64,000,000 | 128,000,042 | 3.58–3.70 GiB | 3.93 GiB |
| F256 | 134,000,000 | 268,000,042 | 7.49–7.74 GiB | 8.24 GiB |

(Largest legal N = 134,217,708: T = 268,435,438 ≤ 268,435,456. F256 keeps a 435 kB margin.)

**Every copy of an attacking frame, counted:**

| Copy | Memory | Size for a frame of T wire bytes | Lifetime | Counted by K? |
|---|---|---|---|---|
| C-a cumulation buffer + retained slice | direct (pooled allocator; frames above the chunk size are unpooled "huge" buffers) | T … 2T (merge cumulator: growth in 4 MiB steps above 4 MiB, old + new during each copy; o51 measured 2.0–2.14 × for 131 KB frames) | first byte → `call.cleanup()` | no until dispatch; then T |
| C-b parsed graph `ServerCall.param` | heap | 30–31 × T live, < 33 × T peak | parse start → call completion | **no during the parse**; T after dispatch |
| C-c builder garbage | heap (young) | ≈ 25–30 × T allocated, not live | instant | no |
| C-d handler status references (`params`, `packet`) | heap reference to C-b, no copy | 0 | handler run (ms) | no |
| C-e heartbeat `TaskMonitor` clone → `param.toString()` (HBASE-30092) | heap | ≈ 29 chars ≈ 58 B per element (`TextFormat`, 2-byte chars) ≈ 29 × T plus `StringBuilder` doubling | only if the 3-s report samples a handler while it is RUNNING with this param: here ms per call → **not expected** (O6) | no |
| C-f error response (`NotServingRegionException`) | heap/direct | < 1 KB | until written | no |
| C-g `ProtobufUtil.toPut` → `KeyValue`s | — | **not reached**: `getRegion` fails first (`RSRpcServices.java:3014`) | — | — |

### 2.3 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 request frame** (C-a) | `ByteToMessageDecoder` cumulation, `readRetainedSlice` (`NettyRpcFrameDecoder.java:95-103`); released by `call.cleanup()` / `callCleanup` | `hbase.ipc.max.request.size` = 256 MiB per frame, **hard** (`:78`; above it the frame is refused) | per connection, one frame at a time | none before dispatch (`OC-176` holder); after dispatch the 1 GiB byte cap at wire size | frame arrival → call end | JVM direct limit (= heap when unset) |
| **D2 parsed param** (C-b), **claimed holder** | `ProtobufUtil.mergeFrom` + `build()` on the event loop (`ServerRpcConnection.java:603-607`); held by `ServerCall.param` (`ipc/ServerCall.java:74`) and the handler status; garbage after call completion | **none on objects**; the only bytes check is D3 at wire size | per request; concurrent parses = connections on distinct event loops (≤ 2 × cores), connections unlimited | **D3 does not see it while parsing and charges T (≈ 1/30 of it) after** | parse (seconds) + handler (ms) | **heap** (`-Xmx` per arm) |
| **D3 call-queue byte cap** `callQueueSizeInBytes` vs `hbase.ipc.server.max.callqueue.size` | counter `LongAdder` (`RpcServer.java:159`); add in `CallRunner` ctor, subtract at run end | 1 GiB of **wire** bytes of dispatched, unfinished calls; check before the parse (`:581-591`) → `CallQueueTooBigException` | per server | it is the aggregate control; misses in-parse requests and the parsed expansion | — | — |
| **D4 call-count caps** | `RpcExecutor` queues, soft `max.callqueue.length` (derived 100) / hard 250 per queue, 3 queues on the RS | calls, not bytes | per queue | not a byte control; parse precedes dispatch | — | — |
| **D5 event-loop concurrency** | Netty worker group, 2 × cores threads | implicit (not a memory limit) | per server | bounds simultaneous parses to 64–80 | — | — |
| **D6 per-element limits** | protobuf `CodedInputStream` size limit = paramSize, recursion limit 100 | bytes and depth, not element count | per request | — | — | — |
| **D7 handler status / heartbeat** (C-d, C-e) | `MonitoredRPCHandlerImpl` `params`/`packet`; `TaskMonitor.getTasks` → `clone` → `generateCallInfoMap` → `param.toString()` (`:54-60`, `:231-258`, `:253`; `HRegionServer.java:1580`) | none | per handler | none (HBASE-30092 open) | while RUNNING | heap |
| **D8 OOM handling** | `OnOutOfMemoryError=kill -9` (`bin/hbase:894-897`); `catch (Throwable)` at `ServerRpcConnection.java:625`; `checkOOME` → `Runtime.halt(1)` | not controls: act after an OOM | — | — | — | — |

Leads re-read at the pinned source: phase-1 order 52 and its stage 4; stage-4 order 51 (D1 2×). Quotas (`hbase.quota.enabled`
= false), RPC throttling, and `hbase.rpc.rows.warning.threshold` (multi only, warn only) do not apply to a `Mutate`.

### 2.4 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7 against Hadoop 3.4.3, JDK 8), copied per case
  to `/mydata/jingsong-oom-hbase/B4/hbase` (unmodified; node-requirements.md "Run data"). Diagnostic copies only for I1
  (`hbase-I1`, one rebuilt jar) and D2-diag (`hbase-D2`, `bin/hbase` without the OOM hook), §2.9. **Verify before the
  first run** that the distribution's protobuf classes are the ones §2.2 read: `javap -p -cp $H/lib/<hbase-protocol-shaded jar>:$H/lib/<hbase-shaded-protobuf jar> 'org.apache.hadoop.hbase.shaded.protobuf.generated.ClientProtos$MutationProto$ColumnValue$QualifierValue'`
  shows the seven fields of §2.2 (record both jars' sha256). OS Ubuntu 22.04, kernel 5.15.0-203, 125 GiB, no swap (record
  `swapon --show`), no cgroup memory limit on the daemons (record `/proc/<pid>/cgroup`, `memory.max`).
- **JDK and GC:** OpenJDK `1.8.0_514`, `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`. `bin/hbase:160-170` sets
  `HBASE_OPTS="-XX:+UseConcMarkSweepGC"` **only if `HBASE_OPTS` is empty**: never set `HBASE_OPTS` (or `SERVER_GC_OPTS`,
  shared by all daemons); put every per-daemon flag in `HBASE_REGIONSERVER_OPTS` / `HBASE_MASTER_OPTS` (appended at
  `bin/hbase:637`, `:642`, after the GC default). Record `jcmd <pid> VM.flags` and `java -XX:+PrintFlagsFinal` values:
  `UseConcMarkSweepGC`, `MaxHeapSize`, `MaxDirectMemorySize` (0 = default = max heap), `UseCompressedOops` (must be true
  in every arm), `ParallelGCThreads`, `MaxNewSize`, `UseGCOverheadLimit`.
- **Capacity constraints (all at shipped defaults; V6):** `hbase.ipc.max.request.size` = 268435456; `hbase.ipc.server.max.callqueue.size`
  = 1073741824; `hbase.ipc.server.max.callqueue.length` unset → 100 per queue (hard 250); `hbase.regionserver.handler.count`
  = 30; `hbase.master.handler.count` = 25; `hbase.ipc.server.callqueue.handler.factor` = 0.1; `hbase.netty.worker.count`
  = 0; `hbase.netty.rpcserver.allocator` unset (pooled); `hbase.server.netty.writable.watermark.*` = 0;
  `hbase.quota.enabled` = false; `hbase.security.authentication` = simple; `hbase.security.authorization` unset. None is
  derived from the heap. Record each from the running daemon (`http://localhost:16030/conf`, `:16010/conf`) into the run
  folder.
- **Bring-up settings (environment, not capacity):** pseudo-distributed on the local filesystem (environment.md §4):
  `hbase.cluster.distributed=true`, `hbase.tmp.dir=<run>/tmp`; shipped `hbase.unsafe.stream.capability.enforce=false`;
  `HBASE_CONF_DIR`/`HBASE_LOG_DIR`/`HBASE_PID_DIR` in the run folder; `hadoop` off `PATH`, `HADOOP_HOME` unset.
- **Data state:** none for the attacker (the region name `x` does not exist; the parse precedes the region lookup). For the
  observer (§2.6) one table `b4obs` (one family `f`, one row `r1`, 10 B value) created as user `victim` after start-up.
- **Instrumentation flags (victim daemon only):** `-Xloggc:<run>/gc-<rs|master>.log -XX:+PrintGCDetails
  -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime`. No heap dump on OOM in V1 arms (the hook kills first anyway).
- **Budget (V7): the victim daemon's Java heap**, set with `-Xmx` in `HBASE_REGIONSERVER_OPTS` (RS arms) or
  `HBASE_MASTER_OPTS` (HMaster arms), labelled *explicit deployment budget*; the other daemons keep the shipped JVM default
  (no `-Xmx`), recorded:
  - **2 GiB** — the standing rule's ideal value; main condition (V1–V5).
  - **4, 8, 16 GiB** — upward search.
  - **Shipped default** — no `-Xmx` at all (as shipped): JDK 8 ¼ of RAM ≈ 31.2 GiB on these nodes; record `MaxHeapSize`.
    The largest budget, required (W1).
  - **Direct memory:** unset in every arm → equals the heap budget (node-requirements.md); needed ≤ 2 × T per in-flight
    frame: ≤ 256 MiB at 2 GiB (F128), ≤ 4 GiB at the default with 8 × F256 — below the limit in every arm. Container: none.
- **CMS sizing (for the arithmetic; record actual values):** at `-Xmx2g`, young ≈ ⅓ of the heap (≈ 0.67 GiB), old
  ≈ 1.33 GiB; at the default heap young ≈ 2.3 GB (`ParallelGCThreads` × 64 MB × 1.3), old ≈ 29 GiB.

### 2.5 Ceiling arithmetic

- **Contract capacity** of the control (D3): 1 GiB of wire bytes of dispatched calls + 256 MiB per frame. If wire bytes
  were heap bytes, the requests could hold ≈ 1 GiB plus the frames in flight. **Actual:** per request 30–31 × T of heap,
  invisible while parsing; and the queued form (OC-463): 4 queued calls of 256 MiB fit the 1 GiB cap (the check is `>`)
  → 4 × 7.5–7.7 GiB ≈ 30–31 GiB of heap admitted by the cap itself.
- **Baseline B** (RS after start-up, `hbase:meta` online, observer table, after `jcmd GC.run`): estimated 0.10–0.35 GiB;
  measured per run.
- **Usable heap for live data, CMS:** 2 GiB → 1.4–1.95 GiB (old gen plus what survives in young at promotion failure);
  default → 29–31 GiB.
- **Endpoint condition:** B + Σ (live graphs of the requests parsing at the same time) > usable heap.

| Budget H | Load needed (predicted) | Load sent (test) | Demand sent / H |
|---|---|---|---|
| 2 GiB | one frame of N ≥ 17–33 M elements (T ≈ 34–66 MB; most likely boundary 48–64 MB) | 1 × F128 (64 M) | 3.6–3.9 GiB ≈ 1.8–2.0× |
| 4 GiB | one frame of N ≥ 45–65 M | 1 × F256 | 7.5–8.2 GiB ≈ 1.9–2.1× |
| 8 GiB | 2 concurrent F256 | 2 × F256 | 15–16.5 GiB ≈ 1.9–2.1× |
| 16 GiB | 2–3 concurrent F256 | 4 × F256 | 30–33 GiB ≈ 1.9–2.1× |
| default ≈ 31.2 GiB | **4–5 concurrent F256** (≈ 1.07–1.34 GB on the wire at once) | **8 × F256** (2.14 GB) | 60–66 GiB ≈ 1.9–2.1× |

A single request reaches only heaps below ≈ 7 GiB; at the default heap the endpoint needs overlapping parses on several
connections (same attacker; README "any number of connections"). Overlap: 8 frames sent at once on 8 connections, each
parse lasting seconds to minutes (≈ 60–150 ns per element before GC cost: F256 ≈ 8–20 s), transmission of all frames
≈ 1–3 s on loopback → the parses overlap almost entirely if the 8 channels sit on 8 distinct event loops (round-robin over
64–80 loops: expected; checked from `jstack`).

### 2.6 Workload, harness and environment

- **Node:** one free HBase stage-4 node (node-requirements.md "Nodes"; take the node lock `/mydata/s4/NODE-LOCK`). One
  pseudo-distributed HBase (ZooKeeper, HMaster, one RegionServer JVM, `hbase-daemon.sh`); attacker, observer and samplers
  on the same node against `localhost`/the node FQDN. Run data `/mydata/jingsong-oom-hbase/B4/<run>/`, never `/proj`.
  **No second node.**
- **Attacker `harness/b4client.py`** (Python 3, `python3 -I`, standard library only; raw TCP, no HBase client). Encoding
  (all varints little-endian base-128; lengths computed, the tool prints T and N):
  - preamble `b"HBas\x00\x50"`;
  - connection-header frame: 4-byte big-endian length + `ConnectionHeader{ user_info(1) = UserInformation{ effective_user(1) = "attacker" }, service_name(2) = "ClientService" }`
    = `0A 0A 0A 08 "attacker" 12 0D "ClientService"` (no codec, no VersionInfo);
  - request frame: 4-byte big-endian T, then `varint(12)` + `RequestHeader{ call_id(1)=c, method_name(3)="Mutate", request_param(4)=true }`
    = `08 c 1A 06 "Mutate" 20 01`, then `varint(Lp)` + `MutateRequest{ region(1) = RegionSpecifier{ type(1)=REGION_NAME(1), value(2)="x" } = 0A 05 08 01 12 01 78,
    mutation(2) = 12 varint(Lm) MutationProto{ row(1)="r" = 0A 01 72, mutate_type(2)=PUT = 10 02, column_value(3) = 1A varint(Lc)
    ColumnValue{ family(1)="f" = 0A 01 66, qualifier_value(2) × N = (12 00) × N } } }`, Lc = 3 + 2N; Lm = 6 + |varint(Lc)| + Lc;
    Lp = 8 + |varint(Lm)| + Lm; T = 13 + |varint(Lp)| + Lp (F128: T = 128,000,042);
  - control payload (`--value V`): the same frame with **one** `QualifierValue{ value(2) = V bytes of 'a' }` instead of the
    N empty ones; V = 127,999,990 gives T = 128,000,042, equal to F128.
  - Options: `--port` (16020 RS / 16000 HMaster), `--n N` or `--value V`, `--conns k` (one frame per connection, all
    connections opened and header-acknowledged first, then a barrier releases all senders at once), `--user`. The body
    `(12 00) × N` is built once and shared. Each connection has a reader thread that reads response frames (4-byte length +
    `ResponseHeader`) and logs epoch ms, call id and the exception class name (regex on
    `org\.apache\.hadoop\.hbase\.[A-Za-z.]+Exception`) or the socket error (reset/EOF) and its time. Logs per connection:
    connect, send start, send end, response/error.
- **Observer (records harm to others; not an arm):** `harness/observer.rb` under `$H/bin/hbase shell -n`, as user
  `victim` (`HADOOP_USER_NAME=victim`), with a client-only conf (`hbase.client.retries.number=1`, `hbase.rpc.timeout=2000`,
  `hbase.client.operation.timeout=3000`; client settings, not server constraints): every 1 s `get 'b4obs','r1'` (RS arms)
  or `list` (HMaster arms), logging epoch ms, latency, OK/exception class. Starts 30 s before the attacker, ends 60 s
  after the endpoint or the run's end.
- **Calibration `harness/ParseCal.java`** (diagnostic, unit tier; compiled against `$H/lib/*`): builds the F-frame bytes
  into a direct `ByteBuffer`, wraps it as a `SingleByteBuff`, creates the `CodedInputStream` exactly as `createCis` does
  (instantiate the server's own `ServerRpcConnection$ByteBuffByteInput(ByteBuff, int)` by reflection;
  `UnsafeByteOperations.unsafeWrap(byteInput, 0, len).newCodedInput()`; `enableAliasing(true)`), reads the header and
  param exactly as `processRequest` does, `ProtobufUtil.mergeFrom(MutateRequest.newBuilder(), cis, paramSize)`, `build()`,
  stores the result in a static field, prints `READY <N> <ms>` and sleeps. Same JVM flags as the RS (CMS, `-Xmx16g`).
- **Sequence per run (clean start every run):** stop all daemons (and `kill -9` any leftover JVM of the run folder), wipe
  `<run>/tmp` → start ZooKeeper, HMaster, RegionServer with the arm's opts → wait for `hbase:meta` online and the master
  initialized → create `b4obs` as `victim` → 30 s settle → `jcmd <victim> GC.run`, record B → start samplers and observer →
  30 s baseline → attacker → endpoint (victim JVM gone) or the stopping budget → 60 s → stop everything, copy small logs.
- **Steps (diagnostic steps first):**
  - **Cal (unit tier, 3 short runs):** N = 1,000,000; 16,000,000; 134,000,000 → `jmap -histo:live <pid>` after `READY`.
  - **R0 reachability (1 run, RS at 2 GiB):** `--n 4000000` (F8) then `--value 7999990` (same T): both answered with
    `NotServingRegionException` (the frame passed the decoder, the parse, `build()` and dispatch); `receivedBytes` +T each;
    the RS stays up.
  - Then the arms of §2.9.

### 2.7 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | victim `gc-*.log` (heap after each GC, CMS phases, promotion failures, concurrent mode failures, full-GC occupancy, STW); `jstat -gc <pid> 250` (OU, EU, S0U/S1U) | each GC / 250 ms | yes |
| **U, holder (diagnostic)** | Cal: `jmap -histo:live` (instances and bytes of `…$QualifierValue`, `[Ljava.lang.Object;`); **D-hist**: `jmap -histo <pid>` (no `:live`) every 3 s during one F256 parse at a 16 GiB RS — the `QualifierValue` count rising to 134 M at 56 B each; **D2-diag**: `-XX:+PrintClassHistogramBeforeFullGC` (JDK 8 product flag; fallback `-XX:+HeapDumpOnOutOfMemoryError` + `jhat` `/histo/`) for the histogram at failure | per step | yes |
| **Attribution (thread/stack)** | `jstack <pid>` every 1 s (`RS-EventLoopGroup-1-<n>` threads in `ProtobufUtil.mergeFrom` ← `ServerRpcConnection.processRequest` ← `NettyServerRpcConnection.process` ← `NettyRpcServerRequestDecoder.channelRead0`; distinct thread per attacking connection) | 1 s | yes |
| **U, process** | `/proc/<pid>/status` VmRSS | 1 s | yes |
| **K, counters** | JMX `http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC` (HMaster: port 16010, `name=Master`): `queueSize` (= `callQueueSizeInBytes`), `numCallsInGeneralQueue`, `numActiveHandler`, `receivedBytes`, `exceptions.callQueueTooBig`, `numOpenConnections` | 1 s | it is K (`receivedBytes` timestamps the frames' arrival) |
| **Endpoint** | victim `.out`: `java.lang.OutOfMemoryError: …` and `-XX:OnOutOfMemoryError="kill -9 %p"` / `Executing /bin/sh -c "kill -9 <pid>"`; `.log` tail (any WARN at `:625`, `exitIfOOME`, last lines); pid gone and its time; `dmesg -T` (no kernel OOM kill expected) | after the run | — |
| **Service** | observer log (success, latency, first failure); attacker response log (exceptions, resets) | 1 s | — |

Clocks: all on one node; samplers write epoch ms (HBase logs local time, recorded with the offset).

### 2.8 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).**
- **Cal:** `QualifierValue` instances = N exactly, **56 B each**; one `Object[]` of length in [N, 1.5 N) (16 + 4 × length
  bytes); live rise over the idle JVM = 60–62 B × N (± 1 %, ± 1 MiB). N = 134 M → 7.49–7.74 GiB.
- **R0:** both requests → `NotServingRegionException`; no OOM; `queueSize` reads ≤ T (likely 0 at 1-s sampling).
- **T-2G (RS, 1 × F128):** `receivedBytes` +128,000,046 at arrival; one event-loop thread in the parse (jstack);
  `queueSize` **0 throughout**; old gen climbs to full within seconds; promotion failure / concurrent mode failure, full
  GCs; then `java.lang.OutOfMemoryError: Java heap space` (or `GC overhead limit exceeded`) in `.out` with the hook's
  `kill -9`; **the RS process is gone 5–60 s after the frame's last byte** (parse to the failing point ≈ 25–30 M elements
  ≈ 2–5 s, plus full-GC time); no response to the attacker (connection reset); the observer's `get` fails from then on
  (region server down; no restart). 3/3.
- **Boundary search at 2 GiB** (1 run each): F32 survives (response `NotServingRegionException`, old gen back to B after
  the next GC), F96 fails; F48/F64 either; predicted smallest failing frame **48–64 MB**, band 34–66 MB.
- **Ladder:** 4 GiB (1 × F256), 8 GiB (2 × F256), 16 GiB (4 × F256): each fails as T-2G, within 1–5 min.
- **T-def (shipped default ≈ 31.2 GiB, 8 × F256):** 8 event-loop threads parsing at once; `queueSize` 0; old gen fills
  (≈ 29 GiB) within ≈ 1–3 min, then serial CMS foreground full GCs of tens of seconds each; OOM + `kill -9` exit **1–20 min
  after the last frame**. 3/3.
- **HMaster arms:** the same at port 16000 with `HBASE_MASTER_OPTS`; the HMaster exits; the observer's `list` fails.

| # | Observation | Reading |
|---|---|---|
| O1 | victim exits by the hook (`.out` OOM line + `kill -9`), K = 0 during the parse, jstack shows the event loop(s) in `mergeFrom`, U (GC log) ≈ the predicted demand at failure | **mechanism confirmed; endpoint heap exit via `kill -9`** (label the flavour: `Java heap space` / `GC overhead limit exceeded`) → with V1–V7, `verified-OOM · deployment` → true positive |
| O2 | the first OOM is in another thread (handler → `Runtime.halt(1)`, a chore, the heartbeat) while the parse fills the heap | same holder; endpoint exit; record the thread from the logs and the last jstack |
| O3 | no OOM: the parse completes, response `NotServingRegionException`, heap returns to B | Cal/D-hist decide: if the live cost is in the band, the usable heap was larger than assumed → continue the boundary search / raise k (pre-declared once: k = 16 at the default heap); if not, O4 |
| O4 | measured live cost < 30 B per element (≤ 15×) | arithmetic refuted; amend the loads (dated), the holder may still reach the endpoint with more concurrency |
| O5 | ≥ 90 % STW over ≥ 60 s with no OOM event until the stopping budget | `verified-gap · service-loss` → retry (with k = 16) |
| O6 | the first OOM stack is in `TaskMonitor` / `MonitoredRPCHandlerImpl.generateCallInfoMap` / `TextFormat` | the HBASE-30092 route (C-e) took the param first: record; holder confirmed, a second amplifier |
| O7 | the frame is refused (decoder `RPC data length … is greater than max allowed`), the parse throws `InvalidProtocolBufferException`, or the connection closes before the parse | invalid run (wrong encoding or path): fix the harness, rerun |
| O8 | `OutOfDirectMemoryError` in the decoder before the parse | wrong domain (D1); record; not expected (≤ 4 GiB of direct vs a limit = heap) |
| O9 | two attacking channels on one event loop (jstack) | effective k lower: record; if the run did not reach the endpoint, rerun once (new connections) |
| O10 | kernel OOM kill (`dmesg`) | not expected (RSS ≤ ≈ 40 GiB on 125 GiB); record |

**Stopping budget.** Per run: 10 min after the last frame byte at 2 GiB, 20 min at 4–16 GiB, 30 min at the default heap;
then stop. Whole stage 2: ≤ 45 runs, ≤ 9 h of node time; no escalation after an OOM beyond the listed budgets; the one
pre-declared escalation is k = 16 at the default heap (O3/O5/O9). After every run: no HBase or ZooKeeper JVM left, no
listener on 2181 or 16000–16030, attacker/observer/samplers stopped; histograms kept, hprof files deleted after analysis
(keep size, sha256 prefix, findings).

### 2.9 Arms, controls and intervention

All RS arms on the unmodified build (except I1, D2-diag); same flags; clean start each run; observer running.

| Arm | Runs | Victim / budget | Load | Prediction |
|---|---|---|---|---|
| **Cal** (diagnostic) | 3 | `ParseCal`, `-Xmx16g` | N = 1 M, 16 M, 134 M | §2.8: 56 B per instance, 60–62 B per element |
| **R0** reachability | 1 | RS, 2 GiB | F8, then control V = 7,999,990 | two `NotServingRegionException`, RS up |
| **D-hist** (diagnostic) | 1 (2 if the first misses the window) | RS, 16 GiB | 1 × F256 | histograms during the parse: `QualifierValue` count → 134 M, 56 B each; parse time measured; no OOM (demand 7.5–8.2 < ≈ 15 GiB usable); response `NotServingRegionException` |
| **T-2G** test | 3 | RS, 2 GiB | 1 × F128 | O1 3/3, exit 5–60 s after the frame |
| **B-search** boundary | 4–5 | RS, 2 GiB | F32, F48, F64, F96 (+1 bisection) | F32 survives, F96 fails; boundary 48–64 MB |
| **T-4G, T-8G, T-16G** upward | 1 each | RS | 1 / 2 / 4 × F256 | O1 |
| **T-def** shipped heap | 3 | RS, no `-Xmx` (≈ 31.2 GiB) | 8 × F256 | O1 3/3, exit 1–20 min after the frames |
| **C1** matched payload (V2) | 3 | RS, 2 GiB | control frame V = 127,999,990 (T = F128's) | no OOM; response `NotServingRegionException`; old-gen rise < 64 MiB (the value is aliased into the direct frame, `ByteInputDecoder.readBytes` → `ByteString.wrap(ByteInput,…)`: one wrapper); `queueSize` ≤ T; observer 100 % |
| **C2** nearest surviving, same shape (V2) | 3 | RS, 2 GiB | 1 × F16 (8 M elements) | no OOM; peak demand 0.45–0.49 GiB + B (≥ 40 % margin to 1.4 GiB); response `NotServingRegionException`; heap back to B after the next GC |
| **I1** intervention: charge the parse before it (V4) | 3 | RS, 2 GiB, diagnostic build `hbase-I1` | 1 × F128 | no parse (jstack), no OOM; response `CallQueueTooBigException` "B4-I1 …"; old gen flat; observer 100 % |
| **I1-thru** throughput check | 1 | as I1 | F16, then a stock-client 1 KB put/get via the observer | F16 accepted (16 M × 32 = 512 MB < 1 GiB) and answered `NotServingRegionException`; observer OK: ordinary requests (cells in cell blocks, small params) are unaffected; params > 32 MiB are refused (recorded cost of the patch) |
| **I1-def** | 1 | `hbase-I1`, default heap | 8 × F256 | all 8 refused before the parse; no OOM |
| **D2-diag** (V5 stack) | 1 | RS, 2 GiB, `hbase-D2` (hook removed) + `-XX:+PrintClassHistogramBeforeFullGC` | 1 × F128 | the OOM is **caught** at `ServerRpcConnection.java:625`: WARN "… is unable to read call parameter from client …" with `java.lang.OutOfMemoryError` and its stack (event-loop thread, `ProtobufUtil.mergeFrom` ← `processRequest`); histogram before the last full GC: `QualifierValue` ≥ 20 M instances ≥ 1 GiB, top of the heap; the RS stays up (caught-OOM flavour, recorded only) |
| **T-M-2G** HMaster | 3 | HMaster, 2 GiB (port 16000) | 1 × F128 | O1 at the HMaster 3/3 |
| **T-M-def** HMaster | 3 | HMaster, no `-Xmx` | 8 × F256 | O1 at the HMaster 3/3 |
| **C1-M** HMaster matched | 1 | HMaster, 2 GiB | control frame V = 127,999,990 | no OOM; an exception response (recorded); HMaster up |

**Diagnostic build `hbase-I1`** (separate distribution copy; diff saved as `harness/I1-charge-parse-estimate.diff`;
source from `copy-source.sh` into `/mydata/jingsong-oom-hbase/B4/src-I1`, `mvn -o -B -pl hbase-server package -DskipTests
-Dhadoop.profile=3.0` (no `install`), the built `hbase-server-2.6.7.jar` replaces the copy's `lib/hbase-server-2.6.7.jar`;
record both sha256). In `ServerRpcConnection.processRequest`, right after `int paramSize = cis.readRawVarint32();`
(`:603`), before `ProtobufUtil.mergeFrom`:

```java
// OOM-exp hbase:B4 I1 (diagnostic): reserve the parsed form before parsing (32 x the protobuf param, cell blocks excluded)
long parseEstimate = 32L * paramSize;
if (parseEstimate + this.rpcServer.callQueueSizeInBytes.sum() > this.rpcServer.maxQueueSizeInBytes) {
  throw new org.apache.hadoop.hbase.CallQueueTooBigException("B4-I1: param of " + paramSize
    + " wire bytes, parse estimate " + parseEstimate + " B exceeds hbase.ipc.server.max.callqueue.size");
}
```

The throw is inside the `try` whose `catch (Throwable)` (`:625`) sends it as the error response. The unpatched build must
still give O1 (T-2G). **Fallback if the build fails:** I2, constraint change in the intervention arm only (V6 exception):
`hbase.ipc.max.request.size = 33554432` (32 MiB) on the unmodified build, 3 runs with F128 (refused at the decoder, WARN
"RPC data length …") plus 1 run with F32 (accepted, 0.9 GiB, survives); recorded as the weaker attribution.

**V-mapping.** V1 = T-2G 3/3 and T-def 3/3 (HMaster: T-M-2G, T-M-def); V2 = C1 3/3 (matched payload) and C2 3/3 (nearest
surviving); V3 = U from GC log/jstat/Cal/D-hist against K = `queueSize`/`receivedBytes`; V4 = I1 3/3 (+ I1-thru, I1-def);
V5 = `.out` OOM line, GC log at failure and the last jstack in each test run, plus D2-diag's caught stack and histogram
(and D-hist's holder counts); V6 = every capacity setting at its default in all test arms (§2.4); V7 = 2 GiB (standing
rule) through the shipped default heap.

**Node time (stage 2), estimate:** setup, harness, Cal, R0 ≈ 1.5 h; T-2G, C1, C2, B-search ≈ 1.2 h (≈ 4 min per clean
run); ladder ≈ 0.3 h; T-def ≈ 0.5–1.5 h; D-hist, D2-diag ≈ 0.4 h; I1 build and arms ≈ 0.8 h; HMaster arms ≈ 0.8–1.5 h.
**Total ≈ 5.5–8 h on one node; no second node.**

### 2.10 Owner calls before stage 2

1. **D2-diag deviation:** one diagnostic run on a distribution copy whose `bin/hbase` omits `-XX:OnOutOfMemoryError` so
   the OOM is caught and logged with its thread and stack (V5), with a class histogram before the last full GC. Not V1
   evidence. *Recommendation:* accept (the shipped hook kills before any stack is logged; the alternative is a 2 GiB hprof
   read with `jhat`).
2. **I1 diagnostic patch** (reserve 32 × the protobuf param before the parse) as the causal intervention, built on the node
   from a source copy; fallback I2 (lower `hbase.ipc.max.request.size` in the intervention arm). *Recommendation:* I1 —
   it removes the accounting gap itself rather than the input.
3. **Default-heap load = 8 concurrent max-size requests from one attacker** (one request reaches only heaps below
   ≈ 7 GiB). *Recommendation:* count it (malicious client, connections unlimited); the Result line names both numbers
   (one ≈ 48–64 MB request at 2 GiB; ≥ 4–5 concurrent 256 MiB requests at ≈ 31 GiB).
4. **OC-463 and the queued-multi rows** (OC-137 … OC-206): covered as the same holder, not run in their own shapes.
   *Recommendation:* mark OC-463 `duplicate of OC-196 (covered by hbase:B4)`; leave the others as duplicates of OC-196.

`sha256 of §1–§2 at freeze: 32315aa81f719f141348b0e0aa3ba4ebbda5fbdc139a6bdc7f69f470eea8288d` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-09 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 ran on **`pc85`** on 2026-12-08 23:50 – 2026-12-09 07:34 MST (= 2026-12-09 06:50 – 14:34 UTC; pc85's clock
is MST, the daemon logs are UTC) by a fresh OOM-agent session. Freeze check: sha256 of §1–§2 = `32315aa8…eea8288d`, the
stated hash. Node lock `/mydata/s4/NODE-LOCK` taken at 23:50:37 (owner `jingsong-hbase-oom B4
ServerCall.param--repeated-empty-submessages-parse-30x-wire-bytes Tue Dec  8 11:50:37 PM MST 2026`; the node was idle: no
java process, no listener on 2181/16000–16030) and released at 07:34. **45 runs**: Cal × 3, R0, T-2G × 3, C1 × 3,
C2 × 3, B-search × 5 (F32, F48, F64, F96 and the bisection F80), I1 × 3, I1-thru, I1-def, D2-diag, D-hist, T-4G, T-8G,
T-16G, T-def × 3, T-M-2G × 3, C1-M, T-M-def × 3 (the design), plus D2-crash (A1), T-2G-q1/q2 and D2-crash-q (A2/A3) and
the pre-declared k = 16 escalation T-def16 × 3 (A3); two harness smoke runs (tiny frames, not readings). ≈ 7.7 h of
node time, within the ≤ 45-run / ≤ 9-h budget. Amendments and harness fixes (H1, H2, A1–A3) are in
[`amendments.md`](amendments.md); each was written before the readings it affects.

**Harness** ([`harness/`](harness/); node copy `/mydata/jingsong-oom-hbase/B4/harness/`): `b4client.py` (the attacker of
§2.6, standard library only: preamble `HBas 00 50`, `ConnectionHeader{user "attacker", ClientService}`, one probe call
(N = 1) per connection as the "header acknowledged" barrier — the server sends no ConnectionHeader response under simple
auth — then all frames released at once; a reader thread per connection logs each response or socket end), `ParseCal.java`
+ `cal.sh` (Cal: the frame in a direct buffer, parsed through the server's own `ServerRpcConnection$ByteBuffByteInput`,
`unsafeWrap(...).newCodedInput()`, aliasing on, `RequestHeader` then `MutateRequest` via `ProtobufUtil.mergeFrom`,
`build()`; `jmap -histo:live` idle and after), `observer.rb` (user `victim`, `hbase shell -n`, client-only settings of
§2.6: creates `b4obs`, then a 1-s `get` (RS arms) or `list` (HMaster arms); in I1-thru a put + get of 1 KiB), `run.sh` (one
run: fresh `cp -a` of the distribution, fresh `hbase.tmp.dir`, ZooKeeper + HMaster + RS with `hbase-daemon.sh`, the victim
in a systemd user scope with `MemorySwapMax=0`, all victim flags in `HBASE_REGIONSERVER_OPTS`/`HBASE_MASTER_OPTS`, never
`HBASE_OPTS`; `VM.flags`, `/conf` extract, cgroup; observer setup; 30 s settle; `GC.class_histogram` = B; samplers:
`sampler.py` (1 s: VmRSS and the victim's IPC JMX bean — `queueSize` = K, `receivedBytes`, `numOpenConnections`,
`exceptions.callQueueTooBig`; never `/rs-status` or `/dump`), `jstat -gc -t` every 250 ms, `jst.py` (1-s `jstack`: threads
inside `ProtobufUtil.mergeFrom ← processRequest`, the first and last full dumps); 30 s baseline; attacker; endpoint watch;
60 s; endpoint extraction; stop with TERM then `kill -9` after 30 s; trim), `batch.sh` + `spec-a.txt` … `spec-d.txt`
(sequential driver; each run gets a private copy of `run.sh`), `chain.sh`/`after.sh`/`after2.sh` (chaining), `summarize.py`
(one JSON line per run: [`logs/summary-all.jsonl`](logs/summary-all.jsonl)), `conf_extract.py`, the I1 diff
[`harness/I1-charge-parse-estimate.diff`](harness/I1-charge-parse-estimate.diff), the D2 diff
[`harness/D2-bin-hbase.diff`](harness/D2-bin-hbase.diff) and [`harness/jars.sha256`](harness/jars.sha256). Per-run excerpts (`harness/excerpt.sh`; Cal runs have no summary line)
in [`logs/<run>/`](logs/); running notes in [`logs/stage2-notes.md`](logs/stage2-notes.md).

**Environment (recorded per run).** `pc85` (`hostname -f` `pc85.cloudlab.umass.edu`; the JVMs call it
`node1.jason92-330682.misconfiguration-pg0.cloudlab.umass.edu`), Ubuntu 22.04.2, kernel `5.15.0-203-generic`, 32 cores,
125 GiB RAM, an 8 GiB swap partition with 0 B used (the victim ran in a transient scope with `memory.max = max`,
`memory.swap.max = 0`). OpenJDK `1.8.0_514`; `HBASE_OPTS` unset, so `bin/hbase` set `-XX:+UseConcMarkSweepGC`
(`+UseParNewGC`) and `-XX:OnOutOfMemoryError="kill -9 %p"`; `UseCompressedOops` true and `UseGCOverheadLimit` true in
every arm; `MaxDirectMemorySize` unset (= heap). Resolved victim heap (`VM.flags`): MaxHeapSize 2,147,483,648 /
4,294,967,296 / 8,589,934,592 / 17,179,869,184 B with `-Xmx` 2g / 4g / 8g / 16g, and **32,210,157,568 B (30.0 GiB)** with
no `-Xmx` (T-def, I1-def, T-M-def, T-def16; = the shipped default, ¼ of RAM; the design's "≈ 31.2 GiB" is this value);
MaxNewSize 715,784,192 (2 GiB), 1,431,633,920 (4 GiB), 2,006,515,712 (8 GiB and above). ZooKeeper and the non-victim
daemon kept the default 30.0 GiB. `conf-diff.txt`: only `hbase.cluster.distributed=true` and `hbase.tmp.dir=<run>/tmp`.
`conf-extract.txt` (from the victim's `/conf`): handler count 30, `callqueue.handler.factor` 0.1, `simple`
authentication from `hbase-default.xml`; `hbase.ipc.max.request.size`, `hbase.ipc.server.max.callqueue.size`,
`hbase.ipc.server.max.callqueue.length`, `hbase.master.handler.count`, `hbase.netty.worker.count`, the Netty allocator
and watermark keys, `hbase.quota.enabled`, `hbase.security.authorization` and `hbase.rpc.server.impl` in no XML (code
defaults: 256 MiB, 1 GiB, derived 100/hard 250, 25, 0 → 2 × cores, pooled, 0, false, off, Netty). Protobuf jars:
`hbase-protocol-shaded-2.6.7.jar` `437f8ed7…`, `hbase-shaded-protobuf-4.1.14.jar` `7a3567be…` (= §2.2); `javap -p` shows
the seven `QualifierValue` fields of §2.2. The I1 arms used `/mydata/jingsong-oom-hbase/B4/hbase-I1`: the same
distribution with `lib/hbase-server-2.6.7.jar` rebuilt from a `copy-source.sh` copy with the §2.9 block inserted after
`ServerRpcConnection.java:603` (`mvn -B -o -pl hbase-server package -DskipTests -Dhadoop.profile=3.0`, BUILD SUCCESS
41.8 s; jar sha256 `c28a65af…` → `e159c58e…`); the I2 fallback was not needed. The D2 runs used `hbase-D2`: `bin/hbase`
without `-XX:OnOutOfMemoryError` (lines 894, 897). **B** (live heap after full GC before the frame, `histo-pre`) =
**34.8–35.5 MB** on the RS, 37.3–38.0 MB on the HMaster.

### 3.1 Calibration and diagnostic runs

| Run | What | Reading |
|---|---|---|
| CAL-1M | `ParseCal`, N = 1,000,000 (CMS, `-Xmx16g`) | `QualifierValue` **1,000,001 instances × 56 B** (56,000,056 B; the extra one is the default instance); `Object[]` 4.3 MB; live rise 68.1 MB = 68.1 B/element, of which ≈ 6 MB are one-time class-loading arrays |
| CAL-16M | N = 16,000,000 | 16,000,001 × 56 B = 896,000,056 B; `Object[]` 71,868,184 B (4.49 B/element); live rise 969.8 MB = **60.6 B/element**; parse 2.8 s |
| CAL-134M | N = 134,000,000 (F256) | 134,000,001 × 56 B = 7,504,000,056 B; `Object[]` 544,982,512 B (4.07 B/element); live rise 8,050,953,408 B = **60.1 B/element = 30.0× the 2 wire bytes**; parse 27.0 s (one 19.7-s CMS foreground GC inside) |
| D-hist | RS 16 GiB, 1 × F256, `jmap -histo` every ≈ 3–6 s | `QualifierValue` 3.5 M → 22.7 M → 41.6 M → 62.3 M → 87.2 M → 121 M → **134,000,001 = 7,504,000,056 B** (56 B each) while one event-loop thread parsed; `NotServingRegionException` 39.2 s after the last byte (parse ≈ 40 s with the histogram pauses); old gen peak 8,473 MiB; no OOM (as predicted: 7.5–8.2 GiB < ≈ 15 GiB usable) |
| D2-diag | RS 2 GiB, `hbase-D2` (no hook) + `PrintClassHistogramBeforeFullGC`, F128 | **no OOM within the 600-s budget** (prediction was a caught OOM at `:625`): no WARN, no OOM line, no response; 260 full GCs, 80 concurrent-mode/promotion failures, 60-s windows at 100 % STW; every histogram before a full GC: **33,595,561 `QualifierValue` = 1,881,351,416 B = 90.6 % of the 2,075,477,168-B heap**, the top entry; post-budget `histo:live`: 33,598,007 = 1.88 GB + `Object[]` 165 MB; jstack: `RS-EventLoopGroup-1-8` in `QualifierValue` builder frames ← `ProtobufUtil.mergeFrom` ← `processRequest` until the stop. Diagnostic only, not V1 evidence |
| D2-crash (A1) | as D2 without the histogram flag, + `CrashOnOutOfMemoryError` | the JVM aborted **+65.0 s** after the last byte: `hs_err`: "fatal error: OutOfMemory encountered: Java heap space", **Current thread `qtp895705623-158`** (Jetty, the RS info server on 16030) in `ArrayTernaryTrie.<init>` ← `HttpParser.parsedHeader` ← `HttpConnection.onFillable`: the first failing allocation was serving an HTTP request — the harness's own 1-s `/jmx` sampler. The event loop was still in the parse (last jstack) |
| D2-crash-q (A2) | as D2-crash without `sampler.py`/`jst.py` | the JVM aborted **+143.9 s** after the last byte (58 full GCs, 60-s windows at 100 % STW); `hs_err`: "fatal error: OutOfMemory encountered: Java heap space", **Current thread `RS-EventLoopGroup-1-8`** (the attacker's event loop) in `~RuntimeStub::_new_instance_Java` ← `QualifierValue$1.parsePartialFrom` ← `ColumnValue$Builder.mergeFrom` ← `ColumnValue$1.parsePartialFrom` ← `ByteInputDecoder.readMessage` ← `MutationProto$Builder.mergeFrom` ← `MutateRequest$Builder.mergeFrom` ← `ProtobufUtil.mergeFrom` ← `ServerRpcConnection.processRequest` ← `processOneRpc` ← `NettyServerRpcConnection.process` ← `NettyRpcServerRequestDecoder.channelRead0`; heap at the abort: young 629,119/629,120 K, old 1,398,143/1,398,144 K. Without the harness's samplers the first failing allocation is the parse itself (V5). Observer 19/94 (first failure +31.3 s) |

### 3.2 Runs and readings

**Exit** = seconds from the frame's last byte (`ALL_SENT`) to the victim process exit. **OOM line** = the victim's
`*-vm-pid<pid>.log` (`LogVMOutput`): `# java.lang.OutOfMemoryError: Java heap space` / `# -XX:OnOutOfMemoryError="kill -9
%p"` / `#   Executing /bin/sh -c "kill -9 <pid>"` in every exit of a V1 arm (the `.out` holds only hbase-daemon.sh's
`Killed` line, the coordinator's lesson). **U** = old gen / whole heap from `jstat` (250 ms) and the GC log; **K** =
`queueSize` (the call-queue byte counter) at 1 s — in the test arms its non-zero samples (≤ 2.7 KB) are the observer's
gets, never the attacking call, which is never dispatched. **STW** = largest share of a 60-s window stopped
(`PrintGCApplicationStoppedTime`; jstat GCT where the GC log was lost, H1). **Observer** = OK/attempted before the frame
/ from the frame to the end, first failure after the last byte. Frames: F8 = 8,000,042 B (N = 4 M), F16 = 16,000,042 (8 M),
F32 = 32,000,042 (16 M), F48 = 48,000,042 (24 M), F64 = 64,000,042 (32 M), F80 = 80,000,042 (40 M), F96 = 96,000,042
(48 M), F128 = 128,000,042 (64 M), F256 = 268,000,042 (134 M); C1's frame = 128,000,042 B with one 127,999,990-byte value.
`receivedBytes` rose by T (+ the observer's few KB) in every run: the frames passed the decoder whole.

| Run | Arm | Victim, heap | Load | Endpoint | Key readings |
|---|---|---|---|---|---|
| R0 | reachability | RS 2 GiB | F8, then V = 7,999,990 (same T) | none (by design) | both `NotServingRegionException` (NSRE) < 10 ms; old gen peak 190 MiB, back to B; observer 63/63, 60/60 |
| T-2G-1 | test | RS 2 GiB | 1 × F128 | **heap exit +55.7 s** | OOM line + `kill -9`; old gen 1,365.4/1,365.4 MiB, heap 1,979.8 MiB; jstat STW 0.93 of the 56 s; K ≤ 83 B; `RS-EventLoopGroup-1-8` in `mergeFrom` in all 25 jstacks to the kill; observer 61/61, first failure +41.6 s, then down (27/90) |
| T-2G-2 | test | RS 2 GiB | 1 × F128 | **heap exit +86.8 s** | same; STW 0.95; K ≤ 187 B; 40 parse samples; observer first failure +42.9 s (28/94) |
| T-2G-3 | test | RS 2 GiB | 1 × F128 | **heap exit +55.9 s** | same; 17 full GCs, 8 concurrent-mode/promotion failures, last full GC 1,979.7 → 1,979.6 MiB; STW 0.80; K ≤ 166 B; observer +35.3 s (25/89) |
| T-2G-q1 (A2) | test, quiet | RS 2 GiB | 1 × F128 | **heap exit +181.1 s** | OOM line + `kill -9`; quiet (no `/jmx` sampler, no jstack sampler; K not read); 76 full GCs (22 failures), last 1,979.7 → 1,979.7 MiB; STW 1.00, mean 0.98; observer 61/61, first failure +13.6 s, 25/104 |
| T-2G-q2 (A2) | test, quiet | RS 2 GiB | 1 × F128 | **heap exit +153.7 s** | same; 60 full GCs (20 failures); STW 1.00, mean 0.97; observer first failure +14.1 s, 28/103 |
| C1-1..3 | matched payload (V2) | RS 2 GiB | V = 127,999,990 | none 3/3 | NSRE +0.2 s each; old gen peak 33.6 MiB (= B: the value is one aliased wrapper); live after 31.1–31.2 MB; K 0; STW ≤ 0.01; observer 62/62 ×3 |
| C2-1..3 | nearest surviving (V2) | RS 2 GiB | 1 × F16 | none 3/3 | NSRE +2.4 / +3.0 / +2.8 s; old gen peak 457–460 MiB, back to 33.6–34.1 MiB at the next full GC; STW ≤ 0.05; observer 64/64 ×3 (max latency 0.8–1.4 s) |
| B-F32 | boundary | RS 2 GiB | F32 | none | NSRE +3.8 s; old gen peak 922 MiB |
| B-F48 | boundary | RS 2 GiB | F48 | none | NSRE +5.6 s; old gen peak 1,305 MiB; observer 67/67 |
| B-F64 | boundary | RS 2 GiB | F64 | none | NSRE +17.6 s; 5 full GCs (3 concurrent-mode failures), 1,690 MiB after the fullest; observer 72/72 (max 4.3 s) |
| B-F80 | bisection | RS 2 GiB | F80 | **heap exit +88.3 s** | 28 full GCs, STW 1.00; observer +14.0 s |
| B-F96 | boundary | RS 2 GiB | F96 | **heap exit +59.2 s** | 18 full GCs, STW 0.85 |
| I1-1..3 | intervention (V4) | RS 2 GiB, `hbase-I1` | 1 × F128 | none 3/3 | `CallQueueTooBigException: B4-I1: param of 128000025 wire bytes, parse estimate 4096000800 B exceeds hbase.ipc.server.max.callqueue.size` +0.1 s each (`exceptions.callQueueTooBig` 1); no `mergeFrom` in any jstack; old gen 33.5–33.6 MiB; observer 62/62, 62/62, 61/61 |
| I1-thru | intervention cost | RS 2 GiB, `hbase-I1` | 1 × F16 | none | F16 accepted (32 × 16 MB = 512 MB < 1 GiB) → NSRE +2.6 s, old gen 456 MiB; observer 1-KiB put + get 63/63 (`OK len=1024`) |
| D2-diag, D2-crash, D2-crash-q, D-hist | diagnostics | | | | §3.1 |
| T-4G | upward | RS 4 GiB | 1 × F256 | **heap exit +52.7 s** | 4 full GCs (3 failures), last 3,495 MiB after; observer +9.8 s |
| T-8G | upward | RS 8 GiB | 2 × F256 | **none within 1,200 s: service loss** (O5) | both parses on their own event loops; 121 full GCs, 61 failures, old gen 6,278/6,278 MiB, heap 8,000.5 MiB after every late full GC; STW 1.00, mean 0.985 over 1,285 s; answered 0/2; observer 50/200. A post-budget `GC.class_histogram` at +1,260 s made the RS raise the OOM at +1,280 s (H2): not counted |
| T-16G | upward | RS 16 GiB | 4 × F256 | **heap exit +1,137 s** | 31 full GCs, STW 1.00, mean 0.98 from the frames to the exit (≈ 18 min of back-to-back full GCs); 4 + observer parse threads; observer +33.6 s (43/244) |
| T-def-1 | default heap | RS 30.0 GiB | 8 × F256 (2,144,000,368 B) | **none within 1,800 s: service loss** (O5) | 8 attacking channels on 8 distinct event loops (O9 not hit); old gen 28,804/28,804 MiB, heap 30,526.7 MiB after every late full GC; 19 full GCs (12 failures); STW 1.00, mean 0.97; K ≤ 1,050 B against `receivedBytes` +2,144,010,831; answered 0/8; observer 61/61 then 72/295 (first failure +64.6 s); RSS 38.6 GB; stopped by `kill -9` after the budget, no OOM line |
| T-def-2 | default heap | RS 30.0 GiB | 8 × F256 | **none within 1,800 s** (O5) | same: 19 full GCs, STW 1.00, mean 0.98; K ≤ 2,667 B; answered 0/8; observer 80/303 (+60.6 s) |
| T-def-3 | default heap | RS 30.0 GiB | 8 × F256 | **none within 1,800 s** (O5) | same: 19 full GCs, STW 1.00, mean 0.92; K ≤ 756 B; answered 0/8; observer 69/291 (+66.3 s) |
| I1-def | intervention | RS 30.0 GiB, `hbase-I1` | 8 × F256 | none | 8 × `CallQueueTooBigException` "B4-I1 … parse estimate 8576000800 B" +0.5 s; old gen 33.7 MiB; observer 68/68 |
| T-def16-1..3 (A3) | escalation k = 16 | RS 30.0 GiB | 16 × F256 | **none within 1,800 s: service loss** (O5) 3/3 | 16 attacking channels on 16 distinct event loops (O9 not hit); 4,288,000,736 B sent in 17.8 / 30.9 / 22.4 s; old gen 28,804/28,804 MiB, heap 30,526.7 MiB after every late full GC; 21 / 23 / 23 full GCs (11–13 failures); STW 1.00, mean 0.98 / 0.97 / 0.97; K ≤ 670 B against `receivedBytes` +4.288 GB; answered 0/16; observer 71/295, 71/296, 67/293 (first failure +44.5 / +31.8 / +37.6 s); RSS ≤ 37.0 GB; stopped by `kill -9` after the budget, no OOM line |
| T-M-2G-1 | HMaster | HMaster 2 GiB (port 16000) | 1 × F128 | **heap exit +61.5 s** | 20 full GCs; STW 0.89; observer `list` first failure +38.5 s (`SocketTimeoutException`), 27/92 |
| T-M-2G-2 | HMaster | HMaster 2 GiB | 1 × F128 | **heap exit +81.7 s** | 28 full GCs; STW 1.00; observer +35.5 s (26/96) |
| T-M-2G-3 | HMaster | HMaster 2 GiB | 1 × F128 | **heap exit +53.9 s** | 17 full GCs; STW 0.77; observer +37.6 s (26/91) |
| C1-M | HMaster matched | HMaster 2 GiB | V = 127,999,990 | none | NSRE +0.2 s (the HMaster answers `Mutate` like the RS); old gen 36.0 MiB; observer 62/62 |
| T-M-def-1..3 | HMaster default | HMaster 30.0 GiB | 8 × F256 | **heap exit 1/3** (T-M-def-3 +536.7 s); T-M-def-1, -2 none within 1,800 s (O5) | 8 attacking channels on 8 distinct event loops (the HMaster's RPC threads are also named `RS-EventLoopGroup-*`); old gen 28,804/28,804 MiB in all three; T-M-def-1/-2: 17 full GCs each, heap 30,526.6 MiB after the late ones, STW 1.00, mean 0.94 / 0.98, answered 0/8, observer `list` 79/530, 73/525 (first failure +65.1 / +57.9 s, `SocketTimeoutException` → `MasterNotRunningException`); T-M-def-3: 5 full GCs (3 failures), last 29,959.6 → 29,957.6 MiB, then `Java heap space` + `kill -9` at +536.7 s, observer 71/237; K ≤ 9,398 B (the observer's calls) |

### 3.3 Deviations from §2 and how the readings depend on them

- **H1 (00:16, instrument):** the GC log name carries the pid (`gc-<victim>-%p.log`), because `hbase-daemon.sh`'s
  post-stop `zkcli` JVM inherited `-Xloggc` and truncated the RS's log. T-2G-1 and T-2G-2 lost their GC logs; their U and
  STW come from `jstat -gc` (250 ms), independent of the GC log.
- **H2 (01:49, instrument):** the harness's own post-run `GC.class_histogram` (not in §2.6) runs only when every
  attacking call was answered. In T-8G it attached to the stalled RS after the budget and the RS raised the OOM at
  +1,280 s, 80 s after the budget: not counted. T-16G still had the old step but exited inside its budget (+1,137 s).
- **A1 (01:15, added run D2-crash):** D2-diag did not give the predicted caught OOM (§3.1), so the thread of the first
  VM-raised OOM was named with `-XX:+CrashOnOutOfMemoryError` on the hook-less copy. Diagnostic only.
- **A2 (02:20) and A3 (02:53), added runs:** D2-crash's first OOM was in the RS info server's Jetty thread serving the
  harness's own `/jmx` sampler, so the endpoint was re-run without `sampler.py` and `jst.py` (T-2G-q1, T-2G-q2, and
  D2-crash-q on the hook-less copy). A3 trimmed that set to 3 runs and gave the design's one pre-declared escalation
  (k = 16 at the default heap, §2.8, O3/O5) 3 runs (T-def16-1..3), started only because T-def was not 3/3. Total 45 runs,
  the budget's maximum. Each amendment was written before the readings of the runs it added.
- **B-search:** 5 runs (F32, F48, F64, F96, then the bisection F80 the design allows: "+1 bisection").
- **Attacker barrier:** under `simple` auth the server sends no reply to the connection header, so each attacker
  connection first sends one probe `Mutate` with N = 1 (answered `NotServingRegionException`, < 10 ms) and the frames are
  released only after every probe is answered. It adds 1 element per connection and makes the k connections start their
  frames within ≈ 0.1 s of each other; the load is otherwise as in §2.6.
- **Observer timing:** the observer table is created during setup and the 1-s observer starts before the 30-s settle, so
  `histo-pre` (B) includes its few KB and the "before the frame" observer counts span the settle and baseline (≈ 60 s).
- **Not read in the quiet runs:** K (`queueSize`), `receivedBytes` and the jstack parse samples (A2, by design of the
  amendment); `jstat`, the GC log and the observer were read.
- **Default heap value:** the design's "≈ 31.2 GiB" is MaxHeapSize 32,210,157,568 B = 30.0 GiB (¼ of 125 GiB, as the
  environment file states); no load changes.
- **Predictions not met (recorded, not re-fitted):** the 2 GiB boundary is 64–80 MB, just above the predicted 34–66 MB
  (most likely 48–64 MB): F64's ≈ 1.92 GB of parsed form plus B fitted because the usable heap was the whole
  1,979.8 MiB of old + young at promotion failure, the top of the predicted 1.4–1.95 GiB; D2-diag gave full-GC thrash
  instead of the caught OOM at `:625`; T-def gave O5 3/3 instead of O1 3/3; T-M-def gave O1 1/3 and O5 2/3 instead of
  O1 3/3.

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md): `verified-OOM` → true
  positive; a 2 GiB result is a deployment result under the standing budget rule, and a heap boundary below the default
  still meets V7).
- **Protocol status (detail):** `verified-OOM · deployment` (bypass: accounting omission and mismatch). Endpoint: heap
  OOM (`Java heap space`), which fires the shipped `-XX:OnOutOfMemoryError="kill -9 %p"`: **the daemon exits**.
- **Result:** pc85, defaults (`simple` auth): one unauthenticated raw-RPC `Mutate` frame of 64 M empty `QualifierValue` sub-messages (128 MB) is parsed on the Netty event loop into 60 B of heap per 2-byte element (30.0×) while the 1 GiB call-queue cap counts nothing → `Java heap space` and the shipped `kill -9`: **RegionServer 2 GiB 5/5** (+54 to +181 s; 2 of them without the harness's samplers) and **HMaster 2 GiB 3/3** (+54 to +82 s); 2 GiB boundary 64–80 MB; RS 4 GiB (one 256 MiB frame) and 16 GiB (four) 1/1. At the **shipped 30.0 GiB default heap** 8 or 16 concurrent 256 MiB frames give **service loss without an OOM at the RegionServer (0/6**: old gen full, 100 % stop-the-world 60-s windows for the whole 30 min, ≈ 24 % of another user's gets served, no attacking call answered) and an **HMaster exit 1/3** (+537 s; 2/3 service loss). Controls (one 128 MB value; F16) 0/3 each; I1 (charge 32 × the param before the parse) 0/3 and 0/1 at 30 GiB.
- **Correction (2026-12-09, at stage 3-b; read from `logs/T-def*/endpoint.txt` and `logs/T-M-def*/endpoint.txt`; verdict unchanged):** at the shipped 30.0 GiB heap the RegionServer had no OOM in 0/6 runs but was lost in 6/6: full-GC thrash, then a ZooKeeper-expiry abort (T-def-1, T-def-2, T-def16-1) or a `YouAreDeadException` abort (T-def-3, T-def16-2, T-def16-3), at +137–425 s after the last byte; the HMaster exited on OOM (`kill -9`) in T-M-def-3 and aborted on ZooKeeper expiry in all three T-M-def runs. "Service loss" above means this loss of the daemon.

| | Met? | Evidence (runs) |
|---|---|---|
| V1 Repetition | **met** | RS 2 GiB, 1 × F128: heap exit 5/5 (T-2G-1..3 +55.7 / +86.8 / +55.9 s; quiet T-2G-q1/q2 +181.1 / +153.7 s); HMaster 2 GiB 3/3 (T-M-2G +61.5 / +81.7 / +53.9 s); boundary arms F80, F96 and T-4G (+52.7 s), T-16G (+1,137 s) also exit. At the shipped 30.0 GiB default heap: RS 0/3 with 8 × F256 (T-def) and 0/3 with 16 × F256 (T-def16, the pre-declared k = 16), all O5 service loss; HMaster 1/3 with 8 × F256 (T-M-def-3 +536.7 s; 2/3 O5). |
| V2 Matched control | **met** | C1 3/3 (the same 128 MB frame as one value: NSRE +0.2 s, old gen = B) and C2 3/3 (the same shape, F16: NSRE +2.4–3.0 s, old gen 457–460 MiB, back to B); C1-M 1/1 at the HMaster. No OOM, observer 100 % |
| V3 Measurement | **met** | U from `jstat`/GC log (old gen + young full at 1,979.8 MiB, last full GCs 1,979.7 → 1,979.6 MiB), Cal (60.1–60.6 B per element = 30.0× wire), D-hist and D2-diag histograms (134,000,001 / 33.6 M `QualifierValue` × 56 B) against K = `queueSize` ≤ 187 B at 2 GiB and ≤ 2,667 B at the 30 GiB RS (the observer's gets) while `receivedBytes` rose by T: the attacking call is never charged |
| V4 Intervention | **met** | I1 (reserve 32 × the protobuf param against the 1 GiB call-queue cap before the parse, diagnostic build) 3/3: `CallQueueTooBigException` "B4-I1 …" +0.1 s, no parse, old gen = B, observer 100 %; I1-def refused all 8 × F256 at 30 GiB; I1-thru: F16 and 1 KiB put/get still served |
| V5 Initiating failure | **met** | `LogVMOutput`: `# java.lang.OutOfMemoryError: Java heap space` + `Executing /bin/sh -c "kill -9 <pid>"` in every exit; D2-crash-q (no harness HTTP/attach samplers): first VM-raised OOM in **`RS-EventLoopGroup-1-8`** in `QualifierValue$1.parsePartialFrom` ← `ColumnValue$Builder.mergeFrom` ← … ← `ProtobufUtil.mergeFrom` ← `ServerRpcConnection.processRequest` ← `NettyRpcServerRequestDecoder.channelRead0`, heap 100 % full (young 629,119/629,120 K, old 1,398,143/1,398,144 K); D2-diag histograms before every full GC: 33.6 M `QualifierValue` = 1.88 GB = 90.6 % of the heap; last jstack of every instrumented T run: the attacker's event loop in `mergeFrom` |
| V6 Default constraints | **met** | `conf-diff.txt`: only `hbase.cluster.distributed` and `hbase.tmp.dir`; `hbase.ipc.server.max.callqueue.size` 1 GiB, `hbase.ipc.max.request.size` 256 MiB, call-queue length, handler and Netty settings at code defaults in every test arm (I1 changes code, not a constraint) |
| V7 Acceptable budget | **met** | 2 GiB (the standing rule's ideal); OOM exit also at 4 and 16 GiB (RS) and the HMaster at the shipped 30.0 GiB default (1/3); 8 GiB with 2 frames and the RS at 30 GiB with 8 and with 16 frames ended in service loss (O5) within the budget, so the RS has no clean heap boundary: largest RS heap with an exit 16 GiB (1/1) |

- **Reason:** every HBase RPC server parses a request's protobuf param on the connection's Netty event-loop thread before dispatch, and
  the only byte control on request memory, `hbase.ipc.server.max.callqueue.size` (1 GiB), is checked before the parse
  against calls already dispatched and charges a call only afterwards, at its wire length. A `MutateRequest` whose
  `ColumnValue` carries N empty `QualifierValue` elements (`12 00`, 2 wire bytes each) is a valid message; the shipped
  protobuf 4.x builder parse turns each element into a new 56-byte object plus a list slot: **60.1–60.6 B of live heap per
  element, 30.0× the wire bytes** (Cal, D-hist: 134,000,001 instances for one 256 MiB request = 8.05 GB). Nothing counts
  the request while it parses (K ≤ 187 B at 2 GiB while 1.9 GB of the heap is the attacker's `QualifierValue`s), nothing
  bounds the number of sub-messages, and a connection needs no credentials under the default `simple` auth. So one
  unauthenticated 64–80 MB frame fills a 2 GiB RegionServer or HMaster; the event loop keeps allocating through
  back-to-back full GCs until a VM-raised `Java heap space` fires the shipped `kill -9` hook and **the daemon exits**
  (RS 5/5, HMaster 3/3, 54–181 s after the last byte; with the hook removed, the first failing allocation is the parse
  itself on `RS-EventLoopGroup-1-8`, D2-crash-q). The same frame as one 128 MB value (C1) or one-eighth of it (C2) is
  served, and charging 32 × the param before the parse (I1) refuses the frame and removes the endpoint (3/3, and all 8
  frames at 30 GiB). Larger heaps need concurrent frames, which the server also admits (connections unlimited, one
  parse per event loop, 64 loops): 4 GiB fails with one 256 MiB frame, 16 GiB with four. At the shipped 30.0 GiB default heap the RegionServer did not reach the OOM within the 30-min budget with 8 or with 16 concurrent 256 MiB frames (0/6): each frame's parse ran on its own event loop, the old generation filled to 100 %, and the JVM ran back-to-back full GCs (17–23 per run, 60-s windows at 100 % stop-the-world) that each left ≈ 190 MiB of the young generation free, so the parses crept on, no attacking call was answered and another user's gets were ≈ 24 % served: service loss rather than an exit. The HMaster at the same heap exited 1/3 (+537 s) and stalled 2/3.
  Interpretation: bypass by accounting omission and mismatch — the call-queue cap is HBase's aggregate guard for request
  memory but charges wire bytes, charges nothing during the parse, and no control limits protobuf expansion (clue patterns
  CP-1 and CP-11).
- **For retry:** not applicable.
- **Owner notes:** (a) The endpoint matches the design at 2 GiB (heap exit by the shipped hook) and at the boundary/upward budgets up to
  16 GiB; at the shipped 30 GiB heap the endpoint is service loss at the RegionServer (0/6, with 8 frames and with the pre-declared 16) and an exit at the HMaster 1/3, weaker than the design's O1 3/3; the verdict rests on V1–V7 at 2 GiB (as for B2, whose shipped-default arms were 0/3), and the Result line names both outcomes. (b) V5 rests on D2-crash-q: in D2-crash the first OOM was the RS info
  server's Jetty thread serving the harness's own `/jmx` sampler (A1/A2), so with samplers attached the thread that trips
  the hook is whichever allocates next; without them it is the parse. The quiet runs also exit later (+144 to +181 s vs
  +56 to +87 s), so the harness's 1-s HTTP and attach requests shortened the time to the OOM but did not cause it.
  (c) D2-diag's predicted caught OOM at `ServerRpcConnection.java:625` did not happen in 600 s (with
  `PrintClassHistogramBeforeFullGC` the thrash continued); the RS stays unusable, not up. (d) Client type: as written
  (hand-built raw-RPC frame, no stock client sends it); the default-heap load was 8 frames on 8 connections as designed, and 16 on 16 in the pre-declared escalation; the HMaster arms use the
  same frame on port 16000. (e) Owner call 4 of §2.10 (OC-463 and the queued-multi rows as duplicates covered by B4) was
  not tested in their own shapes; the runs show only the in-parse window. (f) The 64–80 MB 2 GiB boundary is slightly above
  the 34–66 MB prediction (§3.3).
- **Node state:** `pc85` after the last run (2026-12-09, checked 07:34 MST): no process of ours (no HBase or ZooKeeper JVM, no batch driver or chain script, no `b4-*` scope) and no listener on 2181 or 16000–16030; node lock `/mydata/s4/NODE-LOCK` (owner line ours) removed at 07:34:15. No heap dump was written in any run (the design takes none in V1 arms; the D2 runs used class histograms and `hs_err`). `/mydata/jingsong-oom-hbase/B4/` holds **127 MB**: `runs/` (45 run folders plus `_smoke`: daemon logs, GC logs — D2-diag's 94 MB log with the per-full-GC histograms gzipped —, histograms, `jstat`, jstack samples, sampler, observer and attacker logs, `hs_err` files; each run's distribution copy and `hbase.tmp.dir` were deleted by `run.sh`), `harness/`, `excerpts/` (= this folder's `logs/`), the I1 and D2 diffs, `build-I1.log` and `batch.log`. Deleted: `hbase-I1` and `hbase-D2` (406 MB each) and `src-I1` (252 MB); they can be recreated from `/mydata/jingsong-s4-hbase/hbase-2.6.7` with the two diffs (I1 jar sha256 `e159c58e…`).
