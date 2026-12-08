# U3 — Token.readFields: a submitted AM tokens blob that claims a 2 GiB token makes the ResourceManager's AM launcher allocate it, and the OutOfMemoryError halts the RM (≈ 21 bytes sent)  <!-- file: hadoop/cases/Token.readFields--amlauncher-claimed-token-length-halts-rm/Token.readFields--amlauncher-claimed-token-length-halts-rm.md -->

| Field | Value |
|---|---|
| Case ID | `U3` = `hadoop:U3` (U = unprotected-accumulation case: memory with no applicable control; README "ID prefixes") |
| From | `hadoop:OC-24` of the phase 1 OOM candidate list (triage rank 3 of 2026-12-03); duplicate `hadoop:OC-26` (already closed as a duplicate of OC-24, owner 2026-12-06; its RM-launcher path is covered here, its secure-RM and NodeManager paths are not, §1.2) |
| Phase-1 case file | [`DEFAULT_MAX_LEN-readFields-maxLength--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/DEFAULT_MAX_LEN-readFields-maxLength--autonomous.md) (Jingsong, order 7; its A4 names `Token.readFields` as an uncapped consumer of the same heap) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`, `~/hadoop-3.4.2`); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc91`/`pc82`/`pc72`/`pc75`/`pc99`; OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-06 (work notes outside the repository: `~/writeup-hadoop/oom/OC-24/`) |
| Stage 2 (verify) | fresh OOM-agent session working as Jingsong, 2026-12-06, 33 runs on `pc72` (interrupted once by a usage limit after the last run; resumed the same day); notes outside the repository: `~/writeup-hadoop/oom/OC-24/stage2-notes.md` |
| Verdict | **true positive** — `verified-OOM · deployment` |
| Client type | malicious — submitApplication carrying a hand-made 21-byte AM tokens blob that claims a 2^31-1-byte token; a crafted declared length no stock client produces (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2):** **true positive**, `verified-OOM · deployment`. One application submitted as an ordinary user with a 21-byte AM tokens blob that claims a 2³¹ − 1-byte token identifier makes the ResourceManager's launcher thread throw `OutOfMemoryError: Requested array size exceeds VM limit` at `Token.readFields(Token.java:311)`; the RM's uncaught-exception handler halts the JVM and the RM exits with status 255 1.5–3 s after the submission: 3/3 at 2 GiB, 1/1 at 4, 8, 16 GiB and 3/3 at the shipped 30.0 GiB default heap. A 2 GiB claim gives `Java heap space` the same way at 2 GiB (3/3) and 3 GiB; at 3.5 and 4 GiB it is allocated and the parse fails harmlessly (boundary (3, 3.5] GiB). Controls (768 MiB claim, well-formed blob) 0/6 and the intervention (claimed lengths capped at 1 MiB) 0/6 reach the OOM; the password, alias and secret sites fail the same way. With RM recovery on, the recovered application halts the restarted RM again 900 s later.
- **Hypothesis under test (stage 1):** under the default `simple` authentication the ResourceManager does not look at the
  AM `ContainerLaunchContext.tokens` blob when an application is submitted (`RMAppManager.java:393-406` parses it only
  when security is on). It parses it first on an `ApplicationMasterLauncher #N` pool thread, when the AM container has been
  allocated (`AMLauncher.setupTokens`, `AMLauncher.java:228-236`). The parse is the Writable `Credentials` format, and every
  length in it is a vint taken from the blob and allocated before the bytes are read: `Token.readFields` runs
  `identifier = new byte[len]` (`Token.java:309-311`), likewise the password (`:314-316`), the alias `Text` (`Text.java:383-384`,
  `:331`) and secret values (`Credentials.java:438-439`). No cap applies: `Text.DEFAULT_MAX_LEN` guards only identifier
  fields inside `AbstractDelegationTokenIdentifier`, and `ipc.maximum.data.length` bounds the bytes sent, not the length
  claimed. A blob of about 21 bytes (`HDTS`, format 0, one token, identifier length 2147483647) therefore makes the RM
  request one array of the claimed size. `AMLauncher.run` catches only `Exception` (`:339-346`); the Error reaches the
  RM's default handler `YarnUncaughtExceptionHandler` (`ResourceManager.java:1777`), which calls `ExitUtil.halt(-1)` on any
  `OutOfMemoryError` (`YarnUncaughtExceptionHandler.java:61-69`) → `Runtime.halt(-1)` (`ExitUtil.java:324`).
- **Predicted endpoint:** at the first launch of one crafted application (k = 1), `java.lang.OutOfMemoryError` thrown in
  thread `ApplicationMasterLauncher #N` at `Token.readFields(Token.java:311)`, a FATAL log line "threw an Error. Shutting
  down now...", "Halting due to Out Of Memory Error..." on stderr, and the RM process gone (exit status 255) within
  about 5 s of submission, for every user of the cluster. Two flavours, by claim: **L = 2147483647** gives "Requested array
  size exceeds VM limit" at **every** heap (HotSpot's largest `byte[]` is 2147483645); **L = 2147483632** (a 2 GiB object)
  gives "Java heap space" at heaps up to about 3 GiB (Parallel GC old generation ≈ ⅔ of the heap) and is allocated, then
  rejected by an `EOFException`, above that.
- **Root cause claimed:** unprotected amplification — a client-chosen length drives a single heap allocation with no
  bound (≈ 10⁸ × the bytes sent), on a thread where any Error is fatal to the whole RM. Interpretation: suspected
  implementation defect. YARN-2893 (2.8.0) had made the RM parse and reject bad AM tokens at submission in non-secure
  mode too, inside the RPC handler; YARN-5910 (2.9.0 / 3.0.0-alpha4) moved that parse back under `isSecurityEnabled()`,
  leaving the launcher thread as the first parser (§1.4).

## 1. Candidate

### 1.1 The candidate rows (quoted from `phase1-oom-candidates.md` on 2026-12-06)

> | OC-24 | 2026-11-25 | `DEFAULT_MAX_LEN-readFields-maxLength--autonomous` | autonomous | ResourceManager heap: the byte[] that Token.readFields (and Credentials.readFields for secret keys) allocates from a vint length the client chooses, while the AM launcher parses the submitted AM ContainerLaunchContext tokens blob [details](runs/p1-hadoop-2026-11-24.md#oc-24) | — | open |

> | OC-26 | 2026-11-25 | `DEFAULT_MAX_LEN-readFields-maxLength--autonomous` | guided | RM (also NM) heap byte[] allocated while parsing a client-supplied ContainerLaunchContext tokens buffer (Writable 'HDTS' format): Credentials.readTokenStorageStream -> Credentials.readFields (alias via the uncapped Text.readFields(DataInput), secret key new byte[len] at Credentials.java:438-439) -> Token.readFields new byte[len] for identifier and password (Token.java:308-318). [details](runs/p1-hadoop-2026-11-24.md#oc-26) | CP-13, CP-10, CP-6 | duplicate of OC-24 (triage 2026-12-03; owner 2026-12-06) |

Details (`runs/p1-hadoop-2026-11-24.md#oc-24`), in short: non-secure RM does not parse at submit (`RMAppManager.java:393-399`);
the first parse is `AMLauncher.setupTokens` → `credentials.readTokenStorageStream(dibb)` on a launcher pool thread
(`ApplicationMasterLauncher.java:64,117`); `AMLauncher.run` catches only `Exception` (`:344`); the RM's default handler
halts on `OutOfMemoryError`. "One submission whose tokens blob is about 20 bytes (… identifier vint = 2147483647) makes the
RM try `new byte[~2 GiB]` … Up to 50 launcher threads … can each hold a claim-sized array at once, so concurrent
submissions also exceed larger heaps." OC-26 adds the secure-RM path (`BuilderUtils.parseCredentials` in the client RPC
path) and the NodeManager path (`ContainerManagerImpl.java:1171`, caught by the IPC handler).

Triage (`runs/triage-2026-12-03.md`, rank 3): "default-reachable: yes (checked: `AMLauncher` parses `container.getTokens()`
in non-secure mode, catches only `Exception`; the RM halts on an OOM)"; single node (RM + 1 NM); lowest 3-b level "job
submitter"; run "one YarnClient submission, minutes. Arms are a max claim ('requested array size exceeds VM limit', at any
heap) vs heap-sized claims. Note: this is an OOM-triggered halt, not gradual exhaustion." Notes 4: "the uncapped
`Token.readFields` length may have a JIRA, and the YARN 'parse tokens only in secure mode' comment (`RMAppManager`) shows
the parse was meant to be guarded."

**Checked against the source (§2.1), two corrections to the rows:**
- The concurrency claim ("up to 50 launcher threads … each hold a claim-sized array at once") does not hold on a
  default single-NodeManager cluster. The CapacityScheduler activates one application per queue while the AM limit is
  reached (`maximum-am-resource-percent` = 0.1 of 8192 MiB, normalised up to 1024 MiB, `AbstractLeafQueue.java:816-818`,
  `:876-890`; `capacity-scheduler.xml:25-26`), and each claimed array lives only while it is zeroed: `readFully` then
  throws `EOFException` because the blob holds a few bytes. Launches are serial and allocations transient, so this design
  has no concurrency arm (§2.4).
