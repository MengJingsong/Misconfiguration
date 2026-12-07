# yarn.resourcemanager.zk-max-znode-size.bytes — verification solution  <!-- file: cases/yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`ZKRMStateStore.java:853`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/recovery/ZKRMStateStore.java#L853) — `if (appStateData.length <= zknodeLimit)` in `storeApplicationStateInternal` |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-06 |
| Estimate | `positive` — the bytes the RM writes into ZooKeeper (in-memory data tree, persisted to ZK snapshots/txn logs) for one application's znode at submission are capped at the key's value: a larger serialized `ApplicationStateData` is never written and the app is rejected. Scope is narrow: per app znode at initial store only; the update path (`updateApplicationStateInternal`) and attempt znodes are not checked, and total ZK usage is not bounded by this key. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.** `yarn.resourcemanager.zk-max-znode-size.bytes`; configuration key. Declared as
[`YarnConfiguration.java:870-872`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java#L870-L872)
(`RM_ZK_ZNODE_SIZE_LIMIT_BYTES = RM_ZK_PREFIX + "max-znode-size.bytes"`, `RM_ZK_PREFIX = "yarn.resourcemanager.zk-"` at `YarnConfiguration.java:858`;
`DEFAULT_RM_ZK_ZNODE_SIZE_LIMIT_BYTES = 1024 * 1024`). `yarn-default.xml` entry:
`hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/resources/yarn-default.xml:737-742`, value `1048576`
("should be same or less than jute.maxbuffer configured in zookeeper"). Unit: bytes. The Java default and the
xml value agree (1 MiB), so no conflict. Set in `yarn-site.xml` on the ResourceManager host(s). Read once by
`ZKRMStateStore.initInternal` into the field `zknodeLimit` (`ZKRMStateStore.java:324-325`, field at `:223`), so a
change needs an RM restart (no refresh command). Read only by the RM, and only when the RM uses
`ZKRMStateStore` (`yarn.resourcemanager.recovery.enabled=true`, `yarn.resourcemanager.store.class=...ZKRMStateStore`).

**A2. What it caps.** The size, in bytes, of the protobuf-serialized `ApplicationStateData`
(`appStateDataPB.getProto().toByteArray()`, `ZKRMStateStore.java:852`) that the RM writes as the data of the app's
znode `<parent-path>/ZKRMStateRoot/RMAppRoot/<appId>` (default parent `/rmstore`, `YarnConfiguration.java:903`;
root names `ZKRMStateStore.java:193,311`, `RMStateStore.java:101`). The stored resource is ZooKeeper server memory
(ZK keeps the whole data tree in heap) and its on-disk snapshots/transaction logs; the quantity compared is the
serialized length `appStateData.length`. The content is dominated by the `ApplicationSubmissionContext`
(AM `ContainerLaunchContext`: environment, commands, local resources, tokens).

**A3. Mechanism.**
1. Client submits; `RMAppImpl` moves NEW → NEW_SAVING and the store's `StoreAppTransition` calls
   `storeApplicationStateInternal` (`RMStateStore.java:243`).
2. `ZKRMStateStore.storeApplicationStateInternal` serializes the state (`ZKRMStateStore.java:852`) and checks
   [`ZKRMStateStore.java:853`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/recovery/ZKRMStateStore.java#L853):
   `if (appStateData.length <= zknodeLimit)`.
   - true: `zkManager.safeCreate(nodeCreatePath, appStateData, ...)` writes the znode (`:854-855`).
   - false: throws `StoreLimitException` ("exceeds the maximum allowed size for application data. See
     yarn.resourcemanager.zk-max-znode-size.bytes.", `:860-862`); nothing is written.
3. `RMStateStore.java:246-252` catches it and sends `APP_SAVE_FAILED` (not the fencing / store-failure path).
   `RMAppImpl.java:241-242`: NEW_SAVING + APP_SAVE_FAILED → FAILED via `AppRejectedTransition`
   (`RMAppImpl.java:1465-1473`, appends the message to diagnostics). The RM keeps running.
- **Bypasses / overshoot.**
  - `updateApplicationStateInternal` (`ZKRMStateStore.java:867-908`) writes the re-serialized state with
    `safeSetData`/`safeCreate` (`:899-904`) and **no size check**; at app completion the state gains final state,
    diagnostics, times, so the final znode may exceed the limit by that delta (or by more if an app was stored just
    under it and diagnostics are large).
  - Attempt znodes (`handleApplicationAttemptStateOp`, `:913-958`), delegation tokens (`:1133,1149`), reservation,
    AMRM token and proxy CA nodes are written without this check.
  - The limit is per znode; the number of app znodes is governed elsewhere (completed-app retention), so total
    ZooKeeper memory/disk is not bounded by this key.
  - Setting the key above ZooKeeper's `jute.maxbuffer` (client and server default 0xfffff = 1048575 bytes in ZK 3.8)
    lets an oversize write through this check, to be refused by ZK itself; then the generic store-failure path
    (`RMStateStore.java:253`, `notifyStoreOperationFailedInternal`) runs instead of the clean rejection. The default
    1048576 is itself 1 byte above that ZK default.

**A4. Other consumers.** Other RM znodes (attempts, delegation tokens and master keys, reservations, epoch, version,
fencing node); other ZK clients (RM leader election via `ActiveStandbyElector`/Curator, HDFS ZKFC, federation state
store). ZK's own snapshot/txn-log files (txn logs are preallocated, so disk growth is stepwise). On the RM side, the
rejected app's submission context still sits in RM heap (`RMContext` apps map) until evicted by completed-app
retention: this key does not cap RM heap.

**A5. Evidence beyond the source.** Test `TestZKRMStateStore#testZKNodeLimit`
(`.../src/test/java/org/apache/hadoop/yarn/server/resourcemanager/recovery/TestZKRMStateStore.java:301-320`) sets the
limit to 1 byte and waits for `APP_SAVE_FAILED`. The key and check were introduced, to the best of my knowledge, by
YARN-5006 (https://issues.apache.org/jira/browse/YARN-5006, "ResourceManager quit due to ApplicationStateData exceed
the limit size of znode in zk"; not fetched in this session). ZooKeeper `jute.maxbuffer`: ZooKeeper Administrator's
Guide (https://zookeeper.apache.org/doc/r3.8.4/zookeeperAdmin.html; not fetched). ZK version pinned in
`hadoop-project/pom.xml:106` (3.8.4).

## B. Verification solution

**B1. Claim under test.** With `yarn.resourcemanager.zk-max-znode-size.bytes = L`, an application whose serialized
`ApplicationStateData` has size S is written to ZooKeeper as a znode of exactly S bytes when S ≤ L, and is rejected
(app FAILED, no znode, ZK data size unchanged) when S > L; the boundary moves with L. (Side claim, recorded but not
the verdict: the final update of an accepted app may write more than L.)

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.3+. Copy the tree to local disk
(`rsync -a ~/hadoop-3.4.2/ /mydata/<run>/src/`), never edit the shared copy. Build:
`cd /mydata/<run>/src && mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager -am install -DskipTests -Dmaven.javadoc.skip=true`.
Add a test method `testZnodeLimitBoundary` to the local copy of
`hadoop-yarn-server-resourcemanager/src/test/java/org/apache/hadoop/yarn/server/resourcemanager/recovery/TestZKRMStateStore.java`
(the enclosing class can use the tester's private `getAppNode` and the fields `curatorFramework`,
`curatorTestingServer`; ZK is an in-JVM Curator `TestingServer`, `TestZKRMStateStore.java:112-125`). Default surefire JVM options.

**B2b. Knobs.** `L ∈ {65536, 262144, 1048576}` via
`conf.setInt(YarnConfiguration.RM_ZK_ZNODE_SIZE_LIMIT_BYTES, L)` before `zkTester.getRMStateStore(conf)`
(a fresh store per L, since the value is read at init). 65536 and 262144 are well below `jute.maxbuffer`, so only
this check can refuse; 1048576 is the default.

**B2c. Workload.** For each L, build `ApplicationStateData.newInstance(submitTime, startTime, ctx, "user", null)`
(`ApplicationStateData.java:86-91`) whose `ctx` is an `ApplicationSubmissionContext` with an AM
`ContainerLaunchContext` whose environment holds `PAD = "a" × N`. Compute `S(N) = state.getProto().toByteArray().length`
and adjust N (start at `L - S(0)`, step ±1, recompute; protobuf varint lengths shift at 2^14 and 2^21) until three
states with S = L−1, L, L+1 are found; also one with S = L + 50 000. Each uses a different app id
(`application_1352994193343_000k`). For L = 1048576 only S = L−1 and L+1 are useful; at that size the TestingServer's
`jute.maxbuffer` (default ~1 MiB) may itself refuse L−1 (see predictions).

**B2d. Observables and instruments.** (i) S, printed from the test. (ii) Whether
`((ZKRMStateStore) store).storeApplicationStateInternal(appId, state)` (public, `ZKRMStateStore.java:845`) throws
`StoreLimitException`. (iii) The znode's `Stat.getDataLength()` from
`curatorFramework.checkExists().forPath(zkTester.store.getAppNode(appId.toString()))` (null if absent).
(iv) Bypass check: after storing S = L−1, call `updateApplicationStateInternal(appId, bigger)` (protected, same package)
with S' = L + 50 000 and read `dataLength` again. Not observable here: ZK server heap (in-JVM, mixed with the test).

**B2e. Procedure.**
1. Write the test as described; print `L, N, S, threw, dataLength` per case, one line each, prefix `ZNL`.
2. `cd /mydata/<run>/src/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager && mvn test -Dtest=TestZKRMStateStore#testZnodeLimitBoundary 2>&1 | tee /mydata/<run>/unit.log`
3. `grep ZNL target/surefire-reports/*TestZKRMStateStore-output.txt /mydata/<run>/unit.log`.
4. Control run: `mvn test -Dtest=TestZKRMStateStore#testZKNodeLimit`.

**B2f. Predictions.**
| L | S | throws | dataLength |
|---|---|---|---|
| 65536 / 262144 | L−1 | no | L−1 |
| 65536 / 262144 | L | no | L |
| 65536 / 262144 | L+1 | yes | null (no znode) |
| 65536 / 262144 | L+50 000 | yes | null |
| 65536 / 262144 | update to L+50 000 after S=L−1 | no (no check on update) | L+50 000 |
| 1048576 | L+1 | yes (this check) | null |
| 1048576 | L−1 | no `StoreLimitException`; may fail inside ZK with a connection-loss / packet-length error because of `jute.maxbuffer` | null or L−1 |

**B2g. Readings.**
| Observation | Meaning |
|---|---|
| Rows match: L and L−1 stored with dataLength = S, L+1 rejected with no znode, for both small L | Claim confirmed: the per-znode creation size follows L exactly |
| A case with S > L creates a znode, or S ≤ L throws `StoreLimitException` | Claim wrong (boundary not at L) |
| Boundary moves with L between 65536 and 262144 | The key, not a fixed ZK limit, governs |
| Update to L+50 000 succeeds with dataLength > L | Bypass on update path confirmed (expected; does not refute the creation claim, narrows its scope) |
| Update to L+50 000 throws | Update path is capped too (stronger than traced) |
| 1048576 / L−1 fails inside ZK | Default sits above ZK's `jute.maxbuffer`; the effective cap at default is ZK's, not this key's |

**B2h. Controls.** Existing `testZKNodeLimit` (L = 1) shows the rejection event path. S(0) state with tiny env stored
at every L shows the store works. Two small L values separated by 4× rule out a fixed limit. Small L well under
`jute.maxbuffer` rules out ZK refusing.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, ≥ 8 GB RAM, ≥ 10 GB free local disk at `/mydata/<run>`.
Build the distribution from the local copy: `mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`;
unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `/mydata/<run>/hadoop`. Daemons: one ZooKeeper server started from
the ZooKeeper jar bundled in the distribution (check `ls share/hadoop/common/lib/zookeeper*.jar`), HDFS NameNode +
DataNode, YARN ResourceManager + NodeManager (pseudo-distributed). `HADOOP_HEAPSIZE_MAX=1g`,
`HADOOP_LOG_DIR=/mydata/<run>/logs`.
- `core-site.xml`: `fs.defaultFS=hdfs://localhost:9000`, `hadoop.tmp.dir=/mydata/<run>/tmp`, `hadoop.zk.address=localhost:2181`.
- `hdfs-site.xml`: `dfs.replication=1`, `dfs.namenode.name.dir=/mydata/<run>/nn`, `dfs.datanode.data.dir=/mydata/<run>/dn`.
- `yarn-site.xml`: `yarn.resourcemanager.recovery.enabled=true`,
  `yarn.resourcemanager.store.class=org.apache.hadoop.yarn.server.resourcemanager.recovery.ZKRMStateStore`,
  `yarn.resourcemanager.zk-max-znode-size.bytes=L`, `yarn.nodemanager.aux-services=mapreduce_shuffle`,
  `yarn.nodemanager.resource.memory-mb=4096`, `yarn.nodemanager.local-dirs=/mydata/<run>/nm-local`,
  `yarn.nodemanager.log-dirs=/mydata/<run>/nm-logs`.
- `mapred-site.xml`: `mapreduce.framework.name=yarn`, `yarn.app.mapreduce.am.resource.memory-mb=1024`,
  `mapreduce.map.memory.mb=512`, `mapreduce.reduce.memory.mb=512`,
  `yarn.app.mapreduce.am.env=HADOOP_MAPRED_HOME=/mydata/<run>/hadoop`, same for `mapreduce.map.env` / `mapreduce.reduce.env`.

**B3b. Knobs.** `L ∈ {131072, 524288}` (both well below `jute.maxbuffer`), plus the default `1048576` as a reference.
Set in `yarn-site.xml`; restart the RM (`yarn --daemon stop resourcemanager; yarn --daemon start resourcemanager`).

**B3c. Workload.** MapReduce pi via the normal client, with the AM environment padded through a per-job config file
(avoids command-line length limits): `pad-P.xml` sets `yarn.app.mapreduce.am.env` to
`HADOOP_MAPRED_HOME=/mydata/<run>/hadoop,PAD1=<64000×a>,PAD2=<64000×a>,...` with k = P/64000 variables (each value
below the 128 KiB per-string exec limit so an accepted AM can still launch). These go into the AM
`ContainerLaunchContext` environment (`YARNRunner.java:549-562`) and hence into the stored app state.
P ∈ {0, 64000, 256000, 448000, 768000}. Expected S ≈ S0 + P + ~10·k, with S0 measured from P = 0.
Arithmetic: for L = 131072, P = 64000 gives S ≈ S0 + 64 KB < L if S0 < 60 KB (check S0 first); P = 256000 > L.
For L = 524288, P = 448000 < L, P = 768000 > L. Generate with
`python3 -c "import sys;k=int(sys.argv[1]);v=','.join(['HADOOP_MAPRED_HOME=/mydata/<run>/hadoop']+['PAD%d=%s'%(i,'a'*64000) for i in range(k)]);print('<configuration><property><name>yarn.app.mapreduce.am.env</name><value>%s</value></property></configuration>'%v)" K > pad-K.xml`.
Run: `bin/hadoop jar share/hadoop/mapreduce/hadoop-mapreduce-examples-3.4.2.jar pi -conf pad-K.xml 1 10`. Each job < 1 min.

**B3d. Observables and instruments.**
- znode size: `java -cp "$(bin/hadoop classpath)" org.apache.zookeeper.ZooKeeperMain -server localhost:2181 stat /rmstore/ZKRMStateRoot/RMAppRoot/<appId>` → `dataLength` (absent → "Node does not exist").
- ZK in-memory data size: `echo mntr | nc localhost 2181 | grep zk_approximate_data_size` before and after each submission.
- App outcome: `bin/yarn application -status <appId>` (State, Diagnostics); RM log grep `exceeds the maximum allowed size`.
- Optional: RM restart after the runs; rejected apps should not be recovered.
- Not directly observable: S of a rejected app (never written); infer S = S0 + P + overhead from accepted runs, and
  bracket it.

**B3e. Procedure.**
1. Start ZK: `java -cp "$(bin/hadoop classpath)" -Dzookeeper.admin.enableServer=false -Dzookeeper.4lw.commands.whitelist=mntr,stat,ruok org.apache.zookeeper.server.ZooKeeperServerMain 2181 /mydata/<run>/zk > /mydata/<run>/logs/zk.out 2>&1 &` (record pid).
2. `bin/hdfs namenode -format`; `sbin/start-dfs.sh`; `bin/hdfs dfs -mkdir -p /user/$USER`.
3. Set L = 131072; `sbin/start-yarn.sh`. Confirm RM log shows ZKRMStateStore started.
4. For P = 0, 64000, 256000: read `mntr`; submit pi with `pad-k.xml`; note appId (from client output); `stat` the znode; read `mntr`; `yarn application -status`.
5. Set L = 524288, restart RM; repeat for P = 0, 448000, 768000.
6. Optional: set L = 1048576 (default), restart RM; P = 768000 (should be accepted if S < jute.maxbuffer).
7. Stop everything (B4).

**B3f. Predictions.**
| L | P | App outcome | znode dataLength | Δ zk_approximate_data_size |
|---|---|---|---|---|
| 131072 | 0 | runs (SUCCEEDED) | S0 (few KB) | ≈ S0 + attempt node |
| 131072 | 64000 | runs | S0 + ~64 000 ≤ L | ≈ +64 000 |
| 131072 | 256000 | FAILED at once, diagnostics cite the key | none | ≈ 0 |
| 524288 | 448000 | runs (env ~448 KB) | S0 + ~448 000 ≤ L | ≈ +448 000 |
| 524288 | 768000 | FAILED, diagnostics cite the key | none | ≈ 0 |
| 1048576 | 768000 | runs | S0 + ~768 000 | ≈ +768 000 |
In every accepted case dataLength ≤ L at creation; after the app finishes, dataLength may grow by the final-state
fields (a few hundred bytes to a few KB).

**B3g. Readings.**
| Observation | Meaning |
|---|---|
| Accepted apps have dataLength ≤ L, apps with S > L FAILED with the key in diagnostics and no znode, ZK data size unchanged | Claim confirmed |
| P = 256000 rejected at L = 131072 but accepted at L = 524288 (repeat P = 256000 at 524288 to show it) | Limit follows the knob |
| An app whose implied S exceeds L gets a znode, or an app with S ≤ L is rejected | Claim wrong |
| Rejection without the key in diagnostics (store failure / RM to standby) | A different limit (ZK `jute.maxbuffer`) bit; not this key's effect |
| Final dataLength after completion > L | Update-path bypass observed; narrows the claim (cap only at creation) |
| P = 0 and P = 448000 under L = 524288 differ in dataLength by ≈ 448 000 | Positive control: the workload moves the stored bytes, so a flat result at rejection is due to the check |

**B3h. Controls.** P = 0 baseline at each L (S0). The same P (256000) at two L values. `mntr` before/after to show the
rejection leaves no ZK data. Only one client submitting at a time; RM restart only between L values. L kept below
`jute.maxbuffer` so ZK cannot be the refuser.

**B4. Risks and cleanup.** All data and logs under `/mydata/<run>` (local disk; ZK data, NN/DN dirs, NM dirs, logs);
no shared storage. Ports 2181 (ZK), 9000/9870 (NN), 8088/8030-8033 (RM), NM ports: check free first
(`ss -ltn`). Memory: NM 4 GB, daemons 1 GB each. Stop: `sbin/stop-yarn.sh`, `sbin/stop-dfs.sh`, `kill <zk pid>`;
`jps` must show no NameNode, DataNode, ResourceManager, NodeManager, QuorumPeerMain/ZooKeeperServerMain, MRAppMaster
or YarnChild. Unit tier: Curator TestingServer is in-JVM, removed at JVM exit; delete the copied tree when done.

## C. Sources read

hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/recovery/ZKRMStateStore.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/recovery/RMStateStore.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/recovery/StoreLimitException.java (grep)
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/recovery/records/ApplicationStateData.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/rmapp/RMAppImpl.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/rmapp/RMAppEventType.java (grep)
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/test/java/org/apache/hadoop/yarn/server/resourcemanager/recovery/TestZKRMStateStore.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java
hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/resources/yarn-default.xml
hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/CommonConfigurationKeys.java (grep)
hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-jobclient/src/main/java/org/apache/hadoop/mapred/YARNRunner.java
hadoop-project/pom.xml (grep)
https://issues.apache.org/jira/browse/YARN-5006 (cited, not fetched)
https://zookeeper.apache.org/doc/r3.8.4/zookeeperAdmin.html (cited, not fetched)

## D. Stage-4 feedback

none yet
