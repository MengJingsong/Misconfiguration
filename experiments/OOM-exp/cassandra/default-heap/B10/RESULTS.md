# B10 at the shipped default heap (A11 batch B, W1), rerun B10-r2: results

| | |
|---|---|
| Case | B10, `native_transport_receive_queue_capacity`: refused v5 one-frame requests are still decoded and queued, with no charge ([case](../../cases/native_transport_receive_queue_capacity--refused-v5-request-uncharged-drift/native_transport_receive_queue_capacity--refused-v5-request-uncharged-drift.md)) |
| Nodes | victim `pc89` (10.10.1.3); client JVMs on `pc85` (10.10.1.2), over one 10 GbE link measured at 1.177 GB/s (`run/lan-check/`) |
| Date | 2026-12-17 22:48 – 2026-12-18 00:40 EST (runs 23:07–00:35, `run/run-plan.out`) |
| Budget resolved | heap **31,744 MiB** (`MaxHeapSize` 33,285,996,544), direct **15,872 MiB** (`MaxDirectMemorySize` 16,642,998,272), G1, 16 MiB regions, 32 GC threads; `cassandra-env.sh` put `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` on the command line. Read back from `VM.flags` in every run (`run/<id>/vmflags.txt`, `readback.json`; `budget_ok` true) |
| D-T | **0/3 heap OOM.** All three alive at the 1,200 s cap, frozen verdict `none`, flag `link_saturated` (`run/D-T-{1,2,3}/verdict.txt`) |
| D-C | **0/1 OOM**, alive at the cap, `none`, `link_saturated` (`run/D-C-1/verdict.txt`) |
| Category (frozen mapping) | **`no – survives`** (`run/category.txt`), link-limited by the rule declared in DESIGN §4 |
| Frozen DESIGN.md sha256 | `d8b50d579412e72fc9b471342ac1c542cf0c4aefccf3deb038886ac53d45551f` (`run/design-freeze-sha256.txt`, `DESIGN.FROZEN.md`) |

**This rerun replaces the first attempt** of the same day (coordinator's `a11-runs/B10/`, filed as [`attempt-1-confounded/`](attempt-1-confounded/RESULTS.md), "A1" below; kept on file as
*confounded*). A1's 31 client JVMs had to share the victim host and took 87–89 GiB of it. The one change here: the
clients run on pc85 over the LAN (DESIGN §0, §3.3 lists every other difference from A1).

**Order and freeze.** The runs went D-T-1, D-C-1, D-T-2, D-T-3, as frozen, each from a clean start: fresh JVM,
`data.pristine-200000` restored, conf regenerated (`run/<id>.coord.out`). The design was frozen at 23:07:31 EST and
re-frozen at 23:07:37, before any run, to change one time stamp (23:08 → 23:07 in §7.1). D-T-1 started at 23:07:37
(`run/design-freeze-sha256.txt`, `run/run-plan.out`). No band, script or mapping changed after a reading. Three reporting
helpers were written after the readings: `harness/table.py` builds the table, `harness/posthoc.py` computes the residence
times, `harness/trim.sh` trims the folders. None feeds the verdict.

## Per-run table

Sources: `run/<id>/run.json` and `summary.txt` (frozen `analyze.py`), `verdict.txt` (frozen `verdict.py`). The table is
`run/per-run-table.md`, built by `harness/table.py`. *N*·*W* is 317,440 for D-T and 126,976 for D-C. *K_N* is
*N*·1 MiB + heap/40. The STW figures are the maximum share of any 60 s window that was stop-the-world. "verdict source"
`gc_log` means the archived GC log covered the whole load phase (`gc_cover_ok` true).

