# hbase:B11 stage 2 — running notes (for a resuming agent)

- 2026-12-09 02:21 MST (04:21 EST): freeze check OK (`3b0923d5…`). Node lock taken on pc89:
  `jingsong-hbase-oom B11 MonitoredRPCHandlerImpl.generateCallInfoMap--heartbeat-renders-in-flight-put-as-escaped-text Wed Dec  9 02:21:44 AM MST 2026`.
  No java, no HBase port before start. Run folder `/mydata/jingsong-oom-hbase/B11/` (created). `/mydata/jingsong-oom-hbase/U5/` is
  another case's kept data: not touched.
- Harness: `harness/` in the repo, copied to `/mydata/jingsong-oom-hbase/B11/harness/` (copy-then-mv). Driver: `batch.sh <spec>`
  (one `run.sh` per spec line, private copy of run.sh per run; skips runs whose `run.log` says `run done`; stops before the
  next run when `B11/STOP` exists). Per-run folder `B11/runs/<RUN>/`; batch log `B11/batch.log`; driver pid `B11/driver.pid`.
- 02:28 I-1 build: `harness/build-i1.sh` → `B11/dist-i1` (base jar `c28a65af…`, i1 jar `fc789df6…`, patched source `87f8c694…`;
  log `harness/i1-build.log`). Harness classes compiled into `B11/harness/classes`.
