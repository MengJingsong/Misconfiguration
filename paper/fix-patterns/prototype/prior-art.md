# A18 phase 0: prior art for "direction 1 + 4" (node-wide memory ledger, charged at holders, GC-backed release, refuse the largest holder)

*2026-12-11, AI research note. Read-only research; nothing in the repository was changed.*

**Legend.** **VERIFIED-src**: I read the source code (file:line given; GitHub `master`/tag fetched on 2026-12-11).
**VERIFIED-doc**: I read the official doc, KIP or JIRA page. **VERIFIED-ft**: the claim and quote come from the paper's
full text through the SciSpace full-text extractor or the USENIX HTML version. I did not read the whole PDF myself:
local PDF text extraction was blocked in this session. **README-F**: taken from `paper/related-work/README.md`, which
marks the paper as read in full; I did not re-read it. **UNVERIFIED**: from memory or a secondary source.

Short names used below: `B8` = jdk8u `jdk/src/share/classes/java/nio/Bits.java`;
`B17` = jdk17u `src/java.base/share/classes/java/nio/Bits.java`; `B11` = the jdk11u equivalent;
`D8`/`D17` = `Direct-X-Buffer.java.template` in the same trees; `PD` = Netty `common/.../internal/PlatformDependent.java`;
`PD0` = `PlatformDependent0.java`. Base URLs: `https://github.com/openjdk/jdk8u/blob/master/`,
`https://github.com/openjdk/jdk17u/blob/master/`, `https://github.com/netty/netty/blob/netty-4.1.131.Final/`.

---

## 1. JDK direct memory: a shipped node-wide byte budget with GC-backed release

The design is the same shape as direction 1, applied to one allocation site (`DirectByteBuffer`).

