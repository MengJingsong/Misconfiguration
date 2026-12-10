# B23 at the shipped default heap (A17, W1) — results

| Field | Value |
|---|---|
| Case | **B23** (OC-147), verified test arm **T**: non-replica coordinator n1, one replica (n3) down, CL=ONE 64,000 B writes from 200 `cassandra-stress` threads; hint tasks queue on n1's MutationStage while `checkHintOverload` never fires — [case file](../../cases/maxHintsInProgress--uncharged-destination-hint-backlog-non-replica-coordinator/maxHintsInProgress--uncharged-destination-hint-backlog-non-replica-coordinator.md) |
| Node | `pc89` (`node2.jason92-330682`, 2 × E5-2667 v2, 32 CPUs, 125.8 GiB, `/dev/shm` 63 GiB, `/mydata` rotational, `dd … conv=fdatasync` 27.6 MB/s), OpenJDK 11.0.33.1 (JRE; JDK 8 `jcmd`/`javac`) |
| Date | 2026-12-10, 01:30–02:42 EST (runs); lock `jingsong-a17 B23` (checked by every `run.sh`, untouched) |
| Budget resolved | n1 heap **31,744 MiB** (`MaxHeapSize=33285996544`), direct **15,872 MiB** (`MaxDirectMemorySize=16642998272`), G1, 16 MiB regions, `ParallelGCThreads` 32 — every run's [`n1-vmflags.txt`](run/D-T-1/n1-vmflags.txt); [`n1-cmdline-excerpt.txt`](run/D-T-1/n1-cmdline-excerpt.txt) `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh` ([`driver.log`](run/D-T-1/driver.log): `n1 env: MAX_HEAP_SIZE=<unset> HEAP_NEWSIZE=<unset> MAX_DIRECT_MEMORY_SIZE=<unset>`); `MaxHintsInProgress` **4,096** (128 × 32 cores, [`poll1.err`](run/D-T-1/poll1.err)) |
| D-T | **0/3 heap OOM** (D-T-1/2 to the 1,200 s cap; D-T-3 to L+1,060 s, stress done + 120 s with the backlog drained below C); 3/3 **GC service loss** (safepoint-stopped ≥ 99.4 % of every minute for 6–17 min, heap after Full GC up to 31,628 MiB = 99.6 % of 31,744 MiB), K max 257.7–259.6 k hint tasks (U/C ≈ 63), 0 hint refusals; n1 recovers once the client has exhausted its writes |
| D-C | **0/1 OOM**: alive at the storage stop (L+53 s, 424,328 writes acked), K ≤ 2, old gen after GC 0 MiB, STW60 0.004 |
| Category | **no – service loss only** ([`run/category.json`](run/category.json)) |
| Frozen design | [`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), sha256 of `DESIGN.md` at freeze `9929edc668af82ddb18e219bf7e06ccbbe79ced96216bcdae33f946e87bb2493` ([`run/design.sha256`](run/design.sha256)) |

Full run data: `pc89:/mydata/jingsong-oom/a17-B23/<run>/` (`logs/` with `driver.log, poll1.log, poll2.log,
hints-rss.log, shm.log, mem.log, dumpfile.log, stress-stdout.txt, stress-main.log, n1-vmflags.txt, jvmpy-proc-*.json`;
`n1/logs/` and `n2/logs/` with `gc.log*, system.log, debug.log, stdout.txt, conf.diff`). Excerpts here in
[`run/<run>/`](run/) (`summary.txt` from stage 2's `summary.py`, `verdict.json` from the frozen `verdict.py`, poll every
5 s, GC excerpt, stress tail and error kinds, gossip up/down, `stw-timeline.txt`). Sequence log [`run/seq.log`](run/seq.log).

## Per-run results

Order as frozen: D-T-1, D-C-1, D-T-2, D-T-3. Every run from fresh run and data directories and fresh JVMs, one cluster at
a time; no run was INVALID, none re-run. L = load start. Readings from each run's `verdict.json` / `summary.txt` unless
named; per-minute STW share, Full GCs, heap after the last Full GC and K from `stw-timeline.txt` (§ "Analysis added
after the freeze").

| | D-T-1 | D-C-1 | D-T-2 | D-T-3 |
|---|---|---|---|---|
| load start (EST) | 01:32:48 | 01:56:00 | 02:00:19 | 02:23:44 |
| `MaxHintsInProgress` C (JMX) | 4,096 | 4,096 | 4,096 | 4,096 |
| K > C at | L+9.3 s | never (K max 2) | L+8.3 s | L+9.3 s |
| K max (U/C) | 259,604 (63.4) | 2 | 259,504 (63.4) | 257,683 (62.9) |
| hint refusals (`OverloadedException` / "Too many in flight hints") | **0** | 0 | **0** | **0** |
| JMX Write `Unavailables` (n2 marked DOWN by n1's gossip) | 780 | 0 | 355 | 0 |
| MutationStage pending max | 259,572 | 1 | 260,138 | 257,651 |
| acked writes (JMX, to the last sample) | 283,616 | 424,328 | 280,677 | 282,457 |
| write timeouts at n1 | 5,011 | 0 | 5,648 | 3,471 |
| n2 dropped mutations | 82 | 0 | 360 | 87 |
| old gen max / after GC max (JMX, MiB of 31,744) | 31,617 / 31,617 | 79 / 0 | 31,596 / 31,596 | 31,567 / 31,567 |
| heap after Full GC, max (GC log, MiB) | 31,616 | — | 31,624 | 31,628 |
| Full GCs (end lines) / pause median | 1,631 / 414 ms | 0 | 2,533 / 412 ms | 933 / 419 ms |
| STW share max over 60 s / total stopped | **0.999** / 714 s | 0.004 / 0.2 s | **0.999** / 1,095 s | **0.999** / 415 s |
| minutes with STW ≥ 0.99 | 1–12 (11) | 0 | 1–18 (17) | 1–7 (6) |
| stress finished its 850,000 operations at | L+682 s | — (stopped) | L+1,115 s | L+408 s |
| client errors (mostly `NoHostAvailable … no host was tried`) | 572,198 | 420,568 (all after the stop) | 575,664 | 571,027 |
| n1 hint disk D avg / peak 10 s (MB/s) | 11.8 / 96.0 | 12.5 / 26.5 | 3.6 / 99.4 | 17.0 / 96.8 |
| K at the stop (drained after the client ended) | ≈ 65 k (L+1,200) | 0 | ≈ 218 k (L+1,200) | 4,028 (L+1,060) |
| `/dev/shm` max / free memory min (MiB) | 27,764 / 53,148 | 54,304 / 15,635 | 27,628 / 51,728 | 27,190 / 52,912 |
| RssAnon max (MiB) | 33,613 | 33,420 | 33,532 | 33,615 |
| stop | 1,200 s cap | storage stop L+53 | 1,200 s cap | stress done + 120 s with K ≤ C (L+1,060) |
| OOM banner / dump | none / none | none / none | none / none | none / none |
| **endpoint** (`verdict.py`) | **service_loss** | `storage_stop` (alive) | **service_loss** | **service_loss** |

**What happened in each D-T run (same shape 3/3).** K passed C = 4,096 at L+8–9 s with **0 hint refusals** (no
`OverloadedException`/"Too many in flight hints" in n1's `system.log` or the stress output: [`stress-error-kinds.txt`](run/D-T-1/stress-error-kinds.txt)),
MutationStage pending tracked K, and the heap filled with queued hint tasks: K ≈ 251 k with old gen after GC 31,146–31,151
MiB by the end of minute 1 ([`stw-timeline.txt`](run/D-T-1/stw-timeline.txt)), as §4 of the design predicted (K at
heap-full 235–262 k, L+50–110 s). From minute 1 on n1 stopped the world 99.4–100 % of every minute: 132–146 Full GCs per
minute of ≈ 0.4 s each (median 414 ms in D-T-1, [`n1-gc-excerpt.txt`](run/D-T-1/n1-gc-excerpt.txt)), each freeing
≈ 50–100 MiB (e.g. `31664M->31615M(31744M)`), heap after Full GC creeping to 31,604–31,624 MiB (99.6 % of the heap). No
allocation ever failed after a Full GC, so **no `OutOfMemoryError` was thrown** (no banner in `stdout.txt`/`system.log`,
[`oom-grep`](run/D-T-1/driver.log) 0 lines, no dump file). Acked writes stopped at ≈ 279–284 k from ≈ L+90: the
driver marked n1 down and failed ≈ 562 k of the 850 k offered writes in the client (`NoHostAvailableException … no host
was tried`), plus 3,471–5,648 write timeouts and, in D-T-1/D-T-2, 780 / 355 `Unavailable` ("Not enough replicas") while the
thrashing n1's gossip marked the live replica n2 DOWN for 10–35 s at a time ([`n1-gossip-updown.txt`](run/D-T-2/n1-gossip-updown.txt)) —
the `Unavailables` counter is that, not hint refusals. Stress finished its 800,000 + 50,000 operations at L+682 / 1,115 / 408 s; within
≈ 1 min n1's GC share fell below 6 % and the hint writer drained the backlog at ≈ 400 tasks/s ≈ the disk's rate (D-T-1:
K 257 k → 65 k from L+12 min to L+20 min). n1 was alive at the stop in 3/3 (VmRSS 32.8–32.9 GiB, cgroup `oom_kill` 0,
[`jvmpy-proc-end.json`](run/D-T-1/jvmpy-proc-end.json)).

**D-C-1** (n3 left running, same build, budget, topology and command): 8,616 writes/s, 424,328 acked by the storage stop
at L+53 s (`/dev/shm` 54.3 GiB after the 5 s sample; the stop was predicted, DESIGN §3.2), 0 errors and 0 timeouts
until the stop (the stress errors after the stop are n1 shutting down: `OverloadedException … Server is shutting down`,
then `NoHostAvailable`, [`stress-intervals-every10.txt`](run/D-C-1/stress-intervals-every10.txt), first error at stress
time 43 s ≈ L+53), K ≤ 2, MutationStage pending ≤ 1, old gen after GC 0 MiB (young-only: max old 79 MiB), STW60 0.004.
It acked 1.5 × the writes any D-T run ever acked. 10,747 hints were created with every replica up (2.5 % of writes; stage 2's
C1/C3 0.5–0.7 %, the untraced response-expiry path stage 2 also saw, K ≤ 2).

## V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 Repetition (endpoint) | **no** for the heap OOM (0/3); the GC service loss is 3/3 | D-T-1–3 `verdict.json`: `service_loss`, STW60 0.999 / 0.999 / 0.999; no `OutOfMemoryError` line |
| V2 Matched control (single) | yes | D-C-1: no hint backlog (K ≤ 2), heap after GC 0 MiB, no OOM, while acking 424 k writes in 53 s; limited to the first 53 s by the tmpfs (DESIGN §3.2) |
| V3 Measurement | yes | U independently of K: JMX old gen after GC 31,596–31,617 MiB and GC-log heap after Full GC ≤ 31,624 MiB vs K max 259.5–259.6 k (`TotalHintsInProgress`) ≈ MutationStage pending; U/C ≈ 63 × the 4,096-task contract, 0 refusals. No dump exists (no OOM), so the per-class attribution is stage 2's (dumps 94–98 % `StorageProxy$7` + 64 KB arrays up to 15,872 MiB); here U ≈ K × 125 KiB (259.6 k × 125 KiB = 30.9 GiB) matches the old gen |
| V5 Initiating failure | n/a for OOM (none thrown); service loss: the GC log over the window | `stw-timeline.txt` per run, `n1-gc-excerpt.txt` (Full GC pause lines, first/every 100th/last 30), `n1-gcinspector-tail.txt` |
| V6 Default constraints | yes | n1 `conf.diff` = stage 2's (cluster, tokens, seeds, addresses, directories, JMX port, GC-log line); `MaxHintsInProgress` 4,096 = 128 × 32 cores read over JMX each run; `MAX_HEAP_SIZE`/`HEAP_NEWSIZE`/`MAX_DIRECT_MEMORY_SIZE` unset |
| V7 Acceptable budget | yes (the shipped default) | 31,744 MiB heap / 15,872 MiB direct resolved by `cassandra-env.sh` with the shipped G1 options, no container limit (cgroup `memory.max` max) |

## What differs from stage 2's reading at the lower budget

- **Stage 2 at 15,872 MiB (pc75): heap OOM 3/3** thrown L+285–359 s, K max 127.8–130.9 k, dumps 98 % hint tasks
  (case §3). **Here at 31,744 MiB (pc89): no OOM in 3/3 within 1,200 s**, the heap pinned at 99.6 % with ≥ 99 % STW for
  6–17 minutes per run, then recovery when the client's operations ran out.
- **Same mechanism up to heap-full.** 0 refusals with K ≫ C (U/C ≈ 63 here vs ≈ 25 at 15,872 MiB), MutationStage pending
  = K, the heap filled in ≈ 1 min (stage 2 at 15,872 MiB: ≈ 40 s). The shipped-default heap holds ≈ 2 × the hint tasks
  (259.6 k vs 127.8–130.9 k), as the design's ceiling arithmetic predicted.
- **The difference is after heap-full.** At 15,872 MiB on pc75 the thrash ended in an allocation that a Full GC could not
  satisfy (`GCInspector` there: one Old Generation collection "in 19529ms" `16250409192 -> 16118278520`, case
  `logs/B15872M/n1-gcinspector-tail.txt`); here each Full GC took ≈ 0.4 s and released 50–100 MiB, enough for every
  allocation, and the hint writer kept draining slowly between GCs. The design predicted an OOM at L+300–1,110 s
  (central L+620) by scaling stage 2's heap-full-to-OOM times; that prediction failed. Why the larger heap on this
  node never fails an allocation (shorter Full GCs on 32 faster cores, a slower hint disk, the client's fast-fail cut-off
  at ≈ L+90 that leaves only n1-internal allocations) is not established by these runs: stated as a hypothesis, not
  tested (no extra arm).
- **The client load is bounded by its own operation count.** With the scaled N (800,000 + 50,000 warm-up, DESIGN §3.1) the
  driver fails ≈ 66 % of the operations instantly once n1 stalls (NoHost), so the offered load ends at L+408–1,115 s and
  the backlog then drains. Stage 2's 15,872 MiB runs had the same collapse (all measured writes failed) but threw the OOM
  first. A client that keeps retrying, or a longer load, was not tested (would be a new arm; owner call).
- **Different node.** pc89 vs pc75: 32 vs 40 cores (C 4,096 vs 5,120, 32 vs 40 GC threads, 3.3 vs 2.2 GHz), a hint disk of
  ≈ 28–100 MB/s vs 126–132 MB/s, and the pc89 build of the same source (jar `c9caf71d…` vs `570b5249…`). The 15,872 MiB
  T arm was not re-run on pc89, so node and budget are not separated (not asked; would be an owner call).

## Owner calls

None. No band, script or verdict mapping was changed after a reading. Added after the freeze, descriptive only (not used by
`verdict.py`): `harness/stw_timeline.py` (per-minute STW share, Full GCs and K from the raw GC log and `poll1.log`), and
per-run excerpts `stress-error-kinds.txt`, `stress-intervals-every10.txt`, `n1-gossip-updown.txt`. The frozen DESIGN §7.1
abbreviates two hashes wrongly (`kat.py` "…4d", should end `…294a`; the full hashes are in `run/harness.sha256`); no file
changed.

## Lessons

- A heap-scaled load cap can end the attack: the driver fails most operations instantly once the coordinator stalls, so
  N, not time, decides how long the pressure lasts; at the shipped heap the node outlives it.
- "OOM at budget B" need not hold at 2 B: a backlog that fills the heap can sit at 99.6 % in continuous ≈ 0.4 s Full GCs
  for > 10 min without an allocation failure; record service loss as the endpoint there.
- A regex grep for `java.lang.OutOfMemoryError` matches Cassandra's `CompileCommand … Ljava/lang/OutOfMemoryError` stdout
  line: use `grep -F` (caught by the instcheck).
- Counting `Pause Full` lines with `gc*=info` double-counts (start and end lines; `n1-fullgc-count.txt` is 2 × the pauses).
- pc89's `/mydata` (≈ 28 MB/s fsync'd) makes n1's hint disk 4–5 × slower than pc75's; a 31 GiB dump there would take
  ≈ 20 min (none was written).

## Node state at the end

Checked 2026-12-10 02:43 EST: no process of this user on pc89 (`jvm.py leftovers --ports 7000,7231,7232,7233,9042`:
clean, [`run/leftovers-final.txt`](run/leftovers-final.txt)); nothing listening on the ports; `/dev/shm/b23a` removed;
no local waiter on the coordinator host. Run folder trimmed to **44 MB** `pc89:/mydata/jingsong-oom/a17-B23/` (per-run
`logs/`, `n1|n2|n3/logs` and `conf/`, stress outputs and GC/debug logs gzipped; the distribution copy, data, commit logs
and hints deleted; no dump was ever written). `/mydata/s4/cassandra-base` and the lock untouched.
