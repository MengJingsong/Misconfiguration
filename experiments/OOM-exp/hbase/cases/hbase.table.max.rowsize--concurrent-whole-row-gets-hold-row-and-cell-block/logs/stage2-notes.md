# C7 stage 2 — running notes (fresh OOM agent, 2026-12-09, pc75)

- 2026-12-09 ≈ 01:55 EST (23:55 MST 12-08): freeze hash checked (970f4d23… matches). Node lock taken on pc75
  (`/mydata/s4/NODE-LOCK/owner` = `jingsong-hbase-oom C7 hbase.table.max.rowsize--… Tue Dec  8 11:55:45 PM MST 2026`).
  No java, no 2181/16000–16030 listener before start. `free -g`: 125 total, 123 available; swap 8 GiB (unused).
- Run folder `/mydata/jingsong-oom-hbase/C7/` (B1/ next to it is another case's: not touched). Harness copied to
  `…/C7/harness/` (copy-then-mv). Layout: `hbase/` (dist copy), `conf/`, `conf-int/`, `data/` (restored per run),
  `golden/` (loaded + compacted data, read-only store files), `runs/<run>/`, `batch.log`, `deleted-dumps.txt`.
- 00:01–00:22 MST: `harness/load.sh` (RS at the shipped default heap): C7Load with 8 writer threads, 3,370 Puts of
  10,000,000-B values in 502 s (RegionTooBusy backpressure "Over memstore limit=512.0 M" retried by the stock client),
  flush + major compaction until 33/33 regions with one store file (≈ 12 min). Clean shutdown
  (`hbase master stop --shutDownCluster`, then ZK). `data/` renamed to `golden/`; its `archive/` (19.8 GB compacted-away
  HFiles) and `oldWALs/` (8.2 GB) removed (what the master's cleaners delete after their TTL); c7 store files chmod a-w.
  Golden = 33,777,002,542 B; full-row HFile 1,070,277,506 B, qtr 248 MB, over-00 1,030 MB.
- Per run: `restore_data` (lib.sh) = rsync of golden to `data/` except the c7 `f/` dirs, which are hard-linked
  (`cp -al`; HFiles immutable and read-only).
- 00:23 MST: CAL started alone (`spec-cal.txt`) as harness smoke test.
- CAL (00:23–00:30 MST): RS alive throughout; idle live heap (class histogram after 180 s) 28.7 MB; qtr-00 26 cells
  (responseTooLarge, responsesize 260,000,916); over-00 → client RowTooBigException after 2.5 s (no retry), RS WARN
  "Max row size allowed: 1073741824 … already have process row cells = 108"; probe 678/678 OK after the latch.
  Harness fixes after CAL (before any test reading): kill_cluster waits for / kills the hbase-daemon.sh cleanup JVM
  (`HMaster clear` was left ≈ 30 s), jmx grep format, client-log filter, summarize regex.
- 00:30 MST: batch `spec-s1.txt` (T-S/C-S/I-S ×3 interleaved, DIAG-S, B1 ×3) started; driver pid in `C7/DRIVER.pid`;
  progress in `C7/batch.log`. STOP file `C7/STOP` ends the batch after the current run.
- S batch: cal, ts-1 (RS exit +7.6 s, Java heap space), cs-1 (survived, 2 × 26 cells), is-1 (survived; 2/2
  RowTooBigException at the 256 MiB cap; qtr-00 served) ran. At 00:45:29 the runs ts-2 … b1-3 were all **aborted at the
  pre-start check** ("HBase JVM or port already up"): is-1's master wrapper had started `HMaster clear` after the master
  was killed. No daemon was started by those attempts (no readings); they are re-run later under the same names.
  Fix (H3b): `kill_cluster` now SIGKILLs the `hbase-daemon.sh` wrappers first (their trap runs `cleanAfterRun`), then
  the JVMs, then any `Dproc_*` left; `run.sh` waits up to 120 s for a previous cleanup before aborting.
- 00:46 MST: `harness/chain.sh` (pid in `C7/CHAIN.pid`, log in `C7/batch.log`) started after the S batch: H search one
  heap at a time (stops at the first heap without an RS exit), then td-1, cd-1, id-1, td-2, cd-2, id-2
  (`spec-d1.txt`). After that: re-run ts-2, cs-2, is-2, ts-3, cs-3, is-3, diag-s, b1-1..3, then the T-D decision and
  the rest of the D arms.
- Amendment A1 (DIAG-D also with an OOM heap dump, stacks only) written 00:4x MST before any D run; see `amendments.md`.
- Chain results so far: h-4g (k 5) RS exit +11.5 s; h-8g (k 9) +24.1 s; h-16g (k 18) +45.0 s (all Java heap space);
  td-1 +88.2 s; cd-1 RS alive, **0/8 rows delivered in 900 s** (client jstack `client-jstack.txt`: the single Netty
  event loop is in `ByteToMessageDecoder.cumulate` → `PoolArena.reallocate`; 1 GiB frames; 60-s rpc timeout → retries,
  24 full-row Get executions on the RS); id-1 30/30 RowTooBigException, qtr-00 served, RS alive; td-2 +118.0 s.
  T-D reached the endpoint 2/2 with m = 1 → td-3 with m = 1 (fallback not used).
- 01:55 MST: `wait-rest.sh` (waits for chain.sh, then `spec-rest.txt`: ts-2, cs-2, is-2, ts-3, cs-3, is-3, diag-s,
  b1-1..3, td-3, cd-3, id-3, kd-12/16/20/24, diag-d). B1 at 1536m only if a 2g B1 run survives (decided after).
- S re-runs: ts-2 +8.1 s, ts-3 +7.1 s (Java heap space); cs-2, cs-3 alive (2 × 26 cells); is-2, is-3 alive (2/2
  RowTooBig, qtr-00 served); diag-s +9.1 s, dump 2,093,945,220 B (sha256 1db88e6f…), analysed and deleted: throwing
  thread in the read phase (`OutOfMemoryError.<init>` ← `ByteBuffAllocator.allocateOnHeap` ← `HFileBlock$FSReaderImpl.allocate`
  ← … ← `RSRpcServices.get:2682` ← `CallRunner.run`), 204 block-size byte[] = 2,040,518,739 B, 93 LRU blocks 810 MB,
  0 heap cell-block buffers.
- b1-1 (single Get, 2g): RS **alive**, 0/1 row delivered in 300 s, 4 full-row Get executions (client retries), live
  after Full GC up to 1,845.6 MiB. Per §2.6 B1 (a 2g run survived) → 3 runs at 1536m appended to `spec-rest.txt`
  (b1x-1..3, after diag-d) at 02:52 MST.
- Rest of `spec-rest.txt`: td-3 +130.3 s; cd-2, cd-3 alive (0/8 delivered, 24 executions); id-1..3 alive (30/30
  RowTooBig, qtr-00 served). kd-12 alive (24 executions, live 11.6 GiB after the one Full GC); kd-16 alive (32 executions,
  live 27.8 GiB of 29.0 after GC); kd-20 heap OOM +94.7 s (20 done reading); kd-24 heap OOM +62.1 s → boundary 17–20.
- diag-d (A1): exit +209.7 s incl. writing the 31,990,398,214-B dump; `jmap -histo` at +10 s 24.6 GB of byte[]; dump
  stacks (`runs/diag-d/dump-analysis.txt`): throwing handler in the read phase (same stack as diag-s), 15 handlers in
  `CellBlockBuilder.buildCellBlockStream` ← `ServerCall.setResponse`, 15 in `RSRpcServices.get`; dump deleted 04:50:45.
- b1x-1..3 (1536m): heap OOM 3/3 at +7.0/+4.5/+6.0 s, each after the Get finished reading (build phase).
- 05:06:30 `BATCH DONE spec-rest.txt`. 05:07: excerpts copied to `logs/` (`harness/excerpt.sh`); no java/jhat/driver
  process, no listener on 2181/16000–16030; `data/`, `golden/`, `hbase/` deleted (C7 now 103 MB); lock released
  05:07:11 (owner line verified as this case's).
