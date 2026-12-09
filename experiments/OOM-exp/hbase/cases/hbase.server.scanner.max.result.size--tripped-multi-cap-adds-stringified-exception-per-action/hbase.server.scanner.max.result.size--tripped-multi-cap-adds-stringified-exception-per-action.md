# B9 — hbase.server.scanner.max.result.size: after the multi response cap trips, every further action of the same multi still adds its own stringified `MultiActionResultTooLarge` pair, so one stock-client multi of 2.5 M Gets makes a RegionServer handler hold ≈ 2 GB of refusal pairs  <!-- file: hbase/cases/hbase.server.scanner.max.result.size--tripped-multi-cap-adds-stringified-exception-per-action/hbase.server.scanner.max.result.size--tripped-multi-cap-adds-stringified-exception-per-action.md -->

| Field | Value |
|---|---|
| Case ID | `B9` = `hbase:B9` (B = bypass case; README "ID prefixes"; the number is the wave-1 rank, `../../wave1-plan.md`) |
| From | `hbase:OC-309` of the phase 1 OOM candidate list (triage rank 9 of 2026-12-08; duplicate group §1 item 9, one row) |
| Phase-1 case file | [`hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous.md) (Jingsong, order 82; no stage-4 result) — the same phase-1 case as `hbase:B6` |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7`, `~/hbase-2.6.7`); built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK 8 |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | fresh OOM agent (stage 2), 2026-12-09, pc99 |
| Verdict | **true positive** — `verified-OOM · deployment` at a 2 GiB RS heap (boundary 4 GiB); at the default 30 GiB heap `verified-gap · service-loss · deployment` with a ZooKeeper-expiry abort, no OOM (§4) |
| Client type | malicious — one batch of 2.5 M Gets of the same row aimed at one RegionServer (deliberate volume; the 2 GiB arm uses the stock client's `Table.get(List)`, the default-heap arm a raw-RPC sender of the same request shape) (README scope rule, owner 2026-12-08). A careless form exists and is noted, not relied on: a legitimate batch Get of ≥ 0.5–1 M keys served by one RegionServer whose results pass 100 MiB trips the cap and builds the same pairs, again on every immediate retry. *Checked against the runs (stage 2, 2026-12-09): unchanged — the 2 GiB arms used the stock client's `Table.get(List)` (one multi of 2.5 M Gets, refused remainder resent at once), the default-heap arms the raw sender (VersionInfo 2.6.7, the same request shape), both as user `mallory`* |

## Summary

- **Conclusion (stage 2):** **true positive**, `verified-OOM · deployment` (V4 via the amendment-A1 pair; §4). At a 2 GiB
  RS heap one stock-client batch Get of 2.5 M actions trips the multi cap after 100 Gets and then holds 832 B per refused
  action (two heap dumps: 0.83 M and 1.68 M pairs) until `Java heap space` kills the RS, 3/3 (+22–80 s); 250 k Gets survive
  3/3 (753.9 B serialized per refusal); one short reused pair survives 3/3 once a second holder is removed (IR-S vs TR-S
  3/3), 3/6 with it. The endpoint stays an OOM up to 4 GiB (b-4g); at 8 GiB and the default 30 GiB the heap fills with
  pairs (5.5 / 18.3 GB) plus the parsed requests and the RS spends ≥ 96 % of the time in Full GC without an OOM in 20 min;
  at 30 GiB its ZooKeeper session expires and it aborts, 3/3 (C-D, I-D 0/3). Root cause as claimed: the refusal path of
  `doNonAtomicRegionMutation` allocates a fresh stringified-exception pair per refused action with no bound on the
  number of actions. New co-resident holder found (D10: the RS report thread renders every running handler's request as
  text every 3 s), proposed separately.
- **Hypothesis under test (stage 1):** the per-call multi response cap (`hbase.server.scanner.max.result.size` = 100 MiB,
  check `RSRpcServices.java:823-827`) does trip for a normal 2.6.7 client, but its refusal path does not stop the response
  from growing: for **every** remaining action it calls `ResponseConverter.buildException(sizeIOE)` again
  (`RSRpcServices.java:848`), which builds a fresh `NameBytesPair` holding the full `printStackTrace` text of the one cached
  exception (`ResponseConverter.java:300-305`; 690 B of text, 744 B serialized, ≈ 837 B retained per action with its
  `ResultOrException`), and keeps it in the call's `RegionActionResult` builder (`RSRpcServices.java:849-852`). The counted
  size (`responseExceptionSize`, `:850`) only makes the already-true check truer. After the loop the whole `MultiResponse`
  is serialized into **one** heap buffer (`ServerCall.java:331`, `:473-478`; ≈ 754 B per refused action). Nothing on the
  path bounds the number of actions: the 5,000-action threshold only warns (`RSRpcServices.java:2716-2736`, reject default
  `false`), and the bounds that exist (256 MiB request, 1 GiB call-queue bytes, 2^31-byte response) allow ≈ 2.8 M refused
  actions per answerable call and ≈ 34 M (stock) to ≈ 93 M (raw) in flight.
- **Predicted endpoint:** heap exit. At a 2 GiB heap one stock-client multi of 2.5 M Gets of a 1 MiB row (≈ 78 MB request)
  trips the cap after 100 Gets and ends in `java.lang.OutOfMemoryError` (Java heap space or GC overhead) in an
  `RpcServer.default.FPBQ.Fifo.handler` thread inside `doNonAtomicRegionMutation` → `buildException` after ≈ 1.4–2.0 M
  refused actions; the JVM's `-XX:OnOutOfMemoryError="kill -9 %p"` ends the RegionServer within ≈ 1 min of the request.
  At the shipped default heap (30 GiB) 30 concurrent raw-RPC multis of 2.5 M Gets (≈ 29 MB each, 0.87 GB together, under
  the 1 GiB call queue) end the same way. Matched control (the same path at 250 k Gets) and intervention (a patched build
  that reuses one short pair per call) survive.
- **Root cause claimed:** bypass by enforcement failure: the control trips but its refusal itself allocates per refused
  action, and the refusal pair carries a full stack trace that is rebuilt (not reused) for each action; the cap's counter
  includes those pairs (HBASE-17445) yet nothing stops adding them. Known-open as the general pattern (HBASE-17433, "dedup
  the exceptions", open since 2017). This holder is the **refusal pairs after the cap trips** with a normal client; B6
  (`hbase:OC-314`) is the result cell block built with the cap **skipped**.

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-09)

> | OC-309 | 2026-12-08 | `hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous` | autonomous | RegionServer: Once the 100 MiB per-call cap trips, every remaining action in the same multi is still answered with its own freshly built `MultiActionResultTooLarge` NameBytesPair carrying the full stringified stack trace (~0.8 KB). Nothing limits how many: the row-count guard only warns and the stock client puts a whole batch for one server in one multi. A 1M-Get batch (~40 MB request) gives ~0.8 GB of exception protobuf plus a ~0.8 GB serialized copy, again on every immediate retry. [details](runs/p1-hbase-2026-12-08.md#oc-309) | — | open |

Details (`runs/p1-hbase-2026-12-08.md#oc-309`), in short: per-action `buildException(sizeIOE)` (`RSRpcServices.java:848`),
only the exception object cached (`:836`); `stringifyException` text ≈ 0.7–0.9 KB + 49-byte class name; size added at
`:850` feeds only the same check; `hbase.rpc.rows.warning.threshold` 5000 warns only; request cap 256 MB; stock client
sends one multi per server (`AsyncProcess.java:355-383`, `AsyncRequestFutureImpl.java:657-668`) and resends refused actions
at once without counting an attempt (`:852-856`); trip by the block clause after ≈ 1,600 Gets of HFile rows; 1 M Gets →
≈ 0.8–0.9 GB of pairs + a same-size serialized copy, ≈ 1.6–1.8 GB in one handler; 256 MB request → ≈ 5 GB.

Triage (`runs/triage-2026-12-08.md`): §1 item 9 (one row); §3 rank 9: class B, RS, single node, "unauth. with the stock
client [table reader]", malicious, "a multi of about 1M Gets (a 40 MB request) against a table of at least 1,600 rows
trips the 100 MiB block-bytes cap after the first Gets … each later action adds a stringified exception (about 0.8 KB,
**not measured**), about 1.6–1.8 GB in one handler; a 256 MiB request gives about 5 GB. Run: seconds. Heap endpoint."
§4: "the refusal path rebuilds the exception pair per action, and the counted size never stops the loop"; "the per-action
exception size [is an] estimate … could be several times smaller". Wave plan row 9: "one 1M-Get multi; seconds; stock
client; 4–6 h".

**Checked against the source (§2.1), corrections to the row and triage:**
- **Per-pair size, now computed, and confirmed by a reading.** The stack is the handler's 7 frames (`RSRpcServices` ×2,
  `ClientProtos$ClientService$2`, `RpcServer.call`, `CallRunner.run`, `RpcHandler.run` ×2; the same frames as the RS stack
  traces of the stage-4 runs on these nodes, e.g. `RpcServer.java:447`, `CallRunner.java:124`, `RpcHandler.java:105/85`).
  With the message `Max size exceeded CellSize: 104860300 BlockSize: 0` the text is **690 B**, the pair **744 B** serialized
  (49-byte name), one `ResultOrException` entry **753–755 B** on the wire (index varint 2–4 B) and **≈ 837 B** retained on
  the heap. B6's stage-2 control run `cs-1` (2026-12-08, `../hbase.server.scanner.max.result.size--header-without-VersionInfo-skips-multi-cap/logs/stage2-notes.md`)
  logged `responseTooLarge` 106,593,178 B for 100 results + 2,300 refused actions with a 104,860,300-B cell block: the pb
  part 1,732,878 B is 2,300 × 753 B + ≈ 1 KB for the 100 result entries — the predicted 753 B to the byte. So the triage's
  "0.8 KB, could be several times smaller" is right in size (0.75 KB on the wire, 0.84 KB retained) and is no longer an
  estimate for the wire part.
- **B6's "≈ 2,300 pairs (≈ 2 MB)" agrees.** 2,300 × 753 B = 1.73 MB on the wire, 2,300 × 837 B = 1.93 MB retained; the
  difference from the triage's 1.6–1.8 GB is only the count (2,300 vs 1 M), not the per-pair size.
- **1 M Gets → 1.59 GB (1.48 GiB) per handler** (837 B retained + 754 B serialized per refused action), inside the triage's
  1.6–1.8 GB. At 2 GiB this is borderline with the parsed request and baseline, so the test arm uses **2.5 M Gets**.
- **"A 256 MB request gives ≈ 5 GB" needs a qualifier.** The loop is bounded only by the request (≈ 8.6 M stock or ≈ 23 M
  minimal raw Gets in 256 MiB) — up to ≈ 19 GiB of pairs in one handler — but the serialized response is an `int`
  (`ServerCall.java:432-435`; protobuf sizes are `int`), so beyond ≈ 2.84 M refused actions the response cannot be
  serialized at all. The design keeps every call at 2.5 M (1.89 GB response).
- **Trip by the cell clause, not the block clause.** One 1 MiB row in the memstore trips the cap after exactly 100 Gets
  (100 × 1,048,603 B > 104,857,600; B6 `cs-1` confirms), deterministic and without flushes; the block-clause trip of the
  row needs HFile block sizes and is not used.

### 1.2 Overlaps and what this design covers

| Row / case | Holder and trigger | Covered here |
|---|---|---|
| `OC-309` | after the cap **trips**, one stringified `MultiActionResultTooLarge` pair per further action, plus their serialized copy | yes (primary) |
| `OC-314` = `hbase:B6` (rank 6) | result cell block built with the cap **skipped** (header without VersionInfo) | **no**. Here the client sends VersionInfo 2.6.7 (stock client, or the raw sender with VersionInfo), so the cap applies; the ≤ 100 MiB result cell block per call is this case's contract C, counted as a separate domain (D4) |
| `OC-196` = `hbase:B4` (rank 4) | heap of a parsed request | **no**, but present: the parsed 2.5 M-action `MultiRequest` (≈ 80–250 B per action, D5) is live during the loop. It is counted in the arithmetic and separated in the heap histogram (classes `ClientProtos$Action`/`$Get` vs `NameBytesPair`/`ResultOrException`) |
| `OC-181` = `hbase:U5` (rank 5) | finished responses pinned by a non-reading client | **no**: both clients read at full speed; the test endpoint comes before any response exists |
| `OC-411` = `hbase:C7` (rank 7) | one Get of a ≈ 1 GiB row | **no**: the row is 1 MiB |
| (not a row) | any per-action `IOException` before the trip (`RSRpcServices.java:944-949`, e.g. a Get naming a missing family) also adds a fresh stringified pair | **no**. HBASE-17445 counts those pairs, so they trip the cap at ≈ 100 MiB, after which this case's path takes over; noted for stage 3-a, not tested |

Stage 1 changes no Status in the repository; the coordinator marks `OC-309` `picked: hbase:B9`.

### 1.3 Phase-1 case and stage 4

- **Phase-1 case** (order 82, autonomous; estimate `positive`): constraint `hbase.server.scanner.max.result.size` =
  104857600 (`HConstants.java:796`, `hbase-default.xml:1587-1594`), check `RSRpcServices.java:823-827`. Its A3 step 3
  describes the tripped branch ("builds one `MultiActionResultTooLarge` … adds that exception as this action's result and
  adds its serialized size … All remaining actions … get the same exception") and its claim B1 is that a multi's response
  stays at `L + one row`. It does not size the per-action exception entries, which grow with the action count.
- **Stage 4:** none for order 82 (no `results/<stem>.md`, no `case-notes.md` row).

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-09, public REST API `https://issues.apache.org/jira/rest/api/2/search`, requests ≥ 2 s apart (3 s used).
Raw JSON in `jira/` in this folder (`q1.json`–`q11.json`, issue files `<KEY>.json`).

| # | JQL | Hits | On point |
|---|---|---|---|
| q1 | `project = HBASE AND text ~ "MultiActionResultTooLarge"` | 12 | HBASE-14946 (origin of the cap); HBASE-23158, HBASE-26122 related; rest off point |
| q2 | `project = HBASE AND text ~ "doNonAtomicRegionMutation"` | 63 | **HBASE-17433** (open), **HBASE-17387**, **HBASE-17445** (fixed), HBASE-28348 (open, related); rest off point |
| q3 | `project = HBASE AND text ~ "buildException" AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "memory" OR text ~ "heap")` | 6 | none |
| q4 | `project = HBASE AND text ~ "stringifyException" AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "memory" OR text ~ "heap" OR text ~ "size")` | 13 | none (HBASE-22293 is replication) |
| q5 | `project = HBASE AND (summary ~ "multi" OR summary ~ "batch") AND (summary ~ "exception" OR summary ~ "stack trace") AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "memory" OR text ~ "response size")` | 3 | **HBASE-17433** |
| q6 | `project = HBASE AND text ~ "hbase.rpc.rows.warning.threshold"` | 7 | HBASE-18023 (the warning), HBASE-24024 (optional reject, off by default); related |
| q7 | `project = HBASE AND text ~ "\"Large batch operation detected\""` | 4 | HBASE-18023, HBASE-18633; related |
| q8 | `project = HBASE AND summary ~ "stack trace" AND (summary ~ "response" OR summary ~ "RPC" OR summary ~ "exception") AND (text ~ "size" OR text ~ "memory")` | 1 | none (REST) |
| q9 | `project = HBASE AND text ~ "\"max result size\"" AND text ~ "multi" AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "heap")` | 4 | none |
| q10 | `project = HBASE AND (summary ~ "multiget" OR summary ~ "multi get" OR summary ~ "batch get" OR summary ~ "large batch") AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "heap")` | 3 | none |
| q11 | `project = HBASE AND text ~ "ResultOrException" AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "memory")` | 3 | **HBASE-17433** |

Closest issues, read in full:

| Issue | State | Match (stage-1 reading) | Note |
|---|---|---|---|
| **HBASE-17433** "Consider deduplicating exception field of ResultOrException for multi rquest" | **Open** (unresolved, 2017-01-06) | **partial, close to exact** (same holder: one stringified exception per action in the multi response; trigger there: ≈ 15 K Increments hitting nonce collisions after an RPC timeout, "resulting in large response size which leads to OOME") | Proposes a per-`RegionActionResult` map of ordinal → serialized trace. The root cause it names ("the stack trace would be repeated as many times as the number of [actions]") is exactly what the tripped branch exercises; stage 3-a decides exact vs partial |
| HBASE-17387 "Reduce the overhead of exception report in RegionActionResult for multi()" | Fixed 1.4.0/1.3.1/2.0.0 | related | Reused the `ResultOrException.Builder`; a stack-depth limit (patch v2) was rejected ("I don't think we should limit the size of the stack trace") |
| HBASE-17445 "Count size of serialized exceptions in checking max result size quota" | Fixed 1.4.0/1.3.1/2.0.0 | related (the counter K of this case) | Added `responseExceptionSize` (`RSRpcServices.java:826`, `:850`): exceptions now trip the cap, but after the trip the counter only grows; the fix bounds exceptions *before* the trip, not the refusal pairs after it |
| HBASE-17408 "Introduce per request limit by number of mutations" | Fixed 2.0.0 | related | Client-side limit (`SimpleRequestController`), used by `AsyncProcess.submit(task, atLeastOne)` (`AsyncProcess.java:241-283`), not by `submitAll`, which `Table.get(List)`/`batch` use (`HTable.java:467`); "customer had to do this … to avoid OOME on the server side" |
| HBASE-14946 "Don't allow multi's to over run the max result size." | Fixed 1.2.0/1.3.0/2.0.0 | related (origin) | Added the cap, the cached `sizeIOE` and the per-action `buildException` |
| HBASE-28348 "Multi should return what results it can before rpc timeout" | Open | related | Reuses the retry-immediately path; no memory discussion |

Git history (`~/jira-s3/hbase-history.git`): the tripped branch (`sizeIOE = new …`, `buildException(sizeIOE)`) and
`ResponseConverter.buildException` are unchanged on `master` (47f79b3977, 2026-12-08), `branch-2` (555d7ba41c, 2026-12-09)
and `branch-2.6` (e7437a40bb, 2026-12-08). **Prior-art verdict: `known-open`** (HBASE-17433, the general per-action
duplication; no fix in any branch). Not known-fixed, so not a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (pinned source; direction: bypass — enforcement failure; technique note: `bypass-playbook.md`, closest row "failed reservation but admitted work")

1. **Connection and request.** The stock 2.6.7 client sends VersionInfo in its connection header (`RpcConnection.java:215`),
   so `retryImmediatelySupported` = true (`ServerRpcConnection.java:135`, `:475-478`) and the cap applies. The Netty frame
   decoder refuses only frames > `hbase.ipc.max.request.size` = 256 MiB (`NettyRpcFrameDecoder.java:78-98`); the frame is a
   retained slice of the channel buffer (direct), released at `call.cleanup()` (`NettyServerRpcConnection.java:86-87`;
   `CallRunner.java:154`). The call-queue byte check (`ServerRpcConnection.java:579-590`: in-flight request bytes +
   this request > `hbase.ipc.server.max.callqueue.size` = 1 GiB → `CallQueueTooBigException`) runs before the param is
   parsed with aliasing on (`:412`, `:595-608`). The request bytes stay counted until `rpcServer.call` returns
   (`CallRunner.java:69`, `:146-149`).
2. **The multi.** `multi()` (`RSRpcServices.java:2759`) logs `Large batch operation detected … Requested Number of Rows: N`
   when N > `hbase.rpc.rows.warning.threshold` = 5000 and rejects only if `hbase.rpc.rows.size.threshold.reject` = `false`
   (`:2716-2736`, `:2767`, `:321-327`; `HConstants.java:1714-1719`; `hbase-default.xml:1939-1940`, `:2041-2042`; the code
   counts every action type, Gets included). For the non-atomic `RegionAction` it calls `doNonAtomicRegionMutation`
   (`:2928-2941`). Quotas are off (`hbase.quota.enabled` = false → `NoopOperationQuota`, `maxQuotaResultSize` = 100 MiB,
   `:812`).
3. **The trip.** Before each action the check (`:823-827`) is `responseCellSize > 100 MiB || blockBytesScanned +
   responseExceptionSize > 100 MiB`. The first 100 Gets of the 1 MiB row run (`get()`, `:2658-2714`; each `Result` goes to
   `cellsToReturn`, `:928-935`, and `addSize` adds 1,048,603 B, `:939`, `:1425-1431`); after 100 the cell size is
   104,860,300 B > 104,857,600 and the check is true for every later action.
4. **The refusal path (the claimed holder).** For each refused action: `sizeIOE` is created **once** per region action
   (`:831-841`, `new MultiActionResultTooLarge("Max size exceeded CellSize: 104860300 BlockSize: 0")`; its stack is filled
   at construction and cached in the Throwable), but `ResponseConverter.buildException(sizeIOE)` runs **every time**
   (`:848`): `setName(t.getClass().getName())` (the class's cached name `String`, shared) and
   `setValue(ByteString.copyFromUtf8(StringUtils.stringifyException(t)))` (`ResponseConverter.java:300-305`; Hadoop
   `StringUtils.stringifyException` = `printStackTrace` into a `StringWriter`). The text is the first line (101 chars) plus 7
   frames — 690 B. The pair goes into a new `ResultOrException` (`:849-852`) kept in the `RegionActionResult.Builder`'s list;
   `context.incrementResponseExceptionSize(744)` (`:850`) only feeds the same check; `skipCellsForMutation` and `continue`
   (`:853-854`). Retained per refused action (JDK 8, compressed oops): `byte[690]` 712 B + `LiteralByteString` 24 B +
   `NameBytesPair` 40 B + `ResultOrException` 56 B + list slot ≈ 5 B = **≈ 837 B** (U1). Transient per action (young
   garbage): `StringBuffer`/`char[]` growth, the `String` and the UTF-8 `getBytes` copy, ≈ 5–7 × 690 B.
5. **The response.** `regionActionResultBuilder.build()` (`:2942`) shares the list (no copy). `RpcServer.call` computes
   `result.getSerializedSize()` and logs `(responseTooLarge)` with `responsesize` = pb size + cell size (`RpcServer.java:463-486`;
   `hbase.ipc.warn.response.size` = 100 MiB, log only). `CallRunner` then calls `setResponse` (`CallRunner.java:160`): the
   ≤ 100 MiB result cell block is encoded into 65 KiB `ByteBuffAllocator` buffers (pooled direct while < 1,860 are out,
   else heap; `ServerCall.java:307-312`), and the `MultiResponse` is written by `createHeaderAndMessageBytes` into **one**
   `ByteBuffer.allocate(totalPBSize)` on the heap (`ServerCall.java:331`, `:432-435`, `:473-478`) — ≈ 754 B per refused
   action (U2). U1 is live while U2 is written; afterwards U1 is garbage and U2 lives until Netty has written it (the epoll
   write copies a heap buffer into one direct buffer of the full size, B6 amendment A1 measured it; D3).
6. **OOM handling.** An `OutOfMemoryError` thrown inside the loop is caught by `RpcServer.call`'s `catch (Throwable)`,
   logged and rethrown as an `IOException` (`RpcServer.java:496-514`), so `CallRunner`'s `checkOOME`/`exitIfOOME` path
   (`CallRunner.java:163-170`, `RSRpcServices.java:1638-1659`) does not see it; the endpoint is the JVM's own
   `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894-897`), which fires when the VM raises the error. One raised in
   `setResponse` reaches `exitIfOOME` (`halt(1)`) as well.
7. **Client behaviour.** `Table.get(List)` → `batch` → `AsyncProcess.submitAll` (`HTable.java:412`, `:467`;
   `AsyncProcess.java:210-213`, `:355-383`) groups all actions for one server into one `MultiAction` and one RPC
   (`AsyncRequestFutureImpl.java:657-668`; no stats tracker by default); the client-side row/heap-size checkers are used only
   by `submit(task, atLeastOne)` (`AsyncProcess.java:241-283`). Refused actions are resent at once without counting an
   attempt (`AsyncRequestFutureImpl.java:852-856`), so a surviving server rebuilds the pairs for N − 100 actions on every
   round.

**Direction.** Bypass, **enforcement failure**: the control (per-call multi response cap) is on and trips; its counter K
(`responseCellSize` + `responseExceptionSize`, both counted) exceeds C; the physical response U (pairs + serialized copy)
exceeds C (100 MiB + one action) by the refused-action count × 1.59 KB. Protocol table: U > C, K > C → "Bypass —
enforcement failure". **Interpretation:** suspected implementation defect (the code comment at `:828-829` caches the
exception because "the exception and reason string won't change", but rebuilds the pair from it per action), known-open as
HBASE-17433's general pattern.

### 2.2 Protection map

| Domain | Allocation and owner; release | Control (contract) | Scope and multiplicity | Aggregate coverage | Budget |
|---|---|---|---|---|---|
| **D1 refusal pairs (claimed holder, U1)** | per refused action `byte[690]` + `LiteralByteString` + `NameBytesPair` + `ResultOrException` in the `RegionActionResult.Builder` list (`RSRpcServices.java:848-852`); garbage once the response is serialized | `hbase.server.scanner.max.result.size` 100 MiB per multi (+ one action): **trips, but each refusal adds ≈ 837 B**; K counts 744 B per pair and only re-trips | per call; ≤ 30 calls (handlers); refused actions per call ≤ request bytes / wire bytes per action and ≤ ≈ 2.84 M for a serializable response | none: the call queue counts request bytes (released when `call` returns); `warn.response.size` logs; quotas off; reject flag off | heap |
| **D2 serialized `MultiResponse` (claimed holder, U2)** | one heap `ByteBuffer` of the pb size (`ServerCall.java:475`), ≈ 754 B per refused action; held until Netty finishes the write | none; `int` size (≤ 2^31 − 1) | per call being answered | none | heap |
| D3 Netty write copy | one direct buffer = full response, at the write; freed when written | none; Netty counter vs `MaxDirectMemorySize` (= heap) | per response being written | none | direct |
| D4 result cell block (the contract C itself) | 100 executed Gets × 1,048,603 B = 104,860,300 B in 65 KiB buffers: pooled direct (≤ 1,860 × 65 KiB ≈ 118 MiB shared) then heap | the cap (holds) | per call | pool cap | direct then heap |
| D5 parsed `MultiRequest` (B4's holder) | `Action` + `Get` (+ `TimeRange` for the stock client) + aliased row `ByteString` per action, ≈ 80–150 B (raw minimal Get) / ≈ 150–250 B (stock Get) per action; until the call returns | `hbase.ipc.max.request.size` 256 MiB; call queue 1 GiB of **wire** bytes | per call | by wire bytes only | heap |
| D6 request frame | direct slice, wire size (≈ 11.5 B raw / ≈ 31 B stock per action); released at `call.cleanup()` | same as D5 | per call | yes, 1 GiB | direct |
| D7 per-action transient text | `StringWriter`, `char[]`, `String`, UTF-8 copy ≈ 3.5–5 KB per refused action | none | per handler, one at a time | young-gen GC | heap (young) |
| D8 executed-Get state | 100 `Result`s (reference the memstore cell) + 100 `RegionScannerImpl`s kept by `RegionScannersCloseCallBack` until the call completes (`RSRpcServices.java:461-478`, `:2685-2700`) | none (100 per call) | per call | — | heap (small) |
| D9 stored row | one 1 MiB cell in the memstore (> 256 KiB MSLAB max, plain heap cell) | flush 128 MiB, never reached | one | — | heap |

### 2.3 Configuration and budget audit (2.6.7 shipped defaults, resolved)

Deployment as in `../../node-requirements.md` "Default deployment": pseudo-distributed (ZooKeeper, HMaster, RegionServer
JVMs via `hbase-daemon.sh`), `hbase.rootdir` on the local FS, shipped `hbase-default.xml` and `hbase-env.sh`; only
`hbase.tmp.dir`, `hbase.cluster.distributed=true` and the shipped `hbase.unsafe.stream.capability.enforce=false` in
`hbase-site.xml`. Security `simple`, no authorization. Every capacity constraint below is at its default in every test arm.

| Setting | Value (resolved) | Role |
|---|---|---|
| `hbase.server.scanner.max.result.size` | 104,857,600 | the cap that trips (default) |
| `hbase.quota.enabled` | false → `NoopOperationQuota` | `maxQuotaResultSize` = 100 MiB |
| `hbase.rpc.rows.warning.threshold` / `hbase.rpc.rows.size.threshold.reject` | 5000 / **false** | warn only (I2 arm flips the flag) |
| `hbase.ipc.max.request.size` | 268,435,456 | per-request bound (stock ≈ 31 B, raw ≈ 11.5 B per Get action) |
| `hbase.ipc.server.max.callqueue.size` | 1,073,741,824 | in-flight request bytes; bounds concurrent calls at the D arm |
| `hbase.ipc.server.max.callqueue.length`, `…callqueue.handler.factor` | 10 per handler (100 per queue), 0.1 → 3 queues of 10 handlers | 30 calls fit |
| `hbase.regionserver.handler.count` | 30 | concurrent loops |
| `hbase.ipc.warn.response.size` / `…warn.response.time` | 104,857,600 / 10,000 ms | log only (K/U2 reading) |
| `hbase.regionserver.slowlog.buffer.enabled` | false | no extra copy of call details |
| `hbase.server.allocator.pool.enabled` / buffer size / max count | true / 66,560 / 1,860 | D4 |
| `hbase.netty.nativetransport`, `hbase.netty.rpcserver.allocator` | true (epoll), unset (pooled default) | D3 |
| `hbase.client.keyvalue.maxsize` / `hbase.server.keyvalue.maxsize` / `hbase.table.max.rowsize` | 10 MiB / 10 MiB / 1 GiB | the 1 MiB cell is legal |
| `hbase.hregion.memstore.flush.size` | 128 MiB | the row stays in the memstore |
| Client: `hbase.rpc.timeout` (read timeout), `hbase.client.retries.number`, `hbase.client.pause`, `hbase.client.operation.timeout` | 60,000 ms, 15, 100 ms, 1,200,000 ms | stock client unchanged; a slow server makes it resend (recorded) |
| `zookeeper.session.timeout` | 90,000 ms | a GC stall ≥ 90 s may abort the RS through ZK before an OOM (recorded as such, not an OOM) |
| GC | `bin/hbase:158-170`: `-XX:+UseConcMarkSweepGC` on JDK 8 only if `HBASE_OPTS` is unset | stage 2 does not set `HBASE_OPTS`; diagnostics go in `HBASE_REGIONSERVER_OPTS` |
| `-XX:OnOutOfMemoryError="kill -9 %p"` | always (`bin/hbase:894-897`) | heap OOM → exit |

**Budgets (V7), RegionServer only** (ZooKeeper and HMaster shipped, no `-Xmx`, recorded):

| Arm | `HBASE_HEAPSIZE` | Heap (resolved) | Direct limit | Note |
|---|---|---|---|---|
| small (S) | `2g` | 2,048 MiB; CMS young ≈ 683 MiB, old ≈ 1,365 MiB (record `jcmd VM.flags`) | unset → ≈ heap (≈ 1.93 GiB) | ≥ 512 MiB standing rule; the ideal 2 GiB |
| search (B) | `4g`, `8g`, `16g` | as set | = heap | V7 upward search |
| default (D) | **unset** (shipped) | JDK 8 ergonomic `MaxHeapSize` 30 GiB on these nodes (¼ of RAM) | = heap | the shipped default; record `jcmd <pid> VM.flags` |

No cgroup limit. Every resolved value is recorded per run.

### 2.4 Ceiling arithmetic

- **Bounds on actions per multi at defaults** (none counts refusal memory): the 5,000 threshold warns only (reject `false`);
  the request ≤ 256 MiB → ≤ ≈ 8.6 M stock or ≈ 23 M minimal raw Get actions per call; the serialized response ≤ 2^31 − 1 B
  → ≤ ≈ 2.84 M refused actions per answerable call (beyond that the loop still builds D1, then serialization fails); the
  call queue ≤ 1 GiB of in-flight request bytes → ≤ ≈ 34 M stock / ≈ 93 M raw actions in flight; handlers 30; client side
  none on the `submitAll` path; quotas off.
- **Contract:** ≤ 100 MiB + one action of result cells per call (D4). Response with the cap tripped: D4 + n × 754 B (U2),
  built from n × 837 B of pairs (U1), n = N − 100.
- **Per refused action:** U1 837 B (± 10 %, layout) + U2 754 B (from B6 `cs-1`: 753 B at 2-byte indexes) = **1,591 B**;
  per 1 M refused ≈ 1.48 GiB. Amplification over the wire: ≈ 51× (stock) / ≈ 138× (raw) of the request bytes, plus D5.
- **S arm (2 GiB), stock, N = 2,500,000** (request ≈ 78 MB): baseline B₀ = 37 MB live (measured by B6 `cal-1000`, pc99,
  same deployment) to 150 MiB; D5 2.5 M × 150–250 B = 358–596 MiB; usable live heap before OOM ≈ 1,850–1,974 MiB (B6
  `cal-2000` reached 1,974 MiB used). Pairs that fit: (1,850 − 150 − 596) to (1,974 − 37 − 358) MiB = 1,104–1,579 MiB →
  **n\* ≈ 1.38–1.98 M refused** at the OOM, in the loop; 2.5 M ≥ 1.26 × the upper bound. If the loop did complete, U2
  (1.89 GB in one array) cannot be placed in a ≈ 1,365 MiB old generation at all (a refused single allocation).
  Calibration: N = 500 k (U1 + U2 + D5 + B₀ ≈ 0.85–1.0 GiB; the 0.38 GB U2 array fits) survives; N = 1 M (U1 0.78 GiB in
  the old generation, U2 0.70 GiB needs a contiguous old-generation block next to it) predicted to fail at the U2 allocation
  or survive narrowly — the wave plan's "1M-Get multi" is at the 2 GiB boundary.
- **D arm (30 GiB), raw, k = 30 connections × N = 2,500,000** (each ≈ 29 MB, ≈ 0.87 GB together < 1 GiB call queue): per
  call loop phase U1 + D5 = 2.5 M × (837 + 80–150 B) = 2.14–2.30 GiB; 30 calls = 64–69 GiB against ≈ 28–29.5 GiB usable
  → OOM while the loops run, at ≈ 0.93 GiB per call (≈ 0.75–0.95 M refused each). k\* (calls of full N that fit) ≈ 12–13 for
  the loops alone, ≈ 7 if their serializations overlap (+ 1.76 GiB each); test k = 30 is ≥ 2.3 × k\*. Search arms (same N,
  raw): k = ⌈1.5 × heap / 2.2 GiB⌉ → 4 GiB: 3; 8 GiB: 6; 16 GiB: 11.
- **Matched control and intervention, predicted survivors:** C at N = 250 k: per call 250 k × (837 + 754 + 115) B + 100 MiB
  ≈ 0.50 GiB → S: ≈ 0.6 GiB total; D (k = 30): ≈ 15 GiB (< 28, margin ≈ 45 %). I (patched, one shared pair with an empty
  value, §2.6): per refused action 61 B retained (the `ResultOrException` + slot) + 61 B serialized → S (stock, 2.5 M):
  0.14 + 0.14 + D5 0.35–0.58 + B₀ ≈ 0.7–1.0 GiB (margin ≥ 45 %); D (raw, k = 30 × 2.5 M): 30 × (0.28 + 0.19–0.35 D5 + 0.1
  D4) ≈ 17–22 GiB (< 28, margin ≈ 20–40 %; the residual is the protocol's one entry per action plus B4's D5).

### 2.5 Workload and harness (stage 2 builds it under `harness/`; B6's harness is the model)

- **Node:** one HBase stage-4 node (lock and cleanup per `node-requirements.md`), run data under
  `/mydata/jingsong-oom-hbase/B9/<run>/`, a fresh copy of the distribution per run (fresh RS, clean start).
- **Data (`B9Setup.java`, stock client):** table `b9`, family `f` (shipped attributes), one row `r` with one cell `f:q` =
  1,048,576 random bytes; table `victim`, family `f`, 100 rows of 1 KB. No flush (record `memStoreSize` from `/jmx`).
- **Stock attacker (`B9Stock.java`, S arms):** `HADOOP_USER_NAME=mallory`, classpath `$H/lib/*:$H/lib/client-facing-thirdparty/*`
  (shaded client), client JVM `-Xmx8g`, default client configuration. Builds `List<Get>` of N × `new Get(Bytes.toBytes("r"))`
  and calls `table.get(list)` once in one thread; logs the start, the return or exception and its time. Runs until it
  returns, the RS dies, or the run's stop time, then the harness kills it. (In surviving arms it keeps resubmitting the
  refused remainder, one round at a time; the RS log shows each round.)
- **Raw attacker (`B9Raw.java`, D and B arms; adapted from `../hbase.server.scanner.max.result.size--header-without-VersionInfo-skips-multi-cap/harness/B6Client.java`):**
  preamble `HBas` 0x00 0x50; `ConnectionHeader{user "mallory", service ClientService, codec KeyValueCodec, version_info
  "2.6.7" (major 2, minor 6) **always**}`; one `Multi` call per connection: one `RegionAction{region of b9, atomic false,
  action[i]{index i, get{row "r"}}}` for i < N (log the request bytes). `--k` connections released by one barrier. Reads each
  response **streaming** (4-byte length, delimited `ResponseHeader`, then walks the `MultiResponse` field by field with a
  `CodedInputStream` over the socket, counting results and exceptions and the first exception's class and value length,
  then drains `cell_block_meta.length` bytes into a 1 MiB scratch buffer), so it never holds a response. Client JVM
  `-Xmx2g`.
- **Victim probe (`VictimProbe.java` as in B6):** `HADOOP_USER_NAME=victim`, one `Get` on `victim` every 200 ms from 30 s
  before the attack to 120 s after (or to the RS exit); logs success, latency, error.
- **Request sizes to confirm in calibration:** stock ≈ 31 B per Get action (`ProtobufUtil.toGet`: row, cache_blocks,
  max_versions, time_range, query_metrics_enabled), raw ≈ 11–12 B; the RS's `Large batch operation detected … Requested
  Number of Rows: N` WARN confirms N reached `multi()`.

### 2.6 Arms and runs (one node; every run from a clean start)

| Arm | Heap | Client | Build | Load | Runs | Prediction |
|---|---|---|---|---|---|---|
| CAL | 2g | stock | base | N = 500 k; N = 1 M | 1 each | 500 k survives (first response ≈ 377 MB pb + 100 MiB cells); 1 M fails at the U2 allocation or survives narrowly; record per-round `responsesize`, B₀, request bytes |
| **T-S (test)** | 2g | stock | base | **N = 2.5 M**, k = 1 | **3** | heap OOM 3/3 (O1), in the loop at n\* ≈ 1.38–1.98 M refused, exit ≤ 2 min after the request |
| **C-S (matched control)** | 2g | stock | base | N = 250 k | **3** | survives 3/3 (each round ≈ 0.5 GiB, freed before the next); RS up 120 s; victim ≥ 99 % |
| **I-S (intervention)** | 2g | stock | **patched** | N = 2.5 M | **3** | survives 3/3; responses ≈ 153 MB pb + 100 MiB cells per round; victim ≥ 99 % |
| DIAG | 2g | stock | base | N = 2.5 M, `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$R/` | 1 | dump at the OOM: ≥ 1.3 M each of `NameBytesPair`, `ResultOrException`, `LiteralByteString` and `byte[]` of 712 B shallow, together ≥ 1.0 GiB; the OOM thread a handler in `doNonAtomicRegionMutation`/`buildException` |
| DIAG-B (optional) | 2g | stock | patched-B (full pair built once, reused) | N = 2.5 M | 1 | U1 gone, U2 (1.89 GB) still built → refused single allocation at `ServerCall.createHeaderAndMessageBytes` (shows the serialized copy alone suffices at 2 GiB); not counted in V1–V7 |
| I2-S (optional) | 2g | stock | base, `hbase.rpc.rows.size.threshold.reject=true` (control-arm constraint change) | N = 2.5 M | 1 | multi rejected before any action; RS survives; the client's batch fails after its retries (useful work stops; recorded as such) |
| RAW-S | 2g | raw | base | N = 2.5 M, k = 1 | 1 | heap OOM (ties the raw sender to the stock result) |
| B (search) | 4g / 8g / 16g | raw | base | N = 2.5 M, k = 3 / 6 / 11 | 1 each | heap OOM each |
| **T-D (test, default heap)** | unset (30 GiB) | raw | base | **N = 2.5 M, k = 30** | **3** | heap OOM 3/3 (O1) within 10 min of the barrier |
| **C-D (matched control)** | unset | raw | base | N = 250 k, k = 30 | **3** | survives 3/3; ≈ 15 GiB peak; victim ≥ 99 % |
| **I-D (intervention)** | unset | raw | patched | N = 2.5 M, k = 30 | **3** | survives 3/3; ≈ 17–22 GiB peak |
| D-2BIG (optional, last) | unset | raw | base | N = 21 M (≈ 242 MB each), k = 2 | 1 | heap OOM in the loops (2 × ≈ 18–19 GiB of pairs + D5 > 28 GiB): two max-size multis suffice at the default heap; not counted in V1–V7 |

**Intervention build (diagnostic patch, separate copy), `harness/intervention.diff`:** in `doNonAtomicRegionMutation`
declare `NameBytesPair sizePair = null;` beside `sizeIOE` (`:813`); inside `if (sizeIOE == null) {…}` after the exception
is created add `sizePair = NameBytesPair.newBuilder().setName(sizeIOE.getClass().getName()).setValue(ByteString.EMPTY).build();`
(`ByteString` and `NameBytesPair` are already imported, `:167`, `:260`); replace `ResponseConverter.buildException(sizeIOE)`
at `:848` with `sizePair`. The client still rebuilds `MultiActionResultTooLarge("")` (`ProtobufUtil.toException` needs only
`hasValue`, `ProtobufUtil.java:1674-1684`) and retries immediately, so behaviour is kept and only the per-action text and
objects go. **DIAG-B patch** (`harness/diag-b.diff`): `sizePair = ResponseConverter.buildException(sizeIOE)` once, reused.
Build as B6 did (`javac -source 8 -target 8 -cp "$H/lib/*:$H/lib/client-facing-thirdparty/*"`, `jar uf` the per-run copy of
`lib/hbase-server-2.6.7.jar` with every `RSRpcServices*.class`; save the jar's sha256 and a `javap -c` count of
`buildException` calls in `doNonAtomicRegionMutation`: 2 in base, 1 in the patched builds). The unmodified build reproduces
the failure (T-S, T-D) on the same node.

**V2 match:** C differs from T only in N (one tenth: same client, data, heap, build, trip after 100 Gets, same per-action
path); it is the protocol's "low multiplicity safe alone" control and calibrates the per-action cost. I differs from T only
in the build (same N, k, request bytes, data, heap) and is the "protected path".

### 2.7 Instruments (U independent of K)

- **U1/U2 (heap):** GC log on every run via `HBASE_REGIONSERVER_OPTS="-Xloggc:$R/logs/gc-rs-%p.log -XX:+PrintGCDetails
  -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime -XX:NativeMemoryTracking=summary"` (`%p`: B6 found the
  `hbase zkcli` JVM of `hbase-daemon.sh` overwriting a fixed name); old-generation occupancy after each GC during the loop
  (slope ≈ 837 B × refusal rate); `jstat -gcutil <pid> 500`; `jstack <pid>` every 2 s (S) / 5 s (D) to see the handlers in
  `doNonAtomicRegionMutation`/`buildException`/`stringifyException` and count them; DIAG heap dump (class histogram and the
  OOM thread's stack with B6's `dump-analyze.sh`/`hprof-stacks.py`). No `jmap -histo:live` in test runs.