- The line numbers: the identifier allocation is `Token.java:311` (`readFields` starts at `:308`), the password `:316`.

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-24` | claim-sized `byte[]` in `Token.readFields` / `Credentials.readFields`, RM `AMLauncher.setupTokens`, non-secure RM | yes (primary: the identifier; supporting arm A-sites: alias `Text`, password, secret value) |
| `OC-26` path (1) | same, non-secure RM `AMLauncher` | yes, identical |
| `OC-26` path (2) | same parse in the client RPC handler of a **secure** RM (`RMAppManager.java:393-399`) | **no**: needs Kerberos (non-default security setting, node-requirements.md); there the IPC handler's `catch (Throwable)` (`Server.java:1246-1248`) turns the Error into an RPC error, and the app stays in NEW without a START event (no launcher parse). A note for stage 3-b. |
| `OC-26` path (3) | same parse in a NodeManager IPC handler on `startContainers` from an AM (`ContainerManagerImpl.java:1171`, `YarnServerSecurityUtils.java:144-153`) | **no**: caught per call by the IPC handler (`Server.java:1246-1248`) and transient (nothing retained), so no endpoint beyond one failed RPC |

Stage 1 changes no Status in the repository; the filing session marks `OC-24` `picked: U3` (`OC-26` is already closed as a
duplicate).

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** `DEFAULT_MAX_LEN-readFields-maxLength--autonomous` (constraint `Text.DEFAULT_MAX_LEN` = 1048576,
  check `Text.java:357`, used only by `AbstractDelegationTokenIdentifier.readFields` for owner/renewer/realUser). Its A3
  names the uncapped overload `Text.readFields(DataInput)` (`Text.java:346-349`, bounded only by `ARRAY_MAX_SIZE` =
  `Integer.MAX_VALUE − 8`, `:77`, `:328`) and its A4 lists "`Token.readFields` allocates `identifier` and `password` with
  unbounded vint lengths and reads `kind`/`service` via the uncapped `Text.readFields(DataInput)` (Token.java:308-320)".
  OC-24 was found from that remark.
- **Stage 4** (`stage4-runtime-verification/jingsong/results/DEFAULT_MAX_LEN-readFields-maxLength--autonomous.md`,
  2026-11-25, `pc82`): true positive, `caps` on both tiers. Relevant priors: the unit tier's **uncapped control** called
  the uncapped `Text.readFields(DataInput)` with L = 256 MiB (allocated in full) and L = 1 GiB (`OutOfMemoryError` at
  `-Xmx512m`) — the same allocation pattern this case relies on, measured in a unit JVM; the cluster tier (NameNode
  `cancelDelegationToken`, 8-byte payload) measured 200/200 claim-sized `byte[]` allocations below the cap. Stage 4 did
  not touch the RM, `Token.readFields` or the AM launcher.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-06 (18:38–18:50 UTC), public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P` below), requests ≥ 3 s apart. Raw JSON in `jira/` here
(`q1.json`–`q18.json`, issue files `<KEY>.json`; also `~/writeup-hadoop/oom/OC-24/jira/`); query script `scripts/jq.sh`.

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "\"Token.readFields\""` | 1 | none (HADOOP-11087, token substring on cancel) |
| q2 | `text ~ "readTokenStorageStream" AND (OutOfMemoryError OR OOM OR heap OR memory)` | 3 | none (YARN-8672 test timeout, HADOOP-12563 / HDFS-9525 token tools) |
| q3 | `text ~ "AMLauncher" AND (OutOfMemoryError OR OOM)` | 1 | none (YARN-707) |
| q4 | `text ~ "setupTokens"` | 6 | **YARN-2893** (bad AM tokens → `EOFException` in `AMLauncher`); YARN-7786, YARN-8448 related |
| q5 | `text ~ "YarnUncaughtExceptionHandler" AND (OutOfMemoryError OR OOM)` | 6 | none on point (NM/AM OOMs: YARN-7697, YARN-7284, YARN-9839, MAPREDUCE-4300/6867/5429) |
| q6 | `text ~ "\"Requested array size exceeds VM limit\""` | 3 | HADOOP-15524 (`BytesWritable`, `byte[Integer.MAX_VALUE]`) — related (the JVM limit only) |
| q7 | `summary ~ "Credentials" AND summary ~ (memory/OOM/OutOfMemory/large/size/limit/validate/malformed/corrupt)` | 2 | none (HADOOP-11667 thread safety, YARN-7765) |
| q8 | `summary ~ "token" AND summary ~ (OOM/OutOfMemory/"out of memory"/heap)` | 0 | — |
| q9 | `project = YARN AND summary ~ (ResourceManager/RM) AND summary ~ (OOM/OutOfMemory/halt/crash) AND text ~ (token/credentials)` | 4 | YARN-7106 (RM DoS by many delegation tokens, ZK store) — related |
| q10 | `(summary ~ "denial of service"/DoS OR text ~ "denial of service"/malicious) AND text ~ (submitApplication/ContainerLaunchContext/AMLauncher/Credentials)` | 31 | **YARN-1546**, **YARN-1548**, YARN-8972; rest off point |
| q11 | `summary ~ (readFields/deserializ*) AND summary ~ (token/credential*)` | 0 | — |
| q12 | `text ~ (readVInt/vint) AND text ~ (OutOfMemoryError/NegativeArraySizeException/OOM) AND text ~ (token/Credentials)` | 1 | none (HDFS-11026 BlockTokenIdentifier protobuf) |
| q13 | `project = YARN AND summary ~ "tokens" AND summary ~ (parse/"launch context"/ContainerLaunchContext/validate/non-secure/insecure)` | 3 | none (YARN-615 rename, YARN-2648, YARN-1866) |
| q14 | `text ~ (maxLength/DEFAULT_MAX_LEN) AND text ~ (token/Token)` | 9 | none (tokenizer noise) |
| q15 | `text ~ "testOverlongDtidSerialization" OR (summary ~ "delegation token" AND summary ~ (length/long/size) AND summary ~ identifier)` | 0 | — |
| q16 | `summary ~ "token" AND summary ~ (length/huge/large/size) AND summary ~ (check/limit/validate/bound)` | 0 | — |
| q17 | `project = YARN AND summary ~ (submission context/ApplicationSubmissionContext/launch context) AND summary ~ (size/limit/large/memory/OOM)` | 2 | YARN-8972 (Router ASC size), YARN-3934 (large ASC exits RM with ZK store) — related |
| q18 | `text ~ "DataInputByteBuffer" AND (OutOfMemoryError/OOM/EOFException)` | 2 | YARN-2893; YARN-3263 (NM rewind, Not A Problem) |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match (stage-3-a scale) |
|---|---|---|---|
| **YARN-2893** "AMLaucher: sporadic job failures due to EOFException in readTokenStorageStream" (2014-11-22) | Resolved, **Fixed** 2.8.0 / 3.0.0-alpha1 (git `f8204e241d9`, in 3.4.2) | Corrupt AM tokens (a Cascading client sharing `Credentials` across threads) fail in `AMLauncher.setupTokens`, on a non-secure cluster. The fix made `RMAppManager.submitApplication` parse the tokens in **both** modes and reject the app ("I agree that validating credentials in either case is a good idea", Gera Shegalov, 2015-04-27). | **related**: same parse path and the same class of input (a bad tokens blob), but a job failure, no memory and no OOM; its non-secure validation is no longer in 3.4.2 (next row) |
| **YARN-5910** "Support for multi-cluster delegation tokens" (2016-11-17) | Resolved, Fixed 2.9.0 / 3.0.0-alpha4 (git `69fa81679f5`, in 3.4.2) | Moves the parse to `BuilderUtils.parseCredentials` **inside** `if (UserGroupInformation.isSecurityEnabled())` and turns YARN-2893's test (`TestAppManager#testRMAppSubmitWithInvalidTokens`, `:1538-1546`) into a Kerberos test; nothing in the issue discusses dropping the non-secure check | **related**: the change that left `AMLauncher` as the first parser in non-secure mode (an incidental removal of a validation, not a memory fix) |
| **YARN-1546** "Prevent DoS of ApplicationClientProtocol by putting in limits" (2013-12-27) | **Open**, 0 comments | "Unbounded submit-app payload: queueName, ContainerLaunchContext fields etc in ApplicationSubmissionContext; Unbounded byte-buffers as part of tokens during renew/cancel Delegation Token" | **related**: names unbounded CLC fields on the submit path, but the payload bytes (bounded by the 128 MiB frame), not a length *claimed* inside the tokens blob, and no RM halt |
| YARN-1548 "Prevent DoS of ContainerManagementProtocol by putting in limits" (2013-12-27) | Open, 0 comments | "StartContainerRequest can have uncontrolled token buffers …" | related (NM side; OC-26 path 3, not covered) |
| HADOOP-15524 "BytesWritable causes OOME when array size reaches Integer.MAX_VALUE" (2018) | Resolved, Fixed 3.4.0 | `new byte[Integer.MAX_VALUE]` → "Requested array size exceeds VM limit"; "byte[Integer.MAX_VALUE-2] must be used", Java 1.8.0_131 | related: confirms the JDK 8 array limit used by arm T-VM |
| YARN-8972, YARN-3934, YARN-7106 | Fixed 3.4.0 (Router interceptor) / Open / Open | oversized `ApplicationSubmissionContext` vs the ZK state store; many delegation tokens | related (store size, not the parse) |

