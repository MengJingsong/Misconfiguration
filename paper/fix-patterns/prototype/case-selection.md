# A18 phase 0: case selection for the direction 1 + 4 ledger prototype

*Written 2026-12-11. This is a read-only analysis; nothing in the repository was changed.*

**Sources.** `paper/fix-patterns/{README,CODEBOOK,coverage}.md`, `labels.jsonl` and `raw.jsonl` (79 groups), plus each
candidate's case file and its `harness/` folder under `experiments/OOM-exp/<system>/cases/`.

**How the evidence was gathered.** Per-case extraction was split between the session and read-only helper agents.
Every load-bearing claim was re-read in the case file itself. This covers the summary, the accounting/protection
table, the holder stack, the run table and the probe lines. The checked claims are cited by line below.

**Conventions.**
- "L" means a line of that case's `.md` file.
- System `file:line` references are given as the case file cites them; I did not re-check them against
  `systems/*/source`, except where a case's own dump stack shows the same frame.

## 0. Arms as used here, and the selection rule

- **stock**: the existing run data.
- **SIMPLE**: charge only at the system's *existing* accounting points (in-flight byte reserves, cache weighers, call
  queue size, memstore counters, length checks), with manual release, against one node-wide budget.
- **D1**: charge the actually allocated bytes at the holder's allocation site. Release at known release points,
  otherwise by `java.lang.ref.Cleaner`.
- **D1+4**: D1, plus refusing or pausing the largest holder, attributed to a connection, client or owner.

**Criteria, in order:**
1. `ledger = yes`.
2. The set covers bypass, convergence and unprotected accumulation.
3. At least 3 cases where SIMPLE fails and D1 succeeds.
4. At least 1 case whose group has `primary = none` or `config_only = yes`.
5. The holder is on the Java heap.
6. The harness is reusable, runs are short, and the build effort is known.
7. A legitimate-traffic probe exists.

**What reading the case files changed against the preliminary shortlist:**
- **C-R13 is moved to the reserves.** It has no legitimate-traffic probe: every request in every arm is a rejected
  batch (L483-487). It is also aarch64-only.
- **C-B19 is promoted into the set.** The case already ran a SIMPLE-shaped arm, I1, which charges the decompressed size
  at the existing in-flight point. I1 still OOMed 2/3 (L548-557). That is the cleanest SIMPLE-fails/D1-succeeds
  evidence in the corpus.
- **C-S2 is replaced by C-C10.** S2 needs a 3-4-node ring (aarch64 run 2: `ms0640` victim, `ms0604`/`ms0611` replicas,
  `ms0617` client). C10 runs 3 instances on one host, has the same `none`/`config_only=yes` status, and is a clean
  convergence case.
- **HB-S8 is promoted from alternate into the set.** It has a concurrent victim probe (`S8Victim`, L359), an on-heap
  holder, and a measured SIMPLE gap: K ≤ 0.17 % of the limit (L17-21).
- **HB-B2 stays in the set** as the HBase `primary = none` case.
- **HB-B4 is replaced by HB-B3 and moved to the reserves.** Real D1 for B4 needs a hook inside shaded protobuf
  parsing. HB-B3 has a clean single allocation site, a concurrent probe and a measured SIMPLE gap (call-queue
  `queueSize` 0, L654-661).
- **H-C7 stays a reserve.** It is a convergence case, but counted bytes ≈ held bytes there (U/C 1.006), so SIMPLE ≈ D1.

**Probe status.** Most cases do not have a probe that runs *during* the attack. This matters for direction 4, because
false refusals must be measured while the attacker is active. Each case below says what exists and what must be added.

## 1. Proposed cases (9)

### 1.1 Cassandra (Cassandra 5.0.9, OpenJDK 11.0.33, G1 with 16 MiB regions; one node each)

**Build.** The case trees are binary copies of `/mydata/s4/cassandra-base`, and none of these cases rebuilt Cassandra.
A ledger arm needs a source build (`ant jar`; about 5 min on aarch64 per C-S2 `history.md:88`). Two exceptions:
- C-B19's own patch was compiled with `javac` and inserted with `jar uf` (B19 L473-481).
- That base tree on `ms0625` has no `src/` (B19 L465-472).

#### C1. C-B19 — v4 LZ4 bodies decompressed before any check, charged at compressed size
- **Group, labels and mechanism.**
  - Group C-B19, one case B19. Labels: ledger yes, primary P6, config_only no.
  - Mechanism: bypass, an accounting mismatch (T) plus an ordering gap (T2).
  - Case file: `experiments/OOM-exp/cassandra/cases/native_transport_max_request_data_in_flight--v4-lz4-body-charged-compressed/…md`.
- **Holder (heap, confirmed).**
  - The decompressed body is allocated by `CBUtil.allocator.heapBuffer(uncompressedLength)` at `Compressor.java:184`
    (L125-132).
  - `PooledByteBufAllocator(true)` above the 16 MiB chunk makes this a fresh `byte[]`, a G1 humongous object (L129-132).
  - The OOM thread is on the event loop: `PoolArena.allocateHuge ← heapBuffer ← LZ4Compressor.decompress
    (Compressor.java:184)`, 3/3 (L543-548).
  - The T dumps hold 36 × 32 MiB = 1,152 MiB (L522-524).
  - Only the per-frame direct cumulation is off-heap, and it is small.
- **Existing accounting points.**
  - `LegacyDispatchHandler.checkLimits` charges `header.bodySizeInBytes` (`PreV5Handlers.java:153`) against the per-IP
    (heap/40) and global (heap/10) reserves (`DatabaseDescriptor.java:649-656`).
  - That length is the compressed one, because `Envelope.with` keeps the compressed header (`Envelope.java:190-193`;
    L133-140).
  - Release is in `releaseItem` after the response is written (`PreV5Handlers.java:105-106`; `Flusher.java:145,250`;
    L140-143).
  - The frame cap (`Envelope.java:429`) also sees only the compressed length.
- **Why SIMPLE fails (measured, not only predicted).**
  - At the existing quantity SIMPLE is stock: K = 4.02–4.27 MiB while U = 1,152 MiB, U/K ≈ 287, and no connection was
    ever paused (L522-524, L549-552).
  - The case already ran the best possible SIMPLE, **I1**, which charges `max(header, body.capacity())` at the same
    point `:153` and releases at `:105` (L405-417).
    - In the 90 s window it held K at 128–160 MiB and served 1.6 count(*)/s.
    - It then OOMed 2/3 when the client closed and the server drained the buffered frames. Those frames are decompressed
      *before* the charge point, so K went to 896–1,088 MiB (L528-530, L553-557).
  - For T2 (one 22-byte frame declaring 1.9 GiB) no existing point exists before the allocation.
