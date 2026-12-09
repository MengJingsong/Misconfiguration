# B2 — MasterRpcServices.reportRSFatalError: a forged RegionServer fatal report of ≈ 256 MiB is materialized ≈ 8× on the HMaster heap before the 1 MiB `rsFatals` buffer evicts it  <!-- file: hbase/cases/MasterRpcServices.reportRSFatalError--forged-report-text-copied-before-eviction/MasterRpcServices.reportRSFatalError--forged-report-text-copied-before-eviction.md -->

| Field | Value |
|---|---|
| Case ID | `B2` = `hbase:B2` (B = bypass case; README "ID prefixes"; number = wave-1 rank 2) |
| From | `hbase:OC-232` of the phase 1 OOM candidate list (triage rank 2 of 2026-12-08; wave-1 rank 2); duplicates `hbase:OC-233`, `hbase:OC-234`, `hbase:OC-235` (triage §1 group 2) |
| Phase-1 case file | [`hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous.md) (order 60; OC-232, OC-233) and [`hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous.md) (order 61; OC-234, OC-235) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7`, `~/hbase-2.6.7`); built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514`; hbase-thirdparty 4.1.14 (protobuf, Netty 4.1.131), log4j 2.25.4 |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | `pending` |
| Verdict | `pending` |
| Client type | malicious — forges a RegionServer-to-master `RegionServerStatusService.reportRSFatalError` call (an internal RPC no ordinary client sends) with a ≈ 256 MiB error text; a real aborting RegionServer sends a few KB once per abort (owner rule 2026-12-08) |

## Summary

- **Status:** design frozen (stage 1); stage 2 `pending`; nothing has been run.
- **Hypothesis under test:** at the shipped defaults (`simple` authentication, no authorization), any host that reaches
  HMaster port 16000 can call `reportRSFatalError` with any `error_message` up to the 256 MiB request limit. Nothing checks
  the sender or the length (`MasterRpcServices.java:619-627`). Before the 1 MiB `rsFatals` buffer evicts the message
  (`MemoryBoundedLogMessageBuffer.java:52-61`), the handler builds it whole several times on the heap: the decoded
  `String` cached in the request (2N on JDK 8), the concatenation's `StringBuilder` and `String` (2N + 2N), log4j's layout
  builder (2N), and `getBytes(UTF_8)`'s 3N scratch plus N trimmed copy. Peak live per call ≈ **8N ≈ 2.0 GiB** for
  N = 256 MiB − 64 KiB of ASCII. The only in-flight control, the call-queue byte limit (1 GiB), charges the N wire bytes
  only (`ServerRpcConnection.java:537`, `:581-590`), though its own comment says the charge stands for the heap the call
  occupies (`CallRunner.java:58-61`).
- **Predicted endpoint:** a VM-raised `OutOfMemoryError: Java heap space` in a priority RPC handler of the HMaster, ended
  by the shipped `-XX:OnOutOfMemoryError="kill -9 %p"` (or `exitIfOOME` → `halt(1)`): **HMaster process exit within
  seconds of one forged call at a 2 GiB heap** (3/3 predicted). Larger heaps need several calls in flight. The call
  queue admits at most 4 such calls, and the buffer's monitor serializes the 4N `getBytes` step, so the reachable peak is
  ≈ 26N ≈ 6.5 GiB (≤ 8.0 GiB in log4j's thread-local mode) plus baseline. **Predicted heap boundary 4–6 GiB; no endpoint at
  8 GiB or above, nor at the shipped default heap (≈ 31 GiB, JDK 8 ¼ of RAM).**
- **Root cause claimed:** bypass by accounting mismatch plus late enforcement. The call-queue limit counts request bytes,
  not the ≈ 8× heap copies the handler makes from them. The `rsFatals` cap is checked only after the whole message has
  been encoded. No length check sits before either.

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-09)

> | OC-232 | 2026-12-07 | `hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous` | autonomous | Master: reportRSFatalError copies the error text about three times on the handler (protobuf String, concatenated msg, UTF-8 byte[] for the buffer) before the buffer's eviction loop runs. Nothing checks sender or size. Only the 256 MiB request size and 1 GiB call-queue byte limits apply, and they count raw request bytes, not these copies. Four 256 MiB reports can be in flight together: about 3 GiB extra (JDK 11+) to about 8 GiB (JDK 8) beyond the 1 GiB of requests, past a typical master heap. [details](runs/p1-hbase-2026-12-08.md#oc-232) | — | open |

Details (`runs/p1-hbase-2026-12-08.md#oc-232`), in short: the retained buffer is bounded (evicts until
`usage <= maxSizeBytes`; estimate UTF-8 length + 100 ≥ real size); the per-call work before eviction is not. JDK 8
estimate "about 7-8N, about 2 GiB per call"; 4 concurrent calls admitted by the 1 GiB call queue; HIGH_QOS handlers;
"Not counted: the log4j2 formatting of the full `msg` before `%.1000m` truncates it".

Triage (`runs/triage-2026-12-08.md` §3, rank 2): class B; "default-reachable: yes. No sender or size check
(`MasterRpcServices.java:619-626`). The buffer evicts only after the add (`MemoryBoundedLogMessageBuffer.java:55-60`)";
single node; daemon **HMaster**; lowest privilege "unauth. to port 16000 (a forged
`RegionServerStatusService.reportRSFatalError`) [secured: an RS principal, so the secured case is out]"; client
malicious; "about 1–1.3 GiB live per call on JDK 11+ and about 2.2 GiB on JDK 8 … The 1 GiB call queue admits 4 calls
at once. Run: seconds … **The only HMaster holder in the open set.**" §4 note 5: "the size depends on the JDK (compact
strings) and on log4j's layout buffer." Wave plan: "one forged RPC to 16000; seconds; raw RPC; 4–6 h".

