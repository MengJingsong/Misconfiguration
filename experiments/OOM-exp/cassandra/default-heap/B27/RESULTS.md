# B27 at the shipped default budget (A11 batch B, W1) — results

| Field | Value |
|---|---|
| Case | B27 — [case file](../../cases/native_transport_receive_queue_capacity--v5-per-connection-allowance-outside-reserves/native_transport_receive_queue_capacity--v5-per-connection-allowance-outside-reserves.md): v5 per-connection 1 MiB receive-queue allowance outside the in-flight reserves × unlimited connections; `SELECT … ALLOW FILTERING` with a 125,000-byte value, *W* = 7 per connection |
| Node | **victim `pc75`** (`node3`, 40 cores, 125 GiB, kernel 5.15.0-203, OpenJDK 11.0.33, 10 GbE); **client node `pc82`** (`node1`). The assigned victim `pc72` hard-reset three times under LAN ingress before the freeze and is still down (DESIGN §0 E1). Lock `jingsong-a11 B27` checked before every lifetime on the nodes in use, untouched |
| Date | 2026-12-17, 20:19–22:45 EST; instcheck IC-2 21:22, frozen 21:30, runs 21:30:48–22:29:50 EST ([`run/queue.log`](run/queue.log)) |
| Budget resolved | **heap 31,744 MiB / direct 15,872 MiB, G1** in every run, from the running JVM: `MaxHeapSize = 33285996544`, `MaxDirectMemorySize = 16642998272`, `UseG1GC = true` ([`run/DT-1/V-flags.txt`](run/DT-1/V-flags.txt), same in DT-2, DT-3, DC-1, IC-2); command line `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh` ([`run/DT-1.driver.txt`](run/DT-1.driver.txt) "jvm readback"); launch environment without `MAX_HEAP_SIZE`/`HEAP_NEWSIZE` ([`run/DT-1/V-launch-env.txt`](run/DT-1/V-launch-env.txt)) |
| D-T | **0/3** heap OOM: `NONE` through 600 s of load in DT-1, DT-2, DT-3 (54,250 connections each, all connected); max 60-s stop-the-world 0.34–0.38, no GC service loss |
| D-C | **0/1** (`NONE`, 15,500 connections, 600 s; max 60-s STW 0.23–0.24) |
| Category | **no – survives** (`verdict.py`, frozen readings: [`run/verdict.json`](run/verdict.json); second GC reading, owner call 2: [`run/verdict-gcfull.json`](run/verdict-gcfull.json), same category). **Condition:** remote clients over one 10 GbE link (see "What differs") |
| Frozen design sha256 | `e211f6e636368fa4f4fab3585ba14057cb74f462203b8a66bd3959758c1d4861` ([`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), [`run/design-freeze-sha256.txt`](run/design-freeze-sha256.txt)); three owner calls (below) |

Design: [`DESIGN.md`](DESIGN.md) (= DESIGN.FROZEN.md). Harness: [`harness/`](harness/) (stage-2 originals in
`harness/stage2-orig/`; frozen sha256 in [`run/harness-sha256.txt`](run/harness-sha256.txt), unchanged on pc75 after the
runs; scripts added after the freeze in [`run/harness-sha256-postfreeze.txt`](run/harness-sha256-postfreeze.txt)).
Excerpts: [`run/`](run/) (1.7 MB). Full run data: `pc75:/mydata/jingsong-oom/a11-B27/logs/` (60 MB after trimming; GC logs,
`system.log`, histograms, polls gzipped there) and `pc82:/mydata/jingsong-oom/a11-B27/logs/` (15 MB, client logs).

## Scaling used (frozen before the first run, DESIGN §4.2)

Stage 2's own rule, unchanged: **N = 1,750 connections per GiB of heap** for the test arm (3,500 / 7,000 / 14,000 at 2 / 4 /
8 GiB), **500 per GiB** for the control (1,000 at 2 GiB). At H = 31 GiB: **D-T 54,250 connections** (offered window
54,250 × 7 × 125,074 B = 47.50 GB = 1.427 × heap, as T2/T4/T8), **D-C 15,500** (13.57 GB = 0.408 × heap, as C2). *W* = 7,
value 125,000 B, 200,000 rows, statement, client JVM flags, warm-up and the 30-s histogram schedule unchanged; load phase
600 s (stage 2: 240 s). Client packaging only: 2,000 connections per client JVM (28 JVMs for D-T, 8 for D-C), one client
node, its port range widened (DESIGN §0 E2–E3).

## Per-run table

From each run's `class.json` (frozen `b27class.py`), `run.json` and polls; tabulated by `harness/tabulate.py`.

| Run | Arm | N (connected) | Class | max60 STW excl / all, frozen | max60 STW, 2nd reading | full GCs (load) | longest pause | heap used max | live heap at histograms (t ≥ 60 s) | `QueryMessage` live (t ≥ 60 s) | NTR pending max | client ok / timed-out-before-start / read-timeout | NIC rx in 600 s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DT-1 | D-T | 54,250 (54,250) | `NONE` | 0.358 / 0.358 (log from *t* = 502 s only) | ≥ 0.334 (GCInspector lower bound) | 135 | 1,240 ms | 32.9 GB | 14.3–28.8 GB | 111,126–148,347 | 129,008 | 3,921 / 4,275,131 / 1,373,427 | 706.1 GB |
| DT-2 | D-T | 54,250 (54,250) | `NONE` | 0.355 / 0.355 (from 517 s) | 0.363 / 0.371 (full log) | 134 | 1,175 ms | 32.9 GB | 14.4–30.9 GB | 111,677–150,728 | 123,657 | 6,289 / 4,180,002 / 1,451,001 | 705.1 GB |
| DT-3 | D-T | 54,250 (54,250) | `NONE` | 0.342 / 0.342 (from 521 s) | 0.363 / 0.383 (full log) | 133 | 1,175 ms | 33.0 GB | 11.9–30.6 GB | 92,188–146,338 | 127,054 | 7,433 / 4,264,400 / 1,333,824 | 708.1 GB |
| DC-1 | D-C | 15,500 (15,500) | `NONE` | 0.229 / 0.229 (from 455 s) | 0.237 / 0.237 (full log) | 89 | 911 ms | 32.9 GB | 14.2–27.9 GB | 109,138–140,772 | 108,363 | 3,645 / 3,434,159 / 1,284,633 | 618.1 GB |

Sources: [`run/DT-1/class.json`](run/DT-1/class.json), [`run/DT-1/run.json`](run/DT-1/run.json) (`histos`, `client`,
`ntr_pending_max`, `heap_used_max`), [`run/DT-1/histo-top.txt`](run/DT-1/histo-top.txt), [`run/DT-1/cg-poll.csv.gz`](run/DT-1/cg-poll.csv.gz)
(`nic_rx_bytes`), [`run/DT-1.gcfull.json`](run/DT-1.gcfull.json); the same files for DT-2, DT-3, DC-1, and
`run/<run>-gcfull/class.json` for the second reading. Full-GC counts: GCInspector "G1 Old Generation" lines during the load
(`gcfull.json` `gcinspector.full_gcs`; DT-2/DT-3/DC-1 agree with the full GC log, `gcfull.full_gcs_non_instrument`).

Common to all four runs ([`run/DT-1/run.json`](run/DT-1/run.json) and the others): no `OutOfMemoryError` line (`first_oom`
null), no `Requested array size` line, scope `oom_kill` 0 and `memory.events` all 0 (scope max 42.8–50.3 GB of 80 GiB),
empty `dmesg-oom.txt`, direct memory ≤ 5.8 GB, global reserve in use (*K*) ≤ 22 B, no "breached limit" line, client
`warned` 0, `ovl_bytes` 0, `refused` 0, `PausedConnections` 0, every connection established (`connected` = N). No heap dump
was written (no OOM), so no `hprof-histo.txt`. Nothing is INVALID (`invalid` [] in every `class.json`).

## What happened (readings)

1. **The resident set plateaued below the threshold.** By the second histogram (*t* ≈ 51 s) the decoded-request count had
   reached its plateau, and it stayed there for the rest of the 600 s: 92,000–151,000 live `QueryMessage` in D-T (1.7–2.8
   per server connection, `run.json` `qm_per_server_conn`), 109,000–141,000 in D-C (7.0–9.1 per connection), against the threshold R\* ≈ 256,000 (DESIGN §4.1).
   The live heap after each histogram's full GC was 11.9–30.9 GB, never the 33.3 GB limit; `[B` was 85–98 % of it
   ([`run/DT-2/histo-top.txt`](run/DT-2/histo-top.txt)).
2. **The link capped the load.** Every D-T run took in 705–708 GB in 600 s = **1.18 GB/s**, the 10 GbE line rate (the raw TCP
   test measured 1.17–1.18 GB/s, [`run/NETDIAG-2`](run/NETDIAG-2)). D-C took 618 GB (1.03 GB/s). A request older than
   `native_transport_timeout` (12 s) is answered "timed out before it could start" when it is dequeued
   (`Dispatcher.java:357-368`); here 4.18–4.28 million of them in each D-T run. With ≈ 9,400 requests/s arriving, 12–17 s of
   residence holds ≈ 113,000–160,000 requests, which is the plateau observed. DESIGN §4.4 described this bound; DESIGN §4.5
   (revised after IC-2) predicted that it would be broken. It was not broken.
3. **More connections did not mean more held memory.** D-T offered 3.5 × the window of D-C, but the NTR queue reached only
   1.14–1.19 × D-C's maximum (123,657–129,008 vs 108,363). The peak live `QueryMessage` count was 1.04–1.07 × D-C's. The
   extra connections of D-T are held in client and kernel buffers. They do not reach the heap faster than the link
   delivers them.
4. **No GC service loss.** The heap stayed near full: 133–135 full GCs in 600 s in D-T (89 in D-C), pauses up to 1.24 s, and
   178–180 s of stop-the-world in total (GCInspector, `gcfull.json` `stw_s_in_load`). The worst 60-s window was 0.36–0.38
   stop-the-world in D-T, below the 0.90 rule.
5. **No useful service, though, in either arm.** Clients received 3,645–7,433 successful responses in 600 s (6–12/s,
   `run.json` `ok_per_s`). Everything else was a 12-s queue-age answer or a 5-s read timeout. The frozen mapping does not
   count this as an endpoint, because the node stays up and the GC rule is not met. It is reported as a finding.

## V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 Repetition | **no** (endpoint not reproduced) | DT-1..3 from clean lifetimes (fresh node folder, restored data, fresh JVM): 3/3 `NONE`. The repetition is consistent, but it is a repetition of survival ([`run/verdict.json`](run/verdict.json)) |
| V2 Matched control (single) | yes, 0/1, **not discriminating** | DC-1: same build, budget, data, statement, client, instruments; stage-2 control ratio (500/GiB). `NONE`, no service loss. With D-T also `NONE`, the control cannot separate the arms ([`run/DC-1/class.json`](run/DC-1/class.json)) |
| V3 Measurement | yes (no failure to measure) | Live `QueryMessage` and `[B` from 18 histograms per run, NTR pending, *K* = global reserve in use ≤ 22 B (no reserve charged: the per-connection allowance path, case file §3.1), NIC ingress, client counters ([`run/DT-1/run.json`](run/DT-1/run.json), [`run/DT-1/jmx-poll.csv.gz`](run/DT-1/jmx-poll.csv.gz)) |
| V5 Initiating failure | **no** | no `OutOfMemoryError` and no dump in any run ([`run/DT-1/class.json`](run/DT-1/class.json) `first_oom` null) |
| V6 Default constraints | yes | yaml diff = cluster name, addresses, seeds, directories, `auto_snapshot`, `rpc_address` ([`run/DT-1/V-yaml.diff`](run/DT-1/V-yaml.diff)); `cassandra-env.sh`, `jvm-server.options`, `jvm11-server.options` identical to the base ([`run/DT-1/V-env.diff`](run/DT-1/V-env.diff) empty); resolved: receive queue 1 MiB, in-flight reserves null, connection limits −1/−1, `native_transport_timeout` 12 s, 128 NTR threads, `read_request_timeout` 5000 ms, `concurrent_reads` 32 ([`run/DT-1/summary.txt`](run/DT-1/summary.txt) "resolved" lines, [`run/DT-1/V-nodeconf.txt.gz`](run/DT-1/V-nodeconf.txt.gz)) |
| V7 Acceptable budget | yes | the shipped default as `cassandra-env.sh` resolves it on a 125 GiB node (flags above) |

## Owner calls

1. **Victim and client nodes changed before the freeze (DESIGN §0 E1–E3).** The brief named victim pc72 with clients pc75 and
   pc82. pc72 hard-reset three times within about 1 s of LAN ingress: twice at the start of IC-1, and once in a plain TCP
   test without Cassandra (`harness/netdiag.py`). It has been unreachable since about 20:53 EST ("No route to host" at 22:00).
   I moved the victim to pc75, the same class of machine, and put all clients on pc82. Because there is only one client
   node, the clients run 2,000 connections per JVM (stage 2: 500), and pc82's port range was widened and then restored. The
   owner should decide whether this reading stands for B27.
2. **GC logs were archived after the freeze, and the GC rule was read a second time.** The shipped GC logging keeps 10 files
   of 10 MB each. At this load that holds only the last 80–145 s of a 600-s run. The frozen `b27class.py` therefore read
   pauses from *t* ≈ 455–521 s on ([`run/DT-1.gcfull.json`](run/DT-1.gcfull.json) `gclog_first_pause_s`). I made two
   additions; neither changes the JVM, a band, the frozen scripts or the verdict mapping:
   - From DC-1 on, `harness/gc-archive.sh` copied every GC log file aside during the run.
   - `harness/gc-full.py` runs the frozen `b27class.py` unchanged on the complete log (DT-2, DT-3, DC-1). For DT-1, whose
     early log is lost, it gives a lower bound from Cassandra's GCInspector lines in `system.log`; those cover ≥ 200 ms
     collections, which were 90 % of the logged pause time where both sources overlap.

   The frozen outputs are kept beside the second ones ([`run/verdict.json`](run/verdict.json),
   [`run/verdict-gcfull.json`](run/verdict-gcfull.json)). The category is the same under both. The second reading is
   0.24–0.38 against the 0.90 rule.

3. **Filing wording.** The mechanical category is *no – survives*. It is conditional on the 10 GbE client path (next
   section); the owner may prefer *mixed / conditional* in the index.

## What differs from stage 2's reading at the lower budget

Stage 2 (pc91, case file §3.2) found heap OOM 3/3 at every budget it tried: 2 GiB / 3,500 connections (46–94 s), 4 GiB /
7,000 (35–97 s) and 8 GiB / 14,000 (64–86 s). The dump held `byte[125000]` at ≥ 94 % of the heap, and the 1,000-connection
control at 2 GiB survived 0/3. Here the same connections-per-GiB rule at 31 GiB gave 0/3. The difference is the topology,
not the budget arithmetic:

- **Ingress.** Stage 2 ran its clients on the victim over loopback, where ingress was never the limit. The clients cannot
  sit on the victim at 54,250 connections (≈ 95 GB of client JVMs, DESIGN §4.3), so every byte here crossed one 10 GbE
  link. Ingress was capped at 1.18 GB/s.
- **Queue age.** Because of the 12-s queue age, the resident request count is about ingress × 12–17 s; it grows with the
  ingress rate, not with the number of connections. To reach R\* the node would need about 32 GB of values resident
  within that time, i.e. ≈ 1.9–2.7 GB/s of ingress (≈ 15–21 Gb/s: a faster NIC, several NICs, or loopback clients).
- **The 2–8 GiB OOMs.** Stage 2's lower budgets needed only ≈ 0.17 GB/s (2 GiB) to ≈ 0.7 GB/s (8 GiB) by the same arithmetic (R\* × 125 KB / 12 s). Their
  loopback ingress was above those rates, so the bound never held them back, which is consistent with their OOMs.

So the mechanical category is *no – survives*, **conditional on a 10 GbE client path**. The owner may want to file it as
*mixed / conditional* in the index wording. The frozen mapping (§7) says the category stays mechanical and that the
condition is stated beside it, as done here.

## Findings

- **No OOM at the shipped default with remote clients on 10 GbE.** At 54,250 connections (1,750/GiB) the run is ingress-bound
  at 1.18 GB/s. The live heap plateaus at 0.36–0.93 × heap with 92,000–151,000 decoded requests, below R\* ≈ 256,000.
- **The node is useless to clients, but not by GC.** Under the flood it answers 6–12 requests/s successfully out of
  ≈ 9,400/s offered, at 30 % stop-the-world. That is denial of service by queue-age timeouts, not an outcome class of the
  frozen design.
- **The pre-freeze revision of the predictions was wrong.** In the 60-s instcheck IC-2 (4,000 connections), 18
  `QueryMessage` per connection were live at *t* = 40 s, during the first fill. In the 600-s runs it was 1.7–2.8 per
  connection. The original NIC-bound prediction (DESIGN §4.4) was right; the revised one (§4.5, likely OOM) was not.
- **pc72 resets under LAN ingress even without Cassandra.** It went down within about 1 s at the start of a raw TCP test.
  pc75 sustained the same test at 1.18 GB/s. This is a host fault worth reporting to the testbed.
- **The shipped GC log rotation (10 × 10 MB) is too small for a 31 GiB G1 heap under full-GC churn.** It holds only the last
  80–145 s of a run.

## Lessons

- Before the freeze, check that the shipped log rotation keeps the whole load phase (GC log, debug log) at the intended
  load. A one-minute instcheck does not show the wrap.
- Do not revise predictions from the first 40 s of a short instcheck: the fill transient differs from the plateau.
- For a case whose held memory is bounded by arrival rate × a timeout, the client path (loopback vs NIC bandwidth) is part of
  the design, not the environment. State the ingress the threshold needs (here ≈ 2.7 GB/s) before choosing the topology.
- Budget client RAM per connection. At 2,000 connections per JVM, NativeFlood needed ≈ 3.4–3.9 GB per JVM; pc82 ran D-T
  with 28 JVMs at up to 108 GB RSS, with `MemAvailable` down to 9.5 GB ([`run/DT-1/clients-node1/client-node.csv`](run/DT-1/clients-node1/client-node.csv)).

## Node state at the end

- **pc75:** `/mydata/jingsong-oom/a11-B27/` 60 MB (logs, harness, classes; the Cassandra copy, node data and
  `data.pristine` deleted), no Java process, nothing listening on 9042/7000/7199, port range untouched (`32768 60999`).
- **pc82:** `/mydata/jingsong-oom/a11-B27/` 15 MB (client logs, harness, classes; Cassandra copy deleted), no client process,
  port range restored to `32768 60999` ([`run/ports.txt`](run/ports.txt)).
- **pc72:** unreachable since about 20:53 EST. Its `/mydata/jingsong-oom/a11-B27/` (Cassandra copy, `data.pristine`, node
  data, crashed IC-1 logs) **could not be trimmed**, and nothing was changed there before the crashes (no sysctl).
  `/mydata/s4/cassandra-base` was never modified, and the lock file was never changed.
