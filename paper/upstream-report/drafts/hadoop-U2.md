# hadoop U2 — NameNode audit `StringBuilder` keeps a denied `concat`'s source list per IPC handler for life  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Channel and address / JIRA project:** public Apache JIRA, project **HDFS**, `Bug`, from the account without the real
  name. Not a `security@` case: under Kerberos it needs an authenticated principal (by code; see P).
- **Built from:** `paper/upstream-report/drafts/BRIEF-public-1b.md`, `BRIEF.md`; `paper/upstream-report/README.md` (§2, §3);
  `paper/upstream-report/security-policies.md`; `experiments/OOM-exp/hadoop/cases/_INDEX.md` (U2 row);
  `experiments/OOM-exp/hadoop/cases/DefaultAuditLogger.STRING_BUILDER--concat-srcs-audit-retained-per-handler/`
  (case file §1–§4, `amendments.md`); `experiments/OOM-exp/hadoop/stage3-jira-check/U2.md`;
  `experiments/OOM-exp/hadoop/stage3b-client-trigger/U2.md`. There is no `U2-incidents.md` and no `kerberos/U2/`.
  Every permalinked line checked in `systems/hadoop/source` (root `pom.xml` 3.4.2).

### Vetting

| Criterion | Finding |
|---|---|
| **V. Verdict** | **True positive**, `verified-OOM · deployment` (case §4). The owner ruled on 2026-12-06 that a caught handler OOM counts (`_INDEX.md` U2 row; case §4 still says "owner call open", which is now outdated). V1: T-2G 3/3 (OOM at call k = 3), T-def (JVM default heap, 30.0 GiB) 3/3 (k = 10, 13, 14), T-4G/8G/16G 1/1 each (k = 3). V2: CA 3/3 and CB 3/3 no OOM. V4: I1 3/3. V5: dumps and histograms. V6: every capacity key at its default. V7: 2 GiB up to the JVM default (case §3, §4). |
| **N. Novelty** | Stage 3-a label **`new`** (stage3-jira-check/U2.md). Related: HDFS-1087 (added the reused builder for speed), HDFS-1571 (duplicate of 1087), HDFS-3535 (audits denied calls), HDFS-11048 (escaping), HDFS-15890 (eager debug render), HDFS-6888 (`cmdlist`), HDFS-16868, HDFS-15259, HDFS-8348, HADOOP-18091 (S3A ThreadLocal leak, different holder). I re-read the summaries and "why" lines of all of these. None reports audit-builder memory or a NameNode OOM from audit or `concat` arguments, so **none is the same defect**. Trunk is unchanged after 3.4.2 (as of 2026-12-06). |
| **P. Privilege** | **Any user name** under `simple`: any claimed non-superuser, no grant, no file. The denial on `/` is the trigger (stage 3-b label; **run** as a claimed user `mallory` in every arm). WebHDFS as `dr.who` reaches the same path, but the 64 KiB URL limit means it cannot cause an OOM (stage 3-b, by code). **Kerberos: not run** (no Kerberos arm for U2). **By code it still holds as "any authenticated principal, no grants"**: the permission check (`FSDirConcatOp.java#L61`) and the audit path (`FSNamesystem.java#L2311`, `#L8891-L8900`) do not depend on the auth method. Service-level authorization is off by default (`core-default.xml` `hadoop.security.authorization` = false), and when it is on, `security.client.protocol.acl` ships as `*` (`hadoop-policy.xml:27-28`). The only thing Kerberos changes is that a principal is needed, so `simple` lowers only the need for credentials, not the privilege level. The draft states this as "by code, not run". |
| **D. Documented bound** | **Weak.** The only limit on this input is `ipc.maximum.data.length` (`core-default.xml#L2585-L2591`): "the maximum IPC message length (bytes) that can be accepted by the server. Messages larger than this value are rejected … immediately to avoid possible OOMs." So it is documented as the request-side OOM guard, but it counts wire bytes, while the retained memory is about 23.5× the request per handler, for 10 handlers. `dfs.namenode.handler.count` and `dfs.namenode.audit.log.debug.cmdlist` say nothing about memory. `MAX_CONCAT_SRC` is an undocumented constant and is not checked on this path. Nothing documents the retention (stage 3-a "Documented: no"). |
| **F. Fix** | V4 **I1**: the shipped knob `dfs.namenode.audit.log.debug.cmdlist=concat` gave no OOM in 3/3, heap back to the baseline, calls still denied. This is a **workaround (config)**; it costs the INFO audit of `concat`. The code fix I2 (`STRING_BUILDER.remove()` when capacity > 64 Ki) was designed but **not run** (optional; case §2.8, `amendments.md` A2). The draft offers I2 as untested. |
| **H. Heap** | **OOMs at the shipped default heap** (JVM default, 30.0 GiB on a 125 GiB node) in 3/3 runs, with 128 MiB requests, at calls 10–14 (6–7 handlers holding a builder). Also at 2/4/8/16 GiB. The OOM is **caught** by `ipc.Server`: the NameNode stays up with heap pinned at 18.5–21.5 GiB until restart, the victim probe succeeds 100 % (p99 ≤ 6 s), no handler dies, nothing exits. |
| **B. By-design risk** | **Medium.** For: a `ThreadLocal` builder that never shrinks and holds ~2.9 GiB per handler for life is hard to defend, and the fix is a few lines. Against: (1) the process survives (caught OOM, small RPCs still served), so it may be triaged as minor; (2) the request is pathological (≈1 M control-character source names in a 128 MiB `concat`), so "abuse, use `cmdlist` / FairCallQueue / Kerberos" is a plausible answer; (3) the tested remedy is a config knob, not a code fix. |