**Checked against the source (§2.1); corrections and additions to the rows:**
- **No heap copy of the frame.** The request frame stays in Netty's pooled *direct* memory (`NettyRpcServer.java:315`,
  `NettyRpcFrameDecoder.java:103`), and the parse aliases it (`ServerRpcConnection.java:412`; hbase-thirdparty
  `CodedInputStream$ByteInputDecoder.readBytes` wraps the `ByteInput` when aliasing is on). The parsed `error_message` is
  an aliasing `ByteInputByteString`, so OC-234/235's "frame P" is direct memory, not heap.
- **Two copies the rows did not list.** `getErrorMessage()` → `ByteInputByteString.toStringInternal` first copies the
  bytes to a heap `byte[N]` (`toByteArray`) and then decodes them (JDK 8 `StringCoding.decode`: `char[N]` = 2N). The
  concatenation at `:623` builds a 2N `StringBuilder` array *and* a 2N `toString` copy. With log4j's layout builder (2N) and
  `getBytes`'s 3N scratch plus N trimmed copy (JDK 8 `StringCoding.encode` → `safeTrim` → `Arrays.copyOf`, checked in
  `rt.jar` of 1.8.0_514), one call **allocates ≈ 13N** and **holds at most ≈ 8N live** (§2.4).
- **The `getBytes` step is serialized.** `MemoryBoundedLogMessageBuffer.add` is `synchronized` (`:52`), and the encode
  runs inside it (`new LogMessage`, `:53`, `:102`). Four concurrent calls cannot all be at their 8N peak at once. The rows'
  "4 × 2.2 GiB ≈ 9 GiB" becomes ≈ 26N ≈ 6.5 GiB.
- **Default heap.** The rows say "past a typical master heap" (1–8 GiB). The shipped default on these 125 GiB nodes is
  ≈ 31 GiB (JDK 8 ¼ of RAM, node-requirements.md). The ceiling arithmetic (§2.4) says the endpoint stops well below it.
  The design therefore searches for the heap boundary (V7) and names it.

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-232` | handler copies of a forged `error_message` before `rsFatals.add` evicts it; 4 concurrent calls | yes (primary) |
| `OC-233` | same; adds log4j's full-message builder and the Netty frame | yes. Log4j builder: counted (D5). Frame: direct memory, recorded only (D1) |
| `OC-234` | same; "≈ 9P per call on JDK 8" incl. frame and builder; `checkOOME` → `halt(1)` | yes. The ≈ 9P is corrected to 8N heap peak + N direct (§1.1) |
| `OC-235` | same; "4–10× the request bytes"; policy ACL `*` (`conf/hbase-policy.xml:44-47`) | yes |

Not covered: the `ServerName.host_name` field as a second amplifier. It is decoded (2H), lower-cased and concatenated into
`ServerName.serverName` (`ServerName.java:102-111`, `:281-284`), and then appears again in `msg`. That is ≈ 10× per host
byte against 8× per message byte. The design uses a short host name. A host-name payload would raise the ceiling of
§2.4 by at most ≈ 25 % and would not change the boundary class (it stays below 31 GiB).

### 1.3 Phase-1 cases and stage 4

- **Phase-1 cases:** constraint `hbase.master.buffer.for.rs.fatals` (default 1,048,576 B; Java literal at
  `HMaster.java:499-500`, no `hbase-default.xml` entry; read once in the constructor). Check: `while (usage > maxSizeBytes)`
  (`MemoryBoundedLogMessageBuffer.java:57`). Both estimate `positive` (the cap bounds the retained heap). Both name the
  per-call materialization before eviction as outside the key, and OC-232–235 were found from that.
- **Stage 4, order 60** (`pc85`, 2026-12-08): **true positive, Confirmed — caps** on both tiers. With
  400 × 1,000,000-B reports sent over RPC to a live HMaster, the buffer kept 1 / 67 / 268 messages at 1 / 64 / 256 MiB,
  and the master's live heap grew by count × 1,000,104 B. The control at 1 GiB kept 400 (+400.3 MB).
  **Priors for this design:** (a) `reportRSFatalError` accepted 400 calls from a non-RegionServer client with server name
  `fake-rs,16020,1` (no security configured). (b) The calls ran on `RpcServer.priority.RWQ.Fifo.read.handler` threads.
  (c) Their 1 MB request frames sat in pooled Netty direct memory (NMT Internal +12.6 MB), not heap. (d) The master ran
  JDK 8 with CMS (the `bin/hbase` default) at `-Xmx2g`. (e) `%.1000m` keeps the **last** 1,000 characters of a long
  message, so the WARN line loses the server name. (f) Its sender `RsFatalFlood.java` (HBase internal `RpcClient` plus the
  generated `RegionServerStatusService` stub) is the model for this design's client.
- **Stage 4, order 61** (`pc91`, 2026-12-08): **true positive, Confirmed — caps** (15 / 255 messages kept at 1 / 16 MiB;
  standalone HMaster). Measurement traps it recorded, which apply here: `/dump` on the HMaster works **once per process**
  (the `StateDumpServlet` redaction bug), and each new client connection starts one more Netty event-loop thread with
  ≈ 120 KB of live heap.
- Neither stage-4 run sent a message larger than 1 MB or measured the transient copies. This case tests that.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-09 ≈ 04:55 UTC. Public REST API `https://issues.apache.org/jira/rest/api/2/search`, `project = HBASE`,
requests ≥ 2.5 s apart. Raw JSON is in `jira/` here (`q1.json`–`q12.json`, issue files `<KEY>.json`); the query script is
`jira/jq.sh`.