| Run | Endpoint (frozen verdict) | flags | QM peak (t) / *N*·*W* | U/*K_N* | K max (B) | NTR pending max | heap used max / post-Full-GC max (MB) | Full GCs in load | STW max60: GC log excl / all, GCInspector | client tx mean / max (GB/s) | sent/s, ok/s | ok, ovl_other, err | client RSS sum max (GiB) | pc89 MemAvailable min (GiB), sampler stalls > 6 s | pc85 MemAvailable min (GiB) | scope max (GB) / events |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D-T-1 | `none` | link_saturated | 145,852 (1,011 s) / 0.46 | 15.8 | 832,133,920 | 121,595 | 32,913 / 14,337 | 309 | 0.351 / 0.359, 0.326 | 1.176 / 1.823 | 9,169, 11.9 | 14,249, 7,426,068, 3,562,508 | 100.5 | 89.2, 0 | 23.1 | 37.9 / max 0, oom_kill 0 |
| D-C-1 | `none` | link_saturated | 148,257 (1,011 s) / 1.17 | 19.3 | 832,196,808 | 113,025 | 32,924 / 13,609 | 223 | 0.238 / 0.246, 0.178 | 1.095 / 1.833 | 8,401, 6.9 | 8,293, 6,329,090, 3,743,761 | 35.6 | 90.3, 0 | 88.2 | 37.1 / max 0, oom_kill 0 |
| D-T-2 | `none` | link_saturated | 141,999 (531 s) / 0.45 | 15.3 | 832,128,368 | 122,416 | 32,931 / 14,474 | 297 | 0.350 / 0.352, 0.324 | 1.167 / 1.839 | 9,081, 10.1 | 12,067, 7,309,537, 3,576,081 | 99.7 | 89.1, 0 | 23.9 | 37.9 / max 0, oom_kill 0 |
| D-T-3 | `none` | link_saturated | 142,378 (831 s) / 0.45 | 15.4 | 832,138,596 | 120,627 | 32,973 / 14,429 | 300 | 0.352 / 0.366, 0.339 | 1.170 / 1.839 | 9,105, 11.5 | 13,806, 7,462,462, 3,449,483 | 99.1 | 89.1, 0 | 24.5 | 37.9 / max 0, oom_kill 0 |

The 2 s NIC maxima (1.82–1.84 GB/s) are an artefact of the sampling interval, not a link rate. The 2 s samples jitter,
and the means over the load phase are 1.10–1.18 GB/s.

Common to every run (`run/<id>/run.json`):
- No `OutOfMemoryError` banner (`stdout_oom_lines` []), no VM-limit line, no dump (`hprof.json` `dump_created` false).
- `RequestDiscarded` 0. Direct `MemoryUsed` ≤ 194.5 MB.
- `PausedConnections` max 307–308 of 310 (D-T) and 122 of 124 (D-C), so backpressure was on for nearly every connection.
- 7–14 "breached limit" lines in `system.log`. `warned` 18–36.
- The GC archive covered the load phase in every run. The first pause was at *t* = −47 to −45 s, and the largest gap
  between pause lines was 5.8–7.2 s (`gc_cover_ok` true). The frozen service-loss source is therefore the GC log. A1's
  rotation problem (A1 finding 3) did not recur.
- No histogram mark was skipped (40 per run).
- All 31 (or 13) client JVMs wrote a `TOTAL` line (`client_jvms_with_TOTAL`).
- `jvm.py leftovers` was clean on both nodes after every run (`run/<id>/leftovers-pc89.txt`; pc85 in `run/<id>.coord.out`).

Full node logs are on `pc89:/mydata/jingsong-oom/a11-B10-r2/logs/<id>/` (§ Node). The client copies are in
`pc85:/mydata/jingsong-oom/a11-B10-r2/logs/<id>/client/`.

## What happened

1. **The resident decoded-request set was set by the arrival rate, not by the window.** In all four runs, live
   `QueryMessage` held 101.9–148.3 k from the first histogram at 21 s to the cap. The mean over 40 histograms was
   124–126 k in D-T and 124 k in D-C (`run/posthoc-residence.md`, from `run/<id>/histos.jsonl`).
   - That is 0.45–0.46 × *N*·*W* for D-T but 1.17 × *N*·*W* for D-C: the two arms held the same amount. The test arm's
     larger window (1.193 × heap) made no difference.
   - Both arms were capped by the link. pc85's NIC sent 1.10–1.18 GB/s on average (flag `link_saturated`: ≥ 0.9 × 1.177),
     and the client offered 8.4–9.2 k requests/s.
   - Mean QM divided by the send rate gives a residence time of 13.7–14.7 s. That is `native_transport_timeout` (12 s)
     plus the time a request waits before an NTR thread dequeues it.
   - Requests past 12 s were answered at dequeue as "timed out before it could start": `ovl_other` 6.3–7.5 M per run,
     equal to `TimedOutBeforeProcessing`. The client then re-sent them. Only 6.9–11.9 requests/s completed (`ok`).
   - Holding the predicted failure count of ≈ 263 k (DESIGN §3.2) at that residence time would need 17.9–19.3 k
     requests/s, or 2.2–2.4 GB/s of ingress. That is about twice what one 10 GbE link carries (`run/posthoc-residence.md`).
2. **The bypass itself reproduces at 31 GiB.**
   - K (`Client.RequestsSize`) ≤ E + 1 MiB (833,198,489 B) at every poll. K max was 832.13–832.20 MB, i.e. heap/40.
   - U/*K_N* was 15.3–19.3. `RequestDiscarded` was 0 and "breached limit" lines were present.
   - The decoded requests were ≫ the counted bound: 12.7–18.5 GB held against *K_N* = 1.16 GB (D-T) and 0.96 GB (D-C).
3. **The heap cycled but did not fill.**
   - Heap used peaked at 32.9–33.0 GB of 33.29 GB. Full GCs (223–309 per run) returned it to 12.7–14.5 GB (post-Full-GC
     p50 12.7–13.4 GB, max ≤ 14.5 GB).
   - Most Full GCs had the cause `GCLocker Initiated GC` (202–287 per run, mean 0.74–0.91 s). The rest were `G1 Evacuation
     Pause` (20–29) and the histograms' own (3–8) (`run/posthoc-residence.md`, from `gc.pauses.gz`).
   - STW over 60 s was at most 0.35–0.37 in D-T and 0.25 in D-C. GCInspector gives 0.18–0.34. No window reached the
     0.9 service-loss line.
4. **No host confound this time.** Over each load phase:
   - pc89: MemAvailable ≥ 89.1 GiB, no sampler gap > 6 s, victim scope ≤ 37.9 GB.
   - pc85: the 31 client JVMs took up to 99.1–100.5 GiB of RSS (3.5–3.6 GiB each, more than A1's 2.4–3.5). MemAvailable
     stayed ≥ 23.1 GiB, so no `client_host_low_mem` flag. For D-C: 35.6 GiB, MemAvailable ≥ 88.2 GiB.
   - Source: `host.csv.gz`, `client/host-client.csv.gz`, `client/client-rss.csv.gz`.

## Predictions (DESIGN §4) against readings

| Prediction | Reading | Held? |
|---|---|---|
| D-T: no OOM within 1,200 s, link-limited (central) | 0/3 OOM, `link_saturated` in 3/3, QM peak 0.45–0.46 × *N*·*W* < 0.83 | yes |
| D-T: QM plateau 0.5–0.75 × *N*·*W* (159–238 k) | 101.9–145.9 k (0.32–0.46): below the range, because the residence was ≈ 14 s, not A1's 17–22 s | no (lower) |
| D-T: U/*K_N* ≥ 17 | 15.3–15.8 | no (follows the lower plateau) |
| K ≤ E + 1 MiB every poll; `RequestDiscarded` +0; "breached limit" lines; `PausedConnections` = *N* | yes; yes; 7–14; 307–308 of 310 | yes |
| client tx ≥ 0.9 × 1.177 GB/s; victim host no stall > 6 s, MemAvailable ≥ 80 GiB; STW max60 < 0.9 | 1.167–1.176 GB/s; 0 stalls, ≥ 89.1 GiB; 0.35–0.37 | yes |
| D-C: no OOM; QM 0.8–1.5 × *N*·*W*; post-Full-GC ≤ 0.75 × H; STW < 0.9 | none; 0.81–1.17; ≤ 13.6 GB (0.41 × H); 0.25 | yes |
| Risk (1): D-T and D-C look alike (both arrival-limited) | mean QM 124–126 k (D-T) vs 124 k (D-C) | it happened |

## V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 repetition | **no**: claimed endpoint 0/3 | `run/D-T-{1,2,3}/verdict.txt` |
| V2 matched control (single run, as briefed) | the control did not reach the endpoint (1/1 `none`). This is moot, because D-T did not reach it either, and here the control held the same resident set as D-T (finding 1) | `run/D-C-1/verdict.txt`, `run/posthoc-residence.md` |
| V3 measurement (U independent of K) | yes. U comes from `GC.class_histogram` (live `QueryMessage`, `[B`) and NTR pending. K is `Client.RequestsSize` ≤ E + 1 MiB at every poll. U/*K_N* is 15.3–19.3 | `run/<id>/run.json` (`U_over_KN`, `global_in_use_max`), `histos.jsonl` |
| V5 initiating failure | n/a: there was no OOM and no service loss. The GC log covers the whole of every run (`gc_cover_ok`), so the "no service loss" reading rests on the full window (V5's service-loss half). The histograms show the holder (`[B` the largest live class, one 125 KB value per `QueryMessage`) | `run/<id>/gc.pauses.gz`, `histos.jsonl` |
| V6 default constraints | yes. Every §2.3 key is absent from the yaml (`yaml ok`). Resolved from `system.log`: receive queue 1 MiB, in-flight limits null (→ heap/40, heap/10), `throw_on_overload` false, 128 NTR threads, `native_transport_timeout` 12 s, `read_request_timeout` 5000 ms, age threshold 1.797E308, connections −1, `concurrent_reads` 32, `allow_filtering_enabled` true. `rpc_address` 10.10.1.3 is the environment line | `run/<id>/yaml-check.txt`, `readback.json` `resolved` |
| V7 acceptable budget | yes. This is Cassandra's shipped `cassandra-env.sh` default on a 125.8 GiB node with no override. The 100 GiB scope is host protection only (`memory.events max` 0, `oom_kill` 0) | `run/<id>/readback.json`, `memmax.txt`, `run.json` `scope_events` |

## What differs from stage 2's reading at 2, 4 and 8 GiB (and from A1)

- **Outcome.** Stage 2 had heap OOM in 9/9 runs at 23–53 s, at 0.81–0.84 of the window (`case:442-453`). Here the same
  scaling (*N* = 10 × H/GiB, *V* = 1.193 × H) gives no OOM in 1,200 s. The resident set stays at 0.45 × *N*·*W*.
- **Why the scaling rule does not carry over.**
  - The rule keeps the window at 1.19 × heap. But the window is filled only if the requests arrive faster than they
    age out. A request is shed at dequeue after the fixed 12 s `native_transport_timeout`, and the client re-sends it at once.
  - So what stays resident is about arrival × residence. Here the residence was ≈ 14 s, and the resident set ≈ 125 k
    requests ≈ 15.7 GB, below a 31 GiB heap.
  - The 12 s timeout and the per-link rate are fixed. Only the window scales with the heap.
  - Stage 2 was different. At 8 GiB it held 66.4–66.6 k requests at failure, 30.5–45.5 s after the load began
    (`case:451-453`), so requests stayed resident well past 12 s there: dequeue, and with it shedding, lagged arrival.
  - Here dequeue kept pace with ≈ 9 k requests/s, so shedding bounded the set. Why the dequeue kept pace here (32
    victim CPUs of its own, a larger heap with fewer collections per request, or the lower arrival rate) is not
    established. No arm here separates these.
- **Client path.** Stage 2 and A1 used loopback. Here a 10 GbE link (1.177 GB/s) carries the load. A1's loopback clients
  offered 1.27–1.77 GB/s and held 0.76–0.77 × *N*·*W* (241.8–244.6 k) in D-T. Those runs were confounded by host
  stalls of 128–572 s.
- **Control.** Stage 2's control held ≤ 1.03 × *N*·*W*. A1's held 1.45 ×, and this one 1.17 ×. Here D-C and D-T are
  indistinguishable in resident set, because both are arrival-limited.

## Owner calls

None opened. One question is left for the owner (not run, not part of the frozen design): would a client with more
ingress than one 10 GbE link reach the endpoint? Finding 1 estimates that it needs ≈ 2.2–2.4 GB/s at the observed
residence time, i.e. two or more client nodes or NICs from one client IP. That would be a new arm with a different load
shape, and so an owner decision.

## Lessons

- Scaling a connection-window load with the heap is not enough at 31 GiB when a fixed timeout sheds requests at dequeue.
  State the arrival-rate term (rate × timeout) in the design next to the window, and check the client link's capacity
  against it before the freeze. Here §4 did, and the endpoint prediction held (the plateau was lower than predicted).
- At a 31 GiB heap the shipped GC log (10 × 10 MB, `heap*=trace`) rotates every ≈ 15–25 s. A rotated-file archiver (copy
  each new `gc.log.N`, every 2 s) kept the whole run with the JVM unchanged: 91 files in D-T-1, largest pause-line gap 7.2 s.
- 31 NativeFlood client JVMs (`-Xmx4g`) took up to 100.5 GiB of RSS over 20 minutes. A 125 GiB client node holds them
  with ≈ 23 GiB to spare, so the client must not share a host with a 31 GiB victim (A1).
- On pc89 and pc85 JDK 11 is a JRE. `java -m jdk.compiler/com.sun.tools.javac.Main` compiles with it, but it does not
  expand classpath wildcards, so list the jars.
- The first attempt's client-log relay had never been exercised, because there the clients were local. It nested
  `client/client/`, and IC-1 caught it before the freeze. Run every cross-host path in an instcheck.

## Node state at the end

- **pc89.** `/mydata/jingsong-oom/a11-B10-r2/` holds 23 MB: `harness/`, `kat-hprof/` outputs, `kat-prefreeze.txt`, and
  `logs/` with 7 run folders. Logs are gzipped. The GC log is reduced to `gc.pauses.dedup.gz` plus `gc.log.current.gz`,
  with the archive listing kept, and histograms are in `histos.tgz`. `debug.log*` is deleted. The Cassandra copy,
  node data, pristine data, classes, dumps and excerpts are deleted (`run/trim-pc89.txt`: 7.0 GB → 23 MB).
- **pc85.** `/mydata/jingsong-oom/a11-B10-r2/` holds 3.2 MB: `harness/`, `lan-check.py`, and `logs/<id>/client/` gzipped.
  The client jars and classes are deleted (`run/trim-pc85.txt`: 115 MB → 3.2 MB).
- **Checks** (00:37 EST). On both nodes `jvm.py leftovers` is clean, nothing listens on 9042/7000/7199/5299, no
  `a11-b10r2*` unit remains and no process of mine is running. There is no local holder or waiter. NODE-LOCK is
  untouched (it still reads `jingsong-a11 B10-r2 …`).
- **Limits.** No sysctl or limit was changed on either node. `ulimit -n` was 1024 before and after. `ulimit -n 100000`
  applied only inside the node's own start shell (stage 2's command).
