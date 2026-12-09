# Hadoop — stage 3-a JIRA check

Rules: [`../../oom-agent-playbook.md`](../../oom-agent-playbook.md#stage-3-a--jira-check); Hadoop sources and projects
(HADOOP, HDFS, YARN, MAPREDUCE; git history `~/jira-s3/hadoop-history.git`, tag `rel/release-3.4.2`):
[`../node-requirements.md`](../node-requirements.md). Read-only: one fresh agent per case, each JQL query logged with its
hit count in the case's file, raw JSON in `<case>/`; nothing posted to JIRA. Labels and counts as in the
[Cassandra README](../../cassandra/stage3-jira-check/README.md).

## Counts (snapshot 2026-12-08)

| | Cases |
|---|---|
| True positives | 19 (C1, U2, U3, U4, C5, U6, C7, B8, B9, B10, S1, U11, U12, B13, B30, U31, B32, B33, U34) |
| Checked | 19 (C1, U2 on 2026-12-06; U3, U4, C5, U6, C7, B8, B9, B10, S1 on 2026-12-07; U11, U12, B13, B30 on 2026-12-07, second batch; U31 on 2026-12-08; B32, B33, U34 on 2026-12-08, third batch); pending 0 |
| Mentioned in JIRA (exact or partial) | 15 — exact 3 (U6, U31, B33), partial 12 (C1, C7, B8, B9, B10, S1, U11, U12, B13, B30, B32, U34; B32 and U34 by the owner's ruling of 2026-12-08) |
| — by state of the matching issue | open 5 (U6: HADOOP-18389; B8, B10: MAPREDUCE-7277 reopened, fix reverted; U11: YARN-1551; U34: HDFS-3346); fixed in 3.4.2 without covering the mechanism 9 (B32: HDFS-10312 (the protobuf size guard kept for block reports only); B33: YARN-65 (exact; the fix clears only the PB builder); C1: HADOOP-9676; C7: HDFS-2006/8900; B9, S1, B30: HDFS-5788; U12: YARN-65; B13: YARN-8609 → YARN-3998/YARN-5576); fixed in 3.4.2, mechanism reintroduced later 1 (U31: HADOOP-8986, fix in 3.4.2, retention back through HDFS-13665's `rv`, also in 3.4.2) |
| Not mentioned | 4 — U2, U3, U4, C5 (`new`; related issues only) |
| Documented | 0 (C7 partly: `ExtendedAttributes.md:78` names the per-inode cost, not the total) |
| Labels | new 4 (U2, U3, U4, C5), known-open 5 (U6, B8, B10, U11, U34), known-fixed (incomplete) 10 (C1, C7, B9, S1, U12, B13, B30, U31, B32, B33; U31 is `regression` on the merits, indexed as known-fixed (incomplete), owner flag) |

## Per case

| Case | Label | Matched issues |
|---|---|---|
| [C1](C1.md) | known-fixed (incomplete) | HADOOP-9676 (per-frame cap, in 3.4.2; partial), HADOOP-9441 (open; partial), HDFS-4940 (cannot reproduce; partial) |
| [U2](U2.md) | new | related only: HDFS-1087, HDFS-3535, HDFS-11048, HDFS-15890, HDFS-6888 (the `cmdlist` key that removes the holder); trunk 2026-12-06 unchanged; not documented |
| [U3](U3.md) | new | related only: YARN-2893, YARN-5910 (removed the non-secure submit-time parse), HADOOP-8507/8361/8275 (length caps elsewhere), YARN-1546/1548 (open, payload size); trunk 2026-12-08 unchanged; not documented |
| [U4](U4.md) | new | related only: HDFS-7454 (origin of ACL-name interning), HDFS-4236 (no user-name length limit), HDFS-16798/HDFS-16933 (table counter/race), HDFS-11421 (WebHDFS-only ACL regex, no length bound); trunk 2026-12-08 unchanged; not documented |
| [C5](C5.md) | new | related only: HDFS-47 (stale Not A Problem, 0.16 buffers), HDFS-2452 (Fixed, in 3.4.2, tolerates OOM), HDFS-4475 (Invalid), HDFS-15469/12393/17630 (per-packet cap), HDFS-17973 (open, opt-in other buffer); trunk 2026-12-08 unchanged; not documented |
| [U6](U6.md) | known-open | HADOOP-18389 (open; exact), HADOOP-8942 (open; partial; HADOOP-10233 dup), MAPREDUCE-4730 (MR workaround in 3.4.2, IPC queue untouched; partial); not documented |
| [C7](C7.md) | known-fixed (incomplete) | HDFS-2006 (per-inode limits in 3.4.2; partial), HDFS-8900 (hard limit in 3.4.2; partial); related HDFS-9035 (open), HDFS-6690, HDFS-12051; docs name the per-inode cost only |
| [B8](B8.md) | known-open | MAPREDUCE-7277 (Reopened; fix e2322e1117a reverted by fbb87754306, both in 3.4.2; partial); related: HADOOP-3638, YARN-867, YARN-1593, MAPREDUCE-2168, MAPREDUCE-6197/7237; not documented |
| [B9](B9.md) | known-fixed (incomplete) | HDFS-5788 (location budget, in 3.4.2; partial), HDFS-15392 (open; partial); related: HDFS-4305/5517 (limit enforced on addBlock only), HDFS-15400/15401 (open, warnings only); trunk unchanged; not documented |
| [B10](B10.md) | known-open | MAPREDUCE-7277 (reopened; fix e2322e1117a reverted by fbb87754306, net not in 3.4.2; partial); related only: MAPREDUCE-7455, MAPREDUCE-2541, MAPREDUCE-4384, HADOOP-3638, YARN-867; trunk 2026-12-08 unchanged; not documented |
| [S1](S1.md) | known-fixed (incomplete) | HDFS-5788 (location budget, fixed 2.3.0, in 3.4.2; partial); related HADOOP-8942 (open), HDFS-13616, HDFS-16986; not documented |
| [U11](U11.md) | known-open | YARN-1551 (open; partial, review asked for a kill-reason hard limit, never committed), YARN-1547 / YARN-6125/6967 (A-UNREG; open / in 3.4.2, length only), YARN-6285 (A-LIST; open); related YARN-3692, YARN-1545/1546, YARN-65, YARN-4464, YARN-7150; trunk unchanged; not documented |
| [U12](U12.md) | known-fixed (incomplete) | YARN-65 (fixed 2.9.0, in 3.4.2, stale proto keeps AM spec; partial, exact for T-done; dup YARN-6524), YARN-1546 (open; partial); related: YARN-8972 (Router only), YARN-3934, YARN-5006, YARN-7386, YARN-5028; trunk unchanged; not documented |
| [B13](B13.md) | known-fixed (incomplete) | YARN-8609 (Duplicate → YARN-3998 cap, in 3.4.2; partial, T7S holder); related YARN-11457 (open), YARN-2934, YARN-499, YARN-11703/12009, HADOOP-12502; trunk unchanged; not documented |
| [B30](B30.md) | known-fixed (incomplete) | HDFS-5788 (location budget, fixed 2.3.0, in 3.4.2, per listing not per batched call; partial); related HDFS-13616, HDFS-985, HDFS-202, HDFS-5517, HDFS-16986, HDFS-16044, HADOOP-8942 (open); trunk unchanged; not documented |
| [U31](U31.md) | known-fixed (incomplete) (regression on the merits) | HADOOP-8986 (exact; fix 12eb3b8abc0 in 3.4.2 nulls only rpcResponse), retention reintroduced by HDFS-13665 rv (in 3.4.2, also 2.10.0/3.1.3/3.2.1; related); related HDFS-13399, HADOOP-4802/6460, HADOOP-18389 (open, U6 holder); trunk unchanged; not documented |
| [B32](B32.md) | known-fixed (incomplete) | HDFS-10312 (fixed, in 3.4.2; protobuf 64 MB guard raised for NameNode block reports only; partial by the owner's ruling 2026-12-08, agent: related); related: HADOOP-16557 (protobuf-3 upgrade dropped the 64 MiB default unremarked), HDFS-7988/HDFS-2058 (`vintPrefixed` history, no cap), HADOOP-18197/19289 (parser CVE upgrades); trunk, branch-3.4 and branch-3.5 unchanged; not documented |
| [B33](B33.md) | known-fixed (incomplete) | YARN-65 (exact; fix `06e5a7b5cf1` in 3.4.2: `setAMContainerSpec(null)` only clears the PB builder, the RPC-parsed proto keeps the launch context), dup YARN-6524; related YARN-1546 (open); trunk unchanged; not documented |
| [U34](U34.md) | known-open | HDFS-3346 (open, FSImage deserialization fuzz test never done; partial by the owner's ruling 2026-12-08, agent: related); related: HDFS-3134 (edit-log length caps, in 3.4.2), HDFS-5698 (origin of the pre-allocation), HDFS-1033/HDFS-6368 (requestor check secure-only by design), HADOOP-16314 (HTTP filter, anonymous by default), HDFS-3277 (fallback among same-txid copies only); trunk unchanged; not documented |

**Owner flags (C1):** `known-fixed (incomplete)` (Cassandra R14/B15 precedent) vs `known-open (partial: HADOOP-9441)`;
HADOOP-9441 arguably exact (C1's I2 arm removes the OOM by allocating as bytes arrive, HADOOP-9441's root cause), kept
partial because its trigger is one oversized frame.

**Owner flags (2026-12-07 batch; label borderline calls, from each case file):**
- **U3:** HADOOP-8507 (DelegationTokenIdentifier field caps, in 3.4.2) kept related (different holder); partial would make it `known-fixed (incomplete)`.
- **C5:** HDFS-47 re-rated from stage 1's partial to related (fixed-size 0.16 buffer, not a declared-length one); partial would give `known-wontfix / by design` (stale Not A Problem closure).
- **U6:** HADOOP-18389 rated exact (same holder and root cause; a lossy network instead of a non-reading client); MAPREDUCE-4730 (partial, MR-side workaround in 3.4.2) could point to `known-fixed (incomplete)`, kept `known-open` because an exact issue is open.
- **C7:** stage 1 said `new`; HDFS-2006/HDFS-8900 rated partial (design review raised malicious NN bloat; per-inode and per-xattr limits in 3.4.2). Alternatives: `known-wontfix / by design` (both reviews accepted the total), or `new` if both are related.
- **B8, B10:** MAPREDUCE-7277's stated root cause over-counts (opposite to B8's uncounted keys and B10's counter wrap); rated partial as an OOM reported on the holder with no root cause (as HDFS-4940 for C1); related would make each `new`.
- **B9:** stage 1 said `known-open (partial: HDFS-15392)`; HDFS-5788 re-rated partial → `known-fixed (incomplete)`; if related, `known-open`.
- **S1:** stage 1 said `new`; HDFS-5788 rated partial (its measured holder was the responder queue, not S1's in-handler build); if related, `new`.

**Owner flags (2026-12-07 second batch: U11, U12, B13, B30; from each case file):**
- **U11:** YARN-1551 (open; the review asked for a hard limit on the kill reason, never committed) rated partial (C7 precedent); stage 1 said related → `new` if related, unless the arms count (A-UNREG: YARN-1547 open, or `known-fixed (incomplete)` through YARN-6125/6967 alone; A-LIST: YARN-6285 open, could be related: ResourceRequests and long GC, no OOM).
- **U12:** stage 1 said `new`; YARN-65 (fixed 2.9.0, in 3.4.2) rated partial and exact for the T-done arm because stage 2 showed the stale PB `proto` keeps the AM spec. If U12 is judged on the pending arm only (the completed-app residue split off as OC-270) and YARN-65 is related → `known-open (partial: YARN-1546)`; `new` if YARN-1546 is related too (U3 rated it related; U12's trigger is the payload it names).
- **B13:** YARN-8609 (Duplicate of YARN-3998; cap in 3.4.2, made general by YARN-5576) is partial for the T7S holder; for the verified T1 it shares only the joined message. If related for T1 → `new (related only: YARN-8609, YARN-11457, YARN-2934, YARN-499)`. Stage 1's `jira/q13.json`–`q17.json` in the case folder do not match its query table (look overwritten by a sibling agent in stage 1); left alone, every query re-run.
- **B30:** stage 1 said `new` (HDFS-5788 related); kept partial to match S1 and B9 (if the owner re-rates HDFS-5788 for one of the three, all three move together); HDFS-13616 (the batched API) could be partial, label unchanged.

**Owner flags (2026-12-08: U31; from the case file):**
- **U31, label:** on the merits `regression` (stage 1 said the same): HADOOP-8986 (exact, Closed/Fixed 2.0.3-alpha/0.23.5, fix `12eb3b8abc0` in 3.4.2) made the written response collectable by nulling `rpcResponse` while the call stayed attached to the Responder key; HDFS-13665 (`e27708c2daf`, 3.3.0, in 3.4.2) added `RpcCall.rv`, set for every call and never cleared, so the attached call again holds the whole response. `paper/results.py` does not parse `regression`, so the index cell reads `known-fixed (incomplete) (exact: HADOOP-8986 …)`, the only parsed label whose facts hold (exact issue, fixed, fix in 3.4.2, does not stop the retention there); it is also the label on the reading that the fix never detached the call from the key, which the issue's title describes. Owner: keep `known-fixed (incomplete)`, or add `regression` to the paper's vocabulary.
- **U31, match levels:** HDFS-13665 (cause, does not report the retention) and HDFS-13399 (`bufferedRv`, kept only with the state context on, off by default) rated related, not partial; no open issue reports the retention coming back.

## Corroboration from real deployments (A7, W2; started 2026-12-09)

Task A7's last sub-item in [`paper/TODO-ATC27.md`](../../../../paper/TODO-ATC27.md): find production incidents or user
reports that corroborate the trigger of the cases re-run with Kerberos (C1, C5, B32; plus U11). Read only, like stage
3-a: nothing is posted, commented, asked or voted on anywhere, no account is created or logged into, and search queries
carry only technical terms (no project, case or person names). One fresh agent per case; results in
`<case>-incidents.md`, raw snapshots in `<case>/incidents/`. Any source the agent can reach counts (Apache JIRA,
mailing-list archives, Stack Overflow, vendor knowledge bases and release notes, CVE and advisory databases, GitHub
issues of downstream projects, blog posts and postmortems).

| Tier | Meaning | Counted for the case |
|---|---|---|
| **T1** | A real deployment (production, staging or a user's own cluster; not a unit test or a developer's synthetic reproduction) where **the same code path** ran out of memory or blew up the heap, for any cause (buggy or misconfigured client, scanner or probe, network fault, attack). "Same code path" is shown by a stack trace, the specific log message or config, or a developer's diagnosis. | yes |
| **T1?** | A real deployment with the same daemon and symptom, plausibly the same path, but the report does not show it. | no (listed) |
| **T2** | Class-level: the same mechanism (for example a declared length allocated before authentication, an unbounded protobuf field, a retained per-application message) in a **different code path or system**, in a real deployment or a CVE/advisory. Decided 2026-12-09 (owner left it to the AI): kept as separate class-level evidence for the paper, never counted as corroboration of a single case. | no (reported separately) |
| excluded | Our own experiments and reports; unit tests; reproductions with no deployment context. | — |

Each T1/T1? item records the source and date, deployment kind, Hadoop version, security mode (Kerberos / simple /
unknown), cause of the trigger (accidental / malicious / unknown) and the evidence that ties it to the code path.

Snapshot 2026-12-09; spot-checked by the coordinator session (C1 stack lines against the `release-0.19.1`/`0.15.1` sources and the saved snapshots; HDFS-4940 quote; B32 check order in 3.4.2 `Receiver.java`; no project or person names in any logged query).

| Case | Result | File |
|---|---|---|
| C1 | **corroborated**: T1 3 (2012 production NameNode on 0.19, `readAndProcess` frame allocation; HDFS-4940 Bigtop test cluster on a 2.1.0-beta RC, 1 GB in `Server$Connection.data`; 2007 HBase master on Hadoop `ipc.Server`, weakest), all before the per-frame cap (HADOOP-9676), each one huge declared length (not many stalled sub-cap frames), none under Kerberos; T1? 2; T2 6 (KAFKA-14088: a scanner's stalled connections killed a broker, the multiplicity trigger in production) | [C1-incidents.md](C1-incidents.md) |
| C5 | not corroborated at T1; T1? 5 (HDFS-47 on predecessor fixed-size buffers; HDFS-3600 direct memory; HDFS-5262 different holder; two Cloudera threads without an OOM stack); T2 5; none under Kerberos | [C5-incidents.md](C5-incidents.md) |
| B32 | not corroborated at T1; T1? 0; T2 5 (HIVE-6468: `curl` OOMs HiveServer2 in the SASL step-1 read). Foreign traffic does reach the transfer port in the wild (Ambari probes, IPC to the wrong port, libhdfspp desync, SASL mismatches; one Kerberos + SASL cluster), but it is refused at the version check (`Receiver.java:72`) or SASL magic before `vintPrefixed`: the trigger needs a hand-crafted header | [B32-incidents.md](B32-incidents.md) |
| U11 | not corroborated at T1; T1? 3 (all arm A-LIST: 2013 RM web UI OOM, YARN-9739, YARN-6285 long GC); T2 4. Large failure/unregister diagnostics (1–200 MB) reach the RM in production (YARN-6125, YARN-6967, YARN-8691/SPARK-25174, YARN-9498, YARN-9974, YARN-9847 under Kerberos) but surfaced as ZooKeeper state-store failures, not RM heap | [U11-incidents.md](U11-incidents.md) |
