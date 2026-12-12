# B40 — AclTransformation.MAX_ENTRIES: the NameNode decodes and converts the whole ACL spec of `setAcl` / `modifyAclEntries` / `removeAclEntries` (≈ 12 × the frame bytes, up to 1.5 GiB per 128 MiB call) before it counts the entries against 32  <!-- file: hadoop/cases/AclTransformation.MAX_ENTRIES--whole-acl-spec-decoded-before-entry-check/AclTransformation.MAX_ENTRIES--whole-acl-spec-decoded-before-entry-check.md -->

| Field | Value |
|---|---|
| Case ID | `B40` = `hadoop:B40` (B = bypass case: a control exists but acts after the memory is spent; README "ID prefixes"; Hadoop wave-2 number 40) |
| From | `hadoop:OC-127` of the phase 1 OOM candidate list; covers its duplicate `hadoop:OC-130` (triage 2026-12-03, owner 2026-12-06), §1.2. Not absorbed: `U4` (`OC-124`; the names an *accepted* ACL leaves in `SerialNumberManager`, a retained holder) |
| Phase-1 case file | [`AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/cases/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous.md) (order 32); `OC-130` came from its twin [`…-MAX_ENTRIES-2--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/cases/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous.md) (order 33) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`, commit `84e8b89ee2e`, `~/hadoop-3.4.2`); shaded protobuf 3.25 (`hadoop-thirdparty` 1.4.0, `hadoop-shaded-protobuf_3_25-1.4.0.jar`), generated code from protoc 3.23.4. Stage 2: Yang's MacBook (macOS, arm64, Azul Zulu 8, 32 GB), the Hadoop 3.4.2 distribution built there from source (`HANDOFF-Yang.md` §3); the shipped-default-heap arms on a Linux node (§2.8, pending) |
| Stage 1 (design) | OOM-agent stage-1 session launched by Jingsong's session, 2026-12-11 (owner decision of 2026-12-11: Jingsong's session writes this design; work notes, JIRA JSON and harness sketches written outside the repository under `~/yang-oc127/`) |
| Stage 2 (verify) | run 2026-12-11/12 on Yang's Mac from the frozen design (20 counted arms; §3). I2 not run, T-8G-U not reached, search stop rule defective (§4). Readings written; owner calls (a)–(d) in §4 pending |
| Verdict | `pending` |
| Client type | malicious — hand-built `setAcl` frames carrying ≈ 16.8 M entries (524,000 × the documented 64), sent in parallel on purpose; no ordinary use or mistake produces such a spec (an accidental thousands-entry spec costs MB) |

## Summary

- **Conclusion (stage 2):** `pending`.
- **Hypothesis under test (stage 1):** the three ClientProtocol calls that carry an ACL spec are decoded in full in the
  IPC handler before anything looks at the spec. `ProtobufRpcEngine2` parses the request (`ProtobufRpcEngine2.java:613`,
  `RpcWritable.java:119-135`; protobuf grows the `aclSpec` list without a count limit), the server-side translator
  converts every `AclEntryProto` into an `AclEntry` (`ClientNamenodeProtocolServerSideTranslatorPB.java:1590-1593`,
  `:1542-1546`, `:1554-1559` → `PBHelperClient.java:1216-1229`), and only then, under the namesystem write lock and after
  the ACL-flag, safe-mode, path and owner checks, does `AclTransformation.ValidatedAclSpec` sort the whole list and call
  `checkMaxEntries` (`AclTransformation.java:462-466`, `:319-331`; cap 32 access + 32 default, `:64`). The only earlier
  bound is the frame size, `ipc.maximum.data.length` = 128 MiB of **wire** bytes (`Server.java:2446-2459`). A minimal
  entry costs 8 wire bytes and ≈ 88.3 B of heap, so one 128 MiB call holds ≈ 1.50 GiB (12.0 × the frame) until the
  `AclException` is thrown; with one unknown varint field per entry (10 wire bytes) ≈ 297 B and 3.84 GiB (30.7 ×). Every
  one of the 10 handlers can hold one such call, so a client with a few connections exhausts a 1–8 GiB NameNode heap.
- **Direction:** **bypass · late check** — the capacity control (`MAX_ENTRIES`) exists and is enforced (K, the entry count
  in the `AclException`, is reported and far above C = 32), but it runs after the memory it is meant to protect is spent
  (U, the decoded entries in the heap, ≫ C): U > C with K > C. Relative to `ipc.maximum.data.length` it is also an
  accounting mismatch (wire bytes counted, 12–31 × that held). The code comment at `AclTransformation.java:449-460` states
  the intent this misses: the up-front count exists "so that we don't run a lot of expensive transformation logic while
  holding the namesystem lock for an attacker who intentionally sent a huge ACL spec".
- **Design in one line:** NameNode only (no DataNode) on the Mac over loopback; a raw-socket client sends prebuilt
  `setAcl` frames on N ≤ 10 connections, one outstanding call each; main arm 2 GiB, N = 1 then 2 (3 runs), plus 1 GiB
  N = 1 (3 runs) and an upward search to 4 and 8 GiB; matched control CA (same frame bytes, 4 entries); causal intervention
  I1 (a pre-decode count guard in `ProtobufRpcEngine2`, built as a javac jar overlay); an honest second client as the
  harm-to-others probe; shipped-default-heap arms (≈ 30.0 GiB) pending on a Linux node.

## 1. Candidate

### 1.1 The candidate rows (quoted from `phase1-oom-candidates.md` on 2026-12-11)

> `| OC-127 | 2026-11-25 | `AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous` | guided | NameNode IPC handlers: deserialized ACL spec (AclEntryProto list + converted AclEntry list) in setAcl/modifyAclEntries/removeAclEntries before AclTransformation.checkMaxEntries [details](runs/p1-hadoop-2026-11-24.md#oc-127) | CP-11, CP-1, CP-7, CP-13 | open |`

> `| OC-130 | 2026-11-25 | `AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous` | autonomous | NameNode RPC handler: decoded ModifyAclEntries/SetAcl/RemoveAclEntries request (AclEntryProto list + PBHelperClient.convertAclEntry ArrayList<AclEntry>) before AclTransformation.ValidatedAclSpec counts entries [details](runs/p1-hadoop-2026-11-24.md#oc-130) | — | duplicate of OC-127 (triage 2026-12-03; owner 2026-12-06) |`

The phase-1 details (`runs/p1-hadoop-2026-11-24.md` §OC-127 and §OC-130) claim: 8 wire bytes per entry and ≈ 88–90 B of
heap (≈ 11 ×), ≈ 16.8 M entries and ≈ 1.5 GB per 128 MiB call; 10 handlers ≈ 15 GB, plus up to 1,000 queued raw
requests; any client, any path, even with ACLs disabled; OC-130 adds "array copy + TimSort temp" and notes WebHDFS is
limited by the 64 KiB header. The handoff row (`HANDOFF-Yang.md` §2) reads "~128 MiB per call × handlers. Any user name;
HDFS only, no YARN".

Checked against the pinned source for this design (§2.1):

- **Holds:** the per-entry cost (≈ 88.3 B, §2.1 table); decode and conversion before the flag, owner and count checks
  (`ProtobufRpcEngine2.java:613`, `PBHelperClient.java:1216-1229`, `FSDirAclOp.java:137/:142`, `AclTransformation.java:462-466`);
  any user name, any path, ACLs disabled or not; WebHDFS is not a route (`HttpServer2.java:144`, 64 KiB request headers).
- **Wrong or imprecise (corrections, not design inputs):**
  1. "~15 GB for 10 handlers" is right for valid minimal entries but is **below** the shipped default heap of the node
     (¼ of 125 GiB ≈ 30.0 GiB): valid entries alone cannot exhaust the default heap with ≤ 10 handlers. Doing that needs
     the crafted unknown-field shape U (3.84 GiB per call, §2.4) or queued frames (a separate holder, §1.2).
  2. There is **no array copy** in the sort: `Collections.sort` on the converter's `ArrayList` sorts its backing array in
     place (JDK 8 `ArrayList.sort` → `Arrays.sort(elementData, 0, size, c)`); TimSort's temporary array is at most n/2
     references and only when runs are merged (none for an all-equal spec).
  3. The handoff's "~128 MiB per call × handlers" understates the holder: 128 MiB is the frame; the call holds ≈ 1.5 GiB.
  4. The `UnknownFieldSet` of a valid entry is the shared default instance (0 B per entry); unknown fields cost only in the
     crafted shape U (≈ 209 B per entry).

### 1.2 Duplicates and what this design covers

- **OC-130** (twin phase-1 case, order 33): same requests, same holder (the decoded `AclEntryProto` list and the converted
  `ArrayList<AclEntry>`), same late check. Covered here; the triage and owner already marked it a duplicate.
- **Not covered:**
  - **queued frames** (OC-126(b) shape, `ipc.maximum.data.length` × `callQueue`): with more connections than free
    handlers each waiting call holds its 128 MiB frame in the call queue (≤ 1,000 calls, `Server.java:3326-3330`). That
    is the frame holder of the IPC layer, not the late check; this design keeps N ≤ 10 = handlers and one outstanding call
    per connection so that no frame waits in the queue (§2.5), and records `CallQueueLength` to show it.
  - **U4** (`OC-124`): names of an *accepted* ACL kept forever in `SerialNumberManager`; different holder, retained.
  - **missing-required-field and invalid-enum specs**: a spec whose entries lack a required field makes protobuf build the
    whole message and then throw `UninitializedMessageException`, whose constructor lists every missing field path as a
    `String` (`AbstractParser.checkMessageInitialized` → `AbstractMessage.newUninitializedMessageException` →
    `MessageReflection.findMissingFields`, checked with `javap` on the shaded 3.25 jar); invalid enum values go to
    `mergeUnknownVarintField`. A different (string-building) holder in protobuf itself; not designed, open point (3).
  - **write-lock monopoly**: the sort runs under the namesystem write lock and the comparator allocates on every compare
    (`AclTransformation.java:248-260`); a spec that is not already ordered costs O(n log n) compares under the lock. A
    service-loss shape, not an OOM; measured once as a diagnostic in R0(c), not counted; open point (2).

### 1.3 Phase-1 case and stage 4

- Phase-1 case (`…MAX_ENTRIES--autonomous.md`, A3 "Transient input") already notes that the whole spec is deserialized
  before the pre-check.
- Phase-1 stage 4 (`stage4-runtime-verification/results/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous.md`,
  2026-11-25, `pc72`, NameNode `-Xmx1g`, Parallel GC): **true positive** for the *capacity* claim (`caps` in both tiers):
  specs of k ≤ 1,000 entries are rejected with no heap or edit change. Heap was read with `histo:live` **after** the calls,
  so the transient decode was never observed; k ≤ 1,000 is 16,800 × smaller than one frame allows. The `-2` result
  covers k ≤ 40 at `MAX_ENTRIES` 32 / 16 / 8. Both confirm the count check and its message (used here as K); neither says
  anything about U. Leads only; every fact in §2 was re-read at the pinned source.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-11 of `issues.apache.org/jira` REST search, `project in (HADOOP, HDFS, YARN, MAPREDUCE) AND …`;
requests ≥ 3 s apart; the JSON relied on is under `jira/` (q1–q13 plus the issues read in full).

| # | Query (after the project clause) | Hits | Relevant |
|---|---|---|---|
| q1 | `text ~ "ValidatedAclSpec"` | 2 | HADOOP-10213, HDFS-11531 — neither about size |
| q2 | `text ~ "AclTransformation"` | 19 | HDFS-5673, HDFS-7582, HDFS-7447, HDFS-5617, HDFS-4685 … — design of the cap |
| q3 | `"ACL spec"` AND (memory OR heap OR OOM) | 5 | none about decode size |
| q4 | ACL AND entries AND (`"limit"` OR `"max"`) (reserved words quoted) | 4 | HDFS-5617, HDFS-15248, HDFS-7582, HDFS-7447 |
| q5 | `setAcl` AND OOM | 0 | — |
| q6 | `modifyAclEntries` AND (memory OR heap OR OOM OR DoS) | 3 | none |
| q7 | `convertAclEntry` OR `AclEntryProto` | 1 | HDFS-6570 — unrelated |
| q8 | `"ipc.maximum.data.length"` | 12 | HADOOP-16452, HDFS-10312, HADOOP-19922 … — frame limit |
| q9 | RPC / IPC AND OOM | 2 | HADOOP-6460, HDFS-17096 — other holders |
| q10 | protobuf AND repeated AND (OOM OR DoS) | 6 | HDFS-7435 … — block reports |
| q11 | HDFS AND DoS | 1 | HDFS-945 |
| q12 | namesystem lock AND ACL AND (sort OR huge OR large) | 2 | HDFS-5673, HDFS-10285 |
| q13 | NameNode AND OOM AND RPC request size | 2 | HDFS-4940, HDFS-17953 — other holders |

Read in full:

- **HDFS-5617** (Duplicate of HDFS-5673): "The number of entries in a single ACL must be capped at 32." **HDFS-7447** (Not A
  Problem): the design document's reason for the cap, quoted by Harsh J, is "to simplify management, and to limit resource
  consumption … more memory". **HDFS-7582** (Fixed 2.8.0): the cap per scope (32 access + 32 default).
- **HDFS-5673** "Implement logic for modification of ACLs" (Fixed, HDFS-4685 branch), review of 2013-12-18: Haohui Mai
  "n is fairly small in this case (n < 32)"; Chris Nauroth "All ACL spec operations still start with an O(NlogN) sort" —
  the review assumed n is already bounded when the sort runs; nobody discusses the decode before it.
- **HDFS-945** (Duplicate), Todd Lipcon 2010: "Malformed packets (it's probably not too hard to find a spot where you can
  make the NN allocate way too much memory and crash some important thread)" — the general concern, no ACL path.
