# U2 — DefaultAuditLogger.STRING_BUILDER: a denied concat's escaped source list stays in every IPC handler's audit builder (≈ 24 × the request bytes, for the life of the NameNode)  <!-- file: hadoop/cases/DefaultAuditLogger.STRING_BUILDER--concat-srcs-audit-retained-per-handler/DefaultAuditLogger.STRING_BUILDER--concat-srcs-audit-retained-per-handler.md -->

| Field | Value |
|---|---|
| Case ID | `U2` = `hadoop:U2` (U = unprotected-accumulation case: memory with no applicable control; README "ID prefixes") |
| From | `hadoop:OC-145` of the phase 1 OOM candidate list (triage rank 2 of 2026-12-03); duplicate `hadoop:OC-147` (same request; its transient copies are a supporting arm here, §1.2) |
| Phase-1 case file | [`MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous.md) (Jingsong, order 36) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`, `~/hadoop-3.4.2`); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc91`/`pc82`/`pc72`/`pc75`/`pc99`; OpenJDK `1.8.0_514`; commons-text 1.10.0; shaded protobuf 3.25 (`hadoop-thirdparty` 1.4.0) |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-03 (written outside the repository: `~/writeup-hadoop/oom/OC-145/`) |
| Stage 2 (verify) | fresh OOM-agent stage-2 sessions working as Jingsong: 2026-12-03 (harness, all runs on `pc91`) and 2026-12-05 (analysis, write-up) |
| Verdict | **true positive** — `verified-OOM · deployment`, regime `default` (endpoint: heap OOM in the IPC handler, caught, NameNode up; owner call open, §4) |
| Client type | malicious — denied concat to / with a 16-128 MiB list of control-character source names sent via raw DFSClient; pathological request sized to the frame limit (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2): true positive** (`verified-OOM · deployment`). Denied `concat`s of 16 MiB pin R = 394,786,904 B per
  handler (R0); the 3rd call throws `OutOfMemoryError: Java heap space` in the IPC handler at 2 GiB (3/3), and at 4, 8, 16 GiB
  (k = 3) and the JVM-default 30.0 GiB heap (3/3, k = 10–14, 6–7 fat handlers); CA (1 handler) and CB (no audit) 3/3 no
  OOM, I1 (`dfs.namenode.audit.log.debug.cmdlist=concat`) 3/3 no OOM, heap back to B. The OOM is caught per call: the
  NameNode stays up with the heap pinned, probe 100 %; whether a caught handler OOM suffices is an owner call (§4).
- **Hypothesis under test (stage 1):** `FSNamesystem.concat` renders the request's source list (`Arrays.toString(srcs)`,
  `FSNamesystem.java:2299`) before any check. When the caller may not write the target (target `/`, any non-superuser),
  the `AccessControlException` path audits it (`:2311`). The default audit logger is active at the shipped level
  (`INFO,NullAppender`): it `escapeJava`s the list (control characters become 6-character `\uXXXX`) and appends it to
  `DefaultAuditLogger.STRING_BUILDER`, a `ThreadLocal<StringBuilder>` of the IPC handler thread
  (`DefaultAuditLogger.java:41-47`; `FSNamesystem.java:8891-8900`). `setLength(0)` never shrinks it, and handler threads
  live as long as the NameNode, so each of the 10 default handlers keeps a `char[]` of about twice the largest escaped
  list it has ever logged. No control covers that memory; the only bound is implicit (10 handlers × 2 × escape factor ×
  the 128 MiB frame limit = 29.4 GiB on JDK 8). A request of W wire bytes of 126-character sources (`/` + 125 control characters)
  leaves R ≈ 23.5 W per handler (376.5 MiB at W = 16 MiB; 2.94 GiB at W = 128 MiB) and needs ≈ 52 W transient while it runs.
- **Predicted endpoint:** a handful of sequential denied concats from one claimed user name, each landing on a fresh
  handler, pins (k − 1) × R of NameNode heap; at the k-th call (k ∈ [4, 5] at heaps of 2–16 GiB with W = H/128;
  k ∈ [8, 11] at the JVM-default ≈ 31.3 GiB heap, W = 128 MiB) a Java heap `OutOfMemoryError` is thrown in
  `IPC Server handler N` inside the audit logger (builder growth or `escapeJava`). The IPC layer catches it
  (`Server.java:1248`), so the NameNode is predicted to stay up with the builders pinned for the rest of its life; an
  OOM in another thread (process exit) or a handler-thread death are recorded outcome rows, not the prediction.
- **Root cause claimed:** unprotected accumulation (retention) — a per-thread reusable buffer with no trim and no size
  bound, fed by request-controlled data that the only applicable limit (`ipc.maximum.data.length`, wire bytes) bounds
  24× too loosely. Interpretation: suspected implementation defect (a reuse optimisation, HDFS-1087, that keeps the peak
  capacity), made reachable by auditing denied requests (HDFS-3535) and amplified by escaping (HDFS-11048).

## 1. Candidate

### 1.1 The candidate rows (quoted from `phase1-oom-candidates.md`, Status `open` on 2026-12-03)

> | OC-145 | 2026-11-25 | `MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous` | autonomous | NameNode RPC handler ThreadLocal audit StringBuilder (DefaultAuditLogger.STRING_BUILDER) plus transient Arrays.toString/escapeJava copies of the concat source list [details](runs/p1-hadoop-2026-11-24.md#oc-145) | — | open |

> | OC-147 | 2026-11-25 | `MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous` | guided | Active NameNode heap per concat RPC: parsed ConcatRequestProto srcs (ByteString then String via getSrcsList().toArray, ClientNamenodeProtocolServerSideTranslatorPB.java:675-676), String[] srcs, srcsStr = Arrays.toString(srcs) at FSNamesystem.java:2299, and an eager second Arrays.toString debug argument at FSDirConcatOp.java:55-56 [details](runs/p1-hadoop-2026-11-24.md#oc-147) | CP-10, CP-12, CP-1, CP-6, CP-11, CP-7 | open |

Details (`runs/p1-hadoop-2026-11-24.md#oc-145`), in short: `srcsStr` is built before any check and audited on success
or ACE; the shipped audit level is `INFO,NullAppender` (`hdfs-config.sh:63`, `log4j.properties:119`); `escapeJava` escapes
every char outside 32–0x7E as 6 chars; the per-handler `ThreadLocal` builder is never shrunk; `MAX_CONCAT_SRC` is checked
only on the success path after the namespace change and counts sources, not bytes; the only byte cap is the 128 MiB RPC
frame; "retained 268–537 MB per handler (JDK 8, ASCII), up to 1.6–3.2 GB with control chars; × 10 handlers"; transient
"about 1.5–2 GB per call (JDK 11 ASCII)". OC-147 (`#oc-147`): the per-call copies (protobuf `ByteString`s, `String`s,
`String[]`, two renders, the second "under the write lock"), "~3–4 GB on JDK 8" for 2-char paths, "one request exceeds
a JVM-default NameNode heap on a ≤ 16 GB host".

Triage (`runs/triage-2026-12-03.md`, rank 2): "default-reachable: yes (checked: `srcsStr` at `FSNamesystem.java:2299`
before checks; audit at INFO with `NullAppender`; `ThreadLocal` `StringBuilder` never shrunk)"; single node; daemon NN;
lowest 3-b level "any user name"; suggested run: "1–10 RPCs, minutes. Arms are retained heap after GC per handler, and
concurrent calls". Duplicate group "Concat source list rendered before any check → OC-145; OC-147". Notes 3: JDK 8 strings
cost 2 B per character; Notes 4: "the thread-local audit `StringBuilder` with no trim could be a known memory issue".

