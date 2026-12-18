# R13 at the shipped default heap (A11 batch B, W1) — results

| | |
|---|---|
| Case | R13 — v5 tiny-value batch decode expands ≈ 10× past the native in-flight limit (bypass · accounting mismatch), [case file](../../cases/native_transport_max_request_data_in_flight--v5-tiny-value-batch-decode-expansion/native_transport_max_request_data_in_flight--v5-tiny-value-batch-decode-expansion.md) |
| Node | `pc82` (x86, 2 × Xeon E5-2660 v2, 40 CPUs, 125 GiB), lock `jingsong-a11 R13`; run data `pc82:/mydata/jingsong-oom/a11-R13/` |
| Date | 2026-12-17 22:41 – 2026-12-18 00:20 EST (runs 23:01–00:11 EST) |
| Budget resolved | **31,744 MiB heap / 15,872 MiB direct**: `cassandra-env.sh` wrote `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M`; `VM.flags` `MaxHeapSize=33285996544`, `MaxDirectMemorySize=16642998272`, G1, region 16 MiB, ParallelGCThreads 40 — in every run ([`run/D-T-1.txt`](run/D-T-1.txt) … `--- vm flags`) |
| D-T | **3/3 heap OOM** (`# java.lang.OutOfMemoryError: Java heap space`, shipped `kill -9`) at +147.0, +1,077.9, +682.7 s, each after a GC service-loss phase that began at +48–54 s |
| D-C | **0/1** (alive at the 1,800 s cap, 199,506 responses, heap after GC ≤ 167 MiB) |
| Category | **yes** (`verdict.py category`, frozen mapping) |
| Frozen design | [`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), sha256 `6e18e121da00d9bd7b724b37070ba74e99d3e0f7118dfaeca024955588c3e2ff` ([`run/design.sha256`](run/design.sha256)), frozen 23:01 EST before the first default-budget arm run |

Times are seconds after t0, when the last client process logged `# established` (all 258 connections up and prepared).
Labels and times come from the frozen `harness/verdict.py` (`verdict.json` in each excerpt); the onset of the service-loss
phase, Full-GC counts and U/K from `harness/describe.py`, which I added **after** the readings. It is descriptive only and
changes no label or mapping ([`run/describe.txt`](run/describe.txt)). Load (frozen §3.1): A = ⌊⌊H/10⌋ / 14,736,433⌋ = **225**
admitted requests, **N = ⌈(16/14) × 225⌉ = 258** connections (33 client processes, one source address each), cap
**1,800 s**, dump off (`-XX:-HeapDumpOnOutOfMemoryError`), order D-T-1, D-C-1, D-T-2, D-T-3
([`run/series-list-main.txt.log`](run/series-list-main.txt.log)).

## Per-run table

| Run | Endpoint (`verdict.py`) | t_OOM (exit) | First Full GC ≥ 90 % of heap | STW ≥ 90 % (60 s) from | Full GCs in load (mean) | Heap after last Full GC | K server max (JMX) | Near-fail live histogram (at, length): total, decoded share lo / hi, `Envelope` / `BatchMessage` / `BatchStatement` | Threads max: loops in decode / NTR in `execute` | Responses | Direct max / RssAnon max | Excerpt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **D-T-1** | **heap_OOM** | **+147.0** (+151.1) | +28.6 s (28,751 MiB) | +52 s | 29 (3.42 s) | 31,697 MiB | 3,315,697,425 B (= 225 × charge) | +30.1 s, 26.8 s: 31.29 GB, 0.696 / 0.984, 155 / 96 / 86 | 59 / 87 | 0 (258 resets at the kill) | 3,376 / 36,639 MiB | [`run/D-T-1.txt`](run/D-T-1.txt) |
| D-C-1 | none (alive at 1,800.5 s) | — | — (≤ 167 MiB after every GC) | — (STW60 max 0.049) | 333, of which 332 `System.gc()` (0.14 s) | 86 MiB | 3,319,882,729 B (median 3,315,688,425 = 225 × charge) | not triggered; hold-end histogram after the client stopped: 90.6 MB, holder "other" | 49 / 2 | **199,506**, all `0x2200 Batch too large`, 110.7/s, latency 2.02–4.51 s (median 2.27 s) | **15,872 MiB (= the limit)** / 49,274 MiB | [`run/D-C-1.txt`](run/D-C-1.txt) |
| **D-T-2** | **heap_OOM** | **+1,077.9** (+1,082.1) | +28.2 s (28,847 MiB) | +54 s | 308 (3.29 s) | 31,690 MiB | 3,315,697,425 B | +29.9 s, 27.9 s: 32.23 GB, 0.684 / 0.974, 158 / 103 / 86 | 58 / 105 | 3 × `0x1001 Overloaded: Query timed out before it could start` (latency 65–924 s) | 3,464 / 36,770 MiB | [`run/D-T-2.txt`](run/D-T-2.txt) |
| **D-T-3** | **heap_OOM** | **+682.7** (+687.1) | +23.0 s (28,910 MiB) | +48 s | 187 (3.34 s) | 31,710 MiB | 3,321,988,881 B | +23.9 s, 29.6 s: 32.71 GB, 0.683 / 0.992, 176 / 122 / 5 | 51 / 119 | 48 × `0x1001` (113–668 s) | 3,523 / 36,870 MiB | [`run/D-T-3.txt`](run/D-T-3.txt) |

Common to every D-T run (excerpts `summary.txt`, `jmx.csv`, `system.log ERROR lines`): 258/258 connections established;
K at the cap from the first answered load sample (JMX went silent once the Full GCs began; K_client =
min(sent_first, 225) × charge = 3,315,697,425 B); **0 `Batch too large`** ERROR lines, no `VOID`, no `WriteTimeout`;
`ClientRequest Write` count stayed at its post-DDL 1 and memtables at 0, so no run reached the write path (O6 not
triggered). No `system.log` ERROR at all: the shipped `kill -9` came first, as in stage 2's P16-1. No
`Requested array size exceeds VM limit` and no direct OOM in any run.

**Service loss, then OOM.** In every D-T run the heap was pinned within 23–29 s. From +48–54 s every collection was a
≈ 3.3 s Full GC, each freeing only 15–30 MiB (31,7xx → 31,6xx MiB), with STW ≥ 90 % over 60 s; `verdict.py` max STW60
0.993 / 0.995 / 0.995. That phase lasted 95 s (D-T-1), 1,024 s (D-T-2) and 635 s (D-T-3). It ended in an allocation failure:
the last two Full GCs before each OOM freed nothing, for example D-T-1 GC(75) 31,700 → 31,697 MiB and GC(76) 31,697 → 31,697 MiB,
both `G1 Humongous Allocation` (`run/D-T-1.txt`, `--- gc pauses`). Under the frozen mapping a run with a banner is
heap_OOM, and the service-loss window is noted (`verdict.json` `notes`).

**U vs K (V3).** Heap after the last Full GC was 31,690–31,710 MiB, minus a 66.4 MB baseline live heap (`jvm.py snapshot`
after the DDL) = 33.2 GB. K = 3,315,697,425 B was below C = 3,328,599,654 B (JMX `StorageService`, `resolved.txt`), so
**U/K = 10.0** in all three runs (`describe.txt`; stage 2 at 2 GiB: 10.2). The near-fail live histograms (31.3–32.7 GB,
777–862 M objects) are `HeapByteBuffer` 17.5–19.7 GB, `byte[]` 9.0–10.1 GB and `Object[]` 2.3–3.9 GB. `MD5Digest`
7.02 / 7.28 / 7.89 M = 128 / 132 / 143 requests' worth of 55,000 statements, spread over 155–176 `Envelope`s; 4.73 M
`QueryOptions$OptionsWithColumnSpecifications` (= 86 requests in `BatchMessage.execute`) in D-T-1/2; no `Mutation`. In
`histsum.py` terms share_lo 0.683–0.696, share_hi 0.974–0.992, holder **"decoded requests"** in 3/3.

## V-items at this budget

| | Met? | Evidence |
|---|---|---|
| V1 repetition | **yes, 3/3** | D-T-1..3 heap OOM from fresh `data/`/`logs/` and a fresh JVM each (`driver.txt`, `DONE`) |
| V2 matched control (single run, per the brief) | **yes (1 run)** | D-C-1: the same v5 large-message path, the same admission (225 × 14,736,393 B, K at the cap in every answered sample), decode on the event loops (≤ 49 in `BatchMessage$1.decode`), rejection by the same `verifyBatchSize` (199,506 × `0x2200`), same N, budget, build, conf and instruments; heap after GC ≤ 167 MiB, STW60 ≤ 0.05 for 1,800 s. Only the payload shape differs (64 blobs vs 2.86 M one-byte values) |
| V3 U independent of K | **yes** | U from the GC log and the live histograms vs K from JMX `RequestsSize` and K_client: U/K ≈ 10 with K ≤ C (above) |
| V5 initiating failure + holder | **holder yes; initiating thread not recorded** | Banner `# java.lang.OutOfMemoryError: Java heap space` + `Executing /bin/sh -c "kill -9 …"` in `stdout.txt` 3/3. Holder from live class histograms taken 23.9–30.1 s into each run, once the first Full GC left ≥ 90 % of the heap: decoded-request classes ≥ 68 % without `byte[]` and ≥ 97 % with it. The throwing thread is not known: there is no dump at 31 GiB (by design, §3), and the kill came before any `system.log` ERROR (as stage 2's P16-1). On x86 the 2 GiB shakedown SH2-P (dump on) threw on an **event loop** at `ByteBuffer.wrap` ← `CBUtil.readBoundValue:480` ← `BatchMessage$1.decode:71` (`run/SH2-P.txt`, `oome-thread.txt`) |
| V6 defaults | **yes** | shipped `cassandra.yaml` `714ee9bf…`, `jvm11-server.options` `fbad82a8…`, `cassandra-env.sh` `8be0588e…` in every run (`conf-md5.txt`); resolved in-flight global 3,328,599,654 B, per IP 832,149,913 B (JMX); receive queue 1 MiB, `batch_size_fail_threshold` 50 KiB, `native_transport_max_threads` 128 (`resolved.txt`) |
| V7 budget | **yes** | 31,744 MiB heap / 15,872 MiB direct = what the shipped `cassandra-env.sh` + `jvm11-server.options` (G1) resolve on this 125 GiB node; no container limit (`memory.max` = max in `proc-end.json`) |

Not re-checked at this budget: V4, the intervention (in-flight limit 16 MiB; not part of A11).

## Predictions (frozen §4, §7.1) against the readings

- **D-T: predicted mixed / conditional (≈ 0.6), with `yes` ≈ 0.1. Read: `yes`.** The prediction was too pessimistic
  about the OOM. The predicted path did happen: a long GC service-loss phase, as at 16 GiB in stage 2. But all three runs
  then failed an allocation inside the 1,800 s cap, after 95–1,024 s of it. Faster than predicted: the heap was full at
  +23–29 s (predicted +60–300 s), and the OOM came at +147 / +683 / +1,078 s (predicted +300–1,200 s). The histogram, K,
  0 `Batch too large`, decode loops (51–59 of 80) and NTR threads in `execute` (87–119, predicted "tens") matched or
  exceeded the predictions. Direct stayed ≤ 3.5 GiB (predicted ≤ 5).
- **D-C: predicted none (≈ 0.7), direct OOM ≈ 0.3. Read: none.** Direct memory did reach the 15,872 MiB limit. It was
  held there by 332 `System.gc()` Full GCs of 0.14 s each, every 5–8 s from +10 s (`Bits.reserveMemory`; the shipped
  options do not disable explicit GC), and there was no `Direct buffer memory` error. Responses ran at 110.7/s (predicted
  ≈ 100/s) and heap after GC stayed ≤ 167 MiB (predicted ≤ 6 GiB).

## What differs from stage 2's readings at the lower budgets

- **The 16 GiB boundary did not carry over.** Stage 2 read OOM 1/3 + GC service loss 2/3 at 16 GiB within a 300 s hold
  (`case:510-512`). At 31,744 MiB with a 1,800 s cap, 3/3 OOM, each after a service-loss phase of 95–1,024 s. Two of three
  OOMs came after +600 s, so a 300 s hold would have read D-T-2 and D-T-3 as service loss. Stage 2's 16 GiB "service loss"
  readings may be OOMs cut short by the hold. That is an inference: the m400's 15 s Full GCs differ from the 3.3 s here.
- **Platform: x86 instead of aarch64.** Full GCs of 31 GiB took 3.3 s on 40 GC threads (m400, 16 GiB, 8 threads: 15 s).
  The 80 event loops held 51–59 requests mid-decode at once (m400: ≤ 16). The 2 GiB shakedown failed at +15.4 s
  (m400: +23–25 s). The default-budget readings are x86 readings and are not pooled with stage 2's.
- **A release valve stage 2 never saw.** D-T-2 and D-T-3 answered 3 and 48 requests with `0x1001 Overloaded: Query timed
  out before it could start`, 65–924 s after sending. These decoded requests waited on the NTR queue past
  `native_transport_timeout` and were dropped when dequeued, releasing their charge (K max 3,321,988,881 B in D-T-3,
  within C). The valve neither prevented nor reliably delayed the OOM. The run with most drops (D-T-3, 48) failed
  earlier than D-T-2 (3).
- **More requests were held in the build.** NTR threads in `BatchMessage.execute` peaked at 87–119 (m400 16 GiB: 39–59),
  with 86 requests' worth of per-statement `QueryOptions` in two of the histograms. The holder is still the decoded
  request (`HeapByteBuffer` + `byte[1]`), split between the decode and build phases.
- **The control's direct memory reached its limit.** Stage 2's Cp2 used ≤ 1,464 MiB of direct at a 2 GiB heap, where young
  GCs are frequent. At 31 GiB, with 225 requests held 2 s each in direct frames and rare young GCs, direct reached the
  15,872 MiB limit and was held there only by explicit GCs. It is not an endpoint here, but the control sits on that edge.

## Arms not run, deviations

- No arm beyond D-T ×3 and D-C ×1. No re-run, no INVALID run. Pre-freeze, not readings: SH2-P (x86 shakedown at 2 GiB,
  heap set explicitly; heap OOM, holder 94.1 % decoded-request classes in its dump), IC_pre and IC_pre_Cp (instchecks at
  the default budget, N = 8, 60 s) (`run/SH2-P.txt`, `run/IC_pre.txt`, `run/IC_pre_Cp.txt`).
- Heap dump off at the default budget (frozen §3): instrumentation, with stage 2's P16 as the precedent. V5's holder
  comes from live class histograms. Each added one Full GC plus a 27–30 s heap-walk safepoint at +24–30 s in every D-T run.
  The safepoint is not counted in the STW share, which counts GC pause lines only.
- `describe.py` was written after the readings (descriptive only, above). No band, script or mapping changed after a
  reading, so there are no owner calls.

## Lessons

- **Do not overwrite a script that a running `bash` is reading.** Pre-freeze, copying a new `series.sh` over the running
  IC_pre_Cp series made bash continue at the old offset in the new text ("rr: command not found"). Version the file
  instead (§7.2 of the design).
- **The shipped GC log (`heap*=trace`) writes ≈ 580 KB per GC at a 31 GiB heap.** Its 10 × 10 MB rotation holds only
  ≈ 170 GCs, while a D-T run here had up to 310 Full GCs plus young GCs. Without a collector of the pause lines
  (`gcpause.sh` → `gc.log.pauses`), early GCs of a 30 min run are lost.
- **At 31 GiB a live class histogram needs a 27–30 s safepoint.** Trigger it once, at the first Full GC with ≥ 90 % of the
  heap after it, and budget for it. It replaced a dump that would have taken hours to analyse.
- **A 300 s hold is too short at large heaps for decode-expansion cases.** The OOM came 95–1,024 s into GC service loss.
  For a case whose time to OOM grows with the heap, scale the cap by the stage-2 OOM times (§3.1).

## Files

`DESIGN.FROZEN.md` (+ `DESIGN.md`), `filing.json`, `harness/` (every script used; stage 2's unchanged files listed in
`harness/stage2-orig.sha256`; frozen hashes `run/harness-freeze.sha256`), `run/` (per-run excerpts
`SH2-P.txt`, `IC_pre.txt`, `IC_pre_Cp.txt`, `D-T-1.txt`, `D-C-1.txt`, `D-T-2.txt`, `D-T-3.txt`; `describe.txt`; KAT outputs
`kat-prefreeze*.txt`; series logs; `leftovers-final.txt`). Full logs stay on the node: `pc82:/mydata/jingsong-oom/a11-R13/runs/<run>/`
(GC logs, `system.log`, completions gzipped). The distribution copy and data directories were deleted. The folder is 40 MB,
and no dump is left (the SH2-P dump was deleted after analysis).
