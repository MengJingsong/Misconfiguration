# yarn.app.attempt.diagnostics.limit.kc — verification solution  <!-- file: cases/yarn.app.attempt.diagnostics.limit.kc-checkAndCut-limit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`BoundedAppender.java:107`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/util/BoundedAppender.java#L107) — `if (messages.length() > limit)` in `BoundedAppender.checkAndCut()` (row unit; this is also the main enforcement point) |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous stage-3 agent, 2026-12-03 |
| Estimate | `positive` — the check keeps the per-attempt diagnostics text in the ResourceManager at no more than `limit.kc × 1024` characters (plus an about 75-character header), so the attempt record that the RM writes to its state store (local or HDFS file, ZooKeeper znode, LevelDB) is bounded by the key. Caveat, tested below: the RM heap held by the live `StringBuilder` is not bounded, because `delete` never shrinks its backing array, so one large append keeps an array of the full message size for the attempt's lifetime. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `yarn.app.attempt.diagnostics.limit.kc`. Kind: configuration key. Declared at
  [`YarnConfiguration.java:4860-4861`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java#L4860-L4861)
  (`APP_ATTEMPT_DIAGNOSTICS_LIMIT_KC = YARN_PREFIX + "app.attempt.diagnostics.limit.kc"`). Its Java default is
  `DEFAULT_APP_ATTEMPT_DIAGNOSTICS_LIMIT_KC = 64` (`YarnConfiguration.java:4863`).
- `yarn-default.xml:4317-4330`: value `64`, description "limit of the diagnostics message of an application attempt, in
  kilo characters (character count * 1024) ... to prevent YARN from overwhelming ZooKeeper". The Java constant and the
  xml agree (64), so either source gives 64 at runtime.
- Unit: thousands of characters (KC). The effective limit is `kc × 1024` **characters (Java `char`s)**, not bytes
  (`RMAppAttemptImpl.java:550`). Default limit: 65,536 characters.
- Read by: the ResourceManager, in the `RMAppAttemptImpl` constructor (`RMAppAttemptImpl.java:545`, `getDiagnosticsLimitKCOrThrow`
  `:554-582`, using `conf.getInt`). A value ≤ 0 or one that is not a number throws `YarnRuntimeException` (`:560-580`).
  There is no upper bound check, and `kc * 1024` is an `int` product, so values above 2,097,151 overflow.
- Set it in `yarn-site.xml` on the RM. It is read once per attempt, from the RM's `conf` when the attempt is created. There is
  no refresh command, so a change needs an RM restart; attempts that already exist keep their limit.
- The operand at the check is the field `BoundedAppender.limit` (`BoundedAppender.java:75`, set in the constructor at `:79-83`).
- Other sources of the same `limit` (not tunable): the hard-coded `new BoundedAppender(64 * 1024)` in the distributed-shell AM
  (`ApplicationMaster.java:376`), the YARN service AM (`ServiceScheduler.java:159`) and `ComponentInstance.java:116`. Those
  run in AM containers, not the RM. The key is the only user-tunable source, so it is named as the constraint.

**A2. What it caps.** The number of characters in `BoundedAppender.messages` (`BoundedAppender.java:76`), the per-attempt
diagnostics text. Two copies matter:
1. The RM's live `RMAppAttemptImpl.diagnostics` (`RMAppAttemptImpl.java:187, 550`). This is RM heap, retained for as
   long as the app is kept in the RM (up to `yarn.resourcemanager.max-completed-applications`, default 1000,
   `YarnConfiguration.java:1132-1134`).
2. The per-transition `diags` appender built in `rememberTargetTransitionsAndStoreState` (`RMAppAttemptImpl.java:1370`,
   using the same limit). Its `toString()` becomes the `diagnostics` field of the `ApplicationAttemptStateData` that is
   written to the RM state store (`:1419-1429`). This is disk (FileSystemRMStateStore, LevelDB) or a ZooKeeper znode.

The compared quantity is `messages.length()` (characters after the append). The limit side is `limit` (characters).

**A3. Mechanism.**
1. Every diagnostics write goes through `BoundedAppender.append` (`BoundedAppender.java:92-97`). It first appends the whole
   `csq` to the `StringBuilder` and counts it (`appendAndCount`, `:99-104`), then calls `checkAndCut` (`:106-111`).
2. The check, [`BoundedAppender.java:107`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/util/BoundedAppender.java#L107):
   `if (messages.length() > limit)`. If true, `messages.delete(0, length - limit)` drops the oldest characters, so exactly `limit`
   remain (the tail). If false, nothing is cut. Appends are never rejected.
3. `toString()` (`:134-141`): if anything was cut (`length < totalCharacterCount`), the result is the header
   `TRUNCATED_MESSAGES_TEMPLATE` (`:71-73`) followed by the kept tail. The header is
   `63 + digits(kept) + digits(total)` characters on Linux (`%n` = 1 character), so it is not counted in the limit (as the
   javadoc at `:34` says).
4. Callers in the RM: AM unregister (`DefaultAMSProcessor.java:460-462` → `RMAppAttemptImpl.java:1389-1392` for the stored
   copy, `:1925` for the live copy), launch failure (`:1642`), attempt failure or kill (`:1558`), AM container crash
   (`:1735`), AM expiry (`:1797`), unexpected register (`:1819`), and recovery (`:975-976`, which re-appends the stored text).
5. State-store write: `ApplicationAttemptStateData.newInstance(..., diags.toString(), ...)` and then
   `rmStore.updateApplicationAttemptState` (`:1419-1429`). For FileSystemRMStateStore the protobuf bytes are written to
   `<uri>/FSRMStateRoot/RMAppRoot/<appId>/<attemptId>` (`FileSystemRMStateStore.java:484-499`, `ROOT_DIR_NAME` `:93`,
   `RMStateStore.RM_APP_ROOT` `RMStateStore.java:101`). Other state-store writes of the attempt diagnostics use the
   bounded `getDiagnostics()` (`:1852`, `:2291`).

Overshoots and bypasses:
- **Transient overshoot.** The append happens before the cut, so during `append` the builder holds `old + len(csq)`
  characters. The incoming message itself (the protobuf string in the AM's `finishApplicationMaster` RPC) is limited only by
  `ipc.maximum.data.length` (default 128 MB, `CommonConfigurationKeys.java:83-85`).
- **Retained heap is not capped.** `StringBuilder.delete` moves characters with `System.arraycopy` and never shrinks the
  backing array, and `trimToSize` is never called. After one append of `M` characters to a small builder, the array
  capacity is at least `M` (JDK `AbstractStringBuilder` growth: `max(2·cap+2, needed)`), and it stays that size while the
  `RMAppAttemptImpl` lives. On JDK 8 that is `2·M` bytes of `char[]`. `length()` follows the limit, but the array does not.
- `RMAppImpl.diagnostics` is a plain, unbounded `StringBuilder` (`RMAppImpl.java:143`). It receives the bounded attempt
  text (`:1229-1232`, `:1380`) plus other messages (`:946`, `:1137`, `:1445`, `:1471`), so it grows at most by about one
  bounded attempt text per attempt plus those messages.

**A4. Other consumers.**
- RM heap: `RMAppImpl.diagnostics` (above), the app-level state-store record, and the ApplicationSummary log line, which
  includes `app.getDiagnostics()` (`RMAppManager.java:257`), so RM log disk is used too.
- The AM side (AM container heap): the hard-coded 64 K appenders in distributed shell and YARN services.
- The ZooKeeper store has its own znode size limit, `yarn.resourcemanager.zk-max-znode-size.bytes`
  (`YarnConfiguration.java:870-872`, default 1 MiB).
- RPC: `ipc.maximum.data.length` caps the size of the incoming request.

**A5. Evidence beyond the source.**
- `yarn-default.xml:4317-4330` (key description: the purpose is to limit state-store/ZooKeeper data).
- Existing tests: `TestBoundedAppender.java` (hadoop-yarn-common test) and `TestRMAppAttemptImplDiagnostics.java` (RM test,
  `whenAppendedBeyondLimitMessagesAreTruncated` shows `1 KC` keeps 1024 characters plus the header).
- JDK 8 `java.lang.StringBuilder` / `AbstractStringBuilder` javadoc (`delete`, `capacity`, `trimToSize`):
  https://docs.oracle.com/javase/8/docs/api/java/lang/StringBuilder.html
- Likely origin: JIRA YARN-6125 (diagnostics size limit for app attempts). Not fetched, and nothing above depends on it.

## B. Verification solution

**B1. Claim under test.** (i) For any diagnostics message of `M` characters, the attempt's diagnostics length, and the
`diagnostics` field that the RM writes to its state store for that attempt, is `min(M, kc·1024)` characters plus a
header of at most 80 characters when `M > kc·1024`, so the attempt record on disk grows with the key and not with `M`.
(ii) Secondary, a known gap: the RM heap retained by the attempt's live diagnostics builder follows the peak append
size `M`, not the key.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.3+. Work on a local copy of the tree, e.g. `rsync -a <src>/ /mydata/<run>/hadoop/`.
Build: `cd /mydata/<run>/hadoop && mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager -am install -DskipTests -Dmaven.javadoc.skip=true`.
Put a new test class `TestDiagLimitProbe.java` in
`hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/test/java/org/apache/hadoop/yarn/server/resourcemanager/`
(package `org.apache.hadoop.yarn.server.resourcemanager`, so `MockRM`, `MockAM`, `MockNM` and `MockRMAppSubmitter` are visible).
Run: `mvn -pl hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager test -Dtest=TestDiagLimitProbe`.
JVM options: the surefire default is fine (messages are at most 1 M characters).

**B2b. Knobs.** `yarn.app.attempt.diagnostics.limit.kc` = `L ∈ {1, 64, 1024}`, set with
`conf.setInt(YarnConfiguration.APP_ATTEMPT_DIAGNOSTICS_LIMIT_KC, L)` before `new MockRM(conf)`. 1 is the smallest valid
value, 64 is the default, and 1024 is above every message size except the largest. Message size
`M ∈ {512, 1024, 65,536, 1,048,576}` ASCII characters (fill with `'a' + i % 26`, last 8 characters `"TAIL-END"`).

**B2c. Workload.** Two parts.
- (a) Pure class: `new BoundedAppender(L*1024)`; `append(msg)` once, then append 1,000 messages of 1,000 characters.
- (b) Through the RM state machine: `conf` with `yarn.resourcemanager.recovery.enabled=true` and
  `yarn.resourcemanager.store.class=org.apache.hadoop.yarn.server.resourcemanager.recovery.MemoryRMStateStore`. Then
  `MockRM rm = new MockRM(conf); rm.start(); MockNM nm = rm.registerNode("h1:1234", 8192);`
  `RMApp app = MockRMAppSubmitter.submitWithMemory(1024, rm); MockAM am = MockRM.launchAndRegisterAM(app, rm, nm);`
  `am.unregisterAppAttempt(FinishApplicationMasterRequest.newInstance(FinalApplicationStatus.SUCCEEDED, msg, ""), true);`
  `am.waitForState(RMAppAttemptState.FINISHING);`.
  `M = 1,048,576` against `L = 1` is 1024 times the limit, so the cut must fire. `M = 512` against `L = 1` stays under it.

**B2d. Observables and instruments.** For each (L, M):
- (a) `appender.length()` (the check's operand), `appender.toString().length()`, and the backing capacity
  (reflect on the private field `messages` of `BoundedAppender`, then call the public `StringBuilder.capacity()`).
- (b) The live copy: reflect on `RMAppAttemptImpl.diagnostics` to get the `BoundedAppender`, then read its `length()` and
  `messages.capacity()` as in (a). Also `attempt.getDiagnostics().length()`.
- The stored copy: `((MemoryRMStateStore) rm.getRMStateStore()).getState().getApplicationState().get(appId).getAttempt(attemptId)`,
  then `.getDiagnostics().length()`, `.getDiagnostics().endsWith("TAIL-END")`, and
  `((ApplicationAttemptStateDataPBImpl) attemptState).getProto().getSerializedSize()`.
- Print one line per case: `L M opLen strLen capacity storedLen storedBytes`.
- Not observable here: the real heap footprint (see B3) and the on-disk file (MemoryRMStateStore keeps it in memory).

**B2e. Procedure.**
1. Copy and build (B2a).
2. Write `TestDiagLimitProbe` with one `@Test` per part. Loop over L and M, start a fresh `MockRM` per (L, M), and
   `rm.stop()` in `finally`.
3. Run the test. Save the surefire output (`target/surefire-reports/*TestDiagLimitProbe-output.txt`).
4. Control run: the same loop with `L = 2,097,151` (the largest value without overflow), where no message is cut.

**B2f. Predictions.** With `Lc = L·1024` and `h(M) = 63 + digits(min(M,Lc)) + digits(M)`:
- (a) `opLen = min(M + 1,000,000, Lc)` after all appends (for L = 1024, `opLen = 1,048,576`). `strLen = opLen + h` whenever
  anything was cut. Capacity stays at least `M` after the first append and never decreases.
- (b) `storedLen = M` when `M ≤ Lc`, otherwise `Lc + h(M)`. Examples: L=1, M=65,536 → 1024+72 = 1,096; L=64,
  M=1,048,576 → 65,536+75 = 65,611; L=1024, M=1,048,576 → 1,048,576 (no header). `endsWith("TAIL-END")` is always true.
  `storedBytes − storedBytes(M=0)` is about `storedLen` (ASCII) plus 1 to 3 bytes of protobuf length varint.
- Live copy: `length() = storedLen − h` when cut (assuming no earlier diagnostics), and `capacity ≥ M` for every L.
- Control: `storedLen = M` for all M.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `storedLen` = `min(M,Lc)` + header, flat in M once `M > Lc`, and scaling with L | claim (i) confirmed at unit level |
| `storedLen` grows with M beyond `Lc` (e.g. about 1 M for L=1) | claim (i) refuted: the cap is not applied on the store path |
| `opLen > Lc` after `append` returns | the check is wrong, refuted |
| `capacity ≥ M` while `opLen = Lc` | claim (ii) confirmed: the backing array does not follow the limit |
| `capacity` close to `Lc` after a large append | claim (ii) refuted (the array was trimmed) |
| Control (L huge) `storedLen ≠ M` | something else truncates; the experiment is invalid |

**B2h. Controls.** The large-L control shows `M` reaches the store untruncated when the cap does not bind, so a flat
reading at small L comes from the check. The `TAIL-END` marker shows the tail is kept. A fresh `MockRM` per case rules out
carry-over. `M = 0` gives the baseline record size.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, pseudo-distributed YARN only (no HDFS needed: `fs.defaultFS=file:///`).
JDK 8 for the daemons (so strings are `char[]`, 2 bytes per character). Build the distribution from the local copy:
`mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`, then unpack
`hadoop-dist/target/hadoop-3.4.2.tar.gz` into `/mydata/<run>/` and set `HADOOP_HOME=/mydata/<run>/hadoop-3.4.2`.
Daemons: one ResourceManager and one NodeManager (the NodeManager is idle; unmanaged AMs need no container).
- `HADOOP_LOG_DIR=/mydata/<run>/logs`. In `yarn-env.sh`, `export YARN_RESOURCEMANAGER_HEAPSIZE=2048` (MB).
- `core-site.xml`: `fs.defaultFS=file:///`, `hadoop.tmp.dir=/mydata/<run>/tmp`.
- `yarn-site.xml`: `yarn.resourcemanager.recovery.enabled=true`,
  `yarn.resourcemanager.store.class=org.apache.hadoop.yarn.server.resourcemanager.recovery.FileSystemRMStateStore`,
  `yarn.resourcemanager.fs.state-store.uri=file:///mydata/<run>/rmstore`, `yarn.nodemanager.local-dirs=/mydata/<run>/nm-local`,
  `yarn.nodemanager.log-dirs=/mydata/<run>/nm-logs`, `yarn.nodemanager.resource.memory-mb=4096`,
  `yarn.app.attempt.diagnostics.limit.kc=<L>`.
- Disk: less than 1 GB in total.
- Test AM `BigDiagAM.java` in `/mydata/<run>/am/`, compiled with `javac -cp "$(yarn classpath)" BigDiagAM.java`:
  ```java
  import org.apache.hadoop.yarn.api.records.FinalApplicationStatus;
  import org.apache.hadoop.yarn.client.api.AMRMClient;
  import org.apache.hadoop.yarn.conf.YarnConfiguration;
  public class BigDiagAM {
    public static void main(String[] a) throws Exception {
      int n = Integer.parseInt(a[0]);
      StringBuilder sb = new StringBuilder(n);
      for (int i = 0; i < n - 8 && i >= 0; i++) sb.append((char) ('a' + i % 26));
      if (n >= 8) sb.append("TAIL-END");
      AMRMClient<AMRMClient.ContainerRequest> c = AMRMClient.createAMRMClient();
      c.init(new YarnConfiguration()); c.start();
      c.registerApplicationMaster("", 0, "");
      c.unregisterApplicationMaster(FinalApplicationStatus.SUCCEEDED, sb.toString(), null);
      c.stop();
    }
  }
  ```
  It is launched by the stock unmanaged-AM client, which passes the AMRM token through `HADOOP_TOKEN_FILE_LOCATION`
  (`UnmanagedAMLauncher.java:181-231`).

**B3b. Knobs.** `L ∈ {1, 64, 1024, 16384}` in `yarn-site.xml`, with an RM restart between values (no refresh exists).
16384 KC = 16,777,216 characters is the positive control, where the cap never binds for the messages used.
Message size `M ∈ {0, 32,768, 1,048,576, 8,388,608}` characters (8 MB request, under the 128 MB `ipc.maximum.data.length`).

**B3c. Workload.** Per (L, M), submit one unmanaged-AM app:
`CP=/mydata/<run>/am:$(yarn classpath --glob)`;
`yarn jar $HADOOP_HOME/share/hadoop/yarn/hadoop-yarn-applications-unmanaged-am-launcher-3.4.2.jar Client -appname diag-L-M -classpath "$CP" -cmd "java -Xmx512m -cp $CP BigDiagAM <M>"`.
Each app takes a few seconds. For the heap part (claim ii), submit `N = 40` apps with `M = 1,048,576` at L=1 and at
L=16384, plus 40 apps with `M = 1,024` at L=1 as the low control. 40 × 2 MiB = 80 MiB is far above GC and histogram noise,
and well under the 2 GB RM heap and under `max-completed-applications` = 1000, so every attempt stays in memory.

**B3d. Observables and instruments.**
- Disk (claim i): the size of the attempt record,
  `stat -c %s /mydata/<run>/rmstore/FSRMStateRoot/RMAppRoot/<appId>/appattempt_<clusterTs>_<appNum>_000001`
  (ignore the `.crc` sidecar), plus `du -sb /mydata/<run>/rmstore`. Check content with
  `grep -c TAIL-END <file>` and `grep -ao 'Diagnostic messages truncated[^:]*' <file>`.
- RM view: `curl -s http://localhost:8088/ws/v1/cluster/apps/<appId>/appattempts` and `.../apps/<appId>`, measuring the
  length of `diagnostics` with `python3 -c 'import json,sys; ...'`.
- Heap (claim ii): `jmap -histo:live <RM pid> | awk '$4=="[C"{print $3}'` (bytes of live `char[]`; `:live` forces a full
  GC), taken before the 40 apps and after they all reach FINISHED. Also `jcmd <pid> GC.heap_info`.
- Not observable directly: which object holds the arrays (use `jmap -dump:live,format=b` plus a heap analyzer only if a
  reading is ambiguous).

**B3e. Procedure.**
1. Build, unpack and configure (B3a) with L=64. Run `yarn --daemon start resourcemanager` and
   `yarn --daemon start nodemanager`, then check with `jps`.
2. Compile BigDiagAM. Run M=0 once to get the baseline record size `S0`.
3. For each M in B3b, run one app, wait for `yarn application -status <appId>` to show FINISHED, then record the record size
   and the REST diagnostics lengths.
4. Stop the RM (`yarn --daemon stop resourcemanager`), set L to the next value, and start it again. Recovery reloads the old
   apps; new apps get new IDs. Repeat step 3 for L ∈ {1, 1024, 16384}.
5. Heap: restart the RM with L=1 and `rm -rf /mydata/<run>/rmstore` first (a clean heap), take the `[C` reading H0, submit
   40 apps with M=1,048,576, take reading H1. Repeat with a clean restart for L=16384 and for the low control (L=1,
   M=1,024).
6. Stop everything: `yarn --daemon stop nodemanager; yarn --daemon stop resourcemanager`, then check with `jps` that no
   ResourceManager, NodeManager or BigDiagAM process is left.

**B3f. Predictions.** Record size `S(L,M) − S0 ≈ min(M, L·1024) + header (72–79 characters when cut) + ≤3 bytes`,
within ±32 bytes:
- L=1: about 1.1 KB for M ≥ 32,768.
- L=64: 32,771 for M=32,768; about 65.6 KB for M = 1 M and M = 8 M.
- L=1024: 32.8 KB; about 1,048,579 (no header) for M = 1 M; about 1.05 MB for M = 8 M.
- L=16384 (control): about M for all M, including about 8.39 MB.
- The REST attempt `diagnostics` length follows the same numbers, and `TAIL-END` is present in every record with M ≥ 8.

Heap (`H1 − H0`, `char[]` bytes):
- L=1, M=1 M: about 40 × 2 × 1,048,576 ≈ 84 MB (±25 %), because the attempt builders keep full-size arrays.
- L=16384: at least that, and up to about 2× (the app-level `RMAppImpl` copy is then also about M per app).
- Low control (M=1,024): < 5 MB.

The claim (i) is wrong if `S − S0` grows with M beyond `L·1024` at L=1 or L=64. Claim (ii) is wrong if the L=1 heap delta
is close to the low control.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| `S − S0` ≈ `min(M, L·1024)` + header, flat in M when cut, moves with L | claim (i) confirmed: the key bounds the stored attempt record |
| `S − S0` ≈ M at L=1 or L=64 | claim (i) refuted |
| Control L=16384: `S − S0` ≈ M up to 8 MB | the store path carries the full message when uncapped; positive control moved |
| Control does not reach about M (e.g. the RPC fails or the AM dies) | the experiment is invalid; lower M |
| Heap delta at L=1 ≈ 84 MB, similar to L=16384 (within 2×), and low control < 5 MB | claim (ii) confirmed: the RM heap follows the peak message, not the key |
| Heap delta at L=1 < 10 MB | claim (ii) refuted: the backing arrays are released or trimmed |
| Heap delta not separable from the low control | not confirmed; raise N |

**B3h. Controls.** The M=0 baseline isolates the diagnostics bytes from the rest of the record (container, credentials,
times). The L=16384 run shows the same workload moves stored size and heap when the cap does not bind. The low-M heap
control shows the 40 apps alone do not account for the heap delta. A clean RM restart before each heap run, and
`jmap -histo:live` (full GC), remove garbage and recovered apps. ASCII content makes characters equal bytes on disk.

**B4. Risks and cleanup.**
- Disk: all files are under `/mydata/<run>/`, less than 1 GB in total (the 8 MB records × 4 values of L, plus logs).
  The RM log grows by the ApplicationSummary line, which is bounded the same way.
- Ports: 8088, 8030-8033, 8040-8042 must be free; check them first with `ss -ltn`.
- Memory: RM heap 2 GB, AM processes 512 MB each, run one at a time.
- Cleanup: stop the NodeManager and ResourceManager, run `jps` (nothing left), check for stray `BigDiagAM`/`UnmanagedAMLauncher`
  processes with `pgrep -f`, then `rm -rf /mydata/<run>`.
- Unit tier: Maven output stays in the local copy; delete it after the run. Never build in the shared source tree.

## C. Sources read

- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/java/org/apache/hadoop/yarn/util/BoundedAppender.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java (4850-4865, 837-872, 1103-1152)
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/main/resources/yarn-default.xml (620-625, 4314-4330)
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/rmapp/attempt/RMAppAttemptImpl.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/rmapp/RMAppImpl.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/DefaultAMSProcessor.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/RMAppManager.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/recovery/FileSystemRMStateStore.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/recovery/RMStateStore.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/recovery/MemoryRMStateStore.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/test/java/org/apache/hadoop/yarn/server/resourcemanager/rmapp/attempt/TestRMAppAttemptImplDiagnostics.java
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/test/java/org/apache/hadoop/yarn/server/resourcemanager/MockAM.java, MockRM.java, MockRMAppSubmitter.java (signatures only)
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-common/src/test/java/org/apache/hadoop/yarn/util/TestBoundedAppender.java (test list)
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-applications/hadoop-yarn-applications-unmanaged-am-launcher/src/main/java/org/apache/hadoop/yarn/applications/unmanagedamlauncher/UnmanagedAMLauncher.java, its pom.xml
- hadoop-yarn-project/hadoop-yarn/hadoop-yarn-applications/hadoop-yarn-applications-distributedshell/.../ApplicationMaster.java:376; hadoop-yarn-services-core/.../ServiceScheduler.java:159, ComponentInstance.java:116 (grep)
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/CommonConfigurationKeys.java:83-85
- https://docs.oracle.com/javase/8/docs/api/java/lang/StringBuilder.html (JDK behaviour, from knowledge; not fetched)

## D. Stage-4 feedback

none yet