- **HADOOP-9441** (Open): IPC frame DoS; suggests `CodedInputStream#setSizeLimit()`. **HDFS-10312** (Fixed 2.8.0): the
  protobuf 64 MB decode limit on block reports is overridden by `ipc.maximum.data.length` — the frame limit is the only
  bound on decode size. **HADOOP-19922** (Open): a warning threshold for large RPC requests (logging only).
- Also fetched for context: HDFS-4685, HDFS-5758, HDFS-5612, HDFS-5618 (ACL feature umbrella, persistence).

Git history (`~/jira-s3/hadoop-history.git`, trunk `4593f374309` of 2026-12-08): the commits after 3.4.2 that touch
`AclTransformation`, `FSDirAclOp`, the server translator, `PBHelperClient` or `ProtobufRpcEngine2` (HADOOP-19864,
HADOOP-19521, HDFS-17650, HADOOP-19361/19362, HDFS-17641, HDFS-17331) are unrelated; trunk still converts in the translator
and sorts before counting. **Prior-art verdict: `new`** (no exact or partial issue; related issues only). Stage 3-a
re-checks.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **bypass · late check**; technique note: [`bypass-playbook.md`](../../../bypass-playbook.md) "late check")

All paths relative to `~/hadoop-3.4.2`; `Server.java` = `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java`.

