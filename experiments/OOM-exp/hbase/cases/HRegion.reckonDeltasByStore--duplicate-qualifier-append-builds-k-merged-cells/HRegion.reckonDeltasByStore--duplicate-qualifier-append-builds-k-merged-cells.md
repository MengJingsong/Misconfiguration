# B1 — HRegion.reckonDeltasByStore: one Append that names one qualifier k times builds k fresh `byte[old+delta]` copies of a ~10 MiB cell, all live at once (10 MiB check per merged cell, front-door limits count ~18 B per delta)  <!-- file: hbase/cases/HRegion.reckonDeltasByStore--duplicate-qualifier-append-builds-k-merged-cells/HRegion.reckonDeltasByStore--duplicate-qualifier-append-builds-k-merged-cells.md -->

| Field | Value |
|---|---|
| Case ID | `B1` = `hbase:B1` (B = bypass case; README "ID prefixes"; number = wave-1 rank 1) |
| From | `hbase:OC-288` of the phase 1 OOM candidate list (triage 2026-12-08 rank 1, class B; wave-1 rank 1, approved 2026-12-09). `hbase:OC-287` (distinct-column form, same case file) is related, not covered (§1.2) |
| Phase-1 case file | [`hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous.md) (Jingsong, queue order 76; no stage-4 result) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7`, commit `a1fad67`, `~/hbase-2.6.7`); built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514` |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | fresh OOM agent (stage 2), 2026-12-09, `pc75` (2026-12-08 21:58–23:46 MST = 2026-12-09 04:58–06:46 UTC): 28 runs + 1 invalid (≈ 1.8 h of node time); harness fixes H1–H2 in [`amendments.md`](amendments.md) |
| Verdict | **true positive** — `verified-OOM · deployment` (RegionServer killed by the stock `OnOutOfMemoryError="kill -9 %p"` after a Java-heap OOM in the RPC handler inside `reckonDeltasByStore`; 2 GiB 3/3, shipped 30.0 GiB default heap 3/3) |
| Client type | malicious — one stock-client Append that repeats one qualifier hundreds to thousands of times against a ~10 MiB cell: a pointless request built to amplify (a careless client that repeats a column a few times, the HBASE-12948 usage, builds only a few copies and stays far below any heap). Checked against the runs 2026-12-09: unchanged (the trigger ran as designed; the calibration showed k = 80, ≈ 1.5 KB, already kills a 2 GiB RS through the WAL copy, still far beyond a careless repeat) |

## Summary

- **Conclusion (stage 2):** **true positive** (`verified-OOM · deployment`). On the shipped defaults (stock client,
  `simple` auth, every capacity setting at its default), after one accepted Put of a 10,485,700-byte cell, **one Append
  of k one-byte deltas on that same column** made the RegionServer's RPC handler build one fresh 10,485,701-byte merged
  copy per delta and hold them all: at a **2 GiB** RS heap, k = 400 (a 7,237-byte request) ended in
  `java.lang.OutOfMemoryError: Java heap space` inside `reckonDeltasByStore` **6.0 s** after the send, with **192** merged
  arrays live (97.6–97.9 % of the heap), and the stock `kill -9` killed the RS (**3/3**); at the **shipped 30.0 GiB
  default heap**, k = 6,000 (108,038 B) did the same with **3,043** merged arrays (99.9 %) after 66–74 s (**3/3**; 202 s
  in the run that wrote a 32 GB dump); 4, 8 and 16 GiB failed too (k = 390, ≈ 791, ≈ 1,610). Other users lost the
  cluster: the one RS carries `hbase:meta`, and no victim operation completed after the kill. The same request bytes on a
  1 KiB cell (CA, 6/6), a 10-delta Append on the big cell (CB, 3/3) and a diagnostic build that merges only the last of
  equal-qualifier deltas (I, 4/4) never failed; the stored value was the same. Calibration: from k ≈ 80 (1,477 B) a
  2 GiB RS also dies on the success path, in the WAL encoder that copies all k cells.
- **Root cause (measured):** bypass by accounting mismatch. Every control on the path charges something other than the
  merged bytes: the per-cell check (`hbase.server.keyvalue.maxsize`) sees one 10,485,728-byte merged cell at a time, the
  request and call-queue caps see ≈ 18 B per delta, and the memstore counter stays at ≈ 10.5 MB; nothing bounds how many
  merged copies one Append builds, although "last edit wins" (HBASE-12948) keeps only the last. Held ÷ counted ≈ 2.8–3.0
  × 10⁵.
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

Stage 2 ran on **`pc75`** on 2026-12-08 21:58–23:46 MST (= 2026-12-09 04:58–06:46 UTC; pc75's clock is MST, daemon
logs are UTC) by a fresh OOM-agent session. Freeze check at 21:58: sha256 of §1–§2 = `b981aa9e…4cb4ac1`, the stated
hash. Node lock `/mydata/s4/NODE-LOCK` taken at 21:59 (owner `jingsong-hbase-oom B1 HRegion.reckonDeltasByStore--… Tue Dec
 8 09:59:21 PM MST 2026`; the node was idle: no java process, no listener on 2181/16000–16030) and released at 23:46.
**28 runs** of the design (R0, CAL × 4, T-2G × 3, CA-2G × 3, CB × 3, I-2G × 3, I-tp, T-4G, T-8G, T-16G, T-def × 3,
CA-def × 3, I-def) plus one invalid start (`T-2G-2-invalid`, H2) and one harness smoke run (load `get r` only, not a
reading): ≈ 1.8 h of node time, within the ≤ 35-run / ≤ 6-h budget. No escalation: every test arm reached its endpoint
on its first run.

**Harness** ([`harness/`](harness/); node copy `/mydata/jingsong-oom-hbase/B1/harness/`): `B1Client.java` (one class
with the modes `setup`, `append`, `put`, `get`, `itp`, `victim`: §2.5's `B1Setup`/`B1Append`/`B1Victim`, same users and
client settings; N1), `run.sh` (one run: fresh `cp -a` of the distribution, fresh `hbase.tmp.dir`, ZooKeeper + HMaster
+ RS with `hbase-daemon.sh`, the RS in a systemd user scope with `MemorySwapMax=0`; `VM.flags`, `/conf` extract,
cgroup; 1-s `sampler.py` (RSS, `/jmx` IPC and Server beans; never `/rs-status` or `/dump`), `jstat -gc`; victim; setup;
`GC.class_histogram` before the load (B) and, if the RS lives, after 120 s; endpoint extraction; dump scan with
`hprof_scan.py`, then dump deletion; trim), `batch.sh` + `spec-a.txt`/`spec-b.txt` (sequential driver), `summarize.py`
(one JSON line per run, [`logs/summary-all.jsonl`](logs/summary-all.jsonl)), `conf_extract.py`, and
[`harness/intervention/`](harness/intervention/) (`dedupe.diff`, the exact diff of §2.8, and `jars.sha256`). Per-run
excerpts in [`logs/<run>/`](logs/) (run log, client log, endpoint, `conf-extract.txt`, `vmflags.txt`, histogram heads,
RS GC-log tail, dump scan); running notes in [`logs/stage2-notes.md`](logs/stage2-notes.md).

**Environment (recorded per run).** `pc75` (`hostname -f` `pc75.cloudlab.umass.edu`; the JVMs call it
`node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), Ubuntu 22.04.2, kernel `5.15.0-203-generic`, 40 cores,
125 GiB RAM, an 8 GiB swap partition with 0 B used (the RS ran in a transient scope with `memory.max = max`,
`memory.swap.max = 0`: N2). OpenJDK `1.8.0_514`; `HBASE_OPTS` unset, so `bin/hbase` set `-XX:+UseConcMarkSweepGC`
(`+UseParNewGC`), with `-XX:OnOutOfMemoryError=kill -9 %p`; instrumentation through `SERVER_GC_OPTS` (GC log) and
`HBASE_REGIONSERVER_OPTS` (`LogVMOutput`, H1; heap dump in R0, CAL, T-2G, T-4G, T-def-3). Resolved RS heap
(`VM.flags`): MaxHeapSize 2,147,483,648 / 4,294,967,296 / 8,589,934,592 / 17,179,869,184 B with `HBASE_HEAPSIZE` = 2g /
4g / 8g / 16g, and **32,210,157,568 B (30.0 GiB)** with no `HBASE_HEAPSIZE` (T-def, CA-def, I-def; no `-Xmx` on the
command line); MaxNewSize 715,784,192 (2 GiB), 1,431,633,920 (4 GiB), 2,442,723,328 (8 GiB and above; = 64 MiB × 28 GC
threads × 1.3, as §2.4); InitialHeapSize 2,111,832,064; no `MaxDirectMemorySize` (= heap). ZooKeeper and HMaster kept the
default heap. `conf-diff.txt`: only `hbase.cluster.distributed=true` and `hbase.tmp.dir=<run>/tmp`. `conf-extract.txt`
of every run (from the RS's `/conf`): `hbase.server.keyvalue.maxsize` 10485760, `hbase.client.keyvalue.maxsize`
10485760, `hbase.table.max.rowsize` 1073741824, handler count 30, flush size 134217728, block multiplier 4, MSLAB on
(chunk 2097152, max allocation 262144), `hfile.block.cache.size` 0.4, `simple` auth, all from `hbase-default.xml`;
`hbase.ipc.max.request.size`, `hbase.ipc.server.max.callqueue.size`, `hbase.regionserver.global.memstore.size`,
compacting-memstore type, `hbase.region.store.parallel.put.limit`, `hbase.quota.enabled`, `hbase.ipc.warn.response.size`,
`hbase.wal.provider` and the allocator keys absent from every XML (code defaults, §2.3). The intervention arms used
`/mydata/jingsong-oom-hbase/B1/dist-patched`: the same distribution with `lib/hbase-server-2.6.7.jar` rebuilt from a
source copy with `dedupe.diff` (`mvn -B -o -pl hbase-server package -DskipTests -Dhadoop.profile=3.0`, BUILD SUCCESS
56 s; jar sha256 `c28a65af…` → `2fdf60fd…`, `HRegion$MutationBatchOperation.class` 33,374 → 33,424 B). Data per run:
`atk` (family `f`, shell defaults) with `r:f:q` = 10,485,700 B and `c:f:q` = 1,024 B, verified by Get; `victim` table.
**B** (live heap after full GC before the load, `histo-pre`) = **48.6–49.4 MB** in every run.

### 3.1 Runs and readings

**k_reached** = merged `byte[10,485,701]` arrays live at the first OOM: from the dump (count of arrays of that length,
and the size of the handler's `cellPairs`/`results` lists) where one was written, else (old-gen + young occupancy at the
last full GC − B) / u with u = 10,485,720 B (the dump-measured array size; the GC estimate matched the dump within 0.5 in
T-2G-1..3, T-4G and T-def-3). **Gone** = seconds from the Append send to the RS process exit. **Victim** = completed
operations OK/attempted (Put + Get of 1 KiB every 200 ms, user `victim`) before the load / from the send to the exit /
after the exit. **Request** = the client-side serialized `MutationProto` size.

| Run | Arm | Heap | Load (request) | Endpoint | Key readings |
|---|---|---|---|---|---|
| R0 | reachability | 2 GiB | (a) Put `b` = 10,485,733 B, Append `b` k = 1 (54 B); (b) Append `r` k = 1, re-Put `r`; (c) Append `r` k = 10 (217 B) | none (by design) | (a) `DoNotRetryIOException: Cell with size 10485761 exceeds limit of 10485760 bytes` from `reckonDeltasByStore(HRegion.java:4113)` (the per-cell check works); (b) 1 cell of 10,485,701 B, last byte 0; (c) **10 cells** of 10,485,701 B, last byte 9; Get `r`: 1 cell, 10,485,701 B, last byte 9 (last edit wins); RS up; heap after GC 98.5 MB = B + 50 MB with `memStoreSize` 53.2 MB (five 10 MiB versions written in R0 sit in the memstore; note 3); victim 1,470/1,470 |
| CAL-20 | calibration | 2 GiB | k = 20 (397 B) | none | 20 cells of 10,485,701 B, last byte 19, in 6.3 s; max heap after GC 453 MB; heap after GC at the end 66.8 MB |
| CAL-40 | calibration | 2 GiB | k = 40 (757 B) | none | 40 cells, in 19.0 s; max heap after GC 807 MB, `jstat` peak used 1.66 GB; end 66.9 MB |
| CAL-80 | calibration | 2 GiB | k = 80 (1,477 B) | **RS killed** +4.0 s (dump) | first OOM in **`AsyncFSWAL-0`** (the WAL consumer) at `ByteArrayOutputStream.checkSizeAndGrow(93)` ← `WrapperAsyncFSOutput.write(62)` ← `AsyncProtobufLogWriter.append` (§2.1 step 6, D7); dump: all **80** merged arrays (68.9 % of the heap) + one 335,545,632-byte WAL buffer |
| CAL-160 | calibration | 2 GiB | k = 160 (2,917 B) | **RS killed** +6.0 s (dump) | first OOM again in `AsyncFSWAL-0` growing the WAL buffer (167,772,816 B); all **160** merged arrays (88.8 %) |
| T-2G-1 | **T-2G** | 2 GiB | k = 400 (**7,237 B**) | **OOM `Java heap space`, RS killed +6.0 s** | dump: first OOM in **`RpcServer.default.FPBQ.Fifo.handler=29,queue=2,port=16020`** constructing the `OutOfMemoryError` at `HRegion$MutationBatchOperation.lambda$reckonDeltasByStore$3(HRegion.java:4102)` ← `reckonDelta(4141)` ← `reckonDeltasByStore(4100)` ← `reckonDeltas(4017)` ← `prepareMiniBatchOperations(3918)` ← `doMiniBatchMutate(4662)` ← `HRegion.append(7894)` ← `RSRpcServices.mutate(3045)` ← `RpcHandler.run`; its frame roots: the 400 deltas, **`cellPairs` and `results` of size 192**, each reaching 192 distinct merged arrays; **k_reached = 192**, 2,013,258,240 B = **97.6 %** of the heap; client `ConnectionClosedException`; victim 126/126, 22/23, then **0 completed in the 120-s window** (the in-flight Put failed after 132 s with `SocketTimeoutException`; later answers came from the invalid T-2G-2 RS, H2) |
| T-2G-2 | T-2G | 2 GiB | k = 400 (7,237 B) | **OOM, RS killed +6.0 s** | dump: same thread, same frames; k_reached = **192** (97.9 %); victim 122/122, 20/20, then 0 completed for 124 s |
| T-2G-3 | T-2G | 2 GiB | k = 400 (7,237 B) | **OOM, RS killed +6.0 s** | dump: same; k_reached = **192** (97.9 %); victim 126/126, 22/22, then 0 completed for 124 s |
| CA-2G-1..3 | **CA** matched request, 1 KiB cell (V2) | 2 GiB | Append `c`, k = 400 (7,237 B) | **none** 3/3 | 400 cells of 1,025 B, last byte 143, in 0.83–0.90 s; stored `c` 1,025 B ending in 143; max heap after GC 48.9–49.0 MB; heap after GC at the end 45.3–45.8 MB (≤ B + 30 MiB); victim 100 % (1,228–1,240 ops during, p99 6–7 ms) |
| CB-1..3 | **CB** low multiplicity (V2) | 2 GiB | Append `r`, k = 10 (217 B) | **none** 3/3 | 10 cells of 10,485,701 B, last byte 9, in 2.8–3.0 s; max heap after GC **191.1–191.4 MB** (B + 142 MB ≤ B + 450 MiB); end 66.5–66.9 MB (memstore 21.7 MB: the old and the new value); victim 100 % (p99 7 ms) |
| I-2G-1..3 | **I** dedupe build (V4) | 2 GiB | Append `r`, k = 400 (7,237 B) | **none** 3/3 | **1 cell** of 10,485,701 B, last byte **143** = (400 − 1) mod 256, in 0.95–1.08 s; stored `r` the same; max heap after GC **56.3–56.6 MB** (≤ B + 60 MiB); victim 100 % (p99 6–7 ms) |
| I-tp | throughput / semantics (dedupe build) | 2 GiB | (a) 10 distinct qualifiers on row `d` with 1 KiB values; (c) Increment of a counter = 5 by 1, 2, 3 on one qualifier; (b) Append `r` k = 10 | **none** | (a) 10 cells, each 1,025 B = old ‖ its delta (q0…q9 end in 0…9), 10 stored; (c) result **8**, stored 8 (the patched build returns one cell, as for Append); (b) 1 cell of 10,485,701 B ending in 9, Get `r` = 10,485,701 B ending in 9 = CB's stored value |
| T-4G | **T-4G** | 4 GiB | k = 800 (14,437 B) | **OOM `Java heap space`, RS killed +12.6 s** (dump) | `rs-vm` log: `java.lang.OutOfMemoryError: Java heap space`, dump 4.16 GB in 5.9 s, `Executing /bin/sh -c "kill -9 818580"`; dump: handler=28 in `reckonDeltasByStore` (same frames), `cellPairs`/`results` = **390**, 4,089,430,800 B = **98.9 %**; victim 122/122, 38/38 (p99 0.94 s), then 0 for 128 s |
| T-8G | **T-8G** | 8 GiB | k = 1,600 (28,838 B) | **OOM `Java heap space`, RS killed +20.6 s** | `rs-vm` log: OOM + `kill -9`; last full GC 8,342.3 MB → **k_reached ≈ 791**; victim 52/52 during (p99 1.6 s), then 0 for 135 s |
| T-16G | **T-16G** | 16 GiB | k = 3,200 (57,638 B) | **OOM `Java heap space`, RS killed +41.7 s** | `rs-vm` log: OOM + `kill -9`; last full GC 16,929.1 MB → **k_reached ≈ 1,610**; victim 88/89 during (p99 3.1 s), then the in-flight op failed and none completed |
| T-def-1 | **T-def** shipped heap | 30.0 GiB | k = 6,000 (**108,038 B**) | **OOM `Java heap space`, RS killed +74.4 s** | `rs-vm` log: OOM + `kill -9`; 3 back-to-back full GCs of 5.7–7.9 s (CMS 29,066,138 K of 29,069,760 K, concurrent mode failure) before the OOM; last full GC 31,956.9 MB → **k_reached ≈ 3,043**; victim 155/156 during (p99 13.3 s), then 0 for 140 s |
| T-def-2 | T-def | 30.0 GiB | k = 6,000 (108,038 B) | **OOM `Java heap space`, RS killed +65.9 s** | `rs-vm` log: OOM + `kill -9`; last full GC 31,956.1 MB → **k_reached ≈ 3,043**; victim 124/125 during, its last op hung from 53 s before the exit, none completed after |
| T-def-3 | T-def | 30.0 GiB | k = 6,000 (108,038 B) | **OOM `Java heap space`** ≈ +84 s, dump 31.98 GB in 117.6 s, **RS killed +202.2 s** | dump: first OOM in **`RpcServer.default.FPBQ.Fifo.handler=29`** at `lambda$reckonDeltasByStore$3(4102)` (same frames), `cellPairs`/`results` = **3,043**; **3,043** × `byte[10,485,701]` = 31,908,045,960 B = **99.9 %** of the heap; at dump time the RS main thread (`regionserver/pc75:16020`) was in `HRegionServer.buildServerLoad` → `TaskMonitor.getTasks` → `MonitoredRPCHandlerImpl.generateCallInfoMap(253)` → protobuf `TextFormat` (rendering the in-flight Append, HBASE-30092's path; row O2's note, not the first OOM); victim 138/139 during, then 0 for 271 s |
| CA-def-1..3 | **CA** at the shipped heap (V2) | 30.0 GiB | Append `c`, k = 6,000 (108,038 B) | **none** 3/3 | 6,000 cells of 1,025 B, last byte 111, in 1.0–1.1 s; max heap after GC 49.9–50.4 MB, end 49.6–50.1 MB; victim 100 % (p99 7–8 ms) |
| I-def | **I** at the shipped heap (supporting) | 30.0 GiB | Append `r`, k = 6,000 (108,038 B) | **none** | 1 cell of 10,485,701 B, last byte **111** = 5,999 mod 256; stored the same; max heap after GC 56.7 MB; victim 100 % |

**U vs K.** U (merged arrays live at the endpoint) = 192 × 10,485,720 B = **2.01 GB** at 2 GiB and 3,043 × 10,485,720 B =
**31.9 GB** at the default heap, measured from the dumps and matched by the GC log's occupancy (`k_est` 191.5–191.6 and
3,042.8–3,043.0). The controls on the path saw: request **7,237 B / 108,038 B** (18.0 B per delta + 37 B; ≤ the 256 MiB
request cap and the 1 GiB call queue), each merged cell **10,485,728 B** (≤ 10,485,760, so the per-cell check passed 192 /
3,043 times), and `memStoreSize` **10.5–10.6 MB** throughout (the merged arrays never reach the memstore counter).
U / request = 2.8 × 10⁵ (2 GiB) and 2.95 × 10⁵ (default); U / C(256 MiB) = 7.5× and 119×.

