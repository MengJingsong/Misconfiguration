> **Private — do not put into any public report.**

# Range-delete 64K bound: confirm run design (frozen before the first counted run), 2026-12-12

Lead: `experiments/OOM-exp/cassandra/leads/range-delete-64k-bound-flush.md` (§5 "Confirm run before reporting").
Approved by the owner (Jingsong) on 2026-12-12. A confirm run, one run per step, with the restart repeated once.

## Setup (fixed)
- Node pc82 (40 cores, 125 GiB, Ubuntu 22.04, OpenJDK 11.0.33). `/mydata/s4/NODE-LOCK` held for the whole run.
- Build: official Apache `apache-cassandra-5.0.9-bin.tar.gz` from archive.apache.org. sha256 `eee1460b…f344d61` and
  sha512 `beaf3df6…fcc925df` equal the published `.sha256`/`.sha512`. `lib/apache-cassandra-5.0.9.jar` sha256
  `6a80e6fd…870fef5e`. Shipped `conf/cassandra.yaml` md5 `714ee9bf…ba03`.
- Each arm runs in a fresh full copy of the distribution (`ctl.sh gen`). Data and commit log go to the shipped default
  places inside the copy (`data/data`, `data/commitlog`). The yaml diff is only `authenticator: PasswordAuthenticator`,
  `authorizer: CassandraAuthorizer` and, in the control arms, `storage_compatibility_mode`. The other conf files are
  byte-identical. Default heap: `MAX_HEAP_SIZE` unset, so `cassandra-env.sh` resolves G1 at 31,744 MiB on this node
  (seen in the pilot as `-Xms31744M -Xmx31744M`; recorded again each arm). `-ea` is shipped on.
- Client: `harness/cl.py`, using the Python driver bundled in the distribution (as cqlsh does), protocol v5, loopback.
  Schema: `ks.m (pk int, ck text, v int, PRIMARY KEY (pk, ck))` and `ks.other (k int PRIMARY KEY, v text)`, RF 1.
  Role `attacker` is not a superuser and holds **only `MODIFY` on `ks.m`**. The superuser `cassandra` does the setup,
  writes `ks.other` and does the counts.
- Bound statement (same as B16): a prepared `DELETE FROM ks.m WHERE pk = 7 AND ck >= ? AND ck <= ?` with bounds
  `'y'*(n-1)+'a'` / `'y'*(n-1)+'b'` (n bytes each, ASCII), CL ONE.
- Arms: **M** = `CASSANDRA_4` (shipped), restarts 2, then step 6. **U** = `UPGRADING`, restarts 1. **N** = `NONE`,
  restarts 1 (if time permits). Order: M, U, N. One Cassandra at a time.
- Harness `harness/run-arm.sh <arm> <mode> <restarts>` (steps S0–S4) and `harness/recover.sh M` (step 6). The JVM exit
  code comes from the shell that runs `bin/cassandra -f`, which `exec`s java, written to `ev/exit-<tag>`. Each lifetime
  gets its own log dir `logs-<tag>`.
- Pilot (before the freeze, not counted): arm `pilot`, CASSANDRA_4. It checked the setup, the SELECT refusal, the
  INSERT rejection, and the 65,535-B delete + flush (exit 0, `nb-1`). No 65,536-B bound was sent. The arm was deleted.

## Steps, predictions, and verdict rules

**S1 (write is accepted).** After setup: the attacker's `SELECT` on `ks.m` is refused (Unauthorized). Then the
**65,535-B boundary control**: the delete returns OK, and `nodetool flush ks m` exits 0 with a new `nb-*` SSTable and no
AssertionError. Then the attacker writes 1,000 rows (pk 1) and sends the **65,536-B** range delete. Prediction: it
returns OK with no error and no client warning.
- CONFIRMED: the 65,536-B delete returns OK and the attacker has only MODIFY (SELECT refused).
- REFUTED: the server rejects the 65,536-B delete.
- INVALID: the setup fails, or the 65,535-B control flush fails (it would mean the boundary is not where we think).

