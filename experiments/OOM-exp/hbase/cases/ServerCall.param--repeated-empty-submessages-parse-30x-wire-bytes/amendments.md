# hbase:B4 stage-2 amendments and harness fixes

Each entry is dated (pc85 clock, MST = UTC−7) and written before the readings it affects. None changes an arm, a load,
a budget, a capacity constraint or a prediction of §2.

## H1 — harness fix: the victim's GC log is overwritten by `hbase-daemon.sh`'s cleanup JVM (2026-12-09 00:16 MST; affects runs from T-2G-3 on)

**Found in:** T-2G-1 (00:12–00:15). The RS was killed (`rs-vm-pid2818958.log`: `java.lang.OutOfMemoryError: Java heap
space`, `Executing /bin/sh -c "kill -9 2818958"`), but `logs/gc-rs.log` held a 2.4 KB `PSYoungGen` log: after the kill
`hbase-daemon.sh` runs `hbase zkcli` with the same `HBASE_REGIONSERVER_OPTS` (the same thing the coordinator's lesson
records for `-XX:LogFile`), and its JVM re-opened `-Xloggc:<run>/logs/gc-rs.log` and truncated the RS's log. The VM-output
mirror was already per-pid (`rs-vm-%p.log`) and is intact.

**Fix (instrument only):** the GC log name carries the pid too: `-Xloggc:<run>/logs/gc-<victim>-%p.log` (JDK 8 expands
`%p` to `pid<N>`, checked on pc85 at 00:15). Installed by copy-then-`mv` at 00:16:14, while T-2G-2 (started 00:15:53 from
its private copy of the old `run.sh`) was running; T-2G-2 therefore has the same loss. For T-2G-1 and T-2G-2 the heap
reading U comes from `jstat -gc` (250 ms: old-gen and young occupancy, full-GC count and time up to the kill), which is
independent of the GC log; no arm, load or budget changes.

## A1 — added diagnostic run D2-crash: name the thread that gets the first VM-raised OOM (2026-12-09 01:15 MST; written before its reading)

**Why.** V5 asks for the first `OutOfMemoryError` with its thread and stack. In the V1 arms the shipped hook kills the RS
at the first OOM and logs only `# java.lang.OutOfMemoryError: Java heap space` and the `kill -9` line (printed by the VM
thread, `rs-vm-pid*.log`), so the thread is not recorded; the last jstack (≤ 1 s before the kill) shows the event loop in
the parse but cannot say which thread's allocation failed. The design's source for the stack, D2-diag (hook removed +
`-XX:+PrintClassHistogramBeforeFullGC`), was still running at 01:14 MST, 10 min after its frame, **without any OOM**: no
`unable to read call parameter` WARN, no OOM line anywhere, the event loop still inside `QualifierValue` builder frames,
216 full GCs (352 s) and every pre-full-GC histogram at 33,595,561 `QualifierValue` = 1.88 GB of a 2.08 GB heap. So
either the OOM that ends the hook runs is raised in a thread that swallows it (with the hook any thread's OOM kills),
or the histogram flag changed the timing; D2-diag cannot tell.

**Added run (diagnostic only, not V1 evidence):** `D2-crash` — RS, 2 GiB, the `hbase-D2` copy (no `OnOutOfMemoryError`),
the same F128 frame and 600 s budget as T-2G, the same instrumentation as T-2G (no class histogram), plus
`-XX:+CrashOnOutOfMemoryError -XX:ErrorFile=<run>/logs/hs_err_pid%p.log`: at the **first** VM-raised OOM in any thread
the JVM aborts and writes an `hs_err` file whose "Current thread" names that thread and its stack. It runs after B-F80
(head of `spec-b.txt`). One run; if it ends without an OOM within the budget it is recorded as such (O5-like, as
D2-diag) and not repeated. No arm, load, budget or prediction of §2 changes.

## H2 — harness fix: no post-run class histogram on a stalled victim (2026-12-09 01:49 MST; affects runs from B-F80 on)

**Found in:** T-8G (01:26–01:49). Within its stopping budget (1,200 s after the last frame byte) the RS neither answered
nor died: the two parses sat in back-to-back full GCs (121 full GCs; jstat FGCT 258.6 → 855.2 s between uptime 388 and
983 s, i.e. ≈ 100 % stop-the-world). After the budget and the 60-s observation, `run.sh`'s post-run
`jcmd GC.class_histogram` (an addition of this harness, not in §2.6) attached at +1,260 s; at +1,280 s
(01:48:58.9) the RS logged `java.lang.OutOfMemoryError: Java heap space` and the hook killed it (the attach connection was
reset at the same moment). That OOM was **induced by the instrument after the stopping budget** and is not counted as
T-8G's endpoint; T-8G is read as "no OOM within budget, service loss" (§3).

**Fix (instrument only):** the post-run histogram runs only when every attacking call was answered (`CLIENT_END
answered=k/k`), i.e. on surviving controls; otherwise `run.sh` logs `HISTO_POST skipped (victim stalled)`. Installed by
copy-then-`mv` at 01:49:46, while T-16G (started 01:49:11 from its private copy) was running: T-16G still has the old
step, so an exit after its budget + 60 s is read the same way as T-8G's. The stop sequence (TERM, then `kill -9` after
30 s) can also make a stalled RS raise an OOM while it shuts down; that too is after the budget and is not counted.

