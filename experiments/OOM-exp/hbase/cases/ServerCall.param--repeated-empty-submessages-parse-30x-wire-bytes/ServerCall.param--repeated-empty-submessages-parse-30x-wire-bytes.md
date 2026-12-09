# B4 — ServerCall.param: a request frame of repeated empty `QualifierValue` sub-messages is parsed on the RPC event loop into ≈ 30× its wire bytes of heap before any byte check counts it (2 wire bytes → one 56-byte object + a list slot)  <!-- file: hbase/cases/ServerCall.param--repeated-empty-submessages-parse-30x-wire-bytes/ServerCall.param--repeated-empty-submessages-parse-30x-wire-bytes.md -->

| Field | Value |
|---|---|
| Case ID | `B4` = `hbase:B4` (B = bypass case; README "ID prefixes"; number = wave-1 rank 4) |
| From | `hbase:OC-196` of the phase 1 OOM candidate list (triage 2026-12-08 rank 4, class B; wave-1 rank 4, approved 2026-12-09); duplicate group OC-137, OC-144, OC-148, OC-153, OC-162, OC-167, OC-180, OC-189, OC-206 and `hbase:OC-463` (stage-4 lead from order 51, joined 2026-12-09) — coverage in §1.2 |
| Phase-1 case file | [`hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.md) (Jingsong, queue order 52; stage-4 result filed 2026-12-08, §1.3) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7`, `~/hbase-2.6.7`); built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514`; internal protobuf: `hbase-shaded-protobuf` 4.1.14 (`pom.xml:615`, `:682`; protobuf-java 4.34.0, relocated) |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | `pending` |
| Verdict | `pending` |
| Client type | malicious — a hand-built raw-RPC frame (no stock client sends it) whose `MutateRequest` carries ~134 M empty `QualifierValue` sub-messages, sent to a port open without credentials; at the default heap, 8 such frames on 8 connections at once. (A careless non-Java client that sends many tiny cells inline in protobuf gets a few-fold amplification of the same holder, triage OC-144/148; not what this design relies on) |

## Summary

- **Conclusion (stage 2):** `pending`.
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

`pending`

## 4. Conclusion (stage 2)

`pending`
