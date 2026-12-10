# Upstream reports (W3 of the 2026-12-08 pipeline review) — preparation

**Status (2026-12-10):** decided with the advisor (TODO O1; PAPER-PLAN §5): report as **OOM issues on public JIRA** from
an account without the real name, no embargo. **Exception (owner, 2026-12-10):** the five cases that hold with the
project's own security settings on and no credentials — Cassandra B9, B13, B19 and Hadoop C1, B32 — go **privately to
`security@`** under the ASF process ([`security-policies.md`](security-policies.md) §2), reproductions private until a fix
release. **Nothing has been sent upstream yet**; the 8 first-wave drafts are in [`drafts/`](drafts/README.md) (TODO A3, 2026-12-09), for the owner's review (O2). (Until 2026-12-10: preparation only, decision
pending.)

Why: the simulated ATC review ([`../pipeline-review-2026-12-08/README.en.md`](../pipeline-review-2026-12-08/README.en.md) §7)
rates "no developer confirmation of the *new* cases" (W3) as the review point most likely to cause a reject, and
confirmation takes the longest of all remediation items. Sending early is the only way to have any answer before
2027-01-19.

## 0. Reporting standard (owner, 2026-12-10)

A case is reported only if it **reproduces with the shipped defaults on a machine of realistic size** (the shipped heap
is RAM-dependent: Cassandra min(½ RAM, 31,744 MiB), Hadoop and HBase the JVM default ¼ RAM). A case shown only at a
hand-set small heap is not sent on its own: a "not realistic" answer counts against the confirmation rate. It may ride
along in a report whose main case meets the standard, with the heap it was shown at stated plainly. Consequences:
**Cassandra B19 leaves the first wave** (no OOM at the shipped 31,744 MiB, A17; already public as CASSANDRA-14997);
Cassandra B9 is proposed only inside the U2 security@ thread (`drafts/cassandra-U2.md`). An "Requested array size
exceeds VM limit" error is not counted as a heap OOM (owner, 2026-12-10); such cases keep their results, annotated with
how the shipped deployment responds (`paper/a11-columns/vm-limit-cases.md`).

## 1. The candidate list

[`candidates.py`](candidates.py) ranks every phase-2 true positive from the three `_INDEX.md` files (Cassandra, Hadoop, HBase since 2026-12-09) (through
`paper/results.py`, so labels and counts are never typed by hand) and prints the proposed action per case:

```
python3 paper/upstream-report/candidates.py          # rows with a report action
python3 paper/upstream-report/candidates.py --all    # every true positive
```

Counts: run the script (its summary line prints them; HBase added 2026-12-09 with no merged variants). Variants of one defect merged into one report (W4): the Cassandra forged internode peer U18 / B30 / B31; the
unpaged-read holder U4 / U10 / B17; the Hadoop RM launch context U12 / B33; batched listing S1 / B30.

Ranking key: trigger condition (alone first), then the lowest privilege that triggers it (no credentials first), then the
JIRA state (`new` first). The action follows from the stage 3-a label (rules at the top of the script).

## 2. Proposed first wave (needs the owner's and advisor's go)

Report the defects anyone can trigger without credentials first: they are the most severe, they are the ones a reviewer
will ask about, and a project's security team is most likely to answer them quickly.

| # | Report | Cases | System | Who can trigger it | 3-a | Proposed action |
|---|---|---|---|---|---|---|
| 1 | Forged internode peer exhausts the heap (one report, three paths) | B31, B30, U18 | Cassandra | network peer, no credentials (`AllowAll` internode auth is the default) | new / known-fixed (incomplete) / known-open (partial) | new report |
| 2 | B9 — v4 request frames held in Netty direct memory before the in-flight check | B9 | Cassandra | pre-auth | new | new report |
| 3 | B13 — protocol v5 stalled client: response frames overflow the networking pool | B13 | Cassandra | pre-auth | known-open (exact) | reproduction added to the existing issue |
| 4 | B19 — v3/v4 LZ4 body: declared length allocated before any check (form T2) | B19 | Cassandra | pre-auth | known-open (exact) | reproduction added to the existing issue |
| 5 | C5 — DataNode `PacketReceiver` buffer per trickling write | C5 | Hadoop | unauthenticated client (no block token) | new | new report |
| 6 | B32 — DataNode keeps never-finished op headers whole | B32 | Hadoop | unauthenticated client | known-fixed (incomplete) | new report (HDFS-10312 incomplete) |
| 7 | C1 — NameNode IPC reader buffers × stalled connections | C1 | Hadoop | unauthenticated client | known-fixed (incomplete) | new report (HADOOP-9441 is still open; the shipped per-frame cap HADOOP-9676 does not bound the total — corrected 2026-12-09) |
| 8 | U11 — RM keeps kill diagnostics of any length | U11 | Hadoop | unauthenticated client (`dr.who` over REST) | known-open (partial) | new report, linked |

