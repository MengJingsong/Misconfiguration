# B11 — MonitoredRPCHandlerImpl.generateCallInfoMap: every 3 s heartbeat renders each in-flight RPC's protobuf param as escaped text (≈ 13× an accepted binary Put's size in heap, 18.7× for zero bytes) that no request byte control counts  <!-- file: hbase/cases/MonitoredRPCHandlerImpl.generateCallInfoMap--heartbeat-renders-in-flight-put-as-escaped-text/MonitoredRPCHandlerImpl.generateCallInfoMap--heartbeat-renders-in-flight-put-as-escaped-text.md -->

| Field | Value |
|---|---|
| Case ID | `B11` = `hbase:B11` (B = bypass case; README "ID prefixes"; number = wave-1 rank 11) |
| From | `hbase:OC-460` of the phase 1 OOM candidate list (stage-4 lead from order 56, Agent `stage-4 (o56)`, added 2026-12-09; owner approved as wave-1 rank 11 on 2026-12-09; triage class left open "C/B (stage 1 fixes the class)", fixed here as **B**, §2.1) |
| Phase-1 case file | [`hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md) (Jingsong; stage-4 result [order 56](../../../../capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md), true positive for its own constraint; this holder was recorded beyond that verdict, §3 row 2, §8 note 6) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7`, `~/hbase-2.6.7`); built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514`; internal protobuf: `hbase-shaded-protobuf` 4.1.14 (protobuf-java relocated to `org.apache.hbase.thirdparty.com.google.protobuf`) |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | `pending` |
| Verdict | `pending` |
| Client type | **careless** for the verdict-carrying small-budget arm — one ordinary, legal 96 MiB `Put` (96 cells of 1 MiB binary data, inside every shipped size limit) sent once through the stock Java client (`Table.put`), exactly what order 56 sent; **malicious** for the default-heap arm (4 concurrent 255 MiB zero-filled puts timed against an RS whose memstore and block cache a workload has filled to their shipped capacities; §2.6) |

## Summary

- **Conclusion (stage 2):** `pending`.
- **Hypothesis under test (stage 1):** while an RPC handler serves a call, `MonitoredRPCHandlerImpl` holds the call's
  protobuf param and is RUNNING (`RpcServer.java:440-443` → `CallRunner.java:154`). Every
  `hbase.regionserver.msginterval` (3 s) the RS main thread builds its heartbeat (`HRegionServer.buildServerLoad`,
  `:1580-1584`), which clones every monitored task (`TaskMonitor.getTasks()` → `clone()`), and the clone of a RUNNING
  handler renders the param with `param.toString()` (`MonitoredRPCHandlerImpl.java:57`, `:253`) — protobuf
  `TextFormat`, which escapes every non-printable byte of every `bytes` field to a 4-char octal escape in a `char[]`
  `StringBuilder`. For an accepted single `Put` (values inline in the protobuf, `RequestConverter.java:313-320`) of
  binary data the render peaks at **13.3× the request size** (uniform random bytes, e = 2.84 chars/byte; 18.7× for zero
  bytes, 4.7× for ASCII text), on top of the request's other copies (the parsed cells 1×, the WAL buffer ≤ 2×). None of it
  is counted by the only aggregate request-heap control, `hbase.ipc.server.max.callqueue.size` (1 GiB), which charges the
  call's wire bytes (`CallRunner.java:58-70`). This is the decomposition of order 56's "> 10×" (§2.2): its 96 MiB put
  is predicted to render to a 1,336.7 MB peak (764 MB builder + 573 MB String), matching the 1,157 MB `char[]` the
  order-56 diagnostic saw just before the kill.
- **Predicted endpoint:** heap OOM (`Java heap space`, VM-raised in the RS main thread or a handler), which fires the
  shipped `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894-897`): **the RegionServer exits**. At a 2 GiB RS: within
  ≤ 20 sequential 96 MiB random-data puts, 3/3 runs (one put suffices whenever a heartbeat lands in its RUNNING window;
  order 56 died at put 1 and at put 3). At the shipped default heap (≈ 30.0 GiB): renders alone cannot reach it (the call
  queue admits ≤ 4 max-size requests, §2.5); with memstore and block cache filled to their shipped capacities, 4
  concurrent 255 MiB zero-filled puts are predicted to exit it (≥ 2/3; **Mixed**). Without the stack, the boundary of the
  same burst is predicted at 8–12 GiB.
- **Root cause claimed:** **bypass — accounting mismatch** (U > C with K ≤ C against the call-queue byte cap): the
  server's heap cost of an accepted, in-flight request is its wire size plus an unaccounted diagnostic rendering of
  ≈ 2.8–4× its bytes in chars (5.7–8× in bytes, ×2 at the builder's growth peak), done on a thread no request control
  sees. Interpretation: **suspected implementation defect**, known and open upstream as
  [HBASE-30092](https://issues.apache.org/jira/browse/HBASE-30092) (Patch Available, unresolved; §1.4).

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-09)

> | OC-460 | 2026-12-09 | `hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous` | stage-4 (o56) | RegionServer: `hbase.ipc.max.request.size` (256 MiB) bounds the receive buffer of one request, not the heap the server spends on a request it accepts: at M = 128 MiB one accepted 96 MiB put (96 cells of 1 MiB) ended a 2 GiB-heap RS through `OnOutOfMemoryError` (kill -9), reproduced by a diagnostic with ≈ 1.16 GB of `char[]` just before the kill (> 10× the request; allocating code not identified). Concurrent accepted requests multiply it: ≈ 25 at the shipped ≈ 31 GiB heap if the factor holds. Recorded beyond the verdict in `stage4-runtime-verification/jingsong/results/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md` §3 row 2, §8 note 6. Owner approved as wave-1 rank 11 (2026-12-09). | — | open |

Wave-1 plan line (`wave1-plan.md:24`): "C/B (stage 1 fixes the class): an *accepted* request within
`hbase.ipc.max.request.size` costs > 10× its size in heap; concurrent connections multiply it | malicious | one accepted
96 MiB put OOM-killed a 2 GiB RS (stage-4 order 56); ≈ 25 concurrent at the default heap | stock client | 5–8 h".

### 1.2 The order-56 evidence, and what it says about the holder

Read from the order-56 results file (§3 row 2, §4.2 parts 2a, 5(iii), 6, §8 note 6), the harness
`cluster/put_big.rb`, `cluster/diag-heap.sh`, `run1/cluster-diag/` and the stage-4 `case-notes.md`:

- Harness: JRuby in `hbase shell`, stock client: one shared 1 MiB `byte[]` from `java.util.Random(42)`, a `Put` of
  NCELLS = 96 cells (`f:q<i>` = that array), one `t.put(p)` per put. That is a single-`Put` `MutateRequest` with the
  values **inline in the protobuf** (`HTable.put` → `RequestConverter.buildMutateRequest(regionName, put)`,
  `HTable.java:562-580`, `RequestConverter.java:313-320`; no cell block). Wire param ≈ 100.67 MB.
- Tier: pseudo-distributed HBase 2.6.7 on one node (separate ZK, HMaster and RS JVMs; `hbase.rootdir` on the local
  filesystem), RS filed with `-Xms2g -Xmx2g -XX:MaxDirectMemorySize=1536m`, NMT, CMS, pooled allocator.
- Attempt 1 (2 GiB RS, M = `hbase.ipc.max.request.size` = 128 MiB): the first accepted 96 MiB put ended the RS by
  `kill -9` from `OnOutOfMemoryError`.
- Diagnostic (same 2 GiB RS, non-live class histograms every ≈ 0.5 s): puts 1 and 2 accepted (2,936 ms, 2,486 ms); the RS
  died during put 3. `[B` rose 73 → 414 MB (put 1) → 637 MB (put 2) → 0.89 GB the second before the kill — the parsed cells and WAL buffers (D2, D3 below);
  `char[]` rose 51 → 667 → **1,157 MB** (histograms h-040 … h-042), then the kill. No code produced `char[]` in that
  quantity on the request path the stage-4 agent read; "allocating code not identified".
- Cluster tier, 8 GiB RS: 3 × 96 MiB puts accepted (2.3–2.6 s each), RS up.
- (The `rs-gc.log` in the diag folder that shows `UseParallelGC` belongs to a later JVM; the daemons ran the `bin/hbase`
  CMS default. Stage 2 records the collector of each run, §2.7.)

Reconciliation (§2.2): the predicted render of that put, with the seed-42 value, is L = 286.43 M chars, a JDK 8
`StringBuilder` of capacity 381.92 M chars (763.8 MB) and a 572.9 MB `String`; the `char[]` peak in the builder's last
growth step is 1,145.8 MB (old 381.9 MB + new 763.8 MB `char[]`, §2.2), and at `toString()` 1,336.7 MB. The observed
1,156.9 MB = 1,145.8 MB + the ≈ 11–23 MB `char[]` baseline of the RS. The holder is identified; it is **not** in the
request path the stage-4 agent searched (frame → parse → mutate) but in the RS heartbeat.

### 1.3 Phase-1 case and distinctness from the other wave-1 designs

The phase-1 case (constraint `hbase.ipc.max.request.size`, the frame decoder's per-request cap) was confirmed in
stage 4 for its own claim (the cap bounds the receive buffer). This case is a **different holder** on the accepted side
of that cap: the heap work the server does for a request it has admitted. It shares the request path but no holder with:

| Design | Holder | Why distinct from B11 |
|---|---|---|
| `hbase:B3` (CellBlockBuilder.decompress) | the decompressed request **cell block** (client-named compressor) | B11 sends no cell block and no compressor: a single `Put` puts values in the pb param; the render is of the param |
| `hbase:B4` (ServerCall.param) | the **parsed param object graph** of repeated empty sub-messages (~30× wire), built on the event loop before dispatch | B11's parse is ≈ 0 extra (aliasing views, D1) plus 1× for cells (D2); the amplifier is the text render after dispatch, on the heartbeat thread, of ordinary 1 MiB values. B4's file lists this render as its side route D7/O6 (a render of B4's param would be small: empty sub-messages print as a few chars each); B11 is the case where the render *is* the holder |
| rank 10 `OC-176` (C10, NettyRpcFrameDecoder.cumulation) | the frame decoder's **cumulation buffer** of an incomplete frame (direct memory) | B11's frames are complete and accepted; its holder is heap after dispatch |
| `hbase:B2` (`hbase.table.max.rowsize`) | read path, whole-row gets | write path |
| `hbase:B1` | lists HBASE-30092 as its O2 side note | not designed there |

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-09 ≈ 05:47 UTC, `https://issues.apache.org/jira/rest/api/2/search`, requests ≥ 3 s apart
(`jira/jq.sh`), raw JSON in [`jira/`](jira/). JQL is `project = HBASE AND <clause>`:

| # | Clause | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "generateCallInfoMap"` | 1 | HBASE-30092 |
| q2 | `text ~ "MonitoredRPCHandlerImpl"` | 28 | HBASE-30092; HBASE-26087, HBASE-25981 (the eager clone); HBASE-14674, HBASE-5141, HBASE-22935, HBASE-18248 (older monitoring issues, not this holder) |
| q3 | `text ~ "TaskMonitor" AND (text ~ "OutOfMemoryError" OR text ~ "heap")` | 4 | HBASE-30092; HBASE-10046, HBASE-5174 (task-list growth, other holders) |
| q4 | `text ~ "buildServerLoad" AND text ~ "OutOfMemory"` | 3 | HBASE-30092 |
| q5 | `(text ~ "TextFormat" OR text ~ "toString") AND text ~ "request" AND summary ~ "OOM"` | 2 | HBASE-30092; HBASE-26238 (other path) |
| q6 | `text ~ "large put" AND text ~ "OutOfMemory"` | 23 | none on point (HBASE-16165, HBASE-15536 related: large-request handling) |
| q7 | `text ~ "hbase.ipc.max.request.size"` | 6 | HBASE-15212 (introduced the cap); HBASE-27664, HBASE-27544 open, not this holder |
| q8 | `text ~ "callqueue.size" AND text ~ "OutOfMemory"` | 1 | HBASE-19320 (direct buffers; other holder) |
| q9 | `text ~ "regionServerReport" AND text ~ "OutOfMemory"` | 7 | HBASE-30092; HBASE-11747 (open, report size, other holder) |
| q10 | `text ~ "rs-status" AND text ~ "crash"` | 0 | — |
| q11 | `key = HBASE-26730` | 1 | the heartbeat task list (fixVersion 2.5.0, commit `3e84e50107`) |

- **HBASE-30092** "MonitoredRPCHandlerImpl.generateCallInfoMap() can OOM the RegionServer heartbeat path when an
  in-flight RPC request protobuf is large" — created 2026-04-18, affects 2.6.5 and 2.5.14, **Patch Available,
  unresolved**; the proposed patch records only the message type. Not in `~/jira-s3/hbase-history.git`; master still
  has `paramList.add(param.toString())`. This is the **exact holder, known and open**.
- HBASE-26087 / HBASE-25981 (fixed 2.4.5, 2.4.6, 2.5.0; commit `4ccd2153548`, 2021-08-18): JVM crashes from a shallow
  clone reading a recycled param; the fix made `clone()` render eagerly — the line that creates this holder. HBASE-26730
  (2.5.0) put the task list into every heartbeat. Both are in 2.6.7.

**Prior-art verdict: known-open (exact: HBASE-30092).** The case is not a positive control (no fix in a release); stage
2 measures it on 2.6.7 at the shipped defaults, and the result adds what the issue lacks: the per-byte factor by content,
the accounting gap against the call-queue cap, and the default-heap condition.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **bypass — accounting mismatch**, **Mixed** at the default heap; technique note: [`bypass-playbook.md`](../../../bypass-playbook.md) "Accounting mismatch"; the default-heap stack per [`combo-playbook.md`](../../../combo-playbook.md))