1. **Reader: one frame up to 128 MiB of wire bytes.** The single IPC Reader (`ipc.server.read.threadpool.size` = 1,
   core-default.xml:2577) reads the 4-byte length, checks it against `maxDataLength` (`checkDataLength`, `Server.java:2446-2459`;
   `ipc.maximum.data.length` = 134217728, core-default.xml:2585-2590, `Server.java:3323-3324`; the property's doc: larger
   frames "are rejected … immediately to avoid possible OOMs") and allocates the frame, `ByteBuffer.allocate(dataLength)`
   (`:2544`). When it is complete (`:2550-2555`) `processOneRpc` → `processRpcRequest` (`:2869-2884`) wraps it with
   `buffer.newInstance(rpcRequestClass)`; `RpcWritable.Buffer.readFrom` keeps a slice of the frame and parses **nothing**
   of the payload (`RpcWritable.java:162-168`). The `RpcCall` (`:2925`) holds the request, so the frame stays live for the
   whole call; `internalQueueCall` → `callQueue.put` (`:3116`) blocks the Reader when the queue is full
   (`maxQueueSize` = 10 handlers × 100 = 1,000, `:3326-3330`). No authentication or authorization step at defaults
   (`hadoop.security.authentication` = simple, core-default.xml:119; `hadoop.security.authorization` = false, :83): the
   connection context names any user.
2. **Handler: full decode.** `Handler.run` (`:3152`) → `RpcCall.run` (`:1235-1250`) → `ProtoBufRpcInvoker.call`
   (`ProtobufRpcEngine2.java:548-574`, parses only the `RequestHeaderProto`) → `call(...)` (`:599-613`):
   `Message param = request.getValue(prototype);` at `:613`. `RpcWritable.ProtobufWrapper.readFrom`
   (`RpcWritable.java:119-135`) makes a `CodedInputStream` over the frame array with no size limit set (protobuf's
   `DEFAULT_SIZE_LIMIT` = `Integer.MAX_VALUE`) and calls `parseFrom`. In the shaded 3.25 runtime
   `SetAclRequestProto$Builder.mergeFrom`, case 18 (field 2), reads one `AclEntryProto` with `readMessage(PARSER)`,
   then `ensureAclSpecIsMutable` (`new ArrayList(…)`) and `List.add` — the list grows by 1.5 ×, there is no count limit
   (checked with `javap -c` on `hadoop-hdfs-client-3.4.2.jar`). Same shape for `ModifyAclEntriesRequestProto` and
   `RemoveAclEntriesRequestProto` (`acl.proto:69-101`, field 2 `repeated AclEntryProto aclSpec`).
3. **Translator: full conversion.** `ClientNamenodeProtocolServerSideTranslatorPB` setAcl `:1590-1593`, modifyAclEntries
   `:1542-1546`, removeAclEntries `:1554-1559` (all in `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/protocolPB/`)
   call `server.<op>(req.getSrc(), PBHelperClient.convertAclEntry(req.getAclSpecList()))`: the conversion is an argument,
   so it runs before the NameNode method; `req` (with its list) stays live while the call runs.
   `PBHelperClient.convertAclEntry` (`hadoop-hdfs-project/hadoop-hdfs-client/.../protocolPB/PBHelperClient.java:1216-1229`)
   makes `Lists.newArrayListWithCapacity(aclSpec.size())` and, per entry, an `AclEntry.Builder` (garbage) and an
   `AclEntry` (`AclEntry.java:41-44`: type, name, permission, scope; the enums are singletons via `castEnum`, `:1147-1149`).
4. **NameNode: every check comes after.** `NameNodeRpcServer` setAcl `:2219-2222` (modify `:2193-2197`, remove `:2200-2204`;
   `checkNNStartup`) → `FSNamesystem.setAcl` `:8064-8086` (`checkOperation`, `writeLock()` `:8071`,
   `checkNameNodeSafeMode`, `FSDirAclOp.setAcl` `:8075`; modify `:7966-7989`, remove `:7991-8014`) →
   `FSDirAclOp.setAcl` `:133-151`: `checkAclsConfigFlag` `:137` (`:200-207`; `dfs.namenode.acls.enabled`), `resolvePath`
   `:141`, `checkOwner` `:142`, `unprotectedSetAcl` `:143` → `AclTransformation.replaceAclEntries` → `new ValidatedAclSpec`
   (`AclTransformation.java:199-201`; merge `:137-139`, filter `:79-81`).
5. **The late check.** `ValidatedAclSpec(List<AclEntry>)` (`AclTransformation.java:444-466`): `Collections.sort(aclSpec,
   ACL_ENTRY_COMPARATOR)` at `:463`, **then** `checkMaxEntries(new ScopedAclEntries(aclSpec))` at `:464`
   (`ScopedAclEntries.java:47-55`, `subList` views after an O(n) pivot scan, `:87`). `checkMaxEntries` (`:319-331`) throws
   `AclException("Invalid ACL: ACL has <n> access entries, which exceeds maximum of 32.")` (`:323-325`; default entries
   `:327-329`), `MAX_ENTRIES = 32` (`:64`; documented as 32 + 32 in `HdfsPermissionsGuide.md:224`). The exception unwinds
   (`FSNamesystem` logs the audit event and releases the lock) and `RpcCall.run` returns it to the client
   (`Server.java:1248`, `populateResponseParamsOnError` `:1279-1300`). Only then do the request, the proto list and the
   converted list become garbage.
