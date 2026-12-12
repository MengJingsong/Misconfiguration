# Hadoop U4 — NameNode keeps every ACL entry name forever, with no length limit  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Owner review 2026-12-12 (O2):** stays in the public first wave (the retention after `removeAcl` and delete carries
  it despite the weak documented bound). Added a ~40-line reproduction with the standard `FileSystem.setAcl` API
  (rewritten from the case `harness/AclNames.java`; same entry counts and name length, compiles against the 3.4.2
  client jars, not re-run in this form). Settled as suggested: Kerberos not run (by code, stated); WebHDFS `dr.who`
  route left out; restart/exit sentence kept (2 GiB only, stated); name length kept; no latency number. Account line
  ("without the real name") waits on the JIRA real-name decision (`FIRST-WAVE.md`). On the day of sending: re-check
  trunk; convert to JIRA markup.

- **Channel and address / JIRA project:** public Apache JIRA, project **HDFS** (issues.apache.org/jira), `Bug`, from the
  account without the real name. Not a `security@` case: with Kerberos on, the trigger needs an authenticated principal
  (see P below), so the "no credentials with security on" stop rule of `BRIEF-public-1b.md` does not apply.
- **Built from:** `paper/upstream-report/drafts/BRIEF.md`, `BRIEF-public-1b.md`; `paper/upstream-report/README.md` (§2, §3);
  `paper/upstream-report/security-policies.md`; `experiments/OOM-exp/hadoop/cases/_INDEX.md` (U4 row);
  `experiments/OOM-exp/hadoop/cases/SerialNumberManager.USER--setacl-long-names-interned-forever/SerialNumberManager.USER--setacl-long-names-interned-forever.md`
  (§1–§4) and its `amendments.md` (N1–N6); `experiments/OOM-exp/hadoop/stage3-jira-check/U4.md`;
  `experiments/OOM-exp/hadoop/stage3b-client-trigger/U4.md`. There is no `U4-incidents.md` and no `kerberos/U4/` run.
  Every permalinked line and every quoted doc line was re-read in `systems/hadoop/source` (3.4.2).

### Vetting (BRIEF-public-1b step 1)

