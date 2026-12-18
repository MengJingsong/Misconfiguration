# U3 at the shipped default heap (A11 batch B, W1) — results

| Field | Value |
|---|---|
| Case | U3 — `items_per_collection`: concurrent reads materialize appended collections whole on the heap ([case file](../../cases/items_per_collection--whole-collection-read-materialization/items_per_collection--whole-collection-read-materialization.md)) |
| Node | `pc75` (`node3.jason92-326665`, 2 × Xeon E5-2660 v2, 40 logical CPUs, 125 GiB RAM); single node, clients on the node |
| Date | 2026-12-18, 01:11–04:22 EST (fresh worker; did not design or run stage 2) |
| Budget resolved | **31,744 MiB heap / 15,872 MiB direct**, read from the running JVM in every run: `jcmd VM.flags` `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, `+UseG1GC`, `ParallelGCThreads=40`, `ConcGCThreads=40`; JVM Arguments `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` (shipped `cassandra-env.sh` with `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE` unset; `run/*/vm-flags.txt`, `run/*/run.meta`) |
| Data shape (owner ruling 2026-12-18) | at the verified shape (M = 10⁶ items per set) the case is **"no OOM by its own bound"** below the shipped heap (≤ (32 + 128) × 150 MB = 24.0 GB < 33.29 GB; [DESIGN](DESIGN.FROZEN.md) §3); the one shape change here: **M = 10⁶ → 15,500,000 items per set** (= 10⁶ × 31,744 / 2,048, stage 2's own heap-search rule), c = 16, 8 partitions, appends of 100,000, unchanged |
| D-T | **3/3 heap OOM (`java.lang.OutOfMemoryError: Java heap space`, replica row build in `UnfilteredSerializer.readComplexColumn`) at +164 / +568 / +1,200 s after the first client, each after 103–1,138 s of GC service loss (≥ 90 % STW); 0 reads completed; then the shipped dump and `kill -9`** |
| D-C | **0/1: paged clustering table with the same 15.5·10⁶ items per partition, same c = 16, budget and 3,600 s cap: alive, 448 complete reads (6.94·10⁹ rows), heap after GC ≤ 121 MB, no service loss** |
| Category | **yes (frozen mapping, `run/category.json`) — at the owner-allowed scaled shape M = 15.5·10⁶; at the verified shape M = 10⁶ the case stays "no OOM by own bound" below the shipped heap** |
| Frozen design | [`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), sha256 `854364bdd58a74e32e094dea54b04a764927a9b99d548bbc8bc17c20318e1cb4` (`run/design.sha256`), frozen 01:48 EST before the first run; harness `run/harness.sha256` |

## 1. Runs

Order as frozen: D-T-1, D-C-1, D-T-2, D-T-3 (D-C after D-T-1), all from the same golden data (`s16m`: 8 × 15,500,000
items, 1 SSTable; `r16m`: 8 × 15,500,000 rows, 1 SSTable; `run/golden/`), c = 16, CAP 3,600 s from the first client, guard
80G (never reached: `oom_kill` 0 in every run). t = seconds after the first client. *First OOME* = the earlier of the
hprof creation time and the 1 s banner poll (`verdict.json` `t_oom`); *SL* = 60 s windows with ≥ 90 % of wall time in
STW pauses (`slwin-*.txt`, `verdict.json` `gc`). Raw logs stay on the node, `pc75:/mydata/jingsong-oom/a11-U3/runs/<run>/logs/`;
excerpts in `run/<run>/`.

