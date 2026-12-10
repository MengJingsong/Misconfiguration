# B19 at the shipped default heap (A17, W1) — results

| Field | Value |
|---|---|
| Case | **B19** (OC-533), verified test arm **T2**: one 22-byte v4 LZ4 frame declaring L = 2,040,109,465 B — [case file](../../cases/native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed/native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed.md) |
| Node | `pc89` (`node2.jason92-330682`, x86_64, 32 cores, 125.8 GiB, kernel 5.15.0-203), JDK 11.0.33.1 (JRE) — [`run/srcdiff-env.txt`](run/srcdiff-env.txt) |
| Date | 2026-12-09, 23:48–23:54 EST (runs); lock `jingsong-a17 B19` |
| Budget resolved | heap **31,744 MiB** (`MaxHeapSize=33285996544`, `InitialHeapSize` same), direct **15,872 MiB** (`MaxDirectMemorySize=16642998272`), G1, 16 MiB regions — every run's [`V-flags.txt`](run/D-T-1/V-flags.txt); no `-Xmx` from the harness ([`V-cmdline.txt`](run/D-T-1/V-cmdline.txt): `-Xms31744M -Xmx31744M` from `cassandra-env.sh`) |
| D-T | **0/3 heap OOM** — node alive 3/3, "no OOM within 30 s" |
| D-C | 0/1 (alive) |
| Category | **no – survives** ([`run/category.json`](run/category.json)) |
| Frozen design | [`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), sha256 of `DESIGN.md` at freeze `b5a80391de89f5cdcecb759bdba5b5e5cb02a7184297b0abe7dcaea286d85b81` ([`run/design.sha256`](run/design.sha256)) |

Full run data: `pc89:/mydata/jingsong-oom/a17-B19/runs/<arm>/` (incl. `V-logs/{system,debug,gc,stdout}.log`,
`histo-end.txt`). Excerpts here in [`run/<arm>/`](run/); driver log [`run/batch.log`](run/batch.log).

## Per-run results

Order as frozen: D-T-1, D-C-1, D-T-2, D-T-3 (D-C after D-T-1). Every run from a regenerated node with the
100,000-row template ([`run/template.log`](run/template.log)); one Cassandra JVM at a time. Times relative to the
first frame (`FLOOD_START`). Readings from [`verdict.json`](run/D-T-1/verdict.json) per run (frozen `verdict.py`),
`samples.csv` (500 ms JMX), `gc-pauses.txt`, `histo-end-top40.txt`, `debug-lz4-excerpt.txt`, `cg.csv`.

| Run | Frames | Server reply | Endpoint (`verdict.py`) | Old gen before → ≤ 0.5 s after the frame (MiB) | Heap used max (MiB) | K | Post-GC heap (MiB): end histogram full GC | STW max 60 s | `oom_kill` |
|---|---|---|---|---|---|---|---|---|---|
| D-T-1 | 1 × L = 2,040,109,465 | `Connection reset` after **470 ms**; `LZ4Exception: Malformed input at 8` at `Compressor.java:188` ← `Envelope$Decompressor.decode:539` | **alive** | 0 → **1,964** | 3,244 | 0 | 3,275 → 103 (young GC at +7.7 s, `Metadata GC Threshold`); 183 → **101** | 0.7 % | 0 |
| D-C-1 | 50 × L = 67,108,864 | 50 × `Connection reset` (27 ms for the first); 50 × `Malformed input` | **alive** | 0 → 204 … max **4,332** (50 × 5 regions = 4,000 MiB of humongous garbage + baseline) | 5,580 | 0 | 5,619 → **423** | 0.4 % | 0 |
| D-T-2 | 1 × L = 2,040,109,465 | reset after 472 ms; same exception | **alive** | 0 → **1,963** | 3,099 | 0 | 3,147 → **102** (no GC before the histogram) | 0.4 % | 0 |
| D-T-3 | 1 × L = 2,040,109,465 | reset after 469 ms; same exception | **alive** | 0 → **1,956** | 3,252 | 0 | 3,283 → 103 (young GC at +7.6 s); 183 → **101** | 0.7 % | 0 |

- **The allocation happened and was survived (U).** In every D-T run the G1 old generation (where humongous objects
  live) jumped from 0 to 1,956–1,964 MiB in the first 500 ms sample after the frame (= 122 regions × 16 MiB = 1,952 MiB
  for `byte[2040109465]`, plus a few MiB), heap used rose by 1,971–1,980 MiB (`heap_jump_5s_MiB`), and the
  decompressor then threw `Malformed input` from `Compressor.java:188`, i.e. after `heapBuffer(L)` at `:184` had
  returned ([`run/D-T-1/debug-lz4-excerpt.txt`](run/D-T-1/debug-lz4-excerpt.txt)). The 470 ms reply time (27 ms for a
  64 MiB request) is consistent with zeroing a 1.9 GiB array. The array was garbage from then on: the next GC (a young
  GC 7.6–7.7 s later, or the end histogram's full GC) returned the heap to 101–103 MiB live.
- **K stayed 0** in all runs: the frame is never charged (the allocation precedes `checkLimits`), as at 2 GiB.
- **No OOM evidence:** `stdout.log` has no `java.lang.OutOfMemoryError:` banner (only the JVM option strings,
  [`run/D-T-1/stdout-check.txt`](run/D-T-1/stdout-check.txt)); the JVM answered JMX for the whole window and was stopped
  by the harness; cgroup `oom_kill` 0, `memory.max` 96 GiB never approached (RssAnon ≈ 33.2 GiB = the pre-touched heap,
  [`run/D-T-1/jvmpy-proc-end.json`](run/D-T-1/jvmpy-proc-end.json)). No heap dump was written, so none was analysed or kept.
- **No service loss:** STW ≤ 0.7 % of any 60 s window (criterion: ≥ 90 %).
- **Direct memory** (not claimed): BufferPool `direct` ≤ 49.7 MiB in every run.

## V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 repetition (3 clean starts) | ran 3/3 valid; endpoint reached **0/3** | [`run/batch.log`](run/batch.log), `verdict.json` × 3 |
| V2 matched control (single run here) | control alive 1/1 — but with the test arm also alive, the control separates nothing at this budget | [`run/D-C-1/verdict.json`](run/D-C-1/verdict.json) |
| V3 measurement (U independent of K) | yes: U = 1,952 MiB requested and allocated (old-gen step, heap step, exception after `:184`), K = 0 | `samples.csv`, `debug-lz4-excerpt.txt` |
| V5 initiating failure | not applicable: no failure (no banner, no dump, `oom_kill` 0) | `stdout-check.txt`, `cg.csv` |
| V6 default constraints | yes: shipped conf, yaml diff = environment keys only; frame cap 16 MiB and in-flight limits at their defaults | [`run/D-T-1/V-yaml.diff`](run/D-T-1/V-yaml.diff) |
| V7 acceptable budget | yes: the shipped default itself (31,744 MiB heap / 15,872 MiB direct, resolved by `cassandra-env.sh`) | `V-flags.txt` |

## What differs from stage 2's reading at the lower budget

- **2,048 MiB (stage 2, `ms0625`):** the same single frame → heap OOM 3/3 in 0.3–0.4 s (the 122-region request did not
  fit in 128 regions); C2 alive 3/3. **31,744 MiB (here):** the same frame → the 1.9 GiB array is allocated, the LZ4
  check fails, the connection is reset, and the node keeps running (0/3). The endpoint of the verified arm depends on
  the heap being smaller than about one declared length plus the live set; a single frame cannot declare more than
  2³¹ − 3 bytes as a heap request (§3.1 of the design), so at the shipped default on large nodes one frame does not
  kill the node.
- **The README's "OOM at 15,872 MiB only" is not a T2 reading.** It is stage 2's optional `S_vm` arm (L = 2³¹ − 1 →
  `Requested array size exceeds VM limit` → shipped `kill -9`), which the stage-2 design classed as diagnostic, not
  budget exhaustion. That kill does not depend on the heap size and was not re-run here (not the verified arm).
- **Not tested here (outside the one-change rule):** (a) several concurrent 1.9 GiB frames on different event loops
  (stage 2 §1.2 "not run"; 16+ overlapping allocations would be needed at 31 GiB); (b) the `S_vm` frame at 31,744 MiB;
  (c) condition T (`candidate`; at 4 GiB it already survived 90 s in stage 2). Each would be a new arm, an owner call.
- Platform also differs (x86_64 pc89 vs aarch64 ms0625); the transport sources are byte-identical
  ([`run/srcdiff-result.txt`](run/srcdiff-result.txt)) and the outcome is explained by region arithmetic, not platform.

## Analysis scripts and deviations

- Known-answer checks before the freeze: [`run/kat-prefreeze.txt`](run/kat-prefreeze.txt) (24/24),
  [`run/kat-hprof-prefreeze.txt`](run/kat-hprof-prefreeze.txt) (3/3), real instcheck
  [`run/IC_pre-verdict.json`](run/IC_pre-verdict.json). The frozen scripts' sha256 printed at batch start equal the
  design's table ([`run/batch.log`](run/batch.log), [`run/harness.sha256`](run/harness.sha256)).
- No script, band or mapping changed after a reading; no re-run; no owner call.
- As designed (§3 of the design): `measure-lib/jvm.py` `snapshot` refuses pc89's JDK 11 JRE (no `jcmd`)
  ([`run/IC_pre-jvmpy-snapshot-pre.err`](run/IC_pre-jvmpy-snapshot-pre.err)); heap/direct came from the JMX sampler,
  live heap from the JDK 8 `jcmd GC.class_histogram`, process/cgroup from `jvm.py proc`; `leftovers` clean at the end
  ([`run/leftovers-final.txt`](run/leftovers-final.txt)).
- Observation (not claimed): after D-C-1's full GC, 423 MiB stayed live (`[B` 212 MiB vs 44 MiB after D-T); stage 2's C2
  also settled at 410 MiB post-GC. Not investigated.

## Lessons

1. A single-request "allocation before any check" OOM is bounded by the request's own maximum size: here 2³¹ − 3 bytes.
   Its verified budget (2 GiB) does not carry to the shipped 31 GiB default; record the request ceiling next to the
   verified budget when a case is filed.
2. Read the README's "OOM at <budget>" cells back to the arm that produced them: B19's 15,872 MiB entry was a VM-limit
   diagnostic, not the verified arm.
3. On pc89 the JDK 11 is a JRE and the PATH `jcmd`/`javac` are JDK 8: JDK 8 `jcmd` attaches to a JDK 11 JVM, but
   `jvm.py snapshot`/`direct`/`live-heap` refuse; plan instruments accordingly.
4. Stage 2's `b19peaks.py` GC regex dropped every pause whose cause contains a digit (`G1 …`); the known-answer fixture
   found it before the freeze.

## Node state

Nothing running on `pc89` (no Cassandra JVM, client or sampler; ports 9042/7000/7319 free; `jvm.py leftovers` clean).
Run folder `pc89:/mydata/jingsong-oom/a17-B19/` trimmed to **20 MB** (build copy, data/commitlog/template, class dirs
deleted; no heap dump was written); kept: `runs/` (logs, conf-derived files, readings), `h/` (harness), `srcdiff/`,
`measure-lib/` copy. `/mydata/s4/NODE-LOCK` untouched.
