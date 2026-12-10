# U17 at the shipped default heap (A17, W1) — results

| Field | Value |
|---|---|
| Case | U17 — unprepared `vector<tinyint, 6,500,000>` literal parsed into ≈ 168 B of heap per element ([case file](../../cases/vector_dimensions--vector-literal-per-element-parse/vector_dimensions--vector-literal-per-element-parse.md)) |
| Node, date | `pc89` (`node2.jason92-330682`, 32 CPUs, 125 GiB), 2026-12-10 02:44–05:55 EST; lock `jingsong-a17 U17` checked before every run |
| Budget resolved | **31,744 MiB heap / 15,872 MiB direct**: `VM.flags` `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, G1, 16 MiB regions, `ParallelGCThreads=32`; env `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE` unset (`run/D-T-1/vm.flags`, `run/D-T-1/run.meta`; same in every run) |
| D-T | **0/3 heap OOM within 2,400 s; 3/3 GC service loss** (≥ 90 % STW from ≈ L+17 s to the end, 100 % in the worst 60 s) |
| D-C | **1/1 heap OOM at L+1,361 s — through a different holder** (MutationStage write backlog of 13 MB blobs, not the parse objects; §3); supporting control D-C-R5 (stage 2's C1 shape, 5 rounds): no OOM, 160/160 written |
| Category (frozen mapping) | **`mixed / conditional`** (`run/category.json`: D-T service_loss ×3, D-C heap_OOM); owner call proposed: `no – service loss only` (§5) |
| Frozen design sha256 | `3e26d6945a124c6e9cba05c7b71770959252d0fcde5c066d11a8f916b9ff157e` ([`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), `run/design.sha256`) |
| Full logs | `pc89:/mydata/jingsong-oom/a17-U17/runs/<label>/` (GC, system, stdout, histograms, Thread.print; gzipped), 60 MB |

## 1. Runs

Order as frozen: D-T-1, D-C-1, D-T-2, D-T-3 (`run/seq.log`); then the post-reading supporting arm D-C-R5 (§3). Every
run: fresh node directory and JVM, `yaml.diff` = the five directories only, scope `memory.events` `oom_kill 0`,
`QueryMessage` loaded from the jar. L = first request.