| Run | Endpoint (frozen `verdict.py`) | First OOME | Service loss before it | Heap (after Full GC) | Load reached | Holder at failure (dump, `hprof_histo.py`) | Death |
|---|---|---|---|---|---|---|---|
| D-T-1 | **heap_OOM** (`Java heap space`) | **+1,200.1 s** | every 60 s window ending +62.0 … +1,200 s ≥ 90 % STW (min 95.9 %): ≈ 1,138 s; 273 Full GCs, mean 4.27 s | 31,427 MiB by +60 s → 31,649 (+600) → 31,708 (+1,200), of 31,744 | 223 reads issued, **0 completed** (16 `ReadTimeout`, 191 `OperationTimedOut`, 16 `NoHostAvailable`); StatusLogger `ReadStage` Active 16 → 30 → 31 | 244,656,798 `ArrayCell`, 244,656,837 `CellPath$SingleItemCellPath`, 244,668,277 `HeapByteBuffer`, 244,869,350 `byte[]` = **15.78 rows of 15.5·10⁶**; **32 threads in replica row builds**; OOME thread `OutOfMemoryError.<init> ← ByteBuffer.wrap ← ByteBufferUtil.read ← readWithVIntLength ← CollectionType$CollectionPathSerializer.deserialize` (in `UnfilteredSerializer.readComplexColumn`) | dump 47,966,617,102 B in 587.6 s; shipped `kill -9` (`node.out` "Executing /bin/sh -c "kill -9 …"") at +2,166 s |
| D-C-1 | **none** (alive at the cap) | — | none: max60 0.3 %, 0 Full GCs | heap after GC ≤ 121 MB (Young GCs 19.1 GB → 0.11 GB); `GC.class_histogram` at the cap 96.3 MB live | **448 reads completed** by 16/16 clients, 6.944·10⁹ rows (1.99 M rows/s), p50 124.3 s per 15.5·10⁶-row read, 0 errors | — | alive; `stopdaemon` after the cap |
| D-T-2 | **heap_OOM** (`Java heap space`) | **+567.6 s** | every window ending +61.7 … +568 s ≥ 90 % (min 95.9 %): ≈ 506 s; 133 Full GCs, mean 4.09 s (`G1 Humongous Allocation` and evacuation) | 31,461 MiB by +60 s → 31,564 (+300) → 31,644 at the last Full GC | 307 issued, **0 completed** (44 `ReadTimeout`, 247 `OperationTimedOut`, 16 `NoHostAvailable`); `ReadStage` Active 32, Pending up to 31 | 242,905,276 `ArrayCell`, 242,905,316 `SingleItemCellPath`, 242,915,858 `HeapByteBuffer`, 243,117,925 `byte[]` = **15.67 rows**; 32 replica row-build threads; OOME thread `OutOfMemoryError.<init> ← Arrays.copyOf ← BTree$Builder.add ← BTreeRow$Builder.addCell ← UnfilteredSerializer.readComplexColumn` | dump 47,768,965,995 B in 480.6 s; `kill -9` at +1,065.9 s |
| D-T-3 | **heap_OOM** (`Java heap space`) | **+164.2 s** | every window ending +61.0 … +164 s ≥ 90 % (min 94.5 %): ≈ 103 s; 35 Full GCs, mean 4.12 s | 31,392 MiB by +60 s → 31,460 (+120) | 179 issued, **0 completed** (38 `ReadTimeout`, 125 `OperationTimedOut`, 16 `NoHostAvailable`); `ReadStage` Active 28 → 32, Pending up to 9 | 242,421,495 `ArrayCell`, 242,421,535 `SingleItemCellPath`, 242,432,421 `HeapByteBuffer`, 242,633,846 `byte[]` = **15.64 rows**; 32 replica row-build threads; OOME thread as D-T-2 (`Arrays.copyOf ← BTree$Builder.add ← BTreeRow$Builder.addCell ← readComplexColumn`) | dump 47,677,072,856 B in 478.6 s; `kill -9` at +655.0 s |

## 2. What the runs show

- **The verified mechanism reaches the shipped heap once the stored set is scaled with it.** In 3/3 runs from clean
  starts, 16 readers of 8 appended sets of 15.5·10⁶ ints drove the 31,744 MiB G1 heap to `Java heap space` at
  +164 / +568 / +1,200 s (`run/D-T-*/verdict.json` `t_oom`; `oom-lines.txt`). Every run first spent the time from ≈ +60 s
  to the OOME in back-to-back Full GCs of ≈ 4.1–4.3 s each with ≥ 94.5 % STW in every 60 s window (`slwin-to-oom.txt`),
  i.e. GC service loss of 103–1,138 s, then the OOME. No read completed in any D-T run (`analysis.txt` `ok=0`).
