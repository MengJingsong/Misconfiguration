# cassandra B16 — range-tombstone bounds are counted by neither the tombstone threshold nor the local read-size tracker  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Owner review 2026-12-12 (O2):** added a ~25-line Python reproduction (official `cassandra-driver`; same bound
  shape, range count and batching idea as the case `harness/B16Load.java`; batches of 20 as in the runs —
  syntax-checked only, not run in this form). Settled as suggested: keep the c = 8 control clause; the 65,536-B bound
  flush failure stays out (separate lead, `experiments/OOM-exp/cassandra/leads/range-delete-64k-bound-flush.md`, being
  checked read-only); no x86 run; single-node claim only; check the JIRA component in the create form. Account line
  waits on the JIRA real-name decision (`FIRST-WAVE.md`). On the day of sending: re-check trunk; convert to JIRA markup.

- Channel and address / JIRA project: **public JIRA**, project CASSANDRA. Not a security@ case: with
  `PasswordAuthenticator` + `CassandraAuthorizer` on, a client that has not logged in is refused before any statement is
  parsed (`QUERY` before STARTUP → `0x000a`), and the trigger needs `MODIFY` + `SELECT` on a table
  (`stage3b-client-trigger/B16.md`, "3-b confirm", claim table row "Pre-auth").
- Built from: `paper/upstream-report/drafts/BRIEF.md`, `BRIEF-public-1b.md`, `paper/upstream-report/README.md`;
  `experiments/OOM-exp/cassandra/cases/_INDEX.md` row (B16, OC-282 +5);
  `cases/tombstone_failure_threshold--range-marker-bound-bytes/tombstone_failure_threshold--range-marker-bound-bytes.md`
  (Summary, §1, §3, §4) and its `harness/i2.diff`; `stage3-jira-check/B16.md`; `stage3b-client-trigger/B16.md` (incl.
  "3-b confirm"); `paper/a11-columns/default-heap-draft.md` row B16; source `systems/cassandra/source` (5.0.9):
  `conf/cassandra.yaml:1805-1815, 2013-2026`, `conf/cassandra-env.sh:51-68`, `db/ReadCommand.java:582-601, 699-702,
  743-795`, `db/ReadResponse.java:197-201`, `db/rows/RangeTombstoneBoundMarker.java:164-167`,
  `db/rows/RangeTombstoneBoundaryMarker.java:197-200`, `db/rows/BTreeRow.java:532-541`, `config/Config.java:526, 535`.

### Step 1 — vetting

