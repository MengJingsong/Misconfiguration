# C5 stage-2 amendments (fresh OOM-agent session as Jingsong, 2026-12-06)

The frozen design (§1–§2, sha256 `243f9b69…`, checked before anything else) is unchanged. Changes after the freeze:

A1 (2026-12-06 13:15 MST, after R0, before any T run; instrument only, no change to load, arms or budgets): R0's
check (a) "`byte[]` total +16,777,240 B ± 1 KiB" cannot be read from `GC.class_histogram` totals on this DataNode: between
the histogram before and after stream (a) ≈ 2,900 small `byte[]` (finalizable zip/file stream buffers of start-up and of
the probe's pipelines: `ZipFile$ZipFileInflaterInputStream` 955 → 0, `java.lang.ref.Finalizer` 2,969 → 953) disappeared,
so the totals moved by +10.19 MB, and the end histogram (+20.5 MB) mixes those streams with a buffer whose release had not
yet happened. Reason for the amendment: the instrument, not the mechanism, is too coarse. Fix: one repeat of R0 (**R0b**,
same load (a)–(c), counted in the 30-run budget) that adds a live heap dump (`jmap -dump:live`) next to each histogram
(before, 10 s after (a), after (b), and 10 s after (a) closes) and counts `byte[]` by length with `dump-analyze.sh`
(JDK 8 `jhat` + OQL). R0's results (b), (c), (d) stand as read.
Harness fix (same time, before readings of R0b): `batch.sh` wrote every dump analysis of a run to one file; now one
`dump-analysis-<dump>.txt` per dump.
k₁ fixed (2026-12-06 13:25 MST, after T2G-1's phase A, before any control; §2.8 rule, not an amendment): the first
`OutOfMemoryError` in the DataNode log is in the xceiver of attacker stream **116** (src port 52542 = stream 116 in
`stall.jsonl`), so **k₁ = 116**; CA: N_A = ⌊0.7 × (116 − 1)⌋ = **80** streams; CB: N = k₁ + 16 = **132** streams at
L = 65,536; I1: `dfs.datanode.max.transfer.threads` = N_A = **80**.
A2 (2026-12-06 13:35 MST, after T2G-1, during T2G-2; instrument only, effective from T2G-3): in T2G-1 phase R the heap
did **not** return to B: 60 s after the attacker closed all 115 held streams (every xceiver logged `Premature EOF` at
close and ended), the last full GC still left 1,845 MiB live (old gen 99 %), while R0b's single buffer was gone 10 s after
its stream closed. Reason: the design predicts release on close (§2.7) and names no instrument after R; a candidate chain
exists in the source (RBW replica `LocalReplicaInPipeline.writer` → terminated `Daemon` → `Daemon.runnable` = the
`DataXceiver` → `blockReceiver` (never nulled) → `PacketReceiver.curPacketBuf`). Fix: in every dump-enabled arm except R0,
after phase R (60 s after the last close) run `GC.run`, `GC.run_finalization`, a class histogram and a live heap dump
(`r-end.hprof`), analysed with extra OQL queries (referrers of `BlockReceiver`, `DataXceiver`, the `Daemon` threads that
run a `DataXceiver`, their `threadStatus`, count of `LocalReplicaInPipeline`), then deleted. Runs after the endpoint and
after R; it changes no reading that the verdict uses. T2G-2 ran without it (it had started).
A2 reading (T2G-3, 2026-12-06 13:58): after `GC.run` + `GC.run_finalization`, the end-of-R live dump holds **no**
16 MiB array, 0 `BlockReceiver`/`PacketResponder`, old gen 24.6 MiB (= B): the buffers are released on close. The
1.8 GB seen after the last full GC in T2G-1/T2G-2's 60 s R window was the release still pending: `PacketReceiver` has a
`finalize()` (`PacketReceiver.java:309-317`), so each buffer is freed only after the finalizer thread ran and a later full
GC. Not a leak; the candidate chain of A2 is cut (the 176 RBW replicas still reference their terminated `Daemon` and its
`DataXceiver`, a few KB each, but no `BlockReceiver`).
A3 (2026-12-06 14:06 MST, during CB-1; instrument only, CB-2 and CB-3): CB's heap stays far below the 2 GiB budget, so
Parallel GC runs no full GC during the hold and `gc.log` gives no "heap after GC" from which §2.8's per-pipeline overhead
could be read. Fix: `GC.class_histogram` right after CB's last (132nd) stream opens (attacker `--histo-at 132`), i.e. at
the start of the 300 s hold, in CB-2 and CB-3 (CB-1 had started without it). One forced full GC in a control arm whose
prediction is "no OOM"; it changes no load. D2G's histogram at N = 60 gives the same overhead for 16 MiB streams.
A4 (2026-12-06 16:15 MST, after T-def and the upward search, before D-def): the diagnostic histogram of D-def was
designed at N = 1500 from §2.4's predicted k = 1626–1860; T-def measured k = 1277, 1297, 1278 (row O7: the arrays fill
the old generation, ≈ 20.0 GiB of the 30.0 GiB heap), so at N = 1500 the histogram would never be taken (phase A ends
at the endpoint). Changed to **N = 1200** (≈ 0.94 k), which keeps the reading before the endpoint. D2G's N = 60 is
unchanged (k = 116).
