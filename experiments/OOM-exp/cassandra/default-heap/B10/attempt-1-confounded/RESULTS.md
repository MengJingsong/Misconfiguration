# B10 at the shipped default heap (A11 batch B, W1): results

> **Confounded attempt, superseded (coordinator note, 2026-12-18).** The client JVMs had to run on the victim host (the assigned client pc91 has no LAN path to pc89) and took 87–89 GiB of it; the host stalled in every D-T run, so this reading is not used. The rerun with the clients on pc85 is [`../RESULTS.md`](../RESULTS.md). Relative links below were moved one level down; `DESIGN.FROZEN.md` is left byte-identical (its links are one level off).

| | |
|---|---|
| Case | B10, `native_transport_receive_queue_capacity`: refused v5 one-frame requests are still decoded and queued, with no charge ([case](../../../cases/native_transport_receive_queue_capacity--refused-v5-request-uncharged-drift/native_transport_receive_queue_capacity--refused-v5-request-uncharged-drift.md)) |
| Node | `pc89` is the victim. The 31 or 13 client JVMs also ran on pc89 over loopback. pc91 was locked as the client node but has no LAN path to pc89 (DESIGN §3). |
| Date | 2026-12-17, 20:26–22:46 EST |
| Budget resolved | heap **31,744 MiB** (`MaxHeapSize` 33,285,996,544), direct **15,872 MiB** (16,642,998,272), G1, 16 MiB regions, 32 GC threads. Read back from `VM.flags` in every run (`run/<id>/readback.json`, `run/<id>/vmflags.txt`; `budget_ok` true in `run/<id>/run.json`). |
| D-T | **0/3 heap OOM.** All three runs were alive at the 1,200 s cap with frozen verdict `none` (`run/D-T-{1,2,3}/verdict.txt`). |
| D-C | **0/1 OOM**, alive at the cap, `none` (`run/D-C-1/verdict.txt`). |
| Category (frozen mapping) | **`no – survives`** (`run/category.txt`). Two owner calls are open (below). |
| Frozen DESIGN.md sha256 | `58005a7cf363e76c7bbd19caba6a391a05628fa701d09c2f3e124505eedb46f7` (`run/design-freeze-sha256.txt`; `DESIGN.FROZEN.md`) |

**Order.** D-T-1, D-C-1, D-T-2, D-T-3: D-C ran after D-T-1, as frozen. Each run began from a clean start: fresh JVM,
`data.pristine-200000` restored and conf regenerated (`run/<id>.coord.out`).

**Freeze.** The design was frozen at 21:06:06 EST with hash `a1d43d66…c949`. It was re-frozen at 21:06:13, before any
run, to change only two time stamps (21:15 → 21:06) (`run/design-freeze-sha256.txt`). No rule, script or mapping
changed after a reading. Three reporting helpers were added after the readings: `harness/excerpt.sh` copies excerpts,
`harness/gcinspector-stw.py` is a supplementary STW measure, and `harness/table.py` builds the table. None of them feeds
the verdict.

## Per-run table

Sources: `run/<id>/run.json` and `summary.txt` (frozen `analyze.py`), `verdict.txt` (frozen `verdict.py`),
`gcinspector-stw.txt` (post-hoc), and the gaps in `cg-poll.csv.gz`. *N*·*W* is 317,440 for D-T and 126,976 for D-C.
*K_N* is *N*·1 MiB + heap/40.