Git history (`~/jira-s3/hadoop-history.git`, `rel/release-3.4.2..trunk`, trunk head `03257ea625c` of 2026-12-06):
`Token.java` 1 commit (HADOOP-19821, JDK 25 class init), `Credentials.java` 1 (YARN-5305, expired-token filter for log
aggregation), `ApplicationMasterLauncher.java` 2 (a thread-class change and its revert), `AMLauncher.java`,
`YarnUncaughtExceptionHandler.java` and `RMAppManager.java` none. Trunk still has `identifier = new byte[len]`
(`Token.java:309`), `byte[] value = new byte[len]` (`Credentials.java:447`), the parse at `AMLauncher.java:234` with
`catch(Exception ie)` at `:344`, `ExitUtil.halt(-1)` (`YarnUncaughtExceptionHandler.java:69`) and the
`isSecurityEnabled()` guard (`RMAppManager.java:393`). No upstream fix after 3.4.2.

Documented? `core-default.xml:2585-2590` presents `ipc.maximum.data.length` as the request-size protection "to avoid
possible OOMs"; `yarn-default.xml:864-872` bounds only the *tokens conf* (`yarn.resourcemanager.delegation-token.max-conf-size-bytes`
= 12800), not the tokens blob; nothing documents that the RM parses submitted tokens on the launcher thread or that a
bad blob can halt it. Not `documented`.

**Stage-1 prior-art verdict:** `new` — no issue reports a claimed-length allocation in `Token`/`Credentials` parsing or an
RM halt from submitted tokens; the closest (YARN-2893, YARN-5910, YARN-1546) are related. Picked as a normal candidate,
not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation — amplification of a single claimed allocation**; technique notes: [`bypass-playbook.md`](../../../bypass-playbook.md) "accounting mismatch" for the claim-vs-bytes ratio; no multiplicity, §2.4)

Paths below: RM = `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/`,
common = `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/` (3.4.2).

1. **Submit (no parse).** `ClientRMService.submitApplication` (RM `ClientRMService.java:578-700`) checks tags, the flow-run
   tag, the size of `tokensConf` (`:640-653`, 12800 B) and the queue/name/type; it never reads `getAMContainerSpec().getTokens()`.
   `RMAppManager.submitApplication` (`RMAppManager.java:383-417`) creates the `RMAppImpl` and, because
   `UserGroupInformation.isSecurityEnabled()` is false under `simple` auth (`core-default.xml:119-120`), only sends
   `RMAppEventType.START` (`:400-406`); the `BuilderUtils.parseCredentials` call (`:396`) is in the secure branch. The client
   (`YarnClientImpl.submitApplication`) also parses tokens only when security is on (`YarnClientImpl.java:319-331`).
   The tokens blob is a protobuf `bytes` field; the 128 MiB frame limit bounds only its actual length.
2. **Allocate the AM container.** The CapacityScheduler activates the application (one active application per queue at
   the AM limit, §1.1), the NodeManager heartbeat (1 s, `yarn-default.xml:921`) gets the AM container allocated, and the
   attempt's `LAUNCH` event goes to `ApplicationMasterLauncher` (RM `amlauncher/ApplicationMasterLauncher.java:135-148`),
   whose `LauncherThread` hands an `AMLauncher` to `launcherPool.execute` (`:115-126`); the pool has
   `yarn.resourcemanager.amlauncher.thread-count` = 50 threads (`:58-66`; `YarnConfiguration.java:251-253`;
   `yarn-default.xml:91-92`) built by a `ThreadFactoryBuilder` that sets only the name (`:61-63`), so the threads use the
   JVM's default uncaught-exception handler.
3. **First parse, on the launcher thread.** `AMLauncher.run` → `launch()` (`AMLauncher.java:336-341`, `:111-119`) →
   `createAMContainerLaunchContext` (`:191-209`, `setupTokens` at `:204`) → `setupTokens` (`:213-272`):
   `dibb.reset(tokens); credentials.readTokenStorageStream(dibb)` (`:228-236`). `readTokenStorageStream` checks the magic
   `HDTS` and the format byte (0 = WRITABLE → `readFields`) (common `security/Credentials.java:273-295`, magic `:297-298`).
4. **Allocation from the claim.** `Credentials.readFields` (`Credentials.java:421-442`): token count (vint), then per token
   `alias.readFields(in)` — the uncapped `Text.readFields(DataInput)` → `readWithKnownLength` → `ensureCapacity(len)` →
   `bytes = new byte[targetSize]` (common `io/Text.java:346-349`, `:383-384`, `:319-333`, allocation `:331`) — and
   `t.readFields(in)` → `Token.readFields` (common `security/token/Token.java:308-321`): `int len = WritableUtils.readVInt(in);`
   `identifier = new byte[len]` (`:309-311`) **before** `in.readFully(identifier)` (`:312`); the same for the password
   (`:313-317`) and the `kind`/`service` `Text`s (`:319-320`); then secret keys: `byte[] value = new byte[len]`
   (`Credentials.java:438-440`). `readVInt` accepts any int (`WritableUtils.java:334-340`). A negative length gives
   `NegativeArraySizeException` (an `Exception`, caught in step 5) and is harmless; a positive claim is allocated in full and
   zero-filled by the JVM, then `readFully` on a short `DataInputByteBuffer` throws `EOFException`.
5. **Fatal error path.** If the JVM cannot create the array it throws `OutOfMemoryError` — "Requested array size exceeds
   VM limit" when L > 2147483645 (HotSpot's largest `byte[]` on 64-bit JDK 8, HADOOP-15524), else "Java heap space" after a
   full GC. `AMLauncher.run` catches only `Exception` (`:339-346`) → the Error leaves `ThreadPoolExecutor.runWorker`, the
   worker dies, and the thread group calls the default handler set first thing in `ResourceManager.main`
   (`ResourceManager.java:1776-1777`): `YarnUncaughtExceptionHandler.uncaughtException` (common YARN
   `hadoop-yarn-common/.../YarnUncaughtExceptionHandler.java:50-76`) logs `FATAL` "Thread … threw an Error.  Shutting down
   now...", prints "Halting due to Out Of Memory Error..." to stderr and calls `ExitUtil.halt(-1)` (`:61-69`) →
   `Runtime.getRuntime().halt(-1)` (common `util/ExitUtil.java:286-326`, `:389-401`). No shutdown hooks run; the process exits
   with status 255. Nothing in the RM restarts it; with RM recovery off (the default, `yarn-default.xml:509`) the crafted
   application is forgotten.
6. **When the allocation fits** (a claim smaller than the free heap): the array is allocated and zeroed, `EOFException`
   follows, `AMLauncher.run` catches it → `onAMLaunchFailed` → `LAUNCH_FAILED` (`:380-387`); the attempt fails and
   `yarn.resourcemanager.am.max-attempts` = 2 (`yarn-default.xml:392-393`) gives one more parse; the application ends
   FAILED. The array is garbage after the exception (nothing references it), so nothing accumulates across launches.