Checked against the source for this design (§2.1): all of the row's claims hold at 3.4.2, with three refinements.
(1) The row's per-handler numbers assume JDK 8 `char[]` and builder doubling: confirmed from the OpenJDK 8u
`AbstractStringBuilder.newCapacity` (`(value.length << 1) + 2`, else the minimum) — a fresh handler's builder ends at
exactly 2 × (prefix + escaped list) + 2 chars, because the first `append(src)` sizes it to the minimum and the next
`append("\t")` doubles it. (2) The 6× escape applies to chars < 32 other than `\b \t \n \f \r` and to every char > 0x7E
(commons-text 1.10.0 `ESCAPE_JAVA` = `JAVA_CTRL_CHARS_ESCAPE` + `JavaUnicodeEscaper.outsideOf(32, 0x7f)`); `escapeJava`
starts its `StringWriter` at 2 × the input length (`CharSequenceTranslator.java:62`). (3) The workload here keeps the
source count ≤ `MAX_CONCAT_SRC` (1,048,576) and each name a valid absolute path of 126 chars (`/` + one 125-char component ≤ 255), so it stays inside every documented limit; the
row's "never reached on the ACE path" is true but not needed.

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-145` | per-handler `ThreadLocal` audit builder retaining the escaped source list (plus the per-call copies) | yes, primary (T arms) |
| `OC-147` | per-call transient copies of the same request (parse, `String[]`, two renders) | yes, as supporting arm **A147** (one call at the 128 MiB limit, 2 GiB); the transient copies are also measured in every T run. Not the claim of U2: a transient-only OOM is a separate shape (accounting mismatch of the frame limit) |

Related, not covered: `OC-146`/`OC-148` (edit-log buffers and replay of a successful large concat; need real files) and
OC-140/141 (concat bypassing `max-blocks-per-file`). The "lock report" copy (§2.1 step 6) is recorded if it happens, not
designed for. Stage 1 changes no Status in the repository (this session writes outside it); the filing session marks
`OC-145` `picked: U2` and suggests `OC-147` `skipped: duplicate (U2)` (its holder is measured in arm A147 and every T run).

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** `MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous` (constraint `FSEditLogOp.ConcatDeleteOp.MAX_CONCAT_SRC`
  = 1,048,576, a hard-coded source count; check `FSEditLogOp.java:1328` in `ConcatDeleteOp#readFields`, write-side
  `setSources` `:1273-1280`). It tests the edit-log *replay* of a concat op, not the RPC path; OC-145/147 were found from
  its A-section remarks that the RPC path renders the source list before any count check.
- **Stage 4** (`stage4-runtime-verification/jingsong/results/MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous.md`,
  2026-11-25): true positive, effect `caps` on both tiers — the replay check rejects counts > 1,048,576 before sizing the
  `String[]` (unit tier JDK 8 at 2048m/256m; cluster tier a NameNode replaying forged edits, JDK 11, `-Xmx1g`, G1, JFR).
  Relevant here as context only: it never issued a concat RPC, so nothing measured OC-145's holder. Its side finding is
  the same family: a decodable op whose apply fails logs `op.toString()` whole (13.6 MB line, 15 transient arrays ≥ 1 MiB,
  213,781,104 B, about 15× the op) — render-before-check amplification on the replay path.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-03, public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P` below), requests ≥ 3 s apart. Raw JSON kept in
`~/writeup-hadoop/oom/OC-145/jira/` (`q1.json`–`q14.json`, issue files `<KEY>.json`); query script `scripts/jq.sh`.

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "STRING_BUILDER"` | 377 | none (the tokenizer splits the name; first 50 read by summary, none about audit memory) |
| q2 | `text ~ "DefaultAuditLogger"` | 10 | none on memory (HDFS-14685 caller context, HDFS-14625 abstract class, HDFS-15124 logger config crash, HDFS-6888 cmdlist) |
| q3 | `summary ~ "audit" AND (summary ~ memory/OOM/OutOfMemory/heap/StringBuilder)` | 2 | HDFS-1087 (introduced the builder), HADOOP-18091 (S3A ThreadLocal leak) — related |
| q4 | `summary ~ "concat" AND (text ~ OutOfMemoryError/OOM OR summary ~ memory/heap)` | 0 | — |
| q5 | `summary ~ "concat" AND summary ~ (limit/sources/srcs/large/too many)` | 5 | none on point (HDFS-15392 small blocks, HDFS-15401 block-count warning, HDFS-8348 WebHDFS sources) |
| q6 | `text ~ "\"Arrays.toString(srcs)\"" OR text ~ "srcsStr"` | 2 | HDFS-3535 (added the denied-access audit with `Arrays.toString(srcs)`) — related |
| q7 | `text ~ "ThreadLocal" AND text ~ "StringBuilder" AND (audit OR memory)` | 5 | none |
| q8 | `text ~ "escapeJava" AND (audit OR memory)` | 4 | none on memory (HDFS-16925, HADOOP-20085 slow-RPC log) |
| q9 | `text ~ "MAX_CONCAT_SRC"` | 4 | none |
| q10 | `summary ~ "audit log(ger)" AND summary ~ (long/large/size/truncate/length)` | 1 | none (MAPREDUCE-6958) |
| q11 | `summary ~ "audit" AND summary ~ (escape/thread local/ThreadLocal/reuse)` | 2 | HDFS-11048 (escaping) — related |
| q12 | `summary ~ "concat" AND summary ~ (permission/audit/log)` | 3 | HDFS-15890 (made the second render eager), HDFS-16983 — related |
| q13 | `(lockReportInfo OR getLockReportInfoSupplier) AND (memory/large/OOM)` | 3 | HDFS-15217 (lock report includes `escapeJava(src)`), HDFS-16868 — related |
| q14 | `summary ~ "NameNode" AND summary ~ OOM… AND text ~ (audit/concat/StringBuilder)` | 2 | none (HADOOP-6460 2009 ipc leak, HDFS-5140) |

Issues read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match |
|---|---|---|---|
| HDFS-1087 "Use StringBuilder instead of Formatter for audit logs" (2010) | Closed, Fixed 0.21.0 | performance: reuse one builder instead of `Formatter` | related: origin of the reused builder; no word on capacity or trimming |
| HDFS-3535 "Audit logging should log denied accesses" (2012) | Closed, Fixed 2.0.2-alpha | adds the ACE audit; quotes `logAuditEvent(..., "concat", Arrays.toString(srcs), ...)` | related: makes the holder reachable by a request that is denied |
| HDFS-11048 "Audit Log should escape control characters" (2016) | Resolved, Fixed 2.8.0 / 3.0.0-alpha2 | escape paths with `StringEscapeUtils` against log spoofing | related: the 6× amplification; also shows control-character paths are an accepted input that HDFS chose to escape, not reject |
| HDFS-15890 "Improve the Logs for File Concat Operation" (2021) | Resolved, Fixed 3.2.3 / 3.3.1 / 3.4.0 | removes the `isDebugEnabled()` guards (git `b898058e454`): `Arrays.toString(srcs)` in `FSDirConcatOp` is now evaluated at every level, under the write lock | related: the second, eager render (OC-147) |
| HDFS-15217 "Add more information to longest write/read lock held log" (2020) | Resolved, Fixed 3.4.0 | lock report includes `src` (escaped) | related: a third copy when the write lock is held ≥ 5 s |
| HDFS-6888 "Allow selectively audit logging ops" | Resolved, Fixed 2.8.0 / 3.0.0-alpha1 | `dfs.namenode.audit.log.debug.cmdlist`: listed commands are audited only at DEBUG | related: a shipped knob that removes the holder for `concat` (intervention I1) |
| HADOOP-18091 "S3A auditing leaks memory through ThreadLocal references" | Resolved, Fixed 3.3.5 | ThreadLocal retention in another audit component | related class only |

Git history (`~/jira-s3/hadoop-history.git`, `rel/release-3.4.2..trunk`, trunk head `1af90bbedb2` of 2026-12-03): 36
commits touch `FSNamesystem.java`, 5 touch `DefaultAuditLogger.java`/`FSDirConcatOp.java`/`NameNodeRpcServer.java`; none
changes the mechanism — trunk still has `String srcsStr = Arrays.toString(srcs)` (`FSNamesystem.java:2352`),
`STRING_BUILDER.get()` + `escapeJava(src)` + `sb.setLength(0)` (`:9069-9072`), the `ThreadLocal<StringBuilder>`
(`DefaultAuditLogger.java:41`) and the eager `Arrays.toString(srcs)` (`FSDirConcatOp.java:56`). No upstream fix after 3.4.2.

Documented? `hdfs-default.xml` and `log4j.properties` describe the audit logger and its level, `ipc.maximum.data.length`
(`core-default.xml:2585-2590`) presents the frame limit as the OOM protection for requests; nothing documents that a
denied request's arguments are kept per handler or that audited strings can be ~24× the request. Not `documented`.

**Stage-1 prior-art verdict:** `new` — no issue on the retained audit builder or on the size of audited concat
arguments; the enabling changes (HDFS-1087, -3535, -11048, -15890) are fixed features, none about memory. Picked as a
normal candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation — retention**; technique notes: [`combo-playbook.md`](../../../combo-playbook.md) "multiplicity" for the owner count, [`bypass-playbook.md`](../../../bypass-playbook.md) "accounting mismatch" for the A147 arm)

Paths are under `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/` (`namenode/` = `server/namenode/`)
at 3.4.2 unless named.

1. **Request.** A client sends `ClientProtocol.concat(trg, srcs)`; the client side (`DFSClient.concat`, hadoop-hdfs-client
   `DFSClient.java:1620-1629` → `ClientNamenodeProtocolTranslatorPB.java:584-589`) adds no check. The IPC Reader accepts
   the frame if ≤ `ipc.maximum.data.length` = 134217728 B (`Server.java:2446-2459`, `core-default.xml:2585`).
   `ConcatRequestProto.srcs` (field 2, `repeated string`) costs 1 tag + 1 length byte + the name per source.