| Criterion | Finding | Evidence |
|---|---|---|
| V. Verdict | **true positive**, `verified-OOM · deployment`, bypass, attributed; V1–V7 met. T (2 GiB, one read): heap OOM **3/3** (+ `CAL-2G`, 4/4); matched control M (same 99,998 markers, 1,000-B bounds) **0/3** over 636 reads; byte tracker on at 64 MiB (`E-RT`) still OOM **3/3**; 31,744 MiB, 6 concurrent reads: **3/3**. 3-b under auth: 1/1 (T-AUTH) + 1/1 (ALONE-AUTH, same role writes and reads in one lifetime). | case file §3 runs table, §4 V1–V7 and condition table; `stage3b-client-trigger/B16.md` "Runs" |
| N. Novelty | **new**. Re-read the listed issues: 6117/5143 introduced the threshold as a count (by design, nothing on bytes); 12707 is the 2.x `gatherTombstones` holder on a 40 M-cell partition far over the threshold; 16850/16896 added the read-size tracker but no issue reports that it omits marker bounds; 13624 is upgrade/compaction; 8559 the warning message (fixed); 18424 a paging proposal; 9205/2848 (replicas scanning after timeout) is older and closed as duplicate, and the 5.0.9 cancellation checker exists but has no marker hook. None is the same defect. JQL `unsharedHeapSize AND RangeTombstone`: 0 hits. | `stage3-jira-check/B16.md` table + "Reason"; case file §1 "JIRA prior art" |
| P. Privilege | **data role** (`MODIFY` + `SELECT` on one admin-made `(pk int, ck text, v int)` table), alone, **run (confirmed)** under `PasswordAuthenticator` + `CassandraAuthorizer`: 1/1 from markers written in an earlier lifetime, 1/1 writing and reading in one lifetime with no operator step. The role could not alter `gc_grace_seconds` or touch other keyspaces. Multi-node blast radius by code only. | `stage3b-client-trigger/B16.md` "3-b confirm", "Label … (confirmed)" |
| D. Documented bound | **strong for the byte tracker, weak–medium for the threshold.** `local_read_size_fail_threshold` (`cassandra.yaml:2023-2026`): "When read_thresholds_enabled: true, this tracks the size of the local read (as defined by heap size), and will warn/fail based off these thresholds" — exactly this memory, but **off by default** (`Config.java:526`), and when on it charged the 1.1–1.6 GiB read 4,866,323 B. `tombstone_failure_threshold` (`cassandra.yaml:1805-1815`): "we need to keep the tombstones seen in memory … this can cause performance problems and even exaust the server heap … Adjust the thresholds here if you understand the dangers" — presents the count as the heap guard; does not claim a byte bound. | yaml lines checked in source; case file §3 "IC", §4 V3 |
| F. Fix | I2 (count the bound: `bound.dataSize()` added to both markers' `unsharedHeapSize()`, two lines, `harness/i2.diff`) with the tracker at 64 MiB: **0/3** OOM, every `t` read aborted at 5,570 markers (74,975,550 B). I (threshold 10,000): 0/3. Both protect by refusing the read. I2 only works if the operator enables the off-by-default tracker. | case file §3 rows `I2-2G-*`, `I-2G-*`; §4 V4 |
| H. Heap | **OOM shown at the shipped default heap.** The test node has 64,249 MiB RAM, so `cassandra-env.sh` (G1) resolves min(32,124, 31,744) = **31,744 MiB** (direct 15,872 MiB, as run): OOM at 6 concurrent reads, **3/3** (`CAL-31744M`, `REP-31744M-1..2`). No matched control or intervention at that heap (V2/V4 come from 2 GiB). Also 2 GiB (c = 1, 3/3), 4 GiB (c = 1), 8 GiB (c = 3), 16 GiB (c = 4), 1/1 each. `candidates.py`'s "largest failing heap 31 GiB" = this 31,744 MiB, which *is* the shipped default here. | case file §4 V7 + condition table; `cassandra-env.sh:51-68`; `default-heap-draft.md` row B16 ("yes") |
| B. By-design risk | **medium.** Against us: the count unit is by design (6117); 12 KB clustering bounds and ~1.2 GB of range deletes in one partition look like an anti-pattern; "enable read thresholds" is the likely first answer. For us: the run with read thresholds enabled still OOMs 3/3 because `unsharedHeapSize()` leaves the bound out while `BTreeRow` counts its clustering — a plain accounting bug with a two-line fix; one read below the threshold kills a 2 GiB node; no warning is logged for the fatal read. | case file §4 "Interpretation"; 3-b claim table "Operator visibility" |

**Verdict: RECOMMEND** — new, triggerable alone by an ordinary data role (confirmed with auth on), OOM shown at the
shipped default heap, and the documented byte guard (`local_read_size_fail_threshold`) demonstrably does not count
these bytes, with a tested two-line fix.

- Claims to double-check before sending:
  - Run counts and endpoints: case file §3 runs table and §4 condition table (T 3/3, M 0/3, E-RT 3/3, I2 0/3, I 0/3,
    31,744 MiB 3/3).
  - `LocalReadSize` 4,866,323 B for both `t` and `m`, response capacity 1,605.7 MiB: case file §3 "IC".
  - Shipped heap 31,744 MiB on this node: `cassandra-env.sh:51-68` + 64,249 MiB RAM (case file §3 "Environment"); the
    run's `MaxDirectMemorySize` 15,872 MiB matches the shipped `heap_limit / 2`.
  - "Read timeout does not cancel a marker-only scan": code reading (`QueryCancellationChecker` has no
    `applyToMarker`) plus indirect evidence (ReadStage active 32 with 6 client reads at 31,744 MiB, case file §3
    "Predictions vs readings"); **not directly tested** (3-b claim table, last row). The draft words it as observed
    behaviour + code, not as a proven defect.
  - Fatal read logs no tombstone warning: 3-b "Runs" bullets.
  - Permalinks: line numbers checked in `systems/cassandra/source` (5.0.9). That directory is not its own git checkout,
    so the tag itself was not re-checked with `git describe` (the case file checked the build jar hash).
- Open questions for the owner:
  1. **Matched control under concurrency:** the 1,000-B-bound control survives at c = 1 (0/3) but the same shape OOMed at
     c = 8 on 2 GiB (`CAL-M-2G`, 1/1, a single sweep). The draft mentions it in one clause as further evidence that the
     count alone does not bound memory; drop it if you prefer the clean control.
  2. **Side finding (not in this report):** in 3-b a data role's range delete with a 65,536-B bound was accepted at
     write, and the table's next flush then failed with `AssertionError … exceeded maximum of 65535 bytes`
     (`stage3b-client-trigger/B16.md`, claim table row "Clustering bound"). It is a separate bug; a separate report?
  3. **Platform:** every run was on an 8-core aarch64 node; no x86 run. The draft says "Arm (aarch64)".
  4. **Single node, RF 1:** the coordinator copy of remote responses (OC-162) and multi-replica effects were not run; the
     draft claims only the single-node result.
  5. Component names (`Local/Other`? `Consistency/Coordination`? `Feature/Guardrails`?) are from memory of the CASSANDRA
     JIRA component list; the draft uses `Local/Other`; check in the create form.
- Attachments to prepare (private reports only): none (public JIRA; reproduction "on request": `harness/B16Load.java`,
  `load-data.sh`, `run-arm.sh` from the case folder, or the 3-b `logs/B16/harness/` copy with the auth setup).

---

**Project:** CASSANDRA
**Issue type:** Bug
**Component(s):** Local/Other
**Affects Version/s:** 5.0.9
**Suggested Priority:** Normal

**Summary:** Range-tombstone marker bounds are counted by neither `tombstone_failure_threshold` nor the `local_read_size` tracker, so one read below the threshold can exhaust the replica heap

**Description**

`tombstone_failure_threshold` is documented as the guard against tombstones exhausting the heap, and
`local_read_size_fail_threshold` is documented to track "the size of the local read (as defined by heap size)", but the
clustering bounds of range-tombstone markers are counted by neither, so a client with `MODIFY` + `SELECT` on one table
can make a replica run out of heap with a single read that stays below the threshold.

*Environment.* Single node, Cassandra 5.0.9, 8-core Arm (aarch64) Linux, 63 GiB RAM, OpenJDK 11, G1. Every capacity
setting at its shipped default; heap 2 GiB, and the shipped auto heap (31,744 MiB).

*Reproduction.* A role with only `MODIFY` and `SELECT` on a `(pk int, ck text, v int)` table writes 49,999 range deletes
into one partition, each with 12,000-byte bounds (99,998 markers, below 100,000), then runs `SELECT * ... WHERE pk = 0`.
At 2 GiB the first read fails with `OutOfMemoryError: Java heap space` in 3/3 runs; the replica's response buffer grows
past 1 GiB (1,605.7 MiB capacity measured at 8 GiB). Control: the same 99,998 markers with 1,000-byte bounds, 0/3 over
636 reads (though 8 concurrent such reads also exhausted 2 GiB once). With `read_thresholds_enabled: true` and
`local_read_size_fail_threshold: 64MiB`, the tracker charged that read 4.87 MB and the node still died, 3/3. At the
31,744 MiB default heap, 6 clients re-sending after each read timeout exhausted it, 3/3; the replica kept 32 ReadStage
scans active. The fatal read logs no tombstone warning. Authentication and authorization were on.

*Root cause.*
- The threshold counts markers, not bytes: [`ReadCommand.java#L582-L601`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/ReadCommand.java#L582-L601).
- The whole partition is serialized into one heap buffer: [`ReadResponse.java#L197-L201`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/ReadResponse.java#L197-L201).
- The size tracker adds `marker.unsharedHeapSize()` ([`ReadCommand.java#L699-L702`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/ReadCommand.java#L699-L702)), which omits the bound ([`RangeTombstoneBoundMarker.java#L164-L167`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/rows/RangeTombstoneBoundMarker.java#L164-L167); same in `RangeTombstoneBoundaryMarker`), whereas a row counts its clustering ([`BTreeRow.java#L532-L541`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/rows/BTreeRow.java#L532-L541)).
- `QueryCancellationChecker` checks only per partition and per row, not per marker ([`ReadCommand.java#L743-L795`](https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/db/ReadCommand.java#L743-L795)), which likely explains the scans outliving the read timeout.

*Suggested fix.* Add `bound.dataSize()` to both markers' `unsharedHeapSize()`. With that patch and the tracker at
64 MiB, every such read was aborted at 5,570 markers and the node survived, 0/3 OOM. Consider also a byte limit on by
default, and a marker-level cancellation check.

*Related.* CASSANDRA-6117 (threshold introduced as a count; nothing on bytes); CASSANDRA-16850/16896 (added the tracker;
marker bounds not discussed); CASSANDRA-12707 (2.x tombstone OOM, different holder); CASSANDRA-9205 (replicas scanning
after timeout, older read path).

*Reproduction program* (Python, DataStax `cassandra-driver`; run as the `MODIFY` + `SELECT` role against a node with
`MAX_HEAP_SIZE=2G`; the keyspace `ks` and table `t (pk int, ck text, v int, PRIMARY KEY (pk, ck))` created beforehand):

```python
import sys
from cassandra.auth import PlainTextAuthProvider
from cassandra.cluster import Cluster
from cassandra.query import BatchStatement, BatchType

host, user, password = sys.argv[1:4]
session = Cluster([host], auth_provider=PlainTextAuthProvider(user, password)).connect("ks")

def bound(i, c, size=12000):            # 12,000-byte clustering bound, ranges do not overlap
    head = "%06d%s" % (i, c)
    return head + "x" * (size - len(head))

delete = session.prepare("DELETE FROM t WHERE pk = 0 AND ck >= ? AND ck <= ?")
ranges = 49999                           # 99,998 markers, below tombstone_failure_threshold (100,000)
for start in range(0, ranges, 20):       # unlogged single-partition batches of 20 (~480 KB, below batch_size_fail_threshold)
    batch = BatchStatement(batch_type=BatchType.UNLOGGED)
    for i in range(start, min(ranges, start + 20)):
        batch.add(delete, (bound(i, "a"), bound(i, "b")))
    session.execute(batch)

session.execute("SELECT * FROM t WHERE pk = 0")   # the replica builds a > 1 GiB response -> OOM at 2 GiB
```

Control: `size=1000` (no OOM for a single read). The Java load program we used is available on request.