6. **What an OOM does.** In a handler, `RpcCall.run` catches the `Throwable` (`Server.java:1248`) and sends
   `RemoteException(java.lang.OutOfMemoryError)` to whichever client's call it was; the NameNode stays up. In the Reader —
   the next 128 MiB `ByteBuffer.allocate` at `:2544` while handlers hold decoded specs — `doRead` catches only `Exception`
   (`:1641-1671`), so the `OutOfMemoryError` reaches `doRunLoop`'s `catch (Throwable)` → `LOG.error("Bug in read selector!")`
   and `ExitUtil.terminate(1, …)` (`:1522-1524`): **the NameNode exits**. In `FSEditLogAsync` (another user's edit) the
   journal failure path also exits. Which thread meets the OOM first is not predictable from source (§2.7).
7. **Write lock.** The sort (step 5) runs with the namesystem write lock held (`FSNamesystem.java:8071`;
   `FSDirectory.writeLock` is only an assert, `FSDirectory.java:271-273`). The comparator builds two `Ordering.explicit(…)`
   and one `Ordering.natural().nullsFirst()` on every compare (`AclTransformation.java:248-260`; estimated ≈ 0.4 KB of
   garbage per compare). For an all-equal spec TimSort makes n − 1 compares; for a mixed spec O(n log n). A hold
   ≥ 5,000 ms is logged (`FSNamesystemLock.java:312`, `:339-343`; `dfs.namenode.write-lock-reporting-threshold-ms`,
   hdfs-default.xml:3486-3487).

**Per-entry heap, JDK 8, compressed oops** (12-byte header, 8-byte alignment; field lists from `javap -p` on the shipped jars;
model in `scripts/arith.py`):

| Object (per entry) | Shape A (valid, 8 wire B: `12 06 08 00 10 00 18 05`) | Shape U (A + unknown varint field 5, 10 wire B) | Lifetime |
|---|---|---|---|
| `AclEntryProto` (header 12, `bitField0_`, `type_`, `scope_`, `permissions_`, `memoizedHashCode`, `memoizedSize` 6 × 4, `name_` and `unknownFields` refs 2 × 4, `memoizedIsInitialized` 1 → 45 → 48) | 48 B | 48 B | call |
| its `UnknownFieldSet` | 0 (shared default instance) | 208 B (`UnknownFieldSet` 16 + `TreeMap` 48 + `TreeMap$Entry` 40 + `Field` 32 + `ArrayList` 24 + `Object[1]` 24 + unmodifiable wrapper 24) | call |
| `name_` | 0 (shared `""`) | 0 | — |
| proto list slot (`ArrayList`, capacity 17,937,985 after 1.5 × growth for 16.78 M) | ≈ 4.3 B | ≈ 4.3 B (≈ 5.3 B, capacity / 13.42 M) | call |
| `AclEntry` (header 12 + 4 refs → 28 → 32) | 32 B | 32 B | call |
| converted list slot (exact capacity) | 4 B | 4 B | call |
| `AclEntry.Builder`, comparator `Ordering`s, protobuf builder temporaries | garbage | garbage | — |
| **total per entry** | **≈ 88.3 B** | **≈ 297.3 B** | |

Per call (frame bytes included; 40 B RPC header + 59 B request header + 15 B `src` = `/user/mallory`):

| Shape | n per 128 MiB frame (max / design) | P_call (held at the count check) | × frame | Peak after the parse, before conversion |
|---|---|---|---|---|
| A | 16,777,201 / 16,777,000 | 1,615,236,112 B = 1,540.4 MiB = **1.504 GiB** | 12.0 | 789.5 MiB |
| U | 13,421,761 / 13,421,000 | 4,124,894,112 B = 3,933.8 MiB = **3.842 GiB** | 30.7 | 3,161.6 MiB |

While the list grows, the old and new backing arrays coexist for one step (11,958,657 → 17,937,985 slots: ≈ 46 + 68 MiB);
included in the parse peak.

**Client side.** The stock client checks nothing on the way out: `DistributedFileSystem.setAcl` (`:2833`) →
`DFSClient.setAcl` (`:2794-2807`) → `ClientNamenodeProtocolTranslatorPB.setAcl` (`:1270-1281`; modify `:1238-1244`) →
`PBHelperClient.convertAclEntryProto` (`:1392-1407`, one `AclEntryProto` per entry); `Client.sendRpcRequest`
(`Client.java:1159-1189`) has no request-length check (only responses are checked, `:1937`, `ipc.maximum.response.length`).
So an ordinary `FileSystem.setAcl(path, Collections.nCopies(n, entry))` sends the spec; it needs ≈ 1.0–1.5 GB of client
heap per call in flight (n `AclEntryProto` + lists + the serialized 128 MiB frame); `-Xmx3g` for one call. The stock route
is shown once (R0(a)); the counted arms use a raw-socket client (`harness/AclFlood.java`) that builds one frame and
shares it read-only across its connections, so the client holds ≈ 128 MiB whatever N is (`-Xmx512m`), and so that shape U
(unknown fields, which the stock client cannot emit) and the matched control can be sent byte-exactly.

**Cheapest trigger.** Any user name (simple auth; no Kerberos, no service ACL at defaults), any path, ACLs on or off: the
memory is spent in steps 2–3, before steps 4–5. The counted arms use the attacker's own directory `/user/mallory` so that
calls reach the count check and K is reported; X-OFF and X-NON (§2.8) show that the flag and the owner do not matter.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 decoded spec** (`SetAclRequestProto.aclSpec_` list of `AclEntryProto`; converted `ArrayList<AclEntry>`) | handler, steps 2–3 (`ProtobufRpcEngine2.java:613`, `PBHelperClient.java:1216-1229`); garbage when the call ends | **none before the decode**; `MAX_ENTRIES` (D3) after it | one per call in a handler; ≤ 10 handlers (`dfs.namenode.handler.count`, hdfs-default.xml:970-971) | none | the call (seconds to minutes) | NameNode Java heap (U) |
| **D2 frame** `byte[]` | Reader, `Server.java:2544`; live through the call (`RpcCall`, `:2925`) | `ipc.maximum.data.length` 134217728 B per frame (wire) | one per call received; queued calls keep theirs (≤ 1,000, `:3326-3330`) | none in bytes | the call | heap (K_bytes: `ReceivedBytes`) |
| **D3 entry cap** `AclTransformation.MAX_ENTRIES` | `ValidatedAclSpec` `:462-466` → `checkMaxEntries` `:319-331` | ≤ 32 access + ≤ 32 default entries per spec, hard | per call | — | — | (K: n in the `AclException`) |
| **D4 ACL flag** `dfs.namenode.acls.enabled` | `FSDirAclOp.java:137` | true at defaults (hdfs-default.xml:602-607) | per call | — | — | acts after D1 |
| **D5 owner / path / safe mode** | `FSDirAclOp.java:141-142`, `FSNamesystem.java:8071-8075` | permission model | per call | — | — | acts after D1 |
| **D6 call queue** | `Server.java:3116`, `ipc.server.handler.queue.size` 100 (core-default.xml:2508) | ≤ 1,000 waiting calls | per server | count, not bytes | — | not reached here (N ≤ 10, one call each) |
| **D7 connections** `ipc.server.max.connections` | 0 = unlimited (core-default.xml:3848); `ipc.backoff.enable` false | none | per server | — | — | — |
| **D8 write-lock reporting** | `FSNamesystemLock.java:312` | logs only (≥ 5,000 ms) | — | — | — | not a control |
| **D9 OOM handling** | `RpcCall.run` `Server.java:1248`; Reader `:1522-1524` (exit); `FSEditLogAsync` | not a control: acts after the OOM | — | — | — | — |

Leads used only as leads: phase-1 stage 4 (§1.3) confirmed D3 and its message. Every row was re-read at the pinned source.

### 2.3 Configuration and budget audit

- **Build:** Yang's Mac distribution of Hadoop 3.4.2 built from source (`HANDOFF-Yang.md` §3; record its path and the
  `hadoop version` output and source commit), one copy per run under `~/yang-oom/runs/B40/<run>/` (or the setup folder
  the Mac session actually uses; record it). No patch in any arm except I1 and I1-U, which add one overlay jar (§2.8).
- **JDK and GC:** Azul Zulu 8 for macOS arm64. The shipped `hadoop-env.sh` sets no GC flag → JDK 8 server default
  **Parallel GC** (`NewRatio=2`, `SurvivorRatio=8`, `UseGCOverheadLimit` on, adaptive sizing on); compressed oops
  (heap < 32 GiB). Record `jcmd <pid> VM.flags`. Heap set per arm with `HADOOP_NAMENODE_OPTS=-Xmx<H>` only (no `-Xms`).
- **Capacity constraints at shipped defaults (V6), all arms except where §2.8 names one change:**
  `ipc.maximum.data.length` = 134217728; `ipc.server.read.threadpool.size` = 1; `ipc.server.handler.queue.size` = 100;
  `ipc.server.max.connections` = 0; `ipc.backoff.enable` = false; `ipc.maximum.response.length` = 134217728;
  `dfs.namenode.handler.count` = 10; `dfs.namenode.service.handler.count` = 10 (no service RPC address);
  `dfs.namenode.acls.enabled` = true; `AclTransformation.MAX_ENTRIES` = 32 (constant);
  `hadoop.security.authentication` = simple; `hadoop.security.authorization` = false;
  `dfs.namenode.write-lock-reporting-threshold-ms` = 5000. Record the effective values with
  `hdfs getconf -confKey <key>` for each.
