# hbase B1 — one Append that repeats a column builds one full merged copy per repeat  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Owner review 2026-12-12 (O2):** body now says the AccessController runs used simple authentication (Kerberos not
  run) and includes a ~25-line Java reproduction (from the case `harness/B1Client.java`, `setup` + `append` modes,
  table renamed `t`; compiles against the 2.6.7 client jars, not re-run in this form). Settled as suggested: report as new and link HBASE-13073 with the difference; keep "another
  user's cell"; leave out the k = 80 WAL-encoder exit and the WRITE-only user seeing the old value in the Append
  result (**information-exposure lead, never in public JIRA; check separately before any follow-up**); fix wording
  unchanged. Account line below ("without the real name") waits on the JIRA real-name decision (`FIRST-WAVE.md`).
  On the day of sending: re-check the loop on master / branch-2; convert to JIRA wiki markup.

- **Channel and address / JIRA project:** public Apache JIRA, project **HBASE** (issues.apache.org/jira), `Bug`, from the
  account without the real name. Not `security@`: with the project's security settings on, the trigger needs a
  principal with WRITE on the column (stage 3-b), so it is not a no-credential case; and the HBase Security Model lists
  neither DoS nor insecure-configuration reports as vulnerabilities (`security-policies.md` §1–§2). Link HBASE-12948,
  HBASE-13073, HBASE-22274, HBASE-18043, HBASE-30092.
- **Built from:** `paper/upstream-report/drafts/BRIEF-public-1b.md`, `BRIEF.md`; `paper/upstream-report/README.md`
  (§2, §3); `paper/upstream-report/security-policies.md`; `experiments/OOM-exp/hbase/cases/_INDEX.md` (B1 row);
  `experiments/OOM-exp/hbase/cases/HRegion.reckonDeltasByStore--duplicate-qualifier-append-builds-k-merged-cells/HRegion.reckonDeltasByStore--duplicate-qualifier-append-builds-k-merged-cells.md`
  (§1–§4) and its `amendments.md` (H1, H2, N1, N2); `experiments/OOM-exp/hbase/stage3-jira-check/B1.md`;
  `experiments/OOM-exp/hbase/stage3b-client-trigger/B1.md` (incl. "3-b confirm runs"). Every permalinked line checked
  in `systems/hbase/source` (root `pom.xml` `<revision>2.6.7</revision>`).

### Vetting (BRIEF-public-1b Step 1)

| Criterion | Finding | Evidence |
|---|---|---|
| **V. Verdict** | **true positive**, `verified-OOM · deployment`, V1–V7 all met. T-2G 3/3 (k = 400, 7,237 B, 192 merged copies, RS killed +6.0 s); T-def (shipped 30.0 GiB heap) 3/3 (k = 6,000, 108,038 B, 3,043 copies, +74.4 / +65.9 s, +202.2 s in the run that wrote a 32 GB dump); 4/8/16 GiB 1/1 each. No owner ruling changes it. | case file §3.1, §4 table V1–V7 |
| **N. Novelty** | stage 3-a **`new`**. Re-read the related issues: HBASE-12948 created the last-edit-wins loop (correctness, 8-byte Increment cells, memory not discussed); HBASE-13073 proposed forbidding repeated columns in one mutation because they "put more traffic to RS", closed Not A Problem in 2022 with no comment — same trigger shape, but no holder, no merged-copy cost, no OOM; HBASE-22274/24401/18043 are the per-cell cap itself; HBASE-30092 is another holder (heartbeat rendering an in-flight request). None is the same defect. Loop unchanged on master/branch-2 (history clone 2026-12-08/09). | `stage3-jira-check/B1.md` "Closest issues", "Owner flag", "Upstream after 2.6.7" |
| **P. Privilege** | open default (`simple`, no authorization): any claimed user name, **run** (stage 2). With AccessController on: **WRITE** on the table/family/column, **confirmed** 3/3 under AccessController + `simple` (no KDC); READ-only user denied 0/3. No READ needed; the large cell may be another user's (confirmed: owner's cell). Kerberos login itself not run. | `stage3b-client-trigger/B1.md` label, "Secured levels", "3-b confirm runs" |
| **D. Documented bound** | **strong** on the OOM claim, per-cell in scope: `hbase.server.keyvalue.maxsize` — "Maximum allowed size of an individual cell, inclusive of value and all key components. … This is a safety setting to protect the server from OOM situations." (`hbase-default.xml:590-598` at `rel/2.6.7`). It bounds each merged cell (passes 10,485,728 ≤ 10,485,760 each time) but not how many one Append builds. The request cap (`hbase.ipc.max.request.size`, 256 MiB) is a code default, not documented in `hbase-default.xml`. | permalink in the report; case file §2.1 "Why each control misses it" |
| **F. Fix** | intervention I (merge only the last delta of a run of equal qualifiers): **3/3** at 2 GiB (k = 400) + **1/1** at the default heap (k = 6,000): no OOM, max heap after GC 56.3–56.7 MB, stored value identical (last byte 143 / 111). I-tp: distinct-qualifier Append and equal-qualifier Increment unchanged. Changes the Append's *response* from k cells to 1. | case file §2.8 diff, §3.1 I-2G, I-def, I-tp |
| **H. Heap** | **OOMs at the shipped default heap** (no `HBASE_HEAPSIZE` → JVM default, 30.0 GiB on the 125 GiB node), 3/3; no heap boundary from 2 GiB up. | case file §3.1 T-def, §4 V7 |
| **B. By-design risk** | **medium.** For "works as designed": HBASE-13073 (repeated columns in one mutation) was closed Not A Problem, and a reply "writers are trusted / use quotas" is possible. Against it: the k−1 merged copies are discarded anyway (last edit wins), a one-line change removes them with the stored value unchanged, no setting can bound it (quotas charge delta bytes), and the docs sell the per-cell cap as OOM protection. | `stage3-jira-check/B1.md`; `stage3b-client-trigger/B1.md` "Condition and how common" |