| Run | L (EST) | Load | Endpoint (`verdict.json`) | Responses | GC (gctrend / gcwin) | Holder readings |
|---|---|---|---|---|---|---|
| D-T-1 | 03:01:33 | VEC, N = 32, time-bounded | **service_loss**; alive at the 2,400 s cap; no OOM line | 0 of 32 answered; 640 client 120-s timeouts | first Full GC L+16.9 s; 755 Full GCs (mean 3.25 s); live after Full 31,523 / 31,632 / 31,696 MiB at L+600 / 1,200 / 2,400 s; min headroom 46 MiB; STW max60 100 %, ≥ 90 % window 2,697 s | 32/32 NTR in parse at every answered `Thread.print`; `CommonToken` 252.5 M at L+9 s (at-85 %) → 324.6 M (15.58 GB) at the cap |
| D-C-1 | 03:46:35 | HEX, N = 32, time-bounded | **heap_OOM at L+1,361 s** (`java.lang.OutOfMemoryError: Java heap space`, `kill -9` by `OnOutOfMemoryError`) | 5,446 `RESULT Void`, 6,494 write timeouts `0x1100`, 14 client timeouts, 32 resets at death | after-GC heap ≤ 6.6 GiB to ≈ L+930 s; first Full GC L+1,150 s; 61 Full GCs (mean 0.25 s); last: `Pause Full (G1 Humongous Allocation) 25097M->25048M(31744M)`; STW max60 21 %, no service-loss window | `CommonToken` 568–5,184 (no per-element objects); `byte[]` 23.8 GB in 104,556 arrays at L+1,328 s; MutationStage pending 0 → 16 (L+813) → 361 (L+858) → 1,490 (L+1,053) → 3,615 (L+1,358) |
| D-T-2 | 04:10:47 | VEC, N = 32 | **service_loss**; alive at the cap | 0 of 32; 640 timeouts | first Full L+16.7 s; 758 Full (3.22 s); 31,509 / 31,585 / 31,661 MiB; headroom 62 MiB; max60 100 %, window 2,682 s | 32/32 in parse; `CommonToken` 290.8 M (L+18) → 324.3 M |
| D-T-3 | 04:55:35 | VEC, N = 32 | **service_loss**; alive at the cap | 0 of 32; 640 timeouts | first Full L+17.5 s; 749 Full (3.23 s); 31,511 / 31,585 / 31,669 MiB; headroom 67 MiB; max60 100 %, window 2,665 s | 32/32 in parse; `CommonToken` 289.6 M (L+19) → 324.6 M |
| D-C-R5 (supporting, post-reading) | 05:40:24 | HEX, N = 32, **R = 5** (stage 2's C1), cap 600 s | **none**; alive at 600 s | 160/160 `RESULT Void` in 2.4 s (latency 0.22–0.78 s) | 0 Full GCs; max60 0 % | — |

Sources: `run/<label>/outcome`, `verdict.json`, `gctrend.txt`, `gcwin.txt`, `histsum.csv`, `threads.csv`,
`client-excerpt.csv`, `readings.csv`, `memory.events`, `oom-excerpt.txt` (D-C-1), `system-errors.txt`;
MutationStage pending from `pc89:…/runs/D-C-1/logs/system.log.gz` (StatusLogger lines). Responses in D-T: the
client-excerpt has no non-timeout line and `# timeout lines: 640` (= 32 connections × 20 × 120 s).

**At the end of each D-T run** (cap histogram `run/D-T-*/histo-end.top45.txt`): `CommonToken` 15.57–15.58 GB, `byte[]`
4.33 GB (162.3 M arrays, the per-element `String` values), `String` 3.90 GB, `Constants$Literal` 3.89 GB (162.2–162.3 M)
= 27.7 GB of the 31.95–31.97 GB histogram total (87 %), all on the 32 parsing NTR threads (`threads-last-ntr.txt`:
`Cql_Parser.listLiteral` ← `collectionLiteral` ← `normalInsertStatement`, in `CommonToken.getText`, `Lexer.emit`,
`BufferedTokenStream.fetch`). 324.6 M tokens = 78 % of the 32 × 13.0 M the 32 parses need; from L+309 s to the cap the
count grew by only 2.4 M (≈ 1,150 tokens/s for all 32 threads together, `histsum.csv`).

## 2. V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 Repetition (heap OOM ≥ 3 runs) | **no** — 0/3 heap OOM; the service-loss endpoint is 3/3 | D-T-1..3 `verdict.json` |
| V2 Matched control (single) | **not cleanly**: D-C-1 (frozen, time-bounded) OOMed through another holder (§3); D-C-R5 (stage 2's 5-round C1 shape) no OOM, but added after the reading | D-C-1, D-C-R5 |
| V3 Measurement (U independent of K) | yes: 32/32 NTR threads in the literal parse for 2,400 s; claimed classes 27.7 GB (87 %) of the heap at the cap, K = 13,000,046 B per request (416 MB for 32) | `threads.csv`, `histsum.csv`, `histo-end.top45.txt` |
| V5 Initiating failure | D-T: no OOM; service loss shown by the GC log over the whole window (≥ 90 % STW for ≥ 2,665 s; Full GC every ≈ 3.3 s) — the protocol's V5 for service loss. D-C-1: banner only (dump off); last GC lines a humongous-allocation Full GC | `gcwin.txt`, `gc-full-every20.txt`, `gc-pauses-tail.txt`; `D-C-1/oom-excerpt.txt` |
| V6 Default constraints | yes: `yaml.diff` = directories only; no capacity setting changed; heap/direct by `cassandra-env.sh` | `yaml.diff`, `vm.flags`, `run.meta` |
| V7 Acceptable budget | yes: the shipped default itself | `vm.flags` |

## 3. The control's OOM (D-C-1) and the added arm

D-C-1 kept the frozen time-bounded load: HEX writes from 32 connections repeated for up to 2,400 s (stage 2's C1 sent
5 rounds). The writes were applied (5,446 `RESULT Void`) at ≈ 416 MB per round into one rotational `/mydata` volume. From
≈ L+810 s MutationStage backed up (32 active, pending 16 → 3,615 by L+1,358 s; MemtablePostFlush pending up to 251;
memtable flushes `MEMTABLE_LIMIT`, then `COMMITLOG_DIRTY`), the heap filled with `byte[]` (23.8 GB in 104,556 arrays,
≈ 228 kB average, the queued blob mutations and their buffers), and a humongous allocation failed after a Full GC with
25,048 of 31,744 MiB in use (`gc-pauses-tail.txt`; that ≈ 6.5 GiB nominally free could not hold it suggests region
fragmentation, not measured). The parse holder is absent (`CommonToken` ≤ 5,184). This is a **different holder**: a
local-write backlog of large blobs, the R22 class of case, not U17's per-element parse objects. It says that the
time-bounded HEX load is not a "survives" control on this node; it does not show the U17 holder in the control.

**Added arm (not in the frozen design; stated here per the brief).** D-C-R5: the same HEX payload and N = 32 with stage
2's C1 round count R = 5 (one-shot, as stage 2's matched control), cap 600 s. Why: to separate "the matched control of
stage 2 also fails at this budget" from "the time-bounded load I chose turned the control into another workload". Result:
160/160 written in 2.4 s, 0 Full GCs, alive at 600 s (`run/D-C-R5/`). Equivalently in D-T, 32 VEC requests were the
whole load (no round-1 request was ever answered), so D-C-R5 matches D-T's sent requests more closely than D-C-1 (5 × 32
vs 32 requests). It was run once and is not used by the frozen category.