| Run | Endpoint (frozen verdict) | QM peak (t) / *N*·*W* | U(D1)/*K_N* | K max (B) | NTR pending max | heap used max / post-Full-GC max | Full GCs (log from t) | STW max60 frozen excl / all | STW max60 GCInspector (t), longest GC | sampler stalls > 6 s (n, total, max) | client RSS sum max | ok, ok/s, warned, ovl_other, err | scope max / events |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D-T-1 | `none` | 241,821 (111 s) / 0.76 | 26.1 | 832,145,668 | 237,935 | 32.95 GB / 24,845 MB | 24 (1084 s) | 0.58 / 0.58 | 1.00 (603 s), 179.0 s | 12, 572 s, 160 s | 88.7 GiB (3.52/JVM) | 7,052, 5.9, 81, 12,098,888, 995,071 | 37.3 GB / max 0, oom_kill 0 |
| D-C-1 | `none` | 183,879 (292 s) / 1.45 | 23.9 | 832,093,768 | 126,848 | 32.92 GB / 15,405 MB | 24 (1109 s) | 0.29 / 0.29 | 0.24 (734 s), 1.0 s | 0, 0 s, 0 s | 31.2 GiB (3.19/JVM) | 20,939, 17.4, 13, 9,046,433, 3,156,373 | 36.6 GB / max 0, oom_kill 0 |
| D-T-2 | `none` | 244,562 (711 s) / 0.77 | 26.4 | 832,147,246 | 241,085 | 32.93 GB / 29,805 MB | 49 (952 s) | 0.50 / 0.52 | 0.52 (803 s), 10.3 s | 2, 128 s, 75 s | 86.7 GiB (3.37/JVM) | 4,484, 3.7, 132, 15,828,939, 1,126,724 | 37.4 GB / max 0, oom_kill 0 |
| D-T-3 | `none` | 243,560 (501 s) / 0.77 | 26.3 | 832,147,246 | 231,554 | 33.22 GB / 25,924 MB | 23 (1055 s) | 0.77 / 0.77 | 0.76 (1109 s), 43.4 s | 6, 199 s, 97 s | 87.9 GiB (3.48/JVM) | 10,145, 8.5, 93, 13,580,314, 1,265,445 | 37.4 GB / max 0, oom_kill 0 |

Common to every run (`run/<id>/run.json`):
- No `OutOfMemoryError` banner (`stdout_oom_lines` []), no dump (`hprof.json` `dump_created` false), `RequestDiscarded` 0.
- Direct `MemoryUsed` ≤ 195 MB.
- `PausedConnections` max = *N*, so backpressure was on for every connection.
- "breached limit" lines in `system.log`: 11, 13 and 16 in D-T, 1 in D-C.
- `ovl_other` ("Query timed out before it could start") equals `TimedOutBeforeProcessing`.
- At the histogram peaks, `[B` is 99.1 % of the live heap.
- `Full GC (… ) ->M` in the frozen GC-log reading: post-GC heap p50 19.7–23.1 GB in D-T and 15.3 GB in D-C.

Full node logs are on `pc89:/mydata/jingsong-oom/a11-B10/logs/<id>/`, gzipped, with `debug.log*` deleted (§ Node).

## What happened

1. **The decoded-request queue plateaued below the failure count.**
   - In all three D-T runs, live `QueryMessage` rose to 110,648 at 22 s and 174,063 at 52 s (`run/D-T-1/histos.jsonl`).
   - It then held between 180 k and 245 k until the cap: peaks 241,821 / 244,562 / 243,560, which is 0.76–0.77 × *N*·*W*.
   - The heap touched its ceiling (used max 32.9–33.2 GB of 33.29 GB). Each Full GC recovered to 20–30 GB.
   - Stage 2 failed at 0.81–0.84 of the window, and the predicted failure count at 31 GiB was 262–267 k (DESIGN §3.2). That count was never reached.
   - The requests that left the queue were dropped at dequeue with "Query timed out before it could start" (`native_transport_timeout` 12 s, a fixed default; 12–16 M per D-T run).
   - The client's `ok` rate was 3.7–8.5 /s against 4.5–5.6 /s in stage 2 at 2 GiB (`case:463`).
   - Not established: why the plateau sits at about 0.77. No arm here tests the role of the 12 s shed or of the fill rate.
2. **The host ran out of memory in every D-T run (environment).**
   - Client JVM RSS was 2.4–3.5 GiB per JVM, 86.7–88.7 GiB for 31 JVMs (`run/<id>/client/client-rss.csv.gz`).
   - The design had planned for 1.47 GiB per JVM, the IC-2 reading (60 s, *N* = 40). The paper check's "≈ 31 × ≈ 3 GiB" was right.
   - With the victim's 37 GB, the total was ≈ 126 GB on a 125.8 GiB host with no swap.
   - In D-T-1 at 21:31 the host showed: 112.6 GB used, 229 MB page cache, PSI memory full avg300 26.9 %, load 170–210 (`run/D-T-1/host-check-21-31.txt`).
   - ssh to pc89 timed out for minutes (`run/D-T-1.coord.out`, 21:16–21:31).
   - pc89's own 2-s sampler stalled for 572 s in D-T-1, 128 s in D-T-2 and 199 s in D-T-3, against 0 s in D-C-1 (13 JVMs, 31 GiB).
   - Consequences: histogram marks were skipped (15, 1 and 10 marks), GCs got longer during the stalls (longest 179 s, 10 s and 43 s), and the clients ended late (last client ended at 1,481 / 1,270 / 1,321 s: `run/<id>/client/*.summary`).
3. **Service loss is unresolved.**
   - The frozen criterion reads G1 `Pause` lines from the shipped GC log. That log (10 × 10 MB, `heap*=trace`) had rotated out everything before *t* = 952–1,109 s (`gc_log_first_t_s`). So the frozen STW figure (0.50–0.77, all < 0.9) covers only the last 90–250 s of each run.
   - Cassandra's `GCInspector` lines in `system.log` (GCs ≥ 200 ms) cover the whole run. With merged intervals they give:
     - D-T-1: **1.00** over the 60 s from *t* = 603 s, with 725 s of GC in 1,200 s.
     - D-T-2: 0.52. D-T-3: 0.76. D-C-1: 0.24.
     - Source: `run/<id>/gcinspector-stw.txt`.
   - D-T-1's window falls inside its host stall (sampler gap of 100 s at 590 s). This is supplementary and not frozen (owner call 1).
4. **Decoded requests stay reachable beyond the client window.**
   - D-C held up to 1.45 × *N*·*W* (183,879) live `QueryMessage`. Stage 2's control held 1.03 at most. IC-2 showed 3.3 × at *N* = 40.
   - The client's outstanding count is bounded by *N*·*W*. One candidate, not tested: a request whose coordinator answered `ReadTimeoutException` (5 s) is still held by its local read task, and the client has already re-sent it. Evidence for this candidate: `err` 1.0–3.2 M per run, ReadStage pending up to 15,718.
   - In D-C the heap also reached 32.9 GB used, and Full GCs returned it to ≤ 15.4 GB.

## V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 repetition | **no**: claimed endpoint 0/3 | `run/D-T-{1,2,3}/verdict.txt` |
| V2 matched control (single run, as briefed) | the control did not reach the endpoint (1/1 `none`); moot, because D-T did not reach it either | `run/D-C-1/verdict.txt` |
| V3 measurement (U independent of K) | yes. U comes from `GC.class_histogram` (live `QueryMessage` and `[B`) and NTR pending. K is `Client.RequestsSize` ≤ E + 1 MiB (833,198,489 B) at every poll. U/*K_N* is 23.9–26.4. | `run/<id>/run.json` (`U_over_KN`, `global_in_use_max`), `histos.jsonl` |
| V5 initiating failure | n/a: there was no OOM. Histograms at the heap peaks show the holder (`[B` 99.1 % of live, one per `QueryMessage`), but there is no failure to attribute. For service loss the GC log covers only the last 90–250 s (finding 3). | `run/<id>/histos.jsonl`, `gc.pauses.gz` |
| V6 default constraints | yes. Every §2.3 key is absent from the yaml (`yaml ok`). The values resolved from `system.log` are receive queue 1 MiB, `throw_on_overload` false, 128 NTR threads, `native_transport_timeout` 12 s and the reserves heap/40 and heap/10 (K max ≈ 832 MB = heap/40). | `run/<id>/yaml-check.txt`, `summary.txt` `resolved` |
| V7 acceptable budget | yes. This is Cassandra's shipped `cassandra-env.sh` default on a 125.8 GiB node with no budget override. The 100 GiB scope is host protection only (`memory.events max` 0). | `run/<id>/readback.json`, `memmax.txt` |

## What differs from stage 2's reading at 2, 4 and 8 GiB

- **Outcome.** Stage 2 had heap OOM in 9/9 runs at 23–53 s, at 0.81–0.84 of the window (`case:442-453`). Here the same scaling (*N* = 10 × H/GiB, *V* = 1.193 × H) gives no OOM in 1,200 s at 31 GiB. The resident request set plateaus at 0.77 × *N*·*W* while requests older than 12 s are shed. The fixed 12 s `native_transport_timeout` and the fill rate do not scale with the heap. The window does.
- **Host.** pc89 has 32 CPUs and 125.8 GiB, against pc72's 40 cores. Here 31 client JVMs and the victim shared the host, against ≤ 8 JVMs in stage 2. The host ran out of memory in every D-T run. Stage 2 had no host stall.
- **GC.** Each Full GC over ≈ 25–30 GB live took 1–3 s outside the stalls (`pause_max_ms`, `gc.pauses.gz`), against ≤ 1 s at 8 GiB. The shipped GC log rotates out most of a 20-minute run at 31 GiB. At 2–8 GiB it covered stage 2's ≤ 5-minute runs.
- **Control.** At 2 GiB stage 2 held ≤ 1.03 × *N*·*W*. Here the control held 1.45 ×.

## Owner calls

1. **D-T-1 service loss.** The frozen GC-log criterion reads `none`, but it covers only *t* ≥ 1,084 s. The post-hoc `GCInspector` reading gives 1.00 STW over 60 s at *t* = 603 s, inside a host memory stall. If that reading is accepted, D-T is 1 SL + 2 none, and the frozen mapping gives **`no – service loss only`** instead of `no – survives`.
2. **Host-memory confound in D-T.** The client JVMs took 87–89 GiB on the victim host. That was forced by pc91 having no LAN path; the paper check's ≈ 3 GiB per JVM was right and IC-2 underestimated it. A D-T rerun with the clients on a separate host that has a LAN link would show whether the survival holds without host stalls. Not run here: it would be a change after a reading.

## Lessons

- Size client memory from a full-length load. IC-2's 60 s at *N* = 40 gave 1.47 GiB per JVM. Over 20 minutes under full backpressure it reached 2.4–3.5 GiB.
- Check the LAN path between the locked nodes before the design. pc91 was in a different CloudLab experiment.
- At a 31 GiB heap, the shipped GC log (100 MB, `heap*=trace`) holds about 2–4 minutes. Base STW criteria for long runs on GCInspector or on a GC log that keeps the whole run, and say so before the freeze.
- On pc89 `Linger=no` stops `--user` scopes 10 s after the last ssh session closes. Keep a session holder open.
- The coordinator's t0 log label says "pc91 clock" and its offset uses pc91's clock; t0 is pc89's. The difference is 5 ms (`clock_pc89_minus_pc91_ms`), so the effect is negligible.

## Node state at the end

- **pc89.** `/mydata/jingsong-oom/a11-B10/` holds 64 MB: `harness/`, `excerpt.sh` and `logs/` (4 runs, IC-1/IC-2, dataset; gzipped, `debug.log*` deleted). The Cassandra copy, node data, pristine data, classes and dumps are deleted.
- **pc91.** `/mydata/jingsong-oom/a11-B10/` holds 180 KB: `harness/` and `logs/` from the `hprof-histo.py` known-answer test.
- **Checks.** On both nodes nothing of mine is running, there is no listener on 9042/7000/7199, and no `a11-b10*` unit remains. `jvm.py leftovers` reported none after every run (`run/<id>/leftovers-pc89.txt`). There is no local holder or waiter. NODE-LOCK is untouched.
- **Limits.** No sysctl or limit was changed. `ulimit -n 100000` applied only inside the node's own shell (stage 2's command).