- **U2 and per-action size:** in surviving arms the RS's `(responseTooLarge)` WARN per call gives `responsesize` (pb +
  cells) and `param … for N action(s)`; the raw/stock client logs the bytes received; (pb bytes) / (refused count) should be
  753–755 B.
- **D3/D4/D6:** RS `/jmx` every 1 s (`IPC`: `queueSize` = call-queue bytes, `numActiveHandler`, `nettyDirectMemoryUsage`;
  `java.nio BufferPool direct`; note the IPC bean refreshes only every 10 s, B6 A1); NMT summary every 5 s; RSS every 1 s.
- **K:** `exceptions.multiResponseTooLarge` (+1 per call), the `responseTooLarge` WARN, the `Large batch operation detected`
  WARN (N per call).
- **Endpoint:** RS `.out` (`Killed`, and the JVM's `java.lang.OutOfMemoryError` lines if not lost to the kill, as in B6
  `ts-1`), RS `.log` (`Unexpected throwable object` with the OOM if it was logged before the kill; FATAL `Run out of memory`
  for an OOM in `setResponse`); exit time; kernel log for an OOM-killer line (none expected); in D runs any `ZooKeeper
  session expired`/`YouAreDeadException` abort (O5).
- **Client side:** request bytes, time to response or error, response counts; victim probe success rate and latency.