- **D1.**
  - Charge at `Compressor.java:184`, *before* `heapBuffer` (reserve the declared uncompressed length; refuse or defer the
    frame). The case itself proposes exactly this for a later intervention (L668-675).
  - I2 (a cap at the same spot) removed T2 3/3, and the uncompressed probe then succeeded (L364, L575).
  - Release at the known refcount point `Envelope.release()` in `releaseItem` (`PreV5Handlers.java:105-106`) and on the
    decompress-failure path (`Compressor.java:189-199`). No Cleaner is needed.
- **D4.**
  - Bodies are owned by the channel's `Envelope`. The attacker uses 4 connections from one IP (L260-270), so per-channel
    attribution works and per-IP attribution does too.
  - Legitimate request: an uncompressed `SELECT count(*) FROM b19.t` (`B19Client probe`, L259) or a point SELECT. It is a
    few tens of bytes on the wire and would never be the largest holder.
  - T2 is a single request, so D4 is moot there and only D1's pre-allocation charge matters.
- **Harness.** All in `harness/`:
  - `queue.sh` → `arm.sh <name> <kind> <xmx> …`, `ctl.sh`.
  - `B19Client.java` modes: schema / load / probe / flood zero|rand|bogus.
  - `B19Sample.java` (500 ms JMX), `template.sh` (100,000 rows), `calib.sh`, `build.sh`, `b19-diagnostic.patch`.
- **Probe.** `B19Client probe` exists but runs only before the flood (warm-up) and after I2. Under load, even C1's
  count(*) completed 0 times: scans are cancelled at the 5 s deadline under 32-way concurrency (L542-547). **To add:** a
  concurrent point-SELECT probe, because count(*) is too slow to be the probe.
- **Time.**
  - T OOMs 3.6–9.4 s after flood start (L522-524); T2 0.3–0.4 s.
  - Flood window 90 s; 9 arms took 08:40–09:02, about 2.5 min per run (L514-515).
  - **About 8–10 min per arm × 3 runs, 1 node (ms0625, aarch64, 2 GiB).** One-off template and calibration on top.
- **Risks.**
  - `arm.sh` refuses every arm at or after 13:15 EST (a time gate to remove) and uses `pgrep -f`.
  - Hard-coded `/mydata/s4/B19` paths.
  - Amendment A3 shrank the template because count(*) timed out (L482-490).
  - The I1 close-drain failure is timing-dependent.
  - 4 GiB survived 90 s, so stay at 2 GiB.
  - aarch64 only.

#### C2. C-U3 — whole-collection read materialization (unprotected accumulation; primary none, config_only yes)
- **Case file.** `experiments/OOM-exp/cassandra/cases/items_per_collection--whole-collection-read-materialization/…md`.
  Labels: ledger yes, primary none, config_only yes.
- **Holder (heap, confirmed).**
  - Per item one `ArrayCell`, one `CellPath$SingleItemCellPath`, one `HeapByteBuffer` and one `byte[]`, about 150 B per
    item, built cell by cell in `UnfilteredSerializer.readComplexColumn` (`UnfilteredSerializer.java:680-688`,
    `builder.build()` at `:635`; L94-97).
  - The OOM stack: `ByteBufferUtil.read ← CollectionPathSerializer.deserialize ← Cell$Serializer.deserialize ←
    readComplexColumn` (L334, L491).
  - The dumps hold about 15.2 rows of 10⁶ items (L489).
- **Existing accounting points.**
  - Native in-flight (heap/10) charges only the roughly 100-B request.
  - `concurrent_reads` 32 is a count.
  - The item and collection guardrails count only the written fragment (`Sets.java:396-409`) and are off (L116-117).
  - The read-size threshold `ReadCommand.java:691-694, :709-722` adds `row.unsharedHeapSize()` only after the row is
    built (L98-100, L118).
- **Why SIMPLE fails (measured).**
  - The case ran the SIMPLE-shaped arm **P**: `read_thresholds_enabled: true`, `local_read_size_fail_threshold: 64MiB`.
    It OOMed 3/3 with no rejection logged, because no row ever finished (L348, L481).
  - At defaults K = none (L489).
- **D1.**
  - Charge per cell (or per batch of cells) in `readComplexColumn` / `ByteBufferUtil.read`.
  - Release after `LocalDataResponse` serialization (`ReadResponse.java:182-194`) at the end of `LocalReadRunnable`
    (`StorageProxy.java:2178-2211`).
  - Timed-out reads keep building (ReadStage Active 28–31 > c). Use a Cleaner on the row builder as a backstop for
    abandoned reads.
  - Refusal mid-build must abort the read; the timeout check runs only at row boundaries (L100).
- **D4.**
  - Each row belongs to one SELECT from one client process (16 processes, each with its own connection). The bytes sit on
    a READ-stage execution, so the connection identity must be carried into the `ReadCommand` execution.
  - All holders are equal (about 150 MB), so "largest" is a tie and D4 reduces to shedding down to about 8 concurrent
    reads. Control B at c = 8 survives at the same throughput (L344-346).
  - Legitimate request: none distinct in the harness. Natural ones are control A (an 8 MB blob read, about 90/s, L338)
    or a small point read.
- **Harness.**
  - `harness/run.sh <id> <heap> <guard> <table> <mode> <c>`, `lib.sh` (systemd scope, samplers).
  - `golden.sh` (one-off data load), `u3client.py readers …` (per-read log line), `analyze.py`, `hprof_histo.py`.
- **Probe.** None. Success is the attacker readers' own completions. **To add:** a separate small-read client process.
- **Time.**
  - T OOMs at 10.4–13.5 s after the clients start (L335-337).
  - Survivors run the 180 s window. The plan had about 3 min per OOM run and about 5 min per survivor (L274-285).
  - **About 15–20 min per arm × 3, 1 node (pc99, x86_64), 2 GiB.** The golden load (about 8–12 min) is done once.
