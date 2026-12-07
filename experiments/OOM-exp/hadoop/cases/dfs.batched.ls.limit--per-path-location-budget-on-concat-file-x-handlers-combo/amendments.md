# S1 stage-2 amendments and implementation notes

Recorded by the stage-2 session (Jingsong, fresh OOM-agent session), dated (node clock, MST); the frozen §1–§2 are unchanged
(hash `09e9c235…` checked 2026-12-07 07:45 MST before any run). Node `pc85` (lock taken 07:47:53 MST).

## Implementation notes (no change to an arm, load, budget or prediction)

**N1 (2026-12-07 07:48 MST, before G): node directories.** On `pc85` `/mydata` is `root:root 755` (only
`/mydata/jingsong-s4` had been created, by `sudo` + `chown`). `/mydata/s4` (lock) and `/mydata/jingsong-oom` were created the
same way (`sudo mkdir`, `chown jason92:misconfiguration`); nothing else on the node was changed.

**N2 (2026-12-07 08:05 MST, before G): diagnostic builds.** §2.8 asks for the I1 jar to be rebuilt from a `copy-source.sh`
copy with `mvn -o -pl hadoop-hdfs-project/hadoop-hdfs package`. Built instead with B9's method (`harness/mkdiag.sh`): the one
changed source file (copied from the node's 3.4.2 source tree, sha256 identical to the repository's pinned
`FSNamesystem.java`, `4443993a…`) is patched by `harness/i1/apply-i1.py`, compiled with JDK 8 `javac` against the
distribution's classpath, and its classes replace those in a separate distribution copy's `hadoop-hdfs-3.4.2.jar`. The
same for I2 (`harness/i2/apply-i2.py`, B9's I2 patch unchanged). Diffs: `harness/i1/i1-FSNamesystem.java.diff`,
`harness/i2/i2-FSDirConcatOp.java.diff`; hdfs jar sha256: base `87f1a7ae…`, I1 `cbe920e1…`, I2 `5632f4a0…`. The I1 patch is
the 12-line rule of §2.8 (a call-wide budget charged with `locatedBlockCount() × replication`, EC as in
`FSDirStatAndListingOp`, a `break` next to the entry-limit break, and a `DIAG-I1` WARN at the break). A file path's status
name is empty (`FSDirStatAndListingOp.java:415-419`), so after the break the existing `startAfter` branch resumes at the
next path, as for the entry limit.

**N3 (2026-12-07 08:05 MST, before G): instruments as built.** `harness/run.sh` per run: fresh distribution copy, the golden
name directory copied in, NameNode in a transient systemd scope with `MemorySwapMax=0` (as C1/U2/U6/B9; the node has an
8 GiB swap partition), no `HADOOP_HEAPSIZE_MAX` for the default heap (the shell's Hadoop heap variables are unset), DataNode
2 GiB on `golden/data`, `ulimit -n 65536` in the daemon shell; 1 s sampler (RSS, `SentBytes`, `RpcProcessingTimeNumOps`,
`CallQueueLength`, `NumOpenConnections`, `GetListingOps`, `FilesInGetListingOps`), `jstat -gc` 1 s, GC log, probe; a full-GC
class histogram 30 s after safe mode OFF (`histo-base` = B); a thread dump every 2 s summarised by `harness/jsum.py` into
`overlap.log` (per IPC handler: waiting for the read lock / building inside `FSNamesystem.getBatchedListing` / converting in
the translator / serializing in `setupResponse` / writing / idle; every 15th dump kept); at the endpoint a thread dump and a
class histogram (`histo-endpoint`, as B9's amendment A2); at the end a thread dump and `histo-end`. The attacker
`harness/BatchFlood.java` is the §2.5 wave-mode client (decodes the first SUCCESS response while streaming it: listings,
entries, blocks per listing, `hasMore`); `harness/StockBatch.java` is arm ST (and I1-RD with `iterate=1`).

**N4 (2026-12-07 08:05 MST, before G): I2's build.** §2.8 I2 expects "the second concat into `big` refused …; `big` ≤ 10,000
blocks (= CA's load)". With batches of 10,000 the *first* concat (1 + 10,000 = 10,001 blocks) would already be refused and
`big` would stay at 1 block. I2's G therefore uses batches of 9,999 (`BIGBATCH=9999`): the first concat makes `big` 10,000
blocks (allowed: the check is `> max`), the second (19,999) must be refused with `DIAG-I2`; the builder stops there (exit 3)
and `legal` is built as in G. I2's attack then runs T-def's load on that `big`.

**N5 (2026-12-07 08:25 MST, after T-def run 1 and the A2 relaunch): STW-share script fixed.** `harness/gcstw.py` (copied from B9) summed the
pauses that *start* in a 60 s window without clipping them to it, so one long pause (T-def run 1's 189 s heap dump) gave
"375 %". Fixed: a pause is the interval [t − X, t] of its "Total time … stopped: X" line, and the worst window is the largest
union coverage clipped to 60 s. Run 1 recomputed (`gcstw-fixed.txt`); every later run uses the fixed script. For runs with a
heap dump the worst window before the endpoint is read separately (§3), so the dump's own pause does not count as GC.

## Amendments

**A1 (2026-12-07 08:05 MST, before any run): heap-dump analysis.** §2.3/§2.6 take dumps on OOM in R0, T-8G and T-def run 1
and read the holder from them ("handler threads holding `BatchedDirectoryListing` … retained size per handler"). B9's
amendment A2 found jhat (the only dump analyser on the nodes, JDK 8) needs > 10 min only to resolve a 2.38 GB dump; T-8G's
dump is ≈ 8 GB and T-def's ≈ 30 GB, beyond the budget. Change: the dumps are still taken where §2.3 says (V5 "dump at or near
failure"), their size and sha256 prefix recorded, and they are deleted unanalysed (`harness/batch.sh`); the holder reading of
§2.6/§2.7 ("≥ 3 handlers each holding a partial or whole batched response, together ≥ 80 % of the used heap") is judged on
(1) `histo-endpoint`, the full-GC class histogram taken right after the first `OutOfMemoryError` is logged — the D1 classes
(`LocatedBlock`, `DatanodeInfoWithStorage`, `LocatedBlockProto`, `DatanodeInfoProto`, …) as a share of the live heap, and
their counts in units of one call's 4,915,200 blocks — and (2) the endpoint thread dump (handlers inside the batched call
and their phase). No change to loads, budgets or predictions.

**R0 pre-registered rule checked (2026-12-07 08:00 MST, after R0, before any T, control or intervention run).** R0 (8 GiB,
07:57–07:59 MST): (a) one path → 1 listing of **49,152** located blocks, response 14,468,372 B; (b) m = 10 repeated paths →
**10 listings × 49,152** blocks (repeated paths accepted, each whole; O4/O5 not observed); (c) m = 30 → 30 × 49,152 =
1,474,560 blocks; serialized **r = 294.4 B/block** in all three. 4,915,200 × 294.4 = 1.447 GB < 1.9 GB → **m stays 100**
(no lowering). Per-block live sizes (full-GC histograms): pb ≈ 763 B (histo-b: 491,531 retained `LocatedBlockProto` trees,
374.8 MB above B; histo-c-end: 1,474,591, 1,125.9 MB above B), lb ≈ 561 B (histo-c-8 at the R0 (c) peak, after subtracting B,
the retained previous tree and the partly built proto tree), s = lb + pb ≈ 1,324 B (design 1,336, band 1,100–1,600) →
S_call ≈ 6.06 GiB; §2.4's k₁ ∈ [3, 6] at the default heap stands (no O7 amendment). B = 133.1 MB (histo-base).
Side reading (not a design change): after each R0 step the last call's protobuf tree stays live (histo-b, c-end, end:
one whole tree, 1.26 GB after (c)) until a later step opens a new connection — the closed-connection retention U6
(amendment A1) and B9 (R0 note) saw. It is recorded, not claimed; it can keep one call's tree (≈ 3.75 GB at m = 100) live
after an attack and is read against §2.7's "heap after GC returns to B ± 0.5 GiB" prediction as such.

**A2 (2026-12-07 08:24 MST, after T-def run 1, before T-def runs 2–3 and every later arm): first-OOM thread instrument.**
New evidence (T-def run 1, 08:00–08:22 MST): the JVM threw `java.lang.OutOfMemoryError: GC overhead limit exceeded` 557 s
into the attack (its own report in the `.out`, followed by the §2.3 heap dump: 35,547,351,116 B in 189 s), but the thread that
took it cannot be read from the run: the NameNode `.log` stops at 08:08 MST because a Jetty thread holding the log4j
`RootLogger` lock was itself stalled allocating under full-GC thrash (9 threads queued behind it), so a caught error could not
be logged; all 10 IPC handlers were still inside `createLocatedBlocks` in every later thread dump (none on an error path); and
without `-XX:+HeapDumpOnOutOfMemoryError` (§2.3: dump in run 1 only) runs 2–3 would leave no record of an OOM at all. Change
(instrument only, all arms from now on, so test, control and intervention arms keep identical instruments):
`-XX:OnOutOfMemoryError=harness/onoom.sh`. On the JVM's first `OutOfMemoryError` HotSpot prints the error to the `.out` and
runs the script from the throwing thread, waiting for it there; the script records the epoch ms and the thread blocked in
`do_wait` (`oom-first.txt`: tid / nid), which is matched to a thread name in the run's thread dumps. It reads `/proc` only (a few
ms, after the error is thrown) and does not change any setting, load or budget. Smoke test on `pc85` (a 64 MiB JVM with an OOM
in a thread named like an IPC handler): the nid of that thread recorded. T-def run 2, started 08:22:51 MST, was stopped by hand
during its NameNode start-up (before the attacker started; no readings) and is not counted (`runs/aborted-tdef-2`); T-def runs
2 and 3 are run anew with A2. No change to loads, budgets or predictions.

**A3 (2026-12-07 08:35 MST, after T-def run 2's endpoint, before T-def run 3 and every later arm): the first-OOM thread from
the heap dump.** New evidence: in T-def run 2 the A2 script recorded the first OOM (`GC overhead limit exceeded`) at
epoch ms 1796657624300 (453 s into the attack), but the thread waiting for it was the **VM Thread**: HotSpot runs
`-XX:OnOutOfMemoryError` as a VM operation, so A2 times the first OOM but does not name the Java thread that took it (A2
stays, as the timer). HotSpot's OOM heap dump does name it: it writes a fake `java.lang.OutOfMemoryError.<init>` frame on
top of the throwing thread's stack trace, and the FRAME/TRACE records come before the heap segments. Changes (instrument
only): (1) `harness/hprof-oome.py` reads those records (the first few MB of the dump) and prints that thread's frames and
the top/bottom frame of every other thread; `harness/batch.sh` runs it on every dump before deleting it (`oome-thread.txt`;
size and sha256 prefix kept as before). Tested on `pc85` with a 64 MiB JVM whose OOM is caught in a thread named like an IPC
handler: its trace was the one found. (2) `-XX:+HeapDumpOnOutOfMemoryError` (§2.3: R0, T-8G and T-def run 1 only) is also
set in **T-def run 3, T-2G, T-16G and ST** (the arms predicted to OOM), so that at least one default-heap run names the thread
(V5); the dump runs after the first OOM is thrown (≈ 3 min at 30 GiB) and changes nothing before the endpoint. T-def runs 1–2
keep their readings (an OOM reported by the JVM at 557 s and 453 s; thread not named). No change to loads, budgets or
predictions.