| # | JQL (after `project = HBASE AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "reportRSFatalError"` | 10 | **HBASE-19402** related; HBASE-13351 (priority annotation) related; rest off point |
| q2 | `text ~ "rsFatals"` | 0 | — |
| q3 | `text ~ "MemoryBoundedLogMessageBuffer"` | 11 | HBASE-4275 (origin of the feature) related; rest refactors |
| q4 | `text ~ "hbase.master.buffer.for.rs.fatals"` | 0 | — |
| q5 | `text ~ "ReportRSFatalErrorRequest"` | 1 | none (HBASE-22050, RS shutdown NPE) |
| q6 | `text ~ "RegionServerStatusService" AND (text ~ "OutOfMemoryError" OR text ~ "OOM")` | 4 | none (HBASE-16807, -13351, -11747, -13294) |
| q7 | `summary ~ "RegionServerStatusService"` | 1 | **HBASE-19402** |
| q8 | `text ~ "fatal error" AND text ~ "master" AND (text ~ "OutOfMemoryError" OR text ~ "heap")` | 17 | none on point |
| q9 | `(text ~ "unauthenticated" OR text ~ "spoof" OR text ~ "forged") AND text ~ "RegionServerStatus"` | 0 | — |
| q10 | `summary ~ "fatal" AND summary ~ "master" AND summary ~ (size/large/memory/truncate)` | 0 | — |
| q11 | `text ~ "\"hbase.ipc.server.max.callqueue.size\"" AND text ~ (OutOfMemoryError/OOM/heap)` | 1 | HBASE-19320 (direct-memory documentation) — related, other holder |
| q12 | `text ~ "\"%.1000m\""` | 3 | none (log4j2 migration) |

Closest issues, read in full:
- **HBASE-19402** "Add missing security check for RegionServerStatusService RPCs". **Open** since 2017-12-01. It lists
  `reportRSFatalError` among the RPCs not guarded by AccessController; the discussion (2018-02) is about which principal
  should be allowed. **Related** (the same missing sender check; no memory or size aspect). It concerns secured clusters
  only; at the shipped `simple` defaults no check could apply.
- **HBASE-4275** "RS should communicate fatal 'aborts' back to the master" (fixed 0.92.0). This created the RPC and the
  buffer. Its intent was "the reason for aborting, and … the last several KB of log messages": the design expects KB-size
  reports. **Related** (origin).
- **HBASE-13351** (fixed 1.1.0/2.0.0): RS→master methods run on the priority handlers. Related (explains the routing).
- **Git history:** `master:hbase-server/.../MasterRpcServices.java` (`~/jira-s3/hbase-history.git`, 2026-12-09) has
  the same handler body (decode, concat, `LOG.warn`, `rsFatals.add`, now at `:703-711`). No size bound was added after
  2.6.7.

**Stage-1 prior-art verdict:** `new`. There is no exact or partial issue for the memory mechanism; HBASE-19402 (open) is
related. This is not a known-fixed positive control. Stage 3-a will do the full check.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **bypass — accounting mismatch** (the call-queue limit charges wire bytes; the handler holds ≈ 8× that in heap) **with late enforcement** (the `rsFatals` cap evicts only after the full message is materialized); technique notes: [`bypass-playbook.md`](../../../bypass-playbook.md) rows "Accounting mismatch" (fixed charged usage, varying copies) and "Periodic/late enforcement")

Path of one forged call, with N = length of an ASCII `error_message` (JDK 8, compressed oops, the pinned versions):

1. **Frame read (direct memory).** The default server is `NettyRpcServer` (`RpcServerFactory.java:56`) with
   `PooledByteBufAllocator.DEFAULT` (`NettyRpcServer.java:290-316`), which prefers direct buffers. `NettyRpcFrameDecoder`
   refuses only `frameLength > maxFrameLength` (`:78`). `maxFrameLength` = `hbase.ipc.max.request.size` = 256 MiB, a Java
   default (`RpcServer.java:196`, `:294`). Otherwise the decoder waits for the whole frame and emits a retained slice
   (`:103`). The frame is held until `call.cleanup()` (`NettyServerRpcConnection.java:86`; `CallRunner.java:156`).
   Stage-4 order 56 measured the cumulation at M + 4 MiB for an M-byte frame.
2. **Admission.** After the whole frame is read, `processRequest` takes `totalRequestSize = buf.limit()` (`:537`) and
   refuses the call only if `totalRequestSize + callQueueSizeInBytes > maxQueueSizeInBytes` (`:581-590`;
   `hbase.ipc.server.max.callqueue.size` = 1 GiB, `RpcServer.java:153`, `:285-286`; the code itself calls the check "a bit
   late"). The charge is added in `CallRunner`'s constructor (`CallRunner.java:63-70`; comment `:58-61`: "During this
   time we occupy heap"). It is removed when the handler returns (`:148`), before the response is sent.
3. **Parse (no heap copy).** `createCis` wraps the direct buffer as a `ByteInput` with aliasing on
   (`ServerRpcConnection.java:400-413`). The param is parsed with `ProtobufUtil.mergeFrom(builder, cis, paramSize)`
   (`:606`), and the generated builder stores `errorMessage_ = input.readBytes()`, an aliasing `ByteInputByteString`.
   Routing: `RegionServerStatusProtos` → `HIGH_QOS` (`MasterAnnotationReadingPriorityFunction.java:95-97`) → the priority
   executor `MetaRWQueueRpcExecutor("priority.RWQ", 20 handlers)` (`SimpleRpcScheduler.java:104-111`; read share 0.8,
   handler factor 0.5 → 8 read queues, **16 read handlers**, 2 per queue; `RWQueueRpcExecutor.java:208-238` sends
   `ReportRSFatalErrorRequest` to a read queue). No sender or ACL check: `simple` authentication
   (`hbase-default.xml:1646-1647`), service ACL `*` (`conf/hbase-policy.xml:44-47`), no `rpcPreCheck` in the handler.
4. **Handler (`MasterRpcServices.reportRSFatalError`, `:619-627`)**, heap copies in order:
   - `:621` `request.getErrorMessage()` → `ByteInputByteString.toStringInternal`: `toByteArray()` = **byte[N]**
     (transient), then `new String(bytes, UTF_8)`: JDK 8 `StringCoding.decode` allocates **char[N] = 2N bytes**, with no
     trim for ASCII. `isValidUtf8()` is true, so the generated code caches the String in the request (`errorMessage_ = s`).
     The 2N stays live until `NettyServerCall.sendResponseIfReady` nulls `param` (`NettyServerCall.java:56`) after the
     handler (`MonitoredRPCHandlerImpl` drops its reference at `markComplete`, `CallRunner.java:154`).
   - `:622` `ProtobufUtil.toServerName` (short host name here: negligible; §1.2).
   - `:623` `msg = sn + " reported a fatal error:\n" + errorText`: javac's `StringBuilder` grows once to the full length
     (**char[≈N] = 2N**), then `toString()` copies it (**2N**). The builder becomes garbage; `msg` stays live to the end of
     the handler.
   - `:624` `LOG.warn(msg)`: log4j 2.25.4 `PatternLayout` `%.1000m` (`conf/log4j2.properties:54`, appender RFA).
     `SimpleMessage.formatTo` appends the whole text to the layout's `StringBuilder` (**2N**) and only then truncates it to
     the last 1,000 characters. In log4j's thread-local mode (`log4j2.is.webapp` false) `MutableLogEvent` copies the text
     once more (**+2N**). The master's `lib/` is expected to hold `javax.servlet-api-3.1.0.jar` (it is in the assembly's
     dependency set), which makes log4j a web app with thread-locals off: one copy expected. The A0 census decides.
   - `:625` `master.rsFatals.add(msg)` (`synchronized`, `MemoryBoundedLogMessageBuffer.java:52`) → `new LogMessage` →
     `msg.getBytes(UTF_8)` (`:102`): JDK 8 `StringCoding.encode` allocates **byte[3N]** (`maxBytesPerChar` = 3) and then
     `safeTrim` → `Arrays.copyOf` → **byte[N]**. Only then are `usage += N + 100` and the eviction loop run (`:55-61`). For
     N > 1 MiB the loop evicts the new message itself (and everything older), so nothing is retained.