| Criterion | Finding | Evidence |
|---|---|---|
| **V. Verdict** | **true positive**, `verified-OOM · deployment` (a caught handler OOM counts, owner ruling 2026-12-06). V1–V7 met, no design amendments. Runs: T-2G 3/3 (k = 17, 17, 17); T-4G/8G/16G 1/1 each (k = 36, 73, 147); T-def 3/3 at the JVM-default 30.0 GiB (k = 278, 278, 307), all inside the predicted bands; controls CA 0/3 and CB 0/3 OOM; RS-E 3/3 (exit after restart); 25 runs in all. | case file §3.1, §4 "Protocol status"; `_INDEX.md` U4 row |
| **N. Novelty** | stage 3-a **`new`**. Re-read of the listed issues: HDFS-7454 (put ACL names into `SerialNumberManager`; a memory optimisation, nothing on removal or length), HDFS-4236/HDFS-4171 (removed the 31-character WebHDFS user-name limit; a "reasonable limit" was asked for and never added; WebHDFS only), HDFS-11421 (WebHDFS ACL regex, no length bound, not on RPC), HDFS-16798/16933/17175 (id counter/race), HDFS-7447/15248 (entry-count cap configurable; Not A Problem), HDFS-5620/7456 (per-inode `AclFeature` dedup), HADOOP-8361 (Writable string lengths on the edit log), YARN-6918 (YARN queue ACLs). **None is the same defect**: no issue reports names outliving their ACL/inode or the table's unbounded growth. Trunk (2026-12-08) unchanged on all involved files. | `stage3-jira-check/U4.md` table and "Upstream after 3.4.2"; case file §1.4 |
| **P. Privilege** | **any user name that owns one inode** (e.g. its home directory), reach **alone** — **run** (claimed non-superuser under `simple`, owning only its home dir). **Kerberos (by code, not run):** the only check before the interning is `checkOwner` (`FSDirAclOp.java:142`), done on the authenticated caller's short name; everything after authentication is the same code, so under Kerberos it becomes **any authenticated principal that owns a file or directory** (its home dir, or one it may create) — no grant, group or quota. The extra `simple`-only route (unauthenticated WebHDFS as `dr.who` given a 1777 directory, code only) **closes** under Kerberos (SPNEGO). | `stage3b-client-trigger/U4.md` "Where the permission check sits", "`simple` auth vs Kerberos"; source `FSDirAclOp.java:133-151` |
| **D. Documented bound** | **weak.** The only documented limit on ACLs is the entry count: `HdfsPermissionsGuide.md:224` "Note that you can not have unlimited amount of ACL entries for a given file or directory. The maximum number is 32 for access and 32 for default entries which is 64 in total." and `:248` "A file with an ACL incurs an additional cost in memory in the NameNode compared to a file that has only permission bits." The count cap is a resource control only in the HDFS-4685 design quoted in HDFS-7447 ("to limit resource consumption"), not in shipped docs. Nearby limits a user might assume apply, but do not: `dfs.namenode.fs-limits.max-component-length` = 255 ("maximum number of bytes … in each component of a path", `hdfs-default.xml:458-463`, paths only) and `dfs.namenode.fs-limits.max-xattr-size` (bounds xattr names that go into the same manager, `:3337-3345`). No doc bounds ACL name length or says names are kept after the ACL is gone. | source docs as quoted; `stage3-jira-check/U4.md` "Documented: no" |
| **F. Fix** | **I1** (diagnostic patch: reject any ACL entry name > 255 characters in `AclTransformation`): **0/3 OOM** over 40 calls, every attacker call `AclException`, heap back to baseline, the probe's short-name `setAcl` 100 % OK. **I2** (`dfs.namenode.acls.enabled=false`): 0/1 OOM but disables ACLs for everyone. | case file §3.1 rows i1-1..3, i2-1; `harness/i1/acl-name-cap.diff` |
| **H. Heap** | **OOMs at the shipped default heap** (JVM default 30.0 GiB, no `HADOOP_HEAPSIZE_MAX`): 3/3, k = 278, 278, 307, after full-GC thrash (worst 60 s window 0.99–1.00 stopped). Endpoint at every budget is a **caught** IPC-handler OOM, NameNode stays up with its heap pinned (83–98 % of used heap). The **exit** (status 1, `FSEditLogAsync` OOM on the first call after a restart) was run only at **2 GiB** (RS-E 3/3). | case file §3.1 tdef-1..3, rse-1..3; §3.2 notes 1, 3, 4 |
| **B. By-design risk** | **medium-low.** Likely pushback: "786,432-character names are unrealistic / ACL owners are trusted / size your heap". Answers in the data: the names are never freed even after `removeAcl` and deleting the directory (CB 3/3, R0(c)) — a leak no setting explains; with ordinary 16-character fresh names the same table filled a 2 GiB heap at ≈ 9 M names and stalled the NameNode (A125, 1 run); a 255-character cap costs nothing for real names (I1). The "works as designed" angle is mostly about the name length, less about retention. | case file §3.1 cb, r0, a125, i1 rows |

**Verdict: RECOMMEND** — `new`, triggered alone by any ordinary user (any authenticated principal under Kerberos), OOM at
the shipped default heap 3/3, a cheap fix tested 3/3, and a retention-after-delete leak that is hard to call by design;
the one weak point is D (the documented 32-entry limit counts entries, not name bytes). If the owner requires a
**strong** documented bound for the first public wave, this becomes **SECOND WAVE** (README §2 lists it there today).

