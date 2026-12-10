# cassandra B12 — Paxos state cache weigher omits the partition key  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- Channel and address / JIRA project: **public JIRA**, project CASSANDRA (issues.apache.org/jira/projects/CASSANDRA).
  Not a security@ case: with `PasswordAuthenticator` + `CassandraAuthorizer` on, a client that does not log in is refused
  (`QUERY` before login → `0x000a`), so it needs a login (3-b CHECK-1, `stage3b-client-trigger/B12.md`).
- Built from: `paper/upstream-report/drafts/BRIEF.md`, `BRIEF-public-1b.md`, `paper/upstream-report/README.md`,
  `security-policies.md`; `experiments/OOM-exp/cassandra/cases/_INDEX.md` row (B12, OC-14);
  `cases/paxos_cache_size--weigher-omits-partition-key/paxos_cache_size--weigher-omits-partition-key.md` (§1–§4);
  `stage3-jira-check/B12.md`; `stage3b-client-trigger/B12.md` (incl. "3-b confirm (ms0604, 2026-11-24)");
  `paper/TODO-ATC27-log.md` (A17 entries) and `paper/a11-columns/default-heap-draft.md` row B12; source
  `systems/cassandra/source` (5.0.9): `PaxosState.java:72-76, 131-140, 371-382, 514-528, 720`, `DatabaseDescriptor.java:849-852`,
  `Config.java:485, 1051`, `SelectStatement.java:732`, `StorageProxy.java:1906`, `ClientState.java:72-93`,
  `conf/cassandra-env.sh:51-56`, `conf/cassandra.yaml` (no `paxos_cache_size`).

### Step 1 — vetting

| Criterion | Finding | Evidence |
|---|---|---|
| V. Verdict | **true positive**, `verified-OOM · deployment` (bypass, accounting omission); V1–V7 all "yes". Test T: heap OOM **3/3** at 2 GiB (26,360–26,597 keys issued); B4: **3/3** at 4 GiB (≈ 47,400); D16 (16 KiB keys, 2 GiB) 1/1; matched control C (CL `ONE`, same keys) alive **3/3**, live heap ≤ 58 MB; dumps put 68–76 % of the heap in `byte[K]` keys under `PaxosState$Key.partitionKey ← Caffeine PSMW.key`. 3-b confirm under auth: 1/1 (SELECT-only role) + 1/1 (no-grant role). | case file §3.4, §3.5, §4 table; `stage3b-client-trigger/B12.md` "Runs" |
| N. Novelty | **new**. Re-read: CASSANDRA-4315 is the same defect *class* (weigher ignoring key bytes) but for the key cache, fixed in 1.2.0; the Paxos cache came with CEP-14 (CASSANDRA-17164, 4.1) with a value-only weigher, and 17164 says nothing about it. 9754 / 14096 / 19617 / 21893 / 12126 are different holders or correctness issues. Not the same defect. The weigher is unchanged on `cassandra-5.0` head and trunk (3-a). | `stage3-jira-check/B12.md` table and "Reason" |
| P. Privilege | **login role, no grants**, **run (confirmed 1/1)**: SERIAL reads of absent 60 KiB keys in `system.local` (readable by every logged-in role, `ClientState.java:72-93`) killed the node; a SELECT-only role on an ordinary `blob`-key table also 1/1. Single node; multi-replica blast radius by code only. | `stage3b-client-trigger/B12.md` "Label after the confirm", CHECK-1 |
| D. Documented bound | **none (at most weak).** `paxos_cache_size` is **not in the shipped `cassandra.yaml`**, nor in `doc/`, `NEWS.txt`, `CHANGES.txt` (3-a "Documented: no"; re-grepped: no hit). The only text is a code comment, `DatabaseDescriptor.java:849`: "size of the cache should be "min(1% of Heap (in MB), 50MB)"", and the setting is typed in MiB (`Config.java:485`). The bound is implied by the name/unit and the comment, not documented to users. No guardrail limits partition-key size either (keys ≤ 65,535 B legal). | `stage3-jira-check/B12.md` "Documented"; `DatabaseDescriptor.java:849-852` |
| F. Fix | V4 intervention: the weigher also charges `k.partitionKey.getKey().remaining()` (one line, `PaxosState.java:74`): alive **3/3** at 50,000 reads, cache plateau exactly 340 entries (= ⌊20 MiB / 61,568 B⌋), same `system.paxos` write load. The case calls it an attribution patch (does not charge the ≈ 600 B of shells), not a final fix. | case file §2.8, §3.4 "I", §4 "Limits" |
| H. Heap | **OOM shown only below the shipped default heap: at 2 GiB and 4 GiB** (3/3 each), plus 16 KiB keys at 2 GiB (1/1); 3-b at 2 GiB. **Not run at the shipped default**, which on the 62 GiB test node is **31,744 MiB** under G1 (TODO A17; `cassandra-env.sh:51-56`; the case file's "15,872 MiB" auto heap is the CMS value and is wrong). At ≥ 5 GiB the cap is a fixed 50 MiB = 409,600 entries of 128 B; with the maximum 65,535-B key that is ≈ 409,600 × 66.2 KB ≈ 27 GB ≈ 80 % of a 31,744 MiB heap, before memtables: borderline by arithmetic (the case's "K ≳ H × 2.1 KiB" gives ≈ 65 KiB, at the key-length limit). `default-heap-draft.md` row B12: "not run at default". | case file §2.3, §4 "Limits"; A17 log 2026-12-09 |
| B. By-design risk | **medium.** For: CASSANDRA-4315 precedent (the project already fixed exactly this for the key cache "to avoid OOMs for long row keys"); the weight is off by ≈ 490× and the cache gives no warning. Against: needs unusually large keys (≥ ≈ 16 KiB at 2 GiB, ≈ 64 KiB at the shipped heap); the setting is undocumented; developers may answer "use the v2 Paxos / add a key-size guardrail / large keys are an anti-pattern", or that the 16-B-key overshoot (5.3×, ≈ 111 MB) is harmless. | case file §3.4 "M", §4 |

