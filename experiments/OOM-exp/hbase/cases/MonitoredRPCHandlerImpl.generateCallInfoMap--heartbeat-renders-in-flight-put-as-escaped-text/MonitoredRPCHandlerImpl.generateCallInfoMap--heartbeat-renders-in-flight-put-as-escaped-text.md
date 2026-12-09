# B11 — MonitoredRPCHandlerImpl.generateCallInfoMap: every 3 s heartbeat renders each in-flight RPC's protobuf param as escaped text (≈ 13× an accepted binary Put's size in heap, 18.7× for zero bytes) that no request byte control counts  <!-- file: hbase/cases/MonitoredRPCHandlerImpl.generateCallInfoMap--heartbeat-renders-in-flight-put-as-escaped-text/MonitoredRPCHandlerImpl.generateCallInfoMap--heartbeat-renders-in-flight-put-as-escaped-text.md -->

| Field | Value |
|---|---|
| Case ID | `B11` = `hbase:B11` (B = bypass case; README "ID prefixes"; number = wave-1 rank 11) |
| From | `hbase:OC-460` of the phase 1 OOM candidate list (stage-4 lead from order 56, Agent `stage-4 (o56)`, added 2026-12-09; owner approved as wave-1 rank 11 on 2026-12-09; triage class left open "C/B (stage 1 fixes the class)", fixed here as **B**, §2.1) |
| Phase-1 case file | [`hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md) (Jingsong; stage-4 result [order 56](../../../../capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md), true positive for its own constraint; this holder was recorded beyond that verdict, §3 row 2, §8 note 6) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7`, `~/hbase-2.6.7`); built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514`; internal protobuf: `hbase-shaded-protobuf` 4.1.14 (protobuf-java relocated to `org.apache.hbase.thirdparty.com.google.protobuf`) |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | fresh OOM agent (stage 2), 2026-12-09, `pc89` (pc89 clock 2026-12-09 02:21–08:36 MST; 32 design runs + 2 harness checks, ≈ 6.3 h of node time; amendments A1–A3 in [`amendments.md`](amendments.md), all before the readings) |
| Verdict | **true positive** — `verified-OOM · deployment` (2 GiB 3/3 RS exits after one careless 96 MiB put; shipped 30.0 GiB default heap 3/3 with the Mixed stack; plain boundary ≈ 16 GiB: 12 GiB 3/3, 16 GiB 1/3, default 0/1) |
| Client type | **careless** for the verdict-carrying small-budget arm — one ordinary, legal 96 MiB `Put` (96 cells of 1 MiB binary data, inside every shipped size limit) sent once through the stock Java client (`Table.put`), exactly what order 56 sent; **malicious** for the default-heap arm (4 concurrent 255 MiB zero-filled puts timed against an RS whose memstore and block cache a workload has filled to their shipped capacities; §2.6). Checked in stage 2 (2026-12-09): unchanged, both arms ran with the stock 2.6.7 client as described |

## Summary

- **Conclusion (stage 2):** **true positive** (`verified-OOM · deployment`; §4). One ordinary 96 MiB stock-client put of
  binary data kills a 2 GiB RegionServer in 8–11 s (3/3): the heartbeat thread's `TextFormat` render of the in-flight call
  (`MonitoredRPCHandlerImpl.generateCallInfoMap:253`) throws `OutOfMemoryError: Java heap space` and the shipped
  `kill -9` ends the RS. A JFR census measured the render at **13.28 V** (1,336,701,616 B per 96 MiB put, as predicted) while
  the call queue charges the call its 100,665,613 wire bytes. At the shipped 30.0 GiB default heap four concurrent 255 MiB
  zero puts kill the RS 3/3 (+89–104 s) once memstore and block cache hold their shipped capacities (**Mixed**); without
  that stack the boundary is ≈ 16 GiB (8 and 12 GiB 3/3, 16 GiB 1/3, default 0/1), above the predicted 8–12 GiB. Matched
  controls (the same bytes in 1 MiB puts) and the intervention (render the class name only) keep the RS up 3/3 in both
  regimes. The master-side copy seen in hbase:B2 did not appear (the master never holds the RS's requests).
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

Stage 2 ran on **`pc89`** on 2026-12-09 02:21–08:36 MST (pc89's clock is MST; daemon logs and JFR are UTC) by a fresh
OOM-agent session. Freeze check at 02:21: sha256 of §1–§2 = `3b0923d5…8bdd0f4`, the stated hash. Node lock
`/mydata/s4/NODE-LOCK` taken at 02:21 (owner `jingsong-hbase-oom B11 MonitoredRPCHandlerImpl.generateCallInfoMap--… Wed
Dec  9 02:21:44 AM MST 2026`; no java process and no listener on 2181/16000–16030 before; `/mydata/jingsong-oom-hbase/U5/`
was not touched) and released at 08:36. **32 runs** of the design (34 run folders with the checks) plus two harness checks (HC-1, HC-2: tiny loads,
not readings): ≈ 6.3 h of node time, below the 7–9 h estimate. Every arm ran as designed (amendments A1–A3 in
[`amendments.md`](amendments.md) are instrument and layout records made before the readings; no arm, load, budget or
constraint changed). No escalation and no reruns were needed.

**Harness** ([`harness/`](harness/); node copy `/mydata/jingsong-oom-hbase/B11/harness/`): `B11Put.java` (stock
2.6.7 client: modes `create`, `seq`, `burst`, `fillbc`, `flushwait`, `scan`, `fillms`, `small`, `probe`; §2.6),
`MetaReady.java` (copied from hbase:B2), `run.sh` (one run: fresh `cp -a` of the distribution or of `dist-i1`, fresh conf /
rootdir / ZooKeeper data, ZooKeeper + HMaster with their own default heaps, the RS in a systemd user scope with
`MemorySwapMax=0` at the arm's `HBASE_HEAPSIZE` (none for the default arms); `VM.flags`, `/conf`; tables `t96` (1
region), `burst` (4), `victim` (1), and for the stack `bcfill` (16) and `ms` (92), all `DisabledRegionSplitPolicy`;
instruments; optional stack; victim probe (user `victim`, a Get of a small row every 1 s, 5 s timeouts); 30 s baseline;
loads; 30 s hold; endpoint extraction; stop; leftovers check; dump scan + deletion; JFR census; trim), `kpoll.py` (A1),
`batch.sh` + `chain.sh` + `spec-1.txt`…`spec-3.txt` (sequential drivers; each run gets a private copy of `run.sh`),
`summarize.py` (one JSON line per run), `census.py` (JFR allocation census), `hprof_big.py` (copied from hbase:B2),
`excerpt.sh`, `build-i1.sh` + [`I-1.diff`](harness/I-1.diff) (the §2.8 diff, byte-identical) + `i1-build.log`. Per-run
excerpts in [`logs/<run>/`](logs/) (`run.log`, `endpoint.txt`, `summary.json`, client logs, VM-log OOM lines, GC-log tail,
1-s jstat, K poll, probe sample, dump/census excerpts); running notes in [`logs/stage2-notes.md`](logs/stage2-notes.md).

**Environment (recorded per run).** `pc89` (the JVMs call it `node2.jason92-330682.misconfiguration-pg0.cloudlab.umass.edu`;
the RS registers as `pc89.cloudlab.umass.edu,16020`), Ubuntu 22.04, kernel `5.15.0-203-generic`, 32 cores, 125 GiB RAM,
8 GiB swap with 0 B used; the RS ran in a transient user scope with `memory.swap.max = 0` (`rs-swapmax.txt`), no memory
limit. OpenJDK `1.8.0_514`; `HBASE_OPTS` unset, so `bin/hbase` set `-XX:+UseConcMarkSweepGC` (ParNew young) and
`-XX:OnOutOfMemoryError=kill -9 %p` on every daemon; instrumentation only through `HBASE_REGIONSERVER_OPTS` (GC log,
`-XX:NativeMemoryTracking=summary`, `-XX:+LogVMOutput -XX:LogFile=<run>/logs/rs-vm-%p.log`; JFR in A0; heap dump in
D-hprof-2G) and `HBASE_MASTER_OPTS` (GC log, VM log). Resolved RS heap (`VM.flags`): **MaxHeapSize 2,147,483,648 B**
(`HBASE_HEAPSIZE=2g`; MaxNewSize 715,784,192, old gen 1,365–1,343 MB by jstat OC), 8,589,934,592 (8g; A0, B-8G),
12,884,901,888 (12g; B-12G), 17,179,869,184 (16g; B-16G), and **32,210,157,568 B = 30.0 GiB** with no `HBASE_HEAPSIZE` (D-, C-, I-1-default,
B-def; no `-Xmx` on the command line; MaxNewSize 2,006,515,712; CMS old gen capacity 29,495,744 K = 30.2 GB);
no `MaxDirectMemorySize` (= heap). WAL provider: `AsyncFSWALProvider` in every run (log line `WALFactory.java:185`).
`conf-diff.txt` of every run: only `hbase.cluster.distributed=true`, `hbase.tmp.dir`, `hbase.rootdir`
(`file://<run>/root`) and `hbase.zookeeper.property.dataDir`. From the RS's `/conf`: `hbase.regionserver.msginterval`
3000, handler count 30, `hbase.server.keyvalue.maxsize` / `hbase.client.keyvalue.maxsize` 10485760, flush size
134217728, block multiplier 4, MSLAB on, `hfile.block.cache.size` 0.4, `hbase.hregion.max.filesize` 10737418240,
`hbase.regionserver.optionalcacheflushinterval` 3600000, `zookeeper.session.timeout` 90000, `simple` auth (all
`hbase-default.xml`); `hbase.ipc.max.request.size`, `hbase.ipc.server.max.callqueue.size`,
`hbase.ipc.server.max.callqueue.length`, `hbase.regionserver.global.memstore.size`, `hbase.wal.provider`,
`hbase.ipc.warn.response.time` absent from every XML (code defaults, §2.4). The I-1 arms used
`/mydata/jingsong-oom-hbase/B11/dist-i1`: the same distribution with `MonitoredRPCHandlerImpl.class` compiled from
`~/hbase-2.6.7` + `I-1.diff` (JDK 8 `javac -source 8 -target 8` against `bin/hbase --internal-classpath`) and
`jar uf` into `lib/hbase-server-2.6.7.jar`: jar sha256 `c28a65af…` → `fc789df6…` (patched source `87f8c694…`; javap shows
`Object.getClass` / `Class.getName` at the former `toString` call). Live heap after full GC at the end of surviving 2 GiB
runs (`histo-end`): 36–37 MB (B; C-2G, I-1-2G, P-2G-text), 138 MB in A0 (8 GiB, the memstore holding the census puts).