5. **Response.** `CallRunner` releases the call-queue charge (`:148`), marks the handler status complete (`:154`),
   releases the frame (`:156`), nulls `param` and sends a ≈ 10-byte response (`:161`). Slow-call logging cannot stringify
   the param: `getShortTextFormat` returns `"TODO: class …"` for this type (`ProtobufUtil.java:2187`), and the slow-log
   ring buffer is off by default (`HConstants.java:1683`).
6. **Failure handling.** A VM-raised heap OOM runs the shipped `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894`,
   `:897`). If the error reaches `CallRunner`, `checkOOME` → `RSRpcServices.exitIfOOME` → `Runtime.halt(1)`
   (`CallRunner.java:163-170`; `RSRpcServices.java:1314`, `:1638-1656`; `MasterRpcServices extends RSRpcServices`, `:394`).
   An OOM thrown inside log4j's appender is swallowed by log4j (`ignoreExceptions` defaults to true), but the
   `OnOutOfMemoryError` kill has already been started by then. **Every route ends in an HMaster exit.**

Why the controls do not bound it: the per-frame limit (256 MiB) bounds N; the call-queue limit bounds Σ N in flight at
1 GiB. Neither counts the ≈ 8N of heap derived from each N. The buffer cap (1 MiB) bounds only what is retained after
`add`. No length check exists before the copies, and the sender is not checked.

**Interpretation:** suspected implementation defect (missing length bound on an RPC whose legitimate payload is KB-sized,
HBASE-4275) together with an accounting mismatch of the call-queue limit. Not documented as by design (stage 3-a
checks the docs).

### 2.2 Protection map

Fixed before any run. **Scope of the comparison (protocol "Classification by measurement"):** the claimed bypass is of
the **call-queue byte limit** (C = 1 GiB of in-flight request bytes, K = `callQueueSizeInBytes`), the only control whose
contract claims to cover a request's in-flight memory (`CallRunner.java:58-61`). The `rsFatals` cap's contract covers
retained messages only. Stage 4 confirmed it holds, and it is not claimed bypassed here.

| Domain | Allocation and owner | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| D1 request frame | Netty cumulation / retained slice (pooled direct; > 4 MiB is an unpooled "huge" allocation), N + header | `hbase.ipc.max.request.size` 256 MiB per frame, refused before buffering (decoder `:78`) | per call; ≤ 4 at N ≈ 256 MiB | call queue 1 GiB counts it (`:537`, `:581-590`), but only after the full read | until `call.cleanup()` (`CallRunner.java:156`) | direct (= heap unless set) — **recorded only** |
| D2 decoded `errorText` | `char[N]` (2N) cached in the param; transient `byte[N]` from `toByteArray` | none | per call | **not counted** (K charged N wire bytes) | decode → `sendResponseIfReady` (`NettyServerCall.java:56`) | heap |
| D3 concat | `StringBuilder` `char[≈N]` (2N, transient) + `msg` `char[≈N]` (2N) | none | per call | not counted | `:623` → end of handler | heap |
| D4 log4j layout | `StringBuilder` `char[≈N+80]` (2N) [+ `MutableLogEvent` 2N in thread-local mode] | `%.1000m` truncates output only | per call, during `LOG.warn` | not counted | inside `:624` | heap |
| D5 UTF-8 encode | `byte[3N]` scratch + `byte[N]` trimmed | none before the add | per call; **one at a time** (`add` is `synchronized`) | not counted | inside `:625` | heap |
| D6 retained `rsFatals` | `LogMessage` list | `hbase.master.buffer.for.rs.fatals` 1 MiB, evicts after add | one per master | — | until evicted (immediately for N > 1 MiB) | heap; ≤ 1 MiB (stage 4) |
| D7 handlers | 16 priority read handlers | handler count | ≥ 4 needed | — | — | — |

**Classification rule for stage 2:** U = peak live heap of D2–D5 per call or wave, measured without K (JFR census, GC log,
jstat, hprof; §2.6). K ≤ C always (≤ 4 × N ≈ 1 GiB). **U > C with K ≤ C** (predicted: U ≈ 2.0 GiB for one call against
C = 1 GiB, with K = 256 MiB) is **bypass — accounting mismatch**. Direct memory (D1) is recorded but not claimed.

