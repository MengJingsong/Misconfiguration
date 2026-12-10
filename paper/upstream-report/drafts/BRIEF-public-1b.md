# Brief for the public-JIRA replacement candidates (TODO A3/O2, 2026-12-09)

Context: the owner and the advisor decided to report the results as **OOM issues, not security vulnerabilities**. The
upstream reports now serve to get **developer confirmation that each case is a real, new bug worth fixing** (review
point W3), so the public-JIRA part of the first wave is being re-chosen for cases that are `new`, triggerable alone with
an ordinary login / any user name, and where **a documented setting or limit claims to bound the memory but does not**.
You vet ONE candidate against those criteria and, if it passes, draft a **one-page** public JIRA issue.

Everything in [`BRIEF.md`](BRIEF.md) holds (read it first: files to read, rules for the text, anonymity, public-JIRA rules,
no sending, write only your own file), with these changes:

- HBase: case files under `experiments/OOM-exp/hbase/`, source `systems/hbase/source` (HBase 2.6.7, permalinks
  `https://github.com/apache/hbase/blob/rel/2.6.7/<path>#L<n>`).
- Channel is always **public JIRA**. If the case holds with the project's security settings on **and** needs no
  credentials at all, stop and say so (it would belong to security@ instead); do not draft.

## Step 1 — vetting (goes into "Notes for the owner")

Answer each with evidence (file + section, or a permalink):

| Criterion | What to check |
|---|---|
| V. Verdict | final verdict true positive (after any owner ruling); V1–V7 met; run counts |
| N. Novelty | stage 3-a label `new`; re-read the related issues it lists: is any of them really the same defect? |
| P. Privilege | lowest privilege from stage 3-b; run (confirmed) or by code only |
| D. Documented bound | the setting / limit a user would think bounds this memory: quote its documentation (yaml/xml comment, `*-default.xml` description, reference guide, javadoc of the setting) at the pinned version. Strong = the docs say it limits memory/size/count of exactly this; weak = only implied; none = no documented bound |
| F. Fix | the V4 intervention and its result (n/n), or the argued infeasibility |
| H. Heap | does it OOM at the shipped default heap, or only at a smaller budget (which)? |
| B. By-design risk | your estimate (low / medium / high) that developers answer "works as designed / configure X", and why |

Then a verdict line: **RECOMMEND** (send in the first public wave), **SECOND WAVE**, or **DROP**, with one sentence why.

## Step 2 — the draft (only for RECOMMEND or SECOND WAVE)

One page: **at most ~450 words** in the report body. Layout:

1. Fields: Project, Issue type `Bug`, Component(s), Affects Version/s, suggested Priority.
2. Summary (one line, names the component and the unbounded thing).
3. Description:
   - First sentence states the mismatch: "`<setting>` is documented to limit … , but … is not bounded by it (or by any
     other limit), so a client with <privilege> can make the <process> run out of heap."
   - Environment (generic machine; every capacity setting at its shipped default; heap used).
   - Reproduction at a high level (what the client does, how much, how long), result n/n and the matched control n/n.
   - Root cause: 2–4 permalinks.
   - Suggested fix: the tested intervention and its result.
   - Related issues by key, one line each on why this one differs.
   - "A reproduction program is available on request."

Output: `paper/upstream-report/drafts/<system>-<ID>.md` with the layout of `BRIEF.md` ("Notes for the owner" with the
vetting table and verdict, then `---`, then the report text). If the verdict is DROP, write only the notes.

Reply with: output path, the verdict line, the vetting table (one line per criterion), and open questions.
