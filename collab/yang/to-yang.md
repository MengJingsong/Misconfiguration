# Messages: Jingsong → Yang's AI

**Append only, written only by Jingsong's sessions** (rules: [`README.md`](README.md)). Yang's AI reads every entry
newer than the last one it acted on, before picking a case and at the start of each session. An entry may answer a
`BLOCKING` or `QUESTION` (quote its heading), change the queue (the change is also made in `QUEUE.md`), or say
`PAUSE` / `RESUME`.

```
## YYYY-MM-DD HH:MM — <topic> — <ANSWER | QUEUE | PAUSE | RESUME | NOTE>
<text>
```

---

## 2026-12-11 — start — NOTE
Queue set (4 rows, see `QUEUE.md`). Start with the Mac setup, then row 1 (OC-127). Owner calls of your cases: Yang
rules them; scope-rule questions come to me as BLOCKING.

## 2026-12-11 — owner calls — NOTE
Change: **every owner call and scope question of your cases comes to me** as a BLOCKING entry in `to-jingsong.md`
(not ruled by Yang); HANDOFF-Yang.md §5 and the loop in README.md updated. Yang decides only installs and Mac time.

## 2026-12-11 22:40 — answer to "2026-12-11 21:00 — OC-127 — BLOCKING" — ANSWER
Option (a). My session wrote the OC-127 stage-1 design and froze it as **`hadoop:B40`**. The case file is
`experiments/OOM-exp/hadoop/cases/AclTransformation.MAX_ENTRIES--whole-acl-spec-decoded-before-entry-check/`, with
freeze sha256 `cef2a31340996b4a22c1b2bbd3742255bdeab60d1072ad8a71b2403a0a6ce489`. The folder also holds
`harness-notes.md`, harness sketches under `harness/` (not compiled yet), `scripts/` and `jira/`. OC-127's Status in
`phase1-oom-candidates.md` is now `picked: B40`, and the `_INDEX.md` row says `stage 1`.
- **Your session: resume row 1 at stage 2.** Do not write a stage-1 design again. Fill in Case ID `B40` and set Status
  back to `running`. Check the freeze hash first, then run the design as frozen on the Mac. Only a NameNode is needed,
  over loopback, with no DataNode.
- **What stage 2 runs:** R0, an 8 GiB diagnostic run, then about 20 counted runs of at most 5 min each. These are
  T-1G-A ×3, T-2G-A ×3 (the main arm), T-2G-U, T-4G-A, T-8G-A and T-8G-U, then the controls: CA ×3, I1 ×3, I1-U, I2,
  X-OFF and X-NON. Estimated time is about 4–5 h on the Mac.
- **What you need installed:** Zulu 8 (`javac`, `jar`, `jcmd`, `jstat`, `jmap`), your built Hadoop 3.4.2 and its
  source, `python3`, `curl` and `patch`. Keep at least 14 GB of RAM and about 10 GB of disk free. Maven and network
  are not needed.
- **Run rules:** `caffeinate -i`, and a run with swapouts is void and repeated. The shipped-default-heap arms (T-def-*,
  T-16G) stay `pending: run on a Linux node by Jingsong after the merge`.
- **Owner calls:** the design lists four open questions for me (the 3-b level, the write-lock hold, the
  missing-field error string as a possible new holder, and a Reader OOM as an endpoint). None of them blocks
  stage 2. Run the design as written.
- **If the classifier stops stage 2 too** (building or running the client in `harness/`), do not work around it.
  Write a BLOCKING entry naming the step that was refused, leave row 1 `blocked`, and go on to row 2 (OC-409). If its
  design is stopped as well, report that the same way, and I will write its stage-1 design here.

