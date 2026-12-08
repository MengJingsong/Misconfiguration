# U31 — amendments after the freeze (stage 2)

Case file: [`Server.Responder.writeSelector--written-response-proto-kept-per-open-connection.md`](Server.Responder.writeSelector--written-response-proto-kept-per-open-connection.md).
Freeze hash checked before any run (2026-12-07 17:15 MST, U6's awk rule over `## 1. Candidate` … the line before
`sha256 of §1–§2 at freeze`): `c3a3dbe558b98dee0a396bcb19fbf6e56e2a0567af10dbb955db78b4f579449e` = the recorded value. Stage 2
ran as a fresh OOM-agent session working as Jingsong (it did not write the design). Node `pc85`; lock `mkdir
/mydata/s4/NODE-LOCK` (owner line in `NODE-LOCK/owner`) taken 17:16:13 MST.

## A1 (2026-12-07, before any run): owner answers to §2.9

Given by the parent session on the owner's standing instructions (2026-12-07), recorded as such:

1. **File descriptors:** the NameNode runs with `nofile` 65,536 as in S1, U6 and A4; arm TB at 1,024 as designed.
2. **Data file:** test arms on `c/legal` as designed; R0 compares it with `w/wide`.
3. **Client:** the real-network stock-client trigger is left to stage 3-b (not run here).
4. **Pipelined pair:** as designed.
5. **Direction:** U31 as designed (unprotected accumulation).
6. **Other IPC servers:** a code-only note, not run.
7. **S1 and B30:** not touched (S1's folder and `/mydata/jingsong-oom/S1*/` read only; B30's folder read only, its
   `WriteWide.java` copied into this harness; `pc89` not used).

## A2 (2026-12-07 17:30, after R0, before any counted run): how the NameNode's `nofile` limit is set

R0 recorded `Max open files 1048576 1048576` in `/proc/<pid>/limits` although `run.sh` ran `ulimit -n 65536` first
(the method of S1 `run.sh`, U6 and A4 `hrun.sh`): the NameNode is started through `sudo -n systemd-run --scope …`, and
sudo's PAM session applies the node's own limit (hard 1,048,576) to the started command. **S1's 25 recorded `vmflags.txt`
show the same 1,048,576** — S1's (and so, by the same method, A4's and U6's) NameNodes ran with 1,048,576, not 65,536 (a note
on those cases' records; nothing in their folders is changed). For U31 the limit is now set **inside** the scope with
`/usr/bin/prlimit --nofile=$NOFILE:$NOFILE` in front of `hdfs --daemon start namenode` (`harness/run.sh`), and every
counted run records 65,536 (TB: 1,024) from `/proc/<pid>/limits` (`vmflags.txt`). R0 (diagnostic, ≤ 47 connections)
ran at 1,048,576; this cannot matter at that count. The owner's answer (A1 item 1) is applied as worded, 65,536.

## A3 (2026-12-07, harness as built; differences from §2.5–§2.6 that are not design changes)

- **Harness** ([`harness/`](harness/)): `run.sh` (one run, the §2.5 sequence), `batch.sh` (spec-file runner), `KeepConn.java`
  (the attacker, §2.5), `StockKeep.java` (ST), `golden.sh`, `mkconf.sh` (S1's, unchanged), `BuildConcat.java` and
  `NnProbe.java` (S1's, unchanged), `WriteWide.java` (B30's, unchanged), `onoom.sh`, `hprof-oome.py`, `gcstw.py` (S1's fixed
  version, unchanged), `hprof-paths.py` (A4's, with the `LocatedBlockProto` unit 10,001 and, per `RpcCall`, its connection's
  `responseQueue.size`, `rpcCount`, `channel.open` and the number of `SelectionKey.attachment` referrers), `summarize.py`
  (new), `excerpt.sh`, `mkdiag.sh` + `i1/apply-i1.py` (diagnostic build 1; diff `i1/i1-Server.java.diff`, log
  `i1/build-i1.log`). Not reused: S1's `jsum.py` 2-s thread sampler (a `getBatchedListing` phase counter; not in U31's
  instrument list) and `hrun.sh`'s step-file driver (R0 is a fixed sequence in `run.sh`).
- **Pauses** fire on the attacker's connection tickets: the worker that draws ticket 1,000 (2,000) stops every worker from
  opening for 45 s before it opens the 1,001st (2,001st) connection, so the pause histogram (15 s in) sees exactly 1,000
  (2,000) answered connections plus none in flight.
- **After the cap** (all tickets answered): a histogram `cap` 15 s later; T arms wait 300 s for the endpoint before E (as
  §2.5), then ≤ 900 s; CB holds 300 s (`capend` histogram at the hold end, §2.8); CA, CR and I1 wait 300 s (`capend`).
- **Kick** (§2.5): the kick connection (one slow pair) stays open until `histo-afterkick` is taken (30 s after its answer),
  then closes; so "after the kick" includes the kick's own tree. The harness waits up to 300 s for the kick's answer (R0 … ca-2) and, from
  ca-3 on (changed 20:14 MST by an atomic replacement of `run.sh` between runs), up to 120 s: in the three T-def runs the
  thrashing NameNode never answered the kick within 300 s, and the wait only cost node time; an answered kick takes ≈ 2.3 s.
