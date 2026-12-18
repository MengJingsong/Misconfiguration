# U8 at the shipped default heap (A11 batch B, W1) — results

| Field | Value |
|---|---|
| Case | U8 — `SELECT JSON` splits one `vector<boolean, 16,000,000>` cell into 16 M `HeapByteBuffer` slices (832 MB per request) ([case file](../../cases/vector_dimensions--select-json-element-slices/vector_dimensions--select-json-element-slices.md)) |
| Node, date | `pc99` (`node4.jason92-326665`, x86_64, 32 CPUs, 125 GiB), 2026-12-17 20:27–22:16 EST; lock `jingsong-a11 U8` checked before every run (`seq.sh`, `victim-ctl.sh start`) |
| Budget resolved | **31,744 MiB heap / 15,872 MiB direct**: `VM.flags` `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, G1, 16 MiB regions, `ParallelGCThreads=32`, `ConcGCThreads=32`, `+HeapDumpOnOutOfMemoryError`; command line `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` from `cassandra-env.sh`; env `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE` unset (`run/D-T-1/vm.flags`, `run/D-T-1/run.meta`; same in every run) |
| Load (frozen) | N = 47 concurrent `SELECT JSON` (= ⌈6 × (31,744 − 65)/(4,096 − 48.8)⌉, stage 2's 4 GiB failing arm's margin 1.37 at the shipped heap; DESIGN §3.1), time-bounded, cap 1,800 s, no client-side timeout |
| D-T | **3/3 heap OOM** (`java.lang.OutOfMemoryError: Java heap space`), banner seen by the harness at L+479 / 457 / 490 s (upper bounds; thrown at ≈ L+309 / ≤ 342 / 413 s by the GC log and the dump timer, §1.1), each after **GC service loss** (≥ 90 % stop-the-world for 329 / 468 / 492 s from ≈ L+15 s) |
| D-C | **0/1** (plain `SELECT v`, N = 47, 1,800 s: 169,341 × 16,000,000 B responses, 0 errors, no Full GC, STW ≤ 2 % in any 60 s) |
| Category (frozen mapping) | **`yes`** (`run/category.json`: D-T heap_OOM ×3, D-C none) |
| Frozen design sha256 | `845f9f2a3387557b5be542af246a062f63ac6c17a48a0e905f8cc811e4f7fee4` ([`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), `run/design.sha256`) |
| Full logs | `pc99:/mydata/jingsong-oom/a11-U8/runs/<label>/` (GC logs, system/debug logs, stdout, client CSV, full histograms, last `Thread.print`; gzipped), 46 MB in all |

## 1. Runs

Order as frozen: D-T-1, D-C-1, D-T-2, D-T-3 (`run/seq.log`). Every run: fresh node directory and JVM, `yaml.diff` = the
five directories only, `VectorType` loaded from the jar (`classload-vectortype.txt`), scope `memory.events` `oom_kill 0`,
load = one 16,000,000 B row verified (`load.out`), 30 s idle. L = first request.

