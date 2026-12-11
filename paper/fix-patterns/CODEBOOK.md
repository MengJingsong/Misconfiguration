# A18 fix-pattern codebook (frozen before labelling)

*Drafted 2026-12-10 by the A18 session (TODO A18 step 1); owner answers of 2026-12-11 folded in (P7, two coverage
counts, rule B7, the sample); frozen 2026-12-11 by the sha256 line before "Revisions", before any labelling. Changes
after the freeze go to "Revisions", dated and with the reason; labels made before a revision are re-checked against it.*

## 1. Unit and inputs

- **Unit = one root-cause group** of `paper/upstream-report/candidates.py` (`ROOT`; a true positive outside `ROOT` is
  its own group). Groups and their raw material come from `paper/fix-patterns/extract.py` (`raw.jsonl`; one evidence
  bundle per group). The bundle is a pointer list. The labeller reads the cited case files, `amendments.md`, the
  `harness/` diffs, the stage 3-a file and the draft, and cites **file:line** for every claim.
- A group with several cases gets one label set. If its cases need different patterns, the labeller labels each case
  and notes it (rule B6).

## 2. What is labelled (per group)

| Field | Values | Meaning |
|---|---|---|
| `fix_sources` | list of {source, ref, tier} | Every concrete fix the repository records for the group. **source** ∈ `case-patch` (a code change built and run in a V4 or diagnostic arm), `upstream` (the fix the stage 3-a file names for a `known-fixed*` label), `draft` (the "Suggested fix" of an upstream-report draft), `case-text` (a fix proposed in the case file but not built). **tier**: `T` tested and the run record shows the OOM endpoint gone with the workload otherwise unchanged; `T-` tested but the endpoint was not removed, or the arm refused the attack's useful work; `U` shipped upstream (not run by us); `S` suggested only. |
| `pattern` per fix source | P1–P7 (§3) | The pattern of **that** fix, judged from what the change does, not from the case's mechanism class. |
| `primary` | P1–P7, or `none` | The pattern of the group's strongest fix: highest tier first (T > U > S > T-), and within a tier `case-patch` > `upstream` > `draft` > `case-text`. `none` = the repository records no fix: only configuration interventions, or nothing. |
| `config_only` | yes / no | yes = every V4 arm of the group changes only configuration (a limit, a thread count, a flag) and no code fix is recorded. These arms show causality, **not a fix**, and are never labelled P1–P7. |
| `ledger` | yes / partial / no / unclear, plus a reason | Analytic judgment, separate from the evidence: would **one node-wide ledger that charges memory where and as it is actually held** (the principle, §4) have stopped this group's OOM without refusing the workload's useful requests? Reason in one or two sentences, with file:line for the holder. |
| `notes` | text | Anything a reader needs, e.g. why the primary differs from the mechanism class. |

## 3. Patterns

**P1 — charge the actually held amount (fixes a bypass: charged quantity ≠ held quantity).**
The change makes an existing accounting point charge the bytes that are really held: a weigher that adds an omitted
field, a reserve charged at the decoded instead of the compressed size, a cache charge that counts the real entry.
*Examples:* Cassandra B7 `b7-weigher-overhead.diff` (the weigher adds what it omitted); HBase B3
`intervention-B3.diff` (charge the decompressed cell block, not its wire size); HBase S8 `S8-I2-charge-chunk.diff`
(charge the MSLAB chunk a lightly written store pins).
*Decision rule:* an accounting or limit check already exists on this path, and the fix changes **what quantity** it
charges, so that it equals the held footprint.

**P2 — allocate as data arrives, not by the declared size.**
The change stops one allocation sized by an untrusted or declared length and grows the buffer with the bytes that
actually arrive (or streams them).
*Example:* Hadoop C5 I3 `packetreceiver-i3.diff` (`PacketReceiver.doRead` allocates `min(needed, 64 KiB)` and grows).
*Decision rule:* the held memory before the fix was set by a **declared** length or count; after it, by bytes
actually received. If the change instead rejects large declared lengths, it is P6.