- **Allowed non-capacity settings (recorded):** `fs.defaultFS = hdfs://localhost:8020`; `dfs.namenode.http-address =
  localhost:9870` (loopback only, like ports); `dfs.namenode.name.dir` and `hadoop.tmp.dir` under the run folder;
  `dfs.namenode.safemode.min.datanodes` stays 0 (default, hdfs-default.xml:1034-1035): with 0 blocks the thresholds are met
  and the NameNode leaves safe mode at start (`BlockManagerSafeMode.java:171-180`, `:583-599`), so **no DataNode** is
  started (the Mac sandbox's `sendfile(2)` failure does not matter; no operation of the attacker or the probe needs one).
- **Shipped-default heap:** with no `-Xmx` JDK 8 takes ¼ of RAM: ≈ 30.0 GiB on a 125 GiB Linux node (the reference
  deployment, `node-requirements.md`), 8 GiB on the 32 GB Mac. The 8 GiB Mac arms (T-8G-A, T-8G-U) therefore also equal the
  Mac's own JVM default (recorded, supporting); the reference default-heap arms (T-def) are `pending: run on a Linux node by
  Jingsong after the merge`.
- **Budget audit:** the only bound on D1 is D2 in wire bytes; D3, D4, D5 act after D1 is built; D6/D7 bound counts of calls
  and connections, not bytes, and are not reached. Aggregate: 10 handlers × P_call = 15.0 GiB (A) / 38.4 GiB (U) with no
  queued frame. No setting bounds D1 below the heap at defaults.

### 2.4 Ceiling arithmetic

Let H be `-Xmx`, B the NameNode's baseline after start and a full GC (≈ 40–100 MiB with an empty namespace; R0 records it),
N the number of calls decoded at the same time (≤ 10). The run reaches the OOM when B + N × P_call (plus at most one more
frame being read) exceeds what the heap can hold. Under Parallel GC the old generation is ⅔ H and the live set can spill
into the young generation after a full GC, so the bound lies between ⅔ H (lower) and H − H/30 (upper, survivor space and
alignment). N* = the smallest N that fails, band from those two bounds (`scripts/bands.py`; B = 40–100 MiB):

| H | ⅔ H / H − H/30 | Shape A: N* band | Shape U: N* band | Note |
|---|---|---|---|---|
| 1 GiB | 683 / 990 MiB | [1, 1] — one call fails during conversion (or the parse, if only ⅔ H is usable): the heap holds 5.4–9.8 M of the 16.78 M entries | [1, 1] (fails in the parse) | Mac |
| 2 GiB | 1,365 / 1,980 MiB | [1, 2]; point estimate 2 (one call fits only by spilling into the young generation, with heavy full GC) | [1, 1] | Mac, main |
| 4 GiB | 2,731 / 3,959 MiB | [2, 3] | [1, 1] | Mac |
| 8 GiB | 5,461 / 7,919 MiB | [4, 6] | [2, 3] | Mac (= Mac JVM default) |
| 16 GiB | 10,923 / 15,838 MiB | [8, 11] — 11 > 10 handlers: may not be reachable | [3, 5] | Linux, pending |
| 30.0 GiB (node default) | 20,480 / 29,696 MiB | [14, 20] — **not reachable** with ≤ 10 handlers (10 × P_A = 15.0 GiB) | **[6, 8]** | Linux, pending |

Controls (§2.8), same B: CA holds 2 W per call (the frame plus protobuf's copy of the unknown filler field as a
`ByteString`): 512 MiB + B at N = 2, 1,024 MiB + B at N = 4. I1 holds the frames only: 256 MiB + B at N = 2. I2 (16 MiB
frames): n = 2,097,137, P_call ≈ 194 MiB, ≈ 388 MiB + B at N = 2.

Mac memory, worst arm: NameNode 8 GiB + attacker 0.5 GiB + probe 0.25 GiB + JVM overheads ≈ 9.5 GiB; R0(a) adds the
stock client at 3 GiB (≈ 12 GiB). 32 GB is never near; stage 2 requires ≥ 14 GB free (`vm_stat`) before each 8 GiB run.

### 2.5 Workload and environment

**Processes (all on the Mac, loopback only, started one by one, nothing left running after a run):**

- **Victim:** one NameNode, `hdfs namenode -format` fresh per run, `hdfs --daemon start namenode` with
  `HADOOP_NAMENODE_OPTS="-Xmx<H> <instrument flags §2.6>"`, run by the Mac user (the HDFS superuser). After start:
  as the superuser `hdfs dfs -mkdir -p /user/mallory /user/victim` and `-chown mallory /user/mallory`,
  `-chown victim /user/victim`. No DataNode, no other daemon.
- **Probe (harm to others):** `harness/NnProbe.java` (U4's probe) with the stock client as user `victim`
  (`HADOOP_USER_NAME=victim`, `-Xmx256m`), started 30 s before the attacker and stopped 60 s after it: every 1 s
  `getFileStatus("/")`, `mkdirs` + `delete` of `/user/victim/p<seq>`, and a 4-entry `setAcl` on `/user/victim/q`; one
  line per round with each op's result and latency.
- **Attacker:** `harness/AclFlood.java`, raw `java.net.Socket`, user `mallory`, `-Xmx512m`. Per connection: header
  `hrpc` 9 0 0 (auth NONE), a connection-context frame (call id −3, effective user `mallory`), then call frames: 4-byte
  length + delimited `RpcRequestHeaderProto` + delimited `RequestHeaderProto` (method, `org.apache.hadoop.hdfs.protocol.ClientProtocol`,
  version 1) + the shared prebuilt delimited request. **One outstanding call per connection** (send, read the reply, log
  it, `--gap`, next), N ≤ 10 connections, so at most N frames are on the server and none waits in the call queue.
  Shapes: **A** (default, n = 16,777,000 user::r-x entries, frame 134,216,118 B), **U** (n = 13,421,000, frame
  134,210,118 B), **CA** (4 legal entries user::rwx, user:alice:r-x, group::r-x, other::r-x + unknown field 15 filled with
  `x` to A's exact frame length). `--pattern sorted` (all entries equal; all arms) or `alternate` (scope alternating;
  R0(c) only). Output: JSON lines (`start`, `conn`, `reply` with the reply class and message, `first_oom`, `conn_done`,
  `conn_error`, `end`).
- **Stock client (R0(a) only):** `harness/StockAcl.java`, `FileSystem.setAcl("/user/mallory", Collections.nCopies(16,700,000,
  user::r-x))` as `mallory`, `-Xmx3g`; n a little below A's so the stock headers fit.

**Run sequence (stage 2 compiles the sketches with `javac -cp "$(hadoop classpath)"` and checks them in R0 first; no
native binaries):**

- **R0 diagnostic (1 NameNode at 8 GiB, not counted, ≤ 40 min):** (a) StockAcl once → the reply is the `AclException`
  with n = 16,700,000; GC log shows the rise of ≈ P_call; (b) AclFlood A sorted, N = 1, 3 calls, with
  `jcmd <pid> GC.class_histogram` every 2 s during calls (the per-call peak counts of `AclEntryProto` and `AclEntry`;
  calibrates P_call and B); test `hprof-histo.py` on one `jmap -dump:live` taken mid-call against the histogram of the
  same moment; (c) AclFlood A **alternate**, N = 1, 1 call, probe running: write-lock hold (the NameNode's lock WARN and the
  probe's `mkdel` stall), ≤ 10 min, killed at the limit and recorded (`≥ 10 min`); (d) AclFlood U, N = 1, 1 call;
  (e) AclFlood CA, N = 2, 3 calls each (reply OK; heap per call ≈ 2 W). R0 fixes B, the per-call duration d (used for
  the budgets) and confirms K. If R0 shows the harness wrong (O5), fix it and repeat R0 before any counted run.
- **Counted arms:** §2.8. Between runs: stop the NameNode, check `jps` and `ps` show no Hadoop JVM, delete the name
  directory, start the next run from a fresh format.
- **Upward N-search (T-4G-A, T-8G-A, T-8G-U):** N steps 1, 2, 3, 4, 6, 8, 10, each step 3 call rounds or 180 s, whichever
  first, then the next step on the same NameNode; stop at the first OOM (record N, the round and the site) + 5 calls.

### 2.6 Instruments

- **GC (U over time):** `-Xloggc:<run>/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime`;
  `jstat -gc <pid> 1000` (old-gen used, full-GC count and time); `ps -o rss= -p <pid>` every 1 s.
- **Holder (U independent of K):** `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/` in the 1 and 2 GiB arms
  (dumps ≤ 2 GiB), analysed with `harness/hprof-histo.py` (instance counts of `AclEntryProto`, `AclEntry`,
  `UnknownFieldSet*`, `TreeMap*`, the big `Object[]` and `byte[]` arrays with their lengths), then deleted (keep size,
  sha256 prefix and findings). At 4 and 8 GiB no dump: GC log plus `jcmd GC.class_histogram` at start, after the first
  OOM and at the end. Fallback if `jcmd` cannot attach on the Mac: `jinfo -flag +PrintClassHistogramAfterFullGC <pid>`
  (a manageable flag in JDK 8) or the same flag on the command line, read from the `.out` file.
- **K (what the controls count):** the `AclException` message per reply ("ACL has <n> access entries"); the NameNode
  JMX `Hadoop:service=NameNode,name=RpcActivityForPort8020` (`ReceivedBytes`, `CallQueueLength`, `NumOpenConnections`,
  `RpcProcessingTimeAvgTime`) via `http://localhost:9870/jmx` every 5 s.
- **Endpoint and site:** the attacker's `reply` lines (`RemoteException` class and message); the NameNode log and `.out`
  (`OutOfMemoryError` stacks, `Bug in read selector!`, journal errors, the write-lock WARN); `jps` and the process exit
  status.
- **Harm to others:** the probe log (per-round result and latency of its three ops).
- **Platform hygiene (void rule):** `vm_stat` (swapins, swapouts, pages free / compressed) and `sysctl vm.swapusage`
  before and after every run and every 10 s during it; `caffeinate -i` for the whole stage; on power; no other heavy
  program. Any rise of swapouts during a counted run voids it (O8).

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).**

