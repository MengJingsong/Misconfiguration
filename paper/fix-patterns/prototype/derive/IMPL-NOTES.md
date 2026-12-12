# A18 derivation tool: implementation notes (pre-F1, 2026-12-12)

Built against `paper/fix-patterns/prototype/DESIGN.md` v3. I checked the design hash first: `awk … | sha256sum` gave
`7b521eea…aedb7b`, which matches. Nothing in the repository was created or changed. No git commands were run, and
nothing ran on other nodes. Everything is under `/users/jason92/a18/prototype/derive/`.

## 1. What I read while building it (integrity disclosure, B2)

- **DESIGN.md:** §0, §1, §2.1 (the modes table), §3.1, the §7 table and grep hits for
  "derive|THROWER|completeness|precision" elsewhere.
  - That grep also showed the §5.2 H-B8 row, the §4.3 "D1 vs THROWER" row and Appendix lines.
  - For §3.2 I printed only the heading and the table header. The rows were masked.
  - My mask did not cover the "THROWER rows" bullet list right after the table, so I saw it. It names the thrower
    sites of the 7 cases, for example C-B19 `:184`, H-B13 `listStatus:809`, HB-B3 `ByteBufferOutputStream.allocate`
    and HB-S8 `OnheapChunk`/`ChunkCreator`.
  - I did not use that list to set any rule, weight or pattern. The THROWER logic (most-voted distance-0 application
    frame, nearest allocation in the same method) was written from §2.1/§3.1 alone.
  - To test the scorer's parser I printed only counts from the §3.2 table: 11 rows, tokens per row, one row with a bare
    `:line` token and release-token counts. I printed no content.
- **`raw.jsonl`:**
  - The key names, then group, system, case and case_file per group.
  - Once, the first 1,500 characters, which held the C-B10 entry's `design_rows`, including intervention text
    (I2 / `THROW_ON_OVERLOAD`). C-B10 is not a prototype case. The tool never opens `raw.jsonl`; it is on the forbidden
    list.
- **`~/a18/phase0/case-selection.md`:** only `grep -n ledger` and the §3 list, to find test groups that are ledger = yes
  and not among the 8.
  - The hits included label lines for prototype cases (for example "primary P1 (I1, tier T)") and the H3 row
    (`RawLocalFileSystem.listStatus:809`, "diagnostics length check … fails").
  - That is how I picked C-C10 and HB-B2 (§3: "ledger = yes: all 9 proposed cases and all 4 reserves"; both were
    dropped from the prototype).
- **CODEBOOK.md:** only `grep ledger`, to learn that `ledger` lives in `labels.jsonl`. That is why the tool takes the
  group list from the session instead of reading it.
- **Case files:** C-C10 and HB-B2 only. I saw their headings, the E7-filtered Summary and the allow-list's own output.
  I opened no amendments, harness, jira or logs, and no case file of the 8 cases.
- **Clue lists:** the header row and ID+Status columns of `phase1-oom-candidates.md` (Cassandra, Hadoop, HBase).
- **Source:** `DataOutputBuffer.expandToFit` and `MemoryBoundedLogMessageBuffer.add`, to fix allocation-regex bugs.
- **Never opened:** `labels.jsonl`, `relabels.jsonl`, `coverage.md`, `fix-arms/`, `harness/*.diff|*.patch`,
  `amendments.md`, upstream drafts, stage-3 files, and the H-C1 RM / HB-B3 HMaster evidence.

Every development change came from the C-C10 / HB-B2 outputs (parser bugs, noise). None came from reference rows.

## 2. Allow-list (`allowlist.py`)

**Path guard.** Every open goes through `InputGuard`, which works as follows:
- The positive list has three path classes: the case `.md` under `experiments/OOM-exp/<sys>/cases/`; the stage-5
  `phase1-oom-candidates.md`; and `systems/<sys>/source/**.java`.
- Anything else is refused, as is anything on the forbidden list.
- The forbidden list covers: `.diff`, `.patch`, `harness/`, `amendments.md`, `jira/`, `logs/`, `drafts/`, `fix-arms/`,
  `stage3*`, `labels.jsonl`, `relabels.jsonl`, `raw.jsonl`, `coverage.*`, `DESIGN*.md`, `case-selection.md`,
  anything under `paper/`, `PROGRESS.md` and `history.md`.
- Files are opened with mode `r` only.
- Case-file discovery reads line 1 of each candidate `.md`, and each such probe is logged.

