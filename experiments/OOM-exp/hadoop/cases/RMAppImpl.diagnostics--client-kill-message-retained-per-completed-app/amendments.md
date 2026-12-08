# U11 stage-2 amendments and implementation notes (stage 2, 2026-12-07)

**Design amendments after the freeze: none that change a load, a budget, a configuration, a control or the intervention.**
Every arm of §2.8, including the optional A-REC, ran as frozen on `pc91` (see §3). The notes below are harness choices made
before the readings they affect, and corrections of predictions that the readings showed; they are recorded here as the
protocol asks for any deviation.

- **N1 (2026-12-07 13:40 MST, before any reading) — how the driver waits for KILLED.** §2.5 step 4 waits until the
  queue's JMX `AppsKilled` = i. The victim probe also submits and kills one application every 10 s in the same queue, so
  `AppsKilled` cannot identify the driver's own kill. The drivers instead poll `GET /ws/v1/cluster/apps/<id>/state` every
  100 ms (≤ 30 s). That endpoint returns only the state (`RMWebServices.getAppState`, `RMWebServices.java:1223-1245`:
  `app.getState().toString()`), so it copies no diagnostics, which is what step 4's rule ("never `getApplicationReport`
  … on killed apps") protects. The same for A-UNREG (state `FINISHED` instead of `AppsCompleted` = i).
- **N2 (13:51, after R0) — `ReceivedBytes` per kill.** The driver reads `RpcActivityForPort8032.ReceivedBytes` before and
  after each kill, but the RM's JMX values are cached (metrics2 JMX cache, ≈ 10 s), so the per-kill delta reads 0 or a
  multiple of several kills (`rb_delta` column of `driver.log`). The K-side byte count is therefore reported per run from
  the 1 s sampler (`rb8032_total`), from runs whose RM stays up.
- **N3 (harness) — drivers.** `KillFlood.java` (T, CA, CB, CC, I1, I1-CW, I2, I2-L, A-MANAGED, A-REST, A-max) uses one
  `YarnClient` and `killApplication(appId, message)` as designed; in A-MANAGED it runs `YarnClientImpl.killApplication`'s
  own loop (resend every 200 ms until `isKillCompleted`) on an `ApplicationClientProtocol` proxy so it can count the sends;
  in A-REST it writes `body.json` and runs `curl -X PUT … --data-binary @body.json` without `user.name`, as designed.
  `ListBurst.java` (A-LIST) gives each of its c threads its own UGI `reader` and its own `ApplicationClientProtocol` proxy
  (distinct RPC connections) instead of a `YarnClient`, so that it can log the serialized response size; it is the same
  `getApplications` call with the same default request (no limit, all states). `UnregFlood.java` (A-UNREG, R0 (c)) uses
  `YarnClient.getAMRMToken` and an `AMRMClient` in a UGI named after the attempt, the in-process equivalent of stage 4's
  `UnmanagedAMLauncher` + `BigDiagAM`.
- **N4 (prediction, not design) — prefix length.** The RM's prefix is 113 characters, not ≈ 112 (§2.1 step 5): every
  retained array has length L = M + 113 = 16,777,329 at M_T (R0 dump). R changes by 4 bytes.
- **N5 (prediction, not design) — where the first OOM is thrown.** §2.7 predicted the first `OutOfMemoryError` most
  likely in an IPC handler decoding the next kill or on the dispatcher. In every T run it was on the dispatcher thread
  (`AsyncDispatcher: Error in dispatcher thread`), inside `RMAppManager.logApplicationSummary` (the D7 transient: the
  summary line of the kill that had just completed is built in a `StringBuffer` and encoded by log4j); the dispatcher's
  handler then calls `System.exit` ("Exiting, bbye..", exit status 255). That is outcome O1; no reading changes.
- **N6 (2026-12-07 16:35 MST, harness bug) — `alistrest-1` aborted and rerun.** In `run.sh` the A-LIST-REST burst
  started its `curl`s in the background and then ran a bare `wait`, which also waits for the run's own background jobs
  (sampler, `jstat`, probe, RM wrapper), so the run hung after its c = 2 burst. It was stopped by hand (probe, `jstat`,
  sampler and RM killed so that `run.sh` ran its cleanup); `run.sh` was fixed to wait only for the burst's own PIDs
  (`wait $cps`), and the run was repeated as `alistrest-2` after the main batch, on the same configuration and load.
  No reading of `alistrest-1` is used (its one c = 2 burst gave 2 × HTTP 200 of 65.6 MB, as in `alistrest-2`).
- **N7 (readings not resolved) — excerpt cap and A-LIST per-call step.** RM logs were cut to `head -3000` lines of
  marker matches before deletion; in `alistrest-2` the 16.8 MB summary lines pushed the halting thread's name outside that
  cap (the `rm1.out` line "Halting due to Out Of Memory Error..." and `exit=255` remain). The A-LIST c = 1 per-call heap
  step (§2.4 prediction 150–300 MB) was not resolved: no GC fell inside the 0.65 s call and `jstat` at 1 s does not separate
  it. Neither reading is load-bearing for a V criterion.
- **N8 (harness, before `arec-1`) — A-REC hook.** For the optional A-REC run `run.sh` lists the state-store folder after
  the kills (`rmstore-files.txt`) and, after restarting the RM, watches it for `HOLD2` = 300 s. Added before the run;
  no other run uses it.
- **Prediction notes (not design).** (a) CA ran at ⌊0.7 × k₁⌋ = 19 as frozen, but k₁ came out 28 (not ≈ 21), so the old
  generation after full GC was 94–95 % full (1,281–1,296 of 1,365.5 MiB) instead of the ≥ 30 % margin §2.4 expected; the
  whole heap was 64 % used and the old generation stayed flat for 600 s, which is the V2 reading. (b) The A-REST prefix is
  94 characters (user `dr.who`, no " at <ip>"), so L = M + 94 there. (c) After an RM exit the probe's next submission
  reuses an application id handed out by the dead RM, so the restarted RM's list shows one probe application with the old
  cluster timestamp; it is not one of the driver's applications.