- **R0:** (a) the stock call returns `RemoteException(org.apache.hadoop.hdfs.protocol.AclException)` "Invalid ACL: ACL has
  16700000 access entries, which exceeds maximum of 32." within 120 s; (b) per call the histogram peaks at
  16,777,000 ± 0 `AclEntryProto` and up to 16,777,000 `AclEntry`, the old-gen rise is P_call ± 10 % (1.39–1.69 GiB), and
  after the reply and a full GC the heap returns to B ± 20 MiB; d (call duration at 8 GiB) between 5 and 120 s;
  (c) the write lock is held ≥ 5 s (WARN logged), most likely minutes, and the probe's `mkdel` stalls for as long (no
  OOM); (d) U's peak ≈ 3.84 GiB ± 10 %; (e) CA calls return OK with ≈ 2 W per call, no `AclEntryProto` count above 8 per call.
- **T-1G-A (N = 1):** every call ends with `RemoteException(java.lang.OutOfMemoryError: Java heap space)` (or
  `GC overhead limit exceeded`) from the handler, during the parse (`ProtobufRpcEngine2`/protobuf `ArrayList.grow`) or
  the conversion (`PBHelperClient.convertAclEntry`); 5/5 calls, 3/3 runs; the NameNode stays up; the dump shows
  `AclEntryProto` ≥ 5 M instances and the decoded spec ≥ 60 % of the used heap; between calls the heap returns to B. The
  probe has ≥ 1 round with an error or an op > 5 s per run.
- **T-2G-A (main, V1):** N = 1 phase: calls complete with the `AclException` (K = 16,777,000) under heavy full GC, or OOM
  (band [1, 2]); N = 2 phase: the first OOM within the first 3 rounds, 3/3 runs (N* ∈ [1, 2], point estimate 2). Site: a
  handler (caught; NameNode up) or the Reader allocating the other connection's frame (`Bug in read selector!`, NameNode
  exit status 1); both count; I expect a caught handler OOM in most runs and do not predict the split. Dump: decoded spec
  ≥ 60 % of the used heap. Probe: ≥ 1 affected round per run (error or op > 5 s); if the NameNode exits, every later
  probe round fails.
- **T-2G-U, T-4G-A, T-8G-A, T-8G-U:** O1 or O2 with N* in the §2.4 band (U at 2 GiB: call 1 fails in the parse; 4 GiB A
  [2, 3]; 8 GiB A [4, 6]; 8 GiB U [2, 3]).
- **Pending (Linux node):** T-16G-A N* ∈ [8, 11] (no OOM at N = 10 is O7, recorded as "≥ 10, not reachable");
  T-def-A no OOM with N ≤ 10 (heap peak ≤ B + 10 × P_A ≈ 15.1 GiB; boundary recorded); **T-def-U OOM with N* ∈ [6, 8], 3/3
  runs**.

| # | Observation | Reading |
|---|---|---|
| O1 | heap OOM (`Java heap space` or `GC overhead limit exceeded`) in an IPC handler during the decode, conversion or sort of an attacker call, caught, NameNode up; dump/histogram shows the decoded spec (`AclEntryProto` + `AclEntry` + their arrays) ≥ 60 % of the used heap | **mechanism confirmed; endpoint verified-OOM (handler, caught; counts per the 2026-12-06 ruling)** |
| O2 | first OOM elsewhere in the NameNode — the probe's handler, the Reader (`Bug in read selector!`, exit 1), `FSEditLogAsync` / journal (exit), another thread — while the decoded spec holds most of the heap | OOM confirmed with the holder; record the site and whether the NameNode exited (worse endpoint) |
| O3 | sustained full-GC thrash (≥ 90 % stop-the-world over ≥ 60 s) up to the arm's cap with no OOM | `verified-gap · service-loss` → retry (smaller H or larger N) |
| O4 | no amplification: R0(b) peak `AclEntryProto` count ≪ n, or the per-call rise ≤ 2 × the frame | mechanism refuted → false positive (if the load was reached) |
| O5 | calls rejected before the decode (`RpcException`/connection closed at `checkDataLength`, "Unknown method", auth error), or K in the reply ≠ n | invalid run: fix the harness, rerun |
| O6 | N* outside the §2.4 band, holder confirmed | O1/O2 with the arithmetic corrected (record B, d, generation sizes) |
| O7 | the largest N (10) reached without OOM where the band allows it (16 GiB A; default A) | boundary, recorded; not a refutation (the band says "may not be reachable") |
| O8 | Mac swapouts rise during a counted run, or the Mac sleeps | run void; repeat |
| O9 | `Requested array size exceeds VM limit`, or a NameNode exit not caused by an OOM | not counted (VM-limit ruling 2026-12-10); record; invalid run for the arm |

**Stopping budget.** Per counted run: the arm's call cap (or first OOM + 5 more attacker calls), then a 120 s hold with the
probe running; at most 5 min of attacker time per run (10 min for R0(c)); per-call client timeout 600 s. Whole stage 2:
≤ 25 runs including R0 and repeats of void runs, ≤ 6 h of Mac time. No heap above 8 GiB on the Mac. After every run: no
Hadoop JVM left (`jps`, `ps … NameNode`), attacker and probe stopped, name directory deleted, dumps analysed then deleted.

### 2.8 Controls and intervention