**Case-file selection.** The file is split into units: heading, fence, table, bullet with its continuation lines, and
paragraph. A unit is kept if it is one of these:
- **rootcause:** the Summary bullet that starts `**Root cause`.
- **protmap:** a table in a "Protection map" section, or the first table after a line naming the protection map.
- **thrower:** a fence holding Java stack lines, or a unit that names OutOfMemoryError, thrower, first error or similar
  and also holds a code frame.
- **dump:** a unit that names dump, hprof, histogram, GC root, holder, retained or similar and also holds a code frame.
  A table whose header names a dump is kept whole. Other tables are scanned row by row.

Exclusions:
- JVM flags (`-XX:…`, `HeapDumpOnOutOfMemoryError`) are removed before the keyword test.
- Units under a heading that names intervention, fix, patch, JIRA, upstream, suggest, amend, control, prior art,
  history, instrument, node time, workload, environment, stopping, schedule, owner call or deviation are excluded.
- Units whose leading bold label names one of those, or harness, build, budget, setup or ring, are also excluded.

**E7.** A kept line is dropped and logged if it matches any of these: `\bI[0-9]+\b`, "interven", `\bV4\b`, diff,
`\bfix…` or `\bpatch…`.
- *Extension, not in the design's letter:* "amendment". Case lines that summarise the amendments file are dropped (B2
  spirit). Drop it if the owner wants E7 literal.

**Held-out filter.**
- H-C1: lines 326, `RM2G`, `ResourceManager`, `\bRM\b`.
- HB-B3: lines 33 and 644, `\bM-…`, `HMaster`, `\bMaster\b`.
- Line numbers are those of the case files at F1. The pattern rules are deliberately broad, so they may also drop a
  harmless HB-B3 line that says "Master".

**Clue rows.**
- A row belongs to the case if its Status column names the case id, as in `(C10)` or `(hbase:B2)`, with word
  boundaries so `C1` does not match `C10` or `OC-1`.
- Only the Clue column is used. E7 and the held-out filter run per sentence, because a clue is one long cell.

## 3. Derivation choices (`derive_points.py`)

**Frames (step 3).**
- **References:** frames come from `Class.method[:line]`, `(File.java:N)`, `File.java:N[-M]`, `method:N` and bare `:N`
  tokens. A bare token takes the last file named on the same line; with none, it is skipped.
- **Thrower chains:** these are `←`/`<-` sequences (innermost first), `→` sequences (reversed) and Java `at` stack
  lines.
- **Distance:** d is the position among application frames (classes found in the source tree; JDK frames are skipped).
  An elided `…` adds 1.
- **Nested classes:** a nested class without its own file, such as `LogMessage`, is found by `class <Name>` in the files
  already loaded.

**Window (step 4).**
- ±15 lines when the frame line is known.
- When only the method is known, the window is the same 31 lines but starts at the declaration, and only allocations
  inside that method count. That is my reading of "±15 lines of each frame" for a frame with no line.
- Distance credit goes only to sites inside the frame's own method.

**Dump holders.**
- The top-N (N = 10) is the classes from the source tree named in dump units, in order of first mention.
- Allocations in their constructors are added as candidates.
- Array fingerprints (`byte[]`, `char[]`, `[B`) add 0.5 to sites with a matching allocation kind.
- There is no search over the whole source tree, which keeps the inputs log bounded and the run under 3 s.

**Ranking weights.** These were fixed a priori and never fitted.

| Evidence | Weight |
|---|---|
| Thrower distance d | 4 / (1 + d) |
| Thrower mention outside a chain | 0.5 |
| Dump top-N holder | 3 |
| Dump mention | 1.5 |
| Clue | 2 |
| Protection map | 2 |
| Root cause | 1 |
| Allocation kind | array/buffer 1, copy 0.8, string 0.6, collection 0.5, object 0.2 |

- Clue, protection map and root cause get full weight if the reference resolved to the site, or the method or allocated
  type is named. They get half weight if only the class is named.
- Ties break on line offset from the frame, then path.

**Size flag.**
- `pre-known`: an array or buffer whose size argument is not a growth expression (`<<`, `*2`, `newSize`, `grow`,
  `Math.max`…).
- `post-hoc`: everything else (copies, `getBytes`, collection adds, growth).
- This is a heuristic, and the reviewer should check it.

**Release (step 5).** Only rows ranked 1-25 are analysed.
- **Protection-map release:** file:line tokens in the release/lifetime column of the matching protection-map row score
  3.