| # | Claim | Source | Status |
|---|---|---|---|
| 1.1 | The budget is one process-wide `AtomicLong` (`totalCapacity`/`TOTAL_CAPACITY`) checked against `maxMemory`/`MAX_MEMORY` by a CAS loop in `tryReserveMemory`. `reservedMemory` (the page-aligned size actually reserved) and `count` are tracked alongside it | B8:630-633, 705-718; B17:94-97, 189-203 | VERIFIED-src |
| 1.2 | The limit applies to **capacity, not the bytes actually reserved**. The source's own comment: "-XX:MaxDirectMemorySize limits the total capacity rather than the actual memory usage, which will differ when buffers are page aligned" | B8:707-709; B17:191-193 | VERIFIED-src |
| 1.3 | Default budget: without `-XX:MaxDirectMemorySize`, `VM.maxDirectMemory()` = `Runtime.getRuntime().maxMemory()` (about `-Xmx`) | jdk8u `sun/misc/VM.java`:284-293; jdk17u `jdk/internal/misc/VM.java`:249-256 | VERIFIED-src |
| 1.4 | **Charge point**: the primary `DirectByteBuffer(int cap)` constructor calls `Bits.reserveMemory(size, cap)` *before* `Unsafe.allocateMemory`, and unreserves if malloc fails | D8:118-131; D17:114-128 | VERIFIED-src |
| 1.5 | **Release**: the constructor registers `Cleaner.create(this, new Deallocator(base, size, cap))`. `Deallocator.run()` calls `freeMemory` and then `Bits.unreserveMemory`. In JDK 8 the Cleaner is `sun.misc.Cleaner extends PhantomReference<Object>`; in JDK 17 it is `jdk.internal.ref.Cleaner`. Release is either GC-driven (the phantom reference is discovered) or explicit (`cleaner().clean()`, which Netty and Cassandra call) | D8:72-96, 139; D17:72-94, 138; jdk8u `sun/misc/Cleaner.java`:59-60 | VERIFIED-src |
| 1.6 | The internal Cleaners run **on the Reference Handler thread itself** (`if (ref instanceof Cleaner) ((Cleaner)ref).clean()`), not via a ReferenceQueue. The JDK 17 comment says that notifying waiters here "improves latency for nio.Bits waiters, which are the only important ones" | jdk8u `java/lang/ref/Reference.java`:174-200; jdk17u `Reference.java`:248-281 | VERIFIED-src |
| 1.7 | **When the budget is exceeded (JDK 8)**: (a) optimistic `tryReserveMemory`; (b) loop `jlra.tryHandlePendingReference()`, meaning *the allocating thread itself* runs pending Cleaners, retrying after each; (c) `System.gc()`; (d) up to `MAX_SLEEPS = 9` retries with exponential back-off sleeps 1, 2, …, 256 ms ("total 511 ms ~ 0.5 s"), still helping with pending references; (e) `throw new OutOfMemoryError("Direct buffer memory")` | B8:635-701 | VERIFIED-src |
| 1.8 | **JDK 11/17 difference**: step (b) becomes `jlra.waitForReferenceProcessing()`. The caller *waits* for the Reference Handler to make progress instead of running Cleaners itself; interrupts are deferred. Then `System.gc()` and the same 9-sleep back-off. JDK 11 still throws `"Direct buffer memory"`; JDK 17 throws `"Cannot reserve N bytes of direct buffer memory (allocated: X, limit: Y)"`. Sizes are `int cap` in 8/11 and `long cap` in 17 | B17:109-185; B11:104-175 (message at :175); jdk17u `Reference.java`:283-301 | VERIFIED-src |
| 1.9 | JDK 17 adds a guard that frees memory and unreserves if `Cleaner.create` throws; JDK 8 has no such guard (a reservation can leak there) | D17:136-143 vs D8:139 | VERIFIED-src |
| 1.10 | Buffers built with the private `(long addr, int cap)` constructor ("Invoked only by JNI: NewDirectByteBuffer") and the attachment and mapped constructors set `cleaner = null` and **never call `reserveMemory`**. This is the hole Netty uses (§2) | D17:150-180; D8:150-165 | VERIFIED-src |
| 1.11 | Public `java.lang.ref.Cleaner` (JDK 9+) runs cleaning actions on **its own daemon thread**, not the Reference Handler, so `Bits.waitForReferenceProcessing` does not wait for it | jdk17u `java/lang/ref/Cleaner.java`:57-61, 157 | VERIFIED-src |
| 1.12 | With `-XX:+DisableExplicitGC`, the `System.gc()` in step (c) is a no-op, so "Direct buffer memory" OOMs come sooner under churn. None of the three systems' shipped option files sets this flag (`grep` of `systems/*/conf`) | HotSpot behaviour; grep result | UNVERIFIED (HotSpot behaviour); VERIFIED (grep) |

**Implications for direction 1.**
- GC-backed release against a global byte budget, with the allocating thread helping reference processing, then
  forcing a GC, then backing off, is a **20-year-old shipped JDK mechanism**. Reviewers who know `Bits` will say
  "this is `MaxDirectMemorySize` for the heap". The design must cite it and say what is different: the holder is a
  heap object chosen by analysis rather than one JDK class, and the policy picks a victim instead of failing the
  requester.
- Two lessons carry over directly. (i) If the ledger uses public `java.lang.ref.Cleaner` or a PhantomReference queue,
  a full ledger must trigger GC *and wait for its own cleaner thread* (1.11). It cannot rely on `System.gc()` alone,
  which the user may have disabled (1.12). (ii) Charging capacity rather than bytes actually reserved (1.2) is
  itself a small "charged ≠ held" gap inside the JDK.

## 2. Netty: direct buffers that bypass `Bits`

