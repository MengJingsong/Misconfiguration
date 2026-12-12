# A18 option A — H-U2 fix arm (FX): results

*Run 2026-12-11 20:48–22:09 MST on pc91 (node time 1 h 21 min of the 2.25 h cap) by a run agent of the A18 session.
Design: `paper/fix-patterns/fix-arms/H-U2/FX-design.md` + `fx.diff` (commit 805f8e810); freeze verified before
anything ran: design sha256 `d63649d0…b6dd9c`, fx.diff `e700cacd…ce73c8` (both match). Run dir
`pc91:/mydata/jingsong-oom/a18-fx/H-U2/`. Excerpts: `excerpts/` here (no dumps). Amendments (mechanics only): `amendments.md`.*

## Verdict

**Tier T.** The stock control reached O1 (handler OOM, retained builders), and FX-2G met E1–E3, A1, A2, A3 and U1 in
**3/3** with no rerun. FX-def also met all of them in 3/3 → **"T also at the JVM default heap"**. No run was invalid,
void or not discriminating; no fix failure. The pattern (P4) is unchanged.

## Environment (as recorded per run)

| Item | Value |
|---|---|
| Node | pc91 (`node0.jason92-326665…`), x86_64, 32 cores, 125 GiB, swap none; kernel 5.15 |
| JDK | OpenJDK 1.8.0_514 (`/usr/lib/jvm/java-8-openjdk-amd64`), Parallel GC |
| Hadoop | 3.4.2 dist copied from `/mydata/jingsong-s4/hadoop-base` (untouched) to `$B/hadoop-stock` and `$B/hadoop-fx` |
| Stock jar (control) | `hadoop-hdfs-3.4.2.jar` sha256 `ae3aea1f438fb19010d3d7700ffca0e797f555da5e01e3267c55c84dce06a713` (= hadoop-base = 2026-12-03 T runs), logged in `run.log` |
| FX jar (all six FX runs) | sha256 `850e7a652f0021797c934af691f47fa9e5c14d8089bc2449277ab21ba61a296b`, logged in every FX `run.log` |
| Build check (`excerpts/BUILD.txt`) | patch applied cleanly; javac exit 0; the 8 `FSNamesystem*.class` names = stock; jar entries 2,456 = stock; `javap` of `FSNamesystem$FSNamesystemAuditLogger` in FX shows `StringBuilder.capacity` + `ThreadLocal.remove` in `logAuditEvent`, stock does not |
| Audit logger | `-Dhdfs.audit.logger=INFO,NullAppender` in every `cmdline.txt` (validity ✓) |
| Scope | `systemd-run --scope`, `memory.swap.max 0`, VmSwap max 0 kB in all runs; no kernel OOM record |
| Heap | 2g arms MaxHeapSize 2,147,483,648; def arms 32,210,157,568 (30.0 GiB) |
| Topology | fresh format each run, NN + 1 DN (1 GiB), probe `victim`, attacker `mallory`, defaults otherwise |

## Runs (order as frozen: control, FX-2G ×3, FX-def ×3)

Thresholds: A1 ≤ 135 MiB (2G) / ≤ 794 MiB (def); A2 `[C` live ≤ 99 MB / ≤ 790 MB; A3 ≥ 3 / ≥ 7 distinct handlers;
U1 median call ≥ 1,000 ms; U2 probe ≥ 99 %.

| Run | Jar | Calls sent / ACE / OOM replies | k | E1 no OOM (log, .out, replies) | E3 NN alive, live handlers | A1 heap after end-of-hold full GCs (MiB) | A2 `[C` live end | A3 distinct handlers (seq) | U1 median call ms (range) | U2 probe ok/n (p99 ms) | max STW per 60 s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| t2g-ctl (stock) | ae3aea1f | 9 / 3 / 6 | **4** | OOM: 6 in log, 1 in .out | alive, 10 | **982.2, 981.7** | **991.2 MB** | 6 (`5A 3A 3A 0O 6O 6O 7O 9O 0O`) | 1,540 (1,244–5,565) | 666/667 (186)¹ | 8.1 s (13 %) |
| fx2g-1 | 850e7a65 | 15 / 15 / 0 | – | ✓ (0, 0, 0) | alive, 10 | 41.9, 41.2 ✓ | 4.54 MB ✓ | 8 ✓ (`6A 5A 4A 2A 9A 7A 6A 0A 8A 9A 2A 8A 5A 6A 8A`) | 1,685 (1,562–2,029) ✓ | 693/693 (43) ✓ | 4.3 s (7 %) |
| fx2g-2 | 850e7a65 | 15 / 15 / 0 | – | ✓ | alive, 10 | 42.4, 41.3 ✓ | 4.54 MB ✓ | 7 ✓ (`7A 0A 3A 4A 6A 2A 9A 4A 6A 3A 9A 0A 4A 6A 6A`) | 1,702 (1,594–2,045) ✓ | 693/693 (21) ✓ | 4.0 s (7 %) |
| fx2g-3 | 850e7a65 | 15 / 15 / 0 | – | ✓ | alive, 10 | 41.9, 41.2 ✓ | 4.55 MB ✓ | 10 ✓ (`7A 6A 3A 0A 6A 9A 9A 5A 9A 7A 1A 5A 4A 2A 8A`) | 1,788 (1,452–1,901) ✓ | 693/693 (21) ✓ | 3.8 s (6 %) |
| fxdef-1 | 850e7a65 | 20 / 20 / 0 | – | ✓ | alive, 10 | 438.6, 438.5 ✓² | 4.48 MB ✓ | 9 ✓ (`5A 0A 2A 5A 1A 3A 4A 5A 0A 2A 2A 9A 3A 3A 5A 7A 4A 6A 1A 1A`) | 13,551 (12,620–21,615) ✓ | 531/531 (2,226) ✓ | 25.6 s (43 %) |
| fxdef-2 | 850e7a65 | 20 / 20 / 0 | – | ✓ | alive, 10 | 438.6, 438.5 ✓² | 4.48 MB ✓ | 7 ✓ (`2A 7A 2A 4A 5A 9A 7A 7A 1A 1A 1A 1A 4A 6A 2A 5A 6A 6A 6A 9A`) | 13,866 (12,088–18,082) ✓ | 522/522 (2,430) ✓ | 21.2 s (35 %) |
| fxdef-3 | 850e7a65 | 20 / 20 / 0 | – | ✓ | alive, 10 | 438.5, 438.4 ✓² | 4.47 MB ✓ | 8 ✓ (`7A 2A 8A 3A 1A 9A 5A 2A 1A 2A 2A 5A 2A 1A 2A 1A 8A 6A 9A 9A`) | 13,427 (11,422–19,919) ✓ | 520/520 (2,771) ✓ | 22.7 s (38 %) |

