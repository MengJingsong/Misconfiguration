# Inserts the stage-4 audit amendments (2026-11-25, before any reading) into case-amended.md.
import sys
p = sys.argv[1]
t = open(p).read()
R = "/mydata/jingsong-s4/SNAPSHOT_QUOTA_DEFAULT-addSnapshot-snapshotQuota-run1"
def after(anchor, text):
    global t
    i = t.index(anchor)
    j = i + len(anchor)
    assert t.count(anchor) == 1, anchor
    t = t[:j] + text + t[j:]

after("  `hdfs.getSnapshottableDirListing()` → `getSnapshotQuota()`.\n",
f"""- *Amendment S4-A1 (2026-11-25, stage-4 audit, before any reading):* environment as run. Source copy
  `copy-source.sh {R}/src` (from the repository's `systems/hadoop/source`, clean) instead of `rsync ~/hadoop-3.4.2`;
  **no `install`** (it would overwrite the shared `~/.m2` 3.4.2 artifacts): the test runs offline in the copy,
  `mvn -B -o -pl hadoop-hdfs-project/hadoop-hdfs test -Dtest=TestSnapshotQuotaRetention -DtrimStackTrace=false
  -Dsurefire.fork.timeout=3600` (the module default fork timeout is 900 s, `hadoop-project/pom.xml:204`, too short
  for T1 at 65,536). `conf` also sets `dfs.heartbeat.interval=1` and `dfs.namenode.redundancy.interval.seconds=1`
  (only speeds up block invalidation; not on the snapshot path). The quota is set under `FSNamesystem.writeLock()`
  as written (`FSDirectory.writeLock()` only asserts in 3.4.2).
""")

after("  two equal readings (≤ 30 s), because block invalidation is asynchronous.\n",
"""- *Amendment S4-A2 (2026-11-25, before any reading):* settle rule. "Two equal readings 500 ms apart" can be met
  before the DataNode has received the invalidation (redundancy monitor + heartbeat), so a freed block could read as
  retained. Settled = the number of `blk_<id>` data files (not `.meta`) under the DataNode's storage dirs equals
  `fsn.getBlocksTotal()` (which drops at delete time for blocks no snapshot holds) **and** two consecutive readings
  500 ms apart are equal; timeout 60 s, logged `UNSETTLED` (then the reading is not used for a "freed" claim).
- *Amendment S4-A3 (2026-11-25, before any reading):* heap instruments. The harness runs
  `jcmd <own pid> GC.class_histogram` from inside the test (full GC) and reads instance counts of
  `snapshot.Snapshot`, `snapshot.Snapshot$Root`, `INodeFile`, `BlockInfoContiguous`. All T1 values of q run in one
  MiniDFSCluster, so B2f's "`Snapshot`/`Snapshot$Root` instance counts = q" is read as the **increase** over that
  value of q's loop. T2 (after round q and after release) and T3 (before the snapshot, after the delete) record the
  same classes as supporting readings; no row depends on them.
""")

after("  `createSnapshot(\"s1\")`, `delete(/t3_N/sub, true)`.\n",
"""- *Amendment S4-A4 (2026-11-25, before any reading):* T3 baseline. `filesTotal` baseline is read after
  `mkdirs /t3_N` and before `mkdirs /t3_N/sub`, so the B2f value "baseline + N + 1" counts `sub` and the N files;
  "≈" means within ±5.
""")

after("- Quota read-back: assert `getSnapshotQuota()==q` before the loop, so a refusal at q is not a coincidence.\n",
"""- *Amendment S4-A5 (2026-11-25, before any reading):* **C2, positive control for the inode observable** (C1 covers
  bytes only). `/t3_ctrl` (snapshottable, q=4), namespace quota 502 (`hdfs.setQuota(dir, 502, QUOTA_DONT_SET)`;
  the directory itself and `sub` count), then try to create N=1,000 empty files in `/t3_ctrl/sub`. Prediction:
  500 files created, the 501st refused with `NSQuotaExceededException`; `filesTotal` grows by 502 over the
  pre-`mkdirs` reading and stays there after `createSnapshot("s1")` and `delete(sub)`. Inode growth then stops at a
  level set by a binding cap, which the unconstrained T3 (N=10,000) passes. Row added to B2g.
""")

after("| Positive control C1 does not stop growth | The instruments do not see a binding cap; **not confirmed**. |\n",
"""| *(S4-A5, 2026-11-25)* C2 does not stop inode creation at 500 files | The inode observable cannot show a binding cap; **not confirmed**. |
""")

after("`hdfs dfsadmin -safemode get` = OFF.\n",
f"""- *Amendment S4-A6 (2026-11-25, stage-4 audit, before any reading):* environment as run. No new build: the
  distribution is the node's prebuilt `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`, copied to
  `{R}/hadoop`; every `/mydata/s3o39/...` path above means `{R}/...` (`nn`, `dn`, `tmp`, `logs`, `pids`, `src*`).
  `hdfs-site.xml` also sets `dfs.heartbeat.interval=1` and `dfs.namenode.redundancy.interval.seconds=1` (faster
  invalidation only). After `hdfs --daemon start namenode`, wait for the RPC port 9000 to listen before
  `hdfs dfsadmin -safemode wait` (case-notes: a too-early wait fails).
""")