- **Risks.**
  - Clients retry at once with no back-off (livelock under refusal).
  - Control B is at 78–80 % STW, a thin margin, so measure probe latency.
  - Amendments A1–A4, e.g. the endpoint is defined by hprof creation (L409-459).
  - Hard-coded `/mydata/s4/u3-w1`.

#### C3. C-C10 — empty first batch then full-page fan-out (convergence; primary none, config_only yes)
- **Case file.** `experiments/OOM-exp/cassandra/cases/max_concurrent_range_requests--empty-first-batch-full-page-fanout/…md`.
  Labels: ledger yes, primary none, config_only yes.
- **Holder (heap, confirmed).**
  - Per sub-range response, held by `SingleRangeResponse`/`DataResolver` until the page closes:
    - remote responses: an array of exactly the data length (`ReadResponse.java:338`, 10.41 MB);
    - local responses: the `DataOutputBuffer` backing array grown by doubling (`ReadResponse.java:197-203`, 17.06 MB,
      two 16 MiB G1 regions).
  - Source refs at L153-158 and L171.
  - The thrower is `DataOutputBuffer.expandToFit ← LocalDataResponse.build` on ReadStage (L562).
  - At OOM, 63–68 arrays are held, 79–80 % of the shallow heap (L560).
- **Existing accounting points.**
  - `max_concurrent_range_requests` counts sub-range requests (`RangeCommandIterator.java:159-167`).
  - The internode inbound reserve is released once the callback has run (`InboundMessageHandler.java:436-440`).
  - Native in-flight counts request bytes.
  - Read-size thresholds are off (`Config.java:526-530`).
  - These points are in the protection map at L167-179.
- **Why SIMPLE fails.**
  - Even if the inbound reserve were held until the batch closes, it covers only *remote* responses.
  - The local responses (15 of 17 MB per query, the majority of the regions) never pass internode accounting (L153-158).
  - No existing point charges response bytes across queries (L574-577).
- **D1.**
  - Charge at `ReadResponse.java:338` (remote) and inside the `DataOutputBuffer` growth (local). Charge region-rounded
    sizes: a 17 MB humongous array costs 32 MiB.
  - Release at `RangeCommandIterator.close` / `SingleRangeResponse.close` after the page, with a Cleaner as backstop.
- **D4.**
  - Each query's iterator maps to its client connection; three workers share 8 connections from one process.
  - Refusing one of the three identical (about 0.93 GiB) queries leaves 2, and Q = 2 survived (L482).
  - Legitimate request: control query M (`WHERE b >= 0 ALLOW FILTERING`, no fan-out, about 12 pages/s, 0/3 OOM; L272,
    L489-491) or point reads. These hold little.
- **Harness.**
  - `harness/run-arm.sh <label> <A|I|I4> <heap1> <test|M> <steps>`, `ring-ctl.sh` (3 instances on 127.0.0.1-3).
  - `load-data.sh`, `ringcalc.py`, `C10Load.java` (per-second CSV of pages and errors), `C10Sampler.java`.
- **Probe.** None during the attack. **To add:** a second `C10Load` in mode M as a parallel legitimate client.
- **Time.**
  - T OOMs 31–32 s into the run (L483-485).
  - The steps `1:20,3:160` bound survivors to 180 s plus ring start (≤ 180 s) and 30 s idle.
  - **About 16 min per arm × 3, 1 node (pc91, x86_64, 32 cores; node 1 at 2 GiB, nodes 2/3 at 8 GiB).** The data load
    is done once.
- **Risks.**
  - **`run-arm.sh` writes into the repository** (`REPO=…` at line 11, `D=$REPO/logs/$L` at line 66). It must be repointed
    outside the repo (CLAUDE.md rule 1).
  - RF 1 on one host stands in for a real topology.
  - `taskset` pins assume 32 cores.
  - The L-arm margin is thin (old post-GC 1.6–1.9 GiB in L and M, L580).

### 1.2 Hadoop (Hadoop 3.4.2, OpenJDK 1.8.0_514, Parallel GC; one node, pseudo-distributed)

**Build.**
- Base distribution: `/mydata/jingsong-s4/hadoop-base` (source build, about 24–33 min per node per
  `environment-jingsong.md`), on pc91, pc82, pc72, pc75 and pc99 (case L8).
- The case patches were made by rebuilding one module (`mvn -o -pl … package -DskipTests`, about 10 s per module).
- A ledger in `Server.java` or `IndexCache.java` needs hadoop-common or the shuffle jar rebuilt.
- **Unverified: which nodes still have the base build.** The stage-2 nodes differ from the pc41, pc39 and pc29 named in
  CLAUDE.md.

#### H1. H-B8 — shuffle IndexCache charges 24 B per entry, holds about 8.3 KB (bypass)
- **Case file and labels.**
  - Case file: `experiments/OOM-exp/hadoop/cases/mapreduce.reduce.shuffle.indexcache.mb--uncounted-variant-mapid-keys/…md`.
  - Labels: ledger yes, primary P1 (I1, tier T), config_only no.
- **Holder (heap).**
  - An `IndexCache` entry: a key `String` of `char[4000]` (raw `map=` value), plus CHM and LBQ nodes, `IndexInformation`,
    `SpillRecord` and its buffers, about 8,289 B in total.
  - Allocated at `putIfAbsent` (`IndexCache.java:102-103`), `new SpillRecord` at `:119` and `queue.add` at `:130` (L204-211).
  - At OOM the cache holds 95–97 % of the heap (L16-25).
- **Existing accounting point.**
  - `totalMemoryUsed.addAndGet(getSize())` at `IndexCache.java:132`, where `getSize() = 24 × P` (`:191-195`), against a
    10 MiB cap (`:45-47`) with FIFO eviction (L33, L103).
- **Why SIMPLE fails.**
  - At OOM the counter read K = 6.0 MB, below its cap, with k = 250,591 entries (L533).
  - The entry is 345× its charge.
  - Caveat: if SIMPLE were allowed to charge the true entry size at `:132`, that is I1 and equals D1. I1 survived with all
    requests answered (L542).
- **D1.**
  - Charge the real entry size (about 2L + 289 B) at insert (`:102-103/:130`).
  - Release explicitly at FIFO eviction (`:178-186`) and on the OOM-catch removal.
  - A Cleaner never fires, because the cache keeps entries strongly reachable beyond the application's life (L84).
  - "Budget full" must trigger cache eviction; otherwise the budget stays full.