| # | Claim | Source | Status |
|---|---|---|---|
| 2.1 | `io.netty.maxDirectMemory` (default −1): **< 0** → use no-cleaner buffers, limit = JDK max direct memory, and per the code comment the "practical max direct memory" is then **2 × max memory as defined by the JDK**; **== 0** → use the JDK cleaner path and defer to `Bits`; **> 0** → no-cleaner with Netty's own limit, "JDK's direct memory limit is independent of this" | PD:155-182 (4.1.131); same text at PD:158-162 in 4.1.118 | VERIFIED-src |
| 2.2 | `USE_DIRECT_BUFFER_NO_CLEANER` is true only if `hasUnsafe()` and `PlatformDependent0.hasDirectBufferNoCleanerConstructor()`. The constructor is found by reflection: `getDeclaredConstructor(long.class, int.class)` (or `(long, long)` on JDK ≥ 21) plus `trySetAccessible`. This is the JNI-only constructor of 1.10 | PD:164-179; PD0:330-379, 680 | VERIFIED-src |
| 2.3 | On Java ≥ 9, reflective access is off unless `-Dio.netty.tryReflectionSetAccessible=true` (default `javaVersion() < 9`) | PD0:1115-1118 | VERIFIED-src |
| 2.4 | No-cleaner allocation is `incrementMemoryCounter(capacity)` on `DIRECT_MEMORY_COUNTER`, then `UNSAFE.allocateMemory`, then wrap with the private constructor. On overflow it throws `OutOfDirectMemoryError("failed to allocate N byte(s) of direct memory (used: …, max: …)")` **immediately: no GC and no retry**. Release is only the explicit `freeDirectNoCleaner` (no GC fallback, so a missed `release()` leaks) | PD:805-848, 875-892; PD0:687-726 | VERIFIED-src |
| 2.5 | Both allocators use it. `PoolArena.DirectArena.allocateDirect` → `allocateDirectNoCleaner` when enabled, otherwise `ByteBuffer.allocateDirect`. `UnpooledByteBufAllocator` → `InstrumentedUnpooledUnsafeNoCleanerDirectByteBuf` | `buffer/.../PoolArena.java`:716-725; `UnpooledByteBufAllocator.java`:59-91 | VERIFIED-src |
| 2.6 | `io.netty.noPreferDirect` (default false) only switches the *preference* to heap buffers (`DIRECT_BUFFER_PREFERRED = CLEANER != NOOP && !noPreferDirect`); it does not change accounting | PD:204-210 | VERIFIED-src |
| 2.7 | Netty's `ResourceLeakDetector` uses `WeakReference`-based `DefaultResourceLeak` (default level SIMPLE, sampling 1/128) only to **report** unreleased `ByteBuf`s after GC. It does not credit any budget | `common/.../ResourceLeakDetector.java`:46-53, 388-389 | VERIFIED-src |

**Versions shipped by the three systems (read-only check of `systems/`):**

| System | Netty | Where | Direct-memory-relevant shipped flags |
|---|---|---|---|
| Cassandra 5.0.9 (`build.xml`:36) | netty-all **4.1.130.Final** | `systems/cassandra/source/.build/parent-pom-template.xml`:747-749 | `-Dio.netty.tryReflectionSetAccessible=true` in `conf/jvm11-server.options`:141 and `jvm17-server.options`:116, whose comment says that without it Netty "falls back to ByteBuffer.allocateDirect which has inferior performance and risks exceeding MaxDirectMemory". `cassandra-env.sh`:56-66, 157-158 sets `-XX:MaxDirectMemorySize` = ¼ of RAM, or heap_limit/2 on large hosts. No `io.netty.maxDirectMemory`. **So on JDK 11/17 Cassandra deliberately runs Netty in no-cleaner mode: Netty's pool can take up to MaxDirectMemorySize on top of `Bits`' own MaxDirectMemorySize (2.1)** |
| Hadoop 3.4.2 (`pom.xml`:21) | netty4 **4.1.118.Final** (+ netty 3.10.6 for a profile) | `hadoop-project/pom.xml`:145 | Netty is used only in hadoop-nfs, hdfs-nfs, HDFS DataNode web, MapReduce shuffle and YARN CSI (`import io.netty` outside tests). The core `ipc.Server` does not use it. No Netty flags |
| HBase 2.6.7 (`pom.xml`:526) | hbase-thirdparty 4.1.14 → shaded Netty **4.1.131.Final** | `hbase/source/pom.xml`:682; `apache/hbase-thirdparty` tag `rel/4.1.14` `pom.xml`:145 | `bin/hbase`:500 adds `-Dorg.apache.hbase.thirdparty.io.netty.tryReflectionSetAccessible=true` on JDK 11+, so no-cleaner mode as in Cassandra. `NettyRpcServer` is the default RPC server (`RpcServerFactory.java`:56). `HBASE_OFFHEAPSIZE` → `-XX:MaxDirectMemorySize` (`bin/hbase`:189) |

