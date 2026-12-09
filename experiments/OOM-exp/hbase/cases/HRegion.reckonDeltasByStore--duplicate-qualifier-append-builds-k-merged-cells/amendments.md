# hbase:B1 stage-2 amendments and harness fixes

Each entry is dated (pc75 clock, MST) and written before the readings it affects. None changes an arm, a load, a budget,
a capacity constraint or a prediction of §2.

## H1 — harness fix: the RS `.out` loses the JVM's OOM lines (2026-12-08 22:30 MST; affects runs from T-2G-2 on)

**Found in:** CAL-80 and CAL-160 (22:21, 22:24). Both RS processes were killed after an `OutOfMemoryError` (heap dumps
written), but their `.out` held only `hbase-daemon.sh: line 265: <pid> Killed …` and `line 92: kill: (<pid>) - No such
process` (343 B). Cause: `hbase-daemon.sh start` opens `${HBASE_LOGOUT}` with `>` (offset 0) for its `internal_start`
child, which appends the JVM's output with `>>`; when the JVM dies, the outer shell writes its `Killed` message through
its own descriptor at offset 0, over the JVM's first lines (`java.lang.OutOfMemoryError: …`, `Dumping heap …`,
`# -XX:OnOutOfMemoryError="kill -9 %p"`, `Executing /bin/sh -c "kill -9 <pid>"`). This is the same symptom stage-4
order 56 recorded ("RS `.out`: `Killed`", §1.3). §2.6's endpoint instrument (`.out` lines) therefore cannot work as
written.

**Fix (instrument only):** every RS from T-2G-2 on also gets `-XX:+UnlockDiagnosticVMOptions -XX:+LogVMOutput
-XX:LogFile=<run>/logs/rs-vm.log` through `HBASE_REGIONSERVER_OPTS` (appended after the shipped options like the dump
flags, `bin/hbase:642`). It mirrors the VM's own tty output (the OOM message with its kind — `Java heap space` or `GC
overhead limit exceeded` — and the `OnOutOfMemoryError` lines) into a file; it does nothing before the failure. Checked on
a toy JVM on pc75 (22:27): the file held `# java.lang.OutOfMemoryError: Java heap space`, `# -XX:OnOutOfMemoryError=
"kill -9 %p"`, `#   Executing /bin/sh -c "kill -9 <pid>"`. For R0–T-2G-1 the first-OOM evidence is the heap dump (the
thread constructing the `OutOfMemoryError`, `hprof_scan.py`), the GC log and the process exit.

*H1 addendum (22:37):* in T-2G-2 the file held only a `-Dproc_zkcli` JVM's header: `hbase-daemon.sh`'s cleanup runs
`hbase zkcli` with the same `HBASE_REGIONSERVER_OPTS`, and it overwrote the RS's file. From T-2G-3's successor on (CA-2G-1)
the file name carries the pid (`rs-vm-%p.log`). T-2G-2 and T-2G-3 have their first OOM from the dump (both dumped arms).

## H2 — harness fix: in-place edit of `run.sh` aborted T-2G-1's tail and spoiled the first T-2G-2 (2026-12-08 22:35 MST)

**What happened:** H1 was installed by overwriting `harness/run.sh` on the node at 22:27, while T-2G-1's `run.sh` was in
its 120-s observation `sleep`. Bash reads a script as it runs, so after the sleep it read the new file at the old offset
and stopped with `syntax error near unexpected token 'done'` (run.log). T-2G-1's **endpoint had already been recorded**
(RS killed at +6.0 s at 22:27:13; heap dump written) but its cleanup did not run: its ZooKeeper, HMaster, victim and
sampler stayed up. The batch then started T-2G-2 at 22:29:14; its ZooKeeper and HMaster could not bind 2181/16000 and its
RS registered with T-2G-1's master. **That first T-2G-2 is invalid** (row O8, not a reading); it was stopped before its
Append (22:31), its folder kept as `runs/T-2G-2-invalid` (logs only), and T-2G-2 was rerun from a clean node.
T-2G-1's endpoint extraction, dump scan and dump deletion were done by hand at 22:35 with the same commands as
`run.sh` (noted in its `endpoint.txt`).

**Fix:** (a) harness files are installed by copy-then-`mv` (a new inode) and `batch.sh` runs a private copy
`runs/.run-<run>.sh` of `run.sh` per run; (b) `run.sh` refuses to start (exit 3, batch stops) if any HBase JVM or
listener on 2181/16000–16030 is up. No arm, load, budget or prediction changed.

## Notes (not amendments)

- **N1 (22:14):** the single class `harness/B1Client.java` with modes `setup` / `append` / `put` / `get` / `itp` /
  `victim` stands for §2.5's `B1Setup`, `B1Append`, `B1Victim`; same settings, users and outputs.
- **N2:** the RS runs in a transient systemd user scope with `MemorySwapMax=0` (`memory.max = max`), because the node has an
  8 GiB swap partition (§2.3 expected none); `cgroup.txt` per run.
