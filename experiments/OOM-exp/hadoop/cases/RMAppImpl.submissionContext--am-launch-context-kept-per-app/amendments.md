# U12 stage-2 amendments and implementation notes (stage 2, 2026-12-07)

Stage 2 ran on `pc82` (node lock `/mydata/s4/NODE-LOCK`, owner `jingsong-U12-oom-stage2`). The freeze hash of §1–§2 was
checked first (`5d55b3dc…2712648`, equal to the stated hash).

## Design amendments after the freeze

- **A1 (2026-12-07 17:12 and 18:13 MST, before the readings of the arms concerned; reason: the 6.5 h node-time cap of §2.7).**
  The three T-def runs took ≈ 28 min each (13–25 min of full-GC thrash before the OOM, then the RM's slow or wedged shutdown;
  T-def-3 ran into its 45-min cap), and each 2 GiB heap dump took ≈ 35 min to analyse with `jhat`, so the tail of the run
  order no longer fitted. Following §2.7's rule "if the cap nears, drop from the end (A-rec, I2, T-done-def, ST, A-ENV)":
  **A-rec (optional) and T-done-def (one run, ≈ 30 min at the default heap) were not run**; I2 (≈ 5 min) still fitted and
  ran last, out of its place in the list. No arm was changed; V1's required arms (T-2G ×3, T-def ×3) are complete, T-done-2G
  ran ×3 at 2 GiB. The completed-application claim therefore has no default-heap run (its k_done at 30 GiB is predicted by
  the same arithmetic as T-def, ≤ the 1,000 completed applications kept).

## Implementation notes (not design changes), all written before the readings they affect

- **N1 (13:45 MST, harness).** `SubmitCtx` submits with `YarnClient.submitApplication`, which returns at ACCEPTED, with
  the client-only setting `yarn.client.application-client-protocol.poll-timeout-ms` = 120000 (no RM-side effect), so a
  submission the RM never accepts ends the call instead of hanging the driver. Other client-only settings as U3
  (`yarn.resourcemanager.connect.max-wait.ms` 10000, `retry-interval.ms` 1000).
- **N2 (13:45, harness).** `OccupierAM` uses the synchronous `AMRMClient` (register, then `allocate(0.1f)` every 1 s) rather
  than `AMRMClientAsync`, so that each heartbeat's latency can be timed; same protocol and the same 1 s interval.
- **N3 (13:45, harness).** `StockMrSubmit` sets the N cache files with the stock `Job.setCacheFiles(URI[])` (one write of
  `mapreduce.job.cache.files`) instead of N calls of `Job.addCacheFile(URI)`, whose string concatenation is quadratic in N
  (≈ 10¹² character copies at N = 200,000). The job configuration that `JobSubmitter`/`YARNRunner` read is the same.
- **N4 (13:45, harness).** ENV16 entries: key = `e` + 2 base-36 characters of the application sequence + 4 base-36
  characters of the entry index, value = the same 4 characters (§2.5 fixes only the key prefix). Values therefore repeat
  across applications and the RM's weak interner shares them; keys are distinct per application as the design says.
- **N5 (13:45, harness).** Every run takes one class histogram (`jcmd GC.class_histogram`) **before** the driver starts
  (after the occupier is up): it gives B per run and cannot affect the mechanism (nothing submitted yet). §2.5 lists it only
  for R0.
- **N6 (13:52, R0 only).** R0 kills the two LR16 applications first (histogram after KILLED + 30 s) and then the two ENV16
  applications (histogram after KILLED + 30 s), instead of all four at once, so that r_done_LR and r_done_ENV come from
  separate differences. After all R0 readings, a diagnostic `jmap -dump:live` of the R0 RM was analysed with the same
  `dump-analyze.sh` (to validate the OQL and to look at the completed applications' `proto` directly) and deleted.
- **N7 (13:45, harness).** I1 cannot call `RouterServerUtil.checkAppSubmissionContext` from the RM (the resourcemanager
  module does not depend on the router module); the patch inlines the same test (`getProto().getSerializedSize() ≥
  1048576` → `YarnException` with the Router's message text, "1 MB" written literally), at the place §2.8 names (right
  after the `tokensConf` check). Diff `harness/i1/asc-size-cap.diff`.
- **N8 (13:45, harness).** I2 drops the decoded environment by assigning a new empty `HashMap` to
  `applicationSchedulingEnvs` (a `clear()` would keep the ≈ 1 M-slot table array). Diff `harness/i2/release-on-finish.diff`.
- **N9 (13:45, harness).** The restart check of §2.5 ("stop the RM (if up) and restart it once at the same heap") runs after
  every run that reached an endpoint (and in A-rec); runs that end at their count (CA, CB, CS, I1) only stop.
- **N10 (14:50, after T-2G run 2, tooling).** `dump-analyze.sh`: jhat's heap raised from 64 GB to 96 GB (`-J-Xmx96g`); the
  run-2 analysis of a 2.3 GB dump took 35 min, mostly after the snapshot was resolved. No reading changes (the larger heap did
  not speed it up: T-2G-3 and T-done-2G-1 took as long).
- **N11 (17:12, observation, not a change).** At the JVM default heap the RM took longer than the client's 120 s RPC socket
  timeout (`ipc.client.rpc-timeout.ms`, client default) to answer submission 137, and the stock YARN client re-sent the same
  request (`RetryInvocationHandler … SocketTimeoutException`, driver.err of the T-def runs), so up to four parses of one
  16 MiB request overlapped in the RM's handlers. The driver kept the stock client behaviour; k₁ counts accepted
  applications only, so the readings are unchanged.
- **N12 (16:43, observation).** At large heaps the IPC Reader can be the first thread to hit the OOM (allocating the next
  16 MiB frame, `Server.java:2544`); `Listener.Reader` then calls `ExitUtil.terminate(1, "Bug in read selector!")`
  (`Server.java:1522-1524`). This is the design's O2 ("the RM exits") by a path the design did not name.
- **N13 (19:39, ST).** The ST client had not finished preparing job 1 after 9 min: with `file://` cache files and no native
  Hadoop library in this build, the stock client reads each file's permissions by forking `ls -ld`
  (`RawLocalFileSystem$DeprecatedRawLocalFileStatus.loadPermissionInfoByNonNativeIO`, `jstack`), 200,000 forks per job. The
  agent stopped the client at 9.5 min (the arm's 15-min cap could not have produced a reading) to keep I2 within the node-time
  cap. ST is recorded as invalid/blocked, not as a negative.