2. **Parse and copy** (OC-147's part). `ClientNamenodeProtocolServerSideTranslatorPB.java:674-676`: `req.getSrcsList()`
   (parsed as one `ByteString` copy per source, converted to a cached `String` on first `get`) → `toArray(new String[n])`.
   `NameNodeRpcServer.concat` (`namenode/NameNodeRpcServer.java:1073-1092`) renders only under `isDebugEnabled()`;
   no path-length or count check.
3. **First render, before any check.** `FSNamesystem.concat` (`namenode/FSNamesystem.java:2292`): `checkOperation`, then
   `String srcsStr = Arrays.toString(srcs)` (`:2299`) — n = Σ(len + 2) chars, a `StringBuilder` doubled up to ≥ n, then a
   copy of n chars; `srcsStr` lives until the method returns.
4. **Second render under the write lock.** `writeLock()` (`:2301`) → `FSDirConcatOp.concat` (`namenode/FSDirConcatOp.java:52`):
   `validatePath` (reserved-name check only, `:80-96`) → `NameNode.stateChangeLog.debug("…{} to {}", Arrays.toString(srcs),
   target)` (`:55-56`): the argument is built eagerly at every log level since HDFS-15890 (transient, ≈ srcsStr).
5. **Denied.** `resolvePath(pc, target, WRITE)` (`:58`), `checkPathAccess(pc, targetIIP, WRITE)` (`:61`): for target `/`
   (owned by the NameNode user, `drwxr-xr-x` after format) and any other claimed user, `AccessControlException`. No source
   is resolved, so no file needs to exist (`verifySrcFiles` `:113` runs later). `writeUnlock(operationName,
   getLockReportInfoSupplier(srcsStr, target, stat))` (`:2307-2308`); then `catch (AccessControlException ace)` →
   `logAuditEvent(false, "concat", srcsStr, target, stat)` (`:2310-2312`).
6. **(Side path, recorded only.)** If the write lock was held ≥ `dfs.namenode.write-lock-reporting-threshold-ms` = 5000
   (`hdfs-default.xml:3486`), `FSNamesystemLock.writeUnlock` (`namenode/FSNamesystemLock.java:300-345`) evaluates the
   supplier: `escapeJava(srcsStr)` into a new builder (`FSNamesystem.java:8831-8845`), keeps it in
   `longestWriteLockHeldInfo` and logs it to the NameNode log at INFO when the 10 s suppression window allows. Not
   expected below 5 s; stage 2 records the NameNode log size and any `write-lock held` line.
7. **Audit dispatch.** `isAuditEnabled()` (`:400-403`) is true: the default `FSNamesystemAuditLogger` (installed when
   `dfs.namenode.audit.loggers` = `default`, `:1237-1241`) plus nntop's `TopAuditLogger` (`dfs.namenode.top.enabled` =
   true); `isExternalInvocation()` is true in an RPC handler. `logAuditEvent` (`:438-450`) calls the default logger with the
   handler's `CallerContext` (`hadoop.caller.context.enabled` = false, so no context is appended).
8. **Escape and retain** (the holder). `FSNamesystemAuditLogger.logAuditEvent` (`:8884-8947`): the guard
   `AUDIT_LOG.isInfoEnabled() && !debugCmdSet.contains(cmd)` (`:8889-8890`) is true at the shipped level — `hdfs` sets
   `-Dhdfs.audit.logger=${HDFS_AUDIT_LOGGER}` for the NameNode (`hadoop-hdfs/src/main/bin/hdfs:181`), default
   `INFO,NullAppender` (`hdfs-config.sh:63`); `log4j.properties:119-123` gives the audit logger that level, the
   `NullAppender` and `additivity=false`; `dfs.namenode.audit.log.debug.cmdlist` is empty (`hdfs-default.xml:3257`).
   Then `sb = STRING_BUILDER.get()` (`:8891`), `src = escapeJava(src)` (`:8892`; commons-text: `StringWriter(2 × len)`,
   grown by doubling, then copied by `toString`), `sb.setLength(0)` (`:8894`), `sb.append("allowed=")…append("src=")
   .append(src).append("\t")…` (`:8896-8901`), `logAuditMessage(sb.toString())` (`:8946`; reload4j `info` with a
   `NullAppender`: no formatting, no further copy). `STRING_BUILDER` is `protected static final ThreadLocal<StringBuilder>`
   with `initialValue() = new StringBuilder()` (`DefaultAuditLogger.java:41-47`); nothing calls `remove()` or
   `trimToSize()`. JDK 8 growth (`AbstractStringBuilder.newCapacity`, OpenJDK 8u): new capacity = max(2 × old + 2, needed),
   capped at `MAX_ARRAY_SIZE` = 2^31 − 9 chars. On a fresh handler (capacity ≈ 70 after the prefix) `append(src)` sizes the
   array to exactly prefix + m chars and the following `append("\t")` doubles it: **capacity = 2 (m + p) + 2 chars,
   4 (m + p) + 20 bytes on JDK 8**, with m = escaped list length and p ≈ 65 prefix chars (`allowed=false\tugi=…\tip=/…\t
   cmd=concat\tsrc=`). The array stays referenced from the handler thread's `ThreadLocalMap` until the thread ends.
9. **Owners.** The NameNode client RPC server has `dfs.namenode.handler.count` = 10 handler threads (`hdfs-default.xml:970`;
   no service or lifeline RPC server by default), created at start and alive until stop (`ipc/Server.java:3144-3230`).
   They take calls from one `LinkedBlockingQueue` (`ipc.callqueue.impl`, `core-default.xml:2670`) with `take()`
   (`Server.java:3165`); idle handlers wait on the queue's condition in FIFO order, so sequential calls rotate over the
   handlers (perturbed by probe and DataNode calls; stage 2 reads the serving handler of every call from the log, §2.6).
   Each handler that has served one large denied concat keeps its own array: the retained total grows with the number
   of distinct handlers reached, up to 10.
10. **Failure path.** An `OutOfMemoryError` inside `call(...)` (parse, renders, audit) is caught by `RpcCall.run`'s
    `catch (Throwable e)` (`ipc/Server.java:1248`) → `populateResponseParamsOnError` → `logException` logs it at WARN with
    the stack (`:3245-3261`; it is neither terse nor suppressed) and returns `RemoteException(java.lang.OutOfMemoryError)`
    to the caller; the handler continues. If the OOM is thrown again while logging or sending the response, it leaves
    `RpcCall.run`, `Handler.run` catches only `InterruptedException` and `Exception` (`:3201-3215`), and the handler
    thread dies (its builder becomes garbage; the pool shrinks for good). An OOM in another thread follows that thread's
    handler (IPC Reader → `ExitUtil.terminate(1, "Bug in read selector!")`, `Server.java:1522-1524`, as in C1).

Direction: the holder (D1 below) has **no applicable control** — no byte counter, no size check, no trim; its only bound
is implicit (handler count × 2 × escape factor × frame limit) and is not enforced as a memory limit. By the protocol's
"Unprotected results" this is **unprotected accumulation** (retention + amplification), not a bypass: no control claims to
cover the audit builder (`ipc.maximum.data.length` covers the request frame, D3; `MAX_CONCAT_SRC` covers the edit-log op,
and the workload stays within it anyway). The isolated variable is the **number of distinct handlers holding a builder
for one large denied concat** (k_h), at a fixed request size W per heap. The per-call transient copies (D2) are recorded in
every run; on their own they are OC-147's shape (arm A147).

