# B6 — hbase.server.scanner.max.result.size: a connection header without VersionInfo turns off the multi response cap, so one ≈ 30 KB multi of 2,400 Gets of a 1 MiB row makes a RegionServer handler build a ≈ 2.3 GiB cell block  <!-- file: hbase/cases/hbase.server.scanner.max.result.size--header-without-VersionInfo-skips-multi-cap/hbase.server.scanner.max.result.size--header-without-VersionInfo-skips-multi-cap.md -->

| Field | Value |
|---|---|
| Case ID | `B6` = `hbase:B6` (B = bypass case; README "ID prefixes"; the number is the wave-1 rank, `../../wave1-plan.md`) |
| From | `hbase:OC-314` of the phase 1 OOM candidate list (triage rank 6 of 2026-12-08; duplicate group §1 item 6, one row) |
| Phase-1 case file | [`hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous.md) (Jingsong, order 82; no stage-4 result) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7`, `~/hbase-2.6.7`); built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514` |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | `pending` |
| Verdict | `pending` |
| Client type | malicious — a hand-built connection header that leaves out VersionInfo (raw socket), then a hand-built multi of thousands of Gets of one big row aimed at one RegionServer (README scope rule, owner 2026-12-08). A careless form exists and is noted, not relied on: a pre-1.2 or third-party client (the server names asynchbase, `RSRpcServices.java:859-864`) sending a legitimately large batch Get |

## Summary

- **Conclusion (stage 2):** `pending`.
- **Hypothesis under test (stage 1):** the RegionServer's only per-call bound on a multi response is the check at
  `RSRpcServices.java:823-827`, which caps result cell bytes at `hbase.server.scanner.max.result.size` = 100 MiB per call.
  Its first conjunct is `context.isRetryImmediatelySupported()`, which is true only when the client's connection header
  carries VersionInfo ≥ 1.2 (`ServerRpcConnection.java:135`, `:475-478`; `VersionInfoUtil.java:40-66`). A client that
  sends no VersionInfo (any user name, default `simple` auth) is exempt: every Get of its multi runs, every result is kept
  (`RSRpcServices.java:929-939`), and after the call the handler encodes all of them into one cell block
  (`ServerCall.java:307-312`, `CellBlockBuilder.java:214-223`): 65 KiB buffers, the first ≈ 118 MiB from the shared
  direct pool and the rest on the heap (`ByteBuffAllocator.java:183-186`, `:284-297`). Nothing else on the path bounds the
  number of Gets (the 5,000-row threshold only warns, `RSRpcServices.java:2716-2736`) or their total size.
- **Predicted endpoint:** heap exit. At a 2 GiB heap one multi of 2,400 Gets of one 1 MiB row (≈ 30–40 KB on the wire)
  ends in `java.lang.OutOfMemoryError: Java heap space` (or `GC overhead limit exceeded`) in an
  `RpcServer.default.FPBQ.Fifo.handler` thread inside `ServerCall.setResponse` → `buildCellBlockStream` →
  `ByteBuffAllocator.allocateOnHeap`, after ≈ 1,650–2,000 Gets are encoded; the RegionServer exits
  (`-XX:OnOutOfMemoryError="kill -9 %p"`, and `RSRpcServices.exitIfOOME` → `Runtime.halt(1)`, `RSRpcServices.java:1638-1659`)
  within seconds. At the shipped default heap (30 GiB on these nodes) 30 concurrent multis of 1,900 Gets each (one per
  handler; ≈ 1.86 GiB each, 55.7 GiB in all) end the same way. Matched control (the same bytes plus VersionInfo
  "2.6.7") and intervention (the guard removed in a patched build) stay at ≈ 100 MiB per call and survive.
- **Root cause claimed:** bypass by an exempt mode: the cap that HBASE-14946 added for multi responses is skipped for
  any connection that does not claim version ≥ 1.2, a backward-compatibility exemption (HBASE-14946 discussion) that the
  client chooses itself and that no shipped document mentions. This case's holder is the result cell block built with
  the cap **off**; `hbase:OC-309` (rank 9) is the cap **tripping** (stringified exception pairs) and is not tested here.

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-09)

> | OC-314 | 2026-12-08 | `hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous` | guided | RegionServer: The multi cap applies only when the connection supports RetryImmediately. That flag is false for any client whose connection header lacks VersionInfo or reports a version below 1.2, which covers asynchbase-style third-party clients the server code itself mentions. For those clients the whole multi response is built in one piece. The 5,000-row batch threshold only logs a warning by default. One 5,000-Get batch of 64 KiB rows holds about 330 MB, and nothing limits a larger batch. [details](runs/p1-hbase-2026-12-08.md#oc-314) | CP-10, CP-2 | open |

Details (`runs/p1-hbase-2026-12-08.md#oc-314`), in short: guard at `RSRpcServices.java:823-827`; flag false by default
(`ServerRpcConnection.java:135`), set only from VersionInfo ≥ 1.2 (`:475-481`); `ServerCall` copies it, no connection →
false (`ServerCall.java:139-143`); every Get's `Result` goes into `cellsToReturn` (`RSRpcServices.java:930-939`) and is
encoded into one cell block (`ServerCall.java:306-321`); `hbase.rpc.rows.warning.threshold` = 5000 only warns unless
`hbase.rpc.rows.size.threshold.reject` (default `false`); request cap 256 MiB; row bounded only by
`hbase.table.max.rowsize` = 1 GiB per family. "4,999 Gets × 64 KiB rows ≈ 330 MB … 20,000 Gets ≈ 1.3 GB with only a
warning log."