**Channel (2026-12-10):** rows 2, 3, 4, 6, 7 (B9, B13, B19, B32, C1) go privately to `security@`; rows 3 and 4 cite
their existing issues in the private report instead of adding a reproduction to the public issue. The other rows go to
public JIRA. A3 re-proposes the first wave on that basis.

Second wave (after the first wave is acknowledged, or together with it if the owner prefers): the remaining `new` cases
triggerable alone with a login and no grants (Cassandra B12, B28, R13, R20, U17) or any user name (Hadoop U2, U4), then
the `new` data-role / job-submitter cases (ranks 22–29 of the script), then the rest in script order.

**Hadoop caveat (W2):** all 19 Hadoop cases ran under `simple` authentication, which the Hadoop documentation says provides
no security. A Hadoop security team may answer "not a vulnerability under `simple`". The W2 Kerberos reruns (C1, C5, U11,
B32 first) settle which reports stand under Kerberos; send the Hadoop reports with that result, or mark them as
`simple`-only in the text.

## 3. What each report contains (the AI drafts, the owner sends)

One Markdown draft per report in `drafts/<system>-<case>.md` (written 2026-12-09, TODO A3; index and open questions in [`drafts/README.md`](drafts/README.md)), built from the phase-2
case file and the stage 3-a file only:

1. Title: component, what is unbounded, the effect (for example "DataNode: one per-connection packet buffer per
   trickling write, no limit, heap OOM").
2. Affected version (Cassandra 5.0.9 / Hadoop 3.4.2) and that every capacity setting is at its shipped default.
3. Minimal reproduction: the trigger, the privilege, the node and heap, the run counts (V1: n/n), the matched control.
4. Root cause with source lines at the pinned tag.
5. The fix the case's intervention arm tested (V4) and its result, offered as a suggestion.
6. Related issues from stage 3-a and why this one is different (for `known-fixed (incomplete)`, what the earlier fix
   misses).
7. No exploit code for the no-credential cases in a public report: the reproduction script goes only to a private
   security channel.

## 4. Channel and timing questions for Thursday (owner and advisor decide)

Each project's security policy, and what it means for the first wave: [`security-policies.md`](security-policies.md) (TODO A4, 2026-12-09).

- **Private or public.** The ASF asks for suspected vulnerabilities to be reported privately to the project's security team
  (or the ASF security team), not to public JIRA. Check each project's current security page for its address and for what
  it counts as a vulnerability (some projects do not count a denial of service by an authenticated user). Proposal:
  wave 1 (no credentials) through the private channel; data-role and job-submitter cases to public JIRA if the security
  team says they are not security issues.
- **Double-blind review.** Reports filed under the owner's name before 2027-01-19 can be linked to the paper. The paper
  should then say only "we reported N issues, M acknowledged" without issue keys until camera-ready.
- **Embargo.** Unfixed issues reported privately are normally kept confidential for a period (often around 90 days). The
  submitted paper is confidential to reviewers, but the camera-ready and the artifact must not publish a working
  exploit of an unfixed no-credential case: agree the dates with the security team.
- **Who sends.** Reports go out from the owner's own accounts. The AI writes drafts only and never posts, files or emails
  anything.

## 5. Paper section: Ethics and disclosure (skeleton)

To be filled after Thursday; numbers come from the tracking table below.

> **Ethics and disclosure.** All experiments ran on clusters we provisioned for this study (CloudLab nodes), with
> synthetic data and no third-party users or production systems. We reported the [N] defects that an unauthenticated or
> low-privilege client can trigger to the [Cassandra/Hadoop] security teams on [date], following the ASF's private
> disclosure process, and the remaining [M] new defects to the projects' public issue trackers. As of submission, [k]
> were acknowledged, [f] fixed, and [d] judged to be by design (§X discusses them). We withhold the reproduction scripts
> of unfixed defects from the artifact until [embargo end / fix release].

## 6. Tracking (filled once reports are sent)

| Report | Cases | Channel | Sent | Issue / thread | Response | Status |
|---|---|---|---|---|---|---|
| – | – | – | – | – | – | – |
