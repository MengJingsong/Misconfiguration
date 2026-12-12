# ATC '27 paper: the research-repository side (TODO O10)

**The paper's source is not here.** It lives in the private repository **`github.com/MengJingsong/atc27-paper`**,
which is synced with the Overleaf project; the authors write it in Overleaf. This folder holds what the paper takes from
the research data: the number macros, the generated table bodies, and the script that moves them across. Task status:
[`paper/TODO-ATC27.md`](../TODO-ATC27.md) O9, O10; framing: [`paper/PAPER-PLAN.md`](../PAPER-PLAN.md) §6.

## One home per file

| Files | Home | The other side |
|---|---|---|
| `main.tex`, `sections/`, `refs.bib` (prose) | atc27-paper (Overleaf) | Not kept here; snapshots at freeze points in `snapshots/<name>/` |
| `numbers.tex` | generated here by `gen-numbers.py` | Pushed to atc27-paper by `overleaf-sync.sh`; not kept here (regenerate any time) |
| `tables/<name>.tex` (table bodies, cells are macros) | here, `tables/` | Copied to atc27-paper `tables/` by `overleaf-sync.sh`. A table's environment, caption and label are prose, in the section file |
| `gen-numbers.py`, `overleaf-sync.sh`, this README | here | Not copied |
| `.github/workflows/build-pdf.yml` | atc27-paper | Builds the PDF on each push to its `main`; the PDF goes to its branch `pdf` (one force-pushed commit; `BUILD.txt` names the source commit and page count) and is kept 30 days as an Actions artifact |

Nothing is edited on both sides, so the two repositories never conflict. The only manual steps are Overleaf's two
buttons (GitHub menu): "Pull GitHub changes into Overleaf" after a sync, "Push Overleaf changes to GitHub" to publish
the prose (and rebuild the PDF).

## `overleaf-sync.sh`

```
paper/draft/overleaf-sync.sh                # regenerate numbers.tex, copy tables/, commit + push to atc27-paper
paper/draft/overleaf-sync.sh --check        # show what would change, push nothing
paper/draft/overleaf-sync.sh --snapshot frozen-0112   # copy atc27-paper's source + PDF into snapshots/frozen-0112/
```

- Uses a clone at `~/atc27-paper` (outside this repository; `$ATC27_PAPER_DIR` overrides), the node's GitHub SSH key,
  and a lock so two sessions never sync at once.
- **Push** refuses unless this checkout is on `main`, the inputs (OOM-exp `_INDEX.md` files, `results.py`,
  `gen-numbers.py`, `tables/`) are committed, and HEAD is already on `origin/main`, so the commit named in
  `numbers.tex` exists on GitHub. It commits only when a macro value or a table changed.
- **Guard:** `.generated.sha256` in atc27-paper records what the script last wrote. If `numbers.tex` or `tables/`
  there no longer match it (edited in Overleaf), the script stops; move the wanted change here and re-run with `--force`.
- **Snapshot** waits until the `pdf` branch holds the PDF of atc27-paper's current HEAD, then copies source, PDF,
  `BUILD.txt` and a `SNAPSHOT.txt` (both repositories' commits) and prints the `tools/git-sync.sh` line to commit it.
  Planned: `frozen-0112` (A14) and `submitted` (2027-01-19).

## When to sync

- After any commit that changes a phase-2 result number (the rule in `experiments/CLAUDE.md` "Paper result numbers
  come only from `paper/results.py`"), once that commit is pushed: run `overleaf-sync.sh`, then tell the owner to pull
  in Overleaf.
- Yang's results count only after `branch-yang` is merged into `main`.
- From the A14 freeze (2027-01-12) on, sync only when the owner decides.

## Rules for the paper text (also in atc27-paper's README)

- **No hand-typed counts.** Every count from the case indexes is a macro, `\<System><Field>`, System in `Cass`,
  `Hadoop`, `HBase`, `All`; fields and meanings are at the top of `gen-numbers.py` and as comments in `numbers.tex`
  (e.g. `\AllTP`, `\CassMechBypass`, `\HBaseJiraNew`, `\HadoopTrigAlone`). Numbers from the other scripts (stage-4
  coverage, default heap, strict vs. lenient, fix-pattern coverage, ablation, recall, cost) get macros in
  `gen-numbers.py` as those items settle; same rule.
- `\TODO{...}` prints in red; `\finaltrue` in `main.tex` makes any left-over `\TODO` stop the build.
- Review notes (owner, 2026-12-11): Overleaf comments never reach git, so notes the AI should act on are written
  `\jm{...}` in the text; the AI finds them with `grep -rn '\\jm{' ~/atc27-paper`, answers with `\ai{...}` beside each,
  and the author deletes the pair once settled (`\finaltrue` stops the build on any left).
- The bibliography lines in `main.tex` stay commented out until the first `\cite`.

## Format (ATC '27 CFP, https://atc.sigops.org/2027/call-for-papers/, read 2026-12-11)

- ACM `acmart`, `\documentclass[sigplan,10pt]{acmart}`, with the CFP's lines for no copyright block and numbered pages.
- Long paper: **at most 12 pages including appendices**; references are not counted. A short paper is 6 pages.
- Double-blind: the HotCRP paper ID replaces the author names; a system name the community already knows must be
  anonymized; cite our own past work in the third person.
- Round one of review is based on the **first two pages**.
- Deadline **2027-01-19 AoE, no extensions**; the abstract-registration date is not on the CFP page (check
  https://atc27.hotcrp.com/). At most 2 papers per author.
- **Generative AI:** "authors must not submit papers produced entirely or substantively by generative AI." The AI
  provides the skeleton, outlines, generated numbers and tables, and consistency checks (A14); **the authors write the
  prose.**

## Page budget (12 pages including figures, tables and appendices; 0.5 page kept free)

The current budget and the open structure decisions S1–S4 (TODO O14) are kept at the top of atc27-paper's
`main.tex`; this table is a copy as of 2026-12-11 (`ce05eac`).

| § | Section | Pages | Waits on |
|---|---|---|---|
| 1 | Introduction (RQs, positioning, headline item on page 1–2) | 1.5 | O10; S1, S3 |
| 2 | Background and motivation (the intro's example) | 0.75 | — |
| 3 | Study methodology (pipeline figure; §3.4 the only place for trust checks) | 2 | stage-4 coverage macro; A9, A10, O7 |
| 4 | Findings (mechanism figure, Table 1, findings boxes) | 3 | A11, O2, A20 (until 2027-01-05); S1, S2, S3; Cassandra half = O9, can start now |
| 5 | Fix patterns and prototype | 1.5 (or 0.5) | A18 step 2, decision point 2027-01-05; S4 |
| 6 | Evaluating the pipeline | 1 | A12, A13, O11, O13/O14 |
| 7 | Discussion | 0.5 | — |
| 8 | Related work (by family, per S1) | 1 | O8 |
| 9 | Conclusion | 0.25 | — |

## History

- 2026-12-11: skeleton set up here (`07864a21d`), then moved to atc27-paper (`92ef86c`) when the owner chose Overleaf;
  the prose copies were removed from this folder the same day so that each file has one home.
- 2026-12-11: outline revised in atc27-paper (`ce05eac`); structure decisions S1–S4 to the owner (O14).