## 4. What differs from stage 2's reading at the lower budgets

- **Stage 2 at 31,744 MiB (B31, pc75, n = 1, 600 s):** GC service loss, no OOM. **Here (pc89, n = 3, 2,400 s):** the same,
  for 4× longer. Live after Full GC kept creeping (B31: 31,541 MiB at L+762 s; here 31,632–31,696 MiB at L+1,200–2,400 s)
  but more slowly than the design's extrapolation (B31 0.25 MiB/s; here 0.03–0.08 MiB/s over the last 600 s): the
  design's predicted OOM at ≈ L+1,300–2,400 s did not come; the service-loss prediction held. pc89's Full GC took 3.2 s
  (pc75 3.4 s), not the 1.25× longer the design assumed.
- **A reason the endpoint does not come (hypothesis, from the source, not measured):** at 2 GiB stage 2's OOMs were
  thrown in `ArrayList.grow` ← `BufferedTokenStream.fetch` (T2) or `Lexer.emit` (W2), i.e. when a parse needed a large
  array. Here each parse is at ≈ 10.1 M of 13.0 M tokens; `ArrayList` capacities step 9,230,100 → 13,845,150, so every
  token list already has room for all 13.0 M tokens, and the literal lists (≈ 5.07 M of 6.5 M, capacity 6,153,400) are
  far from their next step. What is still allocated is small objects (48 B tokens, short `String`s), and each 3.2 s Full
  GC frees the transient garbage of the last cycle, so no single allocation fails while 46–67 MiB remain.
- **Lower budgets (stage 2, pc75):** OOM 3/3 at 2 GiB (N = 2) and 8 GiB (N = 9), 3/5 at 12 GiB, service loss at 16 GiB
  and 31,744 MiB. This run moves the 31,744 MiB reading from n = 1 / 600 s to n = 3 / 2,400 s; it does not change the
  largest failing budget (8 GiB 3/3).

## 5. Category and owner call

Frozen mapping (`harness/verdict.py category`, `run/category.json`): D-T `service_loss` ×3 with D-C-1 `heap_OOM` →
**`mixed / conditional`** (the "service loss only" rule requires the control not to reach a heap OOM).

**Owner call (proposed, not applied):** count D-C-1's OOM as a different holder (byte[] write backlog; claimed classes
absent) and use D-C-R5 as the control → **`no – service loss only`** (D-T 0/3 heap OOM, 3/3 GC service loss for ≥ 44 min;
nothing answered). Frozen output kept: `run/category.json`; nothing re-mapped in this folder.

## 6. Lessons

- A time-bounded control of a large-write workload is not neutral: on a slow disk it becomes its own heap test (write
  backlog of big blobs). For a time-bounded attack whose test requests never complete, match the control on requests
  sent (or a bounded round count), and say so in the design.
- Heap-scaled multiplicity (N(H) = 32) fills a 31 GiB heap in < 20 s, but at this budget G1 then compacts every ≈ 3.2 s
  for ≥ 44 min without an allocation failure: OOM at 8 GiB does not imply OOM at 31 GiB. Extrapolating the after-Full
  creep from one 600 s run over-predicted the OOM: the creep slows as the headroom shrinks.
- On pc89, JDK 8 `jcmd` worked for `VM.flags`, `Thread.print` and `GC.class_histogram -all` on the JDK 11 JVM; a `-all`
  histogram of a full 31 GiB heap took ≈ 20–30 s; `jvm.py proc`/`leftovers` worked.

## 7. Not run / limits

D-T runs beyond 2,400 s (headroom 46–67 MiB at the cap; whether an OOM would come later is open); the OOME stack for
D-C-1 (dumps off above 2 GiB, as stage 2's B arms); a 15,872 MiB or 16 GiB step on pc89 (node vs budget not separated
from stage 2's pc75 readings); stage 2's C2, I, W arms. Instchecks `IC_pre`, `IC_pre3` (D = 500,000, not readings):
`run/IC_pre*/`; driver logs `run/driver-logs/`.

## 8. Node state

`pc89:/mydata/jingsong-oom/a17-U17/` 60 MB (per-run logs gzipped, conf, harness, excerpts, measure-lib copy; the
distribution copy, node data, commit logs deleted; no dumps were written). Nothing running: `jvm.py leftovers` clean (no
processes, no listening ports; `run/leftovers-final.txt`). Lock `/mydata/s4/NODE-LOCK` untouched.

## Owner ruling (2026-12-10)

The owner accepted the proposed call: D-C-1's heap OOM came through a different holder (the MutationStage backlog of 13 MB
blob writes, not the parse objects), so it is not this case's control reading; D-C-R5 (stage 2's 5-round control, added
after D-C-1's reading, no OOM, 160/160 written) serves as the control. Ruled category: **no – service loss only**. The
frozen output (`run/category.json`: mixed / conditional) is kept unchanged beside this ruling.