**Verdict: RECOMMEND** — new, triggered alone by any client that may write one column, kills the RegionServer at the
shipped default heap 3/3 past a limit documented as OOM protection, with a tested 4/4 fix that keeps the stored value.

- **Claims to double-check before sending:**
  - 2 GiB: k = 400, 7,237-B request, OOM in an RPC handler at `HRegion.java:4102`, 192 copies (97.6–97.9 % of heap), RS
    killed by `OnOutOfMemoryError` +6.0 s, 3/3 — case file §3.1 T-2G-1..3.
  - Default heap 30.0 GiB: k = 6,000, 108,038 B, ≈ 3,043 copies, killed +65.9 to +74.4 s (two runs without a dump) — §3.1
    T-def-1..3; the third run (+202.2 s) wrote a heap dump first, which is why the draft says "about 66–74 s".
  - Controls: same k on a 1 KiB cell, 3/3 at 2 GiB + 3/3 at default, no OOM; k = 10 on the big cell, 3/3, no OOM — §3.1
    CA-2G, CA-def, CB.
  - Fix 3/3 + 1/1, stored value identical — §3.1 I-2G, I-def; I-tp.
  - WRITE-only user 3/3 killed, READ-only 0/3 under AccessController (`simple`, no KDC) — stage 3-b "3-b confirm runs".
  - Victim user: no operation completed after the kill (windows 123–271 s) — §3.2 note 4.
  - "Unchanged on master and branch-2" — stage 3-a "Upstream after 2.6.7" (history clone of 2026-12-08/09); re-check on
    the day of sending.
  - Test machine: 40 cores, 125 GiB RAM, Ubuntu 22.04, OpenJDK 1.8.0_514, CMS (set by `bin/hbase`) — §3 "Environment".
- **Open questions for the owner:**
  1. **HBASE-13073 (owner flag in 3-a).** The draft links it and says why this differs (memory, not traffic). If you rate
     it *partial*, the label becomes `known-wontfix / by design (partial)` and the report should be framed as a reopen /
     follow-up of HBASE-13073 instead of a new issue.
  2. **"No READ needed / another user's cell".** The draft states it in one clause (confirmed 3/3). Keep it, or drop it to
     keep the issue purely about memory? Stage 3-b owner question 3 (a WRITE-only user receives the old value in the
     Append result) is **not** in the draft: unchecked against JIRA and a separate, security-flavoured point.
  3. **Second exit on the success path** (no claim in the draft): at 2 GiB, k = 80 (1,477 B) already kills the RS in the
     WAL encoder after all merged cells exist (CAL-80/160). Mentioning it would strengthen "small k suffices" but it is
     calibration, not a V1 arm. Left out.
  4. **Kerberos not run**; the AccessController confirm used `simple` auth. The draft says "with AccessController enabled"
     only, not Kerberos.
  5. The suggested fix changes the Append's response (1 cell instead of k equal-key cells). The draft says so; developers
     may prefer rejecting repeated qualifiers or a per-Append merged-bytes cap instead.
  6. Anonymity: the draft names no host, user or path; the test users are described as "a second user".
- **Attachments to prepare:** none (public JIRA); reproduction "on request" from the case folder `harness/`
  (`B1Client.java`, `run.sh`) and `harness/intervention/dedupe.diff` if asked.