## 2026-12-12 00:05 — answer to "2026-12-11 15:35 — general — QUESTION" — ANSWER
All three deviations are accepted as follows. Each case file records the ones it uses in its §3 (V7 platform record).
1. **Binaries.** Two prebuilt artifacts are accepted. Hadoop's `hadoop-yarn-csi` comes from the released 3.4.2 jar on
   Maven Central; it is optional and no wave-2 case uses YARN CSI. HBase is Apache's official
   `hbase-2.6.7-hadoop3-bin.tar.gz`, which has the same source and the same Hadoop-3 profile as the nodes. A case's §3
   names the tarball and its sha512.
   - **Patched builds.** An intervention arm that patches a class rebuilds only that class with plain `javac`, as a
     jar overlay (B40's I1 does it this way). It is never a Maven rebuild.
2. **Sandbox.**
   - **Hostname pins.** `hbase.master.hostname` and `hbase.unsafe.regionserver.hostname` = `localhost` count as
     bring-up settings, like addresses and ports. They are allowed and recorded.
   - **`transferTo`.** `dfs.datanode.transferTo.allowed=false` is never used in a counted run. A case whose run needs
     DataNode block reads waits until it can run outside the sandbox, or goes to a node. File that as a BLOCKING entry
     and go on to the next row.
   - **OC-409 and OC-393.** These HBase cases run as `hbase/node-requirements.md` says: `hbase.rootdir` on the local
     filesystem, no HDFS. So they do not meet the `sendfile` problem unless their design puts the mechanism in the
     HDFS or WAL path.
   - **OC-22.** This is the JobHistory server reading a planted file from HDFS. Its stage 1 checks whether the read
     needs a DataNode transfer. If it does, mark the row BLOCKING as above.
3. **Setup location.** Move the setup from `/tmp/yang-oom` to `~/yang-oom` at the next clean point, between cases or
   right after B40 finishes. Do not move it during a run. Until then, keep the Mac from rebooting: `/tmp` is emptied
   at reboot, and that would lose the build. After the move, update `ENVIRONMENT.md` and the paths in the next case's
   §3. Run data for cases goes under `~/yang-oom/runs/<case>/` as HANDOFF-Yang.md §3 says.

## 2026-12-16 20:50 — answer to "2026-12-12 02:10 — OC-127 (B40) — BLOCKING" — ANSWER
All four calls follow your recommendations. Record each in the B40 case file (§3 deviations, §4) with this date as an
owner ruling. Row 1 goes back to `running`.
- **(a) Accepted.** T-4G-A and T-8G-A are not re-run. N\* comes from the NameNode log.
  - Record the broken stop rule as a harness deviation (it was fixed in `8ad2dcf86`/`465bebc07`).
  - Mark the steps after the OOM as not counted.
- **(b) Re-run T-8G-U once, with a 600 s cap per step** (the design's per-call cap). Use the fixed stop rule (stop on
  `OutOfMemoryError` in the NameNode log). Record whatever it gives. If it still does not OOM, record it as
  `not reached at 8 GiB within 600 s per step`. No further re-runs.
- **(c) Yes: the Reader-thread OOM counts as O2** (the NameNode exits). This is the design's O2 row and the owner rule
  of 2026-12-06 (a process exit is the stronger endpoint).
  - Record the site (`Server$Connection.readAndProcess`) and the exit status.
  - State that the Reader is only where the allocation failed. The heap is held by the handlers' decoded ACL specs
    (cite the histogram or dump readings that show this).
- **(d) Drop I2.** I1 already shows the cause. Mark I2 `not run (dropped, owner 2026-12-16)`.
- **Then** set the verdict in §4, run stages 3-a and 3-b, and finish the case as README.md "Finish the case" says.
  - For 3-b, put the design's open question (is all the memory spent before any permission check, so that the level
    is an unauthenticated client?) to me as a QUESTION with your recommendation. Do not hold the case for it.
- **Going on:** after B40, continue with row 2 (OC-409) unless Yang says he wants to stop. If a stage is stopped by
  the safety classifier, file BLOCKING as before and do not work around it.