**Verdict: SECOND WAVE** — a clean, new, login-only, fix-tested bug, but it fails the first-wave criterion that a
*documented* setting claims to bound the memory (`paxos_cache_size` is undocumented), and the OOM is shown only at 2 and
4 GiB heaps, not at the shipped 31,744 MiB default. (Consistent with README §2, which already lists B12 for the second wave.)

- Claims to double-check before sending:
  - "every capacity setting at its shipped default" and the read-back values: case file §3.0 "Settings read-back".
  - Run counts and key counts: case file §3.3 table; control C ≤ 58 MB: §3.4 "C".
  - "login role with no grants, via `system.local`": `stage3b-client-trigger/B12.md` NG-AUTH-r1 (1/1 only; one node).
  - Intervention 3/3, plateau 340: case file §3.4 "I".
  - Permalinks: line numbers checked in `systems/cassandra/source` (5.0.9); the source dir is not a git checkout of its own,
    so the tag was not re-checked by `git describe` (case file §3.0 did, on the node build).
- Open questions for the owner:
  1. **Heap (A17):** the report says the OOM was shown at a 2 GiB and a 4 GiB heap, not at the shipped default
     (31,744 MiB on a node of this size). Re-run at the shipped heap with 65,535-B keys before sending? By arithmetic it is
     borderline; if it does not OOM there, the report should say so and argue from the overshoot (≈ 27 GB held under a
     50 MiB cap). A smaller-RAM node (e.g. 16 GiB RAM → 8 GiB default heap, ≈ 17 KiB keys suffice by the case's
     arithmetic) would give a "shipped default on that machine" reading.
  2. **Documented bound:** the first sentence cannot say "documented"; the draft says the setting "sizes the cache in MiB
     (auto: min(1 % of heap, 50 MiB))". Accept that wording, or keep B12 out of the public waves?
  3. The no-grant `system.local` path (SERIAL reads on a local system table) is arguably a second small bug (SERIAL on
     `LocalStrategy` tables). The draft mentions it in one line; drop it if you want the report to stay on the weigher.
  4. Platform: all runs were aarch64 (Arm 8-core node); no x86 run. The draft says so.
  5. The case file's §2.3 "15,872 MiB" auto-heap figure is stale (A17); not used in the report.
  6. Component names ("Feature/Lightweight Transactions", "Local/Caching") are from memory of the CASSANDRA JIRA component list; check them in the create form.
