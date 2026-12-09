# B1 — HRegion.reckonDeltasByStore: one Append that names one qualifier k times builds k fresh `byte[old+delta]` copies of a ~10 MiB cell, all live at once (10 MiB check per merged cell, front-door limits count ~18 B per delta)  <!-- file: hbase/cases/HRegion.reckonDeltasByStore--duplicate-qualifier-append-builds-k-merged-cells/HRegion.reckonDeltasByStore--duplicate-qualifier-append-builds-k-merged-cells.md -->

| Field | Value |
|---|---|
| Case ID | `B1` = `hbase:B1` (B = bypass case; README "ID prefixes"; number = wave-1 rank 1) |
| From | `hbase:OC-288` of the phase 1 OOM candidate list (triage 2026-12-08 rank 1, class B; wave-1 rank 1, approved 2026-12-09). `hbase:OC-287` (distinct-column form, same case file) is related, not covered (§1.2) |
| Phase-1 case file | [`hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous.md) (Jingsong, queue order 76; no stage-4 result) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7`, commit `a1fad67`, `~/hbase-2.6.7`); built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514` |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | `pending` |
| Verdict | `pending` |
| Client type | malicious — one stock-client Append that repeats one qualifier hundreds to thousands of times against a ~10 MiB cell: a pointless request built to amplify (a careless client that repeats a column a few times, the HBASE-12948 usage, builds only a few copies and stays far below any heap) |

## Summary

- **Conclusion:** `pending` (stage 2).
- **Hypothesis under test (stage 1):** for an Append, `MutationBatchOperation.reckonDeltasByStore` reads the current
  value once and then, for every delta, allocates a fresh `byte[old + delta]` holding old‖delta (`HRegion.java:4100-4104`).
  When the deltas repeat one qualifier, the current-value index does not advance (`:4087-4089`), so all k deltas merge
  with the **same** old value, and every merged cell is kept in `cellPairs` (`:4116`) and in `results` (`:4119`, on by
  default) until the batch is written and answered. The only size check on this path compares **each** merged cell with
  `hbase.server.keyvalue.maxsize` = 10 MiB (`:4107-4114`); nothing bounds how many merged cells one Append builds. Every
  front-door limit (`checkCellSizeLimit`, the 256 MiB request cap, the 1 GiB call queue, the client's 10 MiB cell check)
  counts the request's deltas, ≈ 18 B each. So after one Put of a 10,485,700-byte value (accepted), one Append of k
  one-byte deltas on that column (≈ 18 B × k on the wire) makes one RPC handler hold k × 10.0 MiB of heap at once.
- **Predicted endpoint:** RegionServer **heap exit via `kill -9`**: `java.lang.OutOfMemoryError: Java heap space` (or
  `GC overhead limit exceeded`) inside `reckonDeltasByStore` in an RPC handler thread, then the stock
  `-XX:OnOutOfMemoryError="kill -9 %p"` kills the RS (`bin/hbase:894-897`). At a 2 GiB RS heap one Append with k = 400
  (≈ 7.3 KB) is predicted to kill the RS after **k ≈ 155–190** merged cells, within seconds; at the shipped default heap
  (≈ 30.0 GiB on these nodes) one Append with k = 6,000 (≈ 108 KB) after **k ≈ 2,580–3,045**, within ≈ 20 s – 5 min.
  Every region of the RS (all users' tables and `hbase:meta` in this one-RS deployment) becomes unavailable.
- **Root cause claimed:** bypass by accounting mismatch: the per-cell cap bounds each merged cell, the request-level caps
  charge delta wire bytes, and no control charges the merged bytes an Append builds; equal-qualifier deltas each pay for
  a full copy of the old value although only the last is kept ("last edit wins", HBASE-12948). JIRA prior art: no issue
  reports it (§1.4).

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-09)

> | OC-288 | 2026-12-08 | `hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous` | guided | RegionServer: The limit caps each merged Append cell (10 MiB), not how many merged cells one Append or minibatch builds. reckonDeltasByStore merges every delta with the old value into a fresh byte[old+delta] and keeps all of them in cellPairs/results until WAL, memstore and the response. Repeating one qualifier k times multiplies one ~10 MiB cell k times: about 1 GB from a ~3 KB request at k=100, and about 10 GB at k=1000. Every front-door limit counts only delta bytes. [details](runs/p1-hbase-2026-12-08.md#oc-288) | CP-1, CP-2, CP-6, CP-7, CP-12 | open |

Details (`runs/p1-hbase-2026-12-08.md#oc-288`), in short: holder `reckonDeltasByStore`, one new cell per delta, a fresh
`byte[delta + old]` for an Append (`HRegion.java:4100-4104`), kept in `cellPairs` (`:4116`) and `results` (`:4119`,
`isReturnResults()` true when unset, `Mutation.java:525-527`), both live through the mini-batch (`:3917-3919`); the deltas
are sorted (`:4053`) and the index does not advance on an equal next qualifier (`:4085-4089`); the check is per cell
(`:4107-4109`); the 1 GB row cap counts only cells the scanner reads; `checkCellSizeLimit` sees deltas only
(`RSRpcServices.java:967-980`); request and call-queue limits count wire bytes; memstore checks run before the batch;
the response-size setting only logs; the hotness protector ships off. Size: "≈ 1 GB for k = 100 (≈ 3.5 KB request) and
≈ 10 GB for k = 1000 (≈ 35 KB request)"; "Held ÷ counted is about 10 MiB / 35 B ≈ 300,000×".

Triage (`runs/triage-2026-12-08.md`): §1 group 1 "RS Append merge amplification … → OC-288; OC-287 (2 rows)"; §3 rank 1,
class B, default-reachable yes (merge agent read `HRegion.java:4053-4130`), single node, RS, privilege
"unauth. [table writer]", client "malicious (one Append with ~400 deltas on one qualifier: a pointless request built to
amplify)", "k = 100 is about 1 GiB, and k ≈ 400 (a request of about 14 KB) passes a 4 GiB heap. Run: seconds. A heap OOME
in the handler leads to `exitIfOOME`/halt and `kill -9`." §4 notes: real-bug flag ("It looks unreported; the top
candidate for a stage-3-a JIRA check"); HBASE-26036 is the source comment next to the code, about copying cells to the
heap, not the duplicate-qualifier merge; merge decision "OC-287 is the distinct-column form (bounded by the 1 GiB row
read)".