- **D4.**
  - The held bytes belong to the cache, not to a connection. The attacker uses 32 keep-alive sockets, and closing a socket
    frees nothing.
  - Attribution must be by the job (`job=` parameter or the attempt-ID prefix), and refusal must also evict that job's
    entries.
  - Legitimate request: the victim's `sleep` job reducers fetching canonical IDs (L372).
- **Harness.** `harness/run.sh`, `batch.sh`, `spec.txt`, `IxFlood.java` (submit/fetch), `i1-i2.diff`, `summarize.py`.
- **Probe.** An NM liveness probe every 5 s (L374) plus victim jobs that run **after** the attack, because the scheduler
  activates one application at a time (L352). **There is no concurrent legitimate traffic.**
- **Time.**
  - OOM runs took about 6–9 min.
  - Surviving runs took about 20 min (600 s hold + 300 s post-hold + victim jobs).
  - **About 20–25 min per stock arm × 3 and about 60 min per surviving arm × 3**, unless the hold is shortened.
  - 2 GiB NodeManager heap.
- **Risks.**
  - SIMPLE equals stock or D1, depending on its definition, so the SIMPLE arm must be pinned down before running.
  - Per-connection attribution does not apply.
  - The full YARN stack (NN, DN, RM, NM, MR containers) is needed.
  - Paths are hard-coded to `/mydata/jingsong-oom/B8`.

#### H2. H-C1 — stalled frames pin a 128 MiB buffer per connection (convergence)
- **Case file and labels.**
  - Case file: `experiments/OOM-exp/hadoop/cases/ipc.maximum.data.length--stalled-frame-per-connection/…md`.
  - Labels: ledger yes, primary P2, config_only no.
- **Holder (heap, confirmed).**
  - `Server$Connection.data = ByteBuffer.allocate(dataLength)` at `Server.java:2544`, a heap `byte[134217744]` per
    connection allocated at the declared length before any data arrives (L16-24).
  - The Reader's OOM reaches `ExitUtil.terminate(1)` (`:1522-1524`).
- **Existing accounting points.**
  - `checkDataLength`, a per-frame check (`Server.java:2446-2459`), which holds.
  - `ipc.server.max.connections` = 0, i.e. off.
  - Idle close only above 4,000 connections (`:4130-4149`).
  - The call queue charges nothing, because no call ever forms.
- **SIMPLE prediction.**
  - SIMPLE fails at the counters: about 11 B per connection reach the call queue or the received-bytes counter.
  - **But if `checkDataLength` counts as an existing point and SIMPLE charges the checked `dataLength` there, SIMPLE = D1**
    (the eager allocation equals the declared length).
  - So this case is **not** one of the three SIMPLE-fails cases. It is the convergence case that isolates **direction 4**.
- **D1.**
  - Charge the allocated capacity at `:2544`. When the budget is full, throw an `IOException` before allocating, so the
    connection takes the same close path as `checkDataLength` and avoids the Reader's terminate.
  - Release at connection close and at frame completion (`:2550-2553`). Release explicitly: a Cleaner on 128 MiB arrays
    lags until full GC.
- **D4.**
  - Every attacker connection holds exactly 128 MiB; NnProbe and the DataNode hold only small transient frames. The
    largest holder is therefore always an attacker connection, and it must be *closed*, not paused.
  - Attribution must be per connection: all clients share one IP, and auth NONE gives no user.
  - **Expected separation:** under D1 alone a full budget refuses every new frame, including the probe's. D1+4 closes the
    attacker connections and the probe keeps working.
  - Risk: a legitimate large frame (a block report) could become the largest holder.
- **Harness and probe.**
  - Files: `harness/run.sh`, `batch.sh`, `spec-main.txt`, `stall.py` (attacker), `i2/server-i2.diff`.
  - **Probe: `harness/NnProbe.java`** (user `victim`; every 1 s `getFileStatus`, `mkdirs` and `delete`; one
    `epoch seq OK|ERR latency` line per op; it runs *during* the attack, L212).
- **Time.**
  - An OOM run takes about 74 s.
  - Surviving arms hold 300 s, about 6.5 min per run (CA, I1, I2 rows L323-335).
  - **About 4 min for stock × 3 and about 20 min per surviving arm × 3.** 2 GiB NameNode.
- **Risks.**
  - Hard-coded `/mydata/jingsong-oom/C1` and `sudo systemd-run`.
  - The probe connection predates the attack, so refusal of new clients is not measured.
  - At 8 GiB the failure mode differs, so stay at 2 GiB.

#### H3. H-B13 — NodeManager lists and joins every stderr-named file (unprotected accumulation)
- **Case file and labels.**
  - Case file: `experiments/OOM-exp/hadoop/cases/yarn.nodemanager.container-diagnostics-maximum-size--stderr-glob-names-joined-capacity-kept/…md`.
  - Labels: ledger yes, primary P4 (upstream T-), config_only no. Use only the verified T1 part.
- **Holder (heap, confirmed).**
  - For a failed container the launcher thread globs `{*stderr*,*STDERR*}` in the container log dir
    (`ContainerLaunch.java:759`).
  - `RawLocalFileSystem.listStatus` allocates the names array and then one `DeprecatedRawLocalFileStatus` + `Path`/`URI`
    per entry (`:809`), about 3.4 KB each.
  - The names are then joined with no limit (`StringUtils.join:1079 ← handleContainerExitWithFailure:780`).
  - t1-1: OOM on `ContainersLauncher #1` at `listStatus:809`. t1-3: 589,762 statuses in the dump (L552-554).
- **Existing accounting point.**
  - Only the diagnostics length check (`ContainerImpl.java:1097-1102`, 10,000 chars). It counts length, not the array, and
    it is reached only after the listing.
- **Why SIMPLE fails.**
  - The OOM happens in the glob before `addDiagnostics` runs (count 0 in the t1 dumps).
  - Even the retained builder would be charged ≤ 20 KB per container.
- **D1.**
  - Charge in `listStatus` (the names array and each entry) under a thread-local owner set in
    `handleContainerExitWithFailure`, plus the join.
  - Release in a `finally` at the end of `handleContainerExitWithFailure`.
  - A refusal can be an `IOException` from the glob, caught at `ContainerLaunch.java:789`, so the container still exits
    FAILED normally. This is the graceful degradation I3 shows (no OOM 3/3, app FAILED normally, victim OK; L558).