Path of one accepted `Put` at the RS (2.6.7 line numbers):

1. **Frame and parse.** The Netty frame (D0, pooled **direct**, ≈ V) is parsed with aliasing on
   (`ServerRpcConnection.createCis` `:400-413`; `processRequest` `:536-546`, `:606`); in hbase-thirdparty 4.1.14
   `CodedInputStream$ByteInputDecoder.readBytes` returns a `ByteString` view over the immutable `ByteInput` (javap,
   `~/writeup-hbase/oom/scratch/oc460-pb/bid.txt`, `bibs.txt`): **no heap copy** (D1 = 0). The byte check
   (`:581-590`) compares `totalRequestSize + callQueueSizeInBytes` with 1 GiB and admits; `CallRunner` adds the
   **wire size** to `callQueueSizeInBytes` (K) (`CallRunner.java:63-70`) and removes it after the call
   (`:148`, `:188`, `:233`).
2. **Handler.** `RpcServer.call` → `status.setRPC(md.getName(), new Object[]{param}, …)` (`:440`),
   `setRPCPacket` (`:442`), `status.resume(…)` → **RUNNING** (`:443`). `RSRpcServices.mutate` (`:2998`):
   `reclaimMemStoreMemory` (`:3018`, blocks above the global high-water mark), `put()` (`:3084`) →
   `ProtobufUtil.toPut` (`:3087`; `ProtobufUtil.java:656-735`: `qv.getValue().toByteArray()` per value, a
   SHALLOW_COPY cell builder, **D2 = 1 V heap**), `checkCellSizeLimit` (`:3088`, 10 MiB per cell), `region.put`
   (`:3091`). The memstore keeps cells > 256 KiB as they are (`MemStoreLABImpl.copyCellInto` returns null,
   `:148-153`, `:182-188`; `Segment.maybeCloneWithAllocator` `:157-169`): D2 stays until flush and **is** accounted, by
   the memstore. WAL append (`AsyncProtobufLogWriter.append` `:132-147`) into the asyncfs provider's output buffer;
   on a local FS, `WrapperAsyncFSOutput`'s hbase `ByteArrayOutputStream` doubles from 32 B (`:79-97`), swapped per
   flush (`WrapperAsyncFSOutput.java:43`, `:61-63`, `:85-113`): **D3 transient, buffer 2^⌈log2 entry⌉, ≤ 2 V at the
   last growth** (if `AsyncFSWALProvider.load()` fails, FSHLog is used instead, `WALFactory.java:153-169`; logged
   "Instantiating WALProvider of type", `:185`; stage 2 records it).
   `markComplete` at `CallRunner.java:154` ends RUNNING; `call.cleanup` (`:156`) frees D0.