Triage (`runs/triage-2026-12-08.md`): duplicate group §1 item 6 ("RS multi response cap skipped for a connection whose
header has no VersionInfo ≥ 1.2", OC-314 only); §3 rank 6: class B, RS, single node, "unauth. with a hand-built connection
header without VersionInfo [table reader]", malicious, "one multi of 2,000 Gets of the same 1 MiB row (a request of about
100 KB) builds a 2 GiB result plus its cell block in one handler. Run: seconds, once one row is written. Heap endpoint,
handler halt." Overlaps: OC-411 (each Get is a whole row), OC-309 (the same cap). §4 source check: the flag is set only
inside `if (connectionHeader.hasVersionInfo())` (`:476-478`); the cap condition starts with it (`RSRpcServices.java:824`).
Wave plan row 6: "raw header + stock multi; 4–6 h".

**Checked against the source (§2.1), three corrections to the row and triage:**
- **"builds a 2 GiB result plus its cell block":** the results are not copies. Each `Result` references the stored cell
  (memstore here); the per-Get retained objects are small (`Result`, its cell array, and a `RegionScannerImpl` kept open
  by the multi's `RegionScannersCloseCallBack` until the call completes, `RSRpcServices.java:2685-2700`, `:2934-2941`).
  The bulk is **one** copy, the encoded cell block; a **second**, direct copy of the same size is made by Netty when the
  response is written (§2.1, domain D3). The 2 GiB figure stands for the cell block alone.
- **A response cannot usefully exceed 2 GiB:** `ByteBufferListOutputStream.size()` and the response `totalSize` are
  `int`s (`ByteBufferListOutputStream.java:67-79`; `ServerCall.java:432-433`). The default-heap arm therefore uses many
  concurrent multis of ≤ 1,900 Gets (≈ 1.86 GiB each), not one larger multi.
- **The 2 GiB-heap arm needs > 2,000 Gets for margin:** ≈ 118 MiB of the cell block lands in the shared direct pool and
  the baseline is unknown (§2.4); the test arm uses 2,400 Gets, and 2,000 is a calibration step.

### 1.2 Overlaps and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-314` | multi result cell block built with the cap **off** (no VersionInfo ≥ 1.2) | yes (primary) |
| `OC-309` (rank 9) | after the cap **trips**, one stringified `MultiActionResultTooLarge` pair per further action | **no**. It appears only in this case's control and intervention arms, at ≈ 2,300 pairs (≈ 2 MB), and is recorded there as a side reading, not tested |
| `OC-411` (rank 7) | one Get of a ≈ 1 GiB row | **no**. Rows here are 1 MiB, 1/1024 of `hbase.table.max.rowsize` |
| `OC-181` (rank 5) | responses pinned in Netty's outbound buffer by a client that does not read | **no**: the harness reads and discards every response at full speed, so the outbound buffer drains; the endpoint is reached while the handler is still building |
| `OC-196` (rank 4) | heap of a parsed request | **no**: the requests here are ≈ 30–40 KB |

Stage 1 changes no Status in the repository; the coordinator marks `OC-314` `picked: hbase:B6`.

### 1.3 Phase-1 case and stage 4

- **Phase-1 case** (order 82, autonomous; estimate `positive`): constraint `hbase.server.scanner.max.result.size` =
  104857600 (`HConstants.java:796`, `hbase-default.xml:1587-1594`), check `RSRpcServices.java:823-827` in
  `doNonAtomicRegionMutation`. Its A3 step 7 names the exemption ("`isRetryImmediatelySupported()` is true only for
  clients that report version ≥ 1.2 … Any 2.6.7 client qualifies") and its bypass list names one-action overshoot,
  single-row `get`, atomic/conditioned actions, coprocessor calls, `context == null` and per-call scope. A5 cites
  `TestMultiRespectsLimits` (cap at 90 bytes). It does not test a client without VersionInfo.
- **Stage 4:** none for order 82 (no `results/<stem>.md`, no `case-notes.md` row).

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-09 (≈ 04:50 UTC), public REST API `https://issues.apache.org/jira/rest/api/2/search`, requests ≥ 3 s
apart. Raw JSON in `jira/` in this folder (`q1.json`–`q11.json`, issue files `<KEY>.json`).

| # | JQL | Hits | On point |
|---|---|---|---|
| q1 | `project = HBASE AND text ~ "retryImmediatelySupported"` | 0 | — |
| q2 | `project = HBASE AND text ~ "MultiActionResultTooLarge"` | 12 | HBASE-14946 (origin of the cap), HBASE-23158, HBASE-26122 related; rest off point |
| q3 | `project = HBASE AND text ~ "VersionInfo" AND text ~ "multi"` | 8 | HBASE-14946; rest off point |
| q4 | `project = HBASE AND summary ~ "multi" AND (summary ~ "OOM" OR summary ~ "OutOfMemory" OR summary ~ "memory" OR summary ~ "heap")` | 1 | none (HBASE-10263, block cache) |
| q5 | `project = HBASE AND (summary ~ "multi" OR summary ~ "batch") AND (summary ~ "max result size" OR summary ~ "response size" OR summary ~ "large response")` | 1 | HBASE-14946 |
| q6 | `project = HBASE AND text ~ "asynchbase" AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "result size")` | 9 | none (0.9x-era client issues) |
| q7 | `project = HBASE AND text ~ "\"hbase.server.scanner.max.result.size\"" AND text ~ "multi"` | 3 | HBASE-23158 related (cap trips too early for memstore cells); HBASE-27558 related |
| q8 | `project = HBASE AND text ~ "RetryImmediatelyException"` | 8 | HBASE-14946, HBASE-21976 related (client retry handling) |
| q9 | `project = HBASE AND (text ~ "connection header" OR text ~ "ConnectionHeader") AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "denial of service")` | 4 | none |
| q10 | `project = HBASE AND (summary ~ "multiget" OR summary ~ "multi get" OR summary ~ "batch get") AND (text ~ "OutOfMemoryError" OR text ~ "OOM")` | 1 | none (HBASE-7251, logging) |
| q11 | `project = HBASE AND text ~ "hbase.rpc.rows.size.threshold.reject"` | 5 | HBASE-24024 related (optional row-count reject, off by default) |

Closest issues, read in full:

| Issue | State | Match | Note |
|---|---|---|---|
| HBASE-14946 "Don't allow multi's to over run the max result size." | Fixed 1.2.0/1.3.0/2.0.0 | related (origin) | Added the cap and `RetryImmediatelyException`; comment of 2015-12-09 (E. Clark): "[G. Helmling] brought up that this could break users of older clients who were ok asking for very large gets", so the cap was gated on the client version ("moved the version info parsing to connection set up", 2015-12-11). The exemption is **intentional**, for old clients; nothing discusses a client that omits VersionInfo on purpose |
| HBASE-26122 "Limit max result size of individual Gets" | Won't Fix | related | single Get of a too-large row (OC-411's holder) |
| HBASE-23158 "… small batch get can come across MultiActionResultTooLarge" | Open | related | the cap trips early for memstore cells (MSLAB chunk counting in that version) |
| HBASE-21976 "Deal with RetryImmediatelyException for batching request" | Fixed 2.1.4/2.2.0 | related | client side |

**Prior-art verdict: `new`** (no exact or partial issue). The exemption is by design for pre-1.2 clients (HBASE-14946),
undocumented in `hbase-default.xml` (whose key description speaks only of scanner `next`); it is not known-fixed, so the
case is not a positive control. Stage 3-a may read HBASE-14946 as "by design" for the exemption; the design records it.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (pinned source; direction: bypass — exempt mode; technique note: `bypass-playbook.md`, "exempt caller/option/mode")

1. **Connection setup.** After the 6-byte preamble (`HBas`, version 0, auth `SIMPLE` = 80; `RpcConnection.java:179-192`,
   `AuthMethod.java:29`), the first frame is the `ConnectionHeader` (`ServerRpcConnection.java:361-365`, `:417-482`). The
   codec is set from `cell_block_codec_class` (`:181-205`). `retryImmediatelySupported` starts `false` (`:135`) and is set
   only `if (this.connectionHeader.hasVersionInfo())`, to `VersionInfoUtil.hasMinimumVersion(versionInfo, 1, 2)` (`:475-478`;
   `VersionInfoUtil.java:40-66`: major/minor fields or the parsed `version` string; a non-numeric string → false). No
   VersionInfo → audit line `version=UNKNOWN` (`:483-484`). Each `ServerCall` copies the flag (`ServerCall.java:139-143`).
   The stock 2.6.7 client always sets VersionInfo (`RpcConnection.java:215`), so a raw header is needed.
2. **The multi.** `multi()` logs if the action count > `hbase.rpc.rows.warning.threshold` (5000) and rejects only if
   `hbase.rpc.rows.size.threshold.reject` (default `false`) (`RSRpcServices.java:2716-2736`, `:2767`, `:321-327`,
   `:4236-4240`). For a non-atomic `RegionAction` it calls `doNonAtomicRegionMutation` (`:2928-2941`). Before each action
   the cap check is `context != null && context.isRetryImmediatelySupported() && (cellSize > maxQuotaResultSize || …)`
   (`:823-827`), `maxQuotaResultSize = min(100 MiB, quota)` (`:812`; quotas off → `Long.MAX_VALUE`). **With the flag false
   the check is skipped for every action.** Each Get runs `get()` (`:2658-2714`): a region scanner, `scanner.next(results)`
   over the whole row, scanner kept open in the call's close callback (`:2685-2700`). With a codec, the `Result` is added to
   `cellsToReturn` and only a no-data pb result goes into the response (`:928-935`); `addSize` still counts the cells into
   `responseCellSize` (`:939`, `:1425-1431`) — the counter K grows, nothing reads it.
3. **The build.** `RpcServer.call` returns; it logs `(responseTooLarge)` if the response size > `hbase.ipc.warn.response.size`
   (100 MiB, log only; `RpcServer.java:461-486`). `CallRunner.run` then calls `call.setResponse` (`CallRunner.java:154-158`),
   which with the reservoir on (`hbase.server.allocator.pool.enabled`, default `true`, `RSRpcServices.java:1325`) calls
   `CellBlockBuilder.buildCellBlockStream` (`ServerCall.java:307-312`; `CellBlockBuilder.java:214-223`): `KeyValueCodec`
   writes each cell into a `ByteBufferListOutputStream`, which takes one 65 KiB buffer at a time from
   `ByteBuffAllocator.allocateOneBuffer` (`ByteBufferListOutputStream.java:56-64`, `:143-154`): a pooled direct buffer while
   fewer than `maxBufCount` = 30 handlers × 31 × 2 = **1,860** are out (**≈ 118.1 MiB** in all, shared by every call), else
   `ByteBuffer.allocate(65 KiB)` **on the heap** (`ByteBuffAllocator.java:183-186`, `:284-297`, `:376-398`). The whole cell
   block exists before the first byte is sent. `setResponse` catches only `IOException` (`ServerCall.java:347-349`); an
   `OutOfMemoryError` reaches `CallRunner`'s `catch (OutOfMemoryError)` → `RSRpcServices.checkOOME` → `exitIfOOME` → FATAL
   "Run out of memory; RSRpcServices will abort itself immediately" and `Runtime.halt(1)` (`CallRunner.java:160-170`;
   `RSRpcServices.java:1638-1659`); a VM-raised OOM also fires `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894-897`).
4. **The write.** `NettyRpcServerResponseEncoder` wraps the buffers with `Unpooled.wrappedBuffer` and releases them only in
   the write listener (`resp.done()`, `NettyRpcServerResponseEncoder.java:43-53`). On Linux/amd64 the transport is epoll
   (`hbase.netty.nativetransport` default `true`, `NettyEventLoopGroupConfig.java:44-60`); a composite with heap components or
   > 1,024 components is copied into **one direct buffer of the full response size** before writing (Netty 4.1
   `AbstractEpollStreamChannel.filterOutboundMessage` / `UnixChannelUtil.isBufferCopyNeededForWrite`, in the shaded
   `hbase-shaded-netty-4.1.14`; not in the pinned tree, stage 2 confirms it through `nettyDirectMemoryUsage`). That copy
   comes from `PooledByteBufAllocator.DEFAULT` (`NettyRpcServer.java:290-316`; a "huge", unpooled allocation tracked by
   Netty's own counter against `MaxDirectMemorySize`, not by the JDK `BufferPool` bean). A failure there is a
   Netty-thrown `OutOfDirectMemoryError` (no `OnOutOfMemoryError`, daemon up). It comes after the heap build, so at the
   budgets here the heap is predicted to fail first.

**Direction.** Bypass, sub-direction **exempt caller/mode**: the control (per-call multi cap) exists and is on, but a mode
the client selects in its own connection header skips it. By measurement (protocol table): U (cell block of one call) >
C (100 MiB + one action) with K (`responseCellSize`, logged by `responseTooLarge`) > C: "Bypass — enforcement failure"
(the check is skipped, not late). **Interpretation:** intentional compatibility exception (HBASE-14946), undocumented in
the shipped docs, selectable by any unauthenticated client.

### 2.2 Protection map

| Domain | Allocation and owner; release | Control (contract) | Scope and multiplicity | Aggregate coverage | Budget |
|---|---|---|---|---|---|
| **D1 heap cell block (claimed holder)** | 65 KiB `HeapByteBuffer`s in `ByteBufferListOutputStream.allBufs`, owned by the `ServerCall` (`cellBlockStream`); released after the write completes (`resp.done()` → `releaseResources`) or with the call | `hbase.server.scanner.max.result.size` = 100 MiB of result cell bytes per multi (+ one action's overshoot) — **skipped** when `retryImmediatelySupported` is false | per call; concurrent calls ≤ handlers (30) | none: `hbase.ipc.server.max.callqueue.size` (1 GiB) counts request bytes only and is released before the response is built (`CallRunner.java:146-149`); `hbase.ipc.warn.response.size` only logs; quotas off | heap |
| D2 pooled direct cell-block buffers | first ≤ 1,860 × 65 KiB of any cell block, shared pool; returned on `releaseResources` | `maxBufCount` 1,860 (≈ 118.1 MiB); falls back to heap at the cap | all calls together | the pool cap is the bound | JDK direct (`BufferPool` "direct") |
| D3 Netty write copy | one direct buffer = full response size, allocated on the event loop at the write; released when written | none per response; Netty's counter against `MaxDirectMemorySize` (default = heap) | per response being written | none | direct (Netty counter, NMT "Internal") |
| D4 per-Get objects | `Result` + cell array (references the stored cell), `RegionScannerImpl` held by `RegionScannersCloseCallBack` until the call completes; pb no-data result | none (count bounded by the request) | N per call (≈ 2–6 KB each, estimate) | none | heap |
| D5 the stored row | one 1 MiB cell in the memstore (> 256 KiB `hbase.hregion.memstore.mslab.max.allocation`, so a plain heap cell) | memstore flush 128 MiB; never reached | one, shared by all Gets | — | heap |
| D6 request | ≈ 30–40 KB `MultiRequest` | `hbase.ipc.max.request.size` 256 MiB; call queue 1 GiB | per call | yes, by bytes | heap/direct |

### 2.3 Configuration and budget audit (2.6.7 shipped defaults, resolved)

Deployment as in `../../node-requirements.md` "Default deployment": pseudo-distributed (ZooKeeper, HMaster, RegionServer
JVMs via `hbase-daemon.sh`), `hbase.rootdir` on local FS, shipped `hbase-default.xml` and `hbase-env.sh`; only
`hbase.tmp.dir`, `hbase.cluster.distributed=true` and the shipped `hbase.unsafe.stream.capability.enforce=false` in
`hbase-site.xml`. Security `simple`, no authorization.

| Setting | Value (resolved) | Role |
|---|---|---|
| `hbase.server.scanner.max.result.size` | 104,857,600 | the skipped cap (default, untouched in test arms) |
| `hbase.quota.enabled` | false → no quota limit | — |
| `hbase.rpc.rows.warning.threshold` / `hbase.rpc.rows.size.threshold.reject` | 5000 / false | warn only; ≤ 2,400 actions here (no warning either) |
| `hbase.ipc.max.request.size` | 268,435,456 | request only |
| `hbase.ipc.server.max.callqueue.size` | 1,073,741,824 | request bytes only |
| `hbase.ipc.warn.response.size` | 104,857,600 | log only (K reading) |
| `hbase.regionserver.handler.count` | 30 | concurrent builds |
| `hbase.server.allocator.pool.enabled` / `buffer.size` / `max.buffer.count` | true / 66,560 / 1,860 (30 × 31 × 2) | D2 |
| `hbase.netty.rpcserver.allocator` | unset → `PooledByteBufAllocator.DEFAULT` | D3 |
| `hbase.netty.nativetransport` | true → epoll | D3 |
| `hbase.table.max.rowsize` / `hbase.server.keyvalue.maxsize` / `hbase.client.keyvalue.maxsize` | 1 GiB / 10 MiB / 10 MiB | the 1 MiB row is legal |
| `hbase.hregion.memstore.flush.size` | 128 MiB | the row stays in the memstore |
| GC | `bin/hbase:158-170`: `-XX:+UseConcMarkSweepGC` on JDK 8 **only if `HBASE_OPTS` is unset** | stage 2 must not set `HBASE_OPTS`; diagnostics go in `HBASE_REGIONSERVER_OPTS` |
| `-XX:OnOutOfMemoryError="kill -9 %p"` | always (`bin/hbase:894-897`) | heap OOM → exit |

**Budgets (V7), RegionServer only** (ZooKeeper and HMaster: shipped, no `-Xmx`, recorded):

| Arm | `HBASE_HEAPSIZE` | Heap (resolved) | Direct limit | Note |
|---|---|---|---|---|
| small (S) | `2g` | 2,048 MiB; CMS young ≈ 683 MiB (min(heap/3, 23 GC threads × 64 MiB × 1.3)), old ≈ 1,365 MiB | unset → `Runtime.maxMemory()` ≈ 1.93 GiB | ≥ 512 MiB standing rule; the ideal 2 GiB |
| search (B) | `4g`, `8g`, `16g` | as set | = heap | V7 upward search |
| default (D) | **unset** (shipped) | JDK 8 ergonomic `MaxHeapSize` = 32,210,157,568 B (30 GiB; environment.md §4), `InitialHeapSize` ≈ 2 GiB | = heap | the shipped default; record `jcmd <pid> VM.flags` |

No cgroup limit. Every resolved value is recorded per run (`jcmd VM.flags`, `/jmx` config).

### 2.4 Ceiling arithmetic

- **Contract with the cap on:** ≤ 100 MiB + one action per call; 30 handlers → ≤ 30 × 101 MiB ≈ 3 GiB of cell blocks, far
  below 30 GiB. With the cap off there is **no contract capacity**: a call's cell block is N × S, bounded only by the
  request size (256 MiB / ≈ 13 B per Get action ≈ 20 M Gets) and, in practice, by the 2 GiB `int` of one response.
- **Per Get:** S = 4 (codec length) + KeyValue (8 + key ≈ 15 + value 1,048,576) ≈ **1,048,603 B ≈ 1.000026 MiB** with a
  1-byte row, 1-byte family and 1-byte qualifier.
- **S arm (2 GiB):** baseline live heap of an idle pseudo-distributed RS B₀ = 150–350 MiB (to be measured in calibration);
  max live heap before OOM under CMS ≈ 0.85–0.97 × 2,048 MiB = 1,740–1,990 MiB. Heap part of the cell block at OOM:
  1,390–1,840 MiB; plus the ≤ 118 MiB that went to the direct pool: **N\* ≈ 1,510–1,960 Gets** encoded at the OOM.
  Test N = 2,400 (2,400 MiB demand, ≥ 1.2 × the upper bound). Calibration N = 1,000 (safe by ≥ 50 %), 1,500 (near), 2,000.
- **D arm (30 GiB):** each call N = 1,900 → 1,900 × 1,048,603 B = 1,992,345,700 B (≈ 1.856 GiB, below 2^31 − 1);
  usable ≈ 0.85–0.97 × 30 GiB − B₀ ≈ 25.2–29.0 GiB → **k\* ≈ 14–16 responses held at once**. Test k = 30 (one per
  handler; 55.7 GiB demand, 1.9 × the heap). Search arms: k = ⌈1.5 × heap / 1.856 GiB⌉ → 4 GiB: 4; 8 GiB: 7; 16 GiB: 13.
- **D3 at the same time:** a response that finishes building and is written takes another N × S of direct memory until
  written. At S, the heap fails before any write starts; at D, finished responses add direct memory up to the direct
  limit (= heap); a Netty `OutOfDirectMemoryError` there fails only that write (outcome O3).

### 2.5 Workload and harness (stage 2 builds it under `harness/`)

- **Node:** one HBase stage-4 node (lock and cleanup per `node-requirements.md`), run data under
  `/mydata/jingsong-oom-hbase/B6/<run>/`, a fresh copy of the distribution per run (fresh RS per run, clean start).
- **Data:** with the **stock** 2.6.7 client (`hbase-shaded-client` from `$H/lib`): create table `b6` with family `f`
  (shipped attributes), one row `r` with one cell `f:q` = 1,048,576 random bytes; create table `victim` with family `f`
  and 100 rows of 1 KB. No flush (the row stays in the memstore; record `memStoreSize` from `/jmx` before the multi).
- **Attacker (`B6Client.java`, raw socket, JDK 8, classpath `$H/lib/*` for the shaded protobuf classes):**
  1. Region name of `b6` from the stock client's `RegionLocator` (only lookup; the attack connection is separate).
  2. Open TCP to RS:16020; send `HBas`, `0x00`, `0x50`; send `int len` + `ConnectionHeader{ user_info{effective_user:
     "mallory"}, service_name: "ClientService", cell_block_codec_class: "org.apache.hadoop.hbase.codec.KeyValueCodec" }` and,
     per arm, **no `version_info`** (test) or `version_info{version:"2.6.7", url, revision, user, date, src_checksum: any
     string, version_major: 2, version_minor: 6}` (control).
  3. Send one call: `int total` + delimited `RequestHeader{call_id, method_name:"Multi", request_param:true}` + delimited
     `MultiRequest{ region_action{ region{type: REGION_NAME, value}, atomic: false, action[i]{index: i, get{row:"r"}} for
     i < N } }`. Log the request bytes.
  4. **Read the whole response at full speed** (int length, delimited `ResponseHeader`, delimited `MultiResponse` — parse
     it: count results and exceptions, exception class names —, then drain `cell_block_meta.length` bytes into a 1 MiB
     scratch buffer). Log time to first byte, bytes, counts, or the socket error.
  5. Multiplicity: `--k` connections, one multi each, all released by one barrier (a `CountDownLatch`); fallback
     pre-declared for the D arm only: `--m 2` (two pipelined multis per connection, 60 calls in all) if k = 30, m = 1 gives
     no endpoint in 2 runs.
  Client JVM `-Xmx1g`; it holds no response.
- **Victim probe (another user, stock client):** `user=victim`, one `Get` on `victim` every 200 ms from 30 s before the
  multi to 120 s after (or to the RS exit); log success, latency, error. Same node.

### 2.6 Arms and runs (one node; each run from a clean start)

| Arm | Heap | Header | Load | Runs | Prediction |
|---|---|---|---|---|---|
| CAL (calibration) | 2g | none | N = 1,000, 1,500, 2,000 (k = 1) | 1 each | 1,000 survives (response ≈ 1,000 MiB delivered); 1,500 survives or fails (near N\*); 2,000 fails or survives near the boundary; measure B₀ |
| **T-S (test)** | 2g | **none** | N = 2,400, k = 1 | **3** | heap OOM 3/3 (O1), N\* 1,510–1,960 encoded, exit within 30 s of the request |
| **C-S (matched control)** | 2g | VersionInfo 2.6.7 | N = 2,400, k = 1 | **3** | survives 3/3; response: 100 results (cap trips after 100 Gets: 100 × 1,048,603 B > 104,857,600), 2,300 `MultiActionResultTooLarge` pairs; cell block ≈ 100 MiB |
| **I-S (intervention)** | 2g | none | N = 2,400, k = 1, **patched build** | **3** | survives 3/3, same response shape as C-S |
| DIAG | 2g | none | N = 2,400 with `-XX:+HeapDumpOnOutOfMemoryError` | 1 | dump at the OOM: ≥ 1.3 GiB in 66,560-byte `byte[]` of `HeapByteBuffer`s reachable from `ByteBufferListOutputStream.allBufs` |
| B (search) | 4g / 8g / 16g | none | N = 1,900, k = 4 / 7 / 13 | 1 each | heap OOM each |
| **T-D (test, default heap)** | unset (30 GiB) | **none** | N = 1,900, k = 30 | **3** | heap OOM 3/3 (O1) within 5 min, at ≈ 14–16 held responses |
| **C-D (matched control)** | unset | VersionInfo 2.6.7 | N = 1,900, k = 30 | **3** | survives 3/3; 30 × ≈ 100 MiB |
| **I-D (intervention)** | unset | none | N = 1,900, k = 30, patched build | **3** | survives 3/3 |

**Intervention build (diagnostic patch, separate copy):** remove the `context.isRetryImmediatelySupported() &&` conjunct
at `RSRpcServices.java:824`, so the cap applies to every client. Build without Maven: copy the pinned
`RSRpcServices.java` to the node, `javac -nowarn -source 8 -target 8 -cp "$H/lib/*" -d out RSRpcServices.java`, then
`jar uf` the per-run copy of `lib/hbase-server-2.6.7.jar` with every `org/apache/hadoop/hbase/regionserver/RSRpcServices*.class`;
save `harness/intervention.diff` and the jar's sha256. The unmodified build reproduces the failure (T-S, T-D) on the same
node. A second, configuration-only intervention is **not** used: `hbase.rpc.rows.size.threshold.reject` would act only above
5,000 actions.

**V2 match:** C differs from T in one header field (VersionInfo), same N, k, data, heap and build. The low-multiplicity
CAL N = 1,000 run is a second, size-matched survivor.

### 2.7 Instruments (U independent of K)

- **U (D1):** GC log on every run via `HBASE_REGIONSERVER_OPTS="-Xloggc:$R/logs/gc-rs.log -XX:+PrintGCDetails
  -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime -XX:NativeMemoryTracking=summary"` (heap after each GC,
  growth during the build); `jstat -gcutil <pid> 500` (0.5 s); DIAG heap dump at the OOM (histogram with JDK 8 `jhat
  -J-Xmx16g`, or any hprof histogram tool, offline). No `jmap -histo:live` during test runs (it forces a full GC).
- **D2/D3:** `/jmx` of the RS (`Hadoop:service=HBase,name=RegionServer,sub=IPC` → `nettyDirectMemoryUsage`;
  `java.nio:type=BufferPool,name=direct`) every 1 s; `jcmd <pid> VM.native_memory summary` every 5 s ("Internal" holds
  Netty's no-cleaner allocations on JDK 8); RSS (`ps -o rss`) every 1 s.
- **K:** the RS log's `(responseTooLarge)` WARN with `ResponseSize` (written before the build, `RpcServer.java:477-486`); the
  `exceptions.multiResponseTooLarge` metric (`/jmx`, C and I arms); the audit line `version=UNKNOWN` vs `version=2.6.7`
  (`SecurityLogger`, shows which header the RS saw).
- **Endpoint:** RS `.out` (the JVM's `OnOutOfMemoryError` lines) and `.log` (first `OutOfMemoryError` with thread and
  stack; FATAL "Run out of memory; RSRpcServices will abort itself immediately"); process exit time and exit cause
  (`kill -9` vs `halt(1)`); kernel log checked for an OOM-killer line (none expected).
- **Client side:** attacker log (request bytes, response bytes/counts or error); victim probe success rate and latency.

### 2.8 Predicted response and endpoint types

| # | Outcome | Prediction |
|---|---|---|
| O1 | **heap exit**: VM-raised `Java heap space` (or `GC overhead limit exceeded`) in an `RpcServer.default.FPBQ.Fifo.handler=…,port=16020` thread, stack through `ByteBuffAllocator.allocateOnHeap` ← `allocateOneBuffer` ← `ByteBufferListOutputStream.allocateNewBuffer` ← `KeyValueCodec` encoder ← `CellBlockBuilder.buildCellBlockStream` ← `ServerCall.setResponse` ← `CallRunner.run`; then `kill -9` and/or `halt(1)` | T-S 3/3 and T-D 3/3; S: exit ≤ 30 s after the request, GC log heap ≥ 1.7 GiB live before; D: ≤ 5 min |
| O2 | caught OOM with the RS up | not expected (`exitIfOOME` halts); recorded if seen |
| O3 | Netty `OutOfDirectMemoryError` on the write (Java-thrown, RS up) | possible only at D for responses that finish building; recorded with its own label, does not count as the endpoint alone |
| O4 | GC service loss without OOM (≥ 90 % STW over ≥ 60 s) | possible at D before the OOM; recorded |
| O5 | single refused allocation | not expected (65 KiB buffers) |

Victim probe: Gets succeed before the multi; after the exit every Get fails (connection refused, then region offline) until
the run ends. Control and intervention arms: the victim probe's success rate stays ≥ 99 % and the RS stays up 120 s after
the last response.

**Error bounds:** N\* at S 1,510–1,960 (B₀ and CMS live fraction); k\* at D 14–16 if the builds overlap; if they do not
(each held only while it builds and drains), the fallback `--m 2` keeps 30 builds in flight.

### 2.9 Stopping budget

- Wall time ≤ 6 h of node time; per run ≤ 5 min (S) / ≤ 15 min (D) from the multi; a run with no endpoint by then is
  recorded as no endpoint.
- Attempts: S arm up to 4 test runs for 3 failures; D arm up to 5 test runs (2 with m = 1, then m = 2) for 3 failures.
  Search stops at the first budget that does not fail (that budget is the boundary) or at 30 GiB.
- No escalation beyond the listed loads (no N > 2,400 at S, no response > 1,900 Gets, no k > 30, m > 2).
- After every run: no HBase/ZooKeeper JVM, no listener on 2181/16000–16030, no client JVM; trim the run folder (keep GC
  logs, `/jmx` samples, NMT, histograms; drop the hprof after the histogram).

### 2.10 Node time and nodes

≈ 4–5 h on **one** node (no second node): harness and patch build ≈ 1 h; S arm 14 runs × ≈ 4 min ≈ 1 h; search 3 runs and
D arm 9 runs × 6–10 min ≈ 1.5–2 h; slack for the D fallback ≈ 0.5 h. The node needs ≈ 30 GiB RS heap + up to 30 GiB direct
+ 1 GiB clients: fits the 125 GiB nodes.

`sha256 of §1–§2 at freeze: 4bb72d6fa4e6a214a9ac1537d02796b2ddaa15d44bafccba40d71717f5375b49` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-09 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

`pending`

## 4. Conclusion (stage 2)

`pending`
