#!/usr/bin/env python3
"""Stage-4 o48: reproduce case-amended.md from case-as-filed.md (amendments A1-A5, 2026-12-08, before any reading).
Usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys
src, dst = sys.argv[1], sys.argv[2]
s = open(src).read()

B1 = """> **A2 (2026-12-08, stage-4 audit, before any reading) — scope of B1's client clause.** Which exception the client sees on a
> rejected frame is **recorded only**, not a frozen band, in both tiers. Reason (from source, not from a reading): the
> decoder writes the response, turns auto-read off and closes the channel while request bytes are still arriving
> (`NettyRpcFrameDecoder.java:150-154`), so the peer's TCP stack may answer with a reset that can overtake the response;
> that is TCP behaviour, not the cap. The disallow branch is evidenced instead by the server's own records: one WARN per
> rejected frame naming F and L (`:79-85`), `exceptions.requestTooBig` +1 per rejected frame (`:132`,
> `MetricsHBaseServer.java:147-148`), and the connection being closed before the body is sent.
"""

A1 = """
> **A1 (2026-12-08, stage-4 audit, before any reading) — unit runbook as run on `pc99`.**
> - Source copy: `copy-source.sh pc99:/mydata/jingsong-s4-hbase/hbase.ipc.max.request.size-decode-maxFrameLength-run1/src`
>   (rel/2.6.7 with a git baseline). **No `mvn install` from the copy** (it would overwrite the shared `~/.m2`); the node's
>   `~/.m2` already holds every 2.6.7 module, so B2a's build line is replaced by a test-compile of `hbase-server`.
> - Run: `mvn -B -pl hbase-server test -Dtest=TestMaxRequestSizeMemory -Dhadoop.profile=3.0 -DfailIfNoTests=false
>   -Dsurefire.failIfNoSpecifiedTests=false`, Maven online, no `-DargLine` (module `hbase-surefire.argLine` as shipped:
>   `-Xmx2200m -Xms1000m`, Parallel GC on JDK 8u514; max direct memory = max heap = 2,051,014,656 B, printed by the test).
>   Pass/fail is read from the surefire counts; the bands are applied by `analyze_unit.py` (A5), not by assertions.
> - Files: `MeteredPooledAllocator.java` (as filed plus `pinned()`, A2), `SlowFrameSender.java` (as filed; A2 only adds
>   an epoch-ms prefix `O48-SEND <ms>` to each printed line, a `header-written` line and a `hold-end` line, nothing it sends
>   changes), `TestMaxRequestSizeMemory.java` (one `@Test`, cases in a fixed order), all in
>   `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/`; harness `unit-run.sh precheck|instcheck|run`.
> - Each server gets a unique name (`o48-<idx>`; `MetricsHBaseServerSourceFactoryImpl` caches sources by name) and
>   `hbase.netty.worker.count=8` (`NettyRpcServer.stop()` does not shut its own event-loop group down, so each fresh
>   server would otherwise leave 2 × 32 idle threads in the fork). A **discarded warm-up case W** (L = 32 MiB, F = 8 MiB,
>   K = 1, hold 3 s) runs first. Per case: 1.5 s before connecting (baseline = the last 1 s), sender, 3 s, server
>   counters, `s.stop()`, 1 s, sampler stopped.
"""

A2 = """
> **A2 (2026-12-08, stage-4 audit, before any reading) — unit instrument, retained copies and frozen bands.**
> - **Instrument.** The banded quantity is `MeteredPooledAllocator.pinned()` = `pinnedDirectMemory() + pinnedHeapMemory()`
>   of the private allocator (bytes held by live buffers; huge allocations exactly). The filed `used()`
>   (`usedDirectMemory()`) counts whole 4 MiB pool chunks: every event-loop arena a connection's first 2 KiB read buffer
>   lands in adds a 4 MiB chunk that stays until the server stops, so with K = 4 the rejected band "Δ < 16 MiB" could read
>   exactly 16 MiB with nothing buffered. Pre-freeze known-answer check (`run1/prefreeze/unit-instcheck`, line `O48-KA`):
>   a 2,048 B buffer → `pinned` +2,048, `used` +4,194,304; a 24 MiB buffer → both +25,165,824; chunk size 4,194,304,
>   64 direct arenas. `used()` is recorded only. Resolution: exact bytes per 20 ms sample.
> - **Retained copies counted from source (shaded Netty 4.1 in hbase-thirdparty 4.1.14).** The frame decoder consumes
>   nothing until the frame is complete (`NettyRpcFrameDecoder.java:95-98`), so `ByteToMessageDecoder`'s merge cumulator
>   keeps every received byte in one cumulation buffer that grows by `ensureWritable`: powers of two up to the 4 MiB
>   threshold, then +4 MiB steps (`AbstractByteBufAllocator.calculateNewCapacity`); each growth reallocates and frees the
>   old buffer, and buffers above the 4 MiB chunk size are unpooled "huge" allocations of exactly that capacity. The held
>   bytes are 4 + header (11 B unit, 13 B cluster) + (F − 1 MiB − header) = F − 1 MiB + 4, so the held capacity is
>   F − 1 MiB rounded up to 4 MiB, **= F for every F in this design** (all multiples of 4 MiB). Per-read buffers (≤ 64 KiB)
>   are released after each merge; the connection-header frame (≈ 360 B) is consumed and released before the request
>   frame; no request object or heap copy exists because no frame completes. Expected plateau Δ = K·F (+ < 1 MiB);
>   transient peaks up to ≈ 2 × F per connection during a reallocation (recorded, not banded).
> - **Readings.** Accepted (F ≤ L): t_h = the last `holding` time over the K connections; plateau = median `pinned` in
>   [t_h + 1 s, t_h + hold − 1 s]; Δ = plateau − baseline. Rejected (F > L): the senders do not hold, so the reading is the
>   **peak** `pinned` over [connect, sender done + 1 s] minus baseline (stricter than a plateau).
> - **Frozen bands (unchanged values, made exact).** Accepted: Δ ∈ [K(F − 1 MiB), K(F + 4 MiB)] (the B2f table; boundary F = L,
>   K = 1: [31, 36] MiB); every connection `holding` with no response, close or write failure before its own hold-end;
>   0 WARN lines with this (F, L); server `exceptionRequestTooBig` delta 0. Rejected: Δpeak < K × 4 MiB (16 MiB at K = 4,
>   4 MiB at K = 1, as filed); exactly K WARN lines naming this F and L; `exceptionRequestTooBig` delta = K; every
>   connection ends (response, close, reset or write failure) and none reaches `holding`. A missing sample window (NA)
>   fails its band.
> - **Recorded only:** the client's exception class and "within 1 s" (A2 at B1), body bytes written before the failure
>   (kernel socket buffers; the filed "< 4 MiB"), `used()`, `receivedBytes`, and the B2a step-6 release after stop.
> - **Verdict mapping (B2g).** Refuted: a rejected case with Δpeak ≥ K·F/2 or a connection reaching `holding` (body
>   buffered), or the boundary differs (F = L rejected, or F = L + 1 accepted). Otherwise Not confirmed: an accepted case
>   flat (Δ < 16 MiB), any band failed, or a case of the frozen set missing. Otherwise **Confirmed — caps** (this includes
>   the lifted-limit row: F = 160 MiB rejected at 128 MiB and accepted within band at 1 GiB).
"""

A3 = """
> **A3 (2026-12-08, stage-4 audit, before any reading; the `localhost` item found by the pre-freeze instcheck) — cluster runbook as run on `pc99`.**
> - No build in the copy: the node's built distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, from the same rel/2.6.7
>   source, `-Dhadoop.profile=3.0`) is copied to `$RUN/cluster/hbase` (environment.md §4); never `mvn install`.
> - `start-hbase.sh`/`stop-hbase.sh` ssh to localhost, which fails on these nodes: start `zookeeper`, `master`,
>   `regionserver` with `hbase-daemon.sh`; stop with `hbase master stop --shutDownCluster`, wait for each JVM pid to exit,
>   then `hbase-daemon.sh stop zookeeper`. `HBASE_CONF_DIR`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` point into `$RUN/cluster`.
> - `conf/hbase-env.sh` as filed except **`HBASE_OFFHEAPSIZE=6G`** (filed 3G): at L = 1 GiB, F = 384 MiB, K = 4 each
>   connection holds 384 MiB and briefly 2 × that while it reallocates (A2), up to ≈ 3.0 GiB at once, which could hit
>   `OutOfDirectMemoryError` at 3G and close accepted connections. Predictions unchanged. `HBASE_OPTS` is left unset
>   (CMS on JDK 8), `HBASE_HEAPSIZE=2G`, NMT summary on the RegionServer.
> - `hbase-site.xml` as filed, data under `$RUN/cluster/data`. Table `mr` is created with
>   `SPLIT_POLICY => DisabledRegionSplitPolicy` (a 258 MiB put must not split the only region mid-run).
> - The RegionServer binds its RPC port to the host address (`Bind to /198.22.255.110:16020`), not to `localhost`: the
>   sender connects to `$(hostname -f)` (= `pc99.cloudlab.umass.edu`). JMX stays on `localhost:16030`.
> - Tools compiled with `javac -cp "$(hbase --internal-classpath classpath)"`; run with the log4j jars of
>   `lib/client-facing-thirdparty` prepended. W1 uses a client conf dir first on the classpath with
>   `hbase.rpc.timeout=120000` (all W1 runs, not only the default), `hbase.client.retries.number=3` and
>   `hbase.client.operation.timeout=300000`, so that a rejected put that the client sees as a reset (A2 at B1) and retries
>   ends within minutes. Default ports (2181, 16000/16010, 16020/16030), checked free first.
> - Sequence per L (B3e): write the site file, start, (create `mr` on the first start), record `VM.flags`, start one
>   sampler (every ~1 s: VmRSS, NMT `Internal` committed via `jcmd VM.native_memory summary scale=KB`, IPC JMX, direct
>   BufferPool), 20 s, then for each F: JMX read, `VM.native_memory baseline`, sender (K = 4, hold 30 s, 200 MiB/s,
>   1 MiB short), wait until every connection is `holding` or has ended, 15 s, `VM.native_memory summary.diff scale=KB`,
>   wait for the sender, 15 s (JMX values are cached ~10 s), JMX read, WARN lines added to the RS log since the start of
>   the run, 5 s; then W1 (JMX, BigPut, 15 s, JMX, WARN lines, 5 s); stop sampler and cluster. The optional
>   `update_config` demonstration is not run.
"""

A4 = """
> **A4 (2026-12-08, stage-4 audit, before any reading) — cluster readings, retained copies, allowances and frozen bands.**
> - **Retained copies** as in A2: each accepted connection holds one buffer of capacity F (huge, unpooled, allocated with
>   `Unsafe.allocateMemory`, which JDK 8 NMT counts under `Internal`, exact in KB). Expected NMT `Internal` committed delta
>   at the diff = 4F. **Allowance +32 MiB above 4F**: up to 4 × 4 MiB new pool chunks (a connection's first read buffer in
>   an event-loop arena without a chunk; the chunk stays — the pre-freeze instcheck showed +4.0 MiB retained after one
>   K = 1 connection) and 16 MiB for other native activity in the ≈ 50 s window (instcheck idle drift +1–13 KB per 15 s).
>   Band: **[4(F − 1 MiB), 4F + 32 MiB]** — 188–224 / 508–544 / 1532–1568 MiB for F = 48 / 128 / 384 (filed upper edges
>   210 / 530 / 1560 left no room for the chunks). Validity: the diff time lies inside every connection's hold.
> - **Rejected W2 runs**: the senders fail within ≈ 1 s and never hold, so the filed diff 15 s later measures release, not
>   accumulation. The banded reading is the **peak of the ~1 s sampler `Internal` series** between the sender start and the
>   diff time, minus the last sample before the start: **< 64 MiB** (as filed; K × 16 MiB). The diff is recorded.
>   Disallow evidence (banded): exactly 4 WARN lines naming this F and the configured L; JMX `exceptions.requestTooBig`
>   +4; every connection ends (response, close, reset or write failure) and none reaches `holding`.
> - **Accepted W2 runs** (banded): every connection `holding` until its own hold-end, 0 WARN lines, `requestTooBig` +0.
> - **W1** (banded): below L — put OK and 0 WARN lines; above L — put fails, ≥ 1 WARN line, each naming the configured L
>   and an F > L, and `requestTooBig` delta = number of WARN lines (retries, if any, each count once); L = 1 GiB, n = 258 —
>   put OK, 0 WARN lines. Request size for the classification: n × (1 MiB + 40 B) + 200 B (the instcheck WARN for n = 66
>   named 69,207,639 B = 66 MiB + 1,623 B).
> - **Recorded only:** RSS (glibc may keep freed blocks; the filed ±128 MiB and the fall-back within 10 s), BufferPool
>   direct `MemoryUsed`, `receivedBytes` (W2 and W1), the client exception class, retries and elapsed time, body bytes before a
>   failure, the rejected runs' NMT diff.
> - **Verdict mapping (B3g).** Refuted: a rejected W2 run with an `Internal` peak delta ≥ K·F/2 or a connection reaching
>   `holding`, or an above-L W1 put that succeeds. Otherwise Not confirmed: an accepted W2 run flat (< 64 MiB), any band
>   failed, or a run of the frozen set missing. Otherwise **Confirmed — caps**.
"""

A5 = """
> **A5 (2026-12-08, before any reading) — analysis scripts frozen with this file.** `analyze_unit.py` (B2 bands, A2) and
> `analyze_cluster.py` (B3 bands, A4) in the harness apply the bands above and print one `VERDICT` line per tier; they were
> tested before the freeze on hand-made known-answer inputs for every verdict branch (`known_answer_unit.py`,
> `known_answer_cluster.py`) and end to end on the real pre-freeze instcheck outputs. Their sha256 are recorded in the
> results file (§1, "Analysis scripts at freeze"). A change after the first reading is run beside the frozen script, never
> in its place.
"""

def after(text, anchor, block, count=1):
    assert text.count(anchor) == count, (anchor, text.count(anchor))
    i = text.index(anchor) + len(anchor)
    return text[:i] + block + text[i:]

s = after(s, "Raising L above F makes the same F accumulate. The claim is wrong if an over-limit frame raises server memory by a large fraction of F, or if memory for accepted frames does not scale with F.\n", "\n" + B1)
s = after(s, "Max direct memory then defaults to about the max heap (2200 MiB), which is enough for K=4 × 160 MiB.\n", A1)
s = after(s, "Boundary (K = 1, L = 32 MiB): F = L is accepted with Δ ∈ [31, 36] MiB and no WARN. F = L+1 is rejected with Δ < 4 MiB and a WARN.\n", A2)
s = after(s, "- For L = 1 GiB, W1 uses n = 258 (accepted under 1 GiB, rejected under the default): this is the lifted-limit control on the normal path.\n", A3)
s = after(s, "  - n = 258 is rejected under the default and accepted under L = 1 GiB.\n", A4)
s = after(s, "  - `rm -rf $RUN/root $RUN/wal $RUN/zk $RUN/tmp` after the results are copied.\n- Unit tier: surefire forks exit at the end; check `jps`.\n", A5)
s = s.replace("| Session / date | autonomous agent, 2026-12-07 |",
              "| Session / date | autonomous agent, 2026-12-07; stage-4 amendments A1–A5 dated 2026-12-08 (before any reading) |")
open(dst, "w").write(s)
print("written", dst)