| Run | L (EST) | Load | Endpoint (`verdict.json`) | Responses | GC (`gcwin` / `gctrend`) | Holder readings |
|---|---|---|---|---|---|---|
| D-T-1 | 20:50:36 | `json`, N = 47 | **heap_OOM**; banner seen L+479 s (thrown ≈ L+309 s, `oomtime.json`); shipped dump 45.2 GB in 426 s, then the shipped `kill -9`, dead at L+805 s | 0 of 47 answered; 47 `TransportException: Connection has been closed` at L+807 s (at death; no client give-up before) | first Full GC L+15.1 s; 121 Full GCs (mean 2.93 s); after-Full live 31,454 MiB at L+37 s → 31,708 of 31,744 MiB (headroom 36 MiB); STW max60 100 %, ≥ 90 % window 329 s (to the dump) | `HeapByteBuffer` 567.9 M (L+19 s) / 572.9 M (L+143 s) = 35.5 / 35.8 lists (27.3 / 27.5 GB) + `Object[]` 3.02 GB (= 47 × 64 MB arrays); 47/47 NTR in `toJSONString`, 44–45 in `split`, at every answered `Thread.print`; dump: 47 threads in `VectorType` (42 in `HeapByteBuffer.duplicate` ← `slice` ← `split`, 2 in `split:450`, 3 in the append loop `:283`); **OOM thread: a serialization thread** (`ObjectStreamClass` ← `Class.getDeclaredMethod`, RMI/JMX, most likely the sampler's connection) |
| D-C-1 | 21:06:59 | `plain`, N = 47 | **none**; alive at the 1,800 s cap | **169,341 × 16,000,000 B**, 0 errors (≈ 94 per s) | 1,975 pauses, 0 Full GCs in the load (1 = the baseline histogram's); heap after any young GC ≤ 1,895 MiB; STW max60 2 %; no service-loss window | `HeapByteBuffer` 9,853 at the cap (≈ baseline 647; 0 lists); 0 NTR in `toJSONString` at every sample |
| D-T-2 | 21:39:05 | `json`, N = 47 | **heap_OOM**; banner L+457 s (thrown ≤ L+342 s); dump 43.5 GB in 508 s; dead L+849 s | 0 of 47; 47 connection closed at death | first Full L+13.4 s; 141 Full (2.92 s); 31,708 MiB, headroom 36 MiB; max60 100 %, window 468 s | 35.6 / 36.0 / 34.5 lists at L+10 / 143 / 265 s; 47/47 in render; dump: 40 threads in `VectorType` (30 in `duplicate`, 9 in `split:450`, 1 in `BooleanType.toJSONString`); **OOM thread: commit-log sync thread** (`ArrayList.grow` ← `Formatter` ← `String.format` ← `AbstractCommitLogService$SyncRunnable.maybeLogFlushLag`) |
| D-T-3 | 21:56:09 | `json`, N = 47 | **heap_OOM**; banner L+490 s (thrown ≈ L+413 s); dump 44.8 GB in 491 s; dead L+910 s | 0 of 47; 47 connection closed at death | first Full L+14.2 s; 149 Full (2.93 s); 31,708 MiB, headroom 36 MiB; max60 100 %, window 492 s | 35.7 / 35.9 / 36.0 / 35.5 lists at L+11 / 131 / 266 / 395 s; 47/47 in render; dump: 43 threads in `VectorType`; **OOM thread: a render thread**, `HeapByteBuffer.duplicate` ← `ByteBufferAccessor.slice:111` ← `VectorType$FixedLengthSerializer.split:452` ← `VectorType.toJSONString:282` ← `Selection.rowToJson:339` ← `SelectStatement.process:1014` |

Sources: `run/<label>/outcome`, `verdict.json`, `gcwin.txt`, `gctrend.txt`, `gc-full-every5.txt`, `gc-pauses-tail.txt`,
`histsum.csv`, `histo-*.top45.txt`, `threads.csv`, `threads-last-ntr.txt`, `hprofstacks.txt`, `hprofstacks-oom.txt`,
`hprof.deleted`, `oom-excerpt.txt`, `client-excerpt.csv`, `readings.csv`, `proc-start.json`, `memory.events`,
`oomtime.json`; category `run/category.json`. "Lists" = (`HeapByteBuffer` instances − 647 at baseline) / D from
`-all` histograms, an upper bound (they include unreachable objects; DESIGN §5). Every D-T stdout ends
`java.lang.OutOfMemoryError: Java heap space` / `Dumping heap to …` / `Heap dump file created […]` /
`-XX:OnOutOfMemoryError="kill -9 %p"`; no `Requested array size exceeds VM limit` line in any run (no `vmlimit.txt`).

**Direct memory.** The JMX BufferPool `direct` reading stayed ≤ 49.7 MB in every run (`samples-every10s.csv`; the sampler
stops answering once the heap is full in D-T, as in stage 2), and RssAnon minus the pre-touched 33.29 GB heap was
≤ 1.9 GB in D-T (`readings.csv`, 35.1 GB) — far below the 16.64 GB direct limit. The endpoint is the heap, as in stage 2.

### 1.1 When the OOM was thrown (supplementary; added after the readings, not part of the frozen mapping)

In all three D-T runs the harness's 2 s banner poll was blocked by a pending `GC.class_histogram -all` (timeout 180 s)
when the OOM came (`runs-<label>.log`: the histogram started at L+266 / 265 / 395 s and returned at L+477 / 455 / 488 s),
so the frozen `t_endpoint_s` (479 / 457 / 490 s) is an upper bound. `harness/oomtime.py` (written after the readings;
sha256 `978e4655…6a0a3`) reads the GC log's safepoint gap and the JVM's own "Heap dump file created … in S secs":
thrown ≈ **L+309 s** (D-T-1: pauses resume at L+735.0 s after the dump, 735.0 − 425.9), **≤ L+342 s** (D-T-2: no pause
after the dump; from the death time, an upper bound), ≈ **L+413 s** (D-T-3: 904.2 − 491.3). Either way every OOM came
before 600 s (`oom_by_600` true ×3). Neither the endpoint nor the category depends on this.

The histogram was pending at the OOM in 3/3. A `-all` histogram allocates no Java heap and forces no GC; stage 2's 4 and
16 GiB runs, which took no histograms, ended in the same OOM 6/6 after the same kind of thrash. The two are not
separated here (no D-T run without histograms).

## 2. V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 Repetition (heap OOM ≥ 3 runs) | **yes** — 3/3 `java.lang.OutOfMemoryError: Java heap space`, process killed by the shipped `OnOutOfMemoryError` | D-T-1..3 `verdict.json`, `oom-excerpt.txt` |
| V2 Matched control (single) | **yes** — D-C-1 (same build, row, N = 47, budget, cap; `SELECT v` instead of `SELECT JSON`): no OOM, 169,341 full responses, no Full GC | D-C-1 `verdict.json`, `gcwin.txt`, `client-excerpt.csv` |
| V3 Measurement (U independent of K) | yes: in-flight `-all` histograms 552–576 M `HeapByteBuffer` (26.5–27.6 GB, ≈ 34.5–36 whole split lists) + 2.89–3.02 GB of `Object[]` (≤ 47 × 64 MB) = 29.4–30.7 GB of the 31.8–33.0 GB histogram total (≥ 92 %), against K = 16,000,000 B per cell (the only byte check, `max_mutation_size`/frame) and ≈ 60 B per request (in-flight limits); 47/47 NTR threads in `VectorType.toJSONString` for the whole load | `histsum.csv`, `histo-*.top45.txt`, `threads.csv` |
| V5 Initiating failure | yes for the endpoint and the holder: the OOM banner; the dump's thread stacks at the OOM (40–47 request threads inside `VectorType.toJSONString`/`split`); the last histogram before the OOM (34.5–35.8 lists). The thread that received the first `OutOfMemoryError` was a render thread in `split` in D-T-3 only; in D-T-1 a serialization (RMI/JMX) thread and in D-T-2 the commit-log sync thread got it — at a full heap any allocating thread can be the one refused; the heap was held by the renders | `hprofstacks-oom.txt`, `hprofstacks.txt`, `histsum.csv`, `oom-excerpt.txt` |
| V6 Default constraints | yes: `yaml.diff` = directories only; no capacity setting changed; heap/direct resolved by the shipped `cassandra-env.sh`; `vector_dimensions_*` −1, `max_mutation_size` 16 MiB, `native_transport_max_threads` 128 checked in pc99's source copy (DESIGN §7.1) | `yaml.diff`, `vm.flags`, `run.meta` |
| V7 Acceptable budget | yes: the shipped default itself (31,744 MiB / 15,872 MiB on a 125 GiB node) | `vm.flags` |

Predictions (DESIGN §4) vs readings: D-T OOM 3/3 between L+120 and L+900 s — met (thrown ≈ L+309–413 s); service loss
first — met (window 329–492 s from ≈ L+15 s); first Full GC within L+60 s — met (13–15 s); ≥ 30 lists alive — met
(35.5–36.0); 40–47 threads in `toJSONString` — met (47 in `Thread.print`; 40–47 in the dumps); OOM-thread stack in
`toJSONString` — **1/3 only** (above). D-C: none, heap after GC ≤ 4 GiB (1,895 MiB), no service loss — met.

## 3. What differs from stage 2's readings at the lower budgets

| Budget (stage 2 on `ms0640`, aarch64, 8 cores; here `pc99`, x86_64, 32 CPUs) | N | Lists held at the OOM | Service loss before the OOM | OOM after first request |
|---|---|---|---|---|
| 2 GiB (T, verified) | 2 | 2 (dumps: 32,000,660 `HeapByteBuffer`) | none (≤ 16 % STW) | 10.6–11.8 s, in `StringBuilder` growth (`toJSONString:286`) |
| 4 GiB (B) | 6 | — (no dump) | 71–86 s | 66–79 s |
| 16 GiB (B, watch rule) | 21 (21–42 sent) | — | 260–360 s | 266–367 s |
| **31,744 MiB (here)** | **47 (exactly)** | **≈ 35.5** (histogram), 40–47 renders in the dump | **329–492 s** | **≈ 309–413 s** (banner ≤ 457–490 s) |

- The holder is the same: `toJSONString` → `split()`; at 31,744 MiB every one of the 47 splits had allocated its
  64 MB `Object[]` and ≈ 35.5 lists' worth of 48 B slices filled the heap within ≈ 20 s; nothing completed. At 2 GiB the
  OOM came from the JSON buffer's humongous growth with no thrash; at the shipped heap, as at 4 and 16 GiB, it came
  after minutes of back-to-back Full GCs (each ≈ 2.9 s here, 9.9 s at 16 GiB on ms0640), and the first thread refused
  was not always a render (V5 row).
- The time to the OOM did not grow in proportion to the heap from 16 GiB (≈ 1.9× the heap, ≈ 1–1.2× the time), on a
  node with 4× the CPUs; platform and budget are not separated.
- Stage 2's 16 GiB multiplicity was uncertain (A5: client re-sends after 120 s timeouts); here the client never timed out
  or re-sent (no client line before the victim's death), so the server held exactly 47 renders.
- The control here is heavier than stage 2's C1 (1,800 s of continuous reads, 169,341 responses, vs 10 per run) and
  still showed no accumulation.

## 4. Lessons

1. A `jcmd … -all` histogram issued during GC thrash can stay pending until its timeout, and a harness that polls the
   OOM banner in the same loop then reads the endpoint late (here by 77–170 s). Poll the banner (and death) in a
   separate loop, or bound the histogram by a shorter timeout; keep the JVM's own dump timer and GC-log gap as a
   cross-check.
2. At a full heap the first `OutOfMemoryError` can go to any allocating thread (here a JMX serialization thread and the
   commit-log sync thread in 2 of 3 runs). V5 for the holder must rest on the histogram and the request threads'
   stacks in the dump, not on the throwing thread alone.
3. The shipped `HeapDumpOnOutOfMemoryError` on a full 31,744 MiB heap writes 43.5–45.2 GB in 426–508 s before the
   shipped `kill -9`; the node is gone ≈ 7–9 min after the OOM. Budget the disk and the time; `hprofstacks.py` reads
   the stacks of such a dump in ≈ 1.5 min (it skips the heap segments).
4. Removing the client's own timeouts (client read timeout > cap, heartbeat off) kept the multiplicity exact; stage 2's
   A4/A5 defects did not recur.
5. The scaling rule's raw value sat at 46.96 — its rounding depends on the baseline convention (47 or 48). Write the
   baseline convention into the rule before the first run (done in DESIGN §3.1).

## 5. Files

`DESIGN.FROZEN.md` (frozen design), `DESIGN.md` (identical), `filing.json`; `harness/` (every script used; header
comments list the changes from stage 2; `stage2-orig/` + `stage2-orig.sha256` = stage 2's files; `oomtime.py` added after
the readings, §1.1); `measure-lib/` (unchanged copy of `experiments/measure-lib/`: `jvm.py`, `JmxAttach.java`,
`systems.json`); `run/` (`design.sha256`, `harness.sha256` at freeze, `kat-prefreeze.txt` KAT 29/29, `ka-hprof.txt`,
instchecks `IC_pre1..3/`, per-run excerpts `D-T-1..3/`, `D-C-1/`, `seq.log`, `category.json`, `lo-pre.txt`,
`leftovers-final.txt`).

**Left on the node:** `pc99:/mydata/jingsong-oom/a11-U8/` (46 MB: `runs/` logs gzipped, `out/`, `harness/`,
`measure-lib/`, `conf-pristine/`, `cls/`); distribution copy, node data, commit logs, SSTables and all three dumps
deleted; nothing running (`run/leftovers-final.txt`: no processes, no listening ports). `/mydata/s4/cassandra-base`
unchanged (jar sha256 `570b5249…bea90176e`); the node lock was not touched.