**k_reached against §2.4.** 192 at 2 GiB (predicted 155–190), 390 at 4 GiB (324–388), ≈ 791 at 8 GiB (664–792),
≈ 1,610 at 16 GiB (1,360–1,611), 3,043 at 30.0 GiB (2,580–3,045): 1–2 cells above the band at 2 and 4 GiB because B was
48.6–49.4 MB, not the 80–150 MiB assumed (row **O6**; with the measured B, (H − S − B)/u = 193 and 391). Every T run ended
in `Java heap space`, never `GC overhead limit exceeded`.

### 3.2 Deviations from the design and notes

1. **H1 (harness fix, before T-2G-2's readings):** the RS `.out` lost the JVM's OOM lines (hbase-daemon.sh's outer
   descriptor writes `Killed` over them at offset 0, as stage-4 order 56 saw); from T-2G-2 on the VM's tty output is
   mirrored to `logs/rs-vm-<pid>.log` (`LogVMOutput`; the first attempt's fixed name was overwritten by the cleanup's
   `zkcli` JVM, fixed with `%p` from CA-2G-1 on). The OOM kind and `kill -9` line are therefore recorded for T-4G, T-8G,
   T-16G and T-def-1..3; for CAL-80/160 and T-2G-1..3 the first OOM comes from the dump (all dumped).
2. **H2 (harness fix):** installing H1 by overwriting `run.sh` while T-2G-1 was in its observation sleep made bash stop
   with a syntax error after T-2G-1's endpoint had been recorded; its daemons stayed up and the next start (T-2G-2) joined
   them. That start is **invalid** (O8; `runs/T-2G-2-invalid`, stopped before its Append) and was rerun from a clean node;
   T-2G-1's endpoint extraction and dump scan were done by hand with `run.sh`'s commands. Fixes: private copy of `run.sh`
   per run, copy-then-`mv` installs, a dirty-node check before each start. No arm, load, budget or prediction changed.
3. **R0 heap after GC** was B + 50 MB, not B ± 30 MiB: R0 wrote five 10 MiB versions (`b`, `r`, the k = 1 result, the
   re-Put and the k = 10 result), which the memstore keeps until a flush (`memStoreSize` 53.2 MB). Not merged-copy
   retention: CB (one Put + one k = 10 Append) ends at B + 18 MB with `memStoreSize` 21.7 MB, and CA/I at B ± 8 MB.
4. **Victim.** Predicted "success drops to 0 % within 5 s of the kill"; observed: no victim operation completed after the
   kill in any T run (windows 123–271 s), but the in-flight call hung (up to 132 s, then `SocketTimeoutException`) instead
   of failing within the victim's 5-s operation timeout. During the fill at 8–30 GiB the victim already saw multi-second
   stalls (p99 1.6–13.3 s, full GCs of 6–8 s). The master scheduled a `ServerCrashProcedure … carryingMeta=true` at once
   (the daemon script's cleanup deletes the RS znode); with one RS nothing was reassigned.
5. **K instrument.** The RS `receivedBytes` metric refreshes on the metrics period, not per second, so its 1-s deltas are
   lumpy (0–68 KB, including the victim's traffic); K is the client-side serialized size (18.0 B per delta, as §1.1
   corrected), which the design also names.
6. **Calibration (no claim):** at 2 GiB the success path (D7) takes over between k = 40 (succeeds, 1.66 GB peak) and
   k = 80: CAL-80 and CAL-160 built **all** their merged cells and then died in the WAL consumer while it encoded the k
   cells into its doubling buffer — the copies §2.4 predicted for this window. The test arms (k = 2 × the merged-only
   threshold) never reached the WAL.
7. **Instruments:** single client class (N1); the RS's scope with `MemorySwapMax=0` (N2); `swapon` was not on the run
   script's `PATH` (`free -g` in `env.txt` shows the 8 GiB swap, 0 used). Dumps analysed then deleted (size, sha256
   prefix): CAL-80 1.24 GB `6ba489bc…`, CAL-160 1.91 GB `4a5ce5c4…`, T-2G-1 2.09 GB `f5ce0707…`, T-2G-2 2.08 GB
   `e7b7196b…`, T-2G-3 2.08 GB `ad6aec18…`, T-4G 4.16 GB `8db42b7b…`, T-def-3 31.98 GB `5a3c3cf3…`; R0 and CAL-20/40 wrote
   none (no OOM).

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md)).
- **Protocol status (detail):** `verified-OOM · deployment` — endpoint **heap exit via `kill -9`** (Java heap OOM, then
  the stock `-XX:OnOutOfMemoryError="kill -9 %p"`), row **O1** (with O6's arithmetic correction).
- **Classification:** **bypass — accounting mismatch** (U > C, K ≤ C): U = 2.01 GB / 31.9 GB of merged copies against the
  256 MiB request contract, while the request counter saw 7.2 KB / 108 KB and the per-cell counter one 10,485,728-byte
  cell at a time; the label `B` stays (§2.9 call 1). Interpretation: suspected implementation defect (the HBASE-12948
  loop builds a full merged copy for every equal-qualifier delta, though only the last survives) plus a
  configuration-sizing gap (no per-operation bound on merged bytes).

| | Evidence (runs) | Met |
|---|---|---|
| V1 Repetition | T-2G 3/3 (k = 192, killed +6.0 s each); T-def 3/3 (k = 3,043; +74.4, +65.9, +202.2 s with the dump); T-4G, T-8G, T-16G 1/1 each | yes |
| V2 Matched control | CA-2G 3/3 and CA-def 3/3 (the same request bytes on a 1 KiB cell: no OOM, heap ≤ B + 2 MB); CB 3/3 (k = 10 on the big cell: no OOM, max after GC B + 142 MB) | yes |
| V3 Measurement | U from the dumps (count of `byte[10,485,701]`, 97.6–99.9 % of the heap; the handler's `cellPairs`/`results` = k_reached) and the GC log, vs K = request size, per-cell size and `memStoreSize` | yes |
| V4 Intervention | I-2G 3/3 + I-def 1/1 (merge only the last equal-qualifier delta): no OOM, heap ≤ B + 8 MB, same stored value; I-tp: distinct columns and Increment unchanged | yes |
| V5 Initiating failure | dumps of T-2G-1..3, T-4G, T-def-3: the RPC handler constructing the `OutOfMemoryError` at `HRegion.java:4102` inside `reckonDeltasByStore`; `rs-vm` logs `Java heap space` + `Executing … kill -9` (T-4G, T-8G, T-16G, T-def-1..3) | yes |
| V6 Default constraints | `conf-extract.txt` of every run: every §2.3 capacity key at its shipped/code default; only bring-up keys changed | yes |
| V7 Acceptable budget | 2 GiB (ideal) up to the JVM default 30.0 GiB, the largest budget, which still fails; no heap boundary | yes |

- **Result:** One stock-client Append of k one-byte deltas on one ~10 MiB cell kills the RegionServer with a Java-heap OOM
  and the stock `kill -9`: **3/3 at 2 GiB** (k = 400, a 7.2 KB request, 192 merged copies, +6 s) and **3/3 at the shipped
  30.0 GiB default heap** (k = 6,000, 108 KB, 3,043 copies, 66–74 s); 4, 8 and 16 GiB 1/1 each, no heap boundary.
- **Reason:** After one accepted Put of a 10,485,700-byte cell, an Append that names that column k times passes every
  front-door check (each delta is 1 byte; the request is ≈ 18 B per delta). In `reckonDeltasByStore` the k equal
  qualifiers read the old value once and, because the current-value index advances only on a new qualifier, every delta
  is merged with that same 10 MiB value into a fresh `byte[old + delta]`; the per-cell check passes each 10,485,728-byte
  result, and `cellPairs` and `results` keep all of them until the call ends. Nothing bounds how many merged cells one
  Append builds, so one RPC handler allocates k × 10 MiB: 192 copies fill a 2 GiB heap in 6 s, 3,043 fill the 30 GiB
  default heap in about a minute, and the stock `OnOutOfMemoryError` kills the RS, taking `hbase:meta` and every user's
  regions with it. The same request on a 1 KiB cell, a 10-delta Append on the big cell, and a build that merges only the
  last of equal-qualifier deltas (the stored value is identical, "last edit wins") all stay at baseline, so the memory
  follows the old-value × k product built by the duplicate-qualifier merge.
- **For retry:** not applicable.
- **Owner notes:** (a) The success path is a second exit from the same Append: at 2 GiB, k = 80 (1,477 B) already kills
  the RS in the WAL encoder (CAL-80/160), not in the merge; it is the D7 row of §2.2, not a new holder. (b) T-def-3's dump
  caught the RS heartbeat thread rendering the in-flight Append as text (`MonitoredRPCHandlerImpl.generateCallInfoMap`,
  HBASE-30092's path) while the heap was full; it was not the first OOM. (c) Harness fixes H1–H2 and the one invalid start
  are recorded in [`amendments.md`](amendments.md); none came after a reading it affects, and no arm, load or budget
  changed. (d) Stage 3-a should repeat the JIRA check on the verified mechanism (§1.4 found nothing on point).
- **Node state:** `pc75` after the last run (2026-12-08 23:46 MST): no HBase/ZooKeeper JVM, no harness process, no
  listener on 2181/16000–16030, no `b1-rs-*` scope; node lock removed (owner line was ours). Left:
  `/mydata/jingsong-oom-hbase/B1/` **45 MB** (`runs/` = 30 run folders with logs, GC logs, histograms, sampler, client
  and victim logs; `harness/`; `excerpts/` = this folder's `logs/`; `batch.log`; `summary-all.jsonl`;
  `build-patched.log`; `dedupe.diff`; `jars.sha256`). All dumps, table data, distribution copies, the patched
  distribution (406 MB) and the patched source copy (211 MB) were deleted; they can be recreated from
  `/mydata/jingsong-s4-hbase/hbase-2.6.7`, `~/hbase-2.6.7` and `harness/intervention/dedupe.diff`.