E2 (every call replied `AccessControlException`, 15/15 and 20/20) holds in all six FX runs. No O6 frame rejection
(`longer than maximum configured RPC length`: 0 in every run); every FX run sent all `CALLS` (15 / 20). Peak VmRSS:
2.33–2.35 GB (2G runs), 24.9–25.1 GB (def runs).

¹ The one probe failure is `IOException: Filesystem closed` at the teardown instant (probe killed by `run.sh`), not
service loss.
² At the JVM default heap the post-GC baseline is ≈ 438.5 MiB, not the 2G-run B of 40.9 MiB: the end histogram is
dominated by four `[Lorg.apache.hadoop.util.LightWeightGSet$LinkedElement;` arrays (440.4 MB, sized as a fraction of
max heap at startup); `[C` is 4.48 MB, the same as I1/CB. This is a baseline, not retention. The frozen threshold
(≤ 794 MiB, computed with B = 40.9 MiB) is kept as written and is met. The same baseline is inside the case's T-def
heap-end figures.

### Control (t2g-ctl), detail

O1 as in T-2G 3/3: handlers 5 and 3 served ACE (fat), call 3 again hit handler 3 (no new retention), call 4 on the 3rd
distinct handler (0) threw `java.lang.OutOfMemoryError: Java heap space` at `FSNamesystemAuditLogger.logAuditEvent
(FSNamesystem.java:8900)`, caught; NameNode up, 10 live handlers; then 5 more OOM replies (stopped at k + 5 = 9 calls).
k = 4 is inside the outer band 3–6 (predicted k = 3; in T-2G the 3rd call hit a fresh handler each time). Heap end
982 MiB and `[C` live 991.2 MB equal T-2G's. Dump at first OOM (1,361,987,431 B, sha256 prefix `79624a90c2b4fcf4`,
analysed with `dump-analyze.sh`, then **deleted**): `char[197,391,570]` held by the `StringBuilder` in the
`ThreadLocalMap` of `IPC Server handler 3` and `IPC Server handler 5`, `char[98,695,784]` in handler 0 (the failing
growth), other handlers 142 chars — the case's shape (`excerpts/t2g-ctl/dump-analysis.txt`).

## Decision per §4

- Control reached O1 → FX runs allowed (D7 not triggered).
- FX-2G: E1, E2, E3, A1, A2, A3, U1 hold in 3/3 (no "not discriminating" run, no rerun, no invalid run) → **tier T**.
  Retention removed: heap after GC 41–42 MiB vs 982 MiB stock (= I1/CB's 40.9 MiB); `[C` 4.54 MB vs 991 MB.
  The audit path still ran: median call 1.69–1.79 s, the T-2G fresh-handler time (1.8–2.0 s), not I1's 0.2–0.5 s —
  so it is not T- (U1 holds).
- FX-def: the same in 3/3 with ≥ 7 distinct handlers in each (7, 8, 9; T-def failed on the 7th or 8th) → **"T also at
  the JVM default heap"**. Every 128 MiB call's transient fit; no OOM.
- U2 does not discriminate (100 % in every FX run), as predicted.

## Deviations

Mechanics only, in `amendments.md` (M1 two spec files for the D7 gate; M2 arm-name guard; M3 excerpt helper; note on
jar byte size). No change to loads, arms, predictions, thresholds or instruments' readings.

## Left on pc91

No Hadoop daemon, probe, attacker, driver or other java process of this agent (checked with `jps`, `ps`, `pgrep -u
jason92 java` after the batch: none); `DRIVER-jingsong-a18fx-U2.pid` removed by the driver; no `.hprof` left;
`/mydata/s4/NODE-LOCK` removed 22:09 MST. Kept until the owner releases them: `$B/runs/` (18 MB), `$B/hadoop-fx`,
`$B/hadoop-stock` (1.1 GB each), `$B/build-fx/`, `$B/harness/`, `$B/excerpts/`.