The workload stays within documented limits and accepted input: ≤ 1,048,576 sources (`MAX_CONCAT_SRC`), names of 126
chars, each `/` + one component of 125 (≤ `dfs.namenode.fs-limits.max-component-length` = 255), frame ≤ 128 MiB, a request the NameNode answers with a
normal `AccessControlException`. Control characters in path names are accepted by HDFS (`DFSUtilClient.isValidName`, `DFSUtilClient.java:663-695`, requires
an absolute path and rejects only `.`, `..`, `:` and `//` in components); HDFS-11048 chose to escape them in the audit log rather than reject them. A
printable-name arm (T-2G-ascii) shows the effect without control characters. The project does not document the
retention as by design.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 audit builder** `DefaultAuditLogger.STRING_BUILDER` (one `StringBuilder` per handler thread) | `char[]` grown in `sb.append` (`FSNamesystem.java:8896-8901`, JDK `Arrays.copyOf`); owner the handler's `ThreadLocalMap`; **never released** while the thread lives (`setLength(0)` keeps capacity) | **none** (no size check, no trim, no counter) | one per handler; 10 handlers (`dfs.namenode.handler.count`); each keeps the max over all calls it served | none; implicit bound 10 × (4 m_max + 280) B, m_max = escaped length of the largest frame ≈ 5.88 × 134 M chars → 29.4 GiB at defaults | standing for the life of the NameNode | NameNode Java heap (`-Xmx` per arm) |
| **D2 per-call copies** (OC-147) | frame `byte[]` W (`Server.java:2544`, live through the call); `ByteString` copies (≈ 1.31 W, garbage after conversion); `String`s (≈ 2.31 W); `String[]`; `srcsStr` (2n B, `:2299`); eager debug render (≈ 2n B transient, `FSDirConcatOp.java:55-56`, under the write lock); `escapeJava` `StringWriter` (4n → 8n → 16n B for control chars) and its copy (2m B); old + new builder arrays during growth; `sb.toString()` (2m B) | per frame: `ipc.maximum.data.length` = 134217728 B of **wire bytes** (hard; reject → connection closed) | one set per call in progress; concurrency ≤ 10 handlers | none in bytes; the call queue (`ipc.server.handler.queue.size` = 100 per handler) bounds calls, not bytes | transient (the call) | heap |
| **D3 frame limit** `ipc.maximum.data.length` | `checkDataLength` (`Server.java:2446-2459`) | 134217728 B per frame, counted on the wire; the request workload stays below it | per connection | — | — | (K for U/K) |
| **D4 source-count cap** `MAX_CONCAT_SRC` | `FSEditLogOp.java:1273-1280` (write side, success path only), `:1328` (replay) | 1,048,576 sources | per op | not on the ACE path | — | — (workload stays ≤ it) |
| **D5 lock-report copy** `longestWriteLockHeldInfo` | supplier `escapeJava(srcsStr)` (`FSNamesystem.java:8831-8845`), kept until the next report (`FSNamesystemLock.java:313-330`) | only if write lock held ≥ 5000 ms | one per NameNode | — | ≤ 10 s window | heap (recorded only) |
| **D6 OOM handling** | `RpcCall.run` `catch (Throwable)` (`Server.java:1248`); `Handler.run` (`:3201-3215`); Reader `:1522-1524` | not a control: acts after the OOM | — | — | — | — |

