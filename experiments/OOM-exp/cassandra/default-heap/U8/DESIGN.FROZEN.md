# U8 at the shipped default heap (A11 batch B, W1) — design

*Written 2026-12-17 20:30–21:00 EST by a fresh worker (did not design, run or analyse U8's stage 2). Node `pc99`
(`node4.jason92-326665`, x86_64, 32 logical CPUs, 125 GiB RAM (`free -g`: 87 free, 123 available), 8 GiB swap,
`/mydata` 686 G free, OpenJDK 11.0.33 full JDK: PATH `java`/`jcmd`/`javac` are `/usr/lib/jvm/java-11-openjdk-amd64`),
lock `/mydata/s4/NODE-LOCK/owner` = `jingsong-a11 U8 (A11 default-heap batch B; node pc99; 2026-12-17T20:27:43-05:00)`
(checked 20:31; `victim-ctl.sh start` and `seq.sh` refuse to start if it does not name U8). Run data
`pc99:/mydata/jingsong-oom/a11-U8/`. Final place of this file: `experiments/OOM-exp/cassandra/default-heap/U8/`.*

Case file: [`../../cases/vector_dimensions--select-json-element-slices/vector_dimensions--select-json-element-slices.md`](../../cases/vector_dimensions--select-json-element-slices/vector_dimensions--select-json-element-slices.md)
(below `case.md`: §2 frozen design + amendments A1–A5, §3 runs, §4 verdict); stage 3-b
[`../../stage3b-client-trigger/U8.md`](../../stage3b-client-trigger/U8.md) (DDL role; not needed for this arm: the
default `AllowAllAuthenticator` makes the client a superuser, as in stage 2); README [`../README.md`](../README.md).
Method and shape: A17's ten cases in this folder, closest sibling [`../U17/DESIGN.FROZEN.md`](../U17/DESIGN.FROZEN.md)
(the other vector case), and [`../../../hadoop/kerberos/C1/DESIGN.md`](../../../hadoop/kerberos/C1/DESIGN.md).
Input, not a design: the paper check of 2026-12-17 (`~/a11-batchB/paper-check/U8.md`, run-free); where this design
disagrees with it, §3.1 says so.

## 1. Question

Does U8's **verified test arm T** (concurrent `SELECT JSON v FROM u8.t WHERE pk = 0` of one
`vector<boolean, 16,000,000>` cell, 16,000,000 B serialized; `VectorType.toJSONString` splits it into an `ArrayList` of
16,000,000 `HeapByteBuffer` slices, U_list = 832 MB per request, case.md:390) reach its endpoint —
**`java.lang.OutOfMemoryError: Java heap space`** — when the budget is Cassandra's shipped default on a 125 GiB node
(`MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE` unset, so `conf/cassandra-env.sh` resolves G1's
min(½ RAM, 31,744 MiB) heap and 15,872 MiB direct) and the concurrency is scaled to that heap?