after("  The 65,535 calls take roughly 10–30 minutes (curl process + one edit sync per op).\n",
"""- *Amendment S4-A7 (2026-11-25, before any reading):* the 65,535 WebHDFS `PUT ...?op=CREATESNAPSHOT` calls are
  made by a `python3` `http.client` driver on one keep-alive connection (same URL, same operation, same NameNode
  path as the curl loop), in chunks ending at n = 16,384, 32,768, 49,152 and 65,535 so the B3d readings are taken
  between chunks; it records the HTTP code of every call (expect 65,535 × 200).
""")

after("- Not directly observable: the exact heap of one snapshot (derive it from the histogram deltas over n).\n",
"""- *Amendment S4-A8 (2026-11-25, before any reading):* settle rule for `du -sb dn/current`: settled = the number of
  `blk_<id>` data files (not `.meta`) under `dn/current` equals JMX `BlocksTotal` **and** two consecutive `du -sb`
  readings 2 s apart are equal; timeout 180 s, logged `UNSETTLED`. (Two equal readings alone can precede the
  invalidation.)
""")

after("8. Stop: `hdfs --daemon stop datanode`, `hdfs --daemon stop namenode`; `jps` shows neither.\n",
"""- *Amendment S4-A9 (2026-11-25, before any reading):* **Q16 arm** (the optional patched build of B3b, made part of
  the run so the cluster tier sees the constant at a second value). Before step 8: build `hadoop-hdfs-3.4.2.jar` in
  the source copy with line 62 set to `SNAPSHOT_QUOTA_DEFAULT = 1 << 4;` (`mvn -o package`, never `install`; check
  with `javap -constants`); `hdfs dfsadmin -safemode enter`, `-saveNamespace`, `-safemode leave` (so the restart
  loads `/cap`'s 65,536 snapshots from the fsimage, whose loader does not check the quota, instead of replaying 65,536
  `OP_CREATE_SNAPSHOT` edits through line 188, which has no image-loading exemption, A3.4); stop the NameNode,
  swap the jar into the run's distribution copy, start the NameNode, wait. Then `/q16a` (S = 64 MiB) and `/q16b`
  (S = 256 MiB), each `allowSnapshot`, F = 1 file per round, rounds r = 1..18: `put src<S> /q16x/f_r`,
  `createSnapshot /q16x s<r>` (record rc and message), `rm -skipTrash /q16x/f_r`; readings after each round as P1.
  Then stop the NameNode, restore the stock jar (sha256 checked). Step 8 follows.
""")

after("  65,536; the uncaptured 1 GiB put/deleted at the cap is freed.\n",
"""- *Amendment S4-A9 (2026-11-25, before any reading)* — Q16: `lsSnapshottableDir` shows quota 16 for `/q16a`,
  `/q16b`; snapshots of rounds 1–16 accepted, rounds 17 and 18 refused with `Failed to add snapshot: there are
  already 16 snapshot(s) and the snapshot quota is 16`; after round 16 SPACE_CONSUMED (and DN bytes over the
  pre-arm level, +~0.8% `.meta`) is 16 × 64 MiB = 1 GiB for `/q16a` and 16 × 256 MiB = 4 GiB for `/q16b` (4× at the
  same count 16); the data of rounds 17–18 is freed (DN bytes back to the round-16 level).
""")

after("| C1 does not stop growth at 1 GiB | Instruments/workload cannot show a binding cap: **not confirmed**. |\n",
"""| *(S4-A9)* Q16: refused at the 17th snapshot with "snapshot quota is 16", retained 1 GiB vs 4 GiB at count 16 | The count cap follows the constant on a real NameNode while bytes follow S: supports **claim confirmed**. |
| *(S4-A9)* Q16: retained bytes equal for `/q16a` and `/q16b` at count 16, or set by 16 rather than S | **Claim refuted** (usage follows the constraint). |
| *(S4-A9)* Q16: no refusal at 17, or refused with another message | The patched constant is not the binding check: the Q16 reading is not taken (rerun). |
""")

after("  (`/r256`) reaches 4 GiB.\n",
"""  *Amendment S4-A10 (2026-11-25, before any reading):* boundary detail. `Quota.isViolated` refuses only when
  `usage > quota − delta` (`Quota.java:61-64`, `DirectoryWithQuotaFeature.java:182-187`), so a block that brings
  usage to exactly 1 GiB is allowed: round 1 (4 × 256 MiB = 1,073,741,824 B) completes, `s1` captures it, and the
  **first put of round 2** fails with `DSQuotaExceededException`; SPACE_CONSUMED stops at exactly 1 GiB. The
  meaning of C1 (growth stops at ≤ 1 GiB under a byte cap) is unchanged.
- *Amendment S4-A11 (2026-11-25, before any reading):* **C2, positive control for the inode observable** (P3):
  `/nsq` (snapshottable), `hdfs dfsadmin -setQuota 20002 /nsq`, `mkdir /nsq/sub`, then `touchz` batches of 5,000 up
  to 25,000 paths: creation is refused (`NSQuotaExceededException`, "The NameSpace quota ... is exceeded") after
  20,000 files; `FilesTotal` grows by ≤ 20,002 and stays after `createSnapshot /nsq s1` and `rm -r /nsq/sub`.
""")

after("| 65,537th refused with \"file system snapshot limit\" or \"per directory snapshot limit\" message | Config limits not raised (B3a); the line-188 reading is not taken, rerun. |\n",
"""| *(S4-A11)* C2 does not stop file creation at 20,000 | The inode observable cannot show a binding cap: **not confirmed**. |
""")

open(p,'w').write(t)