- **Holder (V3, V5).** D-T-1's dump holds 244.66·10⁶ `ArrayCell` with the same number of `SingleItemCellPath`,
  `HeapByteBuffer` and `byte[]` — 15.78 rows of 15.5·10⁶ items, ≈ 136 B per item of heap (33.29 GB / 244.7·10⁶) — and
  all **32** `ReadStage` permits busy in `UnfilteredSerializer.deserializeRowBody`/`readComplexColumn`
  (`run/D-T-1/hprof-histo.txt`, `MARKER TALLY replica_row_build=32`). The OOME thread is the same frame chain as stage 2's
  (`CF:334-335`). No coordinator or response frames (`coordinator=0`, `response_serialize=0`): as in stage 2, no row
  finished.D-T-2 and D-T-3 hold 15.67 and 15.64 rows, again with 32 builders and no
  coordinator frames; their OOME came from the row builder's cell array growing (`Arrays.copyOf ← BTree$Builder.add ←
  BTreeRow$Builder.addCell`, the 16 MiB-region humongous arrays behind their `G1 Humongous Allocation` Full GCs), D-T-1's
  from a cell's own buffer (`ByteBuffer.wrap` in `CollectionPathSerializer.deserialize`): two allocation sites inside the
  same per-item row build (`run/D-T-2/hprof-histo.txt`, `run/D-T-3/hprof-histo.txt`).
- **Every read times out, and the timed-out builds fill the permits.** One read of a 15.5·10⁶-item set did not finish
  within the shipped 5 s `read_request_timeout` even alone on the idle golden node (`run/golden/summary-raw.txt`,
  `client.err`: `ReadTimeout`). In D-T the coordinator gives up after 5 s, the client retries at once, and the replica
  keeps building the abandoned rows: `ReadStage` Active rose from 16 to 31–32 with up to 31 pending
  (`statuslogger.txt`), which is the multiplier the design named (`CF:105-107`).
- **Control (V2, single run).** The same 15.5·10⁶ ints per partition as clustering rows, read with 5,000-row pages, kept
  the heap after GC ≤ 121 MB for the full 3,600 s with 448 complete reads (`run/D-C-1/analysis.txt`, `verdict.json`).
- **Time to OOM.** The three times spread ×7 (164–1,200 s). Within stage 2's fixed 180 s window only D-T-3 would have
  counted (`oom_by_180`: false / false / true); within the scaled window 2,790 s and the frozen cap 3,600 s all three
  (`oom_by_2790`, `oom_by_3600` true ×3).

## 3. V-items at this budget

| | Requirement | Evidence at 31,744 MiB | Met |
|---|---|---|---|
| V1 | ≥ 3 runs reach the endpoint from clean starts | D-T-1/2/3: `OutOfMemoryError: Java heap space` at +1,200.1 / +567.6 / +164.2 s, `oom_kill` 0, fresh node dir and JVM each (`run/D-T-*/verdict.json`) | yes, 3/3 |
| V2 (single control) | the matched control does not reach the endpoint under the same budget/build | D-C-1 (paged table, same items, same c, budget, cap): alive at 3,600 s, 448 reads, ≤ 121 MB after GC; 1 run, as the brief asks. Stage 2's one-blob control is not loadable at this size (124,000,004 B > 16 MiB `max_mutation_size`); its c = 8 control is not used (retries let builds exceed c) | yes (n = 1) |
| V3 | U measured independently of K | K: none at defaults. U: GC log heap after Full GC 31,644–31,708 of 31,744 MiB at the OOM; dump cell counts (≈ 15.8 rows × 15.5·10⁶ items) | yes |
| V5 | first error with thread/stack + holder at failure | OOME thread stack and histogram from each run's `HeapDumpOnOutOfMemoryError` dump (`hprof-histo.txt`); GC log over the service-loss window (`gc-pauses.log.gz`) | yes |
| V6 | constraints at shipped defaults | `yaml-diff.txt` = the five directory keys only in every run; guardrails and read thresholds off, `concurrent_reads` 32, NTR 128, timeouts 5 s / 12 s; heap-derived in-flight limits at heap/10, heap/40 (charge ≈ 100 B requests) | yes |
| V7 | acceptable budget | the shipped automatic budget itself (`cassandra-env.sh`, G1, 125 GiB node: 31,744 / 15,872 MiB, read from `VM.flags`); the 80G scope was a guard only (`oom_kill` 0; peak `memory.current` 78.9 GiB in D-T-2, the dump's page cache) | yes |

## 4. What differs from stage 2's readings at the lower budgets

- **15,872 MiB (stage 2's HS16Gx ×3, `CF:361-363`) vs 31,744 MiB here.** Stage 2 read "no OOM in the 180 s window 0/3,
  GC service loss 3/3" at half this heap. Here the heap OOM came 3/3, but only one of three inside 180 s; the other two
  after 568 and 1,200 s of service loss. So stage 2's boundary was set by its window, as the case itself suspected
  (`CF:375-377`, `:515-516`), and the "largest failing budget = 8 GiB" now extends to the shipped 31,744 MiB at the
  scaled shape. Not separated: the node (pc99 32 GC threads, Full GC ≈ 2.1 s at 15.8 GB; pc75 40 GC threads, ≈ 4.1–4.3 s
  at 31 GB) and the budget.
- **Time to OOM did not follow the fit.** PC's fit t ≈ 10 s × (H / 2 GiB)^1.77 predicted ≈ 1,280 s; the runs gave 164,
  568 and 1,200 s. The spread (×7) is much larger than stage 2's at 8 GiB (111–144 s, `CF:371`).
- **Holder per run.** 15.78 rows held at the OOM (stage 2: 15.2 at 2 and 4 GiB, 15.4 at 8 GiB, `CF:489`); 32 builder
  threads (stage 2: 13–16 at 2 GiB, 26 at 4 GiB, 30 at 8 GiB); ≈ 136 B per item (stage 2 ≈ 139–141 B).
- **Clients.** As in stage 2's OOM runs, no read finished and the clients ended on `NoHostAvailable` one by one (the
  stage-2 client exits on connection loss), so the in-flight mean fell to 5.6–14.8 (`analysis.txt`); the replica kept
  building the abandoned rows.
- **Predictions.** PC rated the likelihood 2/5 and expected service loss only; the frozen design predicted OOM in ≥ 2/3,
  most likely at +600–2,400 s (central ≈ +1,300 s). The category prediction held (`yes` was one of the two likeliest);
  the time window did not (2 of 3 OOMs came before +600 s). D-C's prediction held (≥ 100 reads, ≤ 2 GiB, no service
  loss).

## 5. Deviations and notes (none changes a rule, band, script or verdict)

- **D1 (dump-parse scheduling).** DESIGN §5 planned all parses after the series. D-T-1's parse (frozen
  `hprof_histo.py`, `nice 19`, `taskset -c 39`) started at 00:19 MST, after its OOME (+1,200 s) and dump, while its JVM
  was still in Full GCs before the shipped `kill -9`, and ran into the first ≈ 24 min of D-C-1 (1,768.8 s in all).
  D-T-2's parse started only at D-T-3's OOME (`harness/autoparse.sh`, `hprof-parse.log`), D-T-3's after its death.
  So no parse ran during a D-T run before its endpoint; D-C-1 shared the node with one parser process for ≈ 24 of its
  60 min and survived anyway (a stronger control, not a weaker one). Each dump was deleted after its parse
  (`hprof-deleted.txt`).
- **D2 (helpers added after the first reading; none computes a verdict).** `harness/excerpt.sh` (copies excerpts),
  `harness/slwin.py` (descriptive: share of 60 s windows ≥ 90 % STW up to the OOME and the after-Full trend, from the same
  `gc-pauses.log` and `verdict.py`'s parser), `harness/autoparse.sh` (D1's scheduling); a monitoring one-liner
  `tools/status.sh` on the node. The frozen `verdict.py` decided every endpoint and the category.
- **Note (guard).** `memory.current` of the scope peaked at 78.92 GiB in D-T-2 while the 47.8 GB dump was in the page
  cache, below the 80 GiB guard; `oom_kill` 0 in all runs. By the frozen rule a cgroup kill after the OOME would not have
  undone the endpoint.
- **Note (dump size).** The OOM dumps are 47.7–48.0 GB for a 31 GiB heap (8-byte ids in HPROF), written in 479–588 s;
  the shipped `kill -9` followed 12–377 s after each dump ended.
- **Not run:** nothing of the frozen plan; no extra arms, no re-runs.

## 6. Lessons

- A whole-collection read whose single row costs ≈ 7 % of the heap (15.5·10⁶ items at 31 GiB) cannot finish inside the
  shipped 5 s read timeout even alone, so the client's retry loop alone multiplies the builders to all 32 `ReadStage`
  permits: at the shipped heap the count bounds do not protect, they set how many rows fill it (≈ 16).
- A fixed short window misreads this case at large heaps: 2 of 3 OOMs here came after 568–1,200 s, preceded by GC service
  loss; stage 2's 180 s window at 15,872 MiB read the same mechanism as "no OOM". Scale the window with the load (here
  180 s × 15.5 = 2,790 s) and keep at least 1 h at the shipped heap.
- A 31 GiB heap dump is ≈ 48 GB and takes ≈ 8–10 min to write and ≈ 30 min to parse in pure Python; plan the guard for
  its page cache (≥ heap + direct + dump) and the parse outside the endpoint window of the next run.
- Even Cassandra's own offline tool (`sstablepartitions`, 256 MiB default heap) died with `Java heap space` in
  `UnfilteredSerializer.readComplexColumn` on one such row (`run/golden/sstablepartitions-s16m-defaultheap-oom.err`):
  the materialization is in the shared row deserializer, not only in the read path.

## 7. Node state

Nothing running on pc75: `jvm.py leftovers --ports 7000,7199,9042` → `clean: true` (`run/leftovers-final.txt`); no
listener on 7000/7199/9042; `ps -u` shows no process of this user; user linger enabled for the runs and disabled again
(`Linger=no`); no local waiter left on the controller. `/mydata/s4/NODE-LOCK` untouched, `/mydata/s4/cassandra-base` never
modified. Left on the node: `pc75:/mydata/jingsong-oom/a11-U3/` **40 MB** (harness, measure-lib copy, run logs with the
shipped GC/system/debug logs gzipped, `gc-pauses.log`, client lines, hprof parse outputs, excerpts); deleted: the
distribution copy, golden data and every node data dir, commit logs, SSTables, and all three OOM dumps (each after its
parse; `hprof-deleted.txt`).