**Checked against the source (§2.1); corrections and additions to the row:**
- **Wire size per delta is ≈ 18 B, not ≈ 35 B.** The stock client sends an Append as protobuf `QualifierValue`s, not a
  cell block (`ProtobufUtil.java:1286-1297`): qualifier (1 + 1 + 1 B), value (1 + 1 + 1 B), timestamp `LATEST_TIMESTAMP`
  (1 + 9 B), framing (2 B). k = 400 is ≈ 7.3 KB, not 14 KB; the stage-2 harness measures it.
- **One more transient copy on the success path:** appended cells larger than the MSLAB maximum allocation (256 KiB,
  `MemStoreLAB.java:58`) are not copied into MSLAB, so `doAdd` deep-clones each one (`AbstractMemStore.java:156-171`,
  `:207-212`); with k equal keys the memstore keeps only one (`CellSet.java:162-164`, `put` replaces). Plus the WAL encode
  into a doubling `ByteArrayOutputStream` on the local filesystem (`AsyncFSOutputHelper.java:80`,
  `WrapperAsyncFSOutput.java:43`, `:61-63`; `ByteArrayOutputStream.java:79-97`) and the response cell block. These copies
  come **after** all k merged cells exist; the test arms are sized so the merged cells alone exceed the heap (§2.4), and
  only the controls and calibration reach the later copies.
- **The memstore counter does not overcount here:** for a big cell not copied into MSLAB, `mslabUsed` is false and a
  replaced duplicate adds 0 (`Segment.java:307-323`).
- **Old-value read:** `Get.addColumn` collapses the k equal qualifiers into one (`TreeSet`, `Get.java:197-207`), so the
  scanner returns one ~10 MiB cell; the 1 GiB `hbase.table.max.rowsize` never trips.

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-288` | `reckonDeltasByStore` merged cells; one Append, k deltas on **one** qualifier of a near-10 MiB cell | yes (primary) |
| `OC-287` | same holder; one Append, one delta on each of **many distinct** near-10 MiB columns of one row; bounded by the 1 GiB row read per family per call, ≈ 2–3 GiB per call, × handlers | **no**: a different trigger (needs ~100 stored 10 MiB columns per GiB and the row-read bound; a convergence across handlers). Stays `open`; a later case |
| Increment form | same loop; merged cell is 8 bytes | **no**: no amplification (8 B per cell) |

Stage 1 changes no Status in the repository; the coordinator marks `OC-288` `picked: hbase:B1`.

### 1.3 Phase-1 case and stage 4

- **Phase-1 case** (`hbase.server.keyvalue.maxsize`, check [`HRegion.java:4109`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L4109)),
  estimate `positive`: the check rejects any Append/Increment whose **merged** cell exceeds the limit, before WAL and
  memstore; "It is a per-cell cap only: it does not bound total memstore, WAL or HFile bytes." Its A3 names the transient
  `byte[old+delta]` allocated before the check ("bounded by about 2×L") but treats one delta at a time; it does not
  consider k deltas on one qualifier. Its B-tier design (unit test with `HRegion.append`, d = 1000 B) never repeats a
  qualifier.
- **Stage 4:** none for order 76 (no `results/` file, no `case-notes.md` entry; stage 5 ran before stage 4 by owner
  decision). Related stage-4 evidence of the endpoint shape: order 56 (`hbase.ipc.max.request.size-decode-maxFrameLength-2`)
  saw an accepted 96 MiB put end a small-heap RS "through the stock `-XX:OnOutOfMemoryError=kill -9 %p` (RS `.out`:
  `Killed`; last RS log lines a WAL roll)", with no OOM line in the RS log, and its RS GC log was overwritten by a later
  JVM: both shape the instruments here (§2.6).

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-09 04:45–04:53 UTC, `https://issues.apache.org/jira/rest/api/2/search`, `project = HBASE`, requests
≥ 2 s apart (3 s used). Raw JSON in `jira/` here (`q1.json`–`q13.json`, issue files `<KEY>.json`).

| # | JQL (after `project = HBASE AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "reckonDeltas"` | 5 | HBASE-22274 (merged-cell check), HBASE-19427, HBASE-16971, HBASE-25827, HBASE-16652 — related or off point |
| q2 | `text ~ "append" AND text ~ "\"same qualifier\""` | 1 | none (HBASE-14949, WAL split names) |
| q3 | `text ~ "append" AND text ~ "\"duplicate qualifier\""` | 0 | — |
| q4 | `text ~ "append" AND (text ~ "OutOfMemoryError" OR text ~ "OOM")` | 53 | none on point (first 30 read by summary; HBASE-10925 RowTooBigException on reads, HBASE-30092 in-flight request stringification — related) |
| q5 | `text ~ "\"hbase.server.keyvalue.maxsize\""` | 3 | HBASE-22274, HBASE-24401, HBASE-18043 — the key's history, related |
| q6 | `summary ~ "append" AND (summary ~ duplicate / "same column" / multiple / qualifier)` | 4 | none (shell qualifier, tag duplication HBASE-11510/18030) |
| q7 | `text ~ "append" AND text ~ "\"same column\""` | 12 | **HBASE-12948** (related); rest off point |
| q8 | `(text ~ increment OR text ~ append) AND text ~ duplicate AND text ~ column AND created >= 2017-01-01` | 13 | none on point (tag-length overflow HBASE-18030/25827) |
| q9 | `text ~ "postAppendBeforeWAL"` | 3 | none (coprocessor API, HBASE-21660, HBASE-26001) |
| q10 | `summary ~ "append" AND summary ~ "memory"` | 1 | none (HBASE-22582 compaction writer) |
| q11 | `summary ~ "append" AND (summary ~ large / size / big)` | 4 | HBASE-22274, HBASE-24401, HBASE-19133 (big appended cells into MSLAB on flattening), HBASE-7883 — related |
| q12 | `text ~ "\"last edit wins\""` | 1 | **HBASE-12948** |
| q13 | `(summary ~ increment OR summary ~ append) AND (summary ~ OOM / OutOfMemory / heap)` | 0 | — |

Closest issues, read in full:
- **HBASE-12948** "Calling Increment#addColumn on the same column multiple times produces wrong result" (Closed, Fixed
  1.0.1/1.1.0/0.98.11/2.0.0; in 2.6.7: commit `b92ff24b0e`). It introduced the `currentValuesIndex` rule at
  `HRegion.java:4087-4089`: equal-qualifier deltas each merge with the same old value, "last edit wins", to keep 0.94's
  results. Memory is not discussed. **Related** (origin of the loop; semantics by design, cost not considered).