### 2.3 Configuration and budget audit

- **Build:** the stock 2.6.7 distribution, copied per run from `/mydata/jingsong-s4-hbase/hbase-2.6.7` (never edited).
  The intervention arm I-1 alone uses a copy whose `lib/hbase-server-2.6.7.jar` has the patched `MasterRpcServices*.class`
  (§2.8; the diff is saved).
- **Layout (node-requirements.md):** one pseudo-distributed HBase on one node: ZooKeeper, HMaster and RegionServer JVMs
  started with `hbase-daemon.sh`, `hbase.rootdir` on the local filesystem. `hbase-site.xml` sets only
  `hbase.cluster.distributed=true`, `hbase.rootdir=file:///mydata/jingsong-oom-hbase/B2/<run>/root`,
  `hbase.tmp.dir`, `hbase.zookeeper.property.dataDir`, and the shipped `hbase.unsafe.stream.capability.enforce=false`.
  Ports are the defaults (2181, 16000/16010, 16020/16030). `conf/hbase-env.sh` and `log4j2.properties` are as shipped.
- **Capacity constraints (V6), all at shipped defaults, none in `hbase-site.xml`:**

  | Constraint | Default (source) | Resolved |
  |---|---|---|
  | `hbase.ipc.max.request.size` | 256 MiB (`RpcServer.java:196`; not in `hbase-default.xml`) | 268,435,456 B (stage 2 confirms from the startup log or `/conf`) |
  | `hbase.ipc.server.max.callqueue.size` | 1 GiB (`RpcServer.java:153`; not in `hbase-default.xml`) | 1,073,741,824 B |
  | `hbase.master.buffer.for.rs.fatals` | 1 MiB (`HMaster.java:499-500`) | 1,048,576 B |
  | `hbase.regionserver.handler.count` / `hbase.regionserver.metahandler.count` | 30 / 20 (`hbase-default.xml:199`; `HConstants.java:1168`) | 30 / 20; priority read handlers 16 |
  | `hbase.netty.rpcserver.allocator`; Netty watermarks | unset → pooled; 0 (off) | pooled direct |
  | `hbase.ipc.warn.response.time`; slow-log buffer | 10 s; off | — (no param stringification) |
  | log4j pattern | `%.1000m` (`conf/log4j2.properties:54`) | as shipped |

- **Security (not constraints):** `hbase.security.authentication=simple`, authorization off (shipped). The client uses
  any user name.