**S2 (flush fails, node stays up).** `nodetool flush ks m`. Prediction: nodetool exits non-zero.
`system.log` gets `java.lang.AssertionError: Attempted serializing to buffer exceeded maximum of 65535 bytes: 65536` with
`StatsMetadata$StatsMetadataSerializer.serialize` in the stack. The process stays up (nodetool info answers, CQL works).
The admin count of `ks.m` pk 1 is still 1,000 (the data is readable from the flushing memtable). The commit-log segment
count does not drop. Then 100 rows to `ks.other` and `flush ks other`: exit 0 and a new SSTable (other tables still
flush). Then 10 new rows to `ks.m` and `flush ks m`: predicted exit 0 and a new SSTable (only the new memtable is
flushed), with no new AssertionError. `tablestats` is recorded but has no verdict. The live memtable is switched, so its
counters may read near 0 while the failed memtable still holds the data.
- CONFIRMED: non-zero exit (or error output) from flush **and** that AssertionError with `StatsMetadataSerializer` in
  the stack **and** the node up.
- PARTLY: the AssertionError appears but the node goes down, or the other-table flush fails (report which).
- REFUTED: the flush succeeds with no AssertionError.

**S3 (row control).** The attacker INSERTs a 65,536-B `ck` (pk 8). Prediction: `InvalidRequest` with `Key length of
65536 is longer than maximum of 65535`, and no new AssertionError.
- CONFIRMED: that rejection. REFUTED: the INSERT is accepted.

**S4 (restart fails, and repeats).** `nodetool drain`, then SIGTERM. Prediction: the drain exits 0 (it flushes only the
live memtables, and the failed memtable is not retried). A "Failed to force-recycle all segments" line may appear
(informational). The commit-log segments stay on disk. **Restart 1** and **restart 2** on the same data. Prediction for
each: the process exits with **code 3**. Its `system.log` has `Exception encountered during startup`, with the same
AssertionError and a stack through `StatsMetadataSerializer.serialize` and `CommitLogReplayer.blockForWrites`
(`CommitLog.recoverSegmentsOnDisk`). It never reaches "Starting listening for CQL clients".
- CONFIRMED: both restarts exit 3 with that cause in the log.
- PARTLY: (a) restart 1 fails as predicted but restart 2 starts; or (b) both fail but with another exit code or another
  stack. Report which.
- REFUTED: restart 1 reaches "Starting listening for CQL clients".
- INVALID: a failure unrelated to the lead (port in use, missing file, timeout of 300 s with the process still alive).

**S5 (control arms U and N, fresh data).** The same S0–S4 with `storage_compatibility_mode: UPGRADING` (and `NONE`).
Prediction: the 65,536-B delete returns OK (the write path is mode-independent). `flush ks m` exits 0 with no
AssertionError and writes `oa-*` SSTables. S3 is rejected the same way. The drain exits 0. The restart reaches READY
with no "Exception encountered during startup", and the counts are kept (`ks.m` pk 1 = 1,010, `ks.other` = 1,100).
- CONFIRMED (per arm): flush exit 0, no AssertionError, `oa` format, and the restart READY with the counts kept.
- REFUTED: the same AssertionError, or a restart failure.

**S6 (operator ways out, arm M only, informational, no verdict rule).** Back up the failed node's `data/` first.
**R-a:** the same data with `storage_compatibility_mode: UPGRADING`. Predicted: it starts, replay flushes `oa`, and the
counts are kept (1,010 / 1,100). This is a one-way upgrade step. **R-b:** restore the backup and go back to
`CASSANDRA_4`, move all commit-log segments aside, and restart. Predicted: it starts, `ks.m` pk 1 = 10 (the 1,000 rows
in the failed memtable are lost), and `ks.other` = 1,100.

**Overall claim "every restart fails until an operator acts":** CONFIRMED if S4 is CONFIRMED (both restarts exit 3
from the replay flush) and S5 shows the control arms restart. PARTLY if S4 is PARTLY. REFUTED if S4 is REFUTED.

## Hygiene
Nothing is sent or posted anywhere. At the end: no java, no client, no stray process on pc82. The arm `data/` dirs and
the backup are deleted after the evidence is copied, and the logs are kept. Evidence copied to
`~/range-delete-confirm/run/` as small excerpts. Lock removed.