- 02:28–02:37 harness checks HC-1, HC-2 (2 GiB, tiny stack and loads; readings discarded): fixed (a) measure-lib `jvm.py
  poll` lost its RMI connection (refused on the public address) → `harness/kpoll.py` polls the RS `/jmx` servlet at 1 s;
  (b) log-line greps. Both ran clean (no daemons left; the "leftovers" warning was this session's own ssh wait loop).
- 02:37 batch `spec-1.txt` started (driver pid in `B11/driver.pid`): A0, T-2G ×3, D-hprof-2G, C-2G ×3, I-1-2G ×3, P-2G text/zero.
- 02:40 A0 done (RS up). JFR: 5/5 random puts rendered on `regionserver/pc89:16020` (main thread): builder 763,843,600 B +
  String 572,858,016 B per render (= D4c 1,336.7 MB, 13.28 V, as predicted); zero and text puts (1.33 s, 1.38 s) were not hit.
  Random puts took 3.8–6.1 s (render ≈ 4 s holds the handler monitor). `jfr print` listed each event twice (JFR.dump into the
  recording's own file) → census.py dedups (re-run on A0). New transient copy seen: `AbstractMemStore.deepCopyIfNeeded` →
  `KeyValue.createByteArray` 1 MiB per cell (memstore deep-clones each > 256 KiB cell; the toPut copy becomes garbage):
  D2 allocated 2 V, retained 1 V.
- 02:41–02:46 T-2G-1..3: RS exit (VM `Java heap space` → `kill -9`) at +8.0, +11.3, +7.9 s after GO, during put 0, 1, 0
  (T-2G-2's put 0 took 1.6 s, not hit). D-hprof-2G: exit +10.3 s during put 0; dump 921,673,793 B (sha256 `615749fcfb492ec7`,
  deleted after analysis): OOM thrown on `regionserver/pc89:16020` at `StringBuilder.toString` ← `TextFormat$Printer.printToString:684`
  ← `AbstractMessage.toString` ← `MonitoredRPCHandlerImpl.generateCallInfoMap:253` ← `clone:57` ← `TaskMonitor.processTasks:229`
  ← `HRegionServer.buildServerLoad:1580` ← `tryRegionServerReport:1379` ← `run:1174`; the builder `char[381,921,790]` live in that
  frame; handler 29 blocked in `markComplete` (monitor held by the clone).
- next: `spec-2.txt` (D-default ×3, I-1-default ×3) after spec-1; C-default (spec-3) needs the D-default byte rate.
- 02:46–03:06 C-2G-1..3: RS up 3/3, 1,920/1,920 puts each (266–277 s), old gen max 548–612 MB of 1,365 MB, probe 0 ERR.
- 03:06 I-1-2G-1 (i1 jar `fc789df6…`): RS up, 20/20 puts (1.05–3.0 s), old gen max 1,167 MB, probe 0 ERR.
- 03:05 `harness/chain.sh harness/spec-2.txt` waits for spec-1 to end (chain pid in `B11/chain.pid`). `amendments.md` A1–A3 written
  (A1 at 02:33 and A2/A3 at 02:37 are implementation records made before readings; written up at 03:05).
- 03:09–03:16 I-1-2G-2, -3: RS up, 20/20 puts each. 03:16 P-2G-text: RS up, 20/20 puts (1.2–8.0 s; 2 CMS concurrent-mode
  failures). 03:20 P-2G-zero: RS exit +6.5 s during put 0 (`Java heap space` → `kill -9`). spec-1 finished 03:22.
- 03:22 spec-2 started by the chain (D-default-1 first).
- 03:22–03:42 D-default-1 (MaxHeapSize 32,210,157,568): stack 953 s (fillbc 120 s; flush+compactions 221 s; 2 scans →
  blockCacheSize 12.16–12.23 GB of 12.88 GB; fillms 497 s → memstore 11.58 GB); burst: 4 puts accepted (10.9–58.7 s), K ≤ 802 MB;
  Full GC (allocation failure) 28.47 GB → 28.47 GB live, then `Java heap space` → `kill -9`, **RS exit +91.4 s**.
- 03:41–04:03 D-default-2: stack 1,086 s (blockCacheSize 12.16 GB, memstore 11.58 GB); 7 puts accepted, K max 1,069,572,099 B;
  **RS exit +88.5 s** (`Java heap space` → `kill -9`). D-default-3 running from 04:03.
- 04:03–04:22 D-default-3: stack 900 s; 4 puts accepted; **RS exit +103.7 s**. D-default 3/3.
- 04:23 `spec-3.txt` (C-default ×3 at 14.1 MB/s per A3, then B-search 8/12/16 GiB ×3 and default ×1) chained after spec-2
  (a second `chain.sh`; it waits for spec-2's driver).
- 04:23–04:51 I-1-default-1 (i1): stack as D; burst: 3 puts accepted in the first 17 s (as in D-default), then the RS blocks
  updates on the global memstore (heap size 12.3–12.5 G ≥ blocking 11.9 G; 510 MB flushes taking 52–162 s) — puts stay
  in flight (RUNNING) for minutes; 11 puts (2.94 GB) accepted in 600 s; RS up (old gen ≈ 25.6 GB of 29.5 GB at +600 s).
  In D-default those blocked, RUNNING calls are what each 3-s heartbeat renders.
- 04:55–06:02 I-1-default-2, -3: RS up; 18 and 17 puts accepted; old max ≤ 27.9 GB. I-1-default 3/3 up. spec-2 finished
  06:02; spec-3 (C-default ×3, B-search) starts by the second chain.
- 06:02–06:32 C-default-1 (base jar, same stack: block cache 12.16 GB, memstore 11.58 GB, stack 984 s): 4 writers of 1 MiB
  zero puts at 14.1 MB/s total (A3): 5,254/5,254 puts (5.51 GB) in 608 s (9.06 MB/s; global memstore blocking slows them),
  0 errors; RS up; old gen max 27.8 GB of 30.2 GB (jstat 26,526 of 28,804 MiB), 1 Full GC, no concurrent-mode failure; live at end 24.0 GB; probe 2 ERR
  after GO (max gap 11.1 s); K max 4.2 MB. Master max used 512 MB (master-side render path not seen).
  (`summary.json` `puts_ok`/`put_ms` lists only the first 12 per-put lines; the client DONE line has the count.)
- 06:33–07:03 C-default-2: stack 932 s (same levels); 5,095/5,095 puts (5.34 GB) in 613 s (8.71 MB/s), 0 errors; RS up; old
  max 27.8 GB, 1 Full GC, 0 CMF; live end 24.1 GB; probe 588/1 after GO (max gap 14.6 s); master max used 494 MB.
- 07:03–07:32 C-default-3: stack 923 s; 5,135/5,135 puts (5.38 GB) in 605 s (8.90 MB/s), 0 errors; RS up; old max 27.8 GB,
  1 Full GC, 0 CMF; live end 24.0 GB; probe 570/1; master max used 525 MB. **C-default 3/3 up.** The client-side cap
  (14.1 MB/s) was not reached: the global memstore blocking throttled the 1 MiB writers to 8.7–9.1 MB/s, still ≥ 2.9× the
  bytes D-default moved before its exits (1.07–1.87 GB) but with ≤ 4 MiB in flight at a time. B-search started 07:32.
- 07:32–08:23 plain B-search (no stack; 4 writers × 255 MiB zero puts, new puts for 300 s, wall budget 480 s):
  - B-8G-1/2/3 (MaxHeapSize 8,589,934,592; old 6,278 MiB): **heap exit +35.1 / +45.1 / +54.8 s** after 6 / 6 / 13 puts;
    K max 1,069,572,099 B; memstore ≤ 1.87 GB; old max 5.8–6.1 GiB (6.2–6.6 GB).
  - B-12G-1/2/3 (12,884,901,888; old 10,374 MiB): **heap exit +99.7 / +180.4 / +167.1 s** after 22 / 37 / 37 puts; old max
    9.6–10.0 GiB (B-12G-1: last Full GC 8.91 → 8.91 GB live of 10.88 GB old, 2 CMF before).
  - B-16G-1/2/3 (17,179,869,184; old 14,470 MiB): B-16G-1 **up** (41 puts, 480 s, live end 4.65 GB; puts up to 153 s, 14
    `callQueueTooBig`); B-16G-2 **heap exit +357.4 s** (38 puts accepted; the 4 calls sent before the 300-s mark still in
    flight); B-16G-3 **up** (40 puts, puts up to 300 s, 22 `callQueueTooBig`).
  - So the plain (unstacked) boundary of this burst is ≈ 16 GiB (1/3 exits there; 3/3 at 12 GiB), above the predicted
    8–12 GiB (§2.5 counted the 4.3 GB builder but not the 2.1 GB `String` made from it at `toString`, nor the memstore
    filling to its own 0.4-heap limit between flushes). Recorded as a reading, not a design change; nothing re-run.
  - Errors in the client logs of the exit runs are connection-refused after the exit.
- 08:23–08:35 B-def-1 (no stack, 30.0 GiB): **up**; 40 puts (10.7 GB) accepted, 1 put failed in the client after retries
  (`CallTimeoutException`, puts up to 422 s); old max 19.3 GiB of 20.9 GiB committed; 1 Full GC, 2 CMF; 41
  `callQueueTooBig`; live end 6.77 GB; probe 440/1. spec-3 finished 08:35.
- 08:35 cleanup: no java on the node, no listener on 2181/16000–16030, no transient scope, no driver/chain; `dist-i1`
  (406 MB) deleted (rebuild: `harness/build-i1.sh`); hprofs deleted after analysis, table data and per-run distribution
  copies deleted by `run.sh`. Left: `/mydata/jingsong-oom-hbase/B11/` 137 MB. 08:36:23 node lock removed (owner line ours).
- Master-side render path: not seen in any of the 34 runs (master heap ≤ 0.57 GB used, no master Full GC).