- **HBASE-22274** "Cell size limit check on append should consider cell's previous size" (Fixed 2.1.5/2.2.0; in 2.6.7:
  `911c67e251`): added the per-merged-cell check at `:4107-4114`. **Related** (the control; per cell by design).
- **HBASE-30092** (Patch Available, 2026-04): `MonitoredRPCHandlerImpl.generateCallInfoMap()` stringifies an in-flight
  request protobuf and can OOM the RS heartbeat path. **Related** (another allocation during a long in-flight call; for
  this Append the string is ≈ 1 MB at k = 6,000; outcome row O2).
- HBASE-24401, HBASE-18043, HBASE-10925, HBASE-26036: related only.

**Prior-art verdict: `new`** (no exact or partial issue: no report of equal-qualifier Append amplification or of an OOM
from merged Append cells). Not a known-fixed bug, so not a positive control. Stage 3-a repeats the check on the verified
mechanism.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **bypass — accounting mismatch**; technique note [`bypass-playbook.md`](../../../bypass-playbook.md) "accounting mismatch": the controls charge a quantity (delta wire bytes; one merged cell) that differs from the memory held (k merged cells))

Path of one Append on the default deployment (stock client → RS 16020, `simple` auth):

1. **Client.** `RawAsyncTableImpl.append` validates only that the Append is not empty and that each **sent** cell is
   ≤ `hbase.client.keyvalue.maxsize` = 10,485,760 (`RawAsyncTableImpl.java:307-308`, `ConnectionUtils.java:517-537`).
   `Append.addColumn` appends to a list, so equal qualifiers are kept (`Append.java:160-162`, `Mutation.java:146-153`).
   The request is one `MutateRequest` with protobuf `QualifierValue`s (`ProtobufUtil.java:1286-1297`), ≈ 18 B per delta.
2. **RPC front door.** The frame is checked against `hbase.ipc.max.request.size` = 256 MiB (`RpcServer.java:196`,
   `NettyRpcFrameDecoder.java:82`) and the call queue against 1 GiB of request bytes (`RpcServer.java:153`): both charge
   wire bytes. `RSRpcServices.mutate` (`:2998`) runs `reclaimMemStoreMemory()` once before the call (`:3018`), the quota
   check (off: `QuotaUtil.java:71`), and `append(...)` (`:3045`): `ProtobufUtil.toAppend` keeps every `QualifierValue` as
   a cell (`ProtobufUtil.java:882-887`, `:844-854`), `checkCellSizeLimit` checks each **delta** (`RSRpcServices.java:753`,
   `:967-980`), then `HRegion.append` (`:7893-7905`, `checkResources()` at `:7896` on the memstore counter).
3. **Region.** `batchMutate` (`:4584`, `checkResources()` again at `:4592`) → `doMiniBatchMutate` (`:4618`) takes the row
   lock and calls `prepareMiniBatchOperations` (`:4662`), which for an Append with `returnResults` (default true,
   `Mutation.java:525-527`) makes `results = new ArrayList<>(mutation.size())` (`:3917`) and calls `reckonDeltas` (`:3918`,
   `:4007-4030`) → `reckonDeltasByStore` (`:4044`) per family.
4. **The merge (holder).** `cellPairs = new ArrayList<>(deltas.size())` (`:4048`); the deltas are sorted (`:4053`, stable,
   equal keys keep client order); a `Get` adds each qualifier to a `TreeSet`, so k equal qualifiers read **one** current
   cell (`:4056-4059`, `Get.java:197-207`) through a `RegionScanner` (`:4071-4075`). For each delta i (`:4079`): the
   current value matches the qualifier (`:4082-4086`), and the index advances **only** when the next delta has a different
   qualifier (`:4087-4089`) — so all k equal-qualifier deltas get the same old cell. `reckonDelta` (`:4131-4153`) calls the
   supplier, which allocates **`new byte[delta.getValueLength() + oldCell.getValueLength()]`** and copies old‖delta into
   it (`:4100-4104`); the new cell is built with `CellBuilderType.SHALLOW_COPY` (`:4142`), so it references that array
   without another copy. The check `if (region.maxCellSize > 0)` / `if (newCellSize > region.maxCellSize)` (`:4107-4114`)
   compares **this one cell** (serialized size + 4 = value + 27 B for 1-byte row/family/qualifier) with 10,485,760 and
   throws only for that cell. The cell is added to `cellPairs` (`:4116`) and `results` (`:4118-4120`). After the loop the
   (empty) coprocessor host returns the same pairs (`:4122-4128`) and the list of new cells is returned (`:4130`).
5. **Lifetime.** All k merged arrays are reachable from the handler thread from their allocation until the call ends:
   `cellPairs`/`results` during the loop; then `familyCellMaps[index]` (`:3918`), `this.results[index]`
   (`Result.create`, `:3919`), the WALEdit (`:4666`), the memstore write (`:4689`) and the `OperationStatus` (`:4715`),
   and the response cell block (`RSRpcServices.java:634-644`, `:3068`). Nothing is released between deltas.
6. **Later copies (success path only).** WAL: AsyncFSWAL is the default provider (`WALFactory.java:84`); on the local
   filesystem its output is `WrapperAsyncFSOutput` (`AsyncFSOutputHelper.java:80`), which encodes the whole entry into a
   doubling `ByteArrayOutputStream` (`WrapperAsyncFSOutput.java:43`, `:61-63`; growth `ByteArrayOutputStream.java:79-97`,
   `BufferOverflowException` above `MAX_ARRAY_SIZE`): up to ≈ 3× the entry transiently. Memstore: each merged cell
   (> 256 KiB) is deep-cloned (`AbstractMemStore.java:156-171`), the k−1 earlier clones are dropped at once
   (`CellSet.java:162-164`). Response: the k cells are encoded into a cell block from the RPC `ByteBuffAllocator`
   (pooled 65 KiB direct buffers up to 30 × 31 × 2 = 1,860 ≈ 118 MiB, then heap; `ByteBuffAllocator.java:121`,
   `:182-186`).
7. **Failure.** When an allocation fails, HotSpot runs `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894-897`)
   synchronously before the exception reaches Java code, so the RS is killed; if Java code saw it first, `CallRunner`
   (`CallRunner.java:163-172`) → `RSRpcServices.exitIfOOME` (`:1642-1659`) halts with status 1. Either way the RS exits.