All at H = 2 GiB unless stated, same build and flags, fresh format, probe running.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-1G-A** test | 3 | defaults, H = 1 GiB | A, N = 1, 5 calls, gap 2 s | O1 on every call, 3/3 |
| **T-2G-A** test (main, V1) | 3 | defaults, H = 2 GiB | A, N = 1 × 3 calls, then N = 2 × 10 calls each | O1 (or O2) in 3/3, N* ∈ [1, 2] |
| **T-2G-U** test (crafted shape) | 1 | defaults, H = 2 GiB | U, N = 1, 3 calls | O1 on call 1 (parse) |
| **T-4G-A, T-8G-A, T-8G-U** upward search (V7) | 1 each | defaults | N-steps §2.5 | O1/O2 with N* per §2.4 |
| **T-16G-A, T-16G-U** | 1 each | defaults, H = 16 GiB | N-steps | `pending: run on a Linux node by Jingsong after the merge`; A [8, 11], U [3, 5] |
| **T-def-A** shipped heap | 1 | defaults, no `-Xmx` (≈ 30.0 GiB) | A, N-steps to 10 | `pending: run on a Linux node by Jingsong after the merge`; no OOM (O7), boundary |
| **T-def-U** shipped heap | 3 | defaults, no `-Xmx` (≈ 30.0 GiB) | U, N-steps to 10 | `pending: run on a Linux node by Jingsong after the merge`; O1/O2 in 3/3, N* ∈ [6, 8] — the largest budget that reaches the endpoint |
| **CA** matched payload (V2) | 3 | defaults, H = 2 GiB | CA frames — **same** length, same RPC path, method, user and path as A — N = 2 × 10 calls, then N = 4 × 5 calls | no OOM; every call OK; per-call heap ≈ 2 W; probe ≥ 99 % OK, no op > 1 s: the memory comes from the number of decoded entries, not from the frame bytes |
| **I1** intervention: count before decode (V4) | 3 | H = 2 GiB, **diagnostic overlay**: `harness/i1/oc127-i1.diff` applied to a copy of `ProtobufRpcEngine2.java` — before `request.getValue(prototype)` (`:613`) it scans the raw request of setAcl / modifyAclEntries / removeAclEntries, counts field-2 tags with `CodedInputStream.skipField` (no entry built) and throws `IOException("Invalid ACL: ACL spec has more than 64 entries …")` above 64 (= 2 × `MAX_ENTRIES`). Built on the Mac with plain `javac -cp "$(hadoop classpath)"` + `jar` (no Maven, no native code), used by `HADOOP_CLASSPATH=<jar> HADOOP_USER_CLASSPATH_FIRST=true` for the NameNode only (`hadoop-functions.sh:1353-1390`); diff and jar sha256 saved; the guard's WARN must appear on the first call (else the overlay did not load: O5) | same as T-2G-A (A; N = 1 × 3, N = 2 × 10) | no OOM; every attacker call rejected by the guard in < 1 s; heap peak ≤ B + 2 × 128 MiB + 64 MiB; probe ≥ 99 % OK — the same request with only the check moved before the decode no longer exhausts the heap |
| **I1-U** | 1 | as I1 | U, N = 1 × 3 (as T-2G-U) | no OOM, all rejected |
| **I2** shipped knob (supporting) | 1 | H = 2 GiB, `ipc.maximum.data.length = 16777216` (changed **only in this arm**, V6 exception) | A sized to 16 MiB frames (n = 2,097,137), N = 2 × 10; then one 128 MiB A frame | no OOM; K = 2,097,137 in every reply, per-call rise ≈ 194 MiB; the 128 MiB frame is refused by the Reader (connection closed) — the frame limit bounds U only through wire bytes (12 ×), and lowering it also caps every other RPC (block reports) |
| **X-OFF** trigger scope | 1 | H = 1 GiB, `dfs.namenode.acls.enabled=false` (only this arm) | A, N = 1, 3 calls | O1 on every call: the ACL flag (`FSDirAclOp.java:137`) comes after the decode; any call that completes would get the "ACLs disabled" error, not an OOM |
| **X-NON** trigger scope | 1 | H = 1 GiB, defaults | A to path `/` (owned by the superuser), N = 1, 3 calls | O1 on every call: owner check (`:142`) comes after the decode |

V-mapping: V1 = T-2G-A (3/3; T-1G-A 3/3 supporting; T-def-U 3/3 pending on Linux); V2 = CA (matched frame bytes);
V3 = `AclEntryProto` / `AclEntry` counts and the decoded-spec bytes in histogram and dump vs K (n in the `AclException` vs
C = 32; `ReceivedBytes` vs 128 MiB per frame); V4 = I1 (3/3; I1-U and I2 supporting); V5 = the first `OutOfMemoryError`
with its stack and the dump at 1 and 2 GiB, GC log and histograms at 4 and 8 GiB; V6 = every capacity setting default in
the T arms (§2.3); V7 = 1 and 2 GiB, searched upward to 4 and 8 GiB on the Mac; the shipped-default heap (≈ 30.0 GiB)
pending on Linux.

**Platform fields (V7), filled at stage 2 in §3:** `sw_vers`; `uname -m`; `sysctl -n machdep.cpu.brand_string`;
`sysctl -n hw.memsize`; `java -version` (Zulu build); `jcmd <pid> VM.flags` per arm; `sysctl vm.swapusage` and `vm_stat`
before/after; Hadoop build provenance (source commit, build command, the CSI-module note from `to-jingsong.md`);
whether the Claude Code sandbox was active (loopback only).

Open points for the owner (not design changes):

1. **3-b level.** The memory is spent before any authorization or permission check; at defaults (simple auth) the level by
   `node-requirements.md` wording may be "unauthenticated client" rather than "any user name". Stage 3-b decides.
2. **Write-lock monopoly** (§1.2): a mixed-order spec of ≈ 16.8 M entries is sorted under the namesystem write lock with an
   allocating comparator; R0(c) measures one hold. If it is minutes, it is a separate service-loss candidate.
3. **Missing-required-field / invalid-enum specs** (§1.2): protobuf's own `findMissingFields` string building; a different
   holder, possibly a new candidate.
4. A caught handler OOM counts (ruling 2026-12-06); the Reader exit (O2) would be the stronger endpoint if it occurs.

Stage 3-b note (not part of the design): the trigger is any `setAcl`/`modifyAclEntries`/`removeAclEntries` RPC to the
NameNode client port by any user name under `simple` auth (a claimed name, no OS account needed, any path); under Kerberos,
any authenticated principal.

`sha256 of §1–§2 at freeze: cef2a31340996b4a22c1b2bbd3742255bdeab60d1072ad8a71b2403a0a6ce489` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-11 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Run on Yang's MacBook (macOS 27.2.1, arm64, 32 GiB, Azul Zulu 8.0.514, Hadoop 3.4.2 `hadoop-3.4.2/` distribution from
`ENVIRONMENT.md`), 2026-12-11 23:26 to 2026-12-12 02:00. NameNode only, no DataNode, over `localhost:8020`. Run data
under `/tmp/yang-oom/runs/B40/runs/<arm>/` (outside the repo); each arm's `summary.env` and `phases.txt` are copied to
[`stage2-runs/`](stage2-runs/). Counted runs: **20** (plus R0, not counted; `runs/r0/`, its readings are not summarised
here). Swap-outs: 0 rise in all 19 arms with a summary (`swapouts_before` = `after` in every `summary.env`).