- **D4.**
  - The owner is the failing container (ContainerId → application → user), one launcher thread per container.
  - Legitimate request: the victim's 1-container distributed-shell `echo ok`. It exits 0 and runs no glob, so it is never
    the largest holder.
  - At T1, D1 and D1+4 behave the same.
- **Harness.**
  - `harness/run.sh`, `batch.sh`, `spec-main.txt`.
  - `b13-container.sh` + `mkfiles.py` (attacker: 800k empty files, then exit 1), `summarize.py`, `stw.py`.
- **Probe.** The NM web probe every 1 s (L400) plus a victim check after the attacker app is killed (L375). **To add:**
  repeated victim apps during the attack.
- **Time.**
  - The T1 OOM comes 128–147 s after the failure. Stock runs took 8.5–19 min with 2 GB dumps.
  - No-OOM runs at the same load took 5.3–6.8 min (CA1, I3).
  - **About 45 min for stock × 3 (about 25 min with dumps off) and about 20 min per ledger arm × 3.**
  - Making the 800k files takes 43–99 s per run. 2 GiB NodeManager.
- **Risks.**
  - Where the OOM lands varies: a caught launcher OOM leaves a stuck container, while `Container Monitor` → `halt(-1)`
    kills the NM.
  - Patching hadoop-common touches every daemon.
  - The budget must sit below the roughly 1.25 GB peak of a 200k-file legitimate failure (CA1 L557).
  - Avoid the T7S part (candidate status, noisy, 52–55 min per run).

### 1.3 HBase (HBase 2.6.7, OpenJDK 1.8.0_514, CMS chosen by `bin/hbase`; one node with ZK, HMaster and RS as three JVMs)