(Status: VERIFIED-src for every row: files read under `systems/` and the hbase-thirdparty tag on GitHub.)

**Implication.** Netty's no-cleaner mode is a production example of the "bypass" class *inside the runtime layer*:
the JVM's node-wide direct budget is defeated by allocating outside its single accounting point, and Netty then adds
a second, parallel budget instead of one summed budget. That makes it a strong motivating example for "charge where
the bytes are held, against one budget". It also means a ledger that hooks only `Bits` would miss Netty pool memory
in Cassandra and HBase.

## 3. Per-component / per-request memory accounting: how each differs from direction 1 + 4

Columns: **Scope** (what is counted) · **Charge placement** · **Release detection** · **Policy when full** · **Goal**.

### 3a. Research JVMs and OSes

| Work | Scope | Charge placement | Release | Policy when full | Goal | Status |
|---|---|---|---|---|---|---|
| **JRes** (Czajkowski & von Eicken, OOPSLA '98) | Heap, CPU, network per **thread / thread group** | **Bytecode rewriting at every allocation site**: "a method invocation is inserted just before the allocating instruction. The method will increment a counter by the new object's or array's size and verify that the memory limit has not been exceeded" | **GC-backed**. Generated or modified finalizers for objects; for arrays, "JRes stores weak pointers to all arrays allocated by a thread in a per-thread vector. Whenever an object allocation causes a thread to exceed its memory limit, the thread's list of weak pointers is scanned and sizes of all recently garbage-collected arrays … are subtracted" | Overuse callback (policy: throw `ResourceOveruseException`, kill the thread, …). COOTS '99 use: "Whenever the memory limit is exceeded, an appropriate exception is thrown … prevents the operation of object creation from completion" | Untrusted code in extensible servers | VERIFIED-ft ([JRes](https://scispace.com/papers/jres-a-resource-accounting-interface-for-java-xwam7x33h5); [COOTS '99 HTML](https://www.usenix.org/legacy/publications/library/proceedings/coots99/full_papers/czajkowski/czajkowski_html/index.html) §3.2, §5, §7.3: 3-6 % overhead, "directly proportional to the number of objects allocated") |
| **KaffeOS** (Back, Hsieh, Lepreau, OSDI '00) | Memory and CPU per **process inside one JVM** | Per-process heap: "All memory allocated to the heap is debited from that memlimit", applied recursively up a memlimit hierarchy (hard and soft limits) | GC of the per-process heap: "memory collected from that heap is credited to the memlimit". On exit the heap is merged into the kernel heap. Cross-heap pointers are policed by write barriers; sharers of a shared heap are "charged in full" | The paper's §4.2 servlet experiment: "MemHog will cause a single JServ to exit without affecting other JServs" | Isolate untrusted programs (DoS) | VERIFIED-ft ([USENIX HTML](https://www.usenix.org/legacy/events/osdi2000/full_papers/back/back_html/index.html) §1, §2, §3.1, §4.2) |
| **MVM / Isolates** (Czajkowski & Daynès, OOPSLA '01; JSR 121) | Per **isolate (application)**; resource control "preventing some denial-of-service attacks" | VM-level (per-task heap tracking; Soman, Daynès, Krintz ISMM '06 track old-generation use per task) | GC / task termination | Not established | Multitasking JVM | VERIFIED-ft for the abstract-level claims only; mechanism details UNVERIFIED |
| **JSR 284 RCM API** (spec lead Czajkowski; Final Release 22 Jan 2009) | "partitioning resources (constraints, reservations) among Java applications"; its memory example confines each application to a fixed heap limit | Resource domains bound to isolates (built on JSR 121); the RI and TCK shipped stand-alone | n/a | Constraints and notifications on domains | DoS prevention, load balancing | VERIFIED-doc ([JCP](https://www.jcp.org/en/jsr/detail?id=284)). Never in Java SE/HotSpot: UNVERIFIED (consistent with the JCP page, which names no SE integration) |
| **Resource Containers** (Banga, Druschel, Mogul, OSDI '99) | Separates the resource principal from the protection domain; a container is bound to an **activity such as a connection** ("The kernel charges the thread's resource consumption to this container"). §4.4: physical memory, disk bandwidth and socket buffers "can be conveniently controlled … Resource usage is charged to the correct activity" | Kernel (CPU and network processing charged to the connection's container) | Container refcount (`close()`) | Priorities, limits, QoS; prioritized clients; SYN-flood immunity (section titles) | Performance isolation in servers | VERIFIED-ft (SciSpace extract: §4.1, §4.2, §4.4). The memory policy details are not in the extract: UNVERIFIED |
| Wick & Flatt (ISMM '04); Price, Rudys, Wallach (S&P '03); Binder & Hulaas J-RAF2 / J-SEAL2 (2001-05); Beg & Dahlin (2001) | GC-time attribution of *reachable* bytes to custodians (Racket ships `custodian-limit-memory`); bytecode-rewriting resource accounting | GC traversal / rewriting | GC | Kill the custodian | Language-level isolation | UNVERIFIED (titles and abstracts only) |

Differences from direction 1 + 4: all of these account **per isolation principal** (thread, process, isolate) in a
modified VM or by rewriting *all* allocations. None picks a few holder sites, and none attributes held bytes to a
network client of a storage daemon. JRes is the closest by far: allocation-site charging plus GC-backed (finalizer
and weak-pointer) release, with a lazy scan when the limit is hit. **This is precisely the "charge actual bytes at
allocation, release on GC" mechanism of direction 1.** The README row "GC-time accounting is after the fact, not
admission" is therefore wrong for JRes (see §5).

### 3b. Research on data-parallel and server overload

| Work | Scope | Charge placement | Release | Policy when full | Goal | Status |
|---|---|---|---|---|---|---|
| **ITask** (Fang et al., SOSP '15) | Whole-JVM heap occupancy, data-parallel tasks only | None. Signal is "long useless GC" / memory usage over a threshold | GC (sampled heap) | Interrupt tasks at safe points, serialize partitions; "The scheduler continues to terminate threads until the memory usage goes below the threshold"; MITasks keep the highest priority | Survive memory pressure in Hadoop/Hyracks jobs | VERIFIED-ft (SciSpace extract) + README-F. Requires restructuring tasks; "input and output data partitions still stay in memory unless explicitly released by the developer" |
| **Atropos** (Hu et al., SOSP '25) | Per-request usage of app resources (locks, queues, memory pools, caches) traced through get/free/wait APIs | App resource APIs (~50 LOC per app) | Explicit free APIs | Cancel the "culprit request" that contributes most to overload | Latency SLOs under contention | README-F; VERIFIED-ft (abstract level only) |
| Retro (NSDI '15) | No memory (§7) | — | — | Rate limits | Multi-tenant fairness | README-F |

### 3c. Production systems

| System | Scope | What is charged, and where | Release | When full | Status |
|---|---|---|---|---|---|
| **Elasticsearch parent breaker** (real-memory mode; "since 7.0" UNVERIFIED) | Node-wide JVM heap | No per-site charge: `realMemoryUsage()` = `MemoryMXBean.getHeapMemoryUsage().getUsed()` (includes garbage) + `newBytesReserved`, checked only when some child breaker reserves | Implicit (GC) | `CircuitBreakingException` ("[parent] Data too large") for **the requester that crosses the limit**. On G1, an `G1OverLimitStrategy` first *induces a young GC by allocating fillers* (falls back to a full GC) and re-checks: the same "GC, then retry" idea as `Bits` | VERIFIED-src (`server/.../indices/breaker/HierarchyCircuitBreakerService.java`:395-475, 536-560, 636-650, `main`); VERIFIED-doc ([settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings): `use_real_memory` default true; parent limit 95 % with real memory, 70 % without) |
| **ES child breakers** | fielddata 40 %, request 60 %, in-flight 100 % (overhead ×2), accounting | **Estimates** × overhead constants at hand-placed sites ("estimates the heap memory required"; in-flight = content length + overhead) | Explicit `addWithoutBreaking(-n)` | Reject the operation. Docs: breakers "do not track all memory usage" | VERIFIED-doc |
| **OpenSearch search backpressure** (version of introduction UNVERIFIED) | Node duress (heap ≥ 70 %, 3 successive breaches) | Per-task "heap usage" = **bytes allocated** by the task's threads (`ThreadMXBean.getThreadAllocatedBytes`, cumulative, includes garbage) | n/a (task ends) | **Cancels the most resource-intensive search tasks** by a score over CPU, heap and elapsed time, rate-limited (10 % of completions, burst 5/10); default mode `monitor_only` | VERIFIED-doc ([doc source](https://github.com/opensearch-project/documentation-website/blob/main/_tuning-your-cluster/load-protection/search-backpressure.md) l.14-26, 76, 98-121); VERIFIED-src (`server/.../tasks/TaskResourceTrackingService.java`:84, 269-270) |
| **Kafka KIP-72** (adopted; KAFKA-4602) | Broker request receive buffers | `MemoryPool.tryAllocate` in `NetworkReceive` when reading the request off the socket | End of `KafkaRequestHandler.run()` or `KafkaChannel.close()` | Mute channels (stop reading); bound is `queued.max.request.bytes + socket.request.max.bytes`; **default −1 (off)**; decoded objects not covered | VERIFIED-doc ([KIP-72](https://cwiki.apache.org/confluence/display/KAFKA/KIP-72:+Allow+putting+a+bound+on+memory+consumed+by+Incoming+requests)) |
| **Cassandra native protocol** (CASSANDRA-15013/15519, 4.0+) | Node-wide **and per client IP** request bytes in flight | `header.bodySizeInBytes` (wire size) at frame decode, `ResourceLimits.EndpointAndGlobal` | After the response is flushed (Dispatcher flush items) | `autoread=false` (backpressure) or `OverloadedException` if the client set THROW_ON_OVERLOAD. Defaults heap/10 global, heap/40 per IP | VERIFIED-src (`ClientResourceLimits.java`:42-76, 146-217; `CQLMessageHandler.java`:195-215; `DatabaseDescriptor.java`:649-657); VERIFIED-doc ([blog](https://cassandra.apache.org/_/blog/Improving-Apache-Cassandras-Front-Door-and-Backpressure.html)) |
| **HBase RPC call queue** | Node-wide bytes of queued calls, `hbase.ipc.server.max.callqueue.size` default 1 GiB | `totalRequestSize` (wire size), checked in `ServerRpcConnection` *after* the request was read; the code's own comment: "This is a bit late to be doing this check - we have already read in the total request" | When the call completes or is rejected | `CallQueueTooBigException`, client retries | VERIFIED-src (`RpcServer.java`:145-159, 285-286; `ServerRpcConnection.java`:578-590, 660) |
| **HBase `ByteBuffAllocator`** | Pool of direct 65 KiB buffers (`hbase.server.allocator.max.buffer.count`) | Count of pooled buffers | Ref-count `release()` | **When the pool is exhausted, falls back to unbounded on-heap `ByteBuffer.allocate`** ("Pool already reached its max capacity…"); so it is a pool size, not a memory bound | VERIFIED-src (`hbase-common/.../io/ByteBuffAllocator.java`:69-121, 306-349, 376-399) |
| **HBase global memstore** | `hbase.regionserver.global.memstore.size` (on- and off-heap marks) | Memstore data size in `RegionServerAccounting` | Flush | Block updates / force flush above the high-water mark | VERIFIED-src (`RegionServerAccounting.java`:57-177), shallow read |
| **CockroachDB `BytesMonitor`** | SQL memory, **one monitor per client connection, all sharing a node-wide pool** ("we also want to constrain global bytes usage across all connections") | Components declare `Grow/Resize` on `BoundAccount`s (declared or estimated sizes) | Explicit `Close`/`Shrink` | Deny the request: "Grow/Resize requests can be denied (return an error)" | VERIFIED-src (`pkg/util/mon/bytes_usage.go`:34-70) |
| **Trino** | `query.max-memory-per-node` (30 % heap), `query.max-memory` (20 GB), heap headroom 30 % for untracked allocations | Operator memory contexts (UNVERIFIED detail) | Explicit | **Low-memory killer: `query.low-memory-killer.policy` default `total-reservation-on-blocked-nodes` = "Kill the query currently using the most memory specifically on nodes that are now out of memory"**; also `total-reservation`, task-level `least-waste` | VERIFIED-doc ([resource mgmt](https://trino.io/docs/current/admin/properties-resource-management.html), [query mgmt](https://trino.io/docs/current/admin/properties-query-management.html)) |
| **Spark `TaskMemoryManager`** | Execution memory per task inside the unified memory manager | `acquireExecutionMemory` by `MemoryConsumer`s (declared pages) | Explicit free | **Spill other consumers**: picks the smallest consumer holding ≥ the needed bytes, otherwise "start with spilling the biggest consumer" | VERIFIED-src (`core/.../memory/TaskMemoryManager.java`:192-250, `master`) |
| Flink managed memory; Linux OOM killer / cgroup v2 | Per-slot managed-memory budget; kernel badness score dominated by RSS | — | — | Fail the reservation; kill the largest process | UNVERIFIED |

## 4. Synthesis: what direction 1 + 4 adds, and where the novelty is weak

**Already covered (do not claim):**
1. *A node-wide byte budget with admission at allocation*: JDK `Bits` (1.1-1.8), ES parent breaker, KIP-72,
   Cassandra in-flight limits, HBase call-queue bytes, CockroachDB pool. Not new.
2. *Charging actual bytes at allocation sites and crediting them on GC*: JRes (finalizers and weak pointers,
   allocation-site rewriting, 1998), KaffeOS (credit on GC of a per-process heap), and `Bits` + `Cleaner` (phantom
   references) for direct memory. Even "GC, then retry, then fail" when full is in `Bits` and in ES's G1 strategy.
   **"GC-backed release" alone is not a contribution.**
3. *Attribution to a connection or client*: Resource Containers (activity/connection as principal), CockroachDB
   (monitor per connection under a node pool), Cassandra (per-IP bytes in flight). Not new as a concept.
4. *Refuse or kill the largest holder when full*: Trino's low-memory killer (largest reservation on blocked nodes),
   OpenSearch search backpressure (top heap/CPU tasks), Spark (spill the biggest consumer), Atropos (culprit
   request), the Linux OOM killer. **Direction 4 by itself is standard practice.**

**What is plausibly not covered (claimable, with care):**
1. *Charge placement derived from the bug-finding analysis.* Every system above charges at points its developers
   chose: the request wire size (Cassandra, HBase, KIP-72), estimates (ES children, CockroachDB, Trino), or the one
   JDK class (`Bits`). Our bugs are exactly the holders outside those points (bypass: charged ≠ held). Using the
   pipeline's verified holder sites, and the evidence that the existing points miss them, as the ledger's charge
   points has no precedent I found. This is the strongest claim, and it ties the fix to the paper's study. JRes
   charged *every* allocation and paid overhead "directly proportional to the number of objects allocated"; we
   charge only analysis-selected holders.
2. *Held bytes, not request bytes, estimates or allocation volume.* ES real-memory reads total used heap including
   garbage (no attribution). OpenSearch counts bytes *allocated* (monotonic, includes garbage). Cassandra, HBase and
   Kafka count wire bytes that are released when the request finishes, although the decoded or retained objects can
   outlive it (accumulation) or be larger (bypass). A ledger of *currently retained* bytes per holder and per client,
   kept current by GC-backed release, differs in quantity. It is still the JRes quantity, though at client rather
   than thread granularity, in a stock JVM, in distributed storage daemons.
3. *Summing per-item limits into one budget across subsystems* (the convergence class). Production limits are per
   subsystem and never summed: ES says breakers "do not track all memory usage"; Netty runs a second direct budget
   beside `Bits` (2.1); HBase's allocator falls back to unbounded heap. Showing that one ledger closes all three bug
   classes in three systems is an evaluation contribution rather than a mechanism contribution.
4. *Victim = the client holding the most retained bytes across all holders on the node.* Trino and OpenSearch pick
   victims by reservation or allocation inside their own query/task frameworks. Picking a *network client* across
   heterogeneous holders (caches, queues, buffers) of a storage daemon is a narrower new combination, not a new
   policy.

**Where reviewers will push (be ready):**
- "This is JRes / `MaxDirectMemorySize` / ES parent breaker applied to your bugs." Answer with item 1: charge points
  come from analysis, plus the measured evidence that existing accounting points miss the holders. Do not claim the
  ledger mechanism as novel.
- GC-backed release lags: phantom references are only discovered after a GC, so a full ledger may hold garbage. You
  need a forced-GC/wait path like `Bits` 1.7-1.8, and it fails under `-XX:+DisableExplicitGC` (1.12). Release on a
  cleaner thread needs its own wait (1.11). Measure the false-refusal rate.
- Attribution of shared objects (caches holding data used by many clients): KaffeOS charged all sharers in full;
  pick and justify a rule.
- Overhead: JRes reports 3-6 % with all allocations instrumented; per-holder charging should be cheaper. Measure it.
- Completeness: a ledger only covers the holders the analysis finds (the same weakness as ES's "do not track all
  memory"). Say so, and report heap headroom the way Trino does (`memory.heap-headroom-per-node`).

## 5. Additions to and corrections of `paper/related-work/README.md`

- **Correction (row G "JVM resource accounting")**: it says the research-JVM accountants use "GC-time accounting …
  after the fact, not admission". **JRes charges at allocation (admission) by bytecode rewriting and credits on GC**
  (finalizers, weak pointers); KaffeOS debits at allocation and credits on collection. Only Wick & Flatt and Price et
  al. are GC-time attribution. Raise JRes to **high** threat for A18 and source F (via the full-text extract).
- **Add** JDK `Bits`/`DirectByteBuffer`/`Cleaner` as the shipped precedent for a node-wide byte budget with
  GC-backed release and GC-then-retry when full (§1). It is not in the README.
- **Add** Netty no-cleaner mode as a bypass example (practical direct limit 2 × MaxDirectMemorySize), with the
  Cassandra and HBase flags that enable it (§2).
- **Add** Trino low-memory killer, OpenSearch search backpressure and Spark spill-biggest as precedents for
  direction 4 (§3c). Add CockroachDB's per-connection monitor + node pool as the closest precedent for client
  attribution under one budget. The README mentions `BytesMonitor` only in passing and does not say it is per
  connection.
- **Add / sharpen**: ES real-memory mode reads total used heap (garbage included) and induces a G1 GC before
  tripping. HBase already has a node-wide byte limit on queued calls (`hbase.ipc.server.max.callqueue.size`, 1 GiB,
  checked after the full request is read), and `ByteBuffAllocator` falls back to unbounded heap when its pool is
  exhausted. Cassandra charges `bodySizeInBytes`; its defaults are heap/10 global and heap/40 per IP.
- **Precision**: KIP-72 default is −1 (disabled) and its bound overshoots by `socket.request.max.bytes`.
- Not re-verified here: README-F rows for ITask, Atropos and Retro (I confirmed only ITask's scope and restructuring
  requirement and Atropos's culprit-cancellation at abstract level).

## 6. Not done / open

- Full-PDF reading of JRes, Resource Containers and MVM was not possible in this session (local PDF text extraction
  was blocked). JRes and KaffeOS claims rest on full-text extraction (quoted) and the USENIX HTML. Read §4-§5 of the
  JRes PDF before citing details such as finalizer generation.
- Flink, the Linux OOM killer, Racket custodians, Price et al. and J-RAF2 are UNVERIFIED one-liners.
- The JDK version each system's test nodes actually run determines whether 1.7 or 1.8 applies and whether Netty is
  in no-cleaner mode. Check `java -version` on the stage-4 nodes.