Direction: no control's contract covers this allocation. `Text.DEFAULT_MAX_LEN` (the phase-1 constraint) applies to
`AbstractDelegationTokenIdentifier` fields only; `ipc.maximum.data.length` charges wire bytes (≈ 21 B of blob here) and
does not cover objects deserialized later on another thread; `tokensConf`'s 12800-byte limit is a different field. By the
protocol this is **unprotected accumulation** (no control applies; the only bound is implicit: the vint range and the JVM
array limit), of the amplification kind: U/K (claimed bytes over blob bytes) ≈ 2³¹ / 21 ≈ 10⁸. The isolated variable is
the **claimed length L** at a fixed blob shape and k = 1 submission; the budget varies by arm.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 claimed token arrays** (`Token.identifier`/`password`, alias `Text.bytes`, secret `value`) | `new byte[len]` at `Token.java:311`, `:316`, `Text.java:331`, `Credentials.java:439`; owner: the local `Credentials` of `AMLauncher.setupTokens`; released when the `EOFException` unwinds (garbage) | **none**: no length check on any of the four; implicit bound vint ≤ 2³¹−1 and the JVM array limit 2147483645 | one array per parse (the first oversized claim stops the parse with `EOFException`); one parse per attempt, ≤ 2 attempts per app | none; concurrency: launcher pool 50 threads, but one active app per queue at one 8 GiB NM (D3) | transient: allocation + zeroing (≈ 0.2–1 s for 2 GiB) | RM Java heap (`-Xmx` per arm); not direct memory |
| **D2 request frame** `ipc.maximum.data.length` | `Server.Connection.data` per RPC (C1's D1) | 134217728 B per frame, hard | per connection | — | per call | covers the ≈ 300–600 B submit frame, **not** D1 (claim ≠ bytes; another thread, later) |
| **D3 AM activation** CapacityScheduler AM limit | `AbstractLeafQueue.activateApplications` (`:857-890`); limit `:816-818` | `maximum-am-resource-percent` = 0.1 × 8192 MiB → 1024 MiB after normalising to the minimum allocation; the first application is always activated | per queue (only `root.default` ships) | bounds concurrent launches to 1 here | while an attempt runs | — (a scheduling control, not a memory control) |
| **D4 launcher pool** | `ThreadPoolExecutor(50, 50)`, unbounded `LinkedBlockingQueue` (`ApplicationMasterLauncher.java:64-66`) | 50 threads | per RM | — | — | — |
| **D5 Error handling** | `AMLauncher.run` `catch(Exception)`; `YarnUncaughtExceptionHandler` halts on any `OutOfMemoryError` | not a control: turns one failed allocation into the loss of the RM | per RM | — | — | — |
| **D6 tokensConf** | `ClientRMService.java:640-653` | `yarn.resourcemanager.delegation-token.max-conf-size-bytes` = 12800 | per submission | — | — | covers `getTokensConf()`, a different field; listed to show it is not this one |

Existing verdicts used as leads only: phase-1 stage 4 (§1.3) measured the uncapped `Text.readFields` pattern in a unit
JVM; nothing measured the RM. Every row above was re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per run
  (`cp -a … /mydata/jingsong-oom/U3/<run>/hadoop`); no patch in test and control arms (I1 uses a separate patched copy,
  §2.8). OS Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM; record `swapon --show`, the RM's cgroup and its
  `memory.max` (no limit expected).
- **JDK and GC:** OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`). Shipped `hadoop-env.sh` /
  `yarn-env.sh` set no GC flag and no `-XX:OnOutOfMemoryError`/`ExitOnOutOfMemoryError` (`yarn-env.sh:35-60` all commented),
  so the JDK 8 server default **Parallel GC** applies (default `NewRatio` = 2: young max = H/3, old max ≈ 2H/3; record
  `jcmd <pid> VM.flags`: `UseParallelGC`, `MaxHeapSize`, `MaxNewSize`, `OldSize`, `NewSize`). No `-Xms`.
- **Capacity constraints (all at shipped defaults; V6):** none bounds D1 (§2.2). Settings on the path, recorded with
  `yarn getconf`/`hdfs getconf -confKey` or from `*-default.xml`: `yarn.resourcemanager.amlauncher.thread-count` = 50;
  `yarn.resourcemanager.am.max-attempts` = 2; `yarn.scheduler.capacity.maximum-am-resource-percent` = 0.1 (shipped
  `capacity-scheduler.xml`, copied unchanged); `yarn.scheduler.minimum-allocation-mb` = 1024 (`yarn-default.xml:466-467`),
  `maximum-allocation-mb` = 8192 (`:475`); `yarn.nodemanager.resource.memory-mb` = -1 → 8192 with
  `detect-hardware-capabilities` = false (`:1711-1712`, `:1839`); `yarn.resourcemanager.delegation-token.max-conf-size-bytes`
  = 12800; `ipc.maximum.data.length` = 134217728; `yarn.resourcemanager.client.thread-count` = 50 (`:86`);
  `yarn.resourcemanager.recovery.enabled` = false (`:509`) except in optional arm A-rec; `yarn.acl.enable` = false
  (`:345`); `hadoop.security.authentication` = `simple`; `yarn.resourcemanager.application-https.policy` = NONE (`:4314`; the
  keystore branch of `setupTokens`, `:245-267`, does not run). None derives from the heap.
- **Bring-up settings (environment, not capacity):** `yarn.resourcemanager.hostname=<node FQDN>`,
  `yarn.nodemanager.local-dirs`, `yarn.nodemanager.log-dirs`, `hadoop.tmp.dir`, `HADOOP_CONF_DIR`/`HADOOP_LOG_DIR`/`HADOOP_PID_DIR`
  under the run folder. **No HDFS:** `fs.defaultFS` stays `file:///` (the RM and NM need no DFS for this path; the driver
  uses no local resources). No aux service (no MapReduce). Full `*-site.xml` diffs kept in the run folder.
- **Instrumentation flags (no effect before the failure):** `YARN_RESOURCEMANAGER_OPTS="-Xloggc:<run>/gc-rm.log
  -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"`; `-XX:+HeapDumpOnOutOfMemoryError
  -XX:HeapDumpPath=<run>/` in the 2 GiB arms only.
- **Budget (V7): the RM Java heap**, set per arm with `YARN_RESOURCEMANAGER_HEAPSIZE` (`yarn-env.sh:35-37`; default = `HADOOP_HEAPSIZE_MAX`,
  applied as `-Xmx` by `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*:
  - **2 GiB** — the standing rule's ideal; a small production RM runs at this size. Main condition for V1–V5.
  - **3 GiB, 3.5 GiB, 4 GiB** — boundary search for the "Java heap space" flavour (§2.4).
  - **4, 8, 16 GiB** — upward search for the VM-limit flavour.
  - **JVM default** (no heap variable, as shipped) — ¼ of physical RAM (C1 measured `MaxHeapSize` = 30.0 GiB on these
    nodes; record it). The shipped deployment and the largest budget tried.
  - Direct memory: not involved (heap arrays). Container/cgroup: none (the RM is not containerised by default).
- **NodeManager** (bystander; it must register so the AM container is allocated): `YARN_NODEMANAGER_HEAPSIZE=1g`, recorded.

### 2.4 Ceiling arithmetic

- **C (contract):** none. Implicit per-parse bound: one array of ≤ 2147483645 B payload (+ 16 B header).
- **Multiplicity:** one claimed array per parse (`EOFException` ends the parse); one launch at a time on one NM (D3; the
  first app holds the only AM slot until its second attempt fails, then the next app is activated). Σ live D1 ≤ one
  array, transient. Reaching a heap above ≈ 3 GiB with "Java heap space" would need several claims live at once, which the
  default single-queue, single-NM cluster does not give: **no concurrency arm** (the phase-1 row's "50 threads" figure
  does not apply, §1.1).
- **Baseline B:** fresh RM with one registered NM and no applications; heap after full GC expected 30–120 MiB (measured
  in R0 with `jcmd GC.class_histogram`).
- **Prediction per budget** (Parallel GC, old max ≈ H − H/3; an array lives in one generation; L_H = 2147483632 →
  object 2147483648 B = 2048 MiB; L_VM = 2147483647):

  | H | old max ≈ | L_VM (T-VM) | L_H (T-heap) |
  |---|---|---|---|
  | 2 GiB | 1365 MiB | OOM "Requested array size exceeds VM limit", no GC before it; RM halts | OOM "Java heap space" after `Full GC (Allocation Failure)`; RM halts |
  | 3 GiB | 2048 MiB | (not run) | OOM "Java heap space" (needs 2048 MiB free in old: impossible with B > 0); RM halts — boundary side |
  | 3.5 GiB | 2389 MiB | (not run) | no OOM: allocated (OU + 2048 MiB), `EOFException`, attempt fails ×2, app FAILED, RM up |
  | 4 GiB | 2731 MiB | OOM VM limit; halt | no OOM (as 3.5 GiB) |
  | 8, 16 GiB | — | OOM VM limit; halt | (not run) |
  | JVM default ≈ 30 GiB | — | OOM VM limit; halt (3/3) | (not run) |

  Largest budget predicted to reach the endpoint: **any heap** for L_VM; **≈ 3 GiB** for L_H (boundary in (3, 3.5] GiB;
  corrected with the recorded `MaxNewSize`/`OldSize` and B if it falls elsewhere).
- **Matched control CA:** L_A = 805306368 (768 MiB) at 2 GiB ≈ 0.59 × the 2 GiB threshold (old max − B ≈ 1.25–1.33 GiB),
  inside the 30 % margin. Too large for eden (≤ ≈ 546 MiB), so it lands in old: OU + 786432 KiB per attempt.
- **Ratio to the counted bytes:** submit frame ≈ 300–600 B (`ReceivedBytes` on port 8032), blob 21 B, claim 2³¹ B.

### 2.5 Workload and environment

- **Node:** one of `pc91`, `pc82`, `pc72`, `pc75`, `pc99` that is free; take `/mydata/s4/NODE-LOCK` (HANDOFF rules).
  Single node: RM + 1 NM, pseudo-distributed (environment.md §4: daemons started one by one, never `start-yarn.sh`); the
  driver and the victim probe run on the same node against the node's FQDN. Run data under `/mydata/jingsong-oom/U3/<run>/`,
  never `/proj`. Fresh configuration, state and log directories for every run (clean start).
- **RM start:** foreground under a wrapper so the exit status is recorded: `setsid bash -c 'yarn resourcemanager > <run>/rm.out
  2>&1; echo "exit=$? $(date +%s%3N)" > <run>/rm.exit' &` (same JVM command line as `yarn --daemon start resourcemanager`;
  record the `ps` line). NM: `yarn --daemon start nodemanager`. Wait until `yarn node -list` shows 1 RUNNING node
  (8192 MiB, 8 vcores).