| Arm | Runs | Configuration | What the NameNode did | Prediction (§2.7) | Reading |
|---|---|---|---|---|---|
| T-1G-A | 3 | H = 1 GiB, A, N = 1, 5 calls | 5/5 calls per run return `RemoteException(OutOfMemoryError: Java heap space)` from the handler (`ArrayList.grow`, `Arrays.copyOf`); NameNode stays up; probe 0 error rounds, max op ≈ 12 s | O1 on every call, 3/3 | **as predicted (O1)** |
| T-2G-A | 3 | H = 2 GiB, A, N = 1 × 3 calls, then N = 2 × 10 | N = 1 phase: no reply within the 300 s process cap; the Reader thread OOMs (`Server$Connection.readAndProcess`, `Bug in read selector!`), NameNode exits (status 1). Probe fails from round ≈ 36 | O1 (or O2) in 3/3, N* ∈ [1, 2]; handler site most likely | **O2 (Reader site, NameNode exits), 3/3, N* = 1**. Band met; the site was not predicted |
| T-2G-U | 1 | H = 2 GiB, U, N = 1 × 3 | Call 1: `OutOfMemoryError: GC overhead limit exceeded` after 188 s (reply in the handler); the NameNode log also records an OOM in the background `LeaseManager`; probe fails from round ≈ 44 | O1 on call 1 (parse) | **O1 on call 1 as predicted; plus O2 (background thread) and NameNode unusable afterwards** |
| T-4G-A | 1 | search: N = 1, 2, 3, 4, 6, 8, 10 (3 calls or 180 s each) | N = 1: 3 replies `AclException` (K = 16,777,202, reply returned). N = 2: no reply; Reader OOM, NameNode exit, at 00:39:24. Steps N ≥ 3 then fail at once (broken pipe) | N* ∈ [2, 3]; O1/O2 | **N* = 2, O2 (Reader site), NameNode exit. Band met.** Steps N ≥ 3 are not data (see §4 caveat 1) |
| T-8G-A | 1 | search, as T-4G-A | N = 1, 2, 3: replies `AclException` (3, 6, 9 replies). N = 4: 1 reply, then timeout; Reader OOM at 00:52:02, NameNode exit. Steps N ≥ 6 fail at once | N* ∈ [4, 6]; O1/O2 | **N* = 4, O2 (Reader site), NameNode exit. Band met at its lower edge.** Same caveat |
| T-8G-U | 1 | search, U, 8 GiB | N = 1: 3 replies `AclException`. N = 2 to 10: no reply within 300 s per step; **no OOM** in the NameNode log; probe 7 error rounds of 85 | N* ∈ [2, 3] | **Not reached under the time cap.** Not a refutation; see §4 caveat 3 |
| CA | 3 | H = 2 GiB, CA (same frame bytes, legal entries), N = 2 × 10 then N = 4 × 5 | 20/20 `SUCCESS` in both phases of every run; no OOM; probe 0 error rounds, max op ≤ 90 ms | no OOM; every call OK; probe ≥ 99 % OK | **as predicted** |
| I1 | 3 | H = 2 GiB, overlay `oc127-i1.jar` (pre-decode count, 64 entries), A, N = 1 × 3, N = 2 × 10 | Every attacker call rejected before the decode: `IOException: Invalid ACL: ACL spec has more than 64 entries` (3/3 in phase 1, 20/20 in phase 2, all in < 40 ms); 23 guard warnings per run; no OOM; probe 0 error rounds, max op ≈ 120 ms | no OOM; every call rejected in < 1 s; probe ≥ 99 % OK | **as predicted** (overlay confirmed by the warning on the first call) |
| I1-U | 1 | as I1, U, N = 1 × 3 | 3/3 rejected by the guard, no OOM; probe 0 error rounds | no OOM, all rejected | **as predicted** |
| X-OFF | 1 | H = 1 GiB, `dfs.namenode.acls.enabled=false`, A, N = 1 × 3 | 3/3 `OutOfMemoryError: Java heap space` (`Arrays.copyOf`) before any ACL-disabled error; probe reports an error on every round (the ACL operation; other operations not analysed) | O1 on every call | **as predicted (O1 on every call)** |
| X-NON | 1 | H = 1 GiB, defaults, A to `/` (owned by the superuser), N = 1 × 3 | 3/3 OOM replies (`Arrays.copyOf`); probe 0 error rounds, max op ≈ 12 s | O1 on every call | **as predicted (O1 on every call)** |
| I2 | 0 | — | **not run** (§4 caveat 4) | no OOM at 16 MiB frames | pending |
| T-def-A, T-def-U, T-16G-A, T-16G-U | 0 | — | `pending: run on a Linux node by Jingsong after the merge` | — | pending |

## 4. Conclusion (stage 2)

**Stage-2 readings, not the verdict** (the verdict waits for stage 3-a and 3-b and Jingsong's calls below).

- **Mechanism.** The A shape (a 128 MiB `setAcl` frame carrying ≈ 16.8 M entries) drives the NameNode into heap exhaustion
  at 1, 2, 4 and 8 GiB. The U shape exhausts 2 GiB on call 1. The matched control CA (same frame bytes, legal entries)
  does not. The I1 intervention (count the entries before decoding) rejects every attacker call before any entry is
  built, with no OOM and no probe errors. X-OFF and X-NON show that the ACL flag and the owner check come after the decode,
  so an OOM happens on every call with either setting.
- **Endpoint.** In the A runs at 2, 4 and 8 GiB the first OOM is on the **Reader thread** (`Server$Connection.readAndProcess`),
  which kills the NameNode (exit status 1). That is O2, the worse endpoint in the design. Handler OOMs (O1, caught,
  NameNode up) occurred at 1 GiB (T-1G-A) and on every X-arm call. The design predicted mainly handler OOMs at 2 GiB; the
  split was not predicted (the design says so).
- **Holder.** The OOM dumps and histograms were written only for 1 and 2 GiB arms (`dump=1`), and they are in
  the run folders, not yet summarised (the `*.hprof.histo.txt` files). Stage 3 needs them for V3.

**Caveats (deviations and open items):**

1. **The upward search's stop rule did not work.** `arm.sh` stops a search on `first_oom` in the attacker's output. The
   attacker only sees a broken pipe after the NameNode dies, so the search went on to N = 10 against a dead NameNode in
   T-4G-A, T-8G-A (and the search steps after the OOM are not data). N* in the table comes from the NameNode logs and
   the step timeline, not from the search's own output. **Fixed 2026-12-12** in the run harness (`arm.sh`, outside the
   repo): the search now stops on a new `OutOfMemoryError` line in the NameNode log (checked 15 s after each step), runs
   5 more calls at the same N when the NameNode is still up and the OOM is not the Reader thread, and uses a 200 s step
   cap (design: 180 s). Not yet rerun; a rerun of T-4G-A and T-8G-A waits for owner call (a).
2. **Per-step cap.** `arm.sh` runs each attacker step with a 300 s process timeout; the design says 180 s per search step
   and 600 s per call. The 300 s cap ended the T-2G-A N = 1 phase and several search steps with no reply.
3. **T-8G-U not reached.** Every U step from N = 2 timed out at 300 s (the parse at 8 GiB is slow), with no OOM. The
   prediction N* ∈ [2, 3] is untested. A rerun needs a longer step cap (owner call).
4. **I2 not run.** The attacker's 16 MiB frame option (n = 2,097,137) has not been confirmed in `AclFlood`; to be added,
   then run as the last counted arm.
5. **Sandbox settings.** The NameNode-only runs use no DataNode, so the `transferTo` deviation of `ENVIRONMENT.md` does
   not apply. The `localhost` pins are as recorded there.

**Owner calls for Jingsong** (BLOCKING in `collab/yang/to-jingsong.md`):
(a) accept the N* values read from the NameNode logs (caveat 1), or require a rerun of T-4G-A and T-8G-A with the fixed
stop rule; (b) rerun T-8G-U with a longer step cap, or accept it as "not reached"; (c) whether the Reader-site OOM counts
as O2 for the verdict (as the design's O2 row says it does); (d) run I2 at all (it is supporting only).

Hours (Mac, stage 2): the queue ran 23:26 to 02:00, about 2.5 h, before any R0 and reruns. The total is recorded in
`collab/yang/QUEUE.md`.

`Verdict`: **pending stage 3-a (JIRA check) and 3-b (client trigger)**; not set here.
