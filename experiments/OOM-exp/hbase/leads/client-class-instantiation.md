**Private — do not put into any public report.**

# Lead: client-named class instantiation in `setupCellBlockCodecs` (HBase 2.6.7), 2026-12-12

Checked by reading the code and bytecode, with read-only JIRA, GitHub and mailing-list searches. Nothing was run and no server was started. Source is `~/hbase-2.6.7` (pom 2.6.7). `IPC` = `https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/`.
The lead comes from `../stage3b-client-trigger/B3.md` (the Mechanism paragraph and owner question 3).

**Verdict: the code claim is right, and upstream already knows about it.** The issue is public and has a patch:
**HBASE-30672** "Connection setup runs static initializers of any class named as a cell codec". It was filed on 2026-12-10 by Andrew Purtell, priority Minor, status Patch Available, fix versions 2.6.8 / 2.5.17 / 2.7.0 / 3.0.2 / 3.1.0 / 4.0.0-alpha-1, and PR apache/hbase#9039 is open.
Any principal that completes SASL reaches the primitive with no grants, and under `simple` anyone who can reach the port does. The primitive is: initialise any class on the static class path, then run the no-arg constructor of any accessible class, once or twice per connection. The instance is then thrown away. I found no code-execution gadget. The harmful effects I could verify are resource leaks in JDK classes that last until the next GC. They are DoS-class and weaker than the B3 zlib bomb that the same header field already allows. **Recommendation:** not a security@ candidate. The project has already handled it as public hardening, so we add nothing beyond what HBASE-30672 already covers.

