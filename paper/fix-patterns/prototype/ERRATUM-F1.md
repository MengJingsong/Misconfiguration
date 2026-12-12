# F1 erratum and implementation freeze (2026-12-12)

`DESIGN.md` stays frozen at F1 (sha256 `7b521eea357924c63934342451d3017c9078601649d7cfb20b9444c95aaedb7b`). This file
records what implementation found unclear and how the owner settled each point on 2026-12-12. None of these points
changes the design's approach. They clarify wording, fix two arithmetic or definitional gaps, and freeze the scoring
settings of the derivation tool. Where a row below and `DESIGN.md` disagree, this file wins.

## 1. Ledger library (`ledger/`)

| # | Gap found in implementation | Ruling | Change |
|---|---|---|---|
| E-Q1 | THROWER releases only through the phantom fallback, but holders under 64 KiB get no phantom reference (§2.2), so a small THROWER charge is never released | The library is not changed. A THROWER hook charges per request through a `Batch` with one holder, and that holder carries the phantom reference (for example C-U3 `ByteBufferUtil.read`). | hook rule |
| E-Q2 | D1 = "D1's points plus SIMPLE's points" charges the same entries twice where the two coincide (H-B8 `IndexCache:132`) | Deduplicate: where a SIMPLE point coincides with a D1 point, D1, D1_NOGC and D14 charge the D1 point only. The hook declares that SIMPLE point with role `SIMPLE_COINCIDENT`, which only SIMPLE enables. | library |
| E-Q3 | §2.3 ("the HB-S8 chunks replace the memstore counter in D1, PERSITE and THROWER") implies that PERSITE counts the memstore counter; §2.1 says pool counters are not in the per-site caps | §2.1 governs. Pool counters count only in the single-sum modes. Read §2.3 as "in D1 and THROWER; in PERSITE the chunks are a D1-point family like any other". | wording |
| E-Q4 | D14: what happens to a paused victim at 5 s if the budget is no longer full or it is no longer the largest | It is resumed. "Still full" means a refusal in the last 1 s. | as implemented |
| E-Q5 | The §5.5 H-C1 D1 prediction "every probe frame is refused" does not hold. With B ≈ 1,546 MiB and 128 MiB frames, about 138 MiB stays free after 11 frames, so small probe frames are admitted. | At Hadoop F2, the prediction text becomes "the large frames are refused; small probe frames are admitted". The cell is not scored. | wording, at F2 |
| E-Q6 | On Parallel GC the JVM reports a max heap a little below `-Xmx`, so B computed from it is a little small | Runs pass B explicitly (`-Da18.budget`, computed by the run script from the F2 values), or at least `-Da18.xmx`. | run rule |
| E-Q7 | PARTITION gives each family B/2, so three hooked families would sum to 1.5 B | PARTITION caps each family at B/k, where k = `-Da18.families` (default 2), so it is always a static split of the same total B, as claim C3 requires. Every planned pair has k = 2. | library |

**Library after the erratum.**
- `a18-ledger.jar` sha256 is `0584de3ac581286cbdb3cb2aa39a9c27a9b0ccf0b372b3e209d04197154c1592`. The build is
  reproducible with `ledger/build.sh`; the pre-erratum jar was `9a0e2173…`.
- The new unit test group t22 adds 20 checks.
- All test groups pass on JDK 8 (1.8.0_514) and JDK 11 (11.0.33), unit 338/0 under Parallel, G1 and CMS. The logs are
  `ledger/test-output/`.

## 2. Derivation tool (`derive/`): settings frozen before the prototype-case run