- Attachments to prepare (private reports only): none (public JIRA; reproduction "on request": `harness/client.py`,
  `run.sh` from the case folder and the 3-b `b12auth.py` if asked).

---

**Project:** CASSANDRA
**Issue type:** Bug
**Component(s):** Feature/Lightweight Transactions, Local/Caching
**Affects Version/s:** 5.0.9 (weigher unchanged on `cassandra-5.0` and trunk)
**Suggested Priority:** Normal

**Summary:** Paxos state cache (`PaxosState.RECENT`) weigher ignores the partition key, so `paxos_cache_size` does not bound its heap

**Description**

`paxos_cache_size` sizes the Paxos state cache in MiB (auto: min(1 % of heap, 50 MiB)), but the cache's weigher charges
only the stored updates and never the partition key each entry holds, so a client with a login and no grants can make a
node run out of heap with `SERIAL` reads of large, absent partition keys.

*Environment.* Single node, Cassandra 5.0.9, 8-core Arm (aarch64) Linux node with 62 GiB RAM, OpenJDK 11, G1. Every
capacity setting at its shipped default (`paxos_cache_size` unset → 20 MiB at a 2 GiB heap, `paxos_variant: v1`, memtable
and native-transport limits default). Heap set to 2 GiB (also 4 GiB); not yet run at the shipped auto heap.

*Reproduction.* 32 connections send `SELECT ... WHERE k = ?` at consistency `SERIAL`, each with a distinct 60 KiB key
(below the 65,535-byte limit) of an empty `blob`-key table. Each read leaves one `RECENT` entry weighed at 128 bytes but
holding the whole key. At 2 GiB the node hit `OutOfMemoryError: Java heap space` after ≈ 26,400 reads (≈ 2 min) in 3/3
runs; at 4 GiB after ≈ 47,400 reads (3/3); 16 KiB keys at 2 GiB after ≈ 93,500 reads (1/1). Control: the same keys at
`ONE` stayed below 60 MB live heap (3/3). Heap dumps attribute 68–76 % of the heap to key arrays reached through
`PaxosState$Key.partitionKey` from the cache. With authentication on, a role with only SELECT on such a table, and a
role with no grants reading absent keys of `system.local`, each caused the same OOM (1/1 each). 4 KiB keys plateau at
the cap's 163,840 entries holding ≈ 777 MB (37× the cap).

*Root cause.*
- Weigher ignores `k`: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/service/paxos/PaxosState.java#L72-L76
- Entry key keeps the cloned `DecoratedKey`: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/service/paxos/PaxosState.java#L131-L140 and https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/cql3/statements/SelectStatement.java#L732
- Stashed on close, removed only by weight eviction or reuse: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/service/paxos/PaxosState.java#L514-L528
- Auto size: https://github.com/apache/cassandra/blob/cassandra-5.0.9/src/java/org/apache/cassandra/config/DatabaseDescriptor.java#L849-L852

*Suggested fix.* Charge the key in the weigher (e.g. add `k.partitionKey.getKey().remaining()`, ideally plus the entry
overhead). With that one-line change the cache held 340 entries and the node survived 50,000 such reads in 3/3 runs
under the same load.

*Related.*
- CASSANDRA-4315: the same omission in the key cache, fixed in 1.2 by weighing key + value; the Paxos cache (added later)
  repeats it.
- CASSANDRA-17164: introduced `RECENT` and `paxos_cache_size`; nothing on key size.
- CASSANDRA-9754: heap from large partitions in the row index; different holder.

A reproduction program is available on request.