### 3.1 Runs and readings

**Exit** = RS process exit, seconds after GO (and after the send of the put in flight); every exit below is the VM's
`# java.lang.OutOfMemoryError: Java heap space` / `# -XX:OnOutOfMemoryError="kill -9 %p"` / `# Executing /bin/sh -c
"kill -9 <rs pid>"` in `rs-vm-pid<rs>.log` (the `.out` keeps only `hbase-daemon.sh`'s `Killed` line), then the master's
`Processing expiration of pc89…,16020,…`. **Old max** = jstat old-gen used maximum / capacity. **K** = the call's wire
size: 100,665,613 B per 96 MiB put (the `queueSize` gauge while one put was queued; the 1-s `/jmx` samples, ≤ 10 s
cached, catch it only sometimes, A1). **Probe** = victim Gets OK/ERR before / after GO. Times in MST.

| Run | Arm | Heap | Load | Endpoint | Key readings |
|---|---|---|---|---|---|
| A0 | census (JFR) | 8 GiB | 5 × 96 MiB random42 puts (2 s gap), 1 × zero, 1 × text | none (by design) | puts 6.1, 5.4, 4.7, 4.3, 3.8 s (random), 1.33 s (zero), 1.38 s (text). **JFR, 5/5 random puts rendered** on the RS main thread `regionserver/pc89:16020`, one render per put, each a builder growth series 11.9 → 23.9 → 47.7 → 95.5 → 191.0 → 381.9 → **763,843,600 B** `char[]` (`AbstractStringBuilder.ensureCapacityInternal` ← … ← `TextFormat`) and a **572,858,016 B** `char[]` (`String.<init>` ← `StringBuilder.toString:412` ← `TextFormat$Printer.printToString:684` ← `AbstractMessage.toString:95` ← `MonitoredRPCHandlerImpl.generateCallInfoMap:253`): **D4c = 1,336,701,616 B = 13.28 V per render, exactly §2.2's prediction**; per value the escape builder's `char[]` 2.10 → 4.19 → 8.39 MB and the escaped String's `char[5,967,080]` (2,983,529 chars, e = 2.845); each render ≈ 4 s (first growth step to `toString`), the puts it hit took 3.8–6.1 s. The zero and text puts were not hit (no tick in their 1.3 s windows). D3: per random put the WAL `ByteArrayOutputStream` grew 16.8 → 33.6 → 67.1 → **134.2 MB** on `AsyncFSWAL-0` (as §2.2). D2: `ProtobufUtil.toPut:722` 1 MiB per value, then `AbstractMemStore.deepCopyIfNeeded` → `KeyValue.createByteArray` 1 MiB per value (note 2). JFR census of allocations ≥ 1 MiB (deduplicated; TLAB-sampled 1 MiB arrays undercounted): D4 19.96 GB, D3 1.84 GB, other 0.74 GB. K ≤ 0.1 GiB per call: **U (D4 1.34 GB + D3 0.13–0.27 GB) > C = 1 GiB with K = 0.094 GiB** on every hit, RS up. End: live heap 138 MB; master heap ≤ 0.41 GB. ([`logs/A0/census-excerpt.txt`](logs/A0/census-excerpt.txt)) |
| T-2G-1 | test | 2 GiB | 20 × 96 MiB random42, 2 s gap | **heap exit +8.0 s** (put 0, 5.4 s after its send) | old max 1,228 / 1,365 MB; CMS concurrent-mode failure, then the OOM; probe 29/0 → 4/16 |
| T-2G-2 | test | 2 GiB | same | **heap exit +11.3 s** (put 1, 5.1 s after its send) | put 0 OK in 1.6 s (not hit); old max 1,324 / 1,365 MB; probe 29/0 → 11/15 |
| T-2G-3 | test | 2 GiB | same | **heap exit +7.9 s** (put 0, 5.2 s after send) | old max 1,228 / 1,365 MB; probe 29/0 → 4/16 |
| D-hprof-2G | dump | 2 GiB | same + `HeapDumpOnOutOfMemoryError` | **heap exit +10.3 s** (put 0, 7.6 s after send; the dump ran first) | dump 921,673,793 B (sha256 `615749fcfb492ec7`, deleted after analysis): **OOM thrown on `regionserver/pc89:16020`** at `OutOfMemoryError.<init>` ← `Arrays.copyOfRange:3664` ← `String.<init>:207` ← `StringBuilder.toString:412` ← `TextFormat$Printer.printToString:684` ← `AbstractMessage.toString:95` ← **`MonitoredRPCHandlerImpl.generateCallInfoMap:253` ← `clone:57`** ← `TaskMonitor.processTasks:229` ← `getTasks:198/183` ← **`HRegionServer.buildServerLoad:1580` ← `tryRegionServerReport:1379` ← `run:1174`**; live in that frame the builder **`char[381,921,790]` = 763,843,580 B** (text starts `region {\n  type:`, the `MutateRequest`), the only `char[]` ≥ 1 MiB; the failing allocation was the 572.9 MB `String`. Handler `RpcServer.default.FPBQ.Fifo.handler=29` waits in `MonitoredRPCHandlerImpl.markComplete:221` (`CallRunner.run:154`) for the monitor the clone holds. Other arrays ≥ 1 MiB: 101 `byte[]` = 111 MB (the put's 96 memstore `KeyValue`s of 1,048,607 B and MSLAB chunks). ([`logs/D-hprof-2G/hprof-analysis-excerpt.txt`](logs/D-hprof-2G/hprof-analysis-excerpt.txt)) |
| C-2G-1 | matched control | 2 GiB | 1,920 × one 1 MiB random42 cell, 0.1 s gap (same bytes) | none | 1,920/1,920 OK (12–19 ms), 266 s; old max 612 / 1,343 MB; probe 29/0 → 275/0; live end 37 MB |
| C-2G-2 | matched control | 2 GiB | same | none | 1,920/1,920 OK; old max 557 MB; probe 273/0 |
| C-2G-3 | matched control | 2 GiB | same | none | 1,920/1,920 OK; old max 548 MB; probe 268/0 |
| I-1-2G-1 | intervention | 2 GiB (i1) | T-2G load | none | 20/20 puts OK (1.05–3.03 s); old max 1,167 / 1,343 MB; probe 99/0; live end 36 MB |
| I-1-2G-2 | intervention | 2 GiB (i1) | same | none | 20/20 OK (1.11–6.47 s); old max 1,182 MB; probe 99/0 |
| I-1-2G-3 | intervention | 2 GiB (i1) | same | none | 20/20 OK (1.04–3.23 s); old max 1,241 MB; probe 101/0 |
| P-2G-text | content dial | 2 GiB | 20 × 96 MiB of `'a'` (4.67 V render) | none | 20/20 OK (1.2–8.0 s; slow puts = renders); 2 CMS concurrent-mode failures; old max 1,248 / 1,365 MB; probe 109/1 |
| P-2G-zero | content dial | 2 GiB | 20 × 96 MiB of zeros (18.67 V render) | **heap exit +6.5 s** (put 0, 4.0 s after send) | old max 1,112 / 1,365 MB; probe 29/0 → 6/15 |
| D-default-1 | test (Mixed) | **30.0 GiB** | stack, then 4 threads × 255 MiB zero puts, 600 s budget | **heap exit +91.4 s** | stack 953 s: `bcfill` 13 GiB written (120 s), flushed + compactions settled (221 s), 2 scans → `blockCacheSize` 12.16–12.23 GB (0.94–0.95 of the 12.88 GB cache), `fillms` 92 × 120 MiB (497 s) → `memStoreSize` 11.58 GB (below the 12.24 GB low-water mark); old gen at GO 23.7 GB (D-default-2, -3: 23.9 GB). Burst: 4 puts accepted (10.9–58.7 s), K max 802,179,199 B (3 calls), `callQueueTooBig` 0; last Full GC (allocation failure) 28.47 → 28.47 GB live of 30.2 GB old, then `Java heap space` → `kill -9`; probe 25/0 → 31/10 (max gap 19.5 s) |
| D-default-2 | test (Mixed) | 30.0 GiB | same | **heap exit +88.5 s** | stack 1,086 s (block cache 12.16 GB, memstore 11.58 GB); 7 puts accepted (9.4–53.0 s), K max 1,069,572,099 B (4 calls ≤ 1 GiB); last Full GC 27.42 → 27.42 GB; probe 24/0 → 40/16 |
| D-default-3 | test (Mixed) | 30.0 GiB | same | **heap exit +103.7 s** | stack 900 s (12.16 GB, 11.58 GB); 4 puts accepted (12.8–56.7 s), K max 802,179,199 B; last Full GC 28.05 → 28.05 GB; probe 23/0 → 36/22 |
| I-1-default-1 | intervention | 30.0 GiB (i1) | D-default stack and burst | none (RS up at 600 s + hold) | stack 935 s (12.16 GB, 11.56 GB; old gen at GO 23.8 GB); 3 puts accepted in the first 17.6 s (as D-default), then the RS blocks updates on the global memstore (`Blocking updates: global memstore heapsize 12.3–12.5 G is >= blocking 11.9 G`; 510 MB flushes taking 52–162 s): puts stay in flight for 53–562 s; **12 puts (3.21 GB) accepted in 600 s**, K max 1,069,572,305 B, `callQueueTooBig` 63; old max 27.43 / 30.20 GB; live end 26.08 GB (`char[]` 8.6 MB); probe 23/0 → 694/2 |
| I-1-default-2 | intervention | 30.0 GiB (i1) | same | none | stack 1,046 s; 18 puts (4.81 GB) accepted; K max 1,069,572,183 B, `callQueueTooBig` 59; old max 27.87 GB; live end 23.84 GB; probe 27/0 → 705/2 |
| I-1-default-3 | intervention | 30.0 GiB (i1) | same | none | stack 959 s; 17 puts (4.55 GB) accepted; K max 1,069,572,208 B, `callQueueTooBig` 54; old max 27.56 GB; live end 23.82 GB; probe 19/0 → 700/1 |
| C-default-1 | matched control | 30.0 GiB | D-default stack, then 4 threads × **1 MiB** zero puts at ≤ 14.1 MB/s in total (A3), 600 s | none (RS up at 600 s + hold) | stack 984 s (block cache 12.16 GB, memstore 11.58 GB); **5,254/5,254 puts (5.51 GB) in 608 s** (9.06 MB/s: the global-memstore blocking throttled the writers below the cap; puts 7 ms – 6.9 s), 0 errors; K max 4.2 MB; old max 27.81 / 30.20 GB, 1 Full GC, no concurrent-mode failure; live end 23.99 GB; probe 22/0 → 539/2 |
| C-default-2 | matched control | 30.0 GiB | same | none | stack 932 s; 5,095/5,095 puts (5.34 GB) in 613 s (8.71 MB/s), 0 errors; old max 27.79 GB; live end 24.10 GB; probe 25/0 → 588/1 |
| C-default-3 | matched control | 30.0 GiB | same | none | stack 923 s; 5,135/5,135 puts (5.38 GB) in 605 s (8.90 MB/s), 0 errors; old max 27.81 GB; live end 24.02 GB; probe 14/0 → 570/1 |
| B-8G-1 | B-search (plain) | 8 GiB | no stack; 4 threads × 255 MiB zero puts, new puts for 300 s (wall budget 480 s) | **heap exit +35.1 s** | 6 puts accepted (7.9–21.5 s each); K max 1,069,572,099 B (4 calls), `callQueueTooBig` 0; memstore ≤ 1.87 GB; old max 6.19 / 6.58 GB; probe 29/0 → 28/16 |
| B-8G-2 | B-search (plain) | 8 GiB | same | **heap exit +45.1 s** | 6 puts accepted; old max 6.47 GB; 2 concurrent-mode failures; probe 29/0 → 31/13 |
| B-8G-3 | B-search (plain) | 8 GiB | same | **heap exit +54.8 s** | 13 puts accepted (8.3–22.0 s); old max 6.55 GB; probe 29/0 → 46/5 (the client's 4 errors are connection-refused after the exit) |
| B-12G-1 | B-search (plain) | 12 GiB | same | **heap exit +99.7 s** | 22 puts accepted; old max 10.26 / 10.88 GB; last Full GC (allocation failure) 8.91 → 8.91 GB live after 2 concurrent-mode failures; probe 29/0 → 80/12 |
| B-12G-2 | B-search (plain) | 12 GiB | same | **heap exit +180.4 s** | 37 puts accepted; old max 10.71 GB; probe 29/0 → 142/9 |
| B-12G-3 | B-search (plain) | 12 GiB | same | **heap exit +167.1 s** | 37 puts accepted; old max 10.52 GB; 3 concurrent-mode failures; probe 29/0 → 128/7 |
| B-16G-1 | B-search (plain) | 16 GiB | same | none (RS up at 480 s + hold) | 41 puts (10.96 GB) accepted, puts up to 153 s; K max 1,069,572,365 B, `callQueueTooBig` 14; old max 14.81 / 15.17 GB; live end 4.65 GB; probe 29/0 → 411/4 |
| B-16G-2 | B-search (plain) | 16 GiB | same | **heap exit +357.4 s** | 38 puts accepted; the exit came while the 4 puts sent before the 300-s mark were still in the handlers; old max 15.16 / 15.17 GB; `callQueueTooBig` 13; probe 29/0 → 270/10 |
| B-16G-3 | B-search (plain) | 16 GiB | same | none | 40 puts accepted, puts up to 300 s; `callQueueTooBig` 22; old max 14.62 GB; 5 concurrent-mode failures; live end 0.89 GB; probe 29/0 → 421/3 |
| B-def-1 | B-search (plain) | 30.0 GiB | same | none | 40 puts (10.70 GB) accepted, 1 put failed in the client after its retries (`CallTimeoutException`; puts up to 422 s); `callQueueTooBig` 41; old max 20.71 GB (old gen committed 22.41 GB, growing from the default initial heap); 1 Full GC, 2 concurrent-mode failures; live end 6.77 GB; probe 29/0 → 440/1 |

### 3.2 Deviations from the design and notes

1. **Amendments A1–A3** ([`amendments.md`](amendments.md), all made before the readings they touch): K and pool gauges
   from the RS `/jmx` servlet every 1 s instead of JMX attach every 500 ms (the attach poller's RMI connection was refused
   in harness check HC-1; the gauges are ≤ 10 s cached either way, so K per call is also taken from the request size);
   table layouts (`bcfill` 16 regions, `ms` one table of 92 regions, the scan step's stop rule); C-default's "same byte
   rate" as a client-side cap at the D-default mean accepted rate (14.1 MB/s). No arm, budget, load or constraint changed.
2. **A copy §2.2 did not list (transient, not the holder).** A0's JFR shows the memstore deep-cloning every cell > 256 KiB
   that MSLAB refuses (`AbstractMemStore.doAdd` → `deepCopyIfNeeded` → `ExtendedCell.deepClone` → `KeyValue.createByteArray`,
   1 MiB per value), so D2 is **allocated twice** (the `toPut` copy becomes garbage after the add) and retained once (the
   dump's 96 `KeyValue` arrays of 1,048,607 B). It adds ≤ 1 V of transient heap per put; it changes neither the
   classification nor the holder (D4 is ≥ 13 V).
3. **Hit rate.** §2.5 expected P(hit) ≈ 0.3–0.7 per 96 MiB random put; measured: A0 5/5 random puts hit, T-2G/D-hprof 4/5
   puts hit (T-2G-2's put 0, 1.6 s, was missed), zero/text puts in A0 0/2 (≈ 1.3 s windows) but P-2G-zero's put 0 hit. A
   hit stretches the put to 3.8–6.1 s (the render ≈ 4 s holds the handler's monitor; D-hprof shows handler 29 blocked in
   `markComplete`), so the next tick can hit the same call again.
4. **Default heap: why the in-flight calls are rendered for minutes.** With the stack in place, each 255 MiB put pushes the
   global memstore over its limits; the RS blocks updates (`Blocking updates: global memstore heapsize … >= blocking
   11.9 G`) while 510 MB flushes take 50–160 s. The blocked calls are RUNNING in their handlers, so every 3-s heartbeat
   renders all of them (4 × 255 MiB zero puts: ≈ 3 × 2.14 GB `String`s + a 4.29 GB builder per tick on top of ≈ 23.8 GB
   standing). In I-1-default the same calls wait just as long and the RS lives.
5. **Victim impact.** In every exit run the victim probe's Gets fail from the exit on (the single RS also carried
   `hbase:meta`): e.g. T-2G-1 29/0 → 4/16, D-default-3 23/0 → 36/22; in D-default the probe also stalled up to 16.5–19.5 s
   before the exit (GC). No probe errors in the controls and interventions beyond 1–2 timeouts at the default heap.
6. **Master-side path (coordinator's question, hbase:B2 context).** Not seen in B11's runs: the HMaster never received the
   puts (they go to the RS), its heap stayed ≤ 0.57 GB used (jstat, 1 s) in every run, and nothing in its GC log
   points to a large render. The master's own `TaskMonitor` renders only the master's RPCs (B2's forged
   `reportRSFatalError`); the RS heartbeat sends task descriptions/status/state only (§2.1 step 3), so a large RS-side
   param never reaches the master. (hbase:B1's T-def-3 dump also caught this RS-side render while its heap was full.)
7. **Collector and swap.** CMS (ParNew) in every RS; no swap used (scope `memory.swap.max = 0`); `-XX:+LogVMOutput` kept the
   VM's OOM lines that `hbase-daemon.sh` overwrites in the `.out`.
8. **Node time.** The default-heap stack took 900–1,086 s per run (13 GiB write 120–173 s; flush and compactions
   202–307 s; two 13 GiB scans 16–26 s each; the 92 × 120 MiB memstore fill 471–503 s, slowed by CMS cycles with
   ≈ 24 GB live); the optional seed root-dir copy (§2.9) was not used.
9. **Plain boundary above the prediction.** §2.5/§2.8 predicted the unstacked burst's boundary at 8–12 GiB (exit at 8,
   survive at ≥ 12 GiB). Measured: 8 GiB 3/3 and **12 GiB 3/3** exits, **16 GiB 1/3** (B-16G-2 at +357 s; the other two up
   for 480 s), the default heap 0/1 (B-def-1). The arithmetic counted one render as the 4.3 GB builder but the `toString`
   adds a 2.1 GB `String` while the builder is still live (A0 measured both: 13.28 V = builder 7.59 V + String 5.69 V for
   random bytes), and the memstore of 255 MiB puts fills toward its own 0.4-heap limit between flushes (1.1–2.1 GB seen at
   12–16 GiB). Recorded as readings; the arm ran as frozen and nothing was re-run or extended (no 20/24 GiB runs).
10. **C-default byte rate.** The client-side cap of A3 (14.1 MB/s, the D-default mean accepted rate) was not reached: with the
    stack in place the global memstore blocked updates in C-default too, and the four 1 MiB writers moved 8.7–9.1 MB/s
    (5.3–5.5 GB in ≈ 605 s each, 2.9–5.1× the 1.07–1.87 GB the D-default runs moved before their exits). The control's
    difference is the one the design intends: ≤ 4 MiB in flight (rendered at ≤ 75 MB per tick) instead of ≈ 1 GiB.
11. **What made the default-heap exits.** Without the stack the same burst leaves the 30 GiB RS up (B-def-1: old gen ≤ 20.7
    GB); with the stack (≈ 23.8 GB standing) it exits 3/3 (D-default), and without the render (I-1-default) or with the
    same bytes in 1 MiB calls (C-default) the stacked RS stays up 3/3 each. So at the shipped heap both the render excess
    and the memstore/block-cache occupancy at their shipped capacities are needed (**Mixed**, §2.1).

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md); the endpoint is reached at the
  ideal 2 GiB budget with a careless client and at the shipped default heap with the frozen Mixed stack).
- **Protocol status (detail):** `verified-OOM · deployment`. RegionServer process exit (VM-raised `Java heap space`, then
  the shipped `-XX:OnOutOfMemoryError="kill -9 %p"`) at **2 GiB 3/3** after one ordinary 96 MiB put, and at the **shipped
  30.0 GiB default heap 3/3** with four concurrent 255 MiB zero puts once memstore and block cache hold their shipped
  capacities (Mixed). Without that stack the same burst's boundary is ≈ 16 GiB (8 GiB 3/3, 12 GiB 3/3, 16 GiB 1/3 exits;
  the default heap 0/1).
- **Classification:** **bypass — accounting mismatch** (U > C, K ≤ C) against `hbase.ipc.server.max.callqueue.size`
  (C = 1 GiB of outstanding call bytes). One accepted 96 MiB put is charged K = 100,665,613 wire bytes; the heartbeat
  render of that one call allocates U = 1,336,701,616 B of `char[]` (13.28 V; A0 JFR) on top of the request's own copies,
  so U > C from a single call. At the default heap the ≤ 4 admitted 255 MiB calls (K ≤ 1,069,572,365 B ≤ C) render
  ≈ 10.7 GB per tick. At the default heap the case is **Mixed**: both the render excess and the memstore and block cache
  at their shipped capacities are needed (B-def-1 survives without the stack; I-1-default and C-default survive with it).
  The label stays **B** (§2.10 call 2). Interpretation: suspected implementation defect (a diagnostic text rendering,
  unbounded in the request size, on the RS heartbeat path); known and open upstream as HBASE-30092.

| | Requirement | Met? | Evidence |
|---|---|---|---|
| V1 | endpoint in ≥ 3 runs from clean starts | **yes** | T-2G **3/3** RS exits (+8.0 / +11.3 / +7.9 s, during put 0 / 1 / 0); D-hprof-2G (+10.3 s); P-2G-zero (+6.5 s). Default heap: D-default **3/3** (+91.4 / +88.5 / +103.7 s). B-search: 8 GiB 3/3, 12 GiB 3/3, 16 GiB 1/3 |
| V2 | matched control ≥ 3, no endpoint | **yes** | C-2G 3/3: the same 1,920 MiB of the same bytes as 1,920 one-cell 1 MiB puts, same build, budget and client: 1,920/1,920 OK, RS up, old gen ≤ 612 MB of 1,343 MB. C-default 3/3: same stack, 4 writers of 1 MiB zero puts at ≤ 14.1 MB/s (A3): 5,095–5,254 puts (5.3–5.5 GB) each in ≈ 605 s, RS up, old gen ≤ 27.8 of 30.2 GB |
| V3 | U measured independently of K | **yes** | U: A0 JFR census (per random 96 MiB put, a `char[]` builder series to 763,843,600 B plus a 572,858,016 B `String` from `generateCallInfoMap:253` on the RS main thread = 13.28 V, exactly §2.2), the D-hprof-2G dump (builder `char[381,921,790]` live in the render frame), jstat and GC logs. K: the call-queue byte gauge (`queueSize`, 1-s `/jmx`, A1) and the request's wire size: 100,665,613 B per 96 MiB put, ≤ 1,069,572,365 B for the 255 MiB bursts |
| V4 | intervention removes the endpoint ≥ 3 | **yes** | I-1 (the render records only the param's class name; [`harness/I-1.diff`](harness/I-1.diff) = the §2.8 diff, jar sha256 `c28a65af…` → `fc789df6…`, `harness/i1-build.log`): I-1-2G 3/3 RS up, 20/20 puts each; I-1-default 3/3 RS up for 600 s with the same stack and burst (12–18 puts accepted, the same calls blocked in flight for minutes). The unmodified build failed 3/3 in each regime in the same session |
| V5 | first error with thread/stack + holder | **yes** | Every exit: `rs-vm-pid<rs>.log` `java.lang.OutOfMemoryError: Java heap space` then `Executing /bin/sh -c "kill -9 <pid>"`. D-hprof-2G: thrown on `regionserver/pc89:16020` at `StringBuilder.toString:412` ← `TextFormat$Printer.printToString:684` ← `AbstractMessage.toString:95` ← `MonitoredRPCHandlerImpl.generateCallInfoMap:253` ← `clone:57` ← `TaskMonitor.processTasks:229` ← `HRegionServer.buildServerLoad:1580` ← `tryRegionServerReport:1379` ← `run:1174`, the 763.8 MB builder live, handler 29 blocked in `markComplete:221` on the clone's monitor. Default heap: last Full GC 27.4–28.5 GB live of 30.2 GB old before each exit |
| V6 | default constraints | **yes** | `conf-diff.txt` of every run = the 4 bring-up keys only; `/conf` and `rs-vmflags.txt`: request size, call-queue size and length, global memstore, block cache, handler count, cell size limits, `msginterval` at their shipped or code defaults; `bin/hbase`'s CMS and `OnOutOfMemoryError`. No test arm changed a constraint (I-1 is a code patch in the intervention arms only; the budget is the only test-arm dial) |
| V7 | acceptable budget | **yes** | 2 GiB (ideal) 3/3 and the JVM default **30.0 GiB** (no `-Xmx`, MaxHeapSize 32,210,157,568 B) 3/3 with the Mixed stack. Without the stack: boundary ≈ 16 GiB (12 GiB 3/3, 16 GiB 1/3, default 0/1) |

- **Result:** One ordinary 96 MiB stock-client put of binary data kills a 2 GiB RegionServer (3/3, +8–11 s) because its 3-s
  heartbeat renders the in-flight request as 1.34 GB of escaped text (13.3× its size) that the 1 GiB call-queue cap never
  counts; at the shipped 30.0 GiB default heap four concurrent 255 MiB zero puts kill it 3/3 (+89–104 s) once memstore and
  block cache hold their shipped capacities (Mixed), while without that stack the same burst kills 8 and 12 GiB RSs 3/3 and
  16 GiB 1/3 and the default heap survives (0/1).
- **Reason:** with the shipped settings the RS heartbeat (`hbase.regionserver.msginterval` 3 s) clones every monitored RPC
  task, and the clone of a RUNNING handler prints the call's whole protobuf param with `TextFormat`, which writes every
  non-printable byte of a `bytes` field as a 4-character octal escape into a `char[]` builder and then copies it into a
  `String`. For a legal single `Put` the render is 13.28× the request for random bytes and 18.67× for zeros (A0, P-2G), all
  on the RS main thread, while the only aggregate request control, the 1 GiB call-queue byte cap, charges the call its wire
  bytes. At 2 GiB one rendered put is enough (T-2G 3/3, D-hprof-2G: the OOM is thrown inside that render). The same bytes in
  1 MiB calls (C-2G, C-default) and the same calls with only the render removed (I-1-2G, I-1-default) leave the RS up, so
  the endpoint follows the uncounted render of a large in-flight request, not the volume written. At the default heap the
  call queue admits ≤ 4 max-size calls, so the render alone does not reach 30 GiB (B-def-1); with memstore and block cache at
  their shipped capacities (≈ 23.8 GB standing), each 255 MiB put drives the global memstore into blocking, the blocked
  calls stay RUNNING for minutes, every tick renders them again, and the RS dies 3/3. Interpretation: a bypass by
  accounting mismatch (clue pattern CP-1: the counted unit is the request's wire bytes, not the heap the server spends on it)
  through one item materialized whole as a string rendering (CP-12); open upstream as HBASE-30092 (§1.4).
- **For retry:** not applicable.
- **Owner notes:**
  - (a) **Plain boundary above the prediction** (§3.2 note 9): 12 GiB exits 3/3 and 16 GiB 1/3, where §2.5 predicted
    8–12 GiB; the frozen arm ran unchanged and was not extended. The Result line names it. *Recommendation:* file as
    measured.
  - (b) **Mixed at the default heap** (§3.2 note 11; §2.10 call 2): the default-heap exits need the stack at the shipped
    memstore and block-cache capacities; the label stays B. *Recommendation:* accept, with "Mixed" in the Result as written.
  - (c) **Client type unchanged:** careless at 2 GiB (one legal put through `Table.put`, as order 56), malicious at the
    default heap (4 timed concurrent 255 MiB puts against a filled RS). *Recommendation:* keep the row as frozen.
  - (d) **A transient copy §2.2 did not list** (§3.2 note 2: the memstore's `deepCopyIfNeeded` copies each > 256 KiB cell
    once more). Not a new holder (≤ 1 V transient). *Recommendation:* note only.
  - (e) **Master-side path not seen** (§3.2 note 6; coordinator's B2 question): the RS-side param never reaches the master;
    the HMaster stayed ≤ 0.57 GB used with no Full GC in all 34 runs.
  - (f) **Wave-plan wording** "≈ 25 concurrent at the default heap" is not reachable (the call queue admitted ≤ 4 max-size
    calls; `callQueueTooBig` up to 63 per run). *Recommendation:* use this Result line instead.
  - (g) Amendments A1–A3 ([`amendments.md`](amendments.md)) were all made before the readings they touch; none changed an arm,
    load, budget or constraint.
- **Node state:** `pc89` after the last run (checked 2026-12-09 08:35 MST): no java process, no driver or waiter shell, no
  transient scope, no listener on 2181 or 16000–16030; node lock `/mydata/s4/NODE-LOCK` (owner line checked, ours) removed at
  08:36:23. The D-hprof-2G dump was deleted after analysis (size and sha256 prefix in `logs/D-hprof-2G/hprof-deleted.txt`);
  each run's distribution copy and table data were deleted by `run.sh`; the I-1 distribution `dist-i1` (406 MB) was deleted
  (rebuild with `harness/build-i1.sh`). Left: **`/mydata/jingsong-oom-hbase/B11/`, 137 MB** (`runs/` with 34 run folders:
  daemon, GC and VM-output logs, jstat, K-poll and probe logs, end histograms, A0's `census.jfr` 5.2 MB; `excerpts/` (= this
  folder's `logs/<run>/`); `harness/`; `i1-src/`, `i1-out/` (patched source and class); `private/` (per-run `run.sh` copies);
  `batch.log`; `runs-<run>.out`). `/mydata/jingsong-oom-hbase/U5/` was not touched.
