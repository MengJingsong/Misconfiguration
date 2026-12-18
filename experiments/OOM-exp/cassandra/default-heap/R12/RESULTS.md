# R12 at the shipped default heap (A11 batch B, W1) — results

| Field | Value |
|---|---|
| Case | **R12** (retry of B11), verified test arm **TB** (condition B): the slow-query monitor keeps finished reads with their distinct 16 MB filter values and renders each into an uncut hex name; one drain never ends under load and its map grows past the 50 + 50 count cap — [case file](../../cases/monitoring_max_operations+traced-render--slow-query-monitor-stacked/monitoring_max_operations+traced-render--slow-query-monitor-stacked.md) |
| Node | `pc34` (`node0.jason92-331069`, 2 × E5-2660 v3, 40 CPUs, 251 GiB, `/dev/shm` 126 GiB), OpenJDK 11.0.33.1 (full JDK), x86_64 |
| Date | 2026-12-17, runs 20:44–21:35 EST; lock `jingsong-a11 R12` (untouched) |
| Budget resolved | heap **31,744 MiB** (`MaxHeapSize=33285996544` = `InitialHeapSize`), direct **15,872 MiB** (`MaxDirectMemorySize=16642998272`), G1, 16 MiB regions (1,984), `ParallelGCThreads`/`ConcGCThreads` 40 — every run's [`vm-flags.txt`](run/D-T-1/vm-flags.txt); [`vm-cmdline.txt`](run/D-T-1/vm-cmdline.txt) `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh` ([`driver.txt`](run/D-T-1/driver.txt): `env -u MAX_HEAP_SIZE -u HEAP_NEWSIZE -u MAX_DIRECT_MEMORY_SIZE`) |
| D-T | **3/3 Java heap OOM at W+165.5, 165.6, 166.8 s**, monitor-attributed **3/3** (dump H_M 96.9–97.1 %: 673–682 kept `SlowOperation`s against the 50 + 50 cap, 623–632 rendered 32 MB names) |
| D-C | **no OOM** (endpoint `none`, ran the full 2,325 s cap: 43,213 reads ok, 0 errors; live heap after Remark 1.4–5.1 GiB, not growing; 0 Full GCs) |
| Category | **yes** ([`run/category.json`](run/category.json)) |
| Frozen design | [`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), sha256 of `DESIGN.md` at freeze `c8aacebf19e3cd47312628934ae8ba01b538538cdf4437cdfe3d3219813d755f` ([`run/design.sha256`](run/design.sha256)) |

Full run data: `pc34:/mydata/jingsong-oom/a11-R12/runs/<run>/` (`driver.txt, client.txt, completions.txt, heapinfo.txt,
threads.txt, ksrv.txt, drains.txt, debug-excerpt.txt`, `system.log`, `stdout.txt`, `dump-*.txt`,
`verdict.json`; the full GC logs were deleted in the cleanup). Excerpts here in [`run/<run>/`](run/) (`verdict.json` from the frozen `verdict.py`, `summary.txt` from stage 2's
`summarize.py`, dump analyses, GC pause/humongous lines, OOM lines, client and heap series every 10 s). Sequence log
[`run/seq.log`](run/seq.log).

## Per-run results

Order as frozen: D-T-1, D-T-2, D-T-3, then D-C-1, one Cassandra JVM at a time, each from the seed tar, fresh `logs/` and a
fresh JVM; no run INVALID, none re-run, no arm added. W = all 13 connections established (`client.txt` `# step 0`). Readings
from each run's `verdict.json` / `summary.txt` unless named.

| | D-T-1 | D-T-2 | D-T-3 | D-C-1 |
|---|---|---|---|---|
| W start (EST) | 20:45:05.9 | 20:48:54.4 | 20:52:42.7 | 20:56:35.2 |
| values / k / N / cap | distinct / 3 / 13 / 2,325 s | same | same | identical / 3 / 13 / 2,325 s |
| monitor line | `max operations 50` | same | same | `max operations 50` |
| ok reads before the endpoint / per s / median latency | 1,926 / 11.6 / 801 ms | 1,827 / 11.0 / 832 ms | 2,049 / 12.3 / 733 ms | 43,213 (whole cap) / 18.6 / 677 ms |
| client errors before the endpoint | 0 (13 `io_error` at the kill) | 0 (13 at the kill) | 0 (13 at the kill) | 0 |
| `RequestsSize` max / paused | 208,000,351 B / 0 | 208,000,351 B / 0 | 208,000,351 B / 0 | 208,000,351 B / 0 |
| drain thread in `popOperations` (`Thread.print`, 5 s) | 30/34 samples (100 % of the last 60 s) | 30/34 (100 %) | 30/34 (100 %) | 444/446 samples (99.6 %; 100 % of the last 60 s) |
| slow-drain messages logged before the endpoint | **0** (the drain never ended) | 0 | 0 | 1, at W+2,335 s after the load stopped (31,667 polled, **1 name**, 31,666 dropped) |
| live heap after Remark/Full GC at W+90 / 120 / 150 s (MiB) | 21,401 / 26,127 / 30,028 | 21,429 / 25,820 / 29,969 | 21,622 / 26,086 / 30,150 | no Remark between W+72 s (2,084) and W+130 s (1,929) |
| live heap max after Remark/Full GC (MiB of 31,744) | 31,687 | 31,623 | 31,628 | 5,113 (W+285 s); last 1,666 |
| humongous regions after GC max (of 1,984) | 1,970 | 1,970 | 1,940 | 1,235 |
| G1 pauses / Full GCs in W | 1,603 / 5 | 1,762 / 3 | 1,795 / 8 | 2,270 / 0 |
| STW share max over 60 s / whole W | 0.219 / 0.106 | 0.221 / 0.109 | 0.227 / 0.113 | 0.021 / 0.015 |
| RssAnon max | 33,651 MiB | 33,653 MiB | 33,688 MiB | 33,639 MiB |
| **endpoint** (`verdict.py`) | **heap_OOM at W+165.5 s** | **heap_OOM at W+165.6 s** | **heap_OOM at W+166.8 s** | **none** (hold end at W+2,326.6 s) |
| heap dump (scanned, then deleted) | 32.12 GB in 22.0 s | 32.13 GB in 21.5 s | 31.75 GB in 21.5 s | none |
| daemon gone (shipped `kill -9` after the dump) | W+189.1 s | W+189.1 s | W+191.1 s | — |

OOM time = the dump file's first appearance (1 s polling, [`dumpwatch.txt`](run/D-T-1/dumpwatch.txt)); the last Full GC
before it ended ≈ 1 s earlier (`gc-pauses.txt`: `Pause Full (G1 Humongous Allocation) 31470M->31470M(31744M)` at uptime
175.3 s in D-T-1). Each D-T `stdout.txt` holds `java.lang.OutOfMemoryError: Java heap space`, `Dumping heap to …`, `Heap
dump file created [32115486177 bytes in 22.004 secs]`, then `# -XX:OnOutOfMemoryError="kill -9 %p"` / `Executing /bin/sh -c
"kill -9 …"` ([`run/D-T-1/oom-stdout.txt`](run/D-T-1/oom-stdout.txt)); no `Requested array size exceeds VM limit`, no bare
`OutOfMemoryError: null`, no `Force heap space` line in any D-T run (`verdict.json` `vm_limit_line_anywhere` false).

**Dumps at failure** (stage 2's `holders.py` / `owners.py` / `hprof_oome_thread.py`, unchanged; [`run/D-T-1/dump-holders.txt`](run/D-T-1/dump-holders.txt),
[`dump-owners.txt`](run/D-T-1/dump-owners.txt), [`dump-oome-thread.txt`](run/D-T-1/dump-oome-thread.txt); same files for D-T-2, D-T-3):

| | D-T-1 | D-T-2 | D-T-3 |
|---|---|---|---|
| dump total (shallow) | 30,602 MiB | 30,621 MiB | 30,256 MiB |
| `holders.py` H_M / H_F / H_R / H_L / H_O / unreachable | **97.1** / 0.6 / 0 / 0 / 0.2 / 0.3 % | **96.9** / 0.6 / 0 / 0 / 0.4 / 0.2 % | **96.9** / 0.6 / 0 / 0 / 0.4 / 0.3 % |
| `owners.py` M / F / Q | 97.0 / 0.5 / 0.3 % | 96.8 / 0.5 / 0.5 % | 96.8 / 0.5 / 0.5 % |
| kept `SlowOperation` / `FailedOperation` (slow queue count) | **682** / 2 (50) | **681** / 2 (50) | **673** / 2 (50) |
| names (`byte[32,000,058]`) in M | **632** (19,287 MiB) | **631** (19,257 MiB) | **623** (19,013 MiB) |
| values (`byte[16,000,000]`) in M / F | 684 (10,437 MiB) / 10 | 683 (10,422 MiB) / 10 | 675 (10,300 MiB) / 10 |
| OOME-initiating thread | a `ReadStage` thread in `Hex.bytesToHex` ← `QueryCancelledException.<init>` ← `ReadCommand$QueryCancellationChecker.maybeCancel` (a read aborted at its 5 s deadline rendering its command) | same | same |
| B1 attribution (H_M ≥ 60 % with ≥ 10 names, or OOME thread in `MonitoringTask`) | **yes** (dump) | **yes** | **yes** |

The monitor held 673–682 finished reads (50 in the slow queue, 623–632 already polled into the running drain's map) —
6.7–6.8 × the 50 + 50 count contract — and 623–632 uncut hex names: 29.3–29.7 GiB, 96.9–97.1 % of the dump. The
initiating allocation was the read-abort render Q (stage 2 §3.4), whose own arrays were 0.3–0.5 % of the dump: once the heap
was full, reads passed the 5 s deadline and the next 64 MB render failed. That is the last allocation, not the holder; the
frozen B1 test counts the dump shares (as in stage 2's `TB-1`, also a `QueryCancelledException.<init>` OOME thread with
H_M 84 %).

**D-C-1** ([`run/D-C-1/`](run/D-C-1/)): the same shape with identical values ran the whole frozen cap with no OOM and no error (`verdict.json`
`endpoint: none`, `first_oom_line` null, no dump, [`oom-stdout.txt`](run/D-C-1/oom-stdout.txt) empty). The drain thread also never left
`popOperations` under load (99.6 % of 446 samples). It was the same never-ending drain as in D-T, but every polled read had the same
name, so it merged into **1 entry**: the one slow-drain message, logged 10 s after the client stopped, reports 31,667 operations,
1 name and 31,666 dropped ([`drains.txt`](run/D-C-1/drains.txt)). The heap after Remark stayed between 1.4 and 5.1 GiB for 38 minutes
(peak 5,113 MiB at W+285 s; 1.9–2.3 GiB from W+850 s; last 1,666 MiB). There were 0 Full GCs and STW60 was 0.021.
The dead 32 MB hex renders (`pop-hex` in 25 % of samples) were reclaimed by marking cycles. The only difference from D-T
is distinct versus identical values, so the kept bytes come from distinct names.

## V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 repetition (3 clean starts) | **yes, 3/3** (attributed 3/3) | D-T-1..3 `verdict.json`: heap_OOM at W+165.5 / 165.6 / 166.8 s, `attributed` true (dump); fresh data, logs and JVM each ([`run/seq.log`](run/seq.log)) |
| V2 matched control (single run) | **yes** (single control) | D-C-1 `verdict.json`: `none` over the full 2,325 s cap with identical values (same N, k, S, cap, budget, build): 1 name kept against D-T's 623–632, live heap not growing, 0 errors |
| V3 measurement (U independent of K) | **yes** | U_count = 673–682 kept operations (dumps) vs C = 50 + 50; U_bytes 29.3–29.7 GiB of names and values held by `MonitoringTask$SlowOperation` (owners M 96.8–97.0 %); live heap after Remark rising ≈ 240 MiB/s to W+90 s and ≈ 140 MiB/s after, to 31,623–31,687 MiB; K = `RequestsSize` ≤ 208,000,351 B (13 in-flight values) < heap/10 = 3,328,599,654 B, `PausedConnections` 0 — the in-flight control never saw the kept values |
| V5 initiating failure | **yes** | `stdout.txt` `java.lang.OutOfMemoryError: Java heap space` + shipped dump + `kill -9` per run; OOME thread from the dump (`hprof_oome_thread.py`); dumps show the claimed holder (`SlowOperation` → command → value, cached names, 50 queued + 623–632 in the drain's map); GC log: back-to-back `Pause Full (G1 Humongous Allocation)` with 31.0–31.5 GiB left |
| V6 default constraints | **yes** | shipped `conf/` byte-identical to the base (no `conf.diff`), monitor line `max operations 50` in every run ([`montask.txt`](run/D-T-1/montask.txt)), `slow_query_log_timeout` 500 ms, `read_request_timeout` 5,000 ms, debug logging on, native in-flight heap/10 and heap/40 resolved at 31,744 MiB, frame 16 MiB, `JVM_EXTRA_OPTS` empty |
| V7 acceptable budget | **yes** | the shipped default itself: 31,744 MiB heap / 15,872 MiB direct resolved by `cassandra-env.sh` (G1 branch); no container memory limit ([`jvmpy-proc-start.json`](run/D-T-1/jvmpy-proc-start.json): `memory.max` max, `oom_kill` 0) |

V4 (intervention `IB`, `monitoring_max_operations=0`) was not part of this re-run (brief: D-T and D-C only).

## What differs from stage 2's reading at the lower budget

- **Same endpoint and holder, ≈ 4.5–7 × faster than the aarch64 extrapolation.** Stage 2 (`ms0640`, aarch64, k = 2): `TB`
  heap OOM 5/5 at 23–37 s (2 GiB), 71 s (4 GiB), 124–127 s (8 GiB), > 180 s (12 GiB; 96 % full at the hold end). PC
  extrapolated ≈ 490–580 s at 31,744 MiB from those rates (55–65 MiB/s). Here (`pc34`, x86, k = 3) the drain rendered
  ≈ 5 names/s (IC-T: 272 names in ≈ 54 s; D-T: 623–632 in ≈ 160 s) against ≈ 1.4/s on `ms0640`, so the map filled the 15.5 ×
  larger heap in **165.5–166.8 s** — less time than stage 2 needed for 8 GiB. The fill is linear in kept names (≈ 3 regions
  each), as the design arithmetic said (≈ 630 names predicted, 623–632 found).
- **The count contract is exceeded 6.8 ×, not 1.2 ×.** `TB4-1` at 4 GiB kept 119 operations (53 names); here 673–682
  (623–632 names). The count cap of 50 per queue bounds neither the drain's map nor its bytes at any heap.
- **Attribution 3/3 instead of 3/5.** Stage 2's two unattributed OOMs (`TB-2`, `TB-5`) were start-up bursts of reads
  aborted at the 5 s deadline on a cold aarch64 node (Q 31–51 %). At k = 3 on this CPU reads take 0.7–0.8 s, no read was
  aborted before the heap was full, and Q is ≤ 0.5 % of every dump (as in 3-b's `pc82`: Q 0 %).
- **The VM-limit flavour stayed outside W.** With load on, no drain ended (0 slow-drain messages in every D-T run), so the
  `getLogMessage` builder past 2³¹ (bare `OutOfMemoryError: null`, PC §3) did not occur; it occurred once in the pre-freeze
  instcheck IC-T after the client stopped (queue emptied, drain ended with ≈ 400 names), during the shutdown — recorded
  there, not a reading ([`run/IC_pre/IC-T/oom-after-hold-stdout.txt`](run/IC_pre/IC-T/oom-after-hold-stdout.txt)).
- **Predictions (DESIGN §4):** endpoint, attribution, OOM time (central 140 s, band 110–300 s), names (≈ 630), no drain
  message, `RequestsSize` ≤ 208 MB: all inside. STW60 0.22–0.23 (predicted < 0.5); Full GCs 3–8, all in the last ≈ 3 s.
  D-C (§4): no OOM, 1 name per drain, queue full with drops, no Full GC, STW60 ≤ 0.05, ≈ 17 ok/s, 0 errors —
  all met (18.6/s, STW60 0.021). Two readings fell outside the frozen description. First, the heap after Remark peaked at
  5,113 MiB (W+285 s), above the predicted ≤ 3 GiB, but did not grow. Second, there was one drain message instead of a series,
  because the identical-value drain also never ended under load.

## Deviations and limits

- Node `pc34` (x86_64, 40 CPUs), not stage 2's `ms0640` (aarch64, 8 cores); k_sel = 3 by the frozen calibration rule on
  this node (stage 2: 2; 3-b on `pc82`: 3). The OOM time is therefore not comparable to stage 2's; the mechanism and holder are.
- **Launch mistake before the first run (no JVM started, no reading):** the first `seq.sh` launch (20:44:37) was started by an
  `ssh` command line that itself contained the string `CassandraDaemon`, so `run.sh`'s preflight (`pgrep -f
  '[C]assandraDaemon'`) matched that shell and aborted all four specs at once (`DONE busy`, no JVM, 0.07 s in total). The four
  empty run folders and that `seq.log` are kept in [`run/preflight-abort-1844/`](run/preflight-abort-1844/); the sequence was
  relaunched unchanged from a script file ([`harness/launch.sh`](harness/launch.sh)) at 20:44:54. Not a re-run of any arm.
- `harness/excerpt.sh` (copies small excerpts and calls the frozen `verdict.py`; no analysis logic) was written after the
  freeze; its OOM-line `grep` was narrowed once (it first caught `CompileCommand` lines naming `OutOfMemoryError`), before any
  excerpt was used here.
- Added instruments only (`gccollect.sh`, `jvm.py proc`, debug excerpt); stage 2's U_h (humongous regions after every GC) is
  reported but over-counts dead names at this heap (DESIGN §3.2 (b)); the live reading is the heap after Remark / Full GC.
- No dump kept (each scanned on the node in ≈ 15 s and deleted; analyses kept). No script, band, cap or mapping changed after
  a reading; no owner call; no re-run; no extra arm.

## Analysis scripts

Known answers before the freeze: [`run/kat-prefreeze-node.txt`](run/kat-prefreeze-node.txt) (28/28 on `pc34`),
[`run/kat-prefreeze-local.txt`](run/kat-prefreeze-local.txt) (28/28); the stage-2 dump scripts on a real 14.46 GB dump of this
build under the D-T load ([`run/IC_pre/IC-T/`](run/IC_pre/IC-T/)); real instchecks [`run/IC_pre/`](run/IC_pre/) (`CAL-a`,
`CAL-b`, `IC-T`). Hashes of the harness as run: [`run/harness.sha256`](run/harness.sha256) (node copy identical,
[`run/harness-node.sha256`](run/harness-node.sha256)); stage 2's nine scripts byte-identical ([`harness/stage2-orig.sha256`](harness/stage2-orig.sha256)).

## Lessons

1. For a holder whose growth rate is CPU-bound and heap-independent (one drain thread rendering), the shipped heap only
   delays the OOM linearly; on a faster CPU the 31 GiB default fell in under 3 minutes. Scale the cap by the heap, not the
   load, and predict the time from a short instcheck at the target budget rather than from another architecture's rate.
2. At a 31 GiB G1 heap, "humongous regions after each GC" counts dead 32 MB strings until a marking cycle (IHOP 70 %); read
   the live set after Remark / Full GC.
3. A drain that ends after the load stops produces the VM-limit flavour (bare `OutOfMemoryError: null` from the 2³¹ builder)
   during the shutdown: a stop rule must bound the endpoint to the load window, or a survivor is misread as an OOM.
4. Never put the daemon's name in the `ssh` command line that launches a driver whose preflight greps for it; launch from a
   script file.

## Node state

`pc34`, checked 21:37 EST: no Cassandra JVM, client, monitor, sampler or `a11r12-*` scope of mine. Ports 7000/7199/9042 are
free (`jvm.py leftovers`: `listening` empty). The only processes of this user apart from systemd are a 5-day-old `tail -F
/mydata/jingsong-oom/old-branches/…` pipeline belonging to another worker, left alone. The holder `sleep` was stopped
(`holder.pid` removed). The local `ssh pc34` holder had ended at its time limit, and no local `pc34` process remains. All heap
dumps were scanned and deleted, and `/dev/shm/a11r12` was removed. The distribution copy `cassandra/`, `seed/data.tar` and every
run's `gc.log*`/`gcarch/` were deleted (GC excerpts kept in `run/<run>/`). `/mydata/jingsong-oom/a11-R12/` is now **67 MB**, of which
IC-T's `system.log` and `stdout.txt` are 32 MB each. `/mydata/s4/cassandra-base` was not modified and `/mydata/s4/NODE-LOCK/owner`
(`jingsong-a11 R12 …`) was left untouched. Nothing ran in the repository.