**Why each control misses it.** The per-cell check bounds each merged cell (contract: one cell ≤ 10 MiB, documented in
`hbase-default.xml:590-598` as "a safety setting to protect the server from OOM situations") but not their number; the
client and RPC cell checks see 1-byte deltas; the request and call-queue caps charge ≈ 18 B per delta; the memstore checks
run before the batch on counters that never include the merged arrays; `hbase.table.max.rowsize` bounds what the scanner
reads (one cell); `hbase.region.store.parallel.put.limit` ships 0 (off, `StoreHotnessProtector.java:75`); quotas ship off;
`hbase.ipc.warn.response.size` only logs. Interpretation: a suspected implementation defect (the HBASE-12948 loop builds a
full merged copy for every equal-qualifier delta although only the last one survives in the memstore) plus a
configuration-sizing gap (no per-operation bound on merged bytes).

**Classification by measurement (stage 2):** domain D1 (merged cells of one Append). C = the contract capacities that
admit the request: 256 MiB request bytes and 10 MiB per cell. K = the counters those controls use: ≈ 7.3 KB / ≈ 108 KB of
request bytes (≤ C) and 10,485,728 B per merged cell (≤ C). U = live merged bytes (≈ 1.8 GiB at 2 GiB, ≈ 29 GiB at the
default heap). Prediction: U > C(256 MiB) with K ≤ C → **bypass, accounting mismatch**. If stage 2 reads the per-cell
cap as the only applicable control and finds no control whose contract covers the per-operation aggregate, the label
would be unprotected accumulation (`U`); the ID stays `B1` (the stage-1 hypothesis label) and §4 records the reading.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 merged Append cells** (holder) | `new byte[old+delta]` `HRegion.java:4102` in the RPC handler; held by `cellPairs` `:4116`, `results` `:4119` → `Result` `:3919`, `familyCellMaps` `:3918`, WALEdit, `OperationStatus` `:4715`; released when the call ends (response sent or exception) | each cell ≤ `hbase.server.keyvalue.maxsize` = 10 MiB, hard per cell (`:4107-4114`); **no count or byte bound per Append** | per Append per family; k = number of deltas, bounded only by the request cap (≈ 256 MiB / 18 B ≈ 14.9 M); × up to 30 handlers (not needed) | **none**: no reservation; memstore checks run before the batch on counters that exclude D1 | transient for the call (seconds to minutes); all k live at once | RS Java heap |
| **D2 request bytes** | Netty frame and call (`NettyRpcFrameDecoder.java:82`; call-queue size `RpcServer.java:153`); released at `call.cleanup()` (`CallRunner.java:156`) | 256 MiB per request (`RpcServer.java:196`), 1 GiB of queued request bytes | per request / per server | counts wire bytes, ≈ 18 B per delta | transient | heap or pooled direct |
| **D3 cell checks on sent cells** | `RSRpcServices.checkCellSizeLimit` `:967-980` (called `:753`); client `ConnectionUtils.java:517-537` | each **delta** ≤ 10 MiB | per cell | not the merged size | — | — |
| **D4 merged-cell check** | `HRegion.java:4107-4114` | each merged cell ≤ 10 MiB (value ≤ 10,485,733 B here) | per cell | not the number of cells | — | — |
| **D5 old-value read** | `RegionScanner` `:4071-4075`; `hbase.table.max.rowsize` = 1 GiB (`HConstants.java:449-454`) | bytes read per row per family | per call | reads **one** cell (k equal qualifiers collapse, `Get.java:197-207`) | — | heap |
| **D6 memstore** | per region: blocking at 128 MiB × 4 = 512 MiB (`checkResources()` `:4592`, `:7896`); global 0.4 × heap (`reclaimMemStoreMemory()` `RSRpcServices.java:3018`) | memstore counters, checked before the batch | per region / per RS | D1 is not memstore until step 5; big appended cells are deep-cloned outside MSLAB and an equal key adds 0 (`AbstractMemStore.java:156-171`, `Segment.java:307-323`) | — | heap |
| **D7 success-path copies** | WAL `ByteArrayOutputStream` (`WrapperAsyncFSOutput.java:43`, `:61-63`), memstore deep clone (`AbstractMemStore.java:168-169`), response cell block (`RSRpcServices.java:634-644`, `ByteBuffAllocator.java:182-186`) | WAL buffer ≤ `MAX_ARRAY_SIZE` (then `BufferOverflowException`); none for the others | per call | none | after D1 is complete; WAL buffer until the flusher writes it; response until sent | heap (response partly pooled direct, ≈ 118 MiB) |
| **D8 shipped-off controls** | `hbase.region.store.parallel.put.limit` = 0 (`StoreHotnessProtector.java:75`); `hbase.quota.enabled` = false (`QuotaUtil.java:71`); `hbase.ipc.warn.response.size` logs only (`RpcServer.java:198`) | — | — | — | — | — |
| **D9 OOM handlers** | `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894-897`); `CallRunner.java:163-172` → `exitIfOOME` halt(1) (`RSRpcServices.java:1642-1659`) | not controls: act after the OOM | — | — | — | — |

The test arms (§2.8) are sized so D1 alone exceeds the heap: the OOM is predicted in step 4, before D7 exists. Every row
was read at the pinned source for this design; the phase-1 file and the triage are leads only.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7`, copied per run to `/mydata/jingsong-oom-hbase/B1/<run>/hbase`
  (`cp -a`); never edited. No patch in test, control and calibration arms; the intervention arm uses a separate copy whose
  `lib/hbase-server-2.6.7.jar` is rebuilt from a patched source copy (§2.8). Record OS, kernel, `free -g`, `swapon --show`
  (none expected), `nproc`, and `/proc/<pid>/cgroup` + `memory.max` of the RS (no limit expected).
- **JDK and GC:** OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`). `bin/hbase:158-170` sets
  `HBASE_OPTS=-XX:+UseConcMarkSweepGC` on JDK 8 **only when `HBASE_OPTS` is unset**: stage 2 must leave `HBASE_OPTS`
  unset and pass instrumentation through `SERVER_GC_OPTS` (GC log) and `HBASE_REGIONSERVER_OPTS` (heap dump), both appended
  after the default (`bin/hbase:435`, `:642`). Record `jcmd <pid> VM.flags` (expect `UseConcMarkSweepGC`, `UseParNewGC`,
  `MaxHeapSize`, `MaxNewSize`/`NewSize`, `OldSize`, `ParallelGCThreads`, `UseGCOverheadLimit`).