**Verdict: SECOND WAVE.** U2 is new, reachable alone by any non-superuser (any principal under Kerberos, by code), and
OOMs at the shipped heap. But the documented bound is only implied (`ipc.maximum.data.length` "to avoid possible OOMs"),
the endpoint is a caught handler OOM with the NameNode still serving, and only a config workaround was tested. It is the
strongest second-wave candidate: promote it if you read the `ipc.maximum.data.length` text as a strong claim.

- **Claims to double-check before sending:**
  - R = +394,786,904 B per handler for one 16 MiB request (≈ 23.5×). Case §3, row `r0b`.
  - 2 GiB, 16 MiB requests: OOM at call 3 in 3/3, at `FSNamesystem.java:8900`, NameNode up. Rows `t2g-1..3`.
  - JVM default 30.0 GiB, 128 MiB requests: OOM at calls 14 / 10 / 13. Heap after full GC at the end: 18,510 / 21,522 /
    21,522 MiB. Probe p99 4.6–6.0 s. Rows `tdef-1..3`; endpoint paragraph.
  - Printable names: 1 run, 48 MiB requests at 2 GiB, OOM at call 13, ≈ 4× retained. Row `ascii-1`.
  - Controls: CA 3/3 (one handler, heap B + R, flat 600 s); CB 3/3 (same requests, target `/user/mallory/none` → FNF
    before the audit, heap back to B). Rows `ca-*`, `cb-*`.
  - I1 3/3 no OOM, heap end 40.9 MiB = B. Rows `i1-*`.
  - Kerberos statement is code reading only (stage 3-b "`simple` auth"; my check of `hadoop-policy.xml`).
- **Open questions for the owner:**
  1. Verdict: second wave as proposed, or promote to the first public wave (see D)?
  2. Endpoint framing: the report says plainly that the OOM is caught and the NameNode keeps serving. Keep that honesty,
     or run a retry that aims for an OOM outside the handler first (case §4)?
  3. The suggested code fix (I2) was never run. Run I2 (3 runs at 2 GiB) before sending, so that the report offers a
     tested code fix rather than a config workaround?
  4. Detail level: the draft names the amplifier (control characters escaped to 6 characters) because it is the root
     cause. Under `simple` no credential is needed. Is this the level you want in a public issue?
  5. Files disagree: case §4 says "owner call open" on the caught OOM, but `_INDEX.md` records the ruling (2026-12-06).
     This draft follows the index.