## 1. Code path and ordering (Netty RPC server, the default)
1. **Preamble.** `NettyRpcServerPreambleHandler` reads 6 bytes and calls `processPreamble` ([ServerRpcConnection.java#L753-L813](IPC/ServerRpcConnection.java#L753-L813)).
   - With an auth byte for SASL, it installs the SASL handler.
   - Otherwise it calls `setupHandler()` directly ([NettyRpcServerPreambleHandler.java#L80-L95](IPC/NettyRpcServerPreambleHandler.java#L80-L95)).
   - With security on, the SIMPLE byte is refused unless `allowFallbackToSimpleAuth` is set (`ServerRpcConnection.java#L791-L801`).
2. **SASL** (Kerberos or DIGEST) is completed in `NettyHBaseSaslRpcServerHandler.channelRead0`. It then calls `finishSaslNegotiation()`, which sets `ugi` and writes the audit line "Auth successful". After that it installs the RPC frame decoders ([NettyHBaseSaslRpcServerHandler.java#L54-L80](IPC/NettyHBaseSaslRpcServerHandler.java#L54-L80); [ServerRpcConnection.java#L348-L357](IPC/ServerRpcConnection.java#L348-L357)).
3. **First RPC frame = connection header.** The path is `processOneRpc` ([#L361-L375](IPC/ServerRpcConnection.java#L361-L375)) → `processConnectionHeader` ([#L417-L485](IPC/ServerRpcConnection.java#L417-L485)).
   - The header is parsed.
   - The service named in it must exist (`:434-438`).
   - Then **`setupCellBlockCodecs()` runs at `:440`** ([#L181-L205](IPC/ServerRpcConnection.java#L181-L205)).
   - Only after that come user creation and proxy-user handling (`:442-474`).
4. **Service-level authorisation comes after the header.** At `:368`, `rpcServer.needAuthorization() && !authorizeConnection()` is checked.
   - `needAuthorization()` reads `hadoop.security.authorization`, which defaults to false ([RpcServer.java#L302](IPC/RpcServer.java#L302), [#L900-L902](IPC/RpcServer.java#L900-L902)).
   - When it is on, `authorize()` checks the service ACL ([RpcServer.java#L663-L668](IPC/RpcServer.java#L663-L668)). The shipped `conf/hbase-policy.xml` sets the client ACL to `*` (B3.md walk).
   - Either way, this check is too late to stop step 3.
5. **`AccessController`** never runs on this path. No class under `hbase-server/.../ipc/` refers to `AccessChecker`, `AccessController` or `requirePermission` (B3.md walk; re-checked by grep). Its checks run inside service methods, on handler threads, for each call.

**Who can trigger it.**
- **Kerberos:** a principal that completes SASL is enough. It needs no grant and no table or namespace, so step 3 comes before any authorisation decision. A DIGEST (delegation-token) holder can do the same. If `allowFallbackToSimpleAuth=true`, a client with no credentials can too.
- **`simple`** (the shipped default): anyone who can open a TCP connection to 16000 or 16020. It runs on both the HMaster and the RegionServer, because they share `ServerRpcConnection`.
- **Not a barrier by default:** Netty TLS with client-certificate auth would need a client certificate, but it is off by default.
- `SimpleRpcServer` (non-default) reaches the same `processOneRpc` ([SimpleServerRpcConnection.java#L393-L413](IPC/SimpleServerRpcConnection.java#L393-L413)).

## 2. What exactly runs
```java
this.codec = (Codec) Class.forName(className).getDeclaredConstructor().newInstance();   // :191, catch (Exception e) :192
...
this.compressionCodec = (CompressionCodec) Class.forName(className).getDeclaredConstructor().newInstance(); // :200-201
```
- **Class loading and initialisation.** The one-argument `Class.forName` initialises the class (`initialize=true`) with the loader of `ServerRpcConnection`, which is the application class loader.
  - **Static initialisers run** for any loadable class (and its superclasses), before any type check. That includes classes with no usable constructor, abstract classes and interfaces with initialisers.
  - Classes the server has already initialised are no-ops.
  - Coprocessor and dynamic-jar loaders (`CoprocessorClassLoader`, `DynamicClassLoader`) are **not** searched. Only the static class path counts: JDK, `conf/`, `lib/*.jar`, `lib/client-facing-thirdparty/*.jar`, `lib/jdk11/*` on JDK 11+, and the `hadoop classpath` output when a Hadoop install is found (`bin/hbase` L197-L364, L491).
- **Constructor.** `getDeclaredConstructor()` returns the no-arg constructor declared in that class, at any visibility. `setAccessible` is not called, so `newInstance()` enforces Java access rules.
  - In practice that means a **public no-arg constructor of a public class**, or a package-private one inside `org.apache.hadoop.hbase.ipc`.
  - Abstract classes fail with `InstantiationException`.
  - On JDK 11+, classes in packages that are not exported fail at `newInstance`, but their static initialisers have already run. `bin/hbase` L500 adds `--add-exports` for `jdk.internal.misc`, `sun.security.krb5`, `sun.net.dns` and `sun.net.util`.
- **After a failed cast.** The cast happens only after the constructor has finished, so the constructor's side effects stay. The `ClassCastException` is wrapped in `UnsupportedCellCodecException` or `UnsupportedCompressionCodecException` (both `FatalConnectionException`), and the object becomes garbage.
  - The compressor slot is reached only if the codec slot succeeded, i.e. it named a real `Codec` such as `KeyValueCodec`. So one connection gives **one arbitrary instantiation**, or one valid codec plus one arbitrary instantiation.
  - Classes that pass the cast are kept for the life of the connection. The intended use of that is the DefaultCodec bomb in B3.
- **Errors.** `catch (Exception e)` does **not** catch `ExceptionInInitializerError`, `NoClassDefFoundError` or other `LinkageError`s. This is the bug HBASE-30672 names.
  - **Netty:** whatever the exception, `NettyRpcServerRequestDecoder.exceptionCaught` logs WARN "caught unexpected downstream exception" with the stack trace and closes the channel ([NettyRpcServerRequestDecoder.java#L45-L50](IPC/NettyRpcServerRequestDecoder.java#L45-L50)). The event loop survives.
  - **SimpleRpcServer:** `doRead` catches only `Exception` ([SimpleRpcServer.java#L318-L327](IPC/SimpleRpcServer.java#L318-L327)), and the `doRunLoop` catch list is `InterruptedException`, `CancelledKeyException` and `IOException` (`:163-193`). A `LinkageError` therefore **ends a reader thread**, as the JIRA says. It is non-default.
  - A class whose initialiser fails is left in the erroneous state for the JVM's lifetime: later uses get `NoClassDefFoundError`. This matters only if the server would itself initialise that class later and could have succeeded in a different context. I found no concrete case.
- **What the client sees.** In 2.6.7 the client gets **no error response**: nothing in `ServerRpcConnection` turns the `FatalConnectionException` into a reply, and the client only sees the connection close. HBASE-30676 (Patch Available, filed the same day) adds sending connection-header rejections to the client.
- **Thread and identity.** The code runs on a Netty event-loop thread, as the server process and with its Kerberos login. It is not wrapped in the caller's `doAs`. A constructor that blocks therefore stalls every connection on that event loop.

## 3. Impact (conservative)
**Class path.** I listed the class path with `mvn -o dependency:list` on `hbase-assembly` under `-Dhadoop.profile=3.0`, because the hadoop-2.10.2 jars of the default profile are not in `~/.m2`. That gives 279 runtime artifacts, and `hadoop-three-compat.xml` maps them to `lib/` and its subdirectories. Notable entries:
- Hadoop 3.4.3, including `hadoop-minicluster` and the YARN server jars
- `hbase-it` and `hbase-testing-util`
- Jetty 9.4, Jersey, Jackson 2.21, ZooKeeper 3.8.6, Curator, commons-*, Avro, fst, javassist, byte-buddy
- `jruby-complete`, which is in `lib/ruby` and not on the daemon class path

junit and mockito go to `lib/test`, which is also not on the daemon class path. The list is kept in `/tmp/cci/deps.txt` and is not committed.

**Verified harmful constructors** (JDK 8 `rt.jar`, checked by `javap -c`; JDK 11/17 not re-checked at bytecode level). They need no HBase jar, since they are on every JVM.

| Class (public no-arg) | Side effect (bytecode) | Lifetime |
|---|---|---|
| `java.util.Timer` | `Timer()` → `Timer("Timer-"+n, false)`, which creates a `TimerThread`, sets `setDaemon(false)` and calls `start()`. That starts a **non-daemon thread** | until GC + finalisation of the discarded `Timer` (the `Timer$1.finalize` reaper sets `newTasksMayBeScheduled=false` and notifies) |
| `java.net.DatagramSocket` | `DatagramSocket()` → `this(new InetSocketAddress(0))`, which calls `createImpl()` and `bind()`. That opens **one fd and binds one UDP ephemeral port** on the wildcard address | until GC + `AbstractPlainDatagramSocketImpl.finalize()` → `close()` |
| `java.util.logging.FileHandler` | `FileHandler()`: `configure()` and `openFiles()` use the default pattern `%h/java%u.log` (JDK `logging.properties` L37). This **creates `java<N>.log` and `.lck` files in the service user's home directory** and holds the fds | stops at 100 lock slots (`bipush 100` max locks), after which the constructor throws `IOException`. The files stay on disk |

All three need only a connection that reaches the header. The connection is then closed, so a client can repeat this in a loop: one Timer thread, one UDP fd, and so on per connection, released only when the old-generation or young-generation GC collects the object and finalisation runs. Assessment:
- On a mostly idle server with a large heap, GCs can be far apart, so threads or fds can build up. How far was not measured. Possible results are native-thread exhaustion (`OutOfMemoryError: unable to create new native thread`) or `EMFILE` / UDP port exhaustion, which would hurt HDFS, ZooKeeper or DNS I/O.
- **Not verified:** whether thread-creation OOM triggers `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase` L894-L897).
- The fd effect adds little: NettyRpcServer has no connection cap (`sasl-preauth-frame.md` §3), so idle TCP connections already use up fds, and before SASL at that. The **non-daemon thread** is the one resource a client cannot otherwise obtain.

**Checked and harmless:**
- `javax.naming.InitialContext()`: `init()` calls `getDefaultInitCtx()` only if `java.naming.factory.initial` is set, so it does no JNDI lookup by default (bytecode).
- `java.lang.Thread()`: created but not started.
- `org.apache.hadoop.conf.Configuration()`: reads resources only.

**Not found:** I found no class on the class path whose no-arg constructor or static initialiser gives code execution, file writes outside `$HOME`, outbound connections or JNDI lookups. The search was not exhaustive; I did not scan every jar in bulk.

**Comparison with known issues:**
- **CVE-2023-46604** (ActiveMQ OpenWire) also instantiated a client-named class, but through a **String-argument** constructor, so `ClassPathXmlApplicationContext(url)` led to RCE. Here there is no argument and no follow-up call on a class that fails the cast, so that gadget class does not apply.
- **Jackson polymorphic-typing CVEs** (e.g. CVE-2017-7525) need setter and property control, which this path lacks.

**Remaining legitimate use, not addressed by the fix:** any class that really implements `Codec` or `CompressionCodec` stays selectable by the client.
- `DefaultCodec` gives the B3 zlib bomb, which is the stronger, already-verified effect.
- `KeyValueCodecWithTags` lets a client send cell tags. ACL tags and visibility tags are rejected for non-superusers by `AccessController.checkForReservedTagPresence` (`security/access/AccessController.java:626-650`) and `VisibilityController.checkForReservedVisibilityTagPresence` (`:302`, `:432`). I did not look further, since that is out of scope.

## 4. Upstream heads (`~/jira-s3/hbase-history.git`, not fetched)
- **`branch-2` (555d7ba41c, 2026-12-09):** `ServerRpcConnection.java` is **identical** to `rel/2.6.7` (`git diff --stat` is empty). The relevant lines are still `:191`, `:201`, `:368` and `:440`.
- **`master` (47f79b3977, 2026-12-08):** the same `Class.forName(className).getDeclaredConstructor().newInstance()` is at `:191` and `:201`, called at `:443`. Master also adds `getRpcCoprocessorHost().preAuthorizeConnection(connectionHeader, addr)` at `:368`, but that hook runs **after** `processConnectionHeader`, so the ordering is unchanged.
- The clone predates the HBASE-30672 PR. PR #9039 (base `master`, open, 2 files) changes the code to `Class.forName(className, false, ServerRpcConnection.class.getClassLoader())` + `type.isAssignableFrom(clazz)` before instantiation, and `catch (Exception | LinkageError e)`. It adds `TestServerRpcConnectionCellBlockCodecs`.

## 5. JIRA and mailing lists (read-only, 2026-12-12)
**Exact match:**
- **HBASE-30672** (Patch Available, Minor, fix versions incl. 2.6.8; PR #9039 open, 0 comments). Its description covers both points: "loads the cellblock codec and compressor classes named in the client's connection header and invokes their no-argument constructors before checking their types", and the LinkageError / SimpleRpcServer reader-thread consequence. It does not call this a security issue, and it was filed publicly.

**Related, filed the same day by the same reporter, both Patch Available, same fix versions:**
- **HBASE-30674** (Major) "Server filter handling can exhaust resources": type checks and bounds for client-named Filter and Comparable classes and other dynamically loaded classes. This is the analogous post-header path in the RegionServer.
- **HBASE-30676** (Minor) "Rejected connections can look like retriable connection loss": the server would send connection-header rejections to the client.

**Older, background only:** HBASE-9006 (Fixed), HBASE-9681 "Basic codec negotiation" (Closed, Later), HBASE-13216 (Fixed), HBASE-15198 (Fixed), HBASE-10322 (Fixed), HBASE-27994 / HBASE-28452 (an invalid `hbase.client.default.rpc.codec` gives an NPE; Incomplete / Fixed), HBASE-25692 (Fixed; WALCellCodec instantiation leaks a socket in replication).

**No CVE** for the HBase RPC codec (q12: 0 hits). Private security JIRAs cannot be seen from here.

**Mailing lists** (lists.apache.org `stats.lua`, `hbase.apache.org`, lists dev/user/issues, 30-year window):
- `setupCellBlockCodecs`: 0 hits on all three lists.
- `cellBlockCodecClass`: 1 on dev (HBASE-9006 created) and 10 on issues (HBASE-9006, HBASE-13216).
- `cellBlockCompressorClass`: 4 on issues (HBASE-13216).
- `HBASE-30672` and `UnsupportedCellCodecException`: the HBASE-30672 creation mail on dev, plus its JIRA and PR traffic on issues.
- user@: 0 hits for every term.
- No discussion thread on security.

JIRA REST `/rest/api/2/search`, `project = HBASE AND (…)`, 2026-12-12, ≥ 3 s apart. Raw JSON is kept only in `/tmp/cci/jira/`.

| # | JQL (inside `project = HBASE AND (…)`) | Hits |
|---|---|---|
| 1 | `text ~ "setupCellBlockCodecs"` | 0 |
| 2 | `text ~ "cellBlockCodecClass" OR text ~ "cell_block_codec_class"` | 20 (none relevant) |
| 3 | `text ~ "cellBlockCompressorClass" OR text ~ "cell_block_compressor_class"` | 9 (none relevant) |
| 4 | `text ~ "UnsupportedCellCodecException" OR text ~ "UnsupportedCompressionCodecException"` | 8 (**HBASE-30672**) |
| 5 | `text ~ "connection header" AND (text ~ codec OR text ~ compressor)` | 13 (**HBASE-30672**) |
| 6 | `text ~ "Class.forName" AND (text ~ codec OR text ~ compressor OR text ~ rpc)` | 10 (none relevant) |
| 7 | `(CVE OR security OR vulnerability) AND ("rpc codec" OR "cell block" OR cellblock)` | 306 (first 60 read; none relevant) |
| 8 | `(allow list OR allowlist OR whitelist OR "white list") AND (codec OR compressor)` | 25 (none relevant) |
| 9 | `("arbitrary class" OR "any class" OR instantiate OR instantiation) AND (codec OR "connection header")` | 132 (first 60 read: **HBASE-30672**, HBASE-30676, HBASE-25692) |
| 10 | `summary ~ codec AND summary ~ (rpc OR client OR "cell block" OR cellblock)` | 9 (none relevant) |
| 11 | `text ~ "static initializer" AND (codec OR rpc OR connection)` | 72 (first 30 read: **HBASE-30672**, HBASE-30674) |
| 12 | `summary ~ CVE AND (rpc OR codec OR "connection header")` | 0 |
| - | issue fetch HBASE-30672, -30674, -30676; GitHub API PR #9039 (metadata + diff) | - |

## 6. Recommendation
**Not a security@ candidate. It is public hardening that upstream has already filed and patched.**
1. **Requirements.** Under Kerberos the primitive needs a principal that completes SASL. Under the HBase Security Model, attacks that need an insecure configuration are out of scope, which rules out the `simple` arm (`paper/upstream-report/security-policies.md` §1). DoS is not listed as a vulnerability, and hardening suggestions go to JIRA.
2. **Effects.** The verified effects are resource leaks bounded by GC, from a no-argument constructor whose instance is discarded. They are not code execution, privilege gain or data access. Connection flooding (no connection cap) and the B3 bomb, both reachable through the same channel, are stronger DoS paths.
3. **Upstream.** A PMC member has already filed and patched this in public (HBASE-30672, Minor, fix in 2.6.8). A private report would only repeat it. If anything is added, it would be a JIRA comment, after the owners decide, noting the non-daemon `Timer` thread as a concrete side effect that the type-check-first fix also removes. Nothing should be posted without that decision.
4. **For the paper.** Treat this as "known upstream, fixed in 2.6.8". Do not count it as a new finding. B3's mechanism text can cite HBASE-30672 for the missing type check. The zlib-bomb path remains open after the fix, because `DefaultCodec` passes `isAssignableFrom(CompressionCodec)`.
