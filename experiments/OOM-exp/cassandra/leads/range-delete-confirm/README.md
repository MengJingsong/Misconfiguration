> **Private — do not put into any public report.**

# Range-delete 64K bound: confirm run on pc82 (Cassandra 5.0.9), 2026-12-12

Lead: `experiments/OOM-exp/cassandra/leads/range-delete-64k-bound-flush.md`, §5. Approved by the owner (Jingsong),
2026-12-12. Nothing was sent or posted anywhere.

**Conclusion: CONFIRMED.** At the shipped `storage_compatibility_mode: CASSANDRA_4`, a role that holds only `MODIFY` on
one table gets a 65,536-B range-delete bound accepted with no error and no warning. The table's next flush fails on the
`StatsMetadataSerializer` assertion while the node stays up. Both restarts on that data exit with code 3 during
commit-log replay (`CommitLogReplayer.blockForWrites`). The node stays down until an operator acts: either it moves the
commit log aside, losing the table's unflushed writes (1,000 rows here), or it switches the mode to `UPGRADING`, a
one-way step. Under `UPGRADING` and `NONE` on fresh data, the same statement flushes as `oa` and the node restarts. The
"every restart fails" claim, inferred from code in the lead, is now observed: 2 of 2 restarts failed the same way.

## Design
`DESIGN.md`, frozen 2026-12-12T19:09:15Z before the first counted run. sha256 `70821394…1fc5335a9`, with the harness
hashes, in `design-freeze-sha256.txt`. There were no amendments after the freeze.
- pc82, the official `apache-cassandra-5.0.9-bin.tar.gz` (sha256 `eee1460b…f344d61` and sha512 `beaf3df6…fcc925df`
  equal Apache's published `.sha256`/`.sha512`; `run/dist-checksums.txt`). Jar sha256 `6a80e6fd…870fef5e`.
- One fresh copy of the distribution per arm. The yaml diff is only `PasswordAuthenticator`, `CassandraAuthorizer` and,
  in arms U and N, `storage_compatibility_mode` (`run/*/ev/yaml*.diff`).
- Default heap: `-Xms31744M -Xmx31744M`, G1, `-ea`, resolved `MaxHeapSize=33285996544`.
- Schema `ks.m (pk int, ck text, v int, PRIMARY KEY (pk, ck))` and `ks.other`. Role `attacker` is not a superuser and
  holds only `MODIFY ON ks.m`. The attacker's SELECT is refused: "User attacker has no SELECT permission on <table
  ks.m>". Statement as in B16: a prepared `DELETE FROM ks.m WHERE pk = 7 AND ck >= ? AND ck <= ?` with bounds
  `'y'*(n-1)+'a'` / `+'b'`.
- Arms: **M** `CASSANDRA_4` (restart ×2, then step 6), **U** `UPGRADING` (restart ×1), **N** `NONE` (restart ×1).

## Results (predicted → observed)

| Step | Prediction | Observed (arm M unless stated) | Verdict |
|---|---|---|---|
| S1 65,535-B control | OK; flush exit 0, `nb-1` | OK; flush exit 0, `nb-1-big`, 0 AssertionError | as predicted |
| S1 65,536-B delete (MODIFY only) | accepted, no warning | `range delete bound 65536 B -> OK warnings=None` | **CONFIRMED** |
| S2 `nodetool flush ks m` | non-zero exit; AssertionError in `StatsMetadataSerializer`; node up | **exit 2**, `error: Attempted serializing to buffer exceeded maximum of 65535 bytes: 65536`. system.log: `ERROR [MemtablePostFlush:1] … JVMStabilityInspector.java:70`, `java.lang.AssertionError … at ByteBufferUtil.writeWithShortLength(:366) at StatsMetadata$StatsMetadataSerializer.serialize(StatsMetadata.java:444)` … `ColumnFamilyStore$Flush.flushMemtable(:1334)`. Node up (gossip and native transport active). | **CONFIRMED** |
| S2 details | data readable; segments not freed; other tables flush | `count ks.m pk=1: 1000` (still readable); tablestats SSTable count 1, live memtable 0 cells (switched), pending flushes 0; commit-log segments 2 → 2; `flush ks other` exit 0 (`nb-2`); 10 new rows + `flush ks m` exit 0 (`nb-3`), no new AssertionError. The aborted `nb-2` of ks.m was logged "Completed flushing … nb-2-big-Data.db" and then removed. | as predicted |
| S3 INSERT with a 65,536-B ck | rejected | `InvalidRequest … Key length of 65536 is longer than maximum of 65535` | **CONFIRMED** |
| S4 drain + stop | drain exit 0; segments stay | drain exit 0, `AbstractCommitLogSegmentManager.java:392 - Failed to force-recycle all segments; at least one segment is still in use with dirty CFs.`, `DRAINED`; SIGTERM exit 143; 2 segments stay | as predicted |
| S4 restart 1 | exit 3, `Exception encountered during startup` via `CommitLogReplayer.blockForWrites` | **exit 3** after ≈ 13 s. `ERROR [main] … CassandraDaemon.java:887 - Exception encountered during startup` / `RuntimeException: ExecutionException: AssertionError: Attempted serializing … 65536` at `FBUtilities.waitOnFutures` ← `CommitLogReplayer.blockForWrites(:272)` ← `CommitLog.recoverFiles(:230)` ← `recoverSegmentsOnDisk(:208)` ← `CassandraDaemon.setup(:345)`; caused by the same `StatsMetadataSerializer.serialize(:444)` stack. No CQL listener. | **CONFIRMED** |
| S4 restart 2 | the same | **exit 3**, identical stack (`run/M/ev/r2-startup-excerpt.txt`) | **CONFIRMED** |
| S5 arm U (`UPGRADING`) | flush OK as `oa`; restart READY; counts kept | the 65,536-B delete is accepted; `flush ks m` exit 0 (`oa-2-big`); 0 AssertionError; INSERT rejected the same way; drain clean (no force-recycle error); restart READY, 0 replayed mutations; counts 1010 / 1100 | **CONFIRMED** |
| S5 arm N (`NONE`) | the same | the same as U (`oa-*`, exit 0, restart READY, 1010 / 1100) | **CONFIRMED** |
| S6 R-a: same data, mode → `UPGRADING` | starts; no loss | READY, no startup exception; replay wrote `oa-4-big`; counts **1010 / 1100** (nothing lost) | as predicted |
| S6 R-b: same data restored, `CASSANDRA_4`, commit log moved aside | starts; ks.m unflushed rows lost | READY; counts **10 / 1100**: the 1,000 rows in the failed memtable are lost | as predicted |

**Deviations and extra observations.**
- No deviation from the frozen design. The client is the Python driver bundled with 5.0.9 rather than B16's Java
  client, and the schema is `ks.m` rather than `b16.m`. Both were fixed in the design, and the statement is the same.
- Unlike B16, the bad memtable was flushed explicitly before the drain. So the drain did not retry it and logged no
  "Caught exception while waiting for memtable flushes"; it logged only the force-recycle error.
- Each failed restart leaves two new commit-log segments (2 → 4 → 6 files, preallocated 32 MiB each, sparse: 476 KiB on
  disk in total). Restart 2 replayed all four earlier segments. Under a supervisor that restarts on failure, the files
  would accumulate. This was not measured further.
- Each failed restart logs 4 "java.lang.AssertionError" lines. They are one event: the flush thread's log line plus the
  startup exception's cause chain.

## Node state at the end
No java, cqlsh or client process on pc82. The arm `data/` dirs (data and commit log), the step-6 backup and the moved
commit log were deleted. The logs are kept under `pc82:/mydata/jingsong-oom/range-delete/arms/*/logs-*`, the steps
under `…/out/`, and the tarball under `…/dist/` (419 MiB total). `/mydata/s4/NODE-LOCK` was created at the start
(19:03 UTC) and removed at the end.

## Files
- `DESIGN.md`, `design-freeze-sha256.txt`
- `harness/`: `cl.py` (client), `ctl.sh` (node controller), `run-arm.sh` (S0–S4), `recover.sh` (S6)
- `run/steps-M.txt`, `steps-M-recover.txt`, `steps-U.txt`, `steps-N.txt`: the full step outputs
- `run/{M,U,N}/ev/`: yaml diffs, nodetool outputs (`nt-*.out`), JVM exit codes (`exit-*`), assertion and startup
  excerpts, tablestats, stdout of each lifetime
- `run/{M,U,N}/logs-*/system.log`: system.log of each lifetime (debug and gc logs not copied)
- `run/pilot-evidence/`: the pilot before the freeze (no 65,536-B bound sent)
- `run/dist-checksums.txt`