- **Release lines:** lines in the same file that match release, close, remove, clear, `= null`, finally, evict,
  discard/setDiscarded, flush callbacks or poll. Mentioning the holder variable scores 2; being in the same method
  scores 1.
- **Fallback:** with no candidate, the row says `phantom`. The protection map's lifetime text is copied verbatim as
  evidence.

**Existing points (step 6).**
- **Scope:** the files of the top-10 rows, plus the files named in protection-map and root-cause references.
- **Counter:** a space-separated `amount <|> limit` comparison where the amount identifier is accumulated in the file
  (`+=`, `addAndGet`…), or an acquire/reserve call.
- **Per-item check:** any other such comparison. These are listed for BREAKER.
- The protection map's counter and contract text is copied as evidence.

**THROWER set.**
- The distance-0 application frame that most chains agree on; ties go to the first seen.
- The row is the nearest allocation in that method within the window. Release is always `phantom`.

**Determinism.**
- Sorted walks and ordered output, with no time stamp in the YAML. Run time and the command line go to `.meta.json`.
- Identical input gives an identical hash, both in single-case mode and in `--groups-file` mode. The source index is
  re-read and re-logged per case.

## 4. Scoring (`score_points.py`)

- It reads the §3.2 table only when it is run with `--design`, and only that table. It records the table's sha256 so
  it can be compared with the F1 hash. `--ref-tsv` takes a normalized copy instead.
- **Matching:** the line tolerance is 5 by default, and the full rules are in the script's docstring.
  - A bare `:line` with no context is a "weak" line-only match and is flagged. The parser found one such token in the
    §3.2 rows.
- **Reported:**
  - recall, and precision over all rows and at k = 1, 5 and 10;
  - the best rank of each reference or final row;
  - release agreement;
  - THROWER precision/recall and the THROWER-vs-D1 diff (D1 = final rows if given, else reference rows, labelled);
  - evidence_needed from the final rows.
- **Completeness:** groups whose raw output has at least one row that no build site matches, counted over all rows,
  the top-5 and the top-1.

## 5. Open questions for the session / owner (decide before F1)

1. **Completeness wording.** The tool always proposes many rows (60 for C-C10, 25 for HB-B2), so "at least one point
   not covered" over all rows is close to trivially true. Freeze which count is the reported number: all rows, the
   top-5 or the top-1.
2. **Line tolerance** (5) and the weak bare-line rule. Freeze them with the scorer.
3. **Precision denominator.** The raw output is a long ranked list. Overall precision will be low by construction, so
   decide whether P@k is reported next to it.
4. **The "amendment" E7 extension and the broad HB-B3 held-out patterns.** Keep them or make them literal?
5. **Case files live under `experiments/OOM-exp/<sys>/cases/`.** The clue lists live under `capacity-enforcement-exp`.
   The case `logs/` directories (hprof scan outputs) are excluded because §3.1 names only the case `.md`. If dump
   outputs in `logs/` should count as "dumps", the design needs to say so.
6. **`ledger = yes` group list.** It comes from the session as a file (format in README §3). The tool cannot derive it
   without reading labels.
7. **HB-B2 limitation seen in testing.** The call-queue byte limit (`ServerRpcConnection`) is named only in the
   "Hypothesis" bullet, which is not an allowed section. So it is not among the existing points. Expected under the
   allow-list; noted so nobody widens the list after seeing prototype output.
8. The design names `derive_stats.py` (§7). `score_points.py` plays that role. Rename it at the freeze if wanted.

## 6. Test status

Two test runs, neither on the 7 prototype cases or the C-C6 reserve:

| Group | Rows | Top row | THROWER row | Dropped lines |
|---|---|---|---|---|
| C-C10 | 60 | `ReadResponse.java:199` | `DataOutputBuffer.java:178` `allocate(…calculateNewSize…)` | none |
| HB-B2 | 25 | `MemoryBoundedLogMessageBuffer.java:102` `getBytes` | same site as the top row | 3 (E7: `fix` and `amendment`) |

- The scorer and completeness mode were exercised on a synthetic fixture (`test-runs/fixtures/synthetic-ref.tsv`), whose
  numbers mean nothing.
- `yamlmini` round-trips both outputs byte for byte.
- The path guard refuses `labels.jsonl`, `raw.jsonl`, `amendments.md`, `harness/`, `.patch`, `DESIGN.md`, stage-3 paths
  and paths outside the repository.