| # | Point | Frozen setting |
|---|---|---|
| E-D1 | Completeness ("at least one proposed point the build does not cover") over all rows is nearly always true, because the tool proposes tens of rows | The reported number is the top-5 count. The all-rows and top-1 counts are reported next to it. |
| E-D2 | Line tolerance when a tool row is matched to a reference row | ±5 lines. A bare `:line` with no file is matched on the line alone, marked "weak" and counted separately. |
| E-D3 | Precision of a long ranked list is low by construction | Overall precision is reported together with P@1, P@5 and P@10. |
| E-D4 | Two rules stricter than the design: E7 also drops lines naming "amendment", and the HB-B3 held-out filter drops every line naming "Master" | Both are kept. Over-dropping can only cost the tool recall. |
| E-D5 | Dump-scan outputs in a case's `logs/` are not read, because §3.1 names only the case `.md` | The allow-list is not widened, before or after the prototype output is seen. |
| E-D6 | §7 names `derive_stats.py` | `score_points.py` plays that role, and the name is kept. |
| E-D7 | The `ledger = yes` group list | The session writes it from `labels.jsonl` with the owner rulings applied (`derive/ledger-yes-groups.tsv`: 48 groups minus the 8 prototype and reserve groups = 40). The tool never reads labels. |

**Freeze.**
- `derive/TOOL.sha256`: `derive_points.py` `f63e7a8d…`, `allowlist.py` `ec1ef55f…`, `yamlmini.py` `bf7642a2…`,
  `score_points.py` `542ab96b…`.
- These hashes were recorded before the tool's first run on any prototype case. No tool file changed afterwards.
- The scorer records the sha256 of the §3.2 table text it read: `4443aaaf1aadf677754ab75500e42395d69a3eac810661130e6aaf35579c0c38`.

**Run (F1, 2026-12-12).**
- `derive/run-F1/points/` holds the 7 cases: C-B19, C-U3, H-B8, H-B13, HB-B3, HB-S8 and H-C1. C-C6 was not run (reserve).
- The completeness run over the 40 groups produced 41 outputs in `run-F1/completeness/points/`.
- The raw hashes (`run-F1/RAW-HASHES.sha256`, `run-F1/COMPLETENESS-HASHES.sha256`) were written before anyone read the
  YAML. The scoring is in `run-F1/review-stats.md`.

**Case-file overrides, with no code change.**
- The tool finds a case file by the title `# <case> — …`. Titles of the form `# <case> (OC-n) — …` are not matched.
- For C-B19 and for 10 completeness groups (C-B20, C-B23, C-C2, C-R1-V, C-R12, C-R13, C-R14, C-R20, C-U13, C-U14), the
  session passed `--case-file` with the path recorded in `raw.jsonl`, as `derive/README.md` §2 allows. The list is in
  `run-F1/completeness/case-file-overrides.tsv`.
- In completeness mode the first attempt logged these groups as `ERROR`, and they were then run one by one in single
  mode.

**Observations from the scoring, recorded and not acted on, because the tool is frozen.**
- For H-B13 and H-C1, the THROWER row the tool picked is the JVM-exit frame (`ExitUtil`), not an allocation. For C-B19
  and H-B8, no THROWER row was found.
- The THROWER arm's runtime charge point is fixed in the reviewed final rows (§3.1 step 7). There the reviewer records
  the thrower allocation and the reason, and the raw-vs-final difference is reported.
- C-U3 matched no reference row.

## 3. Integrity disclosure of the derivation-tool build (B2)

The full list is in `derive/IMPL-NOTES.md` §1. In short:

- While masking the §3.2 table, the building agent saw the "THROWER rows" list that follows it, which names the
  thrower site of each of the 7 cases. It also saw, in passing:
  - C-B10's intervention text in `raw.jsonl` (not a prototype case);
  - some label lines and one table row of `case-selection.md`;
  - the §5.2 H-B8 row.
- It reports that none of this went into a rule, weight or pattern. The weights were set a priori and never fitted.
  Development changes came only from the outputs of the two non-prototype test cases, C-C10 and HB-B2.
- It also ran one read-only `git status`, which the brief did not allow. Nothing in the repository changed.
- The owner was told on 2026-12-12 and chose to disclose these points and keep the tool rather than rebuild it.