- **Claims to double-check before sending:**
  - R = 88.08 MB retained per call; request and `OP_SET_ACL` 44.04 MB; 56 fresh names of 786,432 characters per call;
    28 + 28 named entries (32 + 32 stored) — case file §3.1 r0, "Per-call slope", §3 "Environment".
  - k = 17/17/17 at 2 GiB; 278/278/307 at 30.0 GiB; stack `ByteString.copyFrom` ← `SetAclRequestProto` parse in an IPC
    handler, caught — §3.1 t2g, tdef rows; §3.2 note 1.
  - CA 0/3 (40 identical 44 MB calls, same names); CB 0/3 (11 calls, then `removeAcl` + `delete -r`: `[C` unchanged
    within 0.01 %) — §3.1 ca, cb rows.
  - RS-E 3/3 at 2 GiB: edits replay restores the table; next fresh call → `FSEditLogAsync` OOM, exit status 1 — §3.1
    rse rows, §3.2 note 4. Only a superuser `saveNamespace` + restart drops dead names (RS-I, 1 run).
  - A125: 16-character names, ≈ 9 M names → full-GC thrash, OOM at 11.43 M names, 2 GiB, 1 run — §3.1 a125.
  - Kerberos statement is **code reading only**, not run.
  - Machine description (40 cores, 125 GiB, Ubuntu 22.04, OpenJDK 1.8.0_514, Parallel GC) — §3 "Environment".
- **Open questions for the owner:**
  1. **D is weak** (see table). RECOMMEND or keep in the second wave as README §2 has it?
  2. **Kerberos.** Not run (no `kerberos/U4/`). The draft states the Kerberos reach as code reading. A Kerberos re-run would
     only add the principal (stage 3-b: "not worth a dedicated run"); send as is, or run it first like C1/C5/B32?
  3. **WebHDFS `dr.who` route** (unauthenticated under `simple`, given a 1777 dir such as the JobHistory
     `done_intermediate`; code only) is left out of the public text on purpose (it would be a no-credential trigger
     under `simple`, and is unverified). Keep it out?
  4. **Restart/exit claim** was run only at 2 GiB; the draft says so. Keep the exit sentence?
  5. **Name length.** The draft gives the real name length (786,432 characters); it is a plain parameter, not an exploit
     detail. Fine for a public issue?
  6. **Minor wording difference between files:** `_INDEX.md` says operations "up to 30 s" at 30 GiB, the case file §3.2
     says calls up to 25 s (attacker) and probe max 30.5 s (tdef-2); the draft avoids the number.
- **Attachments to prepare (private reports only):** none (public JIRA; on request the owner could share
  `harness/AclNames.java` and `harness/run.sh` from the case folder).

---

**Project:** HDFS
**Issue type:** Bug
**Component/s:** namenode
**Affects Version/s:** 3.4.2
**Suggested priority:** Major
**Links:** relates to HDFS-7454, HDFS-4236

**Summary:** NameNode: ACL entry names are interned in `SerialNumberManager` with no length limit and never removed; an
ordinary user's `setAcl` calls exhaust the NameNode heap

**Description:**

An ACL is documented to be limited to 32 access and 32 default entries, but the *names* in those entries are bounded
neither in length nor in lifetime: every name of a stored ACL is kept in the NameNode-wide `SerialNumberManager.USER`/`GROUP`
table until the process exits, even after the ACL is removed or the file is deleted, so a client with an ordinary user
account that owns one directory (e.g. its home directory) can make the NameNode run out of heap.

*Environment.* Hadoop 3.4.2, unmodified; one NameNode and one DataNode on a 40-core, 125 GiB Linux node, OpenJDK 8, default
Parallel GC. Every capacity setting at its shipped default (`ipc.maximum.data.length`, `dfs.namenode.max.op.size`, ACLs on,
handler count). `simple` authentication; by code the same path applies under Kerberos to any authenticated principal that
owns an inode (not run). NameNode heap 2, 4, 8, 16 GiB and the JVM default (30.0 GiB).