**P3 — sum independent limits into one budget (fixes convergence).**
The change makes several allocations, each within its own limit, draw on one shared budget (per node, per process or
per pool), so their sum is bounded.
*Examples:* a node-wide byte budget for all IPC reader frames (Hadoop C1: `ipc.maximum.data.length` is per frame,
never summed); a shared budget for concurrent large-row responses (HBase C7: the row-size limit is per call).
*Decision rule:* before the fix each holder was bounded but the **number** of holders times the bound exceeds the
heap; after it, the **bytes** across holders are bounded together. If the change bounds the **number** of holders
instead, it is P5.

**P4 — bound an unbounded accumulation, or charge it to a global budget.**
The change adds a byte limit (or a charge to an existing global budget) to a structure that had none: a queue, a map,
a retained builder, a per-connection backlog.
*Examples:* a byte bound on a connection's `responseQueue` (the holder of Hadoop U6; illustrative, not a recorded
fix); Hadoop U2's draft fix (drop or trim the per-handler audit `StringBuilder` when it is large).
*Decision rule:* before the fix no limit of any kind applied to the growing structure. A **count** limit on its
entries is P5 unless entry size is itself bounded and small (then P4; say so in notes).

**P5 — limit a count only (concurrency, connections, entries, threads).** *Not counted as covered by the principle
(owner, 2026-12-10).*
The change (or arm) caps how many requests, connections, threads or entries may exist, without regard to their
bytes. It stops the OOM by refusing work that would also be refused when it is small and legitimate.
*Example:* Hadoop C5 I1 (`dfs.datanode.max.transfer.threads` = N_A; the case file states it protects "by refusing
useful work") — but as a configuration-only arm it is `config_only`, not a fix; P5 applies when a **code** change or
an upstream fix limits a count (e.g. HBase's `HBASE-3813` count limit named in the B4 case file).

**P6 — other local fix.** *Not counted as covered by the principle (owner, 2026-12-10).*
A change specific to one code path that removes the trigger without accounting: validate a declared length or count
against a fixed cap, reject a malformed input earlier, drop a redundant copy, keep one error message instead of one
per bad character.
*Examples:* Hadoop U3 `token-cap.diff` (cap the claimed token length); Cassandra `u5-pre-allocation-check.patch`;
Cassandra `ErrorCollector` keep-first-message patches.
*Decision rule:* the fix does not change what is charged (P1), how allocation follows arrival (P2), whether holders
share a budget (P3) or whether a growing structure has a byte bound (P4), does not limit a count (P5) and does not
release memory whose owner has finished (P7).

**P7 — release retained memory when its owner's life ends.** *Reported as its own row: neither covered by the
principle (P1–P4) nor a count limit or local fix (P5, P6) (owner, 2026-12-11).*
The change frees, clears or drops a reference to memory that stays reachable after the object, request, application or
connection it belongs to is finished: a launch context kept per completed application, an updater still pinning a
discarded memtable, a handler never removed for a gone peer.
*Examples:* Hadoop U12/B33 `release-on-finish.diff` (drop the AM launch context when the application finishes);
Cassandra `updater-reset.diff` (the stale BTree updater no longer pins discarded memtables).
*Decision rule:* before the fix the held memory was no longer needed by the system's own logic (its owner had
finished); after it, it is released at that point. If the change instead bounds how much may be retained while the
owner is alive, or trims a buffer a live owner reuses (e.g. a thread-local builder), it is P4.

## 4. The principle (for the `ledger` field)

"Charge memory where and as it is actually held, against one node-wide budget." A group is `ledger: yes` if such a
ledger, admitting work only while the charged total stays under the budget, would have stopped the OOM **and** the
workload's legitimate requests of normal size would still be admitted. `partial`: it stops the OOM but only by
refusing the attacker's requests at a point where a legitimate large request would be refused too, or only for some of
the group's cases. `no`: the held memory cannot be charged at a point the ledger controls (e.g. one allocation larger
than the heap that happens before any charge point, a JVM-internal holder), or charging it does not help. `unclear`:
the files do not let the labeller decide; say what is missing.

## 5. Boundary rules

- **B1 Fix, not mechanism.** Label what the fix does. A bypass case can have a P6 fix; a convergence case can have a
  P5 one. The mechanism class is reported next to the label; it is not an input to it.
- **B2 Diagnostic builds.** A code patch built only to attribute the holder (e.g. one that removes a copy to show it
  was the holder) is a fix source only if the case file or the draft presents it as a fix; otherwise list it in notes
  and do not label it.