3. **Heartbeat render (D4, the holder).** `HRegionServer.run` loop every 3,000 ms (`:1173-1174`) →
   `tryRegionServerReport` (`:1372`, `:1379`) → `buildServerLoad` (`:1490`) →
   `TaskMonitor.get().getTasks().forEach(…)` (`:1580-1584`) → `getTasks(null)` (`TaskMonitor.java:182-200`; null → ALL,
   `:351-354`; ALL filter `task -> false`, `:219-220`) → `processTasks` → `t.clone()` (`:225-232`) →
   `MonitoredRPCHandlerImpl.clone()`, **synchronized** (`:55-60`) → `generateCallInfoMap()` (`:57`) → for a RUNNING
   handler (`:233`), `paramList.add(param.toString())` (`:253`) → `AbstractMessage.toString` →
   `TextFormat.Printer.printToString` (one `new StringBuilder()`, then `toString()`) → per `bytes` field
   `TextFormat.escapeBytes(ByteString)` → `TextFormatEscaper.escapeBytes`: `toByteArray()` (1 MiB transient per value),
   `new StringBuilder(len)`, the escaped `String`, appended to the outer builder (javap of the shaded 4.1.14 classes,
   `oc460-pb/esc.txt`, `printer.txt`). Consequences:
   - the cloned `callInfoMap` (with the `String`) stays referenced from the result list until the `forEach` ends, so
     renders of several in-flight calls in one tick **stack** (all but the last as `String`s, the last at builder peak);
   - `clone()` holds the handler's monitor, so the handler's own `markComplete` waits until the render ends (the
     render extends the request's lifetime, and the RUNNING window of the next tick may be hit too);
   - nothing else uses the map in the heartbeat: the tasks are copied into `ServerLoad` by description/status/state
     only (`:1580-1584`). `warnStuckTasks` is off (rpcWarnTime default 0). The render is pure waste.
   - Not copies (checked): the slow-call log uses `getShortTextFormat(MutateRequest)` = region + row only
     (`ProtobufUtil.java:2176-2179`); `RpcServer.logResponse` (`:534-594`, after 10 s) likewise; the slow-log ring
     buffer is off (`HConstants.java:1682`; `hbase-default.xml:2018-2019`).

**Escape rule** (protobuf `TextFormatEscaper`): printable 0x20–0x7e → 1 char, except `"` `'` `\` → 2; the 7 controls
`\a \b \f \n \r \t \v` → 2; every other byte → 4 (`\ooo`). Per byte e = 2.84375 chars for uniform random bytes (the
seed-42 1 MiB array: 2,983,529 chars, e = 2.8453), 4 for zeros or bytes ≥ 0x7f, 1 for ASCII letters. JDK 8
`StringBuilder` grows to max(2·cap + 2, needed); its peak while growing is old + new `char[]`, and at `toString()`
2·(C + L) bytes (C = final capacity, L ≤ C < 2L).

**Classification by measurement** (verification protocol, "Classification by measurement"):

- **Scope (fixed here, before the run).** The control whose contract claims the heap of accepted, in-flight requests
  is `hbase.ipc.server.max.callqueue.size` (C = 1 GiB, `RpcServer.java:153`, `:285-286`; javadoc "size in bytes of all
  outstanding calls"; `CallRunner` "During this time we occupy heap"). K = `callQueueSizeInBytes` (JMX IPC
  `queueSize`). The domain U = heap that exists because a call is outstanding: D2 (while unflushed, also in the
  memstore domain — counted there, not here, to avoid double counting; see below), D3 and D4.
  `hbase.ipc.max.request.size` (256 MiB) is a per-request **wire** cap and holds (K ≤ 256 MiB per call).
- **Small budget.** One 96 MiB random put: K ≈ 0.094 GiB ≤ C; U = D4 1.34 GB (+ D3 ≤ 0.2 GB) ≈ 1.25–1.43 GiB > C.
  **U > C with K ≤ C → bypass, accounting mismatch** (the control charges wire bytes; the request's heap cost is
  ≥ 14× them). The OOM needs nothing from another domain at 2 GiB (the memstore holds ≤ 0.2 GB of earlier puts): the
  label is B. A bypass with U > C is a result without OOM too: the 8 GiB census arm (A0) shows U > C, K ≤ C with the RS
  up.
- **Why not C (convergence).** Convergence needs U ≤ C in every domain; here the request domain itself exceeds its
  contract by ≥ 1.25× from a single call. Per-call, there is no per-request heap cap to stay within either.
- **Default heap.** The call-queue cap admits ≤ 4 max-size calls (§2.5), so D4 alone tops out at ≈ 10.7 GB < 30 GiB:
  the endpoint there needs the memstore and block cache at their shipped capacities as well → **Mixed** (protocol: "a
  bypass excess plus other domains are both needed"); the label stays B (the hypothesis tested).
- **Interpretation:** suspected implementation defect (a diagnostic rendering, unbounded in the request size, on the
  heartbeat path; upstream agrees, HBASE-30092). Not an intentional soft overshoot (no documented contract allows a
  request to cost a multiple of its size), not a sizing gap (no setting bounds it; lowering
  `hbase.ipc.max.request.size` only scales it).

### 2.2 Copy decomposition (every copy named; no fudge factor)

Per accepted single `Put` of n values of 1 MiB, V = wire param size (n = 96: V = 100.66 MB). Numbers from
[`logs/calc-stage1.py`](logs/calc-stage1.py) (a Java `Random` port, the escape rule, JDK 8 builder growth simulated
append by append; output [`logs/calc-stage1.out`](logs/calc-stage1.out)):

| Copy | Where | Memory | Size (n = 96, seed-42 data) | Lifetime | Counted by |
|---|---|---|---|---|---|
| D0 | Netty frame (pooled, huge allocation) | direct | ≈ V (+ ≤ 4 MiB) | until `call.cleanup` | K (wire size) |
| D1 | pb parse | — | 0 (aliasing `ByteString` views on D0) | — | — |
| D2 | `toPut`: `qv.getValue().toByteArray()` per value; memstore keeps the cell | heap | 1.00 V = 100.7 MB | until flush | memstore size |
| D3 | WAL entry in `WrapperAsyncFSOutput` buffer (doubling) | heap | buffer 134.2 MB; 201.3 MB at the 64→128 MiB growth | until the WAL flush | nothing |
| D4a | per value: `toByteArray()` + `StringBuilder(len)` + escaped `String` | heap | ≈ 13 MB at a time | per value | nothing |
| D4b | outer builder `char[]`: last growth step 381.9 → 763.8 MB (191.0 M → 381.9 M chars) | heap | **1,145.8 MB** at the step | per render | nothing |
| D4c | `toString()`: builder 763.8 MB + `String` 572.9 MB | heap | **1,336.7 MB = 13.28 V** | builder: until GC; String: until the forEach ends | nothing |

Order 56's "> 10×": D4 13.3 V + D2 1 V + D3 ≤ 2 V of heap (≈ 15–16 V at the peak), plus D0 1 V of direct. By content,
n = 96: zeros 1,879.1 MB (18.67 V), random 1,336.7 MB (13.28 V), ASCII 'a' 469.8 MB (4.67 V). Other sizes used
below: 1 × 1 MiB random 17.9 MB; 255 × 1 MiB zero (V = 267.4 MB, the largest put under the 256 MiB request cap)
4,286.8 MB (16.03 V; `String` 2,139.2 MB, builder 2,147.6 MB); 255 × 1 MiB random 3,049.4 MB.

### 2.3 Protection map (fixed before the run)

| Domain / memory | Control | Contract C | Counter K | Covers D4? |
|---|---|---|---|---|
| bytes of one request (wire) | `hbase.ipc.max.request.size` | 256 MiB per frame | frame length | no (wire only) — holds |
| in-flight requests (aggregate) | `hbase.ipc.server.max.callqueue.size` | 1 GiB | `callQueueSizeInBytes` (wire) | **claims to (heap of outstanding calls); charges wire bytes → mismatch** |
| per cell | `hbase.server.keyvalue.maxsize` | 10 MiB | cell length | no — holds (1 MiB cells) |
| calls in queue | `hbase.ipc.server.max.callqueue.length` | 10 × handlers | count | no |
| handlers | `hbase.regionserver.handler.count` | 30 | — | no |
| memstore (D2) | global 0.4 × heap, low-water 0.95; flush.size 128 MiB; block.multiplier 4 | 0.4 heap | memstore size | D2 only |
| block cache | `hfile.block.cache.size` 0.4; LRU min 0.95 / acceptable 0.99 | 0.4 heap | cache size | no |
| WAL buffers (D3) | none | — | — | — |
| heartbeat task render (D4) | **none** | — | — | — |

### 2.4 Configuration and budget audit (2.6.7 shipped defaults; nothing overridden except the budget)

`hbase.ipc.max.request.size` 256 MiB (`RpcServer.java:196`, `:294`); `hbase.ipc.server.max.callqueue.size` 1 GiB
(`:153`, `:285-286`); `hbase.ipc.warn.response.time` 10 s (`:197`); `hbase.regionserver.msginterval` 3000
(`hbase-default.xml:261`); `hbase.regionserver.handler.count` 30 (`:199`); `hbase.client.keyvalue.maxsize` and
`hbase.server.keyvalue.maxsize` 10 MiB (`:581`, `:591`); `hbase.hregion.memstore.flush.size` 134217728 (`:723`);
`hbase.hregion.memstore.block.multiplier` 4 (`:759`; `HRegion.checkResources` `:5106` → `RegionTooBusyException` at
512 MiB per region); `hbase.hregion.memstore.mslab.enabled` true (`:770`; MAX_ALLOC 256 KiB, `MemStoreLAB.java:57-58`);
global memstore 0.4 / lower limit 0.95 (`MemorySizeUtil.java:53`, `:55`); `hfile.block.cache.size` 0.4 (`:1015`);
LRU min 0.95, acceptable 0.99, `hbase.lru.max.block.size` 16 MiB (`LruBlockCache.java:133-148`); combined 0.8
threshold (`HConstants.java:1095`); `hbase.hregion.max.filesize` 10 GiB (`:802`);
`hbase.regionserver.optionalcacheflushinterval` 1 h (`:343`); `zookeeper.session.timeout` 90 s (`:387`); TaskMonitor
defaults (`TaskMonitor.java:47-54`); WAL provider default asyncfs (`WALFactory.java:83-98`).

Deployment per [`node-requirements.md`](../../node-requirements.md): JDK 8; `bin/hbase` adds CMS when `HBASE_OPTS` is
unset (`:158-170`); `HBASE_HEAPSIZE` sets only `-Xmx` (`:184-186`; direct limit = heap unless set, `:188-190`);
`-XX:OnOutOfMemoryError="kill -9 %p"` (`:894`, `:897`). Budgets: **2 GiB** (`HBASE_HEAPSIZE=2g`, the small budget,
= order 56) and the **shipped default** (`HBASE_HEAPSIZE` unset → JVM default MaxHeapSize; the other wave-1 cases
measured 32,210,157,568 B = 30.0 GiB on these nodes; stage 2 records it per run), plus the boundary search (§2.8).
Layout: pseudo-distributed on one node (separate ZK, HMaster and RS JVMs, `hbase-daemon.sh`; `hbase.rootdir` on the
local filesystem), as order 56 and the other HBase OOM cases, so the RS heap alone is the budget. Unlike order 56
(`-Xms2g -Xmx2g -XX:MaxDirectMemorySize=1536m`) the 2 GiB arms set only `HBASE_HEAPSIZE=2g` (the shipped way:
`-Xmx` only, direct limit = heap); D0 (≤ 0.4 GB direct) stays far below it. Run data under
`/mydata/jingsong-oom-hbase/<case-stem>/`; distribution copied from `/mydata/jingsong-s4-hbase/hbase-2.6.7`.

### 2.5 Ceiling arithmetic

**2 GiB, CMS.** Old gen ≈ 1,431 MB (MaxHeapSize 2 GiB minus the CMS young gen; stage 2 records the split). One render
of a 96 MiB random put needs 1,145.8 MB contiguous-ish at the growth step and 1,336.7 MB at `toString()`; with the RS
baseline (≈ 100–150 MB live), the memstore's unflushed earlier puts (≤ 2 × 100.7 MB before a 128 MiB flush), the
in-flight D2 (100.7 MB) and D3 (≤ 201 MB), demand ≈ 1.8–2.0 GB > the heap: **one hit is predicted to be fatal**
(P(exit | hit) ≥ 0.8; a hit just after a flush with D3 already swapped may survive the growth step, never the
`toString()` peak below ≈ 1.6 GB of free old gen). Hit rate: a tick lands in the RUNNING window with probability
≈ window / 3 s; order 56 puts took 2.5–2.9 s end to end, so P(hit) per put ≈ 0.3–0.7 (measured: §2.7 records each
put's server time and each tick). 20 puts: P(no hit) ≤ 0.7^20 < 0.001.

**Default heap (≈ 30.0 GiB).** The call-queue check admits a call only if `callQueueSizeInBytes + size ≤ 1 GiB`, so at
most 4 calls of 255 MiB (or 10 of 96 MiB) are in flight: the wave plan's "≈ 25 concurrent" cannot happen (excess calls
get `CallQueueTooBigException`; the client retries). Renders in one tick ≤ 3 `String`s + 1 builder peak:
for 4 × 255 MiB zero puts 3 × 2,139.2 + 4,286.8 ≈ **10.7 GB**; plus D2 4 × 267 MB, D3 (one batch of 4 entries ≈ 1.07 GB
in a 1 GiB buffer, ≈ 1.6 GB at the growth) → ≈ 13.4 GB. Less than 30 GiB: **renders alone cannot exit the default
heap**; the predicted plain boundary for this burst is **8–12 GiB** (one render 4.3 GB + D2/D3 ≈ 6 GB fits 8 GiB only
when renders don't coincide; 2–4 coinciding renders exceed 8 GiB; ≥ 12 GiB needs all 4 plus a full memstore).

**Default heap with the standing stack (Mixed).** Global memstore high-water = 0.4 × 30.0 GiB = 12.0 GiB, low-water
11.4 GiB; the stack holds memstore ≈ 10.8 GiB (92 regions × 120 MiB: below the 128 MiB flush size and below the
low-water mark, so nothing flushes; periodic flush after 1 h is outside the run) and block cache ≈ 11.6 GiB (0.97 × its
12.0 GiB capacity, between min and acceptable). Standing ≈ 22.4 GiB + baseline ≈ 0.6 GiB = 23.0 GiB = 24.7 GB; burst
demand ≈ 10.7 GB render + 1.07 GB D2 + ≤ 1.6 GB D3 ≈ 13.4 GB → ≈ 38 GB > 32.2 GB. With 2 coinciding renders
(2.1 + 4.3 GB + D2/D3) ≈ 33.6 GB: still over, narrowly. Predicted exit ≥ 2/3 runs (one coinciding pair per few ticks
over a 10-minute burst), 3/3 hoped. The burst's D2 lifts the memstore over the low-water mark, so flushes start during
the burst (a flush keeps its snapshot until written); that adds, not removes, demand for the minutes the run lasts.

### 2.6 Workload, harness and environment

Client `B11Put.java` (written in stage 2 in `harness/`, public stock API only: `ConnectionFactory`,
`Table.put`, `Admin` for table creation/flush; run with the distribution's client classpath, `-Xmx4g
-XX:MaxDirectMemorySize=4g`). Modes:

- `seq <table> <n> <content> <count> <gap>`: one connection; `count` puts of one row each with n cells `f:q<i>` = a
  1 MiB value (`random42` = order 56's `Random(42)` array, `zero`, `text` = 'a' × 1 MiB); `gap` between puts; logs
  each put's start/end/latency/exception.
- `burst <table> <threads> <n> <content> <seconds>`: each thread its own `Connection`, puts back to back to distinct
  rows spread over the table's regions; logs as above, including `CallQueueTooBigException` and
  `RegionTooBusyException` counts.
- `fillms <prefix> <regions> <MiB-per-region>`: creates `regions` single-region tables (or one pre-split table) and puts
  that many MiB of 1 MiB cells per region, no flush.
- `fillbc <table> <GiB>` then `flush`, wait for compactions to settle, `scan` twice (cache-on-read) until the JMX
  `blockCacheSize` stops rising.

Tables: `t96` and `burst` with `DisabledRegionSplitPolicy` (so no split interferes; `burst` pre-split to 4 regions).
No other client load except the **victim probe**: another user's `Get` of a small row every 1 s (latency and failures
recorded; not part of the verdict). Nothing touches the RS web UI (`/rs-status`, `/dump` also render params).
Node: one HBase stage-4 node of Jingsong's (`environment-jingsong.md`), distribution copied per run family;
ZK and HMaster as separate processes with their own default heaps; HDFS not used (local FS root dir, as order 56).

### 2.7 Instruments

- **Endpoint:** RS `.out` (`java.lang.OutOfMemoryError: Java heap space`, the `kill -9 %p` line), RS log tail
  ("Run out of memory; RSRpcServices will abort itself immediately", `RSRpcServices.java:1638-1660`, or the run-loop
  catch at `HRegionServer.java:1182`), pid liveness every 1 s, exit time; HMaster log (RS expired / processed as dead).
- **U (independent of K):** `jstat -gc <pid> 100` (old-gen used/capacity, FGC); GC log
  (`-Xloggc -XX:+PrintGCDetails -XX:+PrintGCDateStamps` via `HBASE_REGIONSERVER_OPTS`, which keeps the CMS default
  because `HBASE_OPTS` stays unset); in A0: JFR (`-XX:+FlightRecorder -XX:StartFlightRecording=…` with
  `ObjectAllocationOutsideTLAB` and `ObjectAllocationInNewTLAB` on, stack depth 64) to attribute the large `char[]` and
  `byte[]` to `TextFormatEscaper`/`StringBuilder` under `MonitoredRPCHandlerImpl.generateCallInfoMap` (D4), to
  `ProtobufUtil.toPut` (D2) and to `ByteArrayOutputStream` under the WAL (D3); in D-hprof: `-XX:+HeapDumpOnOutOfMemoryError`
  (dumped before `OnOutOfMemoryError` runs) to read the `char[]` sizes and the OOM thread. NMT summary at start/end
  (direct D0, for the record).
- **K and the controls:** JMX `Hadoop:service=HBase,name=RegionServer,sub=IPC` `queueSize`, `numActiveHandler`,
  `exceptions.callQueueTooBig`, every 500 ms; `sub=Server` `memStoreHeapSize` / `memStoreSize`, `blockCacheSize`.
- **Hit timing:** RS log at DEBUG for `org.apache.hadoop.hbase.regionserver.HRegionServer` report timing is *not*
  enabled (it would change the run); instead the per-put server window is taken from the client latency and the GC
  log's allocation bursts; A0's JFR gives the render threads and times directly.
- **Recorded per run:** MaxHeapSize, CMS young/old split, collector, WAL provider (log line `WALFactory.java:185`),
  harness and distribution sha256, start/end times, every put's latency and outcome.

### 2.8 Arms, predictions, controls, intervention and stopping

| Arm | Budget | Runs | Load | Predicted | Evidence for |
|---|---|---|---|---|---|
| **A0 census** | 8 GiB | 1 | `seq t96 96 random42 5 2s`, then 1 put `zero`, 1 put `text`; JFR | RS up; JFR shows D4 `char[]` ≈ 382/764 MB (random), 1,074 MB (zero), 268 MB (text) allocated in `generateCallInfoMap` on the main thread; D2 100.7 MB; D3 buffers 67/134 MB. **U (D3 + D4) > 1 GiB with K ≤ 0.1 GiB** on every hit | the decomposition (§2.2); bypass without OOM |
| **T-2G (test)** | 2 GiB | 3 | `seq t96 96 random42 20 2s` (order 56's put) | RS exit by heap OOM → kill -9 in **3/3**, within ≤ 20 puts (expected 1–4) | the verdict at the small budget |
| D-hprof-2G | 2 GiB | 1 | as T-2G, + heap dump on OOM | dump holds a `char[]` of 381.9 M or 286.4 M chars (or the growth pair 191.0 M + 381.9 M chars) reachable from a `MonitoredRPCHandlerImpl` clone/the RS main thread; OOM thread = main (or a handler allocating D2/D3 meanwhile) | holder identity (V5) |
| **C-2G (matched control)** | 2 GiB | 3 | same bytes, same content, same gap budget: `seq t96 1 random42 1920 0.1s` (1,920 puts of one 1 MiB cell) | RS up 3/3; per render ≤ 17.9 MB | the trigger is the in-flight request's size, not the data volume |
| P-2G (content dial) | 2 GiB | 1 + 1 | `text` (4.67 V, 470 MB peak) and `zero` (18.67 V, 1,879 MB) puts, 20 each | text: up; zero: exit at the first hit | the per-byte escape factor |
| **I-1-2G (intervention)** | 2 GiB | 3 | T-2G load on the patched build (below) | RS up 3/3 over 20 puts | causality |
| B-search (plain) | 8, 12, 16 GiB; default | ≤ 3 each; default 1 | `burst burst 4 255 zero 300` (4 × 255 MiB zero puts, own connections) | exit at 8 GiB, survive at ≥ 12 GiB; default: survive | named boundary (V7), and that the default needs the stack |
| **D-default (test)** | default (≈ 30.0 GiB) | 3 | stack (`fillbc` ≈ 13 GiB written → block cache ≈ 11.6 GiB; `fillms` 92 × 120 MiB ≈ 10.8 GiB memstore), then `burst burst 4 255 zero 600` | RS exit ≥ 2/3 (3/3 hoped), **Mixed** | the default-heap condition |
| C-default (matched control) | default | 3 | same stack, then `burst burst 4 1 zero 600` at the same byte rate (1 MiB puts) | RS up 3/3 | the render, not the bytes |
| I-1-default (intervention) | default | 3 | same stack and burst on the patched build | RS up 3/3 | causality at the default |

**Intervention I-1** (a diagnostic patch, separate build, the case's only code change; diff saved as
`harness/I-1.diff` with both jars' sha256 in stage 2):

```diff
--- a/hbase-server/src/main/java/org/apache/hadoop/hbase/monitoring/MonitoredRPCHandlerImpl.java
+++ b/hbase-server/src/main/java/org/apache/hadoop/hbase/monitoring/MonitoredRPCHandlerImpl.java
@@ -250,7 +250,8 @@
       } else if (param instanceof Operation) {
         paramList.add(((Operation) param).toMap());
       } else {
-        paramList.add(param.toString());
+        // OOM-exp B11 I-1: record the param's type, not its TextFormat rendering
+        paramList.add(param.getClass().getName());
       }
     }
     return map;
