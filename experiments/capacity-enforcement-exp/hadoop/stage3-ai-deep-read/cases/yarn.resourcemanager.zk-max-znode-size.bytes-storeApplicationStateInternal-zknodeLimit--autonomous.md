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

> **A1 (stage 4, 2026-12-06, before any reading) — B2a on the stage-4 node (`pc82`).** Source copy with
> `copy-source.sh /mydata/jingsong-s4/yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit-run1/src` (not `rsync` of `~/hadoop-3.4.2`). **No `-am install`**: it would overwrite the shared `~/.m2`, which
> already holds every 3.4.2 module; the tests run with `mvn -B test` (online) inside the resourcemanager module of the copy. The
> test methods (A2) are inserted before the last `}` of the copy's `TestZKRMStateStore.java` by `harness/unit-run.sh` from
> `harness/ZnodeLimitMethods.java.txt`. Surefire options are passed as
> `-Dmaven-surefire-plugin.argLine="-Xmx2g -Dzookeeper.4lw.commands.whitelist=*"` (the plain `-DargLine` is ignored) and checked
> from inside the test (`ZNL-JVM` line: max heap, the 4lw property, a working `mntr`).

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

> **A2 (stage 4, 2026-12-06, before any reading) — B2b–B2e made decidable.**
> - **Two methods, one surefire JVM each** (`mvn -B test -Dtest=TestZKRMStateStore#<method>`), then the control
>   `testZKNodeLimit` in a third JVM. `testZnodeLimitBoundary`: L = 65536, then L = 262144, each with a fresh store
>   (`zkTester.getRMStateStore(conf)`; the L = 65536 store is closed first) on the same in-JVM `TestingServer`.
>   `testZnodeLimitDefault`: L = 1048576 (the default), with `hadoop.zk.num-retries=3` and `hadoop.zk.retry-interval-ms=200` so
>   that a ZooKeeper-side refusal ends in seconds instead of 1000 × 1 s retries.
> - **State.** `ApplicationStateData.newInstance(1352994193343, 1352994194577, ctx, "user")` with fixed times (so S depends
>   only on N); `ctx` = `ApplicationSubmissionContextPBImpl` with the app id and an AM `ContainerLaunchContextPBImpl` whose
>   environment is empty for S0 and `{PAD = "a" × N}` otherwise. S = `getProto().toByteArray().length`, the operand line 852
>   computes. N is found by N ← N + (target − S(N)) from N = target − S(0) − 16 (≤ 30 steps; an unreached target fails the test).
> - **Arms (app ids `application_1352994193343_0NNN`, one per arm).** L = 65536 and 262144: S0, L−1, L, L+1, L+50 000; at
>   L = 262144 also S = 115 536 (the L = 65536 arm's L+50 000; same S at two L); then the update arm: the L−1 app re-written
>   through `updateApplicationStateInternal` with S′ = L+50 000. L = 1048576: S0, L−16 384 (a large write below both
>   `jute.maxbuffer` and L), L+1, and L−1 **last** (the store's methods are `synchronized`, so a ZooKeeper-side hang must not
>   block the other arms). Each store call runs in a single-thread executor with a timeout (60 s; 120 s for L−16 384 and L+1;
>   180 s for default L−1; a timeout prints `TIMEOUT`).
> - **Observables per arm**, printed as
>   `ZNL,<L>,<label>,<seq>,<N>,<S>,<threw>,<dataLength|null>,<dApprox>,<dZnodes>,<pathLen>`: (i) S; (ii) the exception class
>   thrown by the store call, or `-`; (iii) `Stat.getDataLength()` of the app znode from the test's own Curator client
>   (`null` = absent); (iv) **ZooKeeper-side bytes**: the change of `zk_approximate_data_size` (`mntr` over a socket to the
>   TestingServer; ZooKeeper 3.8.4 computes it as Σ over all znodes of path length + data length, `DataTree.approximateDataSize`)
>   and of `zk_znode_count` across the call; (v) the znode path length (79 for these ids). ZooKeeper server heap is not
>   separable in this JVM (named gap; the cluster tier measures it). `Len error` lines in the surefire output are counted.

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

> **A3 (stage 4, 2026-12-06, before any reading) — B2f made exact.** Source counted: `safeCreate` is one ZooKeeper `multi`
> (create fencing node, create app node, delete fencing node; `ZKCuratorManager.java:410-420, 457-490`), so the fencing node
> nets to zero in the data tree, and the request packet is S plus about 350 B of paths, ACLs and headers. The ZooKeeper 3.8.4
> server refuses any packet longer than `jute.maxbuffer` = 1 048 575 B (`NIOServerCnxn.readLength`, "Len error",
> `BinaryInputArchive.maxBuffer`; checked with `javap` on the distribution's `zookeeper-3.8.4.jar`).
>
> | L | arm | throws | dataLength | ΔapproxDataSize | Δznodes |
> |---|---|---|---|---|---|
> | 65536, 262144 | S0, L−1, L (and 115 536 at 262144) | `-` | S | S + 79 | +1 |
> | 65536, 262144 | L+1, L+50 000 | `StoreLimitException` | null | 0 | 0 |
> | 65536, 262144 | update L−1 → L+50 000 | `-` (no check on update) | L+50 000 | +50 001 | 0 |
> | 1048576 | S0, L−16 384 | `-` | S | S + 79 | +1 |
> | 1048576 | L+1 | `StoreLimitException` | null | 0 | 0 |
> | 1048576 | L−1 | not `StoreLimitException`: a ZooKeeper-side failure (connection loss after `Len error`) or `TIMEOUT` | null | 0 | 0 |
>
> The control `testZKNodeLimit` passes (`Tests run: 1, Failures: 0, Errors: 0`).

**B2g. Readings.**
| Observation | Meaning |
|---|---|
| Rows match: L and L−1 stored with dataLength = S, L+1 rejected with no znode, for both small L | Claim confirmed: the per-znode creation size follows L exactly |
| A case with S > L creates a znode, or S ≤ L throws `StoreLimitException` | Claim wrong (boundary not at L) |
| Boundary moves with L between 65536 and 262144 | The key, not a fixed ZK limit, governs |
| Update to L+50 000 succeeds with dataLength > L | Bypass on update path confirmed (expected; does not refute the creation claim, narrows its scope) |
| Update to L+50 000 throws | Update path is capped too (stronger than traced) |
| 1048576 / L−1 fails inside ZK | Default sits above ZK's `jute.maxbuffer`; the effective cap at default is ZK's, not this key's |

> **A4 (stage 4, 2026-12-06, before any reading) — B2g complete, in this order; the first row that applies is the verdict.**
> The default-L L−1 arm is a side observation, not part of a verdict row (B2b: only the key's check is under test).
>
> | Row | Readings | Verdict |
> |---|---|---|
> | U0 | a method errored before its `ZNL-END` line, a `ZNL` line is missing, an arm's S ≠ its target, the `ZNL-JVM` check fails (no 4lw property or `mntr`), an S0 arm not stored, or the control `testZKNodeLimit` fails | Invalid — fix and re-run the tier |
> | U1 | any arm with S > L has a znode (dataLength not null) or did not throw `StoreLimitException`; or any arm with S ≤ L threw `StoreLimitException` (the default L−1 arm included) | **Refuted** — the creation boundary is not at L — does not cap (as traced) |
> | U2 | throws / dataLength as A3, but a refused arm moved ZooKeeper (ΔapproxDataSize ≠ 0 or Δznodes ≠ 0) or a stored create has ΔapproxDataSize ≠ S + 79 | Not confirmed — the check's outcome and ZooKeeper's bytes disagree |
> | U3 | every A3 row of L = 65536 and 262144 holds, default L+1 and L−16 384 hold, and the update arm reads dataLength = L+50 000 > L at both small L | **Confirmed — caps only on some paths (bypass)** |
> | U4 | as U3, but the update arm threw or dataLength ≤ L | Confirmed — caps (B1's update-bypass side claim refuted; to section D) |
>
> Side rows (to section D, not the verdict): default L−1 refused inside ZooKeeper (`Len error` ≥ 1, no znode) → at the default
> the effective per-znode cap is ZooKeeper's `jute.maxbuffer`, not this key; default L−1 stored → ZooKeeper took a request
> above 1 048 575 B (A3's source count wrong).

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

> **A5 (stage 4, 2026-12-06, before any reading) — B3a on the stage-4 node.** No `mvn package`: the distribution is a copy of
> the node's built `hadoop-base` (`cp -a …/hadoop-dist/target/hadoop-3.4.2 /mydata/jingsong-s4/yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit-run1/hadoop`); `HADOOP_CONF_DIR=/mydata/jingsong-s4/yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit-run1/conf` (a copy of
> `etc/hadoop` with the B3a site files; NM memory 8192 MB instead of 4096, `yarn.nodemanager.vmem-check-enabled=false`); every
> data/log/PID dir under the run folder. **Daemons start with `--daemon`** (`hdfs --daemon start namenode|datanode`,
> `yarn --daemon start nodemanager|resourcemanager`; `start-dfs.sh`/`start-yarn.sh` need SSH to localhost, which fails on the
> nodes). ZooKeeper: `java -Dzookeeper.admin.enableServer=false -Dzookeeper.4lw.commands.whitelist=mntr,srvr,ruok,stat
> -Dzookeeper.preAllocSize=1 -Xmx512m -XX:+UseSerialGC -cp "$(hadoop classpath)" org.apache.zookeeper.server.ZooKeeperServerMain
> 2181 /mydata/jingsong-s4/yarn.resourcemanager.zk-max-znode-size.bytes-storeApplicationStateInternal-zknodeLimit-run1/data/zk` (bundled `zookeeper-3.8.4.jar`; `preAllocSize=1` KiB so the transaction log's file size tracks the bytes
> written instead of 64 MiB steps). The RM log level of `org.apache.hadoop.yarn.server.resourcemanager.recovery.ZKRMStateStore`
> is DEBUG (`log4j.properties` of the run's conf), so the RM logs `Application state data size for <app> is <S>` for every
> refused app (`ZKRMStateStore.java:857-858`): S of a refused app is observed, not inferred. **Explicit waits:** ZooKeeper `ruok`
> = `imok`; `hdfs dfsadmin -safemode wait`; after each RM start a new `Transitioned to active state` line, one RUNNING node in
> `yarn node -list`, and the RM's `/conf` serving the arm's L (else the run stops). Scripts: `harness/cluster-run.sh`, driven by
> `harness/driver.sh` after the unit tier.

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

> **A6 (stage 4, 2026-12-06, before any reading) — B3b–B3e made decidable.**
> - **Arms, in this order** (P = total PAD bytes in `yarn.app.mapreduce.am.env`, k PAD variables of 64 000 B unless stated;
>   each job `hadoop jar …examples-3.4.2.jar pi -conf pads/<arm>.xml 1 10`, one at a time):
>   L = 131072: **K1** P = 0; **K2** P = 64 000; **K3** P = 256 000; **K4** calibration C: PAD0 = 64 000, PAD1 = x_C with
>   x_C = L − 2048 − S(K2) − 14 (aims at S ≈ L − 2048); **K5** E: x_E = x_C + (L − S(K4)), aims at S = L exactly (one retry
>   **K5r** with x_E + (L − S(K5)) if S(K5) ≠ L); **K6** F: x_F = x_E + (L + 1 − S(K5)), aims at S = L + 1.
>   RM restart with L = 524288: **K7** P = 0; **K8** P = 256 000 (K3's P); **K9** P = 448 000; **K10** P = 768 000.
>   RM restart with L = 1048576: **K11** P = 768 000. **K12** (information only): RM restart, list the apps it recovers.
> - **Per arm:** wait until the ZooKeeper zxid is unchanged over 5 s; reading R0; submit; as soon as the client log names the app
>   id, `stat` the znode `/rmstore/ZKRMStateRoot/RMAppRoot/<app>` with `ZooKeeperMain` (the **creation size** is the dataLength
>   of a stat with dataVersion 0); wait for the client to exit; `yarn application -status`; for an accepted app wait (≤ 60 s) for
>   dataVersion ≥ 1 and record the **final size** S_f; wait for zxid to settle; reading R1. Reading = `zk_approximate_data_size`
>   and `zk_znode_count` (`mntr`), Zxid (`srvr`), total size of `data/zk/version-2/log.*`, and `jmap -histo:live` of the ZooKeeper
>   JVM (`[B` bytes and `Total`). S of an accepted app = its creation size; of a refused app = the RM's DEBUG size line. Each
>   `ZooKeeperMain` stat opens and closes a session (2 small transactions), so zxid and the log grow a little in every arm; zxid
>   is recorded, not used as a criterion.
> - **Outputs:** `logs/cluster/arms.csv` (`label,L,P,k,app,client_rc,State,Final-State,S_create,dv_create,S_final,dv_final,
>   S_debug,diag_has_key`), `readings.csv` (`label,time,approx,znodes,zxid,logbytes,[B,Total`), per-arm client logs, status, RM
>   excerpts and histogram tops; ZooKeeper `Len error` and RM `StoreLimitException` counts at the end.

> **A9 (stage 4, 2026-12-06 23:03 MST, runbook defect 1 of run 1; claim, bands and rows unchanged) — B3d/A6 instrument for the
> creation size.** In the first cluster attempt (22:59–23:0x MST) the first `stat` of K2's znode, 6 s after submission, already
> read dataVersion 1: the RM had rewritten the znode when the AM launched (`RMAppImpl.java:1055-1068`, launch-time update), so the
> creation size was not observable by `stat`, K4–K6 could not be calibrated, and row C0 (no dataVersion-0 stat) made the
> attempt Invalid. Fix: S of an accepted app is the data length of the **create** sub-operation for its znode in ZooKeeper's
> transaction log, read after each arm with `harness/TxnSizes.java` (ZooKeeper's `FileTxnLog` iterator over
> `data/zk/version-2`; multi transactions expanded); every `setData` on the znode is listed with its length too. Where A6–A8 say
> "creation dataLength (dataVersion 0)" or "a dataVersion-0 stat", read "the create transaction's data length"; the stats stay
> as recorded. The cluster tier restarts from its beginning with fresh ZooKeeper, HDFS and YARN data; the first attempt's
> readings are not used.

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

> **A7 (stage 4, 2026-12-06, before any reading) — B3f as bands.** Source counted for the bands: the RM writes the app znode
> twice (create at submission, `setData` with the final state, `ZKRMStateStore.java:854-855, 899-904`), each a `multi` whose
> transaction carries the full data, so the transaction log grows by at least S + S_f per accepted app; the data tree holds S_f
> (one `byte[]`); ZooKeeper also keeps the last 500 committed proposals in heap (`ZKDatabase.addCommittedProposal`:
> the serialized transaction plus the `Request`), so heap may hold several copies of S and S_f while the run lasts. The app znode
> path is 63 characters; the attempt znode(s) add a few KB.
>
> | Arm | L | P | Outcome | S (observed) |
> |---|---|---|---|---|
> | K1 / K7 | 131072 / 524288 | 0 | accepted, SUCCEEDED | S0 (expected 1–30 KB) |
> | K2 | 131072 | 64 000 | accepted | S − S0 − P ∈ [0, 96] |
> | K3 | 131072 | 256 000 | refused | S − S0 − P ∈ [0, 192], S > L |
> | K4 | 131072 | 64 000 + x_C | accepted | S ∈ [L − 4096, L − 1] |
> | K5 (or K5r) | 131072 | 64 000 + x_E | accepted | S = L aimed; **S ∈ [L − 512, L] required** |
> | K6 | 131072 | 64 000 + x_F | refused | S = L + 1 aimed; **S ∈ [L + 1, L + 512] required** |
> | K8 | 524288 | 256 000 | accepted | S − S0′ − P ∈ [0, 192] |
> | K9 | 524288 | 448 000 | accepted | S − S0′ − P ∈ [0, 288] |
> | K10 | 524288 | 768 000 | refused | S − S0′ − P ∈ [0, 448], S > L |
> | K11 | 1048576 | 768 000 | accepted | as K10's S ± 64 |
>
> **Every accepted arm:** client exit 0, State FINISHED, Final-State SUCCEEDED; creation dataLength = S ≤ L (dataVersion 0);
> S_f ≥ S (dataVersion ≥ 1); ΔapproxDataSize (R1 − R0) ∈ [S_f + 63, S_f + 63 + 16 384]; Δznodes ∈ [1, 4];
> Δlog ∈ [S + S_f, S + S_f + 65 536]; Δ`[B` ≥ 0.9 × S_f.
> **Every refused arm:** client exit ≠ 0; State FAILED; diagnostics contain "exceeds the maximum allowed size for application data.
> See yarn.resourcemanager.zk-max-znode-size.bytes."; S (DEBUG) > L; no znode at either stat; ΔapproxDataSize = 0; Δznodes = 0;
> Δlog ≤ 8192 B (instrument sessions only); |Δ`[B`| ≤ 65 536 B.
> **Bypass (side claim):** S_f of K5 > L (the final update adds finish time and final state to an app stored at exactly L).
> Reported, not verdict criteria: the S − S0 − P bands (workload check) and the ratio Δ`[B` / (S + S_f) (copies held).

**B3g. Readings.**
| Observation | Meaning |
|---|---|
| Accepted apps have dataLength ≤ L, apps with S > L FAILED with the key in diagnostics and no znode, ZK data size unchanged | Claim confirmed |
| P = 256000 rejected at L = 131072 but accepted at L = 524288 (repeat P = 256000 at 524288 to show it) | Limit follows the knob |
| An app whose implied S exceeds L gets a znode, or an app with S ≤ L is rejected | Claim wrong |
| Rejection without the key in diagnostics (store failure / RM to standby) | A different limit (ZK `jute.maxbuffer`) bit; not this key's effect |
| Final dataLength after completion > L | Update-path bypass observed; narrows the claim (cap only at creation) |
| P = 0 and P = 448000 under L = 524288 differ in dataLength by ≈ 448 000 | Positive control: the workload moves the stored bytes, so a flat result at rejection is due to the check |

> **A8 (stage 4, 2026-12-06, before any reading) — B3g complete, in this order; the first row that applies is the verdict.**
>
> | Row | Readings | Verdict |
> |---|---|---|
> | C0 | ZooKeeper or a daemon not up, the RM's `/conf` not serving the arm's L, K1 or K7 not SUCCEEDED, an accepted arm without a dataVersion-0 stat, a refused arm without the DEBUG size line, or a reading missing | Invalid — fix and re-run the tier |
> | C1 | an arm with S > L gets a znode or runs; or an arm with S ≤ L is FAILED with the key's message | **Refuted** — does not cap (as traced) |
> | C2 | an arm refused without the key's message in its diagnostics, an RM transition to standby / store failure, or a ZooKeeper `Len error` | Not confirmed — a different limit acted |
> | C3 | K5/K6 outside their required windows after the retry, or K3 and K8 (same P) not refused at 131072 and accepted at 524288 | Not confirmed — the limit was not shown to follow the knob at the boundary |
> | C4 | outcomes as A7 but a refused arm moved ZooKeeper (ΔapproxDataSize ≠ 0, Δznodes ≠ 0, Δlog > 8192 B or \|Δ`[B`\| > 65 536 B) or an accepted arm misses its ΔapproxDataSize, Δlog or Δ`[B` band | Not confirmed — the check's outcome and ZooKeeper's memory/disk disagree |
> | C5 | every A7 outcome and band (verdict criteria) holds and S_f(K5) > L | **Confirmed — caps only on some paths (bypass)** |
> | C6 | every A7 outcome and band holds and S_f(K5) ≤ L | Confirmed — caps (bypass not shown at this tier; to section D) |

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

**2026-12-06 — stage 4, run 1 on `pc82` (Jingsong), results `~/writeup-hadoop/out/o65/results.md`.** Unit **Confirmed — caps only
on some paths (bypass)** (U3); cluster **Not confirmed** (C4, frozen disk/heap bands missed); outcome class **weak true positive**
(owner call: **true positive** if the cluster bands are read with the three writes the source makes, results §8). Not committed by the
worker (case file and results outside the repository; repository HEAD at the run `04454d742`).

- **Amendments before run 1:** A1–A8 (node paths, no `-am install`, `--daemon` starts, one JVM per method, exact unit predictions with
  ZooKeeper's `zk_approximate_data_size`, RM DEBUG size line, ZooKeeper transaction-log bytes and heap, calibrated cluster arms at
  S = L and L + 1, bands and complete conclusions tables). **Runbook defect 1 (A9):** the creation size could not be read by `stat`
  because the RM rewrites the znode at AM launch within 0.26–1.76 s; fixed by reading the create transaction from ZooKeeper's log
  (`TxnSizes.java`); the cluster tier restarted; bands unchanged.
- **Readings:** unit: S = L−1 and L stored with dataLength = S and ZooKeeper data size + S + 79, S = L+1 and L+50 000 refused with
  `StoreLimitException`, no znode, ZooKeeper unchanged, at L = 65536 and 262144; 115 536 B refused at 65536, stored at 262144; the update
  path stored 115 536 / 312 144 B past L. Cluster: K5 S = 131 072 = L stored, K6 S = 131 073 refused with the key's message; 257 835 B
  refused at L = 131072 and stored at 524288; 769 949 B refused at 524288 and stored at 1048576; every refusal left ZooKeeper's data size,
  znode count and log bytes unchanged.
- **B1 side claim / A3 (B3f, A7):** the update-path bypass is real but comes from a different write than B1 says. The final update is
  pruned to 231 B (`RMStateStore.java:281-282, 304-335`), so the final znode never exceeds L; the unchecked write is the **launch-time
  rewrite of the full state** (`RMAppImpl.java:1055-1068`), S + 224 B, which put 131 296 B > L for the app stored at exactly L. A7's
  bands counted two writes per app (create, final ≥ S) where the source makes three; that is why the cluster tier missed its Δlog band
  (by one launch-time write) and `S_f ≥ S` in every accepted arm.
- **A3 (default L):** at the default 1 048 576 the key is not the binding limit: S = 1 048 575 passes the check and ZooKeeper refuses the
  request (S + 323 B > `jute.maxbuffer` 1 048 575, `Len error`), so the store fails with a connection loss instead of
  `StoreLimitException` (the generic store-failure path). The estimate's remark ("1 byte above") understates the gap: the request
  overhead makes about 320 B of S under the default unusable.
- **Heap:** a standalone ZooKeeper kept about 6 × S of extra live `byte[]` per accepted app while its znode ended at 231 B (committed
  proposals, inferred); the key caps one znode's data, not ZooKeeper's memory for the app.
- **B2a/B3a/B3e:** do not `-am install` into the shared `~/.m2`; use `--daemon` starts (no SSH to localhost on the nodes); read creation
  sizes from ZooKeeper's transaction log, not by polling `stat`; set ZooKeeper retries low in a unit test that expects a ZooKeeper-side
  refusal.