Existing verdicts used as leads only: phase-1 stage 4 on `MAX_CONCAT_SRC` (§1.3) confirms the replay cap; it says nothing
about D1 or D2. Every row above was re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per run (`cp -a … /mydata/jingsong-oom/U2/<run>/hadoop`); no patch in test, control and I1 arms (I2 uses a separate patched copy). OS Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM, no swap expected (record `swapon --show`), cgroup v2 with no memory limit on the daemon (record `/proc/<pid>/cgroup` and the unit's `memory.max`).
- **JDK and GC:** OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`). Shipped `hadoop-env.sh` sets no GC flag: JDK 8 server default **Parallel GC** (`NewRatio=2`, `SurvivorRatio=8`, `UseGCOverheadLimit` on); compressed oops (heaps < 32 GiB). Record `jcmd <pid> VM.flags`. No `-Xms`. Sizes below assume JDK 8 `char[]` strings (2 B/char), compressed oops, 8-byte alignment.
- **Capacity constraints (all at shipped defaults; V6):** `dfs.namenode.handler.count` = 10; `ipc.maximum.data.length` = 134217728; `ipc.server.handler.queue.size` = 100; `ipc.callqueue.impl` = `LinkedBlockingQueue`; `dfs.namenode.audit.loggers` = `default`; `dfs.namenode.audit.log.debug.cmdlist` = (empty); `HDFS_AUDIT_LOGGER` unset → `INFO,NullAppender`; shipped `log4j.properties` (audit logger INFO, `NullAppender`, additivity false); `hadoop.caller.context.enabled` = false; `dfs.namenode.top.enabled` = true; `dfs.namenode.write-lock-reporting-threshold-ms` = 5000; `dfs.lock.suppress.warning.interval` = 10s; `dfs.namenode.fs-limits.max-component-length` = 255; `dfs.permissions.enabled` = true; `hadoop.security.authentication` = `simple`. `MAX_CONCAT_SRC` is a constant. None derives from the heap. Record resolved values with `hdfs getconf -confKey <k>` and the NameNode command line (`ps -o args`, must contain `-Dhdfs.audit.logger=INFO,NullAppender`) in each run folder.
- **Bring-up settings (environment, not capacity):** as C1 — `fs.defaultFS=hdfs://<node FQDN>:8020`, `hadoop.tmp.dir`, name/data dirs, `HADOOP_CONF_DIR`/`HADOOP_LOG_DIR`/`HADOOP_PID_DIR` under the run folder, `dfs.replication=1` (one DataNode). **Workload setup** (as the HDFS superuser, the NameNode's OS user): `hdfs dfs -mkdir -p /user/mallory /user/victim` and `-chown` each to its user — ordinary home directories, not capacity settings. Full `*-site.xml` diffs kept in the run folder.
- **Client-side settings (attacker and probe JVMs only; client behaviour, not a server constraint):** `HADOOP_USER_NAME=mallory` / `victim`; attacker `ipc.client.rpc-timeout.ms=600000` (default 120000) so a slow denied call is not retried mid-measurement; attacker JVM `-Xmx6g` (it builds up to 1,048,574 strings and a 128 MiB request). Recorded.
- **Instrumentation flags on the NameNode (no effect before the failure):** `-Xloggc:<run>/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime`; `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/` in the 2 and 4 GiB arms only. JFR (`-XX:StartFlightRecording=settings=profile,filename=<run>/nn.jfr`, OpenJDK 8u ≥ 262) only in R0 and the designated diagnostic run (§2.6), not in V1 runs; read with a JDK 11 `jfr print --json` if present on the node.
- **Budget (V7): the NameNode's Java heap**, set with `HADOOP_HEAPSIZE_MAX` (`hadoop-env.sh:79`, applied as `-Xmx` by `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*:
  - **2 GiB** — the standing rule's ideal; main condition for V1–V5.
  - **4, 8, 16 GiB** — upward search.
  - **JVM default** (no `HADOOP_HEAPSIZE_MAX`, as shipped) — ¼ of physical RAM, ≈ 31.3 GiB on these nodes (record `MaxHeapSize`); the shipped deployment and the largest budget tried.
  - Direct memory: not involved (all holders are heap arrays). Container/cgroup: none.
- **DataNode** (bystander): `HADOOP_HEAPSIZE_MAX=1g`, recorded.

### 2.4 Ceiling arithmetic

Request shape (fixed per arm): target `/`; E sources, each 126 chars: `/` then 125 × one character c — **control** c = U+0001
(escaped to `\u0001`, 6 chars) or **printable** c = `a` (not escaped); wire bytes per source = 1 + 1 + 126 = 128;
E = ⌊(W − 256) / 128⌋ (256 B for the RPC headers), so the frame is ≤ W ≤ 128 MiB and E ≤ 1,048,574 < `MAX_CONCAT_SRC`.
Then n = |srcsStr| = 128 E chars (≈ W); m = |escaped| = 753 E (control) or 128 E (printable) chars, i.e. escape factor
a = m/n = 5.88 or 1.

- **R (retained per fresh handler, D1):** char[] of 2 (m + 65) + 2 chars = **4 m + 280 B ≈ 23.5 W** (control) or **4.0 W** (printable).
- **T (transient peak of one call on a fresh handler, D1 growth + D2), at the builder's doubling:** frame W + `String`s 296 E (≈ 2.31 W) + srcsStr 2n + escaped list 2m + old builder 2(m + 65) + new builder R ≈ **52.4 W** (control) or **13.3 W** (printable). The `escapeJava` stage peaks lower (≈ 33 W control: `StringWriter` 8n + 16n B during its last doubling, then its 2m B copy). On a handler that is already fat, no builder growth: ≈ 33 W.
- **Σ contract capacity:** D1 has none; implicit ceiling at defaults 10 × R(128 MiB) = **29.4 GiB** (control), 5.0 GiB (printable). Feasibility: the ceiling plus one call's transient exceeds every budget tried (2–16 GiB with W = H/128: 10 R = 1.85 H), and at the JVM-default heap 9 R + T = 33.0 GiB > 31.3 GiB (marginal, see below).
- **Baseline B:** fresh-format NameNode + 1 DataNode, empty namespace: 40–100 MiB after full GC (measured in R0).
- **Prediction of k** (the call on a fresh handler whose processing throws the first OOM; k_h = k − 1 fat handlers before it): OOM when (k − 1) R + T + B > usable heap, usable between ≈ 0.9 H (two survivor spaces) and H; Parallel GC further limits the number of retained arrays that fit the old generation (⅔ H).

  | Arm | H | Shape, W | E | R per handler | T per fresh call | 10 R | k from (0.9 H … H) | arrays fitting old gen | **predicted k** (cap: calls tried) |
  |---|---|---|---|---|---|---|---|---|---|
  | T-2G | 2 GiB | control, 16 MiB | 131,070 | 394,783,120 B (376.5 MiB) | 838 MiB | 3.68 GiB | 4 … 5 | 3 | **4–5** (outer 3–6; cap 15) |
  | T-4G | 4 GiB | control, 32 MiB | 262,142 | 753.0 MiB | 1,676 MiB | 7.35 GiB | 4 … 5 | 3 | 4–5 (cap 15) |
  | T-8G | 8 GiB | control, 64 MiB | 524,286 | 1,506 MiB | 3,352 MiB | 14.7 GiB | 4 … 5 | 3 | 4–5 (cap 15) |
  | T-16G | 16 GiB | control, 128 MiB | 1,048,574 | 3,158,305,168 B (2.941 GiB) | 6,704 MiB | 29.4 GiB | 4 … 5 | 3 | 4–5 (cap 15) |
  | T-def | ≈ 31.3 GiB | control, 128 MiB | 1,048,574 | 2.941 GiB | 6,704 MiB | 29.4 GiB | 9 … 10 | 7 | **8–11** (marginal; cap 20) |
  | T-2G-ascii | 2 GiB | printable, 48 MiB | 393,214 | 201,325,848 B (192.0 MiB) | 639 MiB | 1.87 GiB | 7 … 8 | 6 | 6–9 (cap 20) |
  | A147 | 2 GiB | control, 128 MiB | 1,048,574 | — | 6,704 MiB ≫ H | — | — | — | **1** (OOM in the first call) |

  At T-def every call after all 10 handlers are fat still needs ≈ 33 W = 4.1 GiB on top of 29.4 GiB retained, so it is
  predicted to OOM too (k ≤ 11 if no earlier OOM). Reachable combination: only D1 grows with k_h; D2 is freed after each
  call; nothing else in the NameNode grows with the attack.
- **Ratio to what a control counts (U/K):** retained per handler R / W ≈ 23.5 (control) / 4.0 (printable); transient
  T / W ≈ 52.4 / 13.3; against the frame limit, one 128 MiB request leaves 2.94 GiB per handler and needs 6.5 GiB while
  it runs.

### 2.5 Workload and environment

- **Node:** one of `pc91`, `pc82`, `pc72`, `pc75`, `pc99` (32–40 cores, 125 GiB), whichever is free; take `/mydata/s4/NODE-LOCK` (HANDOFF rules, node-requirements.md). Single node: NameNode + 1 DataNode (environment.md §4: `hdfs namenode -format -nonInteractive`, `hdfs --daemon start namenode|datanode`, never `start-dfs.sh`); attacker and probe on the same node against the node's FQDN. Run data under `/mydata/jingsong-oom/U2/<run>/`, never `/proj`. Fresh format for every run (clean start); the workload-setup mkdirs/chown after safe mode is OFF.
- **Attacker** `harness/ConcatAudit.java` (compiled with `javac -cp $(hadoop classpath)`; runs as `HADOOP_USER_NAME=mallory`, one `DistributedFileSystem`, calls `dfs.getClient().concat(target, srcs)` directly so no client-side path handling applies). Parameters: `--target /` (CB: `/user/mallory/none`), `--char 1|a`, `--len 126` (each name is `/` + 125 × the char), `--wire W` (E computed as in §2.4; the tool prints `ConcatRequestProto…build().getSerializedSize()` and refuses if > W − 256), `--calls N`, `--gap 2` s between the reply and the next call, `--after-oom 5` (calls sent after the first OOM reply before stopping), `--greedy` (A-greedy only: halve W after each OOM reply, stop below 1 MiB), `--hold 600` s idle at the end. The source array is built once and reused. One call outstanding at a time. Per call it logs: send epoch ms, reply epoch ms, outcome class (`AccessControlException`, `RemoteException(java.lang.OutOfMemoryError)`, `FileNotFoundException`, timeout, connection error), first 200 chars of the message, W, E.
- **Victim probe** `harness/NnProbe.java` (as C1; `HADOOP_USER_NAME=victim`, one long-lived `FileSystem`): every 1 s `getFileStatus("/")`, `mkdirs("/user/victim/p<seq>")`, `delete(…)`, logging epoch ms, latency, outcome. Starts 30 s before the attacker and stops at the end of the hold (or 30 s after a NameNode exit).
- **Sequence per run:** format → start NN (+ DN) → safe mode OFF → workload setup → start sampler → start probe → 30 s baseline → attacker → endpoint, cap or hold end → diagnostics (§2.6, post-run only) → stop everything, copy small logs.
- **Steps:**
  - **R0 reachability and calibration (1 run, 2 GiB, diagnostic: JFR on):** (a) one denied concat, control, W = 1 MiB: reply `AccessControlException`, NameNode log has the terse ACE line naming `IPC Server handler <i>`; (b) `jcmd <pid> GC.class_histogram` before and 30 s after one denied concat at W = 16 MiB: `[C` total must rise by R ± 1 % (394.8 MB) and stay after a second full GC; JFR shows the outside-TLAB `char[]` allocations of prefix + m and 2 (m + 65) + 2 chars from `AbstractStringBuilder.ensureCapacityInternal` ← `FSNamesystem$FSNamesystemAuditLogger.logAuditEvent`; (c) the same call with target `/user/mallory/none` (CB path): reply `FileNotFoundException`, `[C` total back to the earlier value (no retention); (d) measures B, the per-call latency and the transient peak (max heap-before-GC during the call, JFR sizes). If (b) shows no retention, stop: O5.
  - **T arms (test):** sequential denied concats of the arm's shape and W until the first OOM reply plus `--after-oom` calls, or the cap; then the 600 s hold; budgets and repetitions in §2.8.
  - **A147 (supporting, OC-147):** 2 GiB, one control call at W = 128 MiB (then 2 more, 60 s apart).
  - **A-greedy (supporting, cross-user effect):** 2 GiB, control, start W = 16 MiB, `--greedy`, cap 40 calls, then the hold: an attacker that adapts its size fills the remaining headroom with smaller builders.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `gc.log` (heap after each GC; old-gen occupancy after each full GC); `jstat -gc <pid> 1000` | each GC / 1 s | yes |
| **U, holder** | 2 and 4 GiB arms: heap dump on the first OOM → `char[]` of length 2(m + 65) + 2 (± 200) and their path to GC roots (`StringBuilder` ← `ThreadLocal$ThreadLocalMap$Entry.value` ← thread `IPC Server handler <i> on default port 8020`), with Eclipse MAT if installable, else JDK 8 `jhat -J-Xmx16g` OQL (`select heap.livepaths(c) from [C c where c.length > 1000000`); all arms after the hold: `jcmd <pid> GC.class_histogram` (`[C` total) and `jmap -histo:live` (post-measurement only, both force a full GC); JFR only in R0 and in one designated diagnostic run of T-2G (not counted in V1) | at OOM / end of hold | yes |
| **U, process** | `/proc/<pid>/status` VmRSS | 1 s | yes |
| **K, bytes counted** | attacker-side serialized request size per call; NameNode JMX `…/jmx?qry=Hadoop:service=NameNode,name=RpcActivityForPort8020`: `ReceivedBytes`, `RpcProcessingTimeAvgTime`, `CallQueueLength`, `NumOpenConnections` | 1 s | it is K (wire bytes) |
| **Owner per call** | NameNode log: terse `AccessControlException` line `IPC Server handler <i> on default port 8020, call … ClientProtocol.concat from …` per call (thread name = owner of the builder); live handler count `jcmd <pid> Thread.print \| grep -c '"IPC Server handler'` at the end of the hold | per call / end | — |
| **Endpoint** | NameNode `.log`: first `OutOfMemoryError` with thread and stack (`logException` WARN), any `Bug in read selector!` / `Exiting with status`; `.out`: `Exception in thread "IPC Server handler …"` (handler death); exit code / pid; `dmesg` (no kernel OOM-kill expected); attacker log: `RemoteException(java.lang.OutOfMemoryError)` | after the run | — |
| **Side path D5** | NameNode log size (`du -b`) and any `write-lock held` / `Longest write-lock` line with its length | after the run | — |
| **Service** | probe: success rate, latency p50/p99, first failure; GC: STW share per 60 s window from `gc.log` (service-loss criterion: ≥ 90 % over ≥ 60 s) | 1 s / window | — |

Clocks: all on one node; daemon logs are UTC and shell logs local (case-notes.md) — the sampler writes epoch ms.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** In each T-2G run: every call returns `AccessControlException` in ≈ 1–5 s until k;
after a call served by a handler not used before, heap after the next full GC is higher by R = 376.5 MiB ± 2 % (0 if the
serving handler had served a large call before); `ReceivedBytes` rises by ≈ 16 MiB per call. At call k ∈ [4, 5] (outer
band [3, 6]; k_h = k − 1 distinct fat handlers) the NameNode log shows `java.lang.OutOfMemoryError: Java heap space` logged
by `IPC Server handler <i> on default port 8020, call … ClientProtocol.concat …` with top frames `Arrays.copyOf` ←
`AbstractStringBuilder.expandCapacity` ← `ensureCapacityInternal` ← `AbstractStringBuilder.append` ← `StringBuilder.append`
← `FSNamesystem$FSNamesystemAuditLogger.logAuditEvent(FSNamesystem.java:8900)`, or (equally accepted) ← `StringBuffer.append`
← `StringWriter.write` ← `CharSequenceTranslator.translate` ← `StringEscapeUtils.escapeJava` ← `logAuditEvent(:8892)`; the
attacker receives `RemoteException(java.lang.OutOfMemoryError)`. The dump holds k_h (± 1) `char[]` of 197,391,552 chars
(394.8 MB) reachable from distinct handler threads' `ThreadLocalMap`s, ≥ 60 % of the used heap. The NameNode stays up;
calls after k keep failing with OOM or succeed with ACE depending on the serving handler; after the attacker stops,
heap after full GC stays at B + k_h × R (± 2 %, no decline over the 600 s hold); the probe keeps succeeding (≥ 99 %),
with more frequent full GCs. Same at 4, 8, 16 GiB with R and k per §2.4; at the JVM default heap the first OOM comes at
k ∈ [8, 11].

| # | Observation | Reading |
|---|---|---|
| O1 | first OOM in a handler during the audit (builder growth or `escapeJava`) at k in band; dump shows the retained builders; heap after GC stays pinned after the attack | **mechanism confirmed; endpoint Java heap OOM** (caught, NameNode up) → if V1–V7: `verified-OOM · deployment` → true positive |
| O2 | first OOM in another thread (IPC Reader → exit 1, `ReplicationMonitor`/`FSEditLogAsync` → terminate, Jetty, GC overhead limit) while D1 holds most of the heap | OOM confirmed with the holder (V5 needs the first error + dump); record the thread and whether the process exits (stronger endpoint) |
| O3 | handler thread(s) die (`.out` shows the uncaught OOM; fewer live handlers at the end); heap drops by R per dead handler | OOM endpoint + lasting service degradation (fewer handlers); record |
| O4 | sustained full-GC thrash (≥ 90 % STW over ≥ 60 s) without an OOM up to the cap | `verified-gap · service-loss` → retry |
| O5 | no retention: heap after GC returns to B after each call (R0 (b) or T arms), e.g. audit not active at runtime | mechanism refuted at defaults → false positive if the load was reached (check the `-Dhdfs.audit.logger` value first: a launcher that differs from the shipped one invalidates the run instead) |
| O6 | frame rejected (`Requested data length … is longer than maximum configured RPC length`) or the call never reaches `concat` | invalid run: fix W (harness), rerun |
| O7 | k outside the band but the holder confirmed | O1 with the arithmetic corrected (record B, GC space sizes, actual R) |
| O8 | OOM first in D2 before the audit (parse, `srcsStr`, debug render) at k in band | O1-equivalent only if the dump still shows k_h retained builders as the dominant holder; otherwise transient-only (OC-147 shape) → retry with smaller W |
| O9 | write-lock report path fires (D5: a `Longest write-lock held` line carrying the source list) | record its size and the NameNode log growth; not part of the claim |

**Stopping budget.** Per run: the arm's cap of calls (or first OOM + 5 calls), then the 600 s hold, or 15 min after the
last call, whichever first; per call a 600 s client timeout. Whole stage 2: ≤ 32 runs, ≤ 6 h of node time. No escalation
after an OOM beyond the listed budgets; the JVM-default heap is the last budget. After every run: no Hadoop daemon left
(`jps`, `ps … NameNode|DataNode`), attacker and probe stopped, heap dumps analysed then deleted (keep size, sha256 prefix,
findings), JFR files kept only if < 200 MB.

### 2.8 Controls and intervention

All at the 2 GiB main condition, same build, same flags, fresh format, probe running. k₁ = the failing call index of the
first T-2G run and k_h1 its number of distinct fat handlers; fixed after that run and recorded before the controls start.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-2G** test | 3 | defaults, H = 2 GiB | control, W = 16 MiB, ≤ 15 calls | O1 in 3/3, k ∈ [4, 5] |
| **T-4G, T-8G, T-16G** upward search | 1 each | defaults | control, W = 32 / 64 / 128 MiB, ≤ 15 calls | O1, k per §2.4 |
| **T-def** shipped heap | 3 | defaults, no `HADOOP_HEAPSIZE_MAX` (≈ 31.3 GiB) | control, W = 128 MiB, ≤ 20 calls | O1 (or O2) in 3/3, k ∈ [8, 11]; reports the largest budget that reaches the endpoint (if not reached, the boundary is the largest of 2–16 GiB that did) |
| **T-2G-ascii** supporting | 1 (3 if time) | defaults, H = 2 GiB | printable `a`, W = 48 MiB, ≤ 20 calls | O1, k ∈ [6, 9]: no control characters needed |
| **A147** supporting (OC-147) | 1 | defaults, H = 2 GiB | control, W = 128 MiB, 3 calls | OOM in the handler in call 1 (`escapeJava` growth or earlier), NameNode up; T/W measured |
| **A-greedy** supporting | 1 | defaults, H = 2 GiB | control, W from 16 MiB halving after each OOM, ≤ 40 calls, hold 600 s | heap after GC ≥ 85 % of H pinned after the attack; record O2/O3/O4 and the probe |
| **CA** low multiplicity (V2) | 3 | defaults, H = 2 GiB | control, W = 16 MiB, calls until k_A = max(1, ⌊0.7 × k_h1⌋) distinct handlers are fat (read from the log), then hold 600 s | no OOM; heap after GC = B + k_A × R ± 2 %, flat over the hold (< 1 MiB/min); probe ≥ 99 % |
| **CB** matched payload, no audit (V2, attribution) | 3 | defaults, H = 2 GiB | identical requests (control, W = 16 MiB, 15 calls) with target `/user/mallory/none` → `FileNotFoundException` in `verifyTargetFile` before any audit (same parse, `srcsStr`, eager render, write lock) | no OOM in 15 calls; heap after GC back to B ± 20 MiB after each call: the retention comes from the audit path |
| **I1** intervention: remove the holder for `concat` (V4) | 3 | H = 2 GiB, `dfs.namenode.audit.log.debug.cmdlist=concat` (shipped knob, HDFS-6888; changed **only in this arm**, V6 exception) | same as T-2G (15 calls) | no OOM; heap after GC back to B; every call still ACE; probe unaffected; cost: denied concats are no longer audited at INFO |
| **I2** (optional, diagnostic build) | 3 if time | patch `FSNamesystem.java` after `:8946`: `if (sb.capacity() > 65536) STRING_BUILDER.remove();` (diff saved, separate distribution copy; the unpatched build must still give O1) | same as T-2G | no OOM; heap after GC back to B; audit still emitted: the retention, not the auditing, is the cause |

V-mapping: V1 = T-2G (3/3) and T-def (3/3); V2 = CA and CB; V3 = heap/dump/histogram vs `ReceivedBytes` and request
size; V4 = I1 (I2 if run); V5 = first error + dump (2 GiB) / GC log + histogram (larger heaps); V6 = every capacity
setting default in T arms (§2.3); V7 = 2 GiB (standing rule) up to the JVM-default heap.

Stage 3-b note (not part of the design): the trigger is an ordinary RPC by **any user name** (no file, no grant; the
denial itself is the path); under Kerberos it needs any authenticated principal.

`sha256 of §1–§2 at freeze: ad1fdc973e7bc4dd4601600cf31195c765e06ab51bc0401348ba2c3485deffcf` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-03 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 by two fresh OOM-agent sessions working as Jingsong: session 1 (2026-12-03, stopped by an API usage limit
after writing the harness and starting the batch) and session 2 (2026-12-05, analysis and write-up). Session 1's
detached batch driver (`harness/batch.sh` over `spec1.txt`) kept running after the session stopped and finished every
planned arm (`BATCH DONE` 2026-12-03 14:53 MST); session 2 confirmed each run from its node files and re-ran nothing.
Amendments: [`amendments.md`](amendments.md) (A1 holds; harness fix before readings; k₁ fixed after `t2g-1`).

**Environment.** Node `pc91` (`node0…cloudlab.umass.edu`), Ubuntu 22.04, kernel `5.15.0-203-generic`, 128,850 MiB RAM;
an 8 GiB swap partition exists but the NameNode ran in a transient systemd scope with `memory.swap.max 0` and
`memory.max max` (VmSwap 0 kB in every run); OpenJDK `1.8.0_514`, Parallel GC (`-XX:+UseParallelGC`, recorded per run in
`vmflags.txt`); build `/mydata/jingsong-oom/U2/hadoop` (copy of the node's 3.4.2 `hadoop-base` distribution). Every run:
fresh format, NameNode + 1 DataNode (1 GiB), probe as `victim`, attacker as `mallory`. `getconf.txt` of every run shows
all §2.3 capacity keys at their defaults (handler.count 10, `ipc.maximum.data.length` 134217728, audit loggers
`default`, debug cmdlist empty — `concat` only in I1); the NameNode command line contains
`-Dhdfs.audit.logger=INFO,NullAppender` in every run. JVM-default heap resolved to `MaxHeapSize=32210157568`
(30.0 GiB; the design's "≈ 31.3 GiB" was an estimate). Harness: [`harness/`](harness/) (`run.sh`, `batch.sh`,
`ConcatAudit.java`, `NnProbe.java`, `summarize.py`, `dump-analyze.sh`, `jfr-big.sh`, `gcstw.py`); node data
`pc91:/mydata/jingsong-oom/U2/runs/<run>/`; excerpts in [`logs/<run>/`](logs/) and one summary line per run in
[`logs/summary/summary.jsonl`](logs/summary/summary.jsonl).

Notation: B = heap after full GC of an idle NameNode = **40.9 MiB** (CB and I1 end-of-run histograms); R(16 MiB) measured in
R0 = **394,786,904 B** (predicted 394,783,120 B). "Handler sequence": serving handler per call with A = ACE reply,
O = `RemoteException(java.lang.OutOfMemoryError)`, F = `FileNotFoundException`. "Heap end" = heap after the two
`Heap Inspection` full GCs at the end of the hold. "[C live" = `jmap -histo:live` `char[]` bytes at the end.

| Run | Arm | Budget | Load reached | Endpoint | Key reading (U vs K) |
|---|---|---|---|---|---|
| `r0b` | R0 (diagnostic, JFR) | 2 GiB | (a) 1 MiB, (b) 16 MiB to `/`, (c) 16 MiB to `/user/mallory/none` | none | (a) ACE, handler 5 (terse ACE line) ✓. (b) `[C` 29,407,744 → 424,194,648 B (+394,786,904 B = R, +0.001 %) and still 424,194,728 after a 2nd full GC ✓; JFR outside-TLAB `char[]` 188.2 MB then 376.5 MB from `StringBuilder.append` ← `FSNamesystemAuditLogger.logAuditEvent:8900` (plus `StringWriter` 64/128/256 MB from `escapeJava`, and 188.2 MB `toString` :8946) ✓. (c) FNF, `[C` +9,848 B (no retention) ✓. Call 2.1 s. `r0-invalid-nocall` (attempt 1, no call sent) excluded per the harness fix |
| `t2g-1` | T-2G test | 2 GiB | 8 calls × 16 MiB (K = 128 MiB `ReceivedBytes`) | **handler OOM at k = 3**, caught; NN up | seq `9A 6A 3O 0O 0O 7O 0O 7O`; OOM in handler 3 at `Arrays.copyOf` ← `ensureCapacityInternal` ← `StringBuilder.append` ← `logAuditEvent(FSNamesystem.java:8900)` ← `concat(:2311)`; dump (1,363.7 MB, sha256 `f18f93b3…`): handlers 9 and 6 hold `char[197,391,570]` each, failing handler 3 holds `char[98,695,784]`; heap end 982 MiB = B + 2 R + ½ R; [C live 991.2 MB; probe 662/662 |
| `t2g-2` | T-2G test | 2 GiB | 8 × 16 MiB | **handler OOM at k = 3**, NN up | seq `4A 9A 6O 3O 3O 8O 0O 9O`; same stack; dump (`6c90588e…`): handlers 4, 9 `char[197,391,570]`, handler 6 `char[98,695,784]`; heap end 982 MiB; probe 663/663 |
| `t2g-3` | T-2G test | 2 GiB | 8 × 16 MiB | **handler OOM at k = 3**, NN up | seq `5A 2A 1O 6O 2O 3O 8O 2O`; same stack; dump (`101dcea6…`): handlers 2, 5 `char[197,391,570]`, handler 1 `char[98,695,784]`; heap end 982 MiB; probe 663/663 |
| `ca-1..3` | CA control (k_A = 1) | 2 GiB | 1 call × 16 MiB each (stop rule: 1 fat handler; handlers 7, 8, 8) | none (3/3) | heap end 418.1 / 418.2 / 418.2 MiB = B + R (417.4) + 0.2 %; old-gen occupancy constant over the 600 s hold (no GC in the hold); probe 634/634 each, p99 18 ms; STW ≤ 1 % |
| `cb-1..3` | CB control (no audit) | 2 GiB | 15 calls × 16 MiB each (K = 240 MiB), all FNF, 10 different handlers used | none (3/3) | heap end 40.9 / 40.9 / 40.9 MiB = B; [C live 4.42 MB; probe 191/191 each |
| `i1-1..3` | I1 intervention (`dfs.namenode.audit.log.debug.cmdlist=concat`) | 2 GiB | 15 calls × 16 MiB each, all ACE, 6–7 distinct handlers | none (3/3) | heap end 40.9 MiB = B in 3/3; [C live 4.42 MB; probe 191/191 each |
| `t4g` | T-4G upward | 4 GiB | 8 × 32 MiB | **handler OOM at k = 3** (:8900), NN up | seq `3A 6A 9O 6O 3O 1O 1O 1O`; heap end 1,949 MiB; [C live 1,978.0 MB = 2.51 R(32 MiB); dump (2,700.0 MB, `258243f7…`): handlers 3, 6 hold `char[394,786,002]`, failing handler 9 `char[197,393,000]` (same shape as T-2G); probe 255/255 (p99 787 ms) |
| `t8g` | T-8G upward | 8 GiB | 8 × 64 MiB | **handler OOM at k = 3** (:8900), NN up | seq `3A 5A 7O 0O 7O 5O 8O 1O`; heap end 4,637 MiB; [C live 4,741.6 MB = 3.00 R(64 MiB); probe 278/278 (p99 1.2 s) |
| `t16g` | T-16G upward | 16 GiB | 8 × 128 MiB | **handler OOM at k = 3** (:8900), NN up | seq `7A 3A 5O 0O 8O 2O 4O 8O`; heap end 9,262 MiB; [C live 9,479.0 MB = 3.00 R(128 MiB); probe 315/315 (p99 3.5 s); max STW 48 % per 60 s |
| `tdef-1` | T-def | JVM default (30.0 GiB) | 19 × 128 MiB (K = 2,432 MiB) | **handler OOM at k = 14** (`escapeJava` :8892, `StringWriter.toString`), NN up | seq `7A 1A 7A 9A 9A 7A 5A 5A 5A 5A 1A 8A 6A 6O 9O 9O 5O 8O 2O`: 6 fat handlers before the OOM; heap end 18,510 MiB; [C live 18,954.0 MB = 6.00 R; peak VmRSS 30.9 GiB; probe 487/487 (p99 6.0 s, max 16.8 s); max STW 77 % per 60 s |
| `tdef-2` | T-def | 30.0 GiB | 15 × 128 MiB | **handler OOM at k = 10** (:8900), NN up | seq `1A 3A 3A 6A 1A 9A 4A 5A 3A 0O 6A 3A 0O 7O 7O`: 6 fat handlers before the OOM (calls to fat handlers 6, 3 after it still ACE); heap end 21,522 MiB; [C live 22,112.3 MB = 7.00 R; probe 446/446 (p99 5.0 s); max STW 65 % |
| `tdef-3` | T-def | 30.0 GiB | 18 × 128 MiB | **handler OOM at k = 13** (`escapeJava`, `UnicodeEscaper.translate:133`), NN up | seq `0A 6A 7A 6A 9A 6A 2A 6A 5A 7A 6A 8A 7O 1O 1O 0O 5O 3O`: 7 fat handlers before the OOM; heap end 21,522 MiB; [C live 22,112.3 MB = 7.00 R; probe 462/462 (p99 4.6 s); max STW 68 % |
| `ascii-1` | T-2G-ascii (supporting) | 2 GiB | 18 × 48 MiB printable | **handler OOM at k = 13**, NN up — in the eager debug render `Arrays.toString` ← `FSDirConcatOp.concat:56` (D2) on already-fat handler 0 | seq `9A 2A 8A 2A 8A 9A 8A 7A 8A 0A 0A 6A 0O 1O 8O 7O 6O 6O`; dump (1,640.8 MB, `c74c3b8b…`): handlers 0, 2, 6, 7, 8, 9 hold `char[100,662,934]` each (201.3 MB; predicted R 201,325,848 B) = 1,207.9 MB, 74 % of the dump → O8 counts as O1; heap end 1,192 MiB; probe 304/304 |
| `a147` | A147 (supporting, OC-147) | 2 GiB | 3 × 128 MiB, 60 s apart | **handler OOM in call 1** (and 2, 3) in `escapeJava` (`UnicodeEscaper.translate:132`), NN up | seq `3O 1O 5O`; heap end 40.2 MiB = B (nothing retained: the call fails before the builder); dump at the first OOM (1,362.8 MB, `f7def0e1…`): only transients — `char[134,217,472]` (`srcsStr`) and `char[268,434,944]` (the `StringWriter` buffer of `escapeJava`), no fat builder; probe 412/412 |
| `greedy` | A-greedy (supporting) | 2 GiB | 40 calls, W 16 → 8 → 4 → 2 → 1 MiB after each OOM reply | 4 handler OOMs (calls 3, 6, 9, 13), NN up | 9 fat handlers at the end; heap end 1,522.5 MiB = 74 % of H (predicted ≥ 85 %: **missed**); dump at the first OOM (call 3, `10543bad…`): handlers 6, 0 `char[197,391,570]`, failing handler 8 `char[98,695,784]` (as T-2G); probe 329/329 (p99 605 ms) |

**Endpoint observed (all OOM arms, 13 runs).** Every first OOM is `java.lang.OutOfMemoryError: Java heap space` thrown in
an `IPC Server handler <i> on default port 8020` thread while it serves the denied `concat`. `ipc.Server` catches it:
the NameNode log has one WARN `org.apache.hadoop.ipc.Server: IPC Server handler <i> …, call Call#<n> … ClientProtocol.concat
from …` with the stack, the `.out` has only the `-XX:+HeapDumpOnOutOfMemoryError` lines, and the client receives
`RemoteException(java.lang.OutOfMemoryError): Java heap space`. In no run did the process exit, a handler thread die
(10 live handlers at every end), another thread (IPC Reader, `FSEditLogAsync`, `ReplicationMonitor`, Jetty) throw an
OOM, or the GC overhead limit fire; no kernel OOM record. The heap stays pinned at B + (fat handlers) × R after the
attack (two equal full-GC readings at the end of every hold), later large calls on a fresh handler keep failing with
OOM while calls on an already-fat handler still return ACE, and the victim probe (small `getFileStatus`/`mkdirs`/
`delete`) succeeds 100 % in every run with p99 latency rising with the heap (0.3 s at 2 GiB, 5–6 s at 30 GiB). The max
stop-the-world share per 60 s window is 12–14 % (2 GiB), 24–48 % (4–16 GiB), 65–77 % (30 GiB): below the 90 %
service-loss criterion. Outcome rows: **O1** in T-2G 3/3, T-4G, T-8G, T-16G, tdef-2 (builder growth, :8900) and tdef-1,
tdef-3, a147 (`escapeJava`, :8892, equally accepted); **O8 → O1** in ascii-1 (D2 debug render on a fat handler; the dump's
dominant holder is the six retained builders); with **O7** for the call index (below).

**Deviations from the design.**
- *k below the predicted band.* T-2G, T-4G, T-8G, T-16G: k = 3 in 6/6 runs (band 4–5, outer band 3–6; the table's
  "arrays fitting old gen = 3" column). The binding limit is Parallel GC's old generation (⅔ H), not 0.9 H: with
  k_h = 2 retained builders, the third call's builder growth (`char[98,695,784]` held, then the doubling to
  `char[197,391,570]`) does not fit. In each T-2G dump the two full builders are 789.6 MB = 58 % of the dump and 72 %
  with the failing handler's half builder (design: ≥ 60 %). O7 (holder confirmed, arithmetic corrected: k_h = 2, R
  exact, the failing handler keeps ½ R, so heap end = B + 2.5 R).
- *T-def call index.* k = 14, 10, 13 (band 8–11, 1/3 in band). The call index overstates the fat-handler count because
  the shared call queue hands calls to already-fat handlers (which neither grow nor fail): k_h at the first OOM = 6, 6, 7
  (old-gen-fit column: 7). O7.
- *A-greedy* pinned 74 % of H, not ≥ 85 % (supporting arm; the halving attacker stopped growing after W reached 1 MiB
  and later calls mostly hit fat handlers).
- *A1 holds* (CB, I1 120 s; supporting and upward arms 180 s). T-def ran 3 runs, I2 was not run (optional).
- *Dumps.* Session 1 deleted the three T-2G dumps after analysis (design rule; `dump-analysis.txt` and sha256 prefixes
  kept). The t4g, ascii-1, a147 and greedy dumps are kept on the node as evidence (session-2 instruction), analysed
  in session 2.
- *JVM-default heap* is 30.0 GiB on pc91, not ≈ 31.3 GiB.

**Left on the node** (pc91, after session 2): no Java/Hadoop/driver process of ours, no PID file, NODE-LOCK removed;
run data `/mydata/jingsong-oom/U2/` (7.8 GB), including the four heap dumps (6.6 GB: t4g, ascii-1, a147, greedy).

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** (subject to the owner call below on a caught handler OOM as the endpoint).
- **Protocol status (detail):** `verified-OOM · deployment` (unprotected accumulation · retention). V1 T-2G 3/3 and
  T-def 3/3 (plus T-4G, T-8G, T-16G 1/1 each); V2 CA 3/3 (B + R, flat, no OOM) and CB 3/3 (back to B, no OOM); V3 holder
  measured by `GC.class_histogram`/`jmap -histo:live`, heap dumps and JFR, independent of K (`ReceivedBytes`: 128 MiB of
  requests pin 941 MiB at 2 GiB; 2.4 GiB pin 18.5 GiB at 30 GiB); V4 I1 3/3 (shipped `dfs.namenode.audit.log.debug.cmdlist=concat`:
  no OOM, heap back to B, calls still denied); V5 first error with thread and stack in every OOM run plus dumps at the
  first OOM (2 and 4 GiB) and end-of-run histograms (all heaps) showing the per-handler `StringBuilder` `char[]`s;
  V6 every capacity constraint at its shipped default in the test arms (only I1 changes a key); V7 2 GiB (ideal) and
  upward to the JVM default 30.0 GiB: the endpoint is reached at **every budget tried, largest = JVM default (3/3)**.
- **Reason:** A non-superuser's denied `concat` to `/` with control-character source names makes the IPC handler's
  thread-local audit `StringBuilder` (`DefaultAuditLogger.STRING_BUILDER`, written at `FSNamesystem.java:8900`) grow to
  2 × the escaped list, exactly R = 4m + 280 B ≈ 23.5 × the request (R0: +394,786,904 B for a 16 MiB request); the
  builder is never trimmed and the handler lives as long as the NameNode, so each handler served keeps it. CB (same
  requests, `FileNotFoundException` before the audit) and I1 (audit of `concat` moved to DEBUG) retain nothing, so the
  retention comes from the audit path. Two such calls at W = H/128 fill Parallel GC's old generation at 2–16 GiB and the
  third throws `OutOfMemoryError: Java heap space` in the handler; at the shipped heap (30 GiB) 6–7 retained 2.94 GiB
  builders do the same within 10–14 calls of 128 MiB. The NameNode catches the error per call and stays up with the
  heap pinned for its life; no default limit covers this memory (`ipc.maximum.data.length` counts wire bytes, 24× too
  loosely).
- **Endpoint as observed (owner call).** The OOM is caught by `ipc.Server`: it is returned to the attacker's call, the
  NameNode does not exit, no handler dies, small RPCs keep succeeding (100 % probe success, p99 ≤ 6 s), and GC never
  reaches the service-loss criterion. Under the playbook's rows this is O1 (predicted) and the protocol's
  `verified-OOM` ("endpoint is an OOM (heap …)"), hence **true positive**. If the owner rules that a caught per-request
  OOM with the server still serving is not a strong enough endpoint, the same evidence reads as a confirmed protection
  gap without a process-level failure (lasting pinned heap, every later large call on a fresh handler fails), i.e.
  `verified-gap` → **retry**, with the next design aiming at an OOM outside the handler (e.g. a concurrent large
  allocation in another thread — IPC reader frame, edit log, block report — once the builders pin the old generation).