## A2 — added runs T-2G-q1..q3 and D2-crash-q: the endpoint without the harness's own HTTP/attach samplers (2026-12-09 02:20 MST; written before their readings)

**Why.** D2-crash (02:15–02:19, A1) answered A1's question: the first VM-raised OOM came **65.0 s** after the frame, not in
the event loop but in a Jetty info-server thread (`qtp895705623-158`, `ArrayTernaryTrie.<init>` ← `HttpParser.parsedHeader`
← `HttpConnection.onFillable`), i.e. while serving an HTTP request on port 16030 — almost certainly this harness's own
1-s `/jmx` sampler (`sampler.py`), the only HTTP client of that port. With the shipped hook any thread's VM-raised OOM
kills the RS, so the V1 endpoint stands as an exit, but the runs so far cannot show that it does not need the harness's
own allocations: the 1-s `/jmx` requests (sampler) and the 1-s `jstack` attaches (`jst.py`; T-8G's post-budget OOM came
during an attach, H2). The observer's 1-s RPC `get` (user `victim`) is part of the design (another user's work) and
stays.

**Added runs (instrument change only; same build, budget, load, data and observer as T-2G):**
- `T-2G-q1..q3` — RS, 2 GiB, unmodified build with the shipped hook, F128, 600 s; **no `sampler.py`, no `jst.py`**;
  kept: GC log, `jstat -gc` (reads the JVM's hsperfdata file, no attach, no allocation in the RS), the observer, the
  attacker log, and the pre-attack `GC.class_histogram` (before the frame). K (`queueSize`) is therefore not read in
  these runs; it is read in T-2G-1..3. Counted with T-2G-1..3 for V1 (reported separately: instrumented 3/3,
  quiet n/3).
- `D2-crash-q` — as D2-crash (`hbase-D2`, `CrashOnOutOfMemoryError`, `hs_err`) with the same quiet instruments: names
  the first thread whose allocation fails when only the RS's own threads and the observer allocate.
They run after spec B (`spec-c.txt`). Run count after A2: 43 of the ≤ 45 budget (incl. the 3 Cal runs); if spec B's
T-def or T-M-def arms end as O5/O3, the design's one pre-declared escalation (k = 16 at the default heap) then has
2 runs left, which this amendment notes in advance. No arm, load, budget or prediction of §2 changes.

## A3 — run budget: A2 trimmed to 3 runs; the pre-declared k = 16 escalation gets 3 runs (2026-12-09 02:53 MST; written before the readings of spec C and of any k = 16 run)

**Why.** T-def-1 (02:19–02:52) ended its 1,800-s budget with **no OOM**: 8 parses ran at once (8 event-loop threads in
jstack), old gen 28.8 GiB full, 17 full GCs, 60-s windows at 100 % stop-the-world, observer 72/285, no response to any
attacking call (outcome row O5). §2.8 pre-declares one escalation for O3/O5/O9 at the default heap: k = 16. V1 needs
≥ 3 runs of one condition, but after A2 only 2 runs were left in the ≤ 45-run budget.

**Change.** (1) A2's quiet set is trimmed to `T-2G-q1`, `T-2G-q2` and `D2-crash-q` (3 runs; `spec-c.txt` rewritten
before it was opened). (2) If T-def-2 and T-def-3 do not both end in an OOM exit within their budget (i.e. T-def is not
3/3), the escalation runs as `T-def16-1..3`: RS, shipped default heap, unmodified build, the T-def instruments,
**16 × F256 on 16 connections** (`--n 134000000 --conns 16`), budget 1,800 s, after spec C (`spec-d.txt`). Run count:
26 (spec A + Cal) + 13 (spec B) + 3 (spec C) + 3 (spec D) = 45. If T-def is 3/3, spec D does not run. No other arm,
load, budget or prediction changes; k = 16 is the design's own pre-declared value.
