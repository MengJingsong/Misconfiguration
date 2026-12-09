#!/usr/bin/env python3
"""Reproduces case-amended.md (before the freeze) from case-as-filed.md by inserting the dated stage-4 amendments
A1-A5 next to the text they change. Usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys

src, dst = sys.argv[1], sys.argv[2]
s = open(src).read()
D = "2026-12-08"


def before(anchor, text):
    global s
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, text + anchor)


def after(anchor, text):
    global s
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, anchor + text)


after("| Session / date | autonomous agent, 2026-12-07 |",
      "\n| Stage-4 amendments | A1–A5, %s (stage-4 audit, order 56, before any reading of the run values; the file was "
      "frozen after them, sha256 in the results file). They change runbook steps, instruments and band edges for "
      "reasons traced in the source; B1's claim is unchanged. |" % D)

after("The claim is wrong if server memory grows with the body of an over-limit frame, or if a frame larger than the limit is accepted.\n",
      "\n> **A2/A4 (%s), what counts as disallow evidence.** The server's WARN line (both operands), together with the "
      "request not being accepted (a raw-sender reply that is not `OK`; an HBase client put that fails), is the direct "
      "evidence that the disallow branch fired. The *text* the raw sender reads back is recorded only: the server writes "
      "`RequestTooBigException`, turns auto-read off and closes while request bytes are still arriving, so a TCP reset "
      "can overtake the response (`NettyRpcFrameDecoder.java:150-154`). How far the sender's writes get before they stop "
      "(`WRITE_STOPPED after n`) is also recorded only: it measures the kernel socket buffers between the two ends "
      "(several MiB on loopback), not server memory.\n" % D)

before("**B2b. Knobs.**",
       "> **A1 (%s), unit runbook on the stage-4 nodes.** (1) Source copy: `copy-source.sh pc72:<run>/src` from the "
       "session node (the repository's pinned rel/2.6.7 source with a git baseline), not `rsync ~/hbase-2.6.7`. "
       "(2) **No `mvn install` from the case copy** (the shared `~/.m2` already holds every 2.6.7 module from the node's "
       "full build; an install would overwrite it): copy the two probe files, `mvn -B -pl hbase-server test-compile "
       "-Dhadoop.profile=3.0`, then run `mvn -B -pl hbase-server test -Dtest=TestO56MaxRequestSize -Dhadoop.profile=3.0 "
       "-Do56.limits=4,16,64 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false` (Maven online; module argLine "
       "as shipped, `-Xmx2200m`, no `-DargLine`). Readings are taken from the surefire counts (Tests run / Failures / "
       "Errors) and the `-output.txt`, not from Maven's exit code. (3) The optional SimpleRpcServer sub-arm (B2b, B2f last "
       "row, B2e step 5) is **not run**: B1's claim is about the default Netty server, and its instrument (heap used right "
       "after `System.gc()`) counts TLAB/eden the reading thread holds, so its band could not be read reliably. "
       "(4) Script: `harness/unit/unit-run.sh` (precheck = copy + test-compile; instcheck = `-Do56.limits=8`, a limit not "
       "in the run; run = the command above).\n\n" % D)

before("**B2e. Procedure.**",
       "> **A2 (%s), unit instrument and retained copies.** `used()` = `UnpooledByteBufAllocator.DEFAULT.metric()` heap + "
       "direct counts the **capacity** of every live buffer from that allocator, exactly (resolution 1 byte; no pool, no "
       "chunks); an instrument known-answer line (`O56 KA`: a 1 MiB buffer moves it by exactly 1048576 and back to 0) runs "
       "first. Every copy of the measured bytes on the path, from source: (i) one cumulation buffer per held connection "
       "(`ByteToMessageDecoder` MERGE_CUMULATOR; the first read buffer becomes the cumulation and later reads are written "
       "into it); (ii) its capacity grows by `AbstractByteBufAllocator.calculateNewCapacity`: powers of two up to 4 MiB, "
       "then `floor(n / 4 MiB) * 4 MiB + 4 MiB`, so a connection holding `M + 3` bytes (S-under, K4: 4-byte prefix + "
       "`M − 1`) has capacity **exactly M + 4 MiB** for every M here (4, 16, 64 MiB are multiples of 4 MiB); (iii) the "
       "no-cleaner unpooled direct buffer grows by `Unsafe.reallocateMemory` and the metric moves by the capacity "
       "difference only, so there is no counted old + new copy (peak = stable); (iv) the read buffer (≤ 64 KiB) is released "
       "after each merge; (v) nothing is decoded for an incomplete frame (no request object, no param copy). So S-under "
       "Δ_stable = M + 4 MiB, K4 = 4M + 16 MiB, S-over ≤ one read buffer. Allowance: the filed edge `+ 256 KiB` per "
       "connection covers one unreleased read buffer; no JVM noise enters this instrument (nothing else in the fork uses "
       "the unpooled allocator: the client is a plain socket and responses are wrapped heap buffers). Harness additions "
       "(no change to the procedure): a unique server name per limit (`o56-<MiB>`), the `O56 KA`, `O56 LIMITS`, "
       "`O56 SERVER` lines and an `O56 ARM-START` marker per arm, so each WARN line is attributed to its arm "
       "(`harness/unit/TestO56MaxRequestSize.java`).\n\n" % D)

before("**B2g. Readings.**",
       "> **A2 (%s), frozen unit bands (the table above, restated; per M ∈ {4, 16, 64} MiB).** S-under: "
       "`M ≤ Δ_stable ≤ M + 4 MiB + 256 KiB`, `Δ_peak ≤ 2M + 8 MiB`, reply `none`. S-over: `Δ_peak < 1 MiB`, "
       "`Δ_stable < 256 KiB`, reply not `OK…`, exactly one WARN naming `M + 1` and `max allowed M`. F-eq: reply "
       "`OK callId=1`. F-over: reply not `OK…`, exactly one WARN naming `M + 1` and `M`. K4: "
       "`4M ≤ Δ_stable ≤ 4(M + 4 MiB + 256 KiB)`. Release (B2h): `|Δ after close| ≤ 256 KiB` for every arm. "
       "**Recorded only** (not banded): the exact reply text of S-over/F-over (`RequestTooBigException` or EOF/reset, "
       "see B1 note), `WRITE_STOPPED after n`, the ratio statements of the S-under row (they follow from the band), "
       "F-eq's Δ. Applied by `harness/analysis/analyze_unit.py` (frozen, A5).\n\n" % D)

before("**B2h. Controls.**",
       "> **A2 (%s), verdict mapping for the unit tier.** **Refuted** if any S-over or F-over reply is `OK…` (a frame over "
       "the limit was accepted) or any S-over `Δ_stable ≥ M/2` (the body of an over-limit frame is buffered). Otherwise "
       "**Confirmed — caps** if every band above and every validity check passes (KA exact; one NettyRpcServer per M with "
       "`maxRequestSize = M` and the unpooled allocator logged; every (M, arm) present once). Otherwise **Not confirmed** "
       "(this includes the rows \"S-under Δ ≈ 0\", \"overshoot\", \"F-eq rejected\" and \"K4 ≈ M\" above: each is a band "
       "miss the claim cannot absorb without a new prediction).\n\n" % D)

before("**B3b. Knobs.**",
       "> **A3 (%s), cluster runbook on the stage-4 nodes.** (1) No build from the case copy: copy the node's built "
       "distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built with `-Dhadoop.profile=3.0`) into the run folder and "
       "use its `conf/` (environment.md §4); `hbase-env.sh` gets the six exports above, `hbase-site.xml` the properties "
       "above with literal paths under `<run>/cluster/`. (2) `start-hbase.sh`/`stop-hbase.sh` ssh to localhost, which fails "
       "on these nodes: start with `hbase-daemon.sh start zookeeper|master|regionserver`, stop with "
       "`hbase master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`, then wait for each JVM pid to exit "
       "(not the pid file). (3) The sender is compiled and run against `hbase --internal-classpath classpath` (the default "
       "`hbase classpath` is the shaded client one) with the log4j jars prepended, and connects to `$(hostname -f)`: the "
       "RegionServer binds its RPC port to the host address, not to localhost. (4) `JAVA_HOME` exported to JDK 8, `hadoop` "
       "off `PATH`. Script: `harness/cluster/cluster-run.sh`.\n\n" % D)

before("**B3d. Observables and instruments.**",
       "> **A3 (%s), workload details.** The table is created once with `{SPLIT_POLICY => DisabledRegionSplitPolicy, "
       "COMPACTION_ENABLED => false}` (one region for the ~470 MiB the accepted puts write, which would otherwise split "
       "at 256 MiB, and no compaction reading store files into pooled direct buffers during a later hold: B3h \"quiet "
       "server\"). The W2 sender uses `<host FQDN> 17020`. W1 uses `put_big.rb` as filed.\n\n" % D)

before("**B3e. Procedure.**",
       "> **A4 (%s), cluster instruments and retained copies.** **Banded memory instrument: NMT `Internal` committed of "
       "the RegionServer** (measure-lib `jvm.py direct <pid>`, from `jcmd VM.native_memory summary`, 1 KiB resolution, "
       "read on demand, not cached), as a **per-arm** Δ: `hold` (sender start + 20 s) − `base` (read just before the "
       "sender starts, after the previous arm's release reading), and `after` (sender exit + 10 s) − `base`. Netty's "
       "no-cleaner direct buffers (pooled chunks and huge allocations) are `Unsafe.allocateMemory`, which JDK 8 books "
       "under `Internal`. `nettyDirectMemoryUsage` (JMX, cached ~10 s, counts whole 4 MiB pool chunks), the BufferPool MBean "
       "and VmRSS / RssAnon (measure-lib `proc`) are **recorded only**; the JMX IPC bean is sampled every 1 s by measure-lib "
       "`poll` (a 100 ms curl loop adds nothing over a 10 s cache). Every copy on the path, from source "
       "(`PooledByteBufAllocator.DEFAULT`, chunk size 4 MiB): (i) per held connection one cumulation buffer of capacity "
       "**M + 4 MiB** (M + 3 bytes held, `calculateNewCapacity` as in A2; above the chunk size it is a huge allocation of "
       "exactly that size); (ii) per new connection up to one **4 MiB pool chunk** that stays: each accepted connection "
       "is registered on the next event-loop thread, whose thread cache leases the least-used direct arena, and the chunk "
       "that served its first small read buffer stays in the arena's `qInit` list after release; (iii) the growth steps "
       "of 2 and 4 MiB take whole chunks that are freed again (q000 chunks are destroyed when empty); (iv) a pooled "
       "reallocation holds old + new buffer for the copy, a transient that a reading 20 s into the hold does not see "
       "(recorded only, from the 1 s poll). With the filed per-limit baseline, W2a's and W2b's own retained chunks would "
       "stack into W2b and W2c; the per-arm baseline removes that. JVM/instrument noise: jcmd and the local JMX agent "
       "(started once, before the warm-up) add well under 1 MiB per reading. The measure-lib version is recorded with "
       "the freeze.\n\n" % D)

before("**B3g. Readings.**",
       "> **A4 (%s), frozen cluster bands** (per-arm Δ of NMT `Internal`; M = the session's limit).\n>\n"
       "> | Arm | Band | Predicted from A4 |\n> |---|---|---|\n"
       "> | W2a | `M ≤ Δ_hold ≤ M + 12 MiB`; release `Δ_after < 8 MiB` (as filed) | M + 4 MiB + (0 or 4 MiB chunk); after 0–4 MiB |\n"
       "> | W2b | `Δ_hold < 8 MiB` (as filed); exactly one WARN naming `M + 1` and `max allowed M` | 0–4 MiB chunk |\n"
       "> | W2c | `4M ≤ Δ_hold ≤ 4M + 40 MiB` (filed `4M + 24 MiB` is below the source arithmetic: 4 × 4 MiB rounding + up to 4 × 4 MiB chunks = 4M + 32 MiB; + 8 MiB allowance) | 4M + 16 … 4M + 32 MiB |\n"
       "> | W2d (key absent) | `64 MiB ≤ Δ_hold ≤ 76 MiB` (as filed); no WARN | 68 MiB + (0 or 4) |\n"
       "> | W1 n_under ×3 | every put `RESULT ok`; ΔreceivedBytes over the W1 window ∈ `[3 · n_under MiB, 1.01 · 3 · n_under MiB + 1 MiB]` | 3 · n_under MiB + ~60 B per cell + shell meta reads |\n"
       "> | W1 n_over ×3 | every put `RESULT fail`; ≥ 3 WARN lines in the window, each `max allowed M` and a data length in `[n_over MiB, 1.01 · n_over MiB]` | 3 WARN (more if a client retry resends after a reset) |\n>\n"
       "> `receivedBytes` (a monotone counter of the bytes of every *accepted* frame, `NettyRpcServerRequestDecoder`) read "
       "≥ 12 s after quiet and 25 s after the last put replaces \"`requestSize_max` ≈ n_under MiB ± 1%%\": the `RequestSize` "
       "histogram resets at every metrics snapshot and JMX serves a 10 s cache, so its max can be missed. **Recorded only:** "
       "`RequestSize_max`, the exact `exceptions.requestTooBig` count (a client that sees a reset instead of the response "
       "retries and resends, and each resend is counted), the client exception class and elapsed time, the peak "
       "`nettyDirectMemoryUsage` during W1 (a 10 s-cached gauge cannot attribute a peak to one put), VmRSS, the raw "
       "sender's reply text and `WRITE_STOPPED`, `requestSize_num_ops` during holds. Order per session: start, local JMX "
       "agent + poll, 20 s, warm-up W2b-type frame (hold 5 s, discarded), W2a, W2b, W2c, then W1 (W1's flushes then cannot "
       "fall into a hold); the W2d session has warm-up + W2d only. Applied by `harness/analysis/analyze_cluster.py` "
       "(frozen, A5).\n>\n"
       "> **A4 (%s), verdict mapping for the cluster tier.** **Refuted** if any W2b `Δ_hold ≥ M/2` or any n_over put "
       "succeeds. Otherwise **Not confirmed** if W2d `Δ_hold` < 32 MiB (the positive control did not move), or any band or "
       "validity check fails (site key = M, RS `MaxDirectMemorySize=1536m` and NMT on), or a reading is missing (NA). "
       "Otherwise **Confirmed — caps**.\n\n" % (D, D))

before("**B4. Risks and cleanup.**",
       "> **A5 (%s), analysis scripts frozen.** `harness/analysis/analyze_unit.py` and `analyze_cluster.py` turn the raw "
       "files into the band checks and the verdict; both were tested before the freeze on hand-made known-answer inputs "
       "for every verdict branch (`harness/known-answer/`, generators `known_answer_*.py`) and end to end on the "
       "pre-freeze instchecks (unit M = 8 MiB; cluster M = 32 MiB and key absent with a 48 MiB frame, values not in the "
       "run). Their sha256 is in the results file and `run1/FREEZE.txt`.\n\n" % D)

open(dst, "w").write(s)
print("wrote", dst)