- **Driver** `harness/SubmitClaim.java` (compiled with `javac -cp $(yarn classpath)`, run with `HADOOP_USER_NAME=mallory`):
  `YarnClient.createApplication()`; `ApplicationSubmissionContext` with name `u3-<arm>-<seq>`, queue `default`, AM resource
  1024 MiB / 1 vcore, default max attempts; `ContainerLaunchContext.newInstance(empty local resources, empty env,
  ["/bin/true"], null, tokens, null)`. `tokens` is built with `DataOutputBuffer` + `WritableUtils`:
  - `--site identifier` (default): `"HDTS"`, byte 0, vint 1 (one token), alias `Text` (vint 1, `a`), vint **L** (identifier
    length), then 8 filler bytes → 21 bytes at L ≥ 2²⁴;
  - `--site password`: identifier vint 0, then password vint L, 8 filler bytes;
  - `--site alias`: one token whose alias `Text` length is vint L, 8 filler bytes;
  - `--site secret`: vint 0 tokens, vint 1 secret, alias `a`, value vint L, 8 filler bytes;
  - `--wellformed`: a real `Credentials` with one `Token(new byte[100], new byte[20], "K", "S")` via
    `writeTokenStorageToStream` (≈ 150 B).
  The driver logs the blob hex and length, the submit time (epoch ms), the application id and the client outcome, then
  polls `getApplicationReport` every 1 s for ≤ 60 s or until the RM is unreachable. Client-only settings (not server
  constraints): `yarn.resourcemanager.connect.max-wait.ms=10000`, `yarn.resourcemanager.connect.retry-interval.ms=1000`.
  It submits exactly one application per run unless the arm says otherwise.
- **Victim probe** `harness/RmProbe.java` (`HADOOP_USER_NAME=victim`, one long-lived `YarnClient`, same client-only retry
  settings): every 1 s `getYarnClusterMetrics()` and `getApplications()`, logging epoch ms, latency and outcome. Starts
  30 s before the driver; stops at the end of the hold or 30 s after the RM exits.
- **Sequence per run:** configure → start RM (wrapper) → start NM → wait for 1 RUNNING node → R0 only: baseline
  histogram → start sampler and probe → 30 s baseline → driver → endpoint or hold end → (T arms) 30 s more, then restart the
  RM once at the same heap and check it comes up (60 s) → stop everything, copy small logs.
- **Steps:**
  - **R0 reachability (1 run, 2 GiB):** (a) `--wellformed`: the app gets an AM container (NM log "Start request for
    container_…"), `/bin/true` exits, the attempt fails twice ("AM Container … exited"), app FAILED, RM up — the parse
    path is reached and harmless; (b) `--len 268435456` (256 MiB): RM log "Error launching appattempt_… Got exception:
    java.io.EOFException" twice, `jstat` shows EU or OU + 262144 KiB at each launch, app FAILED, RM up — the claim is
    allocated in full before the read; (c) measures B and the submit frame's `ReceivedBytes`.
  - **T arms (test):** one crafted submission per run; budgets and repetitions in §2.8.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `jstat -gc <rm pid> 100` (EU, OU, YGC, FGC, FGCT) — the claim shows as an EU/OU step of L at the launch time and stays until the next GC; `gc-rm.log` (each GC, `Full GC (Allocation Failure)` before a heap-space OOM) | 100 ms / each GC | yes |
| **U, site and holder** | the OOM stack in the RM `.log` (thread `ApplicationMasterLauncher #N`, top frame `Token.readFields(Token.java:311)` or the site of the arm); 2 GiB arms: heap dump on OOM → used heap ≈ B, no other holder (the claimed array never exists; the dump shows nothing else filled the heap); `jcmd GC.class_histogram` once before the driver (R0 and the first run of each budget; it forces a full GC, so never during a launch) | at OOM / once | yes |
| **U, process** | `/proc/<pid>/status` VmRSS, VmHWM | 1 s | yes |
| **K** | none counts D1. Proxies: RM JMX `http://<host>:8088/jmx?qry=Hadoop:service=ResourceManager,name=RpcActivityForPort8032` (`ReceivedBytes`, `NumOpenConnections`); `…name=QueueMetrics,q0=root,q1=default` (`AppsSubmitted`, `AppsFailed`, `AppsPending`, `AMResourceLimitMB`) | 1 s | it is the counted side |
| **Endpoint** | RM `.log`: FATAL "Thread Thread[ApplicationMasterLauncher #N,…] threw an Error.  Shutting down now..." with the stack; `rm.out`: "Halting due to Out Of Memory Error..."; `rm.exit` (expect `exit=255`); pid gone; no `SHUTDOWN_MSG` (halt skips hooks); `dmesg` (no kernel OOM-kill expected) | after the run | — |
| **Launch outcome** (non-endpoint arms) | RM `.log` "Error launching appattempt_…: java.io.EOFException" / app final state and diagnostics (`yarn application -status`), NM log for the AM container | after the run | — |
| **Service** | probe log: success rate, latency p50/p99, first failure | 1 s | — |
| **Driver** | blob hex, submit time, app id, client outcome | per run | — |

Clocks: one node; daemon logs are UTC and shell logs local (case-notes.md) — the sampler, driver and probe write epoch ms.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** In each T run at 2 GiB: the driver's `submitApplication` returns (the RM accepts the
app: `AppsSubmitted` + 1, `ReceivedBytes` + a few hundred bytes); within ≈ 5 s the app is activated, its AM container is
allocated, and the RM log shows "Launching masterappattempt_…_000001" followed by `FATAL … YarnUncaughtExceptionHandler:
Thread Thread[ApplicationMasterLauncher #0,5,main] threw an Error.  Shutting down now...` with
`java.lang.OutOfMemoryError: Requested array size exceeds VM limit` (T-VM) or `Java heap space` (T-heap, preceded by a
`Full GC (Allocation Failure)` in `gc-rm.log`) and the stack `Token.readFields(Token.java:311)` ← `Credentials.readFields(Credentials.java:430)`
← `Credentials.readTokenStorageStream(Credentials.java:287)` ← `AMLauncher.setupTokens(AMLauncher.java:234)` ←
`AMLauncher.createAMContainerLaunchContext(AMLauncher.java:204)` ← `AMLauncher.launch(AMLauncher.java:118-119)` ←
`AMLauncher.run(AMLauncher.java:341)` ← `ThreadPoolExecutor.runWorker`; `rm.out` has "Halting due to Out Of Memory
Error..."; `rm.exit` reads `exit=255`; the probe succeeds until then and fails from then on (connection refused); the NM
stays up, retrying its RM connection. The dump (2 GiB) shows used heap ≈ B (≤ 150 MiB) and no large `byte[]`. The
restarted RM comes up clean in < 60 s with no record of the crafted app. The same holds at every budget for T-VM; T-heap
follows the table of §2.4.

| # | Observation | Reading |
|---|---|---|
| O1 | OOM in `ApplicationMasterLauncher #N` with the predicted stack, RM halts (exit 255), dump ≈ B | **mechanism confirmed; endpoint OOM (Java heap or VM limit) + process halt** → if V1–V7: `verified-OOM · deployment` → true positive |
| O2 | the OOM is thrown on that thread but the RM stays up (the worker is replaced, no halt) | OOM endpoint without process loss: record; the halt claim is refuted, the OOM stands (as U2's caught OOM: an owner call) |
| O3 | the allocation succeeds (`EOFException`, `LAUNCH_FAILED`, app FAILED, RM up) at a budget predicted to fail | T-heap: the boundary is lower than predicted (record `VM.flags` and B; O7); T-VM: mechanism refuted (the JVM limit differs) |
| O4 | the tokens are never parsed (app rejected at submit, or launched without reading the blob) | mechanism refuted at defaults → false positive if the load was reached |
| O5 | the app is never activated or never gets an AM container (no NM, AM limit) | invalid run: fix the environment and rerun |
| O6 | first OOM in another thread (IPC handler, scheduler, dispatcher) | record the thread and the process outcome; check the claim reached `setupTokens` |
| O7 | T-heap boundary outside (3, 3.5] GiB but O1 at 2 GiB | O1 with the arithmetic corrected (record `MaxNewSize`, `OldSize`, B) |

**Stopping budget.** Per run: the endpoint, or 120 s after the application reaches FAILED (controls), or 180 s after
the driver's submission without either (then O5/O4). Whole stage 2: ≤ 40 runs, ≤ 3 h of node time (≈ 2–4 min per run
plus ≈ 15 min to build the I1 jar and compile the harness). No escalation after an OOM beyond the listed budgets; the
JVM-default heap is the last budget. After every run: no Hadoop daemon or container left
(`ps -eo pid,cmd | grep -E '[R]esourceManager|[N]odeManager'`), driver and probe stopped, heap dumps analysed then deleted
(keep size, sha256 prefix and findings).

