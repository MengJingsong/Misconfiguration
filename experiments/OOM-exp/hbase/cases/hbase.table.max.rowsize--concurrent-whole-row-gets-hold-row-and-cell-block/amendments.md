# C7 — stage-2 amendments and harness records (after the freeze of 2026-12-09)

Each entry is dated and written before the readings it affects. The frozen §1–§2 are unchanged.

## Harness records (no design change)

- **H1 (2026-12-09, before any run): golden data copy.** The design loads the data once and says "Data is never rewritten
  (Gets do not change it)". The load (`harness/load.sh`, RS at the shipped default heap) ends with a clean cluster
  shutdown; `data/` is then renamed `golden/`, its `hbase/archive/` (19.8 GB of compacted-away HFiles) and
  `hbase/oldWALs/` (8.2 GB) are deleted (what the master's HFile and log cleaners delete after their TTL), and the c7
  store files are made read-only. **Every run** (CAL included) restores `data/` from `golden/` before it starts
  (`lib.sh restore_data`: rsync of everything except the c7 `f/` directories, which are hard-linked with `cp -al`; HFiles
  are immutable and a run only reads them). So each run starts from the same on-disk state, and no run inherits a WAL,
  a crashed-server znode or a `ServerCrashProcedure` from the run before. Region count: the readiness check waits for 33
  `c7` regions + 1 `victim` + `hbase:meta` + `hbase:namespace` (36; §2.5's "35 user regions" is a counting slip: 33 + 1
  = 34 user regions; §2.2 D7 has "≈ 34").
- **H2 (2026-12-09, before any run): load parallelism.** C7Load uses 8 writer threads (rows taken from a queue), one
  `Put` of one cell per call as designed. The design names no thread count. The stock client retried
  `RegionTooBusyException` ("Over memstore limit=512.0 M", the shipped memstore block multiplier) during the load.
- **H3 (2026-12-09, after CAL, before T-S): harness fixes.** `kill_cluster` waits up to 60 s for, then kills, the
  short-lived JVM that `hbase-daemon.sh`'s `cleanAfterRun` starts after a daemon dies (`HMaster clear`, left ≈ 30 s
  after CAL); log-format fixes in `run.sh` and `summarize.py`; the `gc-rs.log` / `rs-vm.log` symlinks use JDK 8's
  `pid<N>` expansion of `%p` (fixed after ts-1; ts-1's links were fixed by hand; no reading changed).
- **H4 (2026-12-09): probe client settings.** `C7Probe` is `hbase:B6`'s `VictimProbe` with measurement-only client
  settings (`hbase.client.retries.number` = 1, `hbase.rpc.timeout` = 3 s, operation and meta-operation timeouts 5 s) so
  each probe Get ends within 5 s and the probe keeps sampling while the RS is down. The design names no probe client
  settings; server constraints are untouched.
- **H5 (2026-12-09): where the OOM thread and stack come from.** With the shipped `-XX:OnOutOfMemoryError="kill -9 %p"`
  the JVM is killed as the error is raised, before any Java handler logs it: the RS `.log` never shows the
  `OutOfMemoryError` (ts-1), and the VM output log (`-XX:+LogVMOutput`) shows only `java.lang.OutOfMemoryError: Java
  heap space` and the `kill -9` line, no thread. The thread and stack of the first OOM therefore come from the heap dump
  of the DIAG run (HotSpot writes the dump, with every thread's stack, before running `OnOutOfMemoryError`).

- **H3b (2026-12-09, 00:46 MST, after is-1, before ts-2): wrapper kill.** H3's wait was not enough: after is-1 the
  master's `hbase-daemon.sh` wrapper (its trap runs `cleanAfterRun`) started `HMaster clear` again after the kill, and the
  next ten attempts (ts-2 … b1-3) stopped at the pre-start check with no daemon started and no reading taken. `kill_cluster`
  now SIGKILLs the `hbase-daemon.sh` wrappers first, then TERM/KILLs the JVMs, then any `-Dproc_*` JVM left (incl.
  `zkcli`); `run.sh` waits up to 120 s for leftovers before it aborts. The aborted attempts were re-run under the same
  names; none counts.
- **H6 (2026-12-09, observation from b1-1 and cd-1; no design change): the stock client does not receive a ≈ 1 GiB Get
  response within its 60-s RPC timeout on this node.** The client's Netty event loop grows its frame accumulation buffer
  for minutes (`ByteToMessageDecoder.cumulate` → `PoolArena.reallocate`), the call times out, and the stock client
  re-sends the Get, which the server executes again. Recorded as found; the client and its settings are not changed (the
  careless client is the stock client with shipped settings), so the B1 and C-D "rows returned" predictions are reported
  as failed, not repaired.

## Amendments

- **A1 (2026-12-09, written after the S-arm runs started and before any D-arm run or reading): DIAG-D also takes a heap
  dump at the OOM.** Reason: H5; DIAG-D as designed (one non-live `jmap -histo` 10 s after the latch) gives the
  histogram but no thread or stack for the default-heap OOM. DIAG-D therefore adds `-XX:+HeapDumpOnOutOfMemoryError`
  (stacks read with `harness/hprof-stacks.py`, which streams the file; no jhat on a 30 GiB dump), keeps the 10-s
  `jmap -histo`, and the dump is deleted after the stack read (size and sha256 prefix kept). It changes no load, budget
  or constraint; DIAG-D stays optional and is not counted in T-D's n/N.