*Reproduction.* One non-superuser client repeatedly calls `setAcl` on a directory it owns, each call with 28 access and 28
default named entries whose names are fresh and 786,432 characters long (44 MB request and edit op, within every limit).
Each accepted call leaves 88 MB in the name table. The NameNode throws `OutOfMemoryError: Java heap space` in an IPC handler
at call 17 (3/3) at 2 GiB and at calls 278, 278, 307 (3/3) at the 30 GiB default heap, after a full-GC stall. The error is
caught, but the heap stays pinned; after a restart the edit log re-interns every name and the next such call makes the
`FSEditLogAsync` thread fail and the NameNode exit (3/3, 2 GiB). Controls: the same 44 MB requests with repeated names 0/3
OOM; 11 calls followed by `removeAcl` and deleting the directory: no memory released (3/3). With 16-character fresh names
the same table filled a 2 GiB heap at about 11 M names.

*Root cause.*
- Names are kept with no length check: https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/permission/AclEntry.java#L164-L169
- Only entries are counted: https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/AclTransformation.java#L319-L331
- Each name is interned when the ACL is stored: https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/AclEntryStatusFormat.java#L85-L98
- `SerialNumberMap` adds names and has no remove: https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/SerialNumberMap.java#L58-L82

*Suggested fix.* Reject ACL entry names longer than 255 characters (as `dfs.namenode.fs-limits.max-component-length` does
for path components). Tested: 0/3 OOM over 40 such calls, ordinary short-name ACLs unaffected. The table could also
drop unreferenced names (untested).

*Related.* HDFS-7454 put ACL names into this table (memory optimisation; no length or removal discussed). HDFS-4236
removed the WebHDFS user-name length limit and asked for "a reasonable limit", never added. HDFS-16798/HDFS-16933 fixed the
table's counter, not its growth. HDFS-7447/HDFS-15248 concern the entry count.

*Reproduction program.* Standard client API, run as a non-superuser against a directory it owns (e.g. its home
directory) on a NameNode with `HADOOP_HEAPSIZE_MAX=2g` (about 17 calls) or the default heap (about 300 calls):

```java
import java.net.URI;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.fs.permission.*;

public class LongAclNames {
  public static void main(String[] args) throws Exception {
    FileSystem fs = FileSystem.get(new URI(args[0]), new Configuration());   // e.g. hdfs://namenode:8020
    Path dir = new Path(args[1]);                                            // a directory the user owns
    int calls = Integer.parseInt(args[2]);
    char[] fill = new char[786_432];
    Arrays.fill(fill, 'x');
    for (int n = 0; n < calls; n++) {
      List<AclEntry> spec = new ArrayList<>();
      for (AclEntryScope scope : AclEntryScope.values()) {                  // ACCESS and DEFAULT
        spec.add(entry(scope, AclEntryType.USER, null, FsAction.ALL));
        for (int j = 0; j < 28; j++) {                                       // 28 named entries per scope
          String prefix = String.format("m%06d%s%02d", n, scope.name().charAt(0), j);
          System.arraycopy(prefix.toCharArray(), 0, fill, 0, prefix.length());
          spec.add(entry(scope, AclEntryType.USER, new String(fill), FsAction.READ_EXECUTE));  // fresh 786,432-char name
        }
        spec.add(entry(scope, AclEntryType.GROUP, null, FsAction.READ_EXECUTE));
        spec.add(entry(scope, AclEntryType.OTHER, null, FsAction.READ_EXECUTE));
      }
      fs.setAcl(dir, spec);                                                  // accepted: 32 + 32 entries
    }
    fs.removeAcl(dir);                                                       // the names stay in the NameNode heap
  }

  static AclEntry entry(AclEntryScope s, AclEntryType t, String name, FsAction p) {
    AclEntry.Builder b = new AclEntry.Builder().setScope(s).setType(t).setPermission(p);
    if (name != null) b.setName(name);
    return b.build();
  }
}
```