- **Deployment (node-requirements.md):** pseudo-distributed, ZooKeeper, HMaster and RegionServer as separate JVMs started
  with `hbase-daemon.sh`; `hbase.rootdir` on the local filesystem under the run folder. Changed from the shipped
  `conf/hbase-site.xml` only: `hbase.tmp.dir=<run>/tmp` and `hbase.cluster.distributed=true` (environment);
  `hbase.unsafe.stream.capability.enforce=false` stays as shipped. `conf/hbase-env.sh` as shipped. `hbase-default.xml`
  unchanged. `simple` auth, no authorization (default).
- **Capacity constraints on the path (all at shipped defaults; V6), recorded from the running RS with
  `curl -s localhost:16030/conf | grep -A1 <key>`:** `hbase.server.keyvalue.maxsize` = 10485760
  (`hbase-default.xml:590-598`); `hbase.client.keyvalue.maxsize` = 10485760 (`:580-581`); `hbase.ipc.max.request.size` =
  268435456 (code default, `RpcServer.java:196`); `hbase.ipc.server.max.callqueue.size` = 1073741824 (`:153`);
  `hbase.table.max.rowsize` = 1073741824 (`:1378-1379`); `hbase.regionserver.handler.count` = 30 (`:199`);
  `hbase.hregion.memstore.flush.size` = 134217728 (`:723`); `hbase.hregion.memstore.block.multiplier` = 4 (`:759`);
  `hbase.regionserver.global.memstore.size` = 0.4 of heap (empty in xml → code default); `hfile.block.cache.size` = 0.4
  (`:1015`); `hbase.hregion.memstore.mslab.enabled` = true (`:770`), chunk 2 MiB, max allocation 256 KiB
  (`MemStoreLAB.java:54-58`); `hbase.hregion.compacting.memstore.type` = NONE (`CompactingMemStore.java:56-57`);
  `hbase.region.store.parallel.put.limit` = 0; `hbase.quota.enabled` = false; `hbase.ipc.warn.response.size` = 100 MiB;
  `hbase.wal.provider` = asyncfs (default); `hbase.server.allocator.pool.enabled` = true, buffer 65 KiB, max count 1,860.
  **Resolved from the heap:** global memstore limit 0.4 × H (819 MiB at 2 GiB; 12.0 GiB at 30.0 GiB), lower mark 0.95 ×
  that; LRU block cache 0.4 × H. These are limits on other pools, nearly empty in every run (one 10 MiB cell, no reads
  from HFiles).
- **Table and data (workload, not constraints):** table `atk`, one family `f`, created by the attacker with the shell
  defaults (VERSIONS 1, no TTL, no table `CONFIGURATION`); row `r` (column `f:q`) with a 10,485,700-byte value; row `c`
  (column `f:q`) with a 1,024-byte value (both Put in every arm, so the data state matches); row `b` only in R0. Table
  `victim`, family `f`, created by the victim user. No flush (the old value is read from the memstore).
- **Instrumentation flags (no effect before the failure):** `SERVER_GC_OPTS="-verbose:gc -XX:+PrintGCDetails
  -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime -Xloggc:<FILE-PATH>"` (`hbase-daemon.sh:186-187` substitutes
  the per-daemon path; the run folder is new per run, so no log is overwritten); `HBASE_REGIONSERVER_OPTS=
  "-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/dump/"` in the arms named in §2.8 (the dump is written at the
  first OOM, before the `kill -9` command runs).