**Build.**
- The built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` is on the HBase stage-4 nodes (pc72, pc82, pc85, pc91
  and pc99 as run). This node has the source only.
- Existing patches either rebuilt hbase-server (`mvn -o -pl hbase-server package -DskipTests`, 42–57 s) or swapped classes
  with `javac` + `jar uf`.
- A ledger spanning hbase-common, hbase-client and hbase-server needs a multi-module rebuild.

#### B1. HB-B3 — client-named compressor inflates the request cell block on the event loop (bypass)
- **Case file and labels.**
  - Case file: `experiments/OOM-exp/hbase/cases/CellBlockBuilder.decompress--client-named-compressor-inflates-request-cell-block/…md`.
  - Labels: ledger yes, primary P1 (tested), config_only no.
- **Holder (heap, confirmed).**
  - `CellBlockBuilder.decompress` (`CellBlockBuilder.java:261-305`, buffer at `:298`) inflates into a
    `ByteBufferOutputStream` that starts at 3× the compressed size and doubles via `ByteBuffer.allocate`
    (`ByteBufferOutputStream.java:81, :103`).
  - It runs on the RS Netty event loop before dispatch.
  - At 2 GiB the dump holds c7 = 801,901,056 B (96 % of the heap). The OOM thread `RS-EventLoopGroup-1-7` is in
    `ByteBufferOutputStream.allocate ← CellBlockBuilder.decompress` (L636-638; Summary L16-24).
  - The incoming 2 MB frame sits in pooled direct memory. It is not the holder.
- **Existing accounting points.**
  - `hbase.ipc.max.request.size` checks the compressed frame (`NettyRpcFrameDecoder.java:78`).
  - The call-queue byte cap (1 GiB) uses `buf.limit()`, the compressed size (`ServerRpcConnection.java:537, :581-591`),
    and charges in `CallRunner` after dispatch.
  - The bomb fails before dispatch: `queueSize` 0 in every bomb run. U/K ≈ 1,810× per request; at the default heap
    28.4 GiB is held while `queueSize` ≤ 612 B (L654-661).
- **Why SIMPLE fails.** The existing points see only the compressed frame and the never-dispatched call. A SIMPLE arm
  charges the same quantities and is therefore stock.
- **D1.**
  - Charge in `ByteBufferOutputStream.allocate`/`checkSizeAndGrow` before each allocation. Charging before allocating also
    covers the single 1.5 GiB step at 2 GiB.
  - Release:
    - the old buffer right after the copy;
    - everything on the overflow, refusal or catch path (`ServerRpcConnection.java:625-647`);
    - otherwise at call cleanup.
  - Use explicit release. Under CMS, dead arrays stayed in old gen for a long time (I-def old gen 16–21 GiB), so a
    Cleaner-only release lags.
  - The case's patch (a 256 MiB inflate cap) survived 6/6 and the following control calls were OK (I-2G, I-def rows).
- **D4.**
  - One connection per event loop; attribute to the `ServerRpcConnection` from the decoder. No call object exists yet, so
    `RpcServer.getCurrentCall()` is unset.
  - At the default heap with 32 connections × 4 bombs, refusing the largest connections is meaningful:
    - 4 connections survive (S2-k4);
    - 8 OOM (S2-k8).
  - **This is the HBase load that separates D1 from D1+4.**
  - Legitimate request: `VictimProbe` (user `victim`, put + get of 100 B every 1 s, L403, L614). It is never the largest
    holder.
  - The budget must exceed the about 703–722 MiB that 128 legitimate control frames hold at the default heap (C-def).
- **Harness.**
  - `harness/run.sh` (env HEAP/PAYLOAD/K/R/PATCH), `batch.sh`, `spec-batch{1,2}.txt`.
  - `CellBomb.java` (raw-socket attacker, `--make bomb|ctl`), `VictimProbe.java` (concurrent),
    `intervention-B3.diff`, `sampler.sh`, `summ.py`.
  - PATCH swaps classes into the per-run copy.
- **Time.**
  - 2 GiB: exit at +5.1–5.6 s, about 5 min per run → **about 15 min per arm × 3**.
  - Default heap: OOM at +27–245 s, about 7 min per run → **about 25 min per arm × 3**.
  - Stage 2 took 27 runs in about 2.0 h.
- **Risks.**
  - At 2 GiB this is one huge allocation, so it tests admission rather than gradual accounting; use the default-heap
    multi-connection load for D4.
  - The patch path swaps classes in `hbase-client-2.6.7.jar`.
  - Call-queue-length rejections (C-def) can confound the probe.
  - Hard-coded `/mydata/jingsong-oom-hbase/B3`.

#### B2. HB-B2 — forged `reportRSFatalError` text copied about 8× before eviction (bypass; primary none)
- **Case file and labels.**
  - Case file: `experiments/OOM-exp/hbase/cases/MasterRpcServices.reportRSFatalError--forged-report-text-copied-before-eviction/…md`.
  - Labels: ledger yes, **primary none**, config_only no. I-1 is diagnostic-only under B2.
- **Holder (heap, confirmed).** Handler copies in `MasterRpcServices.reportRSFatalError:619-627` (L180-198):
  - `:621` `getErrorMessage` → `byte[N]` then `char[N]`, cached in the request (2N live);
  - `:623` concat (`StringBuilder` 2N + `msg` 2N);
  - `:624` log4j layout (2N);
  - `:625` `rsFatals.add` → `LogMessage.<init>:102` `getBytes` (`byte[3N]` + `byte[N]`), with eviction only after that
    (`MemoryBoundedLogMessageBuffer.java:52-61`).
  - The JFR census measured 13.000 N allocated and up to 8N live (Summary L16-22). The frame itself, N, is pooled direct.
- **Existing accounting points.**
  - Call queue charges N wire bytes (`ServerRpcConnection.java:537, :581-590`; `CallRunner.java:63-70`, release `:148`).
  - `hbase.ipc.max.request.size` 256 MiB.
  - The `rsFatals` 1 MiB bound, applied after all copies.
- **Why SIMPLE fails (measured).**
  - One call charges 256 MiB, inside the 1 GiB queue cap, and kills a 2 GiB master in 8.1–9.0 s (T-2G 3/3, L518-520).
  - The matched control C-2G sends the same N bytes as 273 calls of 960 KiB and survives 3/3 (L522), so wire-byte totals
    cannot separate attack from control.
  - P-2G puts the per-call boundary between 128 and 192 MiB (L524-525).
- **D1.**
  - Few large synchronous allocations: charge before `:621` (3N), `:623` (4N), `:624` (an estimate of 2N, since the copy
    happens inside log4j) and `:625` (4N).
  - Release transient copies in a `finally` at handler exit.
  - Release `errorText` when `NettyServerCall.sendResponseIfReady` nulls `param` (`NettyServerCall.java:56`), with a
    Cleaner as backstop.
  - Not charged unless hooked: the `TaskMonitor` chore copy (`MonitoredRPCHandlerImpl.generateCallInfoMap:253`).
- **D4.**
  - The bytes belong to the call's `ServerRpcConnection` (the attacker's `NettyRpcClient`, 1 or 4 connections).
  - **The attacker uses the master's RS-facing `RegionServerStatusService` (port 16000, priority handlers), shared with the
    real RS heartbeats.** Refusing the real RS's connection could cause region-server loss, so attribute per connection and
    never by IP (everything is on localhost).
  - Legitimate requests:
    - `VictimProbe` (`getClusterMetrics(LIVE_SERVERS)` every 1 s on 16000, L333, L470);
    - the RS's KB-sized reports.
  - At 2 GiB with one call, D1 and D1+4 coincide. To separate them, use the A1 4-connection load at 4–6 GiB (B4c).
- **Harness.**
  - `harness/run.sh`, `batch.sh`, `spec-1..6.txt`.
  - `RsFatalBomb.java` (attacker), `VictimProbe.java` (concurrent; `epoch OK|ERR` lines), `MetaReady.java`.
  - `build-i1.sh` + `I-1.diff`: a `javac` + `jar uf` template with no Maven.
  - `run.sh` uses `experiments/measure-lib/jvm.py` from the repo (read-only use).
- **Time.**
  - T-2G ×3 took about 3.3 min; C-2G and I-1 ×3 about 6 min each.
  - **About 25 min for 4 arms at 2 GiB; about 1.5 h for 4 arms with the B4c 6 GiB multi-connection load.**
- **Risks.**
  - log4j and chore copies are not charged.
  - The K poll is cached for about 10 s.
  - The 4-connection load causes 1–6 probe timeouts per run even without OOM.
  - Hard-coded `/mydata/jingsong-oom-hbase/B2`.

#### B3. HB-S8 — each lightly written store pins an uncounted 2 MiB MSLAB chunk (combo: multiplicity + accounting omission)
- **Case file and labels.**
  - Case file: `experiments/OOM-exp/hbase/cases/MemStoreLABImpl.getOrMakeChunk--each-lightly-written-store-pins-an-uncounted-2MiB-chunk/…md`.
  - Labels: ledger yes, primary P1 (tested), config_only no.
- **Holder (heap, confirmed).**
  - `MemStoreLABImpl.getOrMakeChunk` (`MemStoreLABImpl.java:319-347`, getChunk `:335`) → `ChunkCreator.java:177-209` →
    `OnheapChunk` `ByteBuffer.allocate(2,097,152)` (L26-30).
  - Off-heap memstore is 0 by default.
  - At OOM, 98–99 % of the used heap is `byte[2,097,152]` (L17-20).
- **Existing accounting point.** `RegionServerAccounting` via `Segment` charges about 128 B per cell, never the chunk
  (L22-24).
- **Why SIMPLE fails (measured).** K ≤ 1.34 MB = 0.17 % of C while U/C = 2.44 at 2 GiB (L682-684).
- **D1.**
  - Charge the chunk at `getOrMakeChunk` after `chunks.add`.
  - Release at flush: `MemStoreLABImpl.close` → `recycleChunks` → `ChunkCreator.putbackChunks`.
  - Pool decision needed: pooled chunks stay allocated (maxCount about 356 at 2 GiB).
  - The case's I2 patch charged each chunk into the existing limit. The stock flusher then flushed about 277 regions;
    every store was acked, about 10× slower, and the victim was never refused (L720-728).
  - A D1 budget that *refuses* instead of flushing would fail Puts. **D1 should request a flush of the largest holder's
    regions on budget pressure.**
- **D4.**
  - Chunks are owned by stores and outlive the connection. Attribute at charge time via `RpcServer.getCurrentCall()`
    (the handler thread runs `HRegion.batchMutate → getOrMakeChunk`), i.e. to user `tenant` or table `trickle`.
  - "Refuse the largest holder" can only block that tenant's new writes; reclaiming needs a flush of its regions.
  - Legitimate request: `S8Victim` (user `victim`, one Get every 200 ms, 5 s timeout, L359). It allocates no chunks.
- **Harness.**
  - `harness/run.sh`, `batch.sh`, `spec-*.txt`.
  - `S8Setup.java` (pre-split R regions × 3 families), `S8Write.java` (attacker), `S8Victim.java` (concurrent probe),
    `S8-I2-charge-chunk.diff`, `sampler.py`, `flushes.py`.
- **Time.**
  - 2 GiB, R = 400: write about 11 s to OOM.
  - Survivors were watched for a 20-min window.
  - **About 10–15 min per dying arm × 3; about 70 min per surviving arm × 3 with the 20-min window (about 25 min with a
    5-min window).**
- **Risks.**
  - A long survival window is needed.
  - Pool retention makes "release" ambiguous.
  - D1+4 cannot free memory without a flush hook.
  - Prior art: HBASE-21436 is wontfix / by design.

## 2. Reserves (4)

| # | Group | Why reserve | Key evidence |
|---|---|---|---|
| R1 | **HB-B4** (HBase bypass: 30× protobuf parse) | Strongest SIMPLE-fails case. However, real D1 needs a hook inside shaded/generated protobuf parsing (hbase-protocol-shaded or hbase-thirdparty rebuild) across about 10⁸ tiny objects; an hbase-server-only hook can only pre-charge an estimate, which is the case's I1 arm. | K ≤ 187 B vs 1.9 GB held (T-2G rows L644-646); matched C1 (same 128 MB as one value) survives 3/3 (L649); probe `observer.rb` (JRuby, concurrent); exit +54–181 s; about 1 h for 4 arms |
| R2 | **C-R13** (Cassandra bypass: v5 tiny-value batch decode expansion) | **No legitimate probe**: every response in every arm is `Batch too large` (L483-487); aarch64 only; D1 must charge about 2.86 M tiny values per request (batch the charges). | Wire charge at `CQLMessageHandler.java:605` (L127-129); holder `CBUtil.java:480` (L137); K 206 MB ≤ C while heap about 10× (L22-26); P2 OOM +23–25 s (L494-500); Cp2 control survives at identical K (L495-501) |
| R3 | **H-C7** (Hadoop convergence: xattr bytes outside counts and quotas) | Counted ≈ held (U/C 1.006), so SIMPLE ≈ D1; useful mainly for release correctness (snapshots, recursive delete, restart); tier T rests on one run (I2-1) | Holder `XAttrFeature` values (`XAttrFeature.java:47-67`); per-xattr and per-inode checks hold; quotas count 0; concurrent `NnProbe` with a 10-B `setXAttr`; about 2–2.5 h for 4 arms |
| R4 | **C-C6** (Cassandra convergence/mixed: 1 MiB slab region per written table; primary none, config_only yes) | SIMPLE clearly fails (pool charged 1.49 KiB per 1 MiB region; K 0.16 C, L557-561). But the holder is mixed (about 0.9 GiB of per-table schema heap is outside D1), refusal without a flush is permanent, and D4 frees nothing. | `SlabAllocator.java:139` (heap `ByteBuffer.allocate`); about 5 min per lifetime, 1 node (pc91); templates may be lost after the pc91 outage |

**Considered and not chosen.**
- **C-S2.** It needs 3–4 nodes plus a controller, its behaviour depends on platform (x86 equal-heap survived 1/1), and
  SIMPLE may already win if the native in-flight release is moved to the end of the local apply.
- **C-U7.** It is deterministic, but D1 alone already stops it, so D1+4 adds nothing. It has no probe and is aarch64-only.
- **HB-B6.** The existing `addSize` counter counts the real bytes and only its check is version-gated, so SIMPLE would
  likely succeed. It would make a **positive control for SIMPLE** if one is wanted. Its first 118 MiB is pooled direct.
- **Flagged off-heap, not chosen:** HB-U5 (direct `ChannelOutboundBuffer`), C-C1, C-C2, C-C7, C-U13, C-R1-V, C-B9,
  C-B13.

## 3. How the set meets the criteria

1. **ledger = yes:** all 9 proposed cases and all 4 reserves.
2. **Mechanisms.**
   - Bypass: C-B19, HB-B3, HB-B2.
   - Convergence: C-C10, H-C1, HB-S8 (multiplicity + omission).
   - Unprotected accumulation: C-U3, H-B13.
   - Bypass with an accounting omission: H-B8.
3. **SIMPLE fails while D1 succeeds — 7 cases:** C-B19, C-U3, C-C10, H-B13, HB-B3, HB-B2, HB-S8.
   - Measured in the case's own runs:
     - C-B19 I1 (correct quantity at the existing point) still OOMs 2/3;
     - C-U3 arm P (the read-size threshold on) OOMs 3/3;
     - HB-S8 K = 0.17 % of C;
     - HB-B2 one call at 256 MiB, inside the 1 GiB queue cap, kills the master.
   - **H-B8 depends on how SIMPLE is defined:** it fails at the existing 24-B charge but equals D1 if SIMPLE may fix the
     quantity.
   - **H-C1 is the deliberate D4 case:** SIMPLE ≈ D1, and D1+4 should beat D1 on probe success.
4. **No recorded code fix:** C-U3 and C-C10 (primary none, config_only yes) and HB-B2 (primary none).
5. **Heap holders:** every proposed holder is on the Java heap. Small direct parts that are not the holder:
   - request frames in HB-B3 and HB-B2;
   - partial frames in C-B19.
6. **Harness and build.**
   - Cassandra cases are single-node with short runs; a source `ant jar` is needed.
   - Hadoop and HBase use the existing stage-4 builds plus one-module rebuilds.
   - All harnesses hard-code their `/mydata/...` work dirs and node names; these need editing, not rewriting.
7. **Probe running during the attack.**
   - Exists: H-C1 (`NnProbe`), HB-B3 (`VictimProbe`), HB-B2 (`VictimProbe`), HB-S8 (`S8Victim`).
   - Partial: H-B13 (NM web liveness during, victim app after), H-B8 (liveness during, victim jobs after), C-B19
     (one-shot count(*) before).
   - **Missing:** C-U3 and C-C10. For C10 a second `C10Load` in M mode is ready-made.

## 4. Summary table

Node time is for 3 runs per arm, from the case's own run records. "Ledger arm" is a surviving arm.

| # | System | Group | Mechanism | Holder (heap) | Existing point → SIMPLE | D1 charge / release | D4 owner; legit request | Probe during attack | Node time per arm (×3) | JDK |
|---|---|---|---|---|---|---|---|---|---|---|
| C1 | Cassandra | C-B19 | bypass (mischarge + ordering) | `Compressor.java:184` heapBuffer(declared len) | `PreV5Handlers.java:153` charges compressed → **fails** (I1 measured: OOM 2/3 at drain) | before `:184` / `Envelope.release()` `PreV5Handlers.java:105` | channel / small uncompressed SELECT | **add** (count(*) only pre-flood) | ≈ 8–10 min | 11.0.33 |
| C2 | Cassandra | C-U3 | unprotected accumulation (none, cfg-only) | `UnfilteredSerializer.java:680-688` cells | read-size threshold after build → **fails** (arm P 3/3 OOM) | per cell / end of `LocalReadRunnable` + Cleaner | read's connection (tie) / small read | **add** | ≈ 15–20 min (+ golden load once) | 11.0.33 |
| C3 | Cassandra | C-C10 | convergence (none, cfg-only) | `ReadResponse.java:338`, `:197-203` | internode reserve released at callback; locals never charged → **fails** | per response (region-rounded) / iterator close | query's connection / control M query | **add** (C10Load M) | ≈ 16 min | 11.0.33 |
| H1 | Hadoop | H-B8 | bypass (omission) | `IndexCache.java:102-130` entry | `IndexCache.java:132` 24 B per entry → **fails** (K 6.0 MB at OOM), unless SIMPLE fixes the quantity (= I1) | insert / FIFO eviction | job, not connection / victim fetch | partial (after) | ≈ 20–25 min stock, ≈ 60 min surviving | 1.8.0_514 |
| H2 | Hadoop | H-C1 | convergence | `Server.java:2544` 128 MiB per connection | per-frame `checkDataLength` → SIMPLE ≈ D1 (D4 test) | `:2544` / close and frame done | connection (close it) / `NnProbe` | **yes** | ≈ 4 min stock, ≈ 20 min surviving | 1.8.0_514 |
| H3 | Hadoop | H-B13 | unprotected accumulation | `RawLocalFileSystem.listStatus:809` + join `:780` | diagnostics length check, reached after the listing → **fails** | listStatus under a thread-local owner / finally in `handleContainerExitWithFailure` | container → app → user / exit-0 dshell | partial (NM web) | ≈ 25–45 min stock, ≈ 20 min ledger | 1.8.0_514 |
| B1 | HBase | HB-B3 | bypass | `ByteBufferOutputStream.java:81,103` via `CellBlockBuilder.java:298` | compressed frame / queue 0 B → **fails** | before each grow / copy, catch, cleanup | `ServerRpcConnection` / put+get 100 B | **yes** | ≈ 15 min (2 GiB), ≈ 25 min (default heap) | 1.8.0_514 |
| B2 | HBase | HB-B2 | bypass (none) | `MasterRpcServices.java:621-625` copies | call queue N wire bytes → **fails** (256 MiB < 1 GiB cap kills master) | per copy / finally + param null | connection (not the RS's) / `getClusterMetrics` | **yes** | ≈ 6 min (2 GiB); ≈ 25 min (6 GiB, 4 connections) | 1.8.0_514 |
| B3 | HBase | HB-S8 | combo (multiplicity + omission) | `MemStoreLABImpl.java:335` → `OnheapChunk` 2 MiB | RegionServerAccounting about 128 B per cell → **fails** (K 0.17 % C) | `getOrMakeChunk` / flush `putbackChunks` | current call's user/table at charge / Get every 200 ms | **yes** | ≈ 15 min dying, ≈ 25–70 min surviving | 1.8.0_514 |

**Rough total for 9 cases × 4 arms × 3 runs: about 15–25 node-hours.** This excludes builds, data loads and the
probe-writing work. The total drops if survivor holds are cut to 5 minutes.

## 5. Assumptions I could not verify

1. **System source lines.** All system `file:line` citations are copied from the case files. Most were not re-checked
   against `systems/*/source` in this pass; helper agents spot-checked some Cassandra and HBase lines.
2. **Node availability and builds.**
   - Which nodes still have `/mydata/s4/cassandra-base`, `/mydata/jingsong-s4/hadoop-base` and
     `/mydata/jingsong-s4-hbase/hbase-2.6.7`.
   - Whether case data and templates survived: C-U3 golden data on pc99, C-C10 data on pc91, C-C6 templates after the
     pc91 outage.
   - The stage-2 nodes (pc91, pc82, pc72, pc75, pc99, pc85, ms0604, ms0625) differ from those in the CLAUDE.md stage-4
     environment (pc41, pc39, pc29).
3. **Architecture.** C-B19 (and the reserves C-R13, C-U7) ran only on aarch64 m400 nodes. The x86 reproducibility of
   their timings is untested.
4. **SIMPLE outcomes are predictions**, except where a case already ran a SIMPLE-shaped arm (C-B19 I1, C-U3 P,
   HB-S8 / HB-B2 K readings). In particular:
   - for H-B8 and H-C1, SIMPLE ≈ D1 depending on whether a fixed-quantity or length check counts as an "existing
     accounting point";
   - for HB-B6, SIMPLE is predicted to succeed.
5. **D1 always succeeding is an assumption.** It rests on each case's tested intervention, which bounds the same holder.
   Those interventions are caps or recharges, not a node-wide ledger with Cleaner release. Cleaner lag under CMS (HBase)
   and Parallel GC (Hadoop) may make the budget look full after release.
6. **D4 separation needs multi-connection loads** that the frozen workloads lack in C-B19 (single IP, 4 connections),
   HB-B2 (1 connection at 2 GiB) and HB-B3 (1 bomb at 2 GiB). The proposed loads (B4c, the default-heap 32-connection
   load, H-C1 as is) come from case side arms, not from the main frozen arms.
7. **Probes for C-U3 and C-C10 (and in-attack probes for C-B19, H-B8, H-B13) must be written.** Their effect on timing
   is unknown. C-C10's `run-arm.sh` currently writes into the repository and must be repointed.
8. **Node-time figures** are taken from the cases' batch logs as reported by helper agents. For C-U3, C-C10, H-C1, HB-B3
   and HB-S8 I cross-checked them against the run tables; for H-B8 and H-B13 I did not open the batch logs.
9. **The labels themselves** (`ledger`, `primary`, `config_only`) are taken from `labels.jsonl` as given. Agreement
   (κ) and owner rulings on disagreements are in `coverage.md`; I did not re-adjudicate any of them.