- **Attachments to prepare (private reports only):** none (public JIRA). If a reproduction is requested:
  `harness/ConcatAudit.java`, `harness/NnProbe.java`, `harness/run.sh`.

---

**Project:** HDFS
**Issue type:** Bug
**Component/s:** namenode
**Affects Version/s:** 3.4.2
**Suggested priority:** Major

**Summary:** NameNode: thread-local audit `StringBuilder` keeps a denied `concat`'s escaped source list per IPC handler, never shrinks, heap OOM

**Description:**

`ipc.maximum.data.length` is documented to reject large messages "to avoid possible OOMs", but the audit text of a
denied `concat` is not bounded by it (or by any other limit). So a client with any non-superuser identity can make the
NameNode run out of heap.

*Environment.* Hadoop 3.4.2, unmodified. One NameNode and one DataNode on a 125 GiB Linux node, OpenJDK 8, Parallel GC.
Every capacity setting at its shipped default (10 handlers, audit logger at the shipped `INFO,NullAppender`), `simple`
authentication. NameNode heap 2, 4, 8, 16 GiB, and the JVM default (30.0 GiB).

*Reproduction.* As a non-superuser, call `ClientProtocol.concat` with target `/` (which is denied) and a large source
list within `ipc.maximum.data.length` and `MAX_CONCAT_SRC`. The names are long and contain control characters. Calls are
sequential, one at a time.
- One 16 MiB request keeps 394,786,904 B in the serving handler's builder after GC (≈ 23.5×).
- 2 GiB heap, 16 MiB requests: `OutOfMemoryError: Java heap space` at call 3 (3/3). Same at 4/8/16 GiB.
- Default heap, 128 MiB requests: OOM at calls 10–14 (3/3). Heap pinned at 18.5–21.5 GiB until restart. Other clients'
  small RPCs still succeed, with p99 latency up to ~6 s.
- Printable names: about 4× is retained (OOM at call 13, 2 GiB, 48 MiB requests).
- Controls (2 GiB, 3/3 each): one call stays flat for 600 s; the same requests to a nonexistent target (which fails
  before the audit) retain nothing.

The OOM is caught by `ipc.Server`, so the NameNode does not exit, but its heap stays occupied until restart.

*Root cause.*
- [`FSNamesystem.java#L2299`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSNamesystem.java#L2299)
  renders `srcsStr`. The denied call is audited at
  [`#L2311`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSNamesystem.java#L2311).
- [`#L8891-L8900`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSNamesystem.java#L8891-L8900):
  `escapeJava` turns each control character into 6 characters, and the result is appended to `STRING_BUILDER`.
  `setLength(0)` keeps the builder's capacity.
- [`DefaultAuditLogger.java#L41-L47`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/DefaultAuditLogger.java#L41-L47):
  the builder is a per-thread `ThreadLocal` that is never trimmed or removed, and handler threads live as long as the
  NameNode.

*Suggested fix.* After logging, drop or trim the builder when it is large (e.g. `STRING_BUILDER.remove()` when
capacity > 64 Ki). This is untested. Tested workaround: `dfs.namenode.audit.log.debug.cmdlist=concat` gave no OOM and
the heap returned to its baseline (3/3).

*Kerberos.* Not run. By code the path is the same for any authenticated principal with no grants.

*Related.* HDFS-1087 introduced the reused builder (performance). HDFS-3535 audits denied calls. HDFS-11048 added the
escaping. HDFS-6888 added `cmdlist`. None of them concerns the builder's retained memory.

A reproduction program is available on request.