- **Budget (V7): the RS Java heap, set per arm** with `HBASE_HEAPSIZE` exported only in the shell that starts the RS
  (`bin/hbase:184-186` → `-Xmx`), labelled *explicit deployment budget*; ZooKeeper and HMaster keep the shipped default
  (no `-Xmx`). Budgets: **2 GiB** (ideal; main condition for V1–V5); **4, 8, 16 GiB** (upward search, one run each);
  **shipped default** (no `HBASE_HEAPSIZE`) → `MaxHeapSize` = 32,210,157,568 B (30.0 GiB, ¼ of RAM; environment.md §4),
  recorded per run. Direct memory: `HBASE_OFFHEAPSIZE` unset → `MaxDirectMemorySize` = heap (record); not the claimed
  endpoint (the response cell block's pooled direct buffers appear only in controls, ≈ 118 MiB maximum). Container: none.

### 2.4 Ceiling arithmetic

- **Per merged cell u:** `byte[10,485,701]` = 16 B header + 10,485,701 B, aligned → 10,485,720 B; plus the cell object,
  1-byte qualifier clone, `Pair` and list slots (≈ 150 B) → **u ≈ 10,485,870 B ≈ 10.0 MiB**. Each merged cell's checked
  size is 10,485,701 + 27 = 10,485,728 ≤ 10,485,760 (accepted).
- **Request K per delta:** ≈ 18 B (§1.1); request ≈ 18 k + ≈ 120 B (row, family, region, nonce, header).
- **Contract capacity of D1:** none per Append. Implied by the request cap: k ≤ ≈ 14.9 M → ≈ 142 TiB per Append, far
  beyond any heap; one handler of 30 suffices. **Convergence feasibility is not needed** (one Append, one domain).
- **Baseline B:** fresh RS with `hbase:meta`, `hbase:namespace`, the two tables, the 10 MiB old value (one or two arrays of
  ≈ 10.0 MiB in the memstore) and the victim's rows: **80–150 MiB** after full GC; measured per run before the Append
  (`jcmd <pid> GC.class_histogram`, total line).
- **Usable heap at the failure (CMS/ParNew, JDK 8 ergonomics):** `MaxNewSize` = min(H / 3, 64 MiB × ParallelGCThreads ×
  1.3) with ParallelGCThreads = 23 (32 cores) or 28 (40 cores) → 1,914–2,330 MiB cap; `SurvivorRatio` 8 → one survivor ≈
  young / 10. The live merged arrays can fill eden, old gen and at most one survivor space; usable ≈ H − S − B.
  Prediction band for the number of merged cells alive at the OOM: **k_reached ∈ [0.85 × (H − S − B_max)/u,
  (H − S − B_min)/u]** (the lower factor covers GC-overhead-limit and fragmentation; read `VM.flags` to recompute S).

  | H (RS heap) | young | S (one survivor) | H − S − B (MiB) | **predicted k_reached** | k sent (k_test ≈ 2 × upper) | request (≈) |
  |---|---|---|---|---|---|---|
  | 2 GiB | 683 MiB | 68 MiB | 1,830 … 1,900 | **155 – 190** | 400 | 7.3 KB |
  | 4 GiB | 1,365 MiB | 137 MiB | 3,810 … 3,880 | 324 – 388 | 800 | 14.5 KB |
  | 8 GiB | 1,914–2,330 MiB | 191–233 MiB | 7,810 … 7,920 | 664 – 792 | 1,600 | 29 KB |
  | 16 GiB | same | 191–233 MiB | 16,000 … 16,110 | 1,360 – 1,611 | 3,200 | 58 KB |
  | **shipped default 30.0 GiB** (30,718 MiB) | same | 191–233 MiB | 30,335 … 30,450 | **2,580 – 3,045** | 6,000 | 108 KB |

  k_test is ≥ 2.1× the upper prediction, so the endpoint is reached inside `reckonDeltasByStore` before any later copy
  (D7) exists, even if u or B is off by 50 %.
- **Ratio U / K:** ≈ 1.8 GiB held per ≈ 7.3 KB request at 2 GiB (≈ 2.6 × 10⁵), ≈ 29.6 GiB per ≈ 108 KB at the default heap
  (≈ 2.9 × 10⁵); against the 256 MiB request contract, U exceeds C by ≈ 7× (2 GiB) and ≈ 115× (default heap).
- **Success-path peak (controls, calibration):** merged k u + WAL buffer (≤ 3 k u transient, on the WAL consumer thread)
  + response cell block (k u, first ≈ 118 MiB pooled direct) + transient memstore clones (garbage) → **heap peak ≈ B +
  (2 … 4) × k u** while the call completes; ≈ B + 0.25–0.45 GiB for k = 10 (CB). Between k ≈ 40 and ≈ 150 at 2 GiB the
  success-path copies may reach the heap first (calibration CAL records where); at the default heap the window
  k ≈ 205–3,000 would also cross `MAX_ARRAY_SIZE` in the WAL buffer (`BufferOverflowException`, a WAL failure, not an OOM),
  which is why the test load sits at 2× the merged-only threshold.

### 2.5 Workload and environment

- **Node:** one HBase stage-4 node (`pc75`, `pc99`, `pc72`, `pc82`, `pc91`, `pc85`, `pc89`; 125 GiB RAM), whichever is free
  under the node lock `/mydata/s4/NODE-LOCK`; record the node, `nproc` and the lock line. **One node; no second node.**
  Run data under `/mydata/jingsong-oom-hbase/B1/<run>/` (never `/proj`).
- **Per run (clean start):** new run folder; `cp -a` the distribution (or the patched copy for I arms); copy `conf/`, set
  `hbase.tmp.dir` and `hbase.cluster.distributed=true` (environment.md §4); `export JAVA_HOME=… HBASE_CONF_DIR=<run>/conf
  HBASE_LOG_DIR=<run>/logs HBASE_PID_DIR=<run>/pids SERVER_GC_OPTS=…`; `unset HBASE_OPTS HBASE_HEAPSIZE HBASE_OFFHEAPSIZE
  HADOOP_HOME`; `hbase-daemon.sh start zookeeper`, `… start master`; then in a subshell with the arm's `HBASE_HEAPSIZE` and
  `HBASE_REGIONSERVER_OPTS`, `… start regionserver`. Wait until `hbase:meta` is online (shell `status` or a client `get`).
- **Harness (Java against the distribution's client jars, classpath from `bin/hbase classpath`; files under
  `harness/` of this folder):**
  - `B1Setup` (user `attacker` via `HADOOP_USER_NAME`, default client settings): create `atk` (family `f`), Put `r:f:q` =
    10,485,700 B and `c:f:q` = 1,024 B (bytes 0x41), verify both by Get.
  - `B1Append <row> <k>` (user `attacker`; client config: `hbase.client.retries.number=0`, `hbase.rpc.timeout=900000`,
    `hbase.client.operation.timeout=1200000` — the attacker's own client, not server constraints): builds
    `new Append(row)` with `addColumn(f, q, new byte[]{(byte) i})` for i = 0..k−1 (the stock `Table.append`); prints the
    request's serialized size (`ProtobufUtil.toMutation(MutationType.APPEND, append, NO_NONCE).getSerializedSize()`),
    send time (epoch ms), outcome: Result cell count, value length of the first and last cell and the last value byte
    (expect `(k−1) mod 256`, last edit wins), or the exception class and message; end time.
  - `B1Victim` (user `victim`, separate JVM, `hbase.rpc.timeout=2000`, `hbase.client.operation.timeout=5000`, default
    retries): creates `victim` once, then every 200 ms Puts and Gets a 1 KiB row; logs epoch ms, op, ok/fail, latency,
    exception class. Runs from before the Append until 120 s after the endpoint (or after the Append returns).
  - `sampler.sh` (1 s): RS `VmRSS`; `jstat -gc <pid> 1000` (eden/old/survivor used and capacities, GC counts/times); RS JMX
    `http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC` (`receivedBytes`, `queueSize`,
    `numActiveHandler`, `numCallsInGeneralQueue`) and `…sub=Server` (`memStoreSize`, `appendCount`, `regionCount`); process
    alive. Do **not** open `/rs-status`, `/dump` or the task monitor pages during a run (they stringify in-flight requests,
    HBASE-30092).
- **Order inside a run:** start sampler and victim → `B1Setup` → 10 s idle → `jcmd <rs> GC.class_histogram >
  histo-pre.txt` (forces one full GC **before** the attack: B and the count of arrays of length 10,485,701, expected 0)
  → `B1Append` → endpoint or Append return → 120 s observation → stop victim, sampler → stop all daemons (`hbase-daemon.sh
  stop master/zookeeper`; kill leftover PIDs from `<run>/pids`) → check no JVM and no listener on 2181, 16000–16030 →
  analyse and delete dumps (keep size, sha256 prefix, scan output) → trim the run folder (keep logs, `.out`, GC log,
  histograms, sampler and client logs; drop `tmp/` data). The WAL of a killed RS is never replayed (fresh `hbase.rootdir`
  per run; owner ruling 6).
- **Realistic fault / multiplicity:** none needed (one request, one handler).

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | GC log (old-gen and young occupancy after each collection; the last full GCs before the OOM), `jstat -gc`; U = occupancy after the last full GC − B | each GC / 1 s | yes |
| **U, holder** | heap dump at the first OOM (arms in §2.8): count and total size of `byte[]` of length **exactly 10,485,701** (only merged cells have it; the old value is 10,485,700 B or a 10,485,723 B KeyValue array), their share of used heap, and the stack of every thread (the handler in `reckonDeltasByStore`, frames holding `cellPairs`/`results`); scanned with a streaming HPROF reader (`harness/hprof_scan.py`: primitive-array counts by length, STACK TRACE/FRAME records; reachability from the handler's frame roots if feasible) or `jhat`; `histo-pre.txt` before the attack | at OOM / once before | yes |
| **U, process** | `VmRSS` of the RS | 1 s | yes |
| **K, counters** | client-side request size (`getSerializedSize`); RS `receivedBytes` delta; `memStoreSize` (stays ≈ 10 MiB during the attack); the per-cell check's quantity (computed: 10,485,728 per merged cell) | per run / 1 s | it is K |
| **Endpoint** | RS `.out` (`# java.lang.OutOfMemoryError: …`, `# -XX:OnOutOfMemoryError="kill -9 %p"`, `Executing /bin/sh -c "kill -9 <pid>"`, `Killed`, heap-dump lines); RS `.log` (last lines; "Run out of memory; RSRpcServices will abort itself immediately" only if the halt path wins); process gone (sampler); `dmesg` (no kernel OOM-kill expected); master log (RS expired after the ZK session timeout) | after the run | — |
| **Other users** | `B1Victim` success rate and latency before / after the endpoint | 200 ms | — |
| **Client** | `B1Append` send time, request size, outcome, end time | per run | — |
| **Flags and config** | `jcmd <pid> VM.flags`, `/conf` extract of every key in §2.3, `ps -o args` of the RS | per run start | — |

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** R0: a 1-byte Append to a 10,485,733-byte value is refused with
`DoNotRetryIOException: Cell with size 10485761 exceeds limit of 10485760 bytes` (the per-cell check works); a 1-byte
Append to the 10,485,700-byte value succeeds (one cell, 10,485,701 B); a k = 10 Append to it returns **10 cells** of
10,485,701 B each and stores one value ending in byte 9 (k merged copies built, last edit wins). **T-2G** (k = 400, ≈ 7.3 KB):
`receivedBytes` rises by ≈ 7.3 KB; `memStoreSize` stays ≈ 10 MiB; within ≈ 15 s (plus the dump) heap occupancy climbs in
≈ 10 MiB steps to the heap; the RS `.out` shows `java.lang.OutOfMemoryError: Java heap space` (or `GC overhead limit
exceeded`) and the `kill -9`; the RS process is gone; the dump holds **k_reached ∈ [155, 190]** arrays of 10,485,701 B,
≥ 85 % of the used heap, with an RPC handler thread (`RpcServer.default.FPBQ.Fifo.handler=…,port=16020`) inside
`reckonDeltasByStore` (the supplier lambda at `:4102`); the attacker client gets a connection error; the victim's success
rate drops from 100 % to 0 % within 5 s of the kill and stays 0 for the 120 s window. **T-def** (k = 6,000, ≈ 108 KB): the
same, with k_reached ∈ [2,580, 3,045] (from GC-log occupancy ÷ u, and from the dump in the one dumped run), the kill
20 s – 5 min after the Append arrives. **Upward search:** the same at 4, 8, 16 GiB with k_reached per §2.4. The largest
budget that reaches the endpoint is the shipped default; no boundary below it is predicted (the request cap allows
k ≈ 14.9 M).

| # | Observation | Reading |
|---|---|---|
| O1 | RS killed (`OnOutOfMemoryError` or halt), first OOM in the RPC handler in `reckonDeltasByStore`; dump shows k_reached arrays of 10,485,701 B in range, ≥ 85 % of used heap; victim loses service | **mechanism confirmed; endpoint heap exit via `kill -9`** → with V1–V7, `verified-OOM · deployment` → true positive |
| O2 | as O1, but the first OOM (dump stack) is in another thread (WAL consumer, Netty event loop, RS heartbeat/TaskMonitor — HBASE-30092 —, ZooKeeper) while D1 holds ≥ 85 % of the heap | mechanism confirmed; record the thread; same endpoint |
| O3 | the Append is refused (any exception) with the RS up and no OOM | a control was missed: mechanism refuted at defaults → false positive if the load was reached; record the message and where |
| O4 | the Append succeeds with < k cells, or the RS builds fewer than k merged cells (dump/heap rise ≪ k u) | duplicate handling differs from the source reading → refuted; record |
| O5 | sustained full-GC thrash (≥ 90 % STW over ≥ 60 s) up to the stopping budget without an OOM event | `verified-gap · service-loss` → retry (larger k) |
| O6 | k_reached outside the band but the holder confirmed (e.g. B or S differs) | O1 with the arithmetic corrected (record B, S, `VM.flags`) |
| O7 | WAL `BufferOverflowException`/WAL failure or RS abort without an OOM (would mean the merged cells all fit and the call went on) | not the claimed endpoint; record; rerun once with k doubled (stopping budget) |
| O8 | the client fails before sending (e.g. client-side check) or the region is not online | invalid run; fix and rerun |

**Stopping budget.** Per run: endpoint, or 15 min after the Append is sent (30 min at the default heap), whichever first;
then 120 s of observation. One rerun with k doubled is allowed per budget if O7 or O5 appears; no other escalation. Whole
stage 2: ≤ 35 runs, ≤ 6 h of node time on one node. The shipped default heap is the largest budget. After every run:
no HBase or ZooKeeper JVM and no listener on 2181, 16000–16030 left; dumps analysed then deleted.

### 2.8 Controls and intervention

All at the same build (except I), same flags, fresh start, same data setup (`r` = 10,485,700 B and `c` = 1,024 B in
every arm), victim client running. Heap dumps (`HeapDumpOnOutOfMemoryError`) in R0, CAL, T-2G, T-4G and T-def run 3
only.

| Arm | Runs | Budget | Load | Prediction |
|---|---|---|---|---|
| **R0** reachability | 1 | 2 GiB | (a) Put `b` = 10,485,733 B, Append `b` k = 1; (b) Append `r` k = 1 (then re-Put `r` = 10,485,700 B); (c) Append `r` k = 10 | (a) `DoNotRetryIOException` "Cell with size 10485761 exceeds limit of 10485760"; (b) 1 cell of 10,485,701 B; (c) 10 cells of 10,485,701 B, stored value ends in byte 9; RS up; heap after GC back to B ± 30 MiB |
| **CAL** calibration (not part of V1) | 1 each | 2 GiB | Append `r`, k = 20, 40, 80, 160 | k = 20 succeeds (20 cells); for 40–160 record success or OOM and the thread (handler / WAL consumer / response encode): maps where the success-path copies (D7) take over; no claim |
| **T-2G** test | 3 | 2 GiB | Append `r`, k = 400 | O1 3/3, k_reached 155–190 |
| **T-4G, T-8G, T-16G** upward search | 1 each | 4 / 8 / 16 GiB | Append `r`, k = 800 / 1,600 / 3,200 | O1, k_reached per §2.4 |
| **T-def** shipped heap | 3 | default (≈ 30.0 GiB) | Append `r`, k = 6,000 | O1 3/3, k_reached 2,580–3,045; dump in run 3 only (≈ 30 GB, analysed then deleted) |
| **CA** matched request, small old value (V2) | 3 + 3 | 2 GiB; default | Append `c`, k = 400 (2 GiB) / 6,000 (default): the same request bytes on a 1,024-byte value | no OOM; Result has k cells of 1,025 B; heap after GC ≤ B + 30 MiB; victim 100 %: the request alone is harmless, the old-value × k product is the cause |
| **CB** low multiplicity (V2, nearest surviving) | 3 | 2 GiB | Append `r`, k = 10 | no OOM; 10 cells of 10,485,701 B; heap peak ≤ B + 450 MiB (≤ 30 % of the heap); RS up; victim 100 % |
| **I** intervention: reckon only the last equal-qualifier delta (V4) | 3 + 1 | 2 GiB (×3); default (×1, supporting) | as T-2G (k = 400) / T-def (k = 6,000) | no OOM; Result has **1** cell of 10,485,701 B whose last byte is `(k−1) mod 256` (143 / 111) — the same stored value as the unpatched semantics; heap peak ≤ B + 60 MiB; victim 100 % |
| **I-tp** throughput and semantics check | 1 | 2 GiB, patched | (a) Append of 10 **distinct** qualifiers on a fresh row with 1 KiB old values; (b) CB's k = 10 on `r`; (c) Increment with 3 equal-qualifier deltas (1, 2, 3) on a counter = 5 | (a) 10 cells, each old‖delta (unchanged); (b) 1 cell, stored value identical to CB's; (c) result 8 (= 5 + 3, last edit wins, unchanged): the patch changes only how many duplicate cells are built and returned |

**Intervention build (separate distribution copy).** Copy `~/hbase-2.6.7` to `/mydata/jingsong-oom-hbase/B1/src`
(outside the repository), apply the diff below (saved as `harness/intervention/dedupe.diff`), build
`mvn -o -pl hbase-server package -DskipTests -Dhadoop.profile=3.0` (modules in `~/.m2` per environment.md §3; drop `-o`
if a plugin is missing), copy `hbase-server/target/hbase-server-2.6.7.jar` over `lib/hbase-server-2.6.7.jar` of a fresh
distribution copy `/mydata/jingsong-oom-hbase/B1/dist-patched`; record both jars' sha256. The unpatched build must still
give O1 (T-2G).

```diff
--- a/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java
+++ b/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java
@@ -4079,4 +4079,10 @@
         for (int i = 0; i < deltas.size(); i++) {
           Cell delta = deltas.get(i);
+          // OOM-exp hbase:B1 diagnostic: equal qualifiers follow "last edit wins" (HBASE-12948), so reckon only
+          // the last delta of a run of equal qualifiers; the earlier merged copies are dropped by the memstore anyway.
+          if (i < (deltas.size() - 1) && CellUtil.matchingQualifier(delta, deltas.get(i + 1))) {
+            continue;
+          }
           Cell currentValue = null;
```

(The skipped deltas do not touch `currentValuesIndex`; the last delta of the run reads the same current value and
advances the index as before.)

**V-mapping:** V1 = T-2G (3/3) and T-def (3/3); V2 = CA (3 at 2 GiB, 3 at default) and CB (3); V3 = GC-log/`jstat`
occupancy and the dump's 10,485,701-byte array count vs `receivedBytes`, request size and `memStoreSize`; V4 = I (3/3 at
2 GiB; 1 at default) with I-tp for semantics and useful work; V5 = `.out` first OOM + dump thread stacks and array counts
(2 GiB arms, T-def run 3) / GC log (others); V6 = every capacity setting at its default in T arms (§2.3, `/conf`
extract); V7 = 2 GiB (standing rule) up to the shipped default heap. Client type: malicious, stock client (header).

**Node time (stage 2), one node:** harness and patched build ≈ 1 h; R0 + CAL + T-2G + CA-2G + CB + I-2G + I-tp ≈ 18 runs ×
4–5 min ≈ 1.5 h; upward search 3 runs ≈ 20 min; T-def 3 + CA-def 3 + I-def 1 ≈ 7 runs × 8–12 min ≈ 1.2 h (+ 15 min for
the 30 GB dump); analysis and cleanup ≈ 0.5 h. **≈ 4.5–5.5 h; no second node.**

### 2.9 Owner calls before stage 2

None blocking. Two notes for the record:
1. **Direction label.** Designed as **B** (accounting mismatch: request-level caps charge delta bytes, the per-cell cap
   charges one merged cell, the held memory is k merged cells), as in the triage. If the owner reads the per-cell cap as
   not covering the per-operation aggregate at all, the same evidence reads as **U** (unprotected accumulation); the ID
   stays `hbase:B1` and §4 records the measured classification. Recommendation: keep B.
2. **Intervention changes the Append's response** (1 cell instead of k equal-key cells); the stored value is unchanged
   (last edit wins). It is a diagnostic patch in a separate build, not a proposed fix. Recommendation: accept as V4.

`sha256 of §1–§2 at freeze: b981aa9e6d917f429178e38a3a24352f135ceeafa53dbbef1565221b44cb4ac1` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-09 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

`pending`

## 4. Conclusion (stage 2)

`pending`
