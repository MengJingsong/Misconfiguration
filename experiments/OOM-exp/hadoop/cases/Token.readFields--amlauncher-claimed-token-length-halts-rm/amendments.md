# U3 stage-2 amendments and implementation notes (stage 2, 2026-12-06)

**Design amendments after the freeze: none.** Every arm, repetition, budget, control and the intervention of §2.8 ran as
frozen (33 runs on `pc72`, 13:18–15:25 MST; boundary inside the predicted (3, 3.5] GiB, so no extra bisect run).

Implementation notes (not design changes), all before the readings they affect:

- **N1 (13:05–13:17, before any reading).** Harness bugs in the first two R0 attempts: `ps` without `-ww` truncated the
  command line, and the RM's classpath is passed in the `CLASSPATH` environment variable, so the RM was not found by its
  configuration directory. Both attempts were stopped before the driver's second submission and kept as
  `runs/r0-aborted`, `runs/r0-aborted2` on the node (no readings used). Daemons are now matched on
  `-Dhadoop.log.dir=<run>/logs`.
- **N2 (13:20, after R0, before the T arms).** The driver logs the serialized size of its `SubmitApplicationRequest`
  proto (`request_proto_bytes`) as the K proxy, because the RM's `ReceivedBytes` also counts the probe's calls.
- **N3 (13:31, after T-VM-2G run 1).** (a) `dump-analyze.sh` rewritten: its histogram parsing did not match jhat's HTML
  and its non-zero exit status kept the dump from being deleted; the three T-VM-2G dumps were analysed by hand with the
  new script and deleted. (b) After an RM exit the driver's YARN client kept retrying for ≈ 113 s before reporting the RM
  unreachable (despite `connect.max-wait.ms` = 10000); `run.sh` now runs the driver in the background and stops it 15 s
  after the RM's exit status is recorded. The endpoint reading (RM exit status and time, logs) does not depend on the
  driver. Runs tvm2g-2 and tvm2g-3 ran on the old `run.sh`; the new one was installed by an atomic `mv` between runs.
- **N4 (prediction, not design).** R0 showed that the RM allocates the claim **once per application**, not once per
  attempt as §2.1 step 6 and the CA row predicted: `AMLauncher.setupTokens` calls `tokens.rewind()` only after a
  successful parse (`AMLauncher.java:235`), so after the first `EOFException` the shared buffer stays at its end and
  attempt 2 fails reading the magic (`Credentials.java:275`, `EOFException`; with the I1 build `:277`, "Bad header found
  in token storage."). Recorded as a deviation in §3; no arm was changed.
- **N5 (A-rec, found 16:12 MST after the session resumed from a usage-limit stop; no design change, no rerun).** In
  `run.sh` `wait_nodes` assigned the global variable `n`, which the A-rec watch loop also used as the restart counter.
  After the third RM (`rm3`) started, the loop therefore read `n = 1`, logged "rm1 exited" every ≈ 12 s and called
  `start_rm 2`; every call was refused by the `yarn` script's pid-file check ("resourcemanager is running as process
  3598503. Stop it first …"), exit 1, no JVM started, so `rm3` ran undisturbed until the watch ended. The spurious calls
  overwrote `rm2.out` and `rm2.exit`; rm2's real exit (`exit=255`, 900.9 s after it came up) is in `run.log`, and its RM log
  (FATAL stack) is intact. Fixed in the repository's `harness/run.sh` (`local n`). The optional arm was not rerun: its
  question (is the recovered application relaunched, and does it halt the RM again) is answered by `rm2`.