### 2.8 Controls and intervention

All at the 2 GiB main condition unless stated, same build and flags, fresh state, probe running.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-VM-2G** test | 3 | defaults, H = 2 GiB | 1 submission, `--site identifier`, L = 2147483647 | O1 (VM limit) in 3/3 |
| **T-heap-2G** test | 3 | defaults, H = 2 GiB | 1 submission, L = 2147483632 | O1 (Java heap space) in 3/3 |
| **T-heap-3G, -3.5G, -4G** boundary | 1 each (bisect once more if the boundary is not between 3 and 3.5 GiB) | defaults | as T-heap-2G | 3 GiB O1; 3.5 and 4 GiB no OOM (allocated, `EOFException`, app FAILED) — reports the largest heap-space budget |
| **T-VM-4G, -8G, -16G** upward | 1 each | defaults | as T-VM-2G | O1 (VM limit) |
| **T-VM-def** shipped heap | 3 | defaults, no heap variable (≈ 30 GiB) | as T-VM-2G | O1 (VM limit) in 3/3 — the largest budget |
| **CA** claim below headroom (V2) | 3 | defaults, H = 2 GiB | 1 submission, L_A = 805306368 (768 MiB), same blob shape | no OOM; `jstat` OU + 786432 KiB at each of the 2 launches (U measured), two "Error launching … EOFException", app FAILED, RM up through a 120 s hold, probe ≥ 99 % |
| **CW** well-formed blob (V2, attribution) | 3 | defaults, H = 2 GiB | 1 submission, `--wellformed` | no OOM; AM container started on the NM twice, app FAILED (AM exits without registering), heap flat (< 5 MiB step), RM up, probe ≥ 99 % |
| **I1** intervention: bound the claim (V4) | 3 + 3 | diagnostic build: `Token.readFields` reads both lengths with `WritableUtils.readVIntInRange(in, 0, Text.DEFAULT_MAX_LEN)` and `kind`/`service` with `readFields(in, Text.DEFAULT_MAX_LEN)`; `Credentials.readFields` likewise for the aliases and secret values (the cap the phase-1 constraint already applies to identifier fields). Diff saved as `harness/i1/token-cap.diff`; built with `mvn -o -pl hadoop-common-project/hadoop-common package -DskipTests -Dmaven.javadoc.skip=true` on a `copy-source.sh` copy; the jar replaces `share/hadoop/common/hadoop-common-3.4.2.jar` in a separate distribution copy (check with `yarn classpath`). The unmodified build must still give O1. | 3 × T-VM payload, 3 × T-heap payload | no OOM; RM log "Error launching … java.io.IOException: expected integer less or equal to 1048576, got 2147483647" (`WritableUtils.java:365-367`) twice, app FAILED, `jstat` flat (no step ≥ 1 MiB), RM up, probe ≥ 99 % |
| **I1-CW** throughput check | 1 | I1 build | `--wellformed` | as CW: the AM container still launches (the bound does not stop legitimate work) |
| **A-sites** supporting | 1 each | defaults, H = 2 GiB | L = 2147483647 at `--site password`, `alias`, `secret` | O1 with top frame `Token.readFields(Token.java:316)`, `Text.ensureCapacity(Text.java:331)` (via `Credentials.java:428`), `Credentials.readFields(Credentials.java:439)` |
| **A-rec** (optional, last, 1 run) | 1 | H = 2 GiB, `yarn.resourcemanager.recovery.enabled=true` with the default `FileSystemRMStateStore` under the run folder (a non-capacity deployment choice, as HA deployments make; labelled) | T-VM payload, then restart the RM at the same heap and watch 20 min | record whether the recovered application is relaunched and halts the RM again (a crash loop) and after how long; no prediction is load-bearing |

V-mapping: V1 = T-VM-2G and T-heap-2G (3/3 each) and T-VM-def (3/3); V2 = CA and CW; V3 = the `jstat`/GC-log step of L
(R0, CA, T-heap ≥ 3.5 GiB) and the dump at failure vs the counted bytes (`ReceivedBytes`, no claim counter);
V4 = I1 (6 runs) with I1-CW for throughput; V5 = the FATAL stack + `rm.out` + `rm.exit` + GC log + dump (2 GiB);
V6 = every capacity setting default in T arms (§2.3); V7 = 2 GiB (standing rule) up to the JVM default heap (VM limit),
≈ 3 GiB for the heap-space flavour.

`sha256 of §1–§2 at freeze: 6ab2169116997e3dc0b25757765daf373719d899e02cc9ad978416c170da991d` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-06 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 ran in one fresh OOM-agent session working as Jingsong on 2026-12-06, on `pc72` (node lock
`/mydata/s4/NODE-LOCK`, owner `jingsong-U3-oom-stage2`, held 13:00–16:14 MST; the node was idle 15:17–16:12 while the
session was stopped by an API usage limit during the A-rec watch, which had already finished). It checked the freeze first (sha256 of §1–§2 =
`6ab21691…991d`, equal to the stated hash), built the I1 jar, then ran **33 runs** in four sequential batches
(`harness/spec-r0.txt`, `spec-main.txt`, `spec-up.txt`, `spec-arec.txt`; 13:18–15:20 MST, ≈ 2 h of node time
including the build, within the ≤ 40 runs / ≤ 3 h budget of §2.7). **Amendments to §2 after the freeze: none**;
implementation notes N1–N4 in [`amendments.md`](amendments.md).

**Harness** (`harness/`; copy on the node under `/mydata/jingsong-oom/U3/harness/`): `run.sh` (one run: fresh
configuration and state, RM in the foreground under an exit-status wrapper, NM with `--daemon`, records, `jstat -gc` at
100 ms, 1 s sampler of `VmRSS`/`VmHWM` and RM JMX, victim probe, driver, endpoint extraction, RM restart after an exit,
dump analysis), `batch.sh` + the four spec files (sequential driver; PID file `/mydata/s4/DRIVER-jingsong-U3.pid`, removed
at the end of each batch), `SubmitClaim.java` (driver, §2.5; also logs the serialized size of its submit request),
`RmProbe.java` (victim probe, §2.5), `dump-analyze.sh` (JDK 8 `jhat`: histogram, every `byte[]` ≥ 1 MiB,
`Credentials`/`Token` counts), `summarize.py` (one JSON line per run; all readings in `logs/summary-all.jsonl`),
`i1/token-cap.diff` (I1 patch). Run data on `pc72` under `/mydata/jingsong-oom/U3/runs/<run>/` (trimmed at the end, see
"Left on the node"); excerpts per run in `logs/<run>/`.