### 2.8 Predicted response and endpoint types

| # | Outcome | Prediction |
|---|---|---|
| O1 | **heap exit**: VM-raised `Java heap space` (or `GC overhead limit exceeded`) while handlers run the refusal loop (stack through `StringUtils.stringifyException`/`ByteString.copyFromUtf8`/`ArrayList.grow` ← `ResponseConverter.buildException` ← `RSRpcServices.doNonAtomicRegionMutation` ← `multi`), then `kill -9` | T-S 3/3 (≤ 2 min), RAW-S, B, T-D 3/3 (≤ 10 min) |
| O1b | **heap exit, refused single allocation** (`Java heap space` for one ≈ 0.7–1.9 GB array in `ServerCall.createHeaderAndMessageBytes`) | CAL N = 1 M possibly; DIAG-B; T-S only if the loop completes (not expected). Labelled separately |
| O2 | caught OOM with the RS up | not expected (the VM's `kill -9` fires on the raise); recorded if seen |
| O3 | Netty `OutOfDirectMemoryError` on a write, RS up | not expected (test endpoint before any write); recorded |
| O4 | GC service loss (≥ 90 % STW over ≥ 60 s) without OOM | possible in T-D before the OOM; recorded |
| O5 | RS abort by ZooKeeper session expiry after a ≥ 90 s pause | possible in T-D; recorded as its own outcome, **not** an OOM |

Victim probe: Gets succeed before the attack; after the exit every Get fails until the run ends. Control and intervention
arms: probe ≥ 99 % and the RS up 120 s after the attack starts.

**Error bounds:** n\* 1.38–1.98 M (D5 per-action size and B₀); per-pair retained size ± 10 %; T-D time depends on GC (CMS
on JDK 8 falls back to a single-threaded full GC of the old generation).

### 2.9 Stopping budget

- Wall time ≤ 6 h of node time; per run ≤ 5 min (S) / ≤ 20 min (D, B) from the attack; a run with no endpoint by then is
  recorded as no endpoint.
- Attempts: up to 4 test runs per test arm for 3 failures. Search stops at the first budget that does not fail (the
  boundary) or at 30 GiB.
- No escalation beyond the listed loads (N ≤ 2.5 M per call except the optional D-2BIG; k ≤ 30).
- After every run: no HBase/ZooKeeper JVM, no listener on 2181/16000–16030, no client JVM; trim the run folder (keep GC
  logs, `/jmx` samples, NMT, histograms; drop the hprof after the histogram).

### 2.10 Node time and nodes

≈ 4.5–5.5 h on **one** node (no second node): harness (from B6's) and two patched builds ≈ 1 h; S arms 15 runs × ≈ 4–5 min
≈ 1.2 h; search 3 runs × ≈ 8 min ≈ 0.4 h; D arms 9 runs × 10–15 min ≈ 1.5–2.3 h; optional D-2BIG ≈ 0.3 h. Memory: RS 30 GiB
heap + ≤ 10 GiB direct, stock client 8 GiB (S only), raw client 2 GiB: fits the 125 GiB nodes.

`sha256 of §1–§2 at freeze: 36188f8275967e8f4f845e017f279219f464eeaec218457d509b8ec6d419e21f` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-09 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Fresh OOM agent (stage 2), 2026-12-09, node **pc99** (32 cores, 125 GiB RAM, 8 GiB swap, ≈ 688 GB free on `/mydata`).
Node lock `/mydata/s4/NODE-LOCK` taken 00:38:49 MST (pc99 clock; owner line `jingsong-hbase-oom hbase:B9 <stem> …`); before
the first run no Java process and no listener on 2181/16000–16030. Freeze check: sha256 of §1–§2 = `36188f82…` = stated.
Harness in [`harness/`](harness/) (copied to `/mydata/jingsong-oom-hbase/B9/harness/`), excerpts per run in [`logs/`](logs/),
running notes [`logs/stage2-notes.md`](logs/stage2-notes.md), amendment **A1** in [`amendments.md`](amendments.md).

### 3.0 Environment (as run)

- **Deployment:** pseudo-distributed ZooKeeper + HMaster + RegionServer via `hbase-daemon.sh`, a fresh copy of
  `/mydata/jingsong-s4-hbase/hbase-2.6.7` per run (base, or a patched copy for the I/diagnostic arms), fresh conf and data
  dir, `hbase.rootdir` on the local FS; `conf-diff.txt` of every run shows only `hbase.cluster.distributed=true` and
  `hbase.tmp.dir` changed (plus `hbase.rpc.rows.size.threshold.reject=true` in the optional I2-S run only). JDK
  1.8.0_514 (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`), `HADOOP_HOME` unset, `HBASE_OPTS` unset → **CMS + ParNew**
  (`bin/hbase:158-170`). The RS ran in `systemd-run --user --scope -p MemorySwapMax=0` (MemoryMax infinity); ZooKeeper and
  HMaster shipped (no `-Xmx`).
- **RS budgets (resolved, `jcmd VM.flags`):** `HBASE_HEAPSIZE=2g` → MaxHeapSize 2,147,483,648, NewSize 703,922,176,
  OldSize 1,407,909,888 (GC log: old 1,398,144 K, young 629,120 K); `4g`, `8g` as set; **default (unset) → MaxHeapSize
  32,210,157,568 (30.0 GiB)**, MaxNewSize 2,006,515,712. Direct limit unset (= heap) in every arm. RS diagnostics only in
  `HBASE_REGIONSERVER_OPTS`: `-Xloggc:…/gc-rs-%p.log`, PrintGCDetails/DateStamps/ApplicationStoppedTime, NMT summary,
  `-XX:+LogVMOutput -XX:LogFile=…/rs-vm-%p.log` (the VM's own OOM banner, which `hbase-daemon.sh` loses from `.out`), and
  `-XX:+HeapDumpOnOutOfMemoryError` in `diag` and `tr-s-3` only.
- **Data:** `B9Setup` (stock client): table `b9` (family `f`, shipped attributes), one row `r`, one cell `f:q` of 1,048,576
  random bytes (in the memstore: `storeFileCount` 0); table `victim`, 100 rows of 1 KB. B₀ (idle RS live heap, `cal-500k`)
  **36.5 MB**.
- **Clients:** `B9Stock` (`HADOOP_USER_NAME=mallory`, stock shaded 2.6.7 client, default client conf: `hbase.rpc.timeout`
  60,000, retries 15, operation timeout 1,200,000; one `table.get(List<Get>)` of N × `Get("r")`; client `-Xmx8g`). `B9Raw`
  (raw socket, ConnectionHeader with VersionInfo 2.6.7 **always**, one Multi of N Gets per connection, the same
  27,886,420-B request frame on all k connections = **11.15 B per action**; streaming response reader; `-Xmx2g`). Stock
  request ≈ 31 B per action (`queueSize` 74.3 MiB for N = 2.5 M). `VictimProbe` as B6 (user `victim`, one Get every 200 ms,
  3-s RPC timeout). Every server connection is in the audit log as `version=2.6.7 … ugi=mallory` / `ugi=victim`.
- **Instruments:** `/jmx` + RSS every 1 s, `jstat -gcutil` 500 ms, NMT every 5 s, **`jstack` every 2 s (S) / 5 s (B, D)**,
  GC log, VM-output log; `GC.class_histogram` before the attack in CAL runs (B₀) and after the window in surviving runs;
  heap dumps analysed offline (`hprof-stacks.py`, `hprof-histo.py`; the hprofs were deleted after analysis, size and sha256
  prefix in `logs/deleted-dumps.txt`).
- **Patched builds** (separate copies; base `hbase-server-2.6.7.jar` sha256 `c28a65af…`): `patched` = §2.6 intervention
  ([`intervention.diff`](harness/intervention.diff), `d85d2a4f…`; javap: 2 `buildException` calls in
  `doNonAtomicRegionMutation` in base, 1 here), `diagb` = DIAG-B ([`diag-b.diff`](harness/diag-b.diff), `4b50d8ac…`; 2 calls,
  one inside the once-per-region-action branch), and, by **A1**, `render` = base + diagnostic patch R
  ([`diag-r.diff`](harness/diag-r.diff): `MonitoredRPCHandlerImpl.generateCallInfoMap` stores the param's class name instead
  of `param.toString()`, `9f69b03a…`) and `patchedrender` = intervention + R (`42c0e1f5…`).
- **Run window:** the attack phase ends at WINDOW s from the attack start (S tests 300 s, C/I/CAL 120 s, B and T-D 1,200 s,
  C-D/I-D 180 s) or 30 s after the RS process is gone; then the attacker is killed and the RS checked.

### 3.1 Runs and readings

Seconds are from the attacker's start (`T_MULTI`; the stock client spends ≈ 11–13 s building and sending 2.5 M Gets before
the RS's `Large batch operation detected … Requested Number of Rows: 2500000` WARN). **Exit** = RS process gone; every exit
except tr-d-1 (a ZooKeeper-expiry abort, its row) was the VM's own `# java.lang.OutOfMemoryError: Java heap space` + `-XX:OnOutOfMemoryError="kill -9 %p"  Executing … kill -9`
(VM-output log) and `Killed` in `.out`; no kernel OOM-killer line in any run. **Live** = heap after the last Full GC.
**Probe** = victim Gets OK / total after the attack start (before it 140–141 / 140–141 in every run). `responsesize` = the
RS's `(responseTooLarge)` WARN (pb + cell block), logged only when a loop completed.

| Run | Arm | Heap | Build · client · N × k | Endpoint | Key readings |
|---|---|---|---|---|---|
| cal-500k | CAL | 2 GiB | base · stock · 500 k | none (RS up 120 s) | 6 client rounds (≈ 25 s apart; RS processing 2.9–4.2 s each), `responsesize` 481,769,596 (round 1) = 104,860,300 cells + **376,909,296 pb = 753.97 B per refused action** (499,900), then 499,800 … ; live after Full GC ≤ 821 MiB; probe 597/597; B₀ 36.5 MB |
| cal-1m | CAL | 2 GiB | base · stock · 1 M | **heap OOM → exit +23.6 s** (O1b) | the loop **completed** (`responseTooLarge & TooSlow`, processing 13,954 ms, `responsesize` 858,769,596 = cells + 753,909,296 pb), then `Java heap space` while the response was being built/serialized (jstack: no handler in the loop at +21 s; report thread rendering); live 1,320 MiB; probe 69/130 |
| ts-1 | **T-S** | 2 GiB | base · stock · 2.5 M | **heap OOM → exit +34.2 s** | loop in every jstack from +13 s; no `responseTooLarge` (loop not completed); live 1,522 MiB; probe 95/157 |
| ts-2 | T-S | 2 GiB | same | **heap OOM → exit +79.9 s** | live **1,726.6 MiB**, 39 Full GCs, worst 60 s 58.7 s stopped; probe 153/214 |
| ts-3 | T-S | 2 GiB | same | **heap OOM → exit +22.1 s** | live 1,389 MiB; probe 78/140 |
| diag | DIAG | 2 GiB | same + `HeapDumpOnOutOfMemoryError` | **heap OOM → exit +38.2 s** | dump 1,881,306,224 B (`801727f9…`): see V5 / §3.2 note 1 — **OOM raised by `regionserver/pc99:16020` (report thread, D10)** while the handler was in `buildException` ← `doNonAtomicRegionMutation:848` with **831,620 refusal pairs** (byte[690] 592,113,440 B + `NameBytesPair` 33,264,840 + `ResultOrException` 46,576,376 + `LiteralByteString` 19,967,064 = 691.9 MB, **832.0 B per pair**), D5 (2.5 M each of `Get`, `TimeRange`, `Action`, `ByteInputByteString`) 520.0 MB = 208 B/action, `char[]` 307.2 MB (the rendering) |
| cs-1, cs-2, cs-3 | **C-S** | 2 GiB | base · stock · 250 k | **none** 3/3 | 13 rounds each in 120 s, `responsesize` 293,269,595 (round 1) = cells + **188,409,295 pb = 753.9 B per refusal** (249,900), then 249,800 … ; live after Full GC 32–89 MiB; histogram after the window 33 MB; RS up; probe 609/609, 604/604, 610/610 (p99 ≤ 152 ms) |
| is-1, is-2, is-4 | **I-S** | 2 GiB | patched · stock · 2.5 M | **none** | 6 rounds each, `responsesize` 257,741,743 = cells + **152,881,443 pb = 61.2 B per refusal**; live ≤ 835 MiB; RS up; probe 596/596, 608/608, 601/601 |
| is-3 | I-S | 2 GiB | same | **heap OOM → exit +96.0 s** | 5 complete rounds; died in round 6 with the report thread rendering the request while the handler waited on the status lock in `CallRunner.run:154` (`markComplete`); live 976.8 MiB (§3.2 note 1) |
| is-5, is-6 | I-S | 2 GiB | same | **heap OOM → exit +19.6 / +19.1 s** | round 1: the loop **completed** (358 / 385 ms; `responseTooLarge` 257,741,743), then the handler blocked in `markComplete` behind the report thread rendering (jstack +13.3, +15.5 s), `Java heap space`; live 976.4 MiB |
| raw-s | RAW-S | 2 GiB | base · raw · 2.5 M × 1 | **heap OOM → exit +227.4 s** | GC thrash first (128 Full GCs, 64 CMF, worst 60 s 54.8 s stopped; probe 451/507, p99 1.6 s); request 27,886,420 B; attacker `EOFException` |
| diag-b | DIAG-B | 2 GiB | diagb · stock · 2.5 M | **heap OOM → exit +15.1 s** (O1b) | loop with one reused pair done in 374 ms, `responsesize` **1,990,172,444** (= cells + 1,885,312,144 pb, 754.2 B per refusal), then `Java heap space` building the serialized copy (U2 alone); not counted |
| i2-s | I2-S | 2 GiB | base + reject flag · stock · 2.5 M | none | `Rejecting large batch operation … Requested Number of Rows: 2500000 , Size Threshold: 5000` (10 rejections, client retries every ≈ 10 s, `operationsToReplay=2500000`): **useful work stops**; RS up; probe 601/601; not counted |
| tr-s-1, tr-s-2 | **TR-S** (A1) | 2 GiB | render · stock · 2.5 M | **heap OOM → exit +198.5 / +199.1 s** | handler in `buildException` in every jstack; GC thrash from ≈ +60 s (96 / 104 Full GCs, worst 60 s ≥ 61 s), live = capacity (1,979.6 MiB); no `responseTooLarge`; probe 280/341, 283/346 |
| tr-s-3 | TR-S (A1) | 2 GiB | same + heap dump | **heap OOM → exit +223.2 s** | dump 2,494,331,178 B (`241e38c0…`): **1,682,897 refusal pairs** (byte[690] 1,198,222,664 + `NameBytesPair` 67,315,920 + `ResultOrException` 94,247,888 + `LiteralByteString` 40,397,520 = **1.400 GB, 832.0 B per pair**), D5 2.96 M × `Get`/`TimeRange`/`Action`/`ByteInputByteString` 616.6 MB, `char[]` only 5.8 MB (no rendering); estimated shallow total 1,978 MiB (= the heap); first OOM raised by a Jetty thread serving the `/jmx` sampler |
| ir-s-1, ir-s-2, ir-s-3 | **IR-S** (A1) | 2 GiB | patchedrender · stock · 2.5 M | **none** 3/3 | 6 rounds each, `responsesize` 257,741,743 (61.2 B per refusal); live 834.2–834.4 MiB; RS up; probe 600/600, 600/600, 601/601 |
| b-4g | **B** | 4 GiB | base · raw · 2.5 M × 3 | **heap OOM → exit +959.8 s** | GC thrash (257 Full GCs, 129 CMF, worst 60 s 64.6 s); live 3,959 MiB = capacity; 3/3 connections `EOFException`; probe 409/504 (p99 7.0 s) |
| b-8g | B | 8 GiB | base · raw · 2.5 M × 6 | **no endpoint in the 1,200-s budget** (O4) | GC thrash from ≈ +100 s: 161 Full GCs, 1,108 s of 1,226 s in Full GC; probe 443/504 (p99 12.9 s); histogram at the window end (RS up): **6,644,225 byte[] = 4.74 GB** + 6.64 M `ResultOrException`/`NameBytesPair`/`LiteralByteString` = **5.54 GB of refusal pairs**, D5 15.0 M raw `Get`/`Action`/`ByteInputByteString` 2.40 GB (160 B/action), `char[]` 0.31 GB; total live 8.38 GB; the VM raised `Java heap space` ≈ 1.5 min after the window, during the harness stop (not counted) |
| b-16g | B | 16 GiB | — | not run | §2.9: the search stops at the first budget that does not fail (b-8g) |
| td-1, td-2, td-3 | **T-D** | 30 GiB (default) | base · raw · 2.5 M × 30 | **no OOM in the 1,200-s budget; GC service loss (O4) and ZooKeeper-expiry abort (O5)** 3/3 | all 30 handlers in `buildException` ← `doNonAtomicRegionMutation` in every jstack; GC stopped **≥ 96.9 % of +60…+1,200 s** (1,105–1,107 s), a 60-s window ≥ 90 % from +27–30 s; 34/35/36 Full GCs (19 CMF each), 34–36 pauses of 20–69 s each; live after Full GC 30,173–30,226 MiB of 30,527; the master expired the RS (`Processing expiration` + `ServerCrashProcedure`, carrying `hbase:meta`) at **+189.5 / +349.2 / +377.8 s**, the RS logged `***** ABORTING region server … received expired from ZooKeeper` at **+212.7 / +357.9 / +422.4 s** (negotiated session timeout 90,000 ms) and `STOPPED`, but its JVM kept thrashing with the handlers in the loops to the window end; 0/30 responses; histogram at the window end (td-3): **22.0 M byte[] 15.67 GB + `ResultOrException` 1.23 + `NameBytesPair` 0.88 + `LiteralByteString` 0.53 = 18.3 GB of refusal pairs**, D5 75.0 M raw `Get`/`Action`/`ByteInputByteString` 12.0 GB (160 B/action), `char[]` 0.80 GB, total 31.7 GB (td-1, td-2 the same within 0.1 GB); probe 92/240, 78/228, 85/233 |
| cd-1, cd-2, cd-3 | **C-D** | 30 GiB | base · raw · 250 k × 30 | **none** 3/3 | 30/30 responses each (all by +22.4–23.4 s): 100 results + 104,860,300-B cell block + 249,900 refusals, value 690 B, **753.9 B pb per refusal**; peak heap 16.4–16.7 GiB, 1 Full GC; RS up at 180 s; probe 808/810, 796/800, 808/810 |
| id-1, id-2, id-3 | **I-D** | 30 GiB | patched · raw · 2.5 M × 30 | **none** 3/3 | 30/30 responses each (by +64.6–69.5 s): 100 results + 2,499,900 refusals, value 0 B, **61.2 B pb per refusal** (`responsesize` 257,741,743); peak heap 23.6–25.7 GiB, 1–2 Full GCs; RS up at 180 s; probe 723/725, 686/690, 689/692 |
| tr-d-1 | **TR-D** (A1) | 30 GiB | render · raw · 2.5 M × 30 | **no OOM; ZooKeeper-expiry abort, RS exit +228.8 s** (O5 after O4) | handlers in `buildException` in every jstack; GC stopped 116 s of +60…+180 s (each 60-s window ≥ 90 % from +53 s), 3 Full GCs (2 CMF), old generation full at the last GC (29,495,743 K of 29,495,744 K); master `Processing expiration` +145.3 s, RS `***** ABORTING … received expired from ZooKeeper` +190.9 s, `Region server exiting … HRegionServer Aborted` and the shutdown hook +226.9 s; **no `OutOfMemoryError`** in the RS log, `.out` or VM-output log; 30/30 connections `EOFException`; probe 86/171. A1 predicted a heap OOM: not met; with D10 removed the default-heap outcome is the same as T-D |

**U against K and C.** C = 104,857,600 B of result cells + one action (the cap holds: every completed loop returned
exactly 100 results and a 104,860,300-B cell block). K (`responseCellSize` + `responseExceptionSize`) exceeds C after the
100th Get in every arm and only re-trips the same check. U, measured apart from K: **per refused action 832.0 B retained
(U1, two heap dumps: `diag`, `tr-s-3`) + 753.9–754.2 B serialized (U2, `responsesize` of cal-500k, cal-1m, C-S, C-D,
diag-b; the raw reader's pb bytes / refusals in C-D)**, against the design's 837 + 754 B; the first pair's text is 690 B
(raw reader, C-D). In the test arms U1 alone reached 0.69 GB (diag, with D10 co-resident), 1.40 GB (tr-s-3, 2 GiB),
5.54 GB (b-8g, 8 GiB) and 18.3 GB (td-1/2/3, 30 GiB): **U > C with K > C** — "Bypass — enforcement failure" as designed.
With the pair reused or shortened, the same multi's responses are 1,885,312,144 B (DIAG-B, U2 alone; still an OOM at
2 GiB) or 152,881,443 B (I arms, 61.2 B per refusal), and after every surviving run the RS's live heap is ≈ 33 MB.

**Co-resident holders (recorded, not counted as B9's).** D5 (the parsed request, `hbase:B4`'s holder): 208 B per stock Get
action (`Get` 80 + `TimeRange` 48 + `Action` 48 + `ByteInputByteString` 32; diag) and 160 B per raw Get action (b-8g,
td-1/2/3), i.e. 0.52 GB per stock 2.5 M-Get call and 12.0 GB for the 30 raw calls of T-D. **D10 (new, A1):** the RS report
thread's text rendering of every in-flight RPC param (below and §3.2 note 1): 0.31 GB of `char[]` in the diag dump and
0.73–0.80 GB in the td-1/2/3 histograms; it raised the OOM in diag and is the only allocator seen at the OOM in is-3, is-5
and is-6.

### 3.2 Deviations from the design and notes

1. **A co-resident holder the design did not name (D10; amendment A1, 01:30, before the readings it affects).** Every
   3 s (`hbase.regionserver.msginterval`, default) `HRegionServer.run` → `tryRegionServerReport` → `buildServerLoad:1580`
   → `TaskMonitor.getTasks` clones each RPC handler's status; for a RUNNING handler `MonitoredRPCHandlerImpl.clone:57` →
   `generateCallInfoMap:253` calls `param.toString()`, i.e. protobuf `TextFormat` of the whole in-flight `MultiRequest`
   (2.5 M actions → hundreds of MB of `char[]` with `StringBuilder` doubling), holding the handler's status monitor while
   it renders. jstack shows it rendering in every sample in which a handler is in the refusal loop (cal-1m, ts-1..3, diag,
   b-8g: 157 of 166 samples, td-1/2), and in is-3/5/6 while the handler, its loop already finished, waited for that monitor
   in `CallRunner.run:154`. It raised the first OOM in diag (dump) and is the only plausible allocator in is-3/5/6 (live
   ≈ 976 MiB, no handler allocating). A1 therefore expanded I-S to 6 runs and added the render-removed pair TR-S / IR-S
   (build `render` / `patchedrender`) and one TR-D run; the frozen arms ran unchanged and are counted as designed.
2. **n\* (refusals at the OOM) and D5.** With D10 present the 2 GiB heap failed at 0.83 M refusals (diag; predicted
   1.38–1.98 M); with D10 removed at **1.68 M** (tr-s-3), inside the prediction. D5 per stock action 208 B (predicted
   150–250); per raw action **160 B** (predicted 80–150), so the D arm's parsed requests (12.0 GB) took more of the heap than
   the design's 30 × (0.19–0.35) GB.
3. **Time to the endpoint.** T-S exits at +22–80 s (≤ 2 min as predicted). Without D10 (TR-S) and with the raw client
   (RAW-S) the 2 GiB RS first thrashed in back-to-back Full GCs (O4) for ≈ 2–3 min and exited at +198–227 s. At 4 GiB
   (k = 3) the exit came at +960 s after 15 min of thrash; at 8 GiB (k = 6) and at the default 30 GiB (k = 30) the RS
   was still thrashing at the 1,200-s budget (O4, no OOM): the heap was full of live pairs and parsed requests, each Full
   GC (20–69 s at 30 GiB) recovered only the per-action transients (D7), and the loops advanced a few refusals per GC
   cycle. The design predicted an OOM within 10 min at 30 GiB; it did not come within the 20-min stopping budget.
   Instead, at 30 GiB the back-to-back pauses expired the RS's ZooKeeper session (negotiated 90 s): the master declared
   the RS dead and scheduled its `ServerCrashProcedure` (it carried `hbase:meta`) at +189.5 / +349.2 / +377.8 s and the
   RS logged `ABORTING … received expired from ZooKeeper` at +212.7 / +357.9 / +422.4 s (td-1/2/3; O5, which §2.8 records
   as its own outcome, not an OOM). In T-D the aborted JVM kept thrashing with its handlers in the loops to the window
   end; in TR-D (A1) it completed the abort and exited at +228.8 s. No run at 4 GiB or 8 GiB, and no C or I run, lost its
   session.
4. **b-16g not run.** §2.9 stops the search at the first budget that does not fail (b-8g). The chain driver was stopped
   with its STOP file after b-8g and restarted with the D spec only (no run was interrupted). In b-8g the VM raised
   `Java heap space` ≈ 1.5 min **after** the window (during the harness stop, after the attacker was killed and the
   histogram taken); outside the budget, not counted.
5. **Harness fixes (no frozen item changed):** `-XX:LogFile=…%p` expands to `rs-vm-pid<N>.log`, so the `rs-vm.log` link
   and the endpoint grep missed the VM banner in cal-1m and ts-1; fixed in `run.sh` (copy + rename) before cs-1, the two
   links repaired by hand and their banners read from the files (both `Java heap space` + `kill -9`). The summary regex
   missed the `(responseTooLarge & TooSlow)` form of the WARN (cal-1m, C-D); those lines were read directly. Each run
   executed a private copy of `run.sh`.
6. **Run windows.** C-D and I-D used a 180-s window (the design asks for the RS up 120 s; 180 s is stricter and lets all
   30 responses finish); B and T-D 1,200 s (§2.9's 20 min).
7. **Stock-client rounds.** In surviving stock arms the client resent the refused remainder at once (N − 100 per round, as
   §2.1 step 7 says): cal-500k 6 rounds, C-S 13, I-S/IR-S 6 per 120 s; a round took ≈ 9–25 s, mostly on the client
   (building and parsing ≥ 250 k exceptions; client heap up to 5.6 GiB of its 8 GiB).
8. **Optional arms.** DIAG-B ran (U2 alone is an OOM at 2 GiB: one 1.89 GB serialized copy); I2-S ran (the reject flag
   stops the multi before any action, the RS survives and the client's batch never completes: useful work stops);
   D-2BIG (optional, last) was not run: the D arm already showed the default-heap outcome (GC thrash, no OOM in 20 min) at 30 × 2.5 M, and the node budget went to the A1 runs.
9. **Victim probe.** Every exit was followed by probe errors to the end of the run; in the GC-thrash phases the probe
   mostly failed on its 3-s timeout (td-1/2/3: 92/240, 78/228, 85/233 OK after the start; b-8g p99 12.9 s); in every C, I, IR and
   CAL-500k run ≥ 99.7 % succeeded.
10. **Memstore metric.** `memStoreSize` read 0 at setup (the region metrics refresh every 10 s), `storeFileCount` 0: the
    1 MiB row was in the memstore, as designed (the 100 executed Gets returned it).
11. **A1 predictions against the readings.** TR-S: heap OOM 3/3 as predicted and n = 1.68 M (tr-s-3) inside the predicted
    1.2–1.9 M, but the exits came at +198–223 s after ≈ 2 min of GC thrash (predicted ≤ 2 min), and the first OOM in the
    tr-s-3 dump was raised by a Jetty thread serving the harness's `/jmx` sampler, not by the handler (with the heap full of
    live pairs, whichever thread allocates next raises it). IR-S: survives 3/3 as predicted. TR-D: predicted a heap OOM;
    it ended like T-D instead (GC service loss, ZooKeeper-expiry abort, no OOM). I-D had no failure, so no IR-D run was
    needed. The A1 runs used the frozen loads, heap, client and window; only the build differs (patch R).

## 4. Conclusion (stage 2)

**Verdict: true positive.** Protocol status **`verified-OOM · deployment`** at the 2 GiB RegionServer heap (stock client),
heap boundary **4 GiB** (b-4g OOM; b-8g GC service loss without OOM within the 20-min budget); at the shipped default heap
(30 GiB) the same request shape ends in **`verified-gap · service-loss · deployment`** with the RegionServer aborted by
ZooKeeper session expiry (O4 + O5), not an OOM (§2.8: O5 is recorded as its own outcome). V4 at 2 GiB rests on the
amendment-A1 pair (see the table and owner question 1).

| | Requirement | Met? | Evidence (runs) |
|---|---|---|---|
| V1 Repetition | ≥ 3 failing runs from clean starts | **yes** | 2 GiB: T-S **3/3** heap OOM (ts-1/2/3, +34.2/+79.9/+22.1 s); also diag, TR-S 3/3, RAW-S, b-4g. Default heap: T-D **3/3** GC service loss + ZooKeeper-expiry abort (td-1/2/3), no OOM in 1,200 s |
| V2 Matched control | nearest control ≥ 3, same budget/build, no endpoint | **yes** | C-S **0/3** (cs-1/2/3: 250 k Gets, 13 rounds each, 753.9 B per refusal, live ≤ 89 MiB, probe 100 %); C-D **0/3** (cd-1/2/3: 30 × 250 k, peak heap 16.4–16.7 GiB, 30/30 responses each, probe ≥ 99.5 %) |
| V3 Measurement | U apart from K | **yes** | U1 832.0 B retained per refused action from two heap dumps (diag 831,620 pairs; tr-s-3 1,682,897 pairs = 1.40 GB) and the b-8g / td histograms (5.54 GB, 18.3 GB of pairs); U2 753.9–754.2 B per refusal from `responsesize` (cal-500k, cal-1m, C-S, diag-b) and the raw reader (C-D); K = 100 results / 104,860,300-B cell block in every completed loop (C held) |
| V4 Intervention | intervention removes the endpoint ≥ 3 runs at matched load | **yes, by the A1 pair** (qualified) | Designed I-S (shortened pair): **3/6** survive (is-1/2/4); is-3/5/6 died with B9's loop finished (handler waiting in `markComplete`) and the RS report thread rendering the 2.5 M-action request (co-resident holder D10, §3.2 note 1). With D10 removed by diagnostic patch R: **TR-S 3/3 OOM vs IR-S 0/3** (same N, heap, client; 1.68 M pairs in the tr-s-3 dump). Default heap: I-D **0/3** endpoints (id-1/2/3: 30/30 responses, 61.2 B per refusal, peak heap 23.6–25.7 GiB) against T-D 3/3; TR-D (D10 removed) ended like T-D |
| V5 Initiating failure | first error + thread/stack; histogram/dump with the holder | **yes** | Every 2 GiB and 4 GiB exit: VM `java.lang.OutOfMemoryError: Java heap space` + `-XX:OnOutOfMemoryError="kill -9 %p"` (VM-output log) with the handler in `buildException` ← `doNonAtomicRegionMutation:848` in the last jstack; the raising thread is whichever allocates when the heap is full of live pairs (diag dump: the report thread, D10; tr-s-3 dump: a Jetty `/jmx` thread; ts-1/2/3 not dumped), and the dumps show the refusal pairs as the largest holder (tr-s-3: 1.40 GB of a 1.98 GB heap). Default heap: GC log over the window (td-1/2/3: 96.9–97.1 % of +60…+1,200 s stopped; tr-d-1 97 % of +60…+180 s), histograms with 18.3 GB of pairs (td-1/2/3) and the RS's `ABORTING … received expired from ZooKeeper` |
| V6 Default constraints | every capacity constraint at its default | **yes** | `conf-diff.txt` of every test run: only `hbase.cluster.distributed`, `hbase.tmp.dir`; the multi cap 100 MiB, call queue 1 GiB, max request 256 MiB, reject flag `false` at their defaults (§2.3, as run) |
| V7 Acceptable budget | ≥ 512 MiB; 2 GiB ideal; search upward | **yes** | 2 GiB (ideal) OOM 3/3; 4 GiB OOM (b-4g, k = 3); 8 GiB (k = 6) and the default 30 GiB (k = 30): GC service loss without OOM within the 20-min budget → heap boundary 4 GiB |

**Result:** At a 2 GiB RegionServer heap one stock-client batch Get of 2.5 M actions kills the RegionServer with `Java
heap space` 3/3 (+22–80 s; 0.8–1.7 M refusal pairs at 832 B each), the 250 k control survives 3/3 and the shortened-pair
build survives 3/3 once the report thread's request rendering is removed; up to 4 GiB the endpoint is an OOM. At the
default 30 GiB heap 30 raw multis of 2.5 M Gets fill it with ≈ 18 GB of pairs and the RegionServer is lost 3/3 to GC
thrash (≥ 96.9 % stopped) and a ZooKeeper-expiry abort (+213/+358/+422 s) without an OOM, control and intervention 0/3.

**Reason.** The multi response cap does trip after the 100th Get (K > C in every arm; the 100 results and their
104,860,300-B cell block are exactly C), but the refusal path keeps allocating: for every remaining action it rebuilds a
`NameBytesPair` with the 690-B stringified stack (832 B retained per action, measured in two dumps) and the serialized
response holds another 754 B per action, and nothing bounds the number of actions (the 5,000-row threshold only warns).
One 2.5 M-action multi from the stock client is therefore enough to exhaust a 2 GiB heap (T-S 3/3), while the same path at
one tenth of the actions survives (C-S 0/3), and replacing the per-action pair with one 0-B-value pair removes the
endpoint (IR-S 0/3 vs TR-S 3/3; I-D 0/3 vs T-D at 30 GiB). The designed I-S arm alone is 3/6 because a second holder,
the RegionServer report thread's text rendering of every in-flight RPC param (D10, every 3 s), co-allocates with the
2.5 M-action request even after B9's pairs are gone; that holder is not B9's claim and is proposed separately. At the
default heap the pairs (18 GB) plus the parsed requests (12 GB, B4's holder) fill the heap; CMS then runs back-to-back
20–69 s full collections that recover only the per-action transients, the ZooKeeper session expires and the master
starts crash recovery for the RS, so the outcome there is service loss and loss of the RegionServer, not an OOM.

**Owner questions.** (1) Accept V4 on the A1 pair (TR-S 3/3 vs IR-S 0/3 at 2 GiB, plus I-D 0/3 at 30 GiB) with the
designed I-S at 3/6 attributed to D10? *Recommendation: yes; the failing I-S runs died with B9's loop finished (is-5/6:
`responseTooLarge` at 61.2 B per refusal logged before the OOM) and the report thread rendering, and the status stays
`deployment` because patch R is used only in attribution arms, never in the test arm.* (2) Record the default-heap
outcome as `verified-gap · service-loss` with the ZooKeeper-expiry abort (O5) noted, and the Result phrase naming the
4 GiB boundary? *Recommendation: yes (§2.8 lists O5 as its own outcome; the design's predicted 30 GiB OOM did not come in
20 min).* (3) Add D10 (report-thread `param.toString()` of every running handler's request in
`MonitoredRPCHandlerImpl.generateCallInfoMap`) as a new HBase holder/candidate? *Recommendation: yes, as its own
candidate (careless-client reachable, string rendering of a value built whole: CP-12); not part of B9.*

**Node state after stage 2:** all processes stopped (no HBase/ZooKeeper/harness JVM, no listener on 2181/16000–16030, no
`b9-rs-*` scope); the patched distribution copies deleted; kept `/mydata/jingsong-oom-hbase/B9/` (304 MB: `runs/` with GC,
daemon, VM-output, jstack, jmx and probe logs and histograms; `harness/` with the patched sources; `excerpts/`); no hprof
kept (`logs/deleted-dumps.txt`). Node lock `/mydata/s4/NODE-LOCK` released 2026-12-09 04:40:47 MST.
