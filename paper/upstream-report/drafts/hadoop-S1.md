# hadoop S1 (+ B30) — NameNode `getBatchedListing`: the HDFS-5788 location budget is reset for every path and skipped for file paths, so one call locates up to 100 whole files; heap OOM  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Owner review 2026-12-12 (O2):** body now states plainly that legal files did not OOM at the 30 GiB default heap
  (the default-heap OOM needs the `concat` file); added a ~35-line legal-file reproduction with the standard API
  (from the B30 harness `WriteWide.java` + `StockBatch.java`, W-arm shape: one 10,000 × 1 MiB file named 100 times,
  10 concurrent calls; compiles against the 3.4.2 jars, not re-run in this form). Settled as suggested: Hadoop B9
  (`concat`) not reported now (second wave); B30 boundary "up to 16 GiB"; novelty wording kept; `concat` only in prose;
  side findings left out. Account line waits on the JIRA real-name decision (`FIRST-WAVE.md`). On the day of sending:
  re-check trunk; convert to JIRA markup.

- **Channel and address / JIRA project:** public Apache JIRA, project **HDFS**, `Bug`, from the account without the real
  name. Not a `security@` case: under Kerberos the trigger needs an authenticated principal (by code; see P).
- **One report for S1 and B30 (root-cause group `H-batched-listing`): yes.** Both are the same defect (the per-listing
  location budget is created inside `getListing`, once per path of a batched call, and a file path skips it) and have the
  same tested fix (I1, one budget per batched call: S1 0/3, B30 0/3). They differ only in file size: B30 uses legal
  10,000-block files and shows the defect without any other bug, but only at heaps ≤ 16 GiB. S1 adds a 49,152-block file
  built with `concat` (B9's enabler) and reaches the OOM at the JVM-default heap. The report leads with the shared root
  cause, gives B30 as the "no other bug needed" evidence and S1 as the "default heap" evidence. The `concat` bypass of
  `max-blocks-per-file` is a different defect (B9, group `H-concat-blocks`, related HDFS-15392). It is only mentioned and
  linked here, so that the developers cannot close this issue as "fix concat instead".
- **Built from:** `BRIEF.md`, `BRIEF-public-1b.md`; `paper/upstream-report/README.md` §2–3; `security-policies.md`;
  `experiments/OOM-exp/hadoop/cases/_INDEX.md` rows S1, B30, B9; S1 case file
  (`cases/dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo/…md`, Summary, §3.1–§3.12, §4 with
  owner rulings) and its `amendments.md` (headings A1–A4); B30 case file
  (`cases/dfs.batched.ls.limit--per-path-location-budget-whole-files-per-call/…md`, Summary, §3.1, §3.4–§3.8, §4);
  `stage3-jira-check/S1.md`, `stage3-jira-check/B30.md` (head and table); `stage3b-client-trigger/S1.md`;
  `kerberos/README.md`. There is no `S1-incidents.md` and no `kerberos/S1/`. Every permalinked line and quoted doc line was
  re-read in `systems/hadoop/source` (root `pom.xml` 3.4.2).

### Vetting

| Criterion | Finding |
|---|---|
| **V. Verdict** | **True positive**, `verified-OOM · deployment`, combo (S1 §4, owner rulings 2026-12-07: CC near miss accepted as "below", repeated paths are in scope). V1: JVM-default heap (30.0 GiB) 3/3, OOM at 453 / 494 / 557 s. V2: CA (legal file) 0/3, CB (one path per call) 0/3, CC (2 calls) 0/3, with CC a near miss (old generation 95.5–96.8 % after full GC). V3: 98 % of live heap is the `LocatedBlock` build. V4: I1 0/3. V5: dumps and handler stacks. V6: all capacity settings at default. V7: shipped heap, and also 2/8/16 GiB. The stock client also reached the OOM (ST, 517 s). B30 is also a true positive: 8 GiB 3/3 at 146 / 160 / 130 s, CB/CC/I1 0/3 each (B30 §4). |
| **N. Novelty** | Stage 3-a label `known-fixed (incomplete) (partial: HDFS-5788)`. **HDFS-5788 (fixed in 2.3.0, `ff430219466` in 3.4.2) covered** one located listing: `getListing` of one directory stops adding entries once `dfs.ls.limit` (1,000) block locations are spent ("This helps to prevent excessively large response payloads", [`FSDirStatAndListingOp.java#L265-L266`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSDirStatAndListingOp.java#L265-L266)). **It misses three things.** (1) `getBatchedListing` (HDFS-13616, added in 3.3.0, after the fix) calls `getListing` once per path. The budget is a local at `#L251`, so it starts again at 1,000 for each of up to 100 paths. (2) A path that names a file returns at `#L236-L243`, before the budget exists, with every block located. HDFS-5788's own design note concedes the whole-entry gap. (3) Nothing bounds locations or bytes per call or NameNode-wide. The call loop counts only entries (`FSNamesystem.java:4297`, `:4323`). HDFS-13616's DoS answer ("per-call overhead … very similar to … 100-item partial listings") is true for entries, not for locations. I re-read the other related keys (HADOOP-8942 open, a responder-queue holder; HDFS-16986, still per listing; HDFS-16044; HDFS-15392; HDFS-17768/17800; HADOOP-16898). None of them is this defect. Trunk is unchanged after 3.4.2 (snapshot 2026-12-08). **Files disagree:** stage 1 labelled it `new` (HDFS-5788 related only); stage 3-a's owner flag calls the `partial` match borderline. Either way the draft states it as "HDFS-5788 is incomplete". |
| **P. Privilege** | Stage 3-b: **alone · any user name**. **Run** as a claimed non-superuser in its own home directory under `simple`, with no grant. No lower level: there is no HTTP route to `getBatchedListing`, and the one-path WebHDFS reads stay below the heap (CB shape). **Kerberos: not run** (the Kerberos kit covers C1, B32 and C5 only). **By code it holds for any authenticated principal with no grant:** [`NameNodeRpcServer.java#L1204-L1223`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/NameNodeRpcServer.java#L1204-L1223) checks only startup. The permission checks do not depend on the auth method (traverse only for a file path, `FSDirStatAndListingOp.java#L57`, `#L76-L80`; `concat` needs WRITE on one's own directory). Listings never request block tokens (`createFileStatus(…, needLocation, false)` at `#L241`, `#L262`), so enabling block tokens with Kerberos does not change the per-block cost. Service-level authorization is off by default (`core-default.xml` `hadoop.security.authorization` = false), and when it is on, `security.client.protocol.acl` ships as `*` (`hadoop-policy.xml:27-28`). |
| **D. Documented bound** | **Weak.** `dfs.batched.ls.limit` (`hdfs-default.xml:5103-5109`): "Limit the number of paths that can be listed in a single batched listing call." That counts paths, not their size; the text also carries copy-paste residue from `dfs.ls.limit` ("printed by ls … will be printed"). `dfs.ls.limit` (`:5113-5118`): "Limit the number of files printed by ls." The location budget is not documented for users. Its purpose is stated only in the code comment above and in HDFS-5788. `dfs.namenode.fs-limits.max-blocks-per-file` (`:484-490`): "enforced by the Namenode on write. This prevents the creation of extremely large files". This is strong for S1's `concat` enabler, but that enabler is B9's defect. Stage 3-a: "Documented: no". |
| **F. Fix** | V4 **I1** (one location budget per batched call: the first path spends it, and the existing `hasMore`/`startAfter` paging returns the rest). S1: 0/3 at the default heap, heap ≤ 624 MiB after full GC, probe 100 %. B30: 0/3 at 8 GiB. I1-RD shows the stock iterator still pages through all 100 listings (S1 §3.6–3.7; B30 §3.6–3.7). Supporting S1 arm **I2** (`concat` checks the limit): the second concat is refused, and the same load then gives no OOM (1 run). |
| **H. Heap** | **S1 OOMs at the shipped JVM-default heap** (30.0 GiB on a 125 GiB node), 3/3. It also OOMs at 2/8/16 GiB (25/109/332 s). The OOM is caught in IPC handlers, but the NameNode serves almost nothing from the first seconds and does not recover after the client stops (builds of closed calls go on), so it needs a restart. **B30 (legal files)** OOMs at 2/4/8/12/16 GiB but **not** at 30.0 GiB (69 % worst-window STW, probe kept). Its boundary is an open owner call: (12, 16] or (16, 30.0] GiB. |
| **B. By-design risk** | **Medium.** For a fix: the defect undoes an earlier fix's stated purpose, the code change is small, and it was tested with paging intact. A file path skipping the budget is hard to defend. Against: (1) the default-heap OOM needs a file past `max-blocks-per-file` (the separate `concat` gap), so the reply may be "fix HDFS-15392"; B30 answers that only for heaps ≤ 16 GiB. (2) The client names one path 100 times, so the reply may be "abuse; use FairCallQueue / Kerberos". B30's TD arm (100 distinct files) shows repeats are not needed. (3) The reply may be "lower `dfs.batched.ls.limit`", or that the API is `@Unstable` (HADOOP-16898), although the server RPC is open to every user. |

**Verdict: RECOMMEND** (first public wave, as one report covering S1 and B30): a tested, small fix for an earlier fix
(HDFS-5788) that the batched API silently undid, with an OOM at the shipped default heap and a no-other-bug variant at
smaller heaps. The documented bound is weak, so this rests on the HDFS-5788 angle rather than on a user-facing setting.

- **Claims to double-check before sending:**
  - S1 at 30.0 GiB: OOM 453 / 494 / 557 s, 3/3, `GC overhead limit exceeded`, no call answered, not recovered. S1 §3.4, §4.
  - One S1 call = 4,915,200 `LocatedBlock`s, 1,466,494,540 B serialized. S1 §3.5 (CC row), `_INDEX.md` S1 row.
  - S1 controls CA/CB/CC 0/3 each; I1 0/3; ST (stock client) OOM at 517 s; 2/8/16 GiB at 25/109/332 s. S1 §3.5–§3.8.
  - B30: one call = 1,000,000 located blocks, ≈ 299 MB response; 8 GiB 3/3 (130–160 s); 12 GiB 3/3; 16 GiB 3/3 in later
    waves; none at 30.0 GiB; TD (distinct files) 118 s, W (no `concat`, 1 MiB blocks) 125 s; CB/CC/I1 0/3. B30 §3.4–§3.8, §4.
  - Machine: 32 cores, 125 GiB, OpenJDK 1.8.0_514, Parallel GC (S1 §3.1, B30 §3.1).
  - Kerberos statement: code reading only (stage 3-b S1 "`simple` auth vs Kerberos"; my check of the lines in P).
  - Both responses exceed the client default `ipc.maximum.response.length` (134,217,728 B): my arithmetic from the sizes
    above; the stock-client arms failed by the 120 s RPC timeout first (S1 §3.7 ST, B30 §3.7 ST-D).
- **Open questions for the owner:**
  1. One report for S1 + B30 as drafted? Should the `concat` gap (B9) go out at the same time as its own issue, so that the
     two can link each other? If B9 is not sent, the report still stands on B30 at ≤ 16 GiB.
  2. B30 boundary: the draft says "every heap up to 16 GiB", which avoids choosing between (12, 16] and (16, 30.0]. OK?
  3. Novelty framing: stage 1 said `new`, stage 3-a says `known-fixed (incomplete)` (borderline). The draft says "HDFS-5788's
     budget is bypassed", which fits both readings.
  4. Detail level: a file of ~49k one-byte blocks via `concat`, and one path repeated 100 times, are named in prose (no
     code). Under Kerberos a principal is needed, so I judged this acceptable for public JIRA.
  5. Side findings not in the report: retained protobuf trees of answered calls (S1 A4 holder); daemon threads
     (`GcTimeMonitor`, `NameNodeResourceMonitor`) killed by uncaught OOMs; a NameNode exit via `RedundancyMonitor` in one
     B30 16 GiB run. Mention any of these?
- **Attachments to prepare (private reports only):** none (public JIRA). If a reproduction is requested: S1
  `harness/BuildConcat.java`, `harness/BatchFlood.java`, `harness/StockBatch.java`, `harness/run.sh` (and B30's harness for
  the legal-file variant).

---

**Project:** HDFS
**Issue type:** Bug
**Component/s:** namenode
**Affects Version/s:** 3.4.2 (trunk unchanged)
**Suggested priority:** Major

**Summary:** NameNode `getBatchedListing` resets the HDFS-5788 location budget for each path and skips it for file paths, so one call can locate 100 whole files and exhaust the heap

**Description:**

HDFS-5788 added a location budget (`dfs.ls.limit` locations per listing) "to prevent excessively large response
payloads", and `dfs.batched.ls.limit` limits a batched call to 100 paths. But the located blocks of one
`getBatchedListing` call are bounded by neither, or by any other limit. So a client with an ordinary user identity can
make the NameNode run out of heap.

*Environment.* Hadoop 3.4.2, unmodified. One NameNode and one DataNode on a 32-core, 125 GiB Linux node, OpenJDK 8,
Parallel GC. Every capacity setting at its shipped default (10 handlers), `simple` authentication.

*Reproduction.* As a non-superuser, 10 concurrent `getBatchedListing` calls (`needLocation` = true), each naming 100 file
paths:
- 100 legal files of 10,000 one-byte blocks (or one such file 100 times): each call builds 1,000,000 `LocatedBlock`s
  (≈ 299 MB response). `OutOfMemoryError: GC overhead limit exceeded` in the IPC handlers with no call answered, 3/3 at
  8 GiB (130–160 s); also at 2, 4, 12 and 16 GiB. The same happens with 1 MiB blocks written without `concat`, and with
  the stock `batchedListLocatedStatusIterator`.
- One file of 49,152 one-byte blocks, built with `concat` (which does not check `max-blocks-per-file`, see HDFS-15392),
  named 100 times: each call builds 4,915,200 `LocatedBlock`s (1.47 GB serialized). OOM at the **JVM-default heap
  (30.0 GiB)** 3/3, after 453–557 s.
- With legal files only, the 30 GiB default heap did **not** run out of memory (≈ 69 % of the worst minute in GC, and
  the probe client kept being served); the default-heap OOM above needs the `concat`-built file.
- Controls, 0/3 each: one path per call; 2 concurrent calls; legal files at the default heap.

Both response sizes are above the client's default `ipc.maximum.response.length`. After the OOM the NameNode stays up
but serves almost nothing until restart, because the builds of abandoned calls continue.

*Root cause.*
- [`FSNamesystem.java#L4278-L4283`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSNamesystem.java#L4278-L4283): one `getListingInt` per path. Only entries are counted ([`#L4323`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSNamesystem.java#L4323)).
- [`FSDirStatAndListingOp.java#L251`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSDirStatAndListingOp.java#L251): the budget is local to one listing.
- [`#L236-L243`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSDirStatAndListingOp.java#L236-L243) → [`#L452-L454`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSDirStatAndListingOp.java#L452-L454): a file path returns before any budget exists, with every block located.

*Suggested fix (tested).* One location budget per batched call: stop after the path that exhausts it and let the existing
`hasMore`/`startAfter` paging return the rest. This gave no OOM in 3/3 runs at both settings above, the heap stayed below
0.7 GiB, and the stock iterator still returned all 100 listings.

*Kerberos.* Not run. By code the path is the same for any authenticated principal with no grants (listings carry no block
tokens).

*Related.*
- HDFS-5788: bounds one listing; `getBatchedListing` came later and multiplies it.
- HDFS-13616: the per-call cost was argued for entries, not locations.
- HDFS-15392: `concat` creates many small blocks; this issue needs none (legal files suffice).
- HADOOP-8942: a different holder (the responder queue).

*Reproduction program* (legal-file variant, standard client API only; NameNode with `HADOOP_HEAPSIZE_MAX=8g`, run as an
ordinary user in its home directory):

```java
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.*;
import org.apache.hadoop.hdfs.DistributedFileSystem;

public class BatchedListingLocations {
  public static void main(String[] args) throws Exception {
    DistributedFileSystem fs = (DistributedFileSystem) FileSystem.get(new URI(args[0]), new Configuration());
    Path file = new Path(args[1]);                     // e.g. /user/<you>/wide
    if (!fs.exists(file)) {                            // 10,000 blocks of 1 MiB (= max-blocks-per-file, min block size)
      byte[] mib = new byte[1 << 20];
      try (FSDataOutputStream o = fs.create(file, true, 65536, (short) 1, 1L << 20)) {
        for (int i = 0; i < 10_000; i++) o.write(mib);
      }
    }
    List<Path> paths = new ArrayList<>();
    for (int i = 0; i < 100; i++) paths.add(file);     // dfs.batched.ls.limit = 100 paths
    List<Thread> ts = new ArrayList<>();
    for (int t = 0; t < 10; t++) {                     // one call per IPC handler (10 by default)
      Thread th = new Thread(() -> {
        try {
          RemoteIterator<PartialListing<LocatedFileStatus>> it = fs.batchedListLocatedStatusIterator(paths);
          while (it.hasNext()) it.next();              // each call locates 100 x 10,000 blocks
        } catch (Exception e) { System.out.println(e); }
      });
      th.start(); ts.add(th);
    }
    for (Thread th : ts) th.join();
  }
}
```