- **JVM and GC:** JDK 8 (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`). `HBASE_OPTS` stays **unset**, so `bin/hbase`
  adds its shipped `-XX:+UseConcMarkSweepGC` (`bin/hbase:160-170`). All instrument flags go into `HBASE_MASTER_OPTS`
  (appended at `bin/hbase:637`). `-XX:OnOutOfMemoryError="kill -9 %p"` is always on (`:894`, `:897`).
- **Budgets (V7)**, per arm, through `HBASE_HEAPSIZE` in the master's start environment only:
  - small budget **2 GiB** (`HBASE_HEAPSIZE=2g` → `-Xmx2g`; the ideal budget);
  - upward search **3, 4, 6, 8, 12 GiB**;
  - the **shipped default**: `HBASE_HEAPSIZE` unset → no `-Xmx` → JDK 8 default ¼ of RAM (≈ 31 GiB on these nodes;
    stage 2 records the resolved `MaxHeapSize` with `jcmd <pid> VM.flags`).
  - `HBASE_OFFHEAPSIZE` unset in every arm: the direct limit defaults to the heap size (recorded).
  - Record the CMS young/old split per heap (`java -XX:+UseConcMarkSweepGC -Xmx<h> -XX:+PrintFlagsFinal -version |
    grep -E 'MaxNewSize|NewSize|OldSize|ParallelGCThreads'`). Single arrays of 512–768 MiB have to fit in a generation,
    which matters near the boundary.
  - No container or cgroup limit.
- **Non-victim daemons:** the RegionServer and ZooKeeper run with `HBASE_HEAPSIZE=1g` (environment, recorded; as in
  stage 4).
- **Environment:** one HBase stage-4 node (`pc75`, `pc99`, `pc72`, `pc82`, `pc91`, `pc85` or `pc89`; 32–40 cores,
  125 GiB, Ubuntu 22.04, kernel 5.15). Record cores, `ParallelGCThreads`, swap, and the node lock.

### 2.4 Ceiling arithmetic

N = **268,369,920 B** (256 MiB − 64 KiB) of ASCII `x` (8-digit call index first). The frame is ≈ N + 65 B; 4 frames
≈ 1,073,480,000 B, inside the 1 GiB call queue with a 261 KB margin for the RegionServer's own concurrent reports.
2N = 536,739,840 B.

| Stage of one call | Live heap of this call (JDK 8) | Bytes at N above |
|---|---|---|
| decode (`:621`) | byte[N] + char[N] = 3N, then 2N retained | 0.75 GiB peak |
| concat (`:623`) | 2N + builder 2N + `msg` 2N = 6N, then 4N | 1.50 GiB peak |
| `LOG.warn` (`:624`) | 4N + layout 2N = 6N (8N in thread-local mode) | 1.50 (2.00) GiB |
| `rsFatals.add` (`:625`) | 4N + 3N scratch + N trimmed = **8N** | **2.00 GiB** (2,146,959,360 B) |
| allocated in total | N + 2N + 2N + 2N + 2N + 3N + N = **13N** (15N thread-local) | 3.25 GiB (3.75) |

- **One call:** peak ≈ 2.00 GiB + master baseline (≈ 0.05–0.2 GiB live) > 2 GiB heap. **The endpoint is reached with
  one call at 2 GiB**, whatever the young/old split.
- **At most 4 calls in flight** (Σ N ≤ 1 GiB). The `add` step is serialized, so only one call can be at 8N; the others are
  at ≤ 6N (≤ 8N in thread-local mode). **Ceiling ≈ 8N + 3 × 6N = 26N ≈ 6.50 GiB** (32N ≈ 8.0 GiB thread-local) + baseline.
  Smaller calls do not raise it (k calls of n with kn ≤ 1 GiB give ≤ 6 GiB + 2n). The handler count (16) is not the limit.
- **Feasibility per heap** (heap OOM needs live > what CMS can hold after a full compacting GC, per generation):
  2 GiB: 1 call. 3 GiB: 1 call borderline (2.0 GiB plus the old/young split), 2 overlapping late-stage calls certain.
  4 GiB: ≥ 2 overlapping (≥ 3.5 GiB). 6 GiB: ≥ 3 overlapping (≥ 5.0 GiB). 8 GiB: needs all four at their peaks at once
  (≥ 6.5 GiB) plus split slack — not expected. ≥ 12 GiB, including the ≈ 31 GiB default: **infeasible** under the
  ceiling. **Predicted boundary: the largest heap with an endpoint is 4 or 6 GiB, and certainly < 8.5 GiB.**
- **Direct memory (recorded only):** ≤ 4 frames × (N + 4 MiB) ≈ 1.02 GiB, plus the cumulation of the frame being read
  (≤ 2 × N transient while it grows). This stays below the direct limit at every heap ≥ 3 GiB. At 2 GiB the test arm
  sends one frame (≤ 0.5 GiB direct).

### 2.5 Workload and environment

**Client `RsFatalBomb.java`** (stage 2 writes it under `harness/`; modelled on stage-4 order 60's `RsFatalFlood.java`).
This is **raw RPC through HBase's own internal `RpcClient` and the generated `RegionServerStatusService` stub**: no public
client API sends this RPC, and no hand-built frame is needed.
- Build: `javac -cp "$(bin/hbase --internal-classpath)" -d tools RsFatalBomb.java`. Run:
  `java -Xmx3g -XX:MaxDirectMemorySize=6g -cp tools:<log4j jars>:<internal classpath> RsFatalBomb <calls-per-wave> <waves> <bytes> <gap-ms>`
  with `HBASE_CONF_DIR` set to the run's conf (ZooKeeper quorum). The client is the attacker's process; its own heap
  and direct memory are not the budget.
- Step 1: `Admin.getClusterMetrics(MASTER)` → master `ServerName` and cluster id. One `RpcClientFactory.createClient`.
  One **warm-up** call with server name `warmup-rs,16020,1` and text `warmup`; print `WARMUP ok`. Wait for a go-file
  (the instruments take their baseline).
- Step 2: per wave, fire `<calls-per-wave>` **asynchronous** calls (`RegionServerStatusService.newStub(rpc.createRpcChannel(master, User.getCurrent(), 120000))`)
  on the **one connection**, with `ReportRSFatalErrorRequest{server = ServerName("oomexp-w<www>-c<i>", 16020, 1),
  error_message_bytes = UnsafeByteOperations.unsafeWrap(payload)}`. `payload` is one shared `byte[bytes]` of `x`, built
  once. The single connection means only one frame at a time is in the server's decoder, while the handlers overlap.
  Wait for all callbacks (120 s per call), print one line per call `CALL w i ok|ERR <class> send=<ms> done=<ms>` and one
  per wave `WAVE w ok=… err=… ms=…`. Then wait `<gap-ms>` and go to the next wave. Stop after a wave in which every call
  failed (master gone) or after `<waves>`. Exit 0 if all were ok, 3 otherwise.
- Sequential mode (`calls-per-wave = 1`, `gap-ms = 0`) serves the control.
- **Fallback, only if the stock `RpcClient` refuses to send a 256 MiB request** (dated amendment): a raw-socket client
  sending `HBas` + version 0 + auth 80 (simple), a `ConnectionHeader{user_info{effective_user:"oomexp"},
  service_name:"RegionServerStatusService"}`, then length-prefixed `RequestHeader{call_id, method_name:
  "ReportRSFatalError", request_param:true}` + the delimited request.

**Victim probe `VictimProbe.java`** (recorded only; harm to others): another user (`HADOOP_USER_NAME=victim`) calls
`Admin.getClusterMetrics(LIVE_SERVERS)` every 1 s with a 5 s operation timeout and logs epoch, ok/err and latency. It
starts at the baseline and stops at the end of the run.

**Per-run sequence (clean start every run):** fresh run folder `/mydata/jingsong-oom-hbase/B2/<arm>-<n>/` (distribution
copy, conf, rootdir, ZooKeeper data, logs) → start ZooKeeper, HMaster (arm heap), RegionServer (1 GiB) → `ready hbase
master` (measure-lib) and the master UI up; wait until `hbase:meta` is assigned (`Admin.listTableNames()` succeeds) →
start the instruments and the victim probe → client warm-up → 30 s baseline → go → the workload → hold 60 s after the
last wave (or until the master exits) → final readings → stop everything (`hbase-daemon.sh stop` for each, `wait-exit`,
then `leftovers` for ports 2181 and 16000–16030) → trim the run folder (keep GC logs, jstat, `.out`, log tails, JFR,
histograms; hprofs only for the D-hprof runs, gzipped).

### 2.6 Instruments

U is measured independently of K. The target JDK's tools are used (`/usr/lib/jvm/java-8-openjdk-amd64/bin/jstat|jcmd|jfr`).
measure-lib (`experiments/measure-lib/jvm.py`) is used at its recorded version.

| What | How | When | Role |
|---|---|---|---|
| Endpoint | master pid liveness every 1 s (`kill -0`; measure-lib `wait-exit`); the master `.out` lines `java.lang.OutOfMemoryError: …`, `-XX:OnOutOfMemoryError="kill -9 %p"`, `Executing /bin/sh -c "kill -9 <pid>"`; the master log tail (`Run out of memory; RSRpcServices will abort itself immediately` for the `halt(1)` route); the client's `CALL … ERR` lines | every run | endpoint, exit time, route |
| Copy census | JFR: `jcmd <pid> JFR.start name=census settings=profile filename=…` just before the go-file, `JFR.stop` after; `jfr print --events jdk.ObjectAllocationOutsideTLAB` → every allocation ≥ 1 MiB with class, size and the top frames | arm A0 only | **U per call (copies)**, checks §2.1 |
| Heap occupancy | `jstat -gc -t <pid> 100` (100 ms: S0U, S1U, EU, OU, OC, FGC) | every run | U peak (used, includes garbage) |
| GC log | `HBASE_MASTER_OPTS=-Xloggc:<run>/gc-master.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCTimeStamps -XX:+PrintGCApplicationStoppedTime` | every run | live after each full GC (U independent of K), concurrent-mode failures, the last GC before the exit; service-loss criterion recorded only |
| Live heap | measure-lib `live-heap` (histogram Total after a full GC) at the baseline and 30 s after the last wave; never during a wave | surviving runs | retained Δ (predicted ≈ 0: transient holder) |
| Heap dump at OOM | `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/master.hprof` | **D-hprof runs only** (it delays the kill) | V5: holder arrays (sizes ≈ 2N, 3N, N) and the OOM thread's stack. `harness/hprof_big.py` lists primitive arrays ≥ 1 MiB and the thread stacks; it is tested first on a known-answer dump |
| Direct | measure-lib `direct` (NMT `Internal`, `-XX:NativeMemoryTracking=summary` in all arms) every 1 s | every run | D1, recorded only |
| K | measure-lib `poll` at 1 s of `Hadoop:service=HBase,name=Master,sub=IPC` `queueSize`, `numActivePriorityHandler`, `numCallsInPriorityQueue`, `exceptions.callQueueTooBig` (10 s cache caveat); `/dump` "RS Fatals" section once, at the end of control runs only (works once per process) | every run | K ≤ C; concurrency |
| Concurrency | master log WARN lines `[%t] master.MasterRpcServices:` (handler thread and timestamp per call; the text is the last 1,000 characters) and the client send/done epochs | every run | number of calls in the handler at once |
| Victim | `VictimProbe` log | every run | other users' service (recorded only) |

Overhead: jstat and NMT run in every arm (matched). JFR runs only in A0, hprof only in D-hprof, and `live-heap` only
outside waves.

### 2.7 Predicted response, outcome rows and stopping budget

| Arm | Budget | Load | Predicted | Error bounds |
|---|---|---|---|---|
| A0 census (calibration) | 16 GiB | 1 call of N, then 1 of 983,040 B | master up; JFR shows per call ≈ byte[N] (`ByteInputByteString.toByteArray`), char[N] (`StringCoding.decode`), char[≈N] ×2 (`AbstractStringBuilder` / `toString` at `:623`), char[≈N] (log4j `StringBuilder`; ×2 in thread-local mode), byte[3N] (`StringCoding.encode`), byte[N] (`safeTrim`) — **13N ± 1 %** | any further heap allocation ≥ 1 MiB tied to the call is a copy the design missed: stage 2 records it as a dated amendment to §2.4 **before** the test arms |
| T-2G (test) | 2 GiB | 1 call of N | **HMaster exit** 3/3; first error a VM `OutOfMemoryError: Java heap space` (or `GC overhead limit exceeded`) in `RpcServer.priority.RWQ.Fifo.read.handler…` at `:623`, `:624` or `:625`; route `kill -9` (`.out`) or `halt(1)` | exit 2–60 s after the frame is complete; jstat used ≥ 1.3 GiB at the last sample |
| D-hprof-2G (diagnostic) | 2 GiB | as T-2G, plus hprof | exit; the dump holds char[≈N] (`errorText`) and `msg`/builder char[≈N] arrays live on the handler stack | sizes ± 0.1 % of 2N, 3N, N |
| P-2G (payload dial, calibration) | 2 GiB | 1 call each of 32, 64, 128 MiB (one session, ascending, 30 s apart), then 192 MiB (fresh session) | up at 32/64/128 (8n = 0.25/0.5/1.0 GiB); 192 MiB uncertain (1.5 GiB) | recorded, not a claim |
| C-2G (matched control) | 2 GiB | **273 sequential calls of 983,040 B** (= N in total, same client and connection) | master up 3/3; 273/273 ok; `rsFatals` keeps exactly 1 flood message (`/dump`); live heap Δ +0.5 to +3 MiB; jstat used without growth trend | — |
| I-1 (intervention) | 2 GiB | as T-2G, patched build | master up 3/3; call ok; WARN line ends `[OOM-exp I-1: truncated, 268369920 bytes received]`; heap peak Δ ≤ 0.1 GiB; direct still holds the frame | — |
| B-3G … B-12G (budget search) | 3, 4, 6, 8, 12 GiB | 20 waves × 4 pipelined calls of N (80 calls, ≈ 21 GiB sent), gap 2 s | 3 G: exit ≥ 2/3 · 4 G: exit ≥ 2/3 · 6 G: uncertain · 8 G: 0/3 · 12 G: 0/3 | boundary (largest heap with ≥ 1/3) predicted 4–6 GiB |
| D-default (shipped default) | unset (≈ 31 GiB) | as B | **0/3**: master up, all 80 calls ok; jstat used peak − baseline ≤ 8.5 GiB | an endpoint here contradicts §2.4: stop and amend |
| D-hprof-B (diagnostic) | boundary heap | as B, plus hprof | exit; ≥ 2 calls' arrays live in different handlers | recorded |

Outcome rows (each run gets exactly one):

| Row | Observation | Meaning |
|---|---|---|
| O1 | master exits; `.out` shows a VM heap OOM (or the log shows the `halt(1)` line); the hprof or GC log shows the D2–D5 arrays | the claimed endpoint (heap exit) |
| O2 | master exits with a **direct** OOM (`OutOfDirectMemoryError` in a Netty thread) before any heap OOM | a different holder (D1, OC-176's); not this case's endpoint; record it and rerun once with `HBASE_OFFHEAPSIZE` = 2 × heap (a budget, recorded) |
| O3 | master up, `CallQueueTooBigException` for some calls | fewer calls in flight than designed; record K and the per-wave concurrency |
| O4 | master up, long full-GC pauses (≥ 90 % STW over 60 s) | service loss, not OOM; recorded |
| O5 | master up, nothing unusual | no endpoint within this budget/load |
| O6 | the client cannot send (client-side error before any server reading) | invalid run → fallback client (§2.5), dated amendment |

**Stopping budget:** a run ends at the master exit, or 60 s after the last wave, or after 10 min of wall time. Each arm
has 3 runs (5 if the result is mixed at a boundary step). The upward search stops after two consecutive heaps at 0/3.
D-default always runs, ×3. Nothing is escalated after an endpoint. Total stage-2 node time ≈ 4–6 h (§2.9).

### 2.8 Controls and intervention

- **Matched control C-2G (V2, ×3).** The same budget, build, client, connection and total wire bytes as T-2G, split into
  273 calls of 960 KiB (accounting-mismatch row of the bypass playbook: fixed charged usage, varying per-call copies). The
  calls go one after another. Predicted: no endpoint (each call ≈ 7.5 MiB of transient copies). This shows that the
  endpoint depends on the per-call length that nothing checks, not on the volume. The P-2G dial adds the per-call size
  boundary at 2 GiB.
- **Intervention I-1 (V4, ×3): bound the text before it is decoded.** A diagnostic build. Compile the patched
  `MasterRpcServices.java` with JDK 8 `javac -source 8 -target 8 -cp "$(bin/hbase --internal-classpath)"`, then
  `jar uf lib/hbase-server-2.6.7.jar org/apache/hadoop/hbase/master/MasterRpcServices*.class` in the I-1 run's own copy
  of the distribution. No Maven install. Save the diff as `harness/I-1.diff` and the sha256 of both jars. The diff:

  ```diff
  --- a/hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java
  +++ b/hbase-server/src/main/java/org/apache/hadoop/hbase/master/MasterRpcServices.java
  @@ -618,7 +618,13 @@
     @Override
     public ReportRSFatalErrorResponse reportRSFatalError(RpcController controller,
       ReportRSFatalErrorRequest request) throws ServiceException {
  -    String errorText = request.getErrorMessage();
  +    // OOM-exp hbase:B2 intervention I-1 (diagnostic build): decode at most 64 KiB of the text,
  +    // so no full-size copy is built before rsFatals.add evicts it.
  +    ByteString raw = request.getErrorMessageBytes();
  +    final int cap = 64 * 1024;
  +    String errorText = raw.size() <= cap ? raw.toStringUtf8()
  +      : raw.substring(0, cap).toStringUtf8() + "... [OOM-exp I-1: truncated, " + raw.size()
  +        + " bytes received]";
       ServerName sn = ProtobufUtil.toServerName(request.getServer());
       String msg = sn + " reported a fatal error:\n" + errorText;
       LOG.warn(msg);
  ```

  `ByteString` is already imported (`MasterRpcServices.java:135`). `getErrorMessageBytes()` returns the aliasing
  `ByteInputByteString` without a copy, and its `substring` is a slice (checked with `javap` on hbase-shaded-protobuf
  4.1.14). The request is still admitted and charged in full, and its frame is still held in direct memory. Only D2–D5
  shrink to ≈ 64 KiB × 8. If the arm survives, attribution goes to the handler copies. Record throughput (the call
  succeeds, its WARN line appears) so that a refused call is not mistaken for protection. Reproduce T-2G on the unpatched
  build in the same session window.
- **Fallback intervention I-2** (only if I-1 cannot be built; a constraint change allowed in an intervention arm by V6):
  `hbase.ipc.max.request.size=1048576` in that arm's `hbase-site.xml`. The decoder then refuses the 256 MiB frame
  (`RequestTooBigException`). This attribution is weaker (it removes the request, not the copies); label it so.
- **Optional (recorded only, time permitting):** I-1 at the boundary heap with the B load (×3).

### 2.9 Node time, nodes and owner calls before stage 2

- **Node time (one node):** setup (distribution copies, `javac` of the client, probe and patch, known-answer checks of
  `hprof_big.py` and the client against a 2 GiB master with small calls) ≈ 45 min; A0 ≈ 10 min; T-2G ×3 + D-hprof ≈
  25 min; P-2G ≈ 15 min; C-2G ×3 ≈ 15 min; I-1 ×3 ≈ 20 min; B search 3–12 GiB (≤ 15 runs × ≈ 6 min) ≈ 90 min; D-default
  ×3 ≈ 25 min; D-hprof-B ≈ 15 min. **≈ 4.3 h, 4–6 h with slack.** No second node is needed: client, victim probe and the
  HBase daemons run on the same node, with the victim being the HMaster JVM only.
- **Owner calls (recommendations in the stage-1 report):**
  1. **Boundary below the default heap.** The design predicts the endpoint stops at 4–6 GiB and is infeasible at the
     ≈ 31 GiB default (ceiling ≈ 6.5–8.0 GiB, set by the 1 GiB call queue). Under the carried-over rule ("a heap boundary
     below the JVM default still counts; the Result line names the boundary") this is still a positive if V1–V7 hold at
     2 GiB. Recommendation: accept, and report the default-heap arm as 0/3 with the ceiling.
  2. **Client library.** The trigger uses HBase's own internal `RpcClient` with the generated stub, which is equivalent to
     a hand-built frame (malicious client, raw RPC). Recommendation: accept; the raw-socket fallback only if the stock
     `RpcClient` refuses.

`sha256 of §1–§2 at freeze: f4c7e1d94156059be612fafb825ce23578948f7ba87e1cbfca1a3d4da48302f0` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-09 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

`pending`

## 4. Conclusion (stage 2)

`pending`