- **STW share without the instrument:** a `jcmd GC.class_histogram` at 16–24 GiB live stops the JVM for 45–60 s (a "Heap
  Inspection Initiated GC" + the heap walk); S1's `gcstw.py` counts it. `harness/gcstw2.py` reports the worst 60 s window with and
  without those pauses and, for runs with an OOM, the 60 s before the first OOM; the CB criterion (STW < 50 %) is read without them.
- **Golden state** built 17:18:48–17:21:15 (`c/legal` 1 + one concat of 9,999, every concat SUCCESS, 0 "maximum number of
  blocks"; `w/wide` 10,485,760,000 B in one stream, 101 s; `fsck` HEALTHY 10,000 blocks each; `BlocksTotal` 20,000,
  `MissingBlocks` 0; name directory 7.1 MB, data 10 GB).
- **Diagnostic build 1** built 17:18:49: `Server.java` from `pc85`'s source tree (sha256 `78672081…` checked), one added line
  (`call.rv = null;` after `call.rpcResponse = null;` in `Responder.processResponse`), `javac 1.8.0_514 -source 8 -target 8`,
  18 `org/apache/hadoop/ipc/Server*.class` replaced in `dist-i1/share/hadoop/common/hadoop-common-3.4.2.jar` (sha256 `b049c9e2…`
  → `a8dc0fd4…`).

## A4 (2026-12-07 17:29, R0 against its pre-registered rules)

All rules pass; no re-derivation of §2.4: R_legal = 2,960,215 B (§2.4: 2.94 MB, +0.7 %), R_wide = 3,014,709 B (+1.8 % of
R_legal, inside the 2 % prediction); P_t (legal) = 7.28 MiB = 7.63 MB = 763 B per block (§2.4 centre 7.6 MB), P_t (wide)
= 7.30 MiB (+0.3 %, inside 10 %); (b) 20/20 trees with one handler "Wrote partial" per connection; (d) every attacker tree
reachable only through `SelectionKey.attachment`. Details in §3.2 of the case file.

## A5 (2026-12-07 18:03, after T-def-1, before any control): k₁ and the arm parameters

T-def-1 took its first `OutOfMemoryError` at 17:46:13 with **k₁ = 3,209** connections answered (both responses SUCCESS and read)
and kept open, 32 in flight (`summarize.py` on the attacker log; the NameNode was in its OOM heap dump from that second on, so no
answer could arrive later). Hence **n_B = ⌊0.7 × 3,209⌋ = 2,246** (CB). Extension E was not needed (OOM below N_cap = 3,950), so
by §2.5's rule no later arm uses it; I1 runs with T-def's N_cap 3,950 and the same 300 s wait after the cap. The remaining runs
were queued in that order in [`harness/spec-2.txt`](harness/spec-2.txt) (T-def-2, -3, CB ×3, CA ×3, I1 ×3, T-2G, T-8G, CR, ST, TB),
started 18:03:44 by `batch.sh` right after T-def-1.

**First-OOM time with a heap dump on.** HotSpot writes the `HeapDumpOnOutOfMemoryError` dump (221–254 s at 30 GiB) before it
runs `-XX:OnOutOfMemoryError`, so `onoom.sh`'s epoch is the end of the dump. The first OOM is taken as the second the driver saw
"java.lang.OutOfMemoryError" in the `.out` (printed when the dump starts; polled every 1 s); `summarize.py` subtracts the
dump time from `onoom.sh`'s epoch as a cross-check (it lands 0–55 s later: HotSpot runs the command some seconds after the dump ends). The thread is read from the dump (`hprof-oome.py`,
S1 A3), not from `onoom.sh`'s `do_wait` thread, whose thread dump at the endpoint could not be taken during the dump.

## A6 (2026-12-07 22:47, after the last run): readings that differ from a prediction (no design change)

- **ST** (supporting): 75 of 300 stock-client connections kept a tree (predicted ≤ 30; O1-ST only from ≥ 200). Recorded, not claimed;
  it bears on stage 3-b (case file §4 owner note 3).
- **TB** (supporting): O1 at k = 31 as predicted, but the first thread to take the OOM (dump) was a Jetty thread serving the
  harness's own `/jmx` sampler request; an IPC handler (the 32nd `getBatchedListing`) logged its `OutOfMemoryError` in the same
  second. The endpoint (a caught OOM, process up) is unchanged; the sampler is part of every arm's instrumentation (§2.6).
- **T-def first OOM threads:** IPC handlers in every run, as predicted, in three different frames (`LocatedBlockProto$Builder`,
  `Server.setupResponseForProtobuf:3593`, `DatanodeInfoProto$Builder`) — whichever allocation the thrash hit first.
- **After the endpoint at 30 GiB** the kick was never answered (3/3), so the "if answered" branch of the release prediction was
  not observed there; it was at 8 GiB (T-8G) and in TB (both: one answered kick released every closed connection's tree) and in
  every CB run.
- **CB STW:** 30–35 % without, 85–94 % with the harness's own histogram pauses (A3); read without them.
- **Service at 2 / 8 GiB:** the probe kept ≥ 99 % after the OOM (predicted "< 50 %" for T-def only; T-def: ≈ 0 calls per minute from
  ≈ 5 min before the OOM to the run end).
- **Session pause:** the parent session was paused by its usage limit from ≈ 22:23 to 22:35 MST while TB ran; the
  node-side batch was not touched and TB finished under its own stop rules.