- **B3 Configuration arms.** A V4 arm that only changes configuration (yaml, `-site.xml`, env, a JVM flag) is never a
  fix source. A configuration value that the draft or the case proposes as a **new shipped default** is a
  `case-text`/`draft` source of pattern P5 (a count) or P4/P3 (a byte budget), tier S.
- **B4 Tested.** Tier T needs the run record (§3/§4 of the case file or `amendments.md`) to show the arm's runs without
  the OOM endpoint under the frozen workload; cite the rows. If the arm stops the OOM but fails every request (the case
  file says the protection works by refusing the workload), the tier is T-.
- **B5 Two patterns in one change.** Give the pattern of the part that stops the OOM in the run; name the other in
  notes.
- **B6 Groups with several cases.** If the cases' fixes differ, set `primary` from the case named first in `ROOT`'s
  group and list the others' patterns in notes.
- **B7 Upstream fixes.** For `known-fixed (incomplete)` the upstream fix did **not** stop our case; label its pattern
  but give it tier T- (it is evidence of how upstream tried to fix it, not a working fix).
- **B8 No invention.** The labeller does not design fixes. If no source in the repository records one, `primary` is
  `none`; the `ledger` field still gets a judgment.

## 6. Output format (one JSON object per group, written outside the repository)

```json
{"group": "H-C5", "labeller": "<agent run id>", "config_only": "no",
 "fix_sources": [{"source": "case-patch", "ref": "experiments/...:LINE", "tier": "T", "pattern": "P2",
                  "evidence": "file:line of the runs without the endpoint"}],
 "primary": "P2", "ledger": "yes", "ledger_reason": "...", "notes": "..."}
```

## 7. Coverage counts (owner, 2026-12-11: both are reported)

- **Tested count:** a group is covered by the principle if it has a fix source of tier **T** whose pattern is P1–P4.
- **Any-evidence count:** a group is covered if its `primary` is P1–P4 at any tier (T, U, S; T- does not count).
- Both counts are reported per system and per mechanism class, next to the rows P5, P6, P7, `none` and the `ledger`
  judgment. Groups the principle does not cover are listed with their reason (`ledger_reason`).
- **Rule B7** (owner, 2026-12-11): a `known-fixed (incomplete)` upstream fix is labelled with its pattern at tier T-.

## 8. Agreement check

A second, independent labeller (a fresh agent that does not see the first labels) relabels a random sample of groups,
seeded and stratified by system. Sample (owner, 2026-12-11): 24 of the 79 groups, Cassandra 14, Hadoop 6, HBase 4, drawn
by `paper/fix-patterns/sample.py` (seed 20261211): C-B20, C-B23, C-B25, C-B29, C-C10, C-C9, C-R1-V, C-R12, C-R18,
C-S2, C-U13, C-U14, C-U2, C-U8, H-C5, H-C7, H-U31, H-U4, H-U6, H-batched-listing, HB-B2, HB-B6, HB-C7, HB-U5 (H-C5 and
HB-C7 are also examples in §3; kept, since the draw is seeded and was not adjusted). Agreement on `primary` (P1–P7 / none) and on `ledger` is
reported as raw agreement and Cohen's κ; every disagreement is listed for the owner. Disagreements are not resolved by
the session; the owner rules.

`sha256 of the codebook at freeze: 433244d592d1440cb1c291c218a56615e1992a988eefac71b4e6f5d7977943d6` · computed over the lines from the first line through the line before this one
(`awk '/^.sha256 of the codebook at freeze/{exit} {print}' CODEBOOK.md | sha256sum`), frozen 2026-12-11.

## Revisions

- **R1, 2026-12-11 (after labelling; no label changes).** §3 P4 calls a byte bound on Hadoop U6's `responseQueue`
  "illustrative, not a recorded fix". That is wrong: U6's arm I1 (`harness/i1/i1-Server.java.diff`) was built and run and
  removed the endpoint; both labellers of H-U6 noticed it and labelled it from the case file, not from the example. Read
  the example as "Hadoop U6's I1 (a per-connection byte bound on `responseQueue`, tested)". Labels are not affected
  (rule: an example is not an input to a label). The frozen text above is kept as frozen.
- **Owner rulings, 2026-12-11:** the seven disagreements of the agreement sample are ruled in `rulings.md`; final labels
  = `labels.jsonl` with those rulings applied by `score.py`.