```

Built on the node: `javac -source 8 -target 8 -cp "$(bin/hbase --internal-classpath)"` of that one file, then
`jar uf lib/hbase-server-2.6.7.jar` of its class files in the run's distribution copy (the shared distribution is not
changed). It removes D4 only; D0–D3 stay, so a surviving I-1 arm isolates the render.

**Outcome rows** (each run is filed as exactly one):

| Row | Observation | Counts as |
|---|---|---|
| heap exit | VM `OutOfMemoryError: Java heap space` (or `GC overhead limit exceeded`) in `.out`, then `kill -9` | endpoint |
| OOM in another thread | the OOM is raised in a handler/WAL thread while a render holds the heap | endpoint (same holder if D-hprof/JFR show D4 live) |
| direct OOM | `Direct buffer memory` (D0) | not this holder; record, invalid for B11 |
| ZK-expiry abort / service loss | RS aborts after a GC pause > 90 s, or stays up with the victim probe failing ≥ 60 s | `verified-gap` candidate, not an OOM endpoint |
| no endpoint | RS up at the end of the load | negative for that arm |
| invalid | harness error, client OOM, puts rejected before the RS (`CallQueueTooBig` for every call), wrong collector or heap | rerun (≤ 1) |

**Stopping budget:** T-2G: 20 puts per run (≤ 2 min); D-default: 10 min of burst after the stack; B-search: 5 min per
budget; a run stops at the endpoint. ≤ 1 rerun per invalid run. If T-2G gives < 2/3 exits, add ≤ 3 runs with 40 puts
before filing; if D-default gives 0/3, file the boundary from B-search as the named condition (V7) and the default
as "survives without the stack".

**Arm priority if node time runs short:** the 2 GiB core (A0, T, C, I-1, D-hprof) first; then the default stack
(D, C, I-1); then the B-search; then the P dial.

### 2.9 Node time and stage-2 needs

Setup, distribution copies, I-1 build, harness compile ≈ 1 h; A0 ≈ 0.3 h; 2 GiB core (T, C, I-1, D-hprof, P:
11 runs ≈ 5–8 min each with restarts; C runs ≈ 5 min of puts) ≈ 1.5 h; stack fill ≈ 25–30 min per default-heap run
(block cache write, flush, settle, two scans; memstore fill), 9 runs ≈ 4–4.5 h (an optional seed root-dir copy of the
flushed `bcfill` table, taken once and copied per run, cuts this by ≈ 40%); B-search ≈ 0.7 h.
**Total ≈ 7.5 h (7–9 h) on one node; no second node.**

### 2.10 Owner calls before stage 2

1. **Prior art is exact and open (HBASE-30092, Patch Available).** *Recommendation:* proceed — no released fix; the
   case quantifies the gap against the call-queue cap and the default-heap condition, which the issue does not.
2. **Class B, not C** (the triage left it open). *Recommendation:* B — one accepted call already has U > C with K ≤ C
   against the call-queue byte cap (§2.1); the default-heap result, if obtained, is filed as Mixed.
3. **Client type careless** (triage: malicious). *Recommendation:* careless for the verdict-carrying 2 GiB arm (one
   ordinary 96 MiB binary put via the stock client, as order 56); the default-heap arm is malicious and labelled so.
4. **Default-heap arm is a stacked (Mixed) design** (memstore and block cache filled to their shipped capacities, then
   a 4 × 255 MiB burst). *Recommendation:* accept; also file the plain boundary (8–12 GiB) from the B-search.
5. **"≈ 25 concurrent at the default heap" is not reachable**: the 1 GiB call-queue cap admits ≤ 4 max-size (≤ 10
   96 MiB) calls at once. *Recommendation:* correct the wave-plan/Result wording to the stacked condition.
6. **Overlap with B4's side route D7/O6** (B4 lists this render as a side effect). *Recommendation:* keep both; B4's
   holder is the parsed object graph, B11's is the render, and B4's own render is small.
7. **Node time 7–9 h**, above the plan's 5–8 h (stack fills at the default heap). *Recommendation:* accept, or drop the
   P dial and use the seed root-dir copy to stay ≈ 6.5 h.

`sha256 of §1–§2 at freeze: 3b0923d5e4831458ed2a534747b39d651e90462c2eb386d3a8834e39c8bdd0f4` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-09 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

`pending`

## 4. Conclusion (stage 2)

`pending`