**Environment (recorded per run).** `pc72` (`hostname -f` = `pc72.cloudlab.umass.edu`; the JVM names it
`node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), Ubuntu 22.04, kernel `5.15.0-203-generic`, 125.8 GiB RAM,
an 8 GiB swap partition (1.3 MB used, `VmSwap` not sampled; the RM's RSS high-water mark stayed ≤ ≈ 0.8 GiB in the 2 GiB
runs). Hadoop 3.4.2 from `/mydata/jingsong-s4/hadoop-base`, copied to `/mydata/jingsong-oom/U3/hadoop` (unpatched) and
`hadoop-i1` (I1 jar only). OpenJDK `1.8.0_514` (`25.514-b01`), `+UseParallelGC`, no `-Xms`. The RM ran in the login
session's cgroup (`memory.max` = `max`, `memory.swap.max` = `max`: no container limit). RM command line = the
`yarn --daemon` one plus `-Xmx<heap>` from `YARN_RESOURCEMANAGER_HEAPSIZE` and the §2.3 GC-log flags (+ heap dump in the
2 GiB arms), logging to `RFA` (`cmdline.txt` per run). `conf-diff.txt`: `hadoop.tmp.dir`, `yarn.resourcemanager.hostname`,
`yarn.nodemanager.local-dirs`/`log-dirs` (and `yarn.resourcemanager.recovery.enabled=true` in A-rec only). Resolved
settings from the RM's own `/conf` (`getconf.txt` per run) = §2.3 exactly: `amlauncher.thread-count` 50, `am.max-attempts`
2, `minimum-allocation-mb` 1024, `maximum-allocation-mb` 8192, `resource.memory-mb` -1 (NM registered with 8192 MiB, 8
vcores), `delegation-token.max-conf-size-bytes` 12800, `ipc.maximum.data.length` 134217728, `client.thread-count` 50,
`recovery.enabled` false, `yarn.acl.enable` false, `hadoop.security.authentication` simple, `application-https.policy`
NONE, CapacityScheduler, `fs.defaultFS` `file:///`; queue `root.default` `maxAMLimitPercentage` 10.0,
`AMResourceLimitMB` 1024. Resolved heap layout (`VM.flags`): 2 GiB → `MaxNewSize` 682.5 MiB, old capacity 1365.5 MiB
(GC log `ParOldGen … (1398272K)`); 3 GiB → old 2048.0 MiB (`(2097152K)`); 3.5 GiB → old ≈ 2389.5 MiB; 4 GiB → old
≈ 2731 MiB; JVM default `MaxHeapSize` = 32,210,157,568 B (30.0 GiB). **B** (live heap by histogram before the driver,
eight runs) = 33.0–34.1 MB.

### 3.1 Runs and readings

"Exit" = time from the driver's `submitApplication` call to the RM's exit status (`rm1.exit`, epoch ms written by the
wrapper). Probe = victim calls OK/total (two calls per second); its baseline (30 s before the driver) was 62/62 OK,
p50 2 ms, p99 56–101 ms in every run. Every OOM below was thrown in thread `ApplicationMasterLauncher #0` and logged as
`ERROR … YarnUncaughtExceptionHandler: Thread Thread[ApplicationMasterLauncher #0,5,main] threw an Error.  Shutting down
now...`, followed by `ExitUtil: Halt with status -1: HaltException` (`YarnUncaughtExceptionHandler.java:69`) and, in
`rm.out`, `Halting due to Out Of Memory Error...`; **no `SHUTDOWN_MSG`** in any of them (the halt skips the shutdown hooks);
no kernel or cgroup OOM kill (`dmesg`) in any run.

| Run(s) | Arm | Heap | Load (blob / submit request) | Endpoint | Key readings |
|---|---|---|---|---|---|
| R0 | reachability | 2 GiB | (a) `--wellformed` (135 B / 229 B), then (b) L = 268435456 (21 B) | none (by design) | (a) NM: 2 × "Start request for container_…", both AM containers exit 0, app FAILED ("failed 2 times due to AM Container … exited with exitCode: 0"); (b) attempt 1 "Error launching … java.io.EOFException" at `Token.readFields(Token.java:313)` (the `readFully` after the allocation), `jstat` **EU + 270,442 KiB** in one 100 ms sample at the launch (= 262,144 KiB claim + allocation noise; baseline noise ≤ 43 MiB); attempt 2 `EOFException` at `Credentials.readTokenStorageStream(Credentials.java:275)` (the magic) with **no** step (§3.2 item 1); app FAILED, RM up, probe 192/192 after the submissions; B = 34.1 MB |
| T-VM-2G-1..3 | **T-VM-2G** | 2 GiB | L = 2147483647, `--site identifier` (21 B / 117 B) | **O1 3/3**: `OutOfMemoryError: Requested array size exceeds VM limit` at `Token.readFields(Token.java:311)` ← `Credentials.readFields(:430)` ← `readTokenStorageStream(:287)` ← `AMLauncher.setupTokens(:234)` ← `createAMContainerLaunchContext(:204)` ← `launch(:119)` ← `run(:341)` ← `ThreadPoolExecutor.runWorker`; halt; **`exit=255`** | exit **2925 / 2941 / 2739 ms**; no GC between the launch and the OOM (YGC/FGC unchanged); one "Launching masterappattempt_…_000001", no AM container on the NM; dumps (analysed, deleted): 460 / 101 / 98 MB files, 425 / 77 / 74 MB of objects (the OOM dump is taken without a GC, so it includes garbage), **no `byte[]` ≥ 1 MiB**, 2–3 `Credentials`, 2 `Token`; probe 3–4 of 4–5 OK between submission and exit, then the call in flight hangs (connection refused, retried) until the harness's restart |
| T-heap-2G-1..3 | **T-heap-2G** | 2 GiB | L = 2147483632 (21 B / 119 B) | **O1 3/3**: `OutOfMemoryError: Java heap space`, same stack and thread; halt; `exit=255` | exit **1692 / 1849 / 2980 ms**; GC log: two `Full GC (Allocation Failure)` right before the OOM (e.g. `ParOldGen: 30721K->24962K(1398272K)`), the 2048 MiB array cannot fit the 1365.5 MiB old generation; dumps (analysed, deleted): 48 MB files, **26.7–27.4 MB of objects (≈ B)**, no `byte[]` ≥ 1 MiB |
| CA-1..3 | **CA** claim below headroom | 2 GiB | L_A = 805306368 (21 B / 112 B) | **none** 3/3 | attempt 1 `EOFException` at `Token.java:313`, attempt 2 at `Credentials.java:275`; `jstat` one step of 782–804 MiB at the first launch, **OU 32 → 800.6–800.7 MiB** (+768 MiB: the claim, allocated in old and left there as garbage through the 120 s hold, no full GC), no step at attempt 2; app FAILED; RM up; probe 244–250/244–250 OK, p99 5–6 ms |
| CW-1..3 | **CW** well-formed blob | 2 GiB | `--wellformed` (135 B / 229 B) | **none** 3/3 | NM 2 × "Start request for container" per run, AM containers exit 0, app FAILED; OU flat 32.5–32.7 MiB; largest 100 ms EU+OU step 50–70 MiB vs 32–46 MiB in the same run's baseline (TLAB refills; §3.2 item 3); RM up; probe 248–252/248–252, p99 5–6 ms |
| I1-VM-1..3, I1-heap-1..3 | **I1** lengths capped at `Text.DEFAULT_MAX_LEN` (diagnostic build) | 2 GiB | T-VM payload ×3, T-heap payload ×3 (21 B / 115–117 B) | **none** 6/6 | attempt 1: "Error launching … java.io.IOException: expected integer less or equal to 1048576, got 2147483647" (I1-heap: "… got 2147483632") at `WritableUtils.readVIntInRange(WritableUtils.java:366)` ← `Token.readFields(Token.java:310)` (patched line); attempt 2: "Bad header found in token storage." (`Credentials.java:277`); app FAILED; OU flat 31.5–32.8 MiB, largest step 41–63 MiB vs baseline 23–45 MiB (no claim-sized step); RM up; probe 244–250/244–250 OK, p99 5–6 ms. The unmodified build gives O1 with the same payloads (T-VM-2G, T-heap-2G) |
| I1-CW-1 | **I1-CW** throughput | 2 GiB | `--wellformed` on the I1 build | none | as CW: 2 AM containers started on the NM, exit 0, app FAILED; OU 32.6 MiB; probe 252/252 — the bound does not stop a legitimate tokens blob |
| T-heap-3G-1 | boundary | 3 GiB | as T-heap-2G | **O1** `Java heap space`, same stack; halt; `exit=255` | exit 1826 ms; two `Full GC (Allocation Failure)`, `ParOldGen: 35153K->29373K(2097152K)`: old capacity exactly 2048 MiB, too small for the 2 GiB + 16 B array with B > 0 |
| T-heap-3.5G-1, T-heap-4G-1 | boundary | 3.5 GiB, 4 GiB | as T-heap-2G | **none** | the claim is **allocated**: one `jstat` step of 2.03–2.08 GiB, **OU → 2079.5 MiB** (old capacity 2389 / 2731 MiB), then `EOFException` at `Token.java:313`, attempt 2 at `:275`, app FAILED; the 2 GiB of garbage stays in old through the 120 s hold (GC log at exit `ParOldGen … used 2129432K`); RM up; probe 246–248/246–248, p99 5–7 ms. **Heap-space boundary in (3, 3.5] GiB**, as predicted |
| T-VM-4G-1, -8G-1, -16G-1 | upward | 4, 8, 16 GiB | as T-VM-2G | **O1** 1/1 each (VM limit), same stack; halt; `exit=255` | exit 2489 / 1586 / 1635 ms; no GC before the OOM |
| T-VM-def-1..3 | **T-VM-def** shipped heap | JVM default = **30.0 GiB** | as T-VM-2G | **O1 3/3** (VM limit), same stack; halt; `exit=255` | exit **1496 / 2428 / 2427 ms**; no GC before the OOM |
| A-sites (password, alias, secret) | supporting | 2 GiB | L = 2147483647 at the password (22 B), alias (19 B), secret (22 B) | **O1** 1/1 each (VM limit); halt; `exit=255` | top frames as predicted: `Token.readFields(Token.java:316)`; `Text.ensureCapacity(Text.java:331)` ← `readWithKnownLength(:384)` ← `Text.readFields(:349)` ← `Credentials.readFields(Credentials.java:428)`; `Credentials.readFields(Credentials.java:439)`; exit 2699 / 2838 / 2803 ms; dumps (analysed, deleted) 77–79 MB of objects, no `byte[]` ≥ 1 MiB |
| A-rec-1 | optional: RM recovery on (`yarn.resourcemanager.recovery.enabled=true`, default `FileSystemRMStateStore` under the run folder; labelled non-capacity deployment choice) | 2 GiB | T-VM payload (21 B / 115 B), then the RM restarted at the same heap 30 s after each exit, 20 min watch | **O1, then O1 again after recovery** (VM limit, `Token.java:311`; halt; `exit=255` both times) | rm1 exit 2336 ms after submission. rm2 (up 5.8 s after the restart) recovered the application ("Recovering app … with 1 attempts", attempt 1 recovered as LAUNCHED, app ACCEPTED, "Attempt recovered after RM restart") and served normally (probe 1801/1801 OK, p50 2 ms) until the AM liveness monitor expired attempt 1 (`yarn.am.liveness-monitor.expiry-interval-ms` = 900000, default): `State change from LAUNCHED to FINAL_SAVING on event = EXPIRE`, then "Launching master…_000002" and the same OOM on `ApplicationMasterLauncher #1` → halt, **rm2 exit 255 900.9 s after it came up**. rm3 recovered the application with 2 attempts (attempt 2 not final) and was still up when the watch ended (306.9 s, before its own 900 s expiry; probe 611/611 OK). Whether rm3 would relaunch a third time or fail the application (max-attempts 2) was not observed. Harness bug during rm3 (amendments.md N5): spurious restart calls refused by the `yarn` pid check, no effect on rm3 |

**After the halt (every T and A run).** The NodeManager stays up and retries the RM (`Retrying connect to server:
…:8031`, 30 lines per outage); every client call fails or hangs (the probe's call in flight hung until the harness
restarted the RM 30 s after the exit; one ERR at the exit). The restarted RM (same heap, same configuration) came up in
5.2–5.3 s in all 16 cases with recovery off, the NM resynced and re-registered ("Node not found resyncing"), and the application list was
**empty**: with recovery off (the default) the crafted application, and every other application the RM had, is forgotten.
The probe then ran 68–101/68–101 OK.

**U vs K.** The RM counts nothing in this path. K proxies: the blob is 19–22 bytes, the whole `SubmitApplicationRequest`
proto 112–127 B (229–232 B with the well-formed blob), well under the 128 MiB frame (D2) and unrelated to the 12800-byte
`tokensConf` check (D6). U: the claim is allocated as asked — +262,144 KiB (R0, 256 MiB, eden), +786,432 KiB (CA,
768 MiB, old), +2 GiB (3.5/4 GiB heaps, old) in one step each — or refused at once (L > 2147483645 → VM limit at every
heap) or after two full GCs (2 GiB claim at ≤ 3 GiB). Amplification: ≈ 2³¹ claimed bytes per 21 blob bytes ≈ 1.0 × 10⁸;
768 MiB allocated per 21 bytes in CA.

### 3.2 Deviations from the design and notes

1. **One claim per application, not one per attempt** (amendments.md N4). After the first parse fails, the AM
   `ContainerLaunchContext`'s tokens buffer is left at its end (`tokens.rewind()` at `AMLauncher.java:235` runs only after a
   successful parse), so attempt 2 fails at the magic read (`Credentials.java:275`, I1 build `:277`) without allocating.
   §2.1 step 6 and the CA row predicted a second allocation; it does not happen (R0, CA, T-heap-3.5G/4G: one step each).
   This changes nothing in the T arms (the first parse halts the RM) and halves the predicted U in CA.