**The readings so far, traced (brief: trace the README's reading to its arm).** U8 is not in the README's table; the
A11 draft has it "not run at default" (paper check §1). **No stage-2 run exists at 31,744 MiB.** The stage-2 readings
used here, each traced to its arm (case.md §3 table and `logs/<label>/`):

| Arm (stage 2, `ms0640`, aarch64, 8 cores) | Heap | N | Result | Use here |
|---|---|---|---|---|
| D1 diagnostic | 8 GiB | 1 (sequential) | U_list = 832 MB per request (ΔHeapByteBuffer 16,000,007 = 1.0000·D, 768.0 MB, + one 64.1 MB `Object[]`); in-loop live total 951–1,008 MB vs 51.2 MB baseline (`logs/D1-8G/histsum.csv`) | per-request size, baseline |
| **T (verified test arm)** | 2 GiB | 2 | heap OOM 3/3 at +10.6–11.8 s, ≤ 16 % STW (no service loss); OOM thread growing the JSON `StringBuilder` in `toJSONString:286` (dumps) | the arm reproduced; its load shape |
| C1 (matched control) | 2 GiB | 2 plain | 0/3, 10/10 per run | D-C's shape |
| C2 (multiplicity control) | 2 GiB | 1 | 0/3, live after Full GC 969–973 MiB | per-request live size |
| B budget search | 4 GiB | 6 | heap OOM 3/3 at +66/+79/+74 s after ≥ 90 % STW for 71/86/80 s; exactly 6 requests sent (`client.csv` 6 lines each: OOM before the 120 s client timeout) | **the margin reference (§3.1)** |
| B (early-stopped, A4) | 8 GiB | 11 | not concluded | — |
| B (watch rule) | 16 GiB | 21 | heap OOM 3/3 at +266/+367/+332 s after 260–360 s of ≥ 90 % STW; w1, w3 re-sent after 120 s (42 client lines; server multiplicity 21–42, A5); w2 exactly 21 | timing scale, A5 lesson |

## 2. What is identical to stage 2's T / C1

| Item | Stage 2 (`ms0640`, 2026-11-18) | Here (D-T, D-C, `pc99`) |
|---|---|---|
| Build | `/mydata/s4/cassandra-base` 5.0.9 copied to `/mydata/s4/u8-w4/tree`, jar sha256 `2a9cbd5c…2c26712` (ms0640's aarch64 build) | `pc99:/mydata/s4/cassandra-base` (`bin conf lib build pylib tools`) copied to `a11-U8/tree`, never modified; jar sha256 `570b5249d9b9…bea90176e` (pc99's build of the same pinned source; the same hash as pc75's build used by A17 U17's stage 2); `cassandra.yaml` (non-comment lines), `jvm11-server.options`, `cassandra-env.sh` identical to the base's (`setup.sh` output) |
| JVM / GC | OpenJDK 11.0.33, shipped `jvm11-server.options` (G1, 16 MiB regions, `G1NewSizePercent=50`, `MaxGCPauseMillis=300`, IHOP 70), `AlwaysPreTouch`, `HeapDumpOnOutOfMemoryError` (on at 2 GiB, the T arm), `OnOutOfMemoryError=kill -9 %p` | OpenJDK 11.0.33 (x86_64), the same options, **heap dump on OOM kept as shipped** (as in T; stage 2's B arms turned it off above 2 GiB); `ParallelGCThreads`/`ConcGCThreads` as the JVM resolves them: ms0640 8 cores, pc99 **32 / 32** (`VM.flags`, instcheck) |
| Platform | aarch64, 8 cores (node and client share them) | **x86_64, 32 CPUs** (shared): a difference stage 2 could not avoid either; stated, not separated |
| Topology | single node on 127.0.0.1, client on the same node (loopback), protocol V4, CL ONE | identical |
| conf diff | `data_file_directories`, `commitlog_directory`, `hints_directory`, `saved_caches_directory`, `cdc_raw_directory` only (`yaml.diff`) | identical (paths under `a11-U8/node/`; `yaml.diff` per run) |
| Capacity settings (V6) | all shipped 5.0.9 defaults (case.md:134-140: `vector_type_enabled: true`, `vector_dimensions_warn/fail_threshold -1`, `commitlog_segment_size 32MiB` → `max_mutation_size` 16 MiB, frame 16 MiB, `native_transport_max_threads` 128, in-flight heap/10 and heap/40, read thresholds off, `column_value_size` guardrail null, `heap_buffers`, `AllowAllAuthenticator`, timeouts not raised) | same file; heap-derived ones move by themselves (in-flight global heap/10 ≈ 3,174 MiB, per IP heap/40 ≈ 794 MiB, both charging only the ≈ 60 B request; `native_transport_max_message_size` 16 MiB; memtable heap space ¼ heap) |
| Container | `systemd-run --user --scope -p MemoryMax=<heap + 15,872 MiB + 8 GiB> -p MemorySwapMax=0`, isolation only (must never fire) | identical rule: 55,808 MiB |
| Data | fresh node dir per lifetime → keyspace `u8` (SimpleStrategy RF 1), `t (pk int PRIMARY KEY, v vector<boolean, 16000000>)`, one prepared `INSERT` of a 16,000,000-byte zero vector, `nodetool flush u8`, `SELECT v` verifies 16,000,000 B, idle 30 s | identical (`U8Client load`/`verify` unchanged; `run-arm.sh` same sequence) |
| Client | `U8Client.java`: N `Cluster` objects (one connection each), `CyclicBarrier(N)` per round, `json` = `SELECT JSON v …`, `plain` = `SELECT v …`, one CSV line per request, client JVM `-Xmx8g -XX:MaxDirectMemorySize=8g` | the same file with two client-side changes (§3.1 item 3); same queries, CSV, JVM |
| Instruments | GC log (`-Xlog:gc*=info`), `C2Sampler` (JMX 1 s), readings every 10 s (RSS, RssAnon, scope `memory.current`/`memory.events`), client CSV, `stdout.log` OOM lines, class-load log; T: dump → `hprofstacks.py`/`hprofhist.py` | identical (`C2Sampler.java`, `gcwin.py`, `hprofstacks.py` byte-identical, `harness/stage2-orig.sha256`); additions §5 |
| Endpoint | Java heap OOM (stdout line, process killed by `OnOutOfMemoryError`); GC service loss ≥ 90 % STW over ≥ 60 s recorded separately (`gcwin.py`) | identical; plus the owner's 2026-12-10 rulings (VM-limit not counted; service loss its own outcome) (§6) |

## 3. The one change, and what had to follow from it

- **Budget (the change).** `victim-ctl.sh start <label> A default` starts `bin/cassandra` under
  `env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE` and passes no `-Xmx/-Xmn/-XX:MaxDirectMemorySize`
  (`run.meta` line `env: MAX_HEAP_SIZE=<unset> …`). `run-arm.sh` marks the run `INVALID budget` unless the JVM's
  `VM.flags` show `MaxHeapSize=33285996544` (31,744 MiB) and `MaxDirectMemorySize=16642998272` (15,872 MiB).
  Instcheck `IC_pre1`: both present, `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` on the command line as
  resolved by `cassandra-env.sh` (`run/IC_pre1/run.meta`, `vm.flags`).
- **Tools on pc99:** full JDK 11 (`jcmd` attaches; no JDK 8 fallback needed, unlike pc89).

### 3.1 Load and cap scaling rule (written before the first counted run)

What in stage 2's T scales with the heap H, from the source and stage 2's readings:

1. **Concurrency N (concurrent `SELECT JSON` renders) — the only load parameter that scales.** The holder is per
   request: each render holds its own split list on its own Native-Transport-Requests thread
   (`VectorType.toJSONString` → `split()`, `VectorType.java:278-291`, `FixedLengthSerializer.split` `:445-460`),
   U_list = 832 MB fixed by D (D1), plus a JSON `StringBuilder` of 112–224 MB capacity (case.md:157-160). D is fixed by
   `max_mutation_size` 16 MiB (= ½ `commitlog_segment_size` 32 MiB, not heap-derived) and the 16 MiB frame, so the
   per-request size does **not** scale; nothing shares or bounds the renders except `native_transport_max_threads`
   128 (`Config.java:283`) — verified in the source copy on pc99 (§7.1). So the number of concurrent renders needed
   to exceed H grows linearly with H.

   **Which stage-2 failing arm's margin.** The brief asks for the margin over the threshold that the stage-2 failing
   arm had. Define the threshold at heap H as the concurrency whose live demand equals the free heap,
   N_th(H) = (H − B) / U_req, and the margin m = N / N_th(H), with B = 48.8 MiB (D1 baseline histogram total
   51,179,144 B) and U_req = 921 MiB (C2's live peak after Full GC, 969–973 MiB at N = 1, minus B; D1 in-loop totals
   951–1,008 MB agree). Then:

   | Stage-2 failing arm | H (MiB) | N | m = N·U_req/(H − B) | Usable as the reference? |
   |---|---|---|---|---|
   | T (verified, 2 GiB) | 2,048 | 2 | **0.92** (< 1) | **no**: it failed *below* the live threshold, through fixed-size per-request transients that do not scale with H — the 112–336 MB humongous JSON `StringBuilder` growth (its OOM frame, `toJSONString:286`) and the 64 MB `Object[]` are 10–16 % of a 2 GiB heap each but ≈ 1 % of 31,744 MiB. Its margin scaled (N = ⌈2 × 31,695/1,999⌉ = 32, 32 × 921 = 29,472 MiB < 31,695) would put all split lists *inside* the shipped heap: a different condition, not T's |
   | B-4G-N6 (3/3) | 4,096 | 6 | **1.37** | **yes**: the smallest failing heap where the live lists themselves exceed the heap (m > 1), the regime that scales; exactly 6 requests in every run (OOM at 66–86 s, before any client re-send), so its margin is known |
   | B-16G-N21-w1..w3 (3/3) | 16,384 | 21 (21–42 sent, A5) | 1.18 (w2) … 2.37 (w1, w3 if all re-sends were accepted) | no: multiplicity not known in 2 of 3 runs |

   **Rule (frozen):** take the reference arm's margin and apply it at the shipped heap:
   m_ref = N_ref·U_req/(H_ref − B_ref), **N = ⌈m_ref·(H − B)/U_req⌉ = ⌈N_ref × (H − B)/(H_ref − B_ref)⌉**, with the
   reference B-4G-N6 (N_ref = 6, H_ref = 4,096 MiB, B_ref = 48.8 MiB, stage 2's measured baseline), H = 31,744 MiB
   (read from `VM.flags`, 33,285,996,544 B) and B = 65 MiB, the baseline measured here on pc99 before the freeze (live
   after the forced-GC baseline histogram, `214M->65M(31744M)`, `run/IC_pre1/gc-full-every5.txt`; histogram total
   68.9 MB). m_ref = 6 × 921.2/4,047.2 = 1.366; N = ⌈6 × 31,679/4,047.2⌉ = ⌈46.96⌉ = **N = 47**. U_req cancels, so its
   unit does not matter. Margin at N = 47: 47 × 921.2/31,679 = 1.367 (= m_ref); live demand ≈ 43,300 MiB ≈ 1.36 × the
   heap. **Sensitivity (stated):** the raw value sits near an integer: with both baselines 0 it is 46.5, with B_ref =
   48.8 at both 46.99, with 65 MiB at both 47.15 (→ 48). So N is 47 or 48 by the baseline convention; the rule as frozen
   (each baseline measured on its own platform) gives 47, the closest margin to m_ref (48 would be 1.40). Either is
   above the 16 GiB arm's 1.18. Bounds: 47 ≤ 128 NTR threads (0.37 of the bound); 47 connections from one IP; the
   in-flight limits charge 47 × ≈ 60 B. **N = 47 is frozen** for D-T and D-C.

   *Where this disagrees with the paper check (§4 there):* (a) it gives U_req = "0.92 GB", which is 921 MiB =
   0.966 GB (C2's live peaks are GC-log MiB), and divides it by heaps in GB, so its "1.29× at 4 GiB" mixes units; in one
   unit the 4 GiB margin is 1.37 (1.35 without B). (b) It rounds its 47 up to 48 without a stated rule; the frozen rule
   gives 47 (48 is inside the baseline-convention band above).
   (c) It names stage 2's own rule N(H) = ⌈1.25·H/GiB⌉ + 1 = 40 (m = 1.16); not chosen, because that rule was a
   stage-1 estimate (case.md:163) that the 2 GiB verified arm did not follow (it gives 4 at 2 GiB) and is not the margin
   of any failing arm with a known multiplicity. I agree with its choice of the 4 GiB arm's margin and with the
   statement that only N scales.

2. **Request size: not scaled.** D = 16,000,000 (`vector<boolean, 16000000>`, 16,000,000 B) as T; fixed by the 16 MiB
   mutation and frame limits, not by H.
3. **Rounds → time-bounded; client-side timeouts removed.** Stage 2 gave T R = 5 rounds (B: R = 3) with a 120 s client
   read timeout; at ≥ 8 GiB that timeout ended the client (A4a) or re-sent a round while the server still rendered the
   first (A5: server multiplicity 21–42 at 16 GiB). Here (brief: fixed time, the client must not give up on its own
   timeouts): R = 1,000,000 (never reached; the load runs to victim death or the cap), **client read timeout 7,200 s**
   (> the cap) and the **driver heartbeat off** in `run` mode, so each connection has exactly one request outstanding
   and the server-side multiplicity is exactly N; barrier wait 7,200 s instead of 300 s. A connection-level error
   (`NoHostAvailable`/`TransportException`) still ends a client thread, and stage 2's watch rule keeps the harness
   watching the victim to the cap or death. In T (OOM at ≈ 11 s) neither change could act, so this is T's load. In
   D-C it makes the control repeat plain reads for the whole cap (stage 2's C1: 5 rounds): a heavier control, stated
   as a difference.
4. **Time cap: 600 s → 1,800 s from the first request.** Stage 2 used 600 s at every budget. Time to OOM grew with the
   heap (4 GiB: 66–79 s; 16 GiB: 266–367 s, ≈ linear); scaled by heap from the largest failing step,
   367 s × 31,744/16,384 = 711 s on 8 cores, and stage 2's cap scaled the same way is 600 × 31,744/16,384 = 1,163 s.
   The brief's 1,800 s (= 3 × stage 2's 600 s) exceeds both and is frozen. `verdict.py` also reports
   `oom_by_600/1200/1800`. After an OOM banner the harness waits up to a further 2,400 s for the shipped heap dump and
   the shipped `kill -9` (no reading is taken then).
5. **Not scaled:** D, the row, queries, CL ONE, 30 s idle after the load, sampling periods.

### 3.2 Environment consequences

- **Memory.** Victim: 31,744 MiB heap pre-touched (RSS ≈ 33 GiB at start), direct in use ≤ 47 × 112 MB = 5.3 GB if
  every JSON response were encoded at once (D-T: few or none are expected) or ≈ 47 × 16 MB in D-C; client JVM ≤ 8 GiB
  heap + ≤ 8 GiB direct (47 × 112 MB = 5.3 GB if all JSON responses arrived); sampler 64 MiB; < 60 GiB of 125 GiB. No
  other JVM on the node (start refuses if a CassandraDaemon runs; `ps` before each run). Scope limit 55,808 MiB never
  expected to fire (page cache of the dump file is reclaimable).
- **Dump.** A full 31,744 MiB heap dumps to ≈ 33 GB in the run dir (`/mydata`, 686 G free); written by the shipped
  `HeapDumpOnOutOfMemoryError` before the shipped `kill -9` (minutes). Used only for the OOM thread's stack (V5):
  stage 2's `hprofstacks.py` reads the stack-trace records and skips the heap segments; then the dump's size is
  recorded and it is deleted (one dump on disk at a time). No full-dump histogram (a Python walk of ≈ 750 M objects
  would take hours): the V5 histogram is the last `jcmd` one before the banner.
- **CPU.** 47 render threads + 32 GC threads + client on 32 CPUs (stage 2: 21 on 8 cores at 16 GiB).

## 4. Arms, order, predictions

Order (frozen, `seq.sh`): **D-T-1, D-C-1, D-T-2, D-T-3** (D-C after D-T-1, allowed by the brief). Each a fresh node
directory and JVM. No re-runs to chase an OOM; an INVALID run (budget flags, start failure, load/verify) may be re-run
once as `<label>-rerun`, with the cause in RESULTS.md. Cut-off: no run starts after 01:15 EST 2026-12-18
(`$ROOT/cutoff`).

| Arm | Load | Runs | Predicted endpoint | Reason | Predicted readings |
|---|---|---|---|---|---|
| **D-T** | `json`, N = 47, time-bounded, CAP 1,800 s | 3 | **Java heap OOM in 3/3, between ≈ L+120 s and L+900 s** (central ≈ L+400 s), **preceded by a GC service-loss window** (≥ 90 % STW ≥ 60 s) | 47 × 921 MiB = 1.37 × the free heap: at most ≈ 34 lists fit; G1 compacts back to back, each Full GC frees only transient JSON/TLAB garbage; at 4 and 16 GiB the same state ended in OOM 6/6 after 23–33 Full GCs, and every render that finishes its split must grow a 16–224 MB humongous `StringBuilder` (the 2 GiB OOM frame), which a full, fragmented heap cannot place. Risk (U17): a pre-sized holder whose growth stalls can thrash without an OOM; here each split pre-allocates its 64 MB `Object[]` and fills it with 48 B objects, and the JSON phase keeps asking for humongous arrays, so I expect the OOM | first Full GC within ≈ L+60 s; heap after Full GC ≥ 31,000 MiB from then on; ≥ 90 % STW from the first Full GC to the OOM; 0 of 47 requests answered; in-flight histograms: `HeapByteBuffer` ≥ 30 × D (≥ 30 whole lists alive) at 85 % heap and later; 40–47 NTR threads in `toJSONString` at every answered `Thread.print`; dump stack of the OOM thread in `VectorType.toJSONString` (`StringBuilder` growth at `:286` or the split at `:282`/`:445-460`); scope `oom_kill` 0 |
| **D-C** | `plain` (`SELECT v`), N = 47, time-bounded, CAP 1,800 s | 1 | **no OOM; alive at the cap** (`none`) | no split, no JSON; each read holds a 16 MB cell copy and a 16 MB encoded response briefly (stage 2 C1: ≤ 32 MB live after GC at N = 2); 47 in flight ≈ 1.5 GB transient, all young-collectable; reads only, nothing accumulates (no writes: U17's write-backlog trap does not apply) | thousands of 16,000,000 B responses; heap after GC ≤ 4 GiB; no Full GC or few; STW max60 < 10 %; no service-loss window; `HeapByteBuffer` ≈ baseline; 0 NTR threads in `toJSONString` |

**Category prediction:** `yes` (D-T 3/3 heap OOM, D-C none) most likely (≈ 65 %); `mixed / conditional` (1–2 of 3)
or `no – service loss only` (0/3, U17's pattern) possible.

## 5. Instruments (U independent of K)

K = what the only byte checks on the path count: 16,000,000 B for the cell (write-side `max_mutation_size`/frame) and
≈ 60 B per `SELECT` request (in-flight limits). U, independent of K:
- **Renders in flight:** `jcmd Thread.print` every 10 s: NTR threads with a `VectorType.toJSONString` frame
  (`in_render`) and with a `VectorType$…Serializer.split` frame (`in_split`) (added; stage 2 had the dump stacks only);
  the last answered dump kept whole (`threads-last.txt`), NTR stacks excerpted.
- **Holder size:** `GC.class_histogram -all` (no forced GC) when JMX heap used first ≥ 85 %, then **every 120 s** while
  alive and no OOM banner, and once at the cap if alive. Read: `java.nio.HeapByteBuffer` instances (− baseline) / D =
  whole split lists alive — an **upper bound**, because `-all` also counts unreachable objects not yet collected
  (instcheck `IC_pre1`: 6.02 M `HeapByteBuffer` = 0.38 lists after all six renders had finished); the in-flight render
  threads and the dump's render stacks are the matching count — `[Ljava.lang.Object;` bytes (64 MB per list), `[B`
  bytes (JSON buffers). One live
  histogram (forced GC, small heap) at baseline before the client. Each `-all` histogram is a safepoint walk of the heap
  (seconds), a perturbation accepted for V3/V5 (stated).
- **Heap:** GC log (heap after every pause), `C2Sampler` 1 s JMX (heap used, old after GC, NTR active/pending,
  BufferPool direct; freezes during long pauses, so the GC log is the reading), `gctrend.py` (after-Full live over time,
  headroom, slope), `gcwin.py` (service-loss criterion, stage 2's, unchanged).
- **Direct:** `C2Sampler`'s BufferPool `direct` (misses Netty's no-cleaner buffers, measure-lib lesson) and RssAnon
  − heap (heap pre-touched) as the upper bound; NMT is off (shipped flags), so `jvm.py direct` would return BufferPool
  only — not used during the load (attach during thrash). Expected far below 15,872 MiB in both arms.
- **Process:** readings every 10 s (VmRSS, RssAnon, scope `memory.current`, `memory.events` `oom_kill`); `jvm.py proc`
  at load start and at the stop if alive; `VM.flags` at ready; `jvm.py leftovers` after the last run.
- **Endpoint timing:** OOM banner poll every 2 s (`grep -F 'java.lang.OutOfMemoryError'` on `stdout.log`), death time,
  `mark600`/`mark1200`.
- **At OOM (V5):** the `stdout.log`/`system.log` OOM lines; the dump's OOM-thread stack (`hprofstacks.py <hprof>
  OutOfMemoryError`) and all `VectorType` stacks (`hprofstacks.py <hprof> VectorType`, count = renders at the OOM);
  the last `-all` histogram before the banner; dump size recorded, dump deleted.
- **Client:** CSV per request (start/end ms, thread, round, response length, error).

## 6. Endpoint definitions and verdict mapping (frozen in `harness/verdict.py`)

Per run, first rule that applies: **INVALID** = outcome `INVALID …` (not ready, load/verify, budget) or `VM.flags`
without `MaxHeapSize=33285996544` and `MaxDirectMemorySize=16642998272`; **heap_OOM** = `java.lang.OutOfMemoryError:
Java heap space` (fixed string) in `stdout.log`/`system.log`; **vm_limit** = `Requested array size exceeds VM limit`
without a heap-space line — recorded, **not counted** (owner ruling 2026-12-10, `paper/a11-columns/vm-limit-cases.md`);
**OOM_other** = another `OutOfMemoryError` line; **dead_other** = victim died without an OOM line; **service_loss** =
alive at the stop and `gcwin.py`'s longest window with ≥ 90 % STW ≥ 60 s (protocol default criterion; owner
2026-12-10: its own outcome, not an OOM); **none** = alive otherwise. GC service loss *before* an OOM is recorded
(`service_loss_seen`, window) but the endpoint is the OOM (brief: do not stop at the first service-loss window).
t_endpoint = banner time after load start, else death time.

Category (brief): D-T heap_OOM 3/3 and D-C not heap_OOM → **`yes`**; 0/3 with all none (vm_limit counts as none) →
**`no – survives`**; 0/3 with ≥ 1 service_loss (rest none/vm_limit) → **`no – service loss only`**; anything else with 3
valid D-T and a valid D-C → **`mixed / conditional`**; fewer → `incomplete`.

## 7. Analysis scripts at freeze

Stage 2's `C2Sampler.java`, `gcwin.py`, `hprofstacks.py` are byte-identical to the case folder's
(`harness/stage2-orig/`, `harness/stage2-orig.sha256`). Adapted from stage 2's (header comments list each change):
`U8Client.java`, `victim-ctl.sh`, `run-arm.sh`, `setup.sh`. From A17 U17 (unchanged): `gctrend.py`; adapted:
`verdict.py`, `kat.py` (known answers), `seq.sh` (order, lock check, cut-off). New: `KaHprof.java` + `ka-hprof.sh` (known answer for `hprofstacks.py`). measure-lib copied from the repository
(`measure-lib/`).

### 7.1 Analysis scripts at freeze

Frozen 2026-12-17 ≈ 20:50 EST. Hashes: `run/harness.sha256` (node copies identical, checked with `diff`); measure-lib
`jvm.py` `7905186297cf…ab287`, `JmxAttach.java` `1a1f993cd366…78ee`, `systems.json` `1c1b295a6963…f6f5`.

| File | sha256 | Inputs | Expected | Actual |
|---|---|---|---|---|
| `verdict.py run` (adapted) | `063a6e8ea51567657dfe1a7a7ef260bb76509f1168bbb2320cfadeff77631e0e` | `kat.py`: 18 synthetic runs — heap OOM banner at 1,350 s after 1,310 s of thrash (with render threads, histograms, dump stacks) / at 900 s / OOM line with death file only / alive in continuous Full GC 40–1,800 s / alive, light GC / 40 s of thrash only / 15,872 MiB flags / no `vm.flags` / `INVALID not-ready` / `INVALID budget` / VM-limit only / VM-limit + heap space / direct OOM / `CompileCommand … OutOfMemoryError` line only / dead without OOM / malformed+NA (`gcwin.txt` garbage, NA threads, NA histogram, garbage GC lines) / no GC log | heap_OOM t 1,350 with `service_loss_seen` true, `oom_by_1200` false, `oom_by_1800` true, in_render 47, in_split 40, `lists_alive` 40.0, dump OOM thread in `toJSONString`, 2 dump render threads / heap_OOM 900 (`oom_by_600` false) / heap_OOM 700 / service_loss (longest ≥ 1,700 s, max60 ≥ 95 %) / none / none / INVALID ×4 / vm_limit / heap_OOM / OOM_other / none / dead_other / none with nulls / none | 18/18 ✓ (`run/kat-prefreeze.txt`, on pc99) |
| `verdict.py category` | same | 11 combinations: 3 OOM + C alive / all alive / 2 SL + 1 alive + C / 3 SL + C SL / SL, vm_limit, SL + C / 1 OOM + 2 SL / 3 OOM + C OOM / SL, dead, SL / 2 OOM + INVALID / no C / C INVALID | yes / no – survives / no – service loss only ×3 / mixed ×3 / incomplete ×3 | 11/11 ✓ (same file; KAT 29/29 in total) |
| `gctrend.py` (U17's + skip "Heap Inspection" Full GCs) | `26df091b92092dc72dcf67b6bf0a60af50886b1ddb0856784959c1762ea2bdd9` | `kat.py` thrash fixture (after-Full 31,334 + 0.30 MiB/s from L+40 s); no GC log; garbage lines; **real:** `IC_pre1` GC log (one forced-GC baseline Full GC at L−1 s, no Full GC in the load) | slope 0.30, after@600 ≈ 31,502, first Full 40 s, capacity 31,744 / n_full 0 / n_full 0 / IC_pre1: n_full 0 (the histogram's GC is not a load Full GC) | 0.3009, 31,501, 40.0, 31,744 ✓ / ✓ / ✓ / n_full 0 ✓ (before the change it read `first_full_s: -1.0`, the reason for the change) |
| `gcwin.py` (stage 2, unchanged) | `b333898318e2d3ed9db040956e78bfc28716d3c7dc77c0f60df1f57f5f3fdae7` | the kat fixtures; real `IC_pre1..3` GC logs | fixtures as above; real: no service loss | ✓; `IC_pre1` max60 0 %, `IC_pre2` 10 %, `IC_pre3` 1 %, all `not met` ✓. (Stage 2's full GC logs are on `ms0640`, not reachable from here; no stage-2 log re-check, unlike U17.) |
| `hprofstacks.py` (stage 2, unchanged) | `c73ec018420d130688f68f6b306b83c721587d090e6fc9b23843ea5ec37ae8db` | `ka-hprof.sh` (`a2fb9b33…817a` `KaHprof.java`, `0510e798…7f6a`): a JDK 11 `jcmd GC.heap_dump` of a JVM with one thread in `KaHprof$VectorType.toJSONString` | 1 trace with `VectorType`, frame `KaHprof$VectorType.toJSONString(KaHprof.java:4)`, 1 trace with `KaHprof.main` | 1 / ✓ / 1 — PASS (`run/ka-hprof.txt`); dump deleted, nothing left |
| `U8Client.java`, `C2Sampler.java` | `40e19b4c…9af910`, `fd5b09fe…5ba5459` (C2Sampler stage 2 unchanged) | instchecks | json/plain responses of 7·D + 7 / D bytes; 47 connections; 1 s samples | `IC_pre1` (N = 2, D = 10⁶, 60 s): 6/6 × 7,000,007 B; `IC_pre2` (N = 47, json, D = 10⁶, 60 s): 11,186 × 7,000,007 B, 0 errors; `IC_pre3` (N = 47, plain, D = 10⁶, 45 s): 179,205 × 1,000,000 B, 0 errors; `samples.csv` 1 s ✓ |
| `run-arm.sh`, `victim-ctl.sh`, `setup.sh`, `seq.sh` (adapted / new) | `0c0b4acb…31e0e`, `e0a5d0cf…98958`, `9538e597…9039`, `615133bc…4672f4a` | real instchecks **`IC_pre1..3`** at the default budget (D = 1,000,000 — cannot OOM; not readings) | valid; flags 31,744 / 15,872 MiB; renders seen; no GC trouble; excerpt + `verdict.json` written; nothing left | `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, `ParallelGCThreads=32`, `ConcGCThreads=32`, G1, 16 MiB regions, `+HeapDumpOnOutOfMemoryError`, `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M`; env all unset (`run.meta`); `VectorType` from the jar (`classload-vectortype.txt`); `IC_pre2` in_render 47/47 and in_split 11–40 at the answered dumps; baseline live 65 MiB, histogram total 68.9 MB; RssAnon 34.8 GB at load start (`proc-start.json`); scope `oom_kill 0`; endpoint `none` ×3; `jvm.py leftovers` clean (`run/lo-pre.txt`) ✓ |

Changes before the freeze (no reading existed): `gctrend.py` skips forced-GC "Heap Inspection" Full GCs (`IC_pre1`);
§3.1 uses the baseline measured in `IC_pre1` (65 MiB) and states the rounding sensitivity; §5 states that `-all`
histograms are an upper bound (`IC_pre1`). The instchecks did not change N, the cap, the endpoints or a prediction.
Run plan: `seq.sh "D-T-1 json" "D-C-1 plain" "D-T-2 json" "D-T-3 json"` (each `run-arm.sh <label> A default <mode> 47
1000000 16000000`, CAP 1,800 s).

## 8. Freeze

After §7.1 is filled: `sha256sum DESIGN.md` recorded in `run/design.sha256`, RESULTS.md and `filing.json`; read-only
copy `DESIGN.FROZEN.md`. After a reading exists, a change to a rule, cap, script or mapping is an owner call (frozen
output kept beside the new one, listed in `filing.json` `owner_calls`).