---

**Project:** HBASE
**Issue type:** Bug
**Component/s:** regionserver
**Affects Version/s:** 2.6.7
**Priority:** Major

**Summary:** RegionServer: an Append that repeats one column builds a full merged copy of the old value per repeat, unbounded, heap OOM

**Description**

`hbase.server.keyvalue.maxsize` is documented as "a safety setting to protect the server from OOM situations", but it
limits only each merged cell: the number of merged cells one Append builds is not bounded by it (or by any other
limit), so a client that may write one column can make the RegionServer run out of heap.

*Environment.* HBase 2.6.7 binary, pseudo-distributed (one RegionServer, carrying `hbase:meta`), 40-core 125 GiB Linux
node, OpenJDK 8. Every capacity setting at its shipped default; `bin/hbase` defaults (CMS,
`-XX:OnOutOfMemoryError="kill -9 %p"`).

*Reproduction.* With the stock client: one Put of a 10,485,700-byte cell (accepted), then one `Table.append` that calls
`addColumn` k times on that same column with a 1-byte value each (≈ 18 bytes per repeat on the wire).
- RS heap 2 GiB, k = 400 (7.2 KB request): `OutOfMemoryError: Java heap space` in an RPC handler inside
  `reckonDeltasByStore` after 6 s, 192 merged 10 MiB arrays live (98 % of the heap), RS killed: 3/3.
- Default heap (no `HBASE_HEAPSIZE`; 30 GiB on this machine), k = 6,000 (108 KB): ≈ 3,043 merged arrays, RS killed after
  about 66–74 s: 3/3. Also at 4, 8, 16 GiB.
- Controls: the same request against a 1 KiB cell (3/3 at 2 GiB, 3/3 at default heap), and k = 10 against the big cell
  (3/3): no OOM.
- With AccessController enabled (simple authentication; Kerberos not run), a user with only WRITE on the table killed the RS (3/3), using a cell written by another
  user; a READ-only user was denied.
- After each kill, no operation on a second user's table completed.

*Root cause.* Equal-qualifier deltas do not advance the current-value index (HBASE-12948, last edit wins), so each is
merged with the same old value into a fresh `byte[old + delta]`; the size check runs per merged cell, and all are kept
in `cellPairs`/`results` until the call ends:
- https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L4087-L4089
- https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L4100-L4104
- https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java#L4107-L4120
- https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/resources/hbase-default.xml#L590-L598

The loop is unchanged on master and branch-2.

*Suggested fix.* Only the last delta of a run of equal qualifiers survives, so skip merging the earlier ones. With that
change (`continue` when the next delta has the same qualifier) the k = 400 and k = 6,000 runs gave no OOM
(3/3 at 2 GiB, 1/1 at default heap), heap at baseline, stored value identical; distinct-column Appends and Increments
unchanged. It returns one cell instead of k. Alternatives: reject repeated qualifiers or cap merged bytes per Append.

*Related.*
- HBASE-12948: introduced the last-edit-wins loop; correctness only.
- HBASE-13073 (Not A Problem): repeated columns seen as extra traffic; this is k full copies of the stored value on the server.
- HBASE-22274 / HBASE-18043: the per-cell cap; per cell by design.
- HBASE-30092: a different allocation during long in-flight calls.

*Reproduction program.* Stock 2.6.7 client, table `t` with family `f` created beforehand; run against a RegionServer
with `HBASE_HEAPSIZE=2g` (k = 400) or the default heap (k = 6000):

```java
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class RepeatedQualifierAppend {
  public static void main(String[] args) throws Exception {
    int k = Integer.parseInt(args[0]);                 // 400 at a 2 GiB RS heap, 6000 at the default heap
    byte[] f = Bytes.toBytes("f"), q = Bytes.toBytes("q"), row = Bytes.toBytes("r");
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.retries.number", 0);     // client side only: do not resend after the RS dies
    try (Connection c = ConnectionFactory.createConnection(conf);
         Table t = c.getTable(TableName.valueOf("t"))) {
      byte[] big = new byte[10_485_700];               // just under hbase.server.keyvalue.maxsize (10 MiB)
      java.util.Arrays.fill(big, (byte) 0x41);
      t.put(new Put(row).addColumn(f, q, big));        // accepted
      Append ap = new Append(row);
      for (int i = 0; i < k; i++) {
        ap.addColumn(f, q, new byte[] { (byte) i });   // k one-byte deltas on the same column
      }
      t.append(ap);                                    // RS builds k merged ~10 MiB copies
    }
  }
}
```

Control: the same program with a 1 KiB first Put (no OOM).