2. **Line numbers.** The allocation is `Token.java:311` as designed; the `readFully` that throws `EOFException` after it is
   `:313` (§2.1 said `:312`).
3. **"Heap flat (< 5 MiB step)"** (CW, I1) is below what `jstat` resolves here: eden "used" moves in TLAB-sized steps of
   ≈ 25–45 MiB per 100 ms even in the idle baseline. Read instead: no claim-sized step (the claims of 256 MiB – 2 GiB stand
   out by an order of magnitude) and a flat old generation.
4. **Dumps at the VM-limit OOM** are taken without a GC, so their object totals (74–425 MB) include garbage; the heap-space
   dumps follow two full GCs and show ≈ B (26.7–27.4 MB). Either way no `byte[]` ≥ 1 MiB exists: the refused array is never
   created and nothing else filled the heap.
5. **Driver.** After the RM's exit the driver's YARN client retried for ≈ 113 s before reporting the RM unreachable
   (T-VM-2G-1); from T-heap-2G-1 on the harness stops it 15 s after the exit (N3). Endpoint timing comes from the RM wrapper.
6. **Probe during the outage.** The probe's client retries rather than failing, so the outage shows as one call that hangs
   from the exit until the restart (36–52 s) after one ERR; with no restart, every call would fail until an operator
   restarts the RM.
7. **Dumps.** Every heap dump was analysed with `jhat` and deleted (size and sha256 prefix in `logs/<run>/deleted-dumps.txt`):
   T-VM-2G `fa1e8260…`, `5f1ccaf8…`, `13b0e1bd…`; T-heap-2G `180f827c…`, `247e5b64…`, `3ea886d9…`; A-sites `d4c388c8…`,
   `e71d323a…`, `8af7a5a0…`.

**Left on the node (`pc72`, 2026-12-06 16:14 MST):** no process of ours (no Hadoop daemon, YARN container, driver, probe, `jstat` or `jhat`); the node lock and the driver PID file removed; no heap dump. `/mydata/jingsong-oom/U3/` ≈ 40 MB: `runs/` (33 run folders plus the two aborted R0 attempts, trimmed to logs, GC logs, `jstat`/sampler/probe logs and records; NM local dirs, tmp and pid dirs deleted), `excerpts/` (= this folder's `logs/`), `harness/`, `batch.log`, `i1-build.log`, `token-cap.diff`. The two distribution copies (`hadoop/`, `hadoop-i1/`) and the I1 source copy were deleted (re-creatable from `/mydata/jingsong-s4/hadoop-base` and `harness/i1/token-cap.diff`).

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md)).
- **Protocol status (detail):** `verified-OOM · deployment` — V1 T-VM-2G 3/3, T-heap-2G 3/3 and T-VM-def 3/3 at the
  shipped 30.0 GiB default heap (plus T-VM-4G/8G/16G and T-heap-3G 1/1 each; all at k = 1 submission); V2 CA 3/3 and CW 3/3
  no OOM; V3 `jstat` steps of exactly the claim (256 MiB, 768 MiB, 2 GiB) against a 21-byte blob and a ≈ 120-byte request
  that no counter charges; V4 I1 6/6 no OOM with I1-CW still launching the AM; V5 the FATAL stack in
  `ApplicationMasterLauncher #0` with top frame `Token.java:311` (and the sites `:316`, `Text.java:331`, `Credentials.java:439`),
  `rm.out` "Halting due to Out Of Memory Error...", `exit=255`, the GC log's two `Full GC (Allocation Failure)` before the
  heap-space flavour, and dumps showing no other holder; V6 every capacity setting at its default (`getconf.txt` from the
  RM's `/conf`); V7 2 GiB (ideal) up to the JVM default heap for the VM-limit flavour; ≤ 3 GiB for the heap-space flavour
  (boundary (3, 3.5] GiB). Both flavours are single allocations the JVM refuses (owner ruling of 2026-12-06), labelled.
- **Reason:** under the default `simple` authentication the ResourceManager does not look at an application's AM tokens
  blob when it is submitted; it parses it first on an `ApplicationMasterLauncher` thread once the AM container is
  allocated, and the Writable `Credentials` format makes it allocate every length the blob claims before reading the bytes.
  A job submitter's 21-byte blob that claims a token identifier of 2³¹ − 1 bytes therefore makes the RM request a
  `byte[2147483647]`; the JVM refuses it (`Requested array size exceeds VM limit`) at every heap tested, 2 GiB to the shipped
  30 GiB default, and a 2 GiB claim (`2147483632`) fails with `Java heap space` up to a 3 GiB heap. `AMLauncher.run` catches
  only `Exception`, so the Error reaches the RM's `YarnUncaughtExceptionHandler`, which halts the JVM on any
  `OutOfMemoryError`: the RM exits with status 255 1.5–3 s after the submission, every user of the cluster loses it, and
  with recovery off every running and queued application is forgotten. The same payload with a claim that fits (CA) or a
  well-formed blob (CW) leaves the RM up, and bounding the claimed lengths (I1) turns the parse into an `IOException` and
  removes the OOM, so the endpoint follows the claimed length alone. Interpretation: unprotected amplification (≈ 10⁸
  claimed bytes per blob byte, no length check) and a suspected implementation defect — the submit-time validation that
  YARN-2893 added for non-secure clusters was moved under `isSecurityEnabled()` by YARN-5910.
- **For retry:** not applicable.
- **Owner notes:** (a) the endpoint is a refused single allocation, not exhaustion of a full heap (the heap holds ≈ B at the
  failure) — counted by the 2026-12-06 ruling, both flavours labelled; (b) A-rec (recovery on, a non-default deployment choice): the recovered application halts the restarted RM again when its first attempt expires (900 s) and attempt 2 is launched — one submission cost two RM outages here; a third relaunch was not observed in the 20-min watch; (c) OC-26's secure-RM and
  NodeManager paths (§1.2) were not run.
