# A18 charge-point derivation tool (DESIGN.md v3, section 3.1)

Python 3 standard library only (tested with 3.10.12). No CodeQL: the design does not require it, and it is not
installed on this node.

| File | Role |
|---|---|
| `derive_points.py` | the tool: per case, ranked charge points, size expressions, release candidates, existing points, THROWER rows |
| `allowlist.py` | the input allow-list: path classes, forbidden paths, case-section selection, E7 filter, held-out filter, inputs log |
| `yamlmini.py` | deterministic YAML writer and reader for the output subset |
| `score_points.py` | scoring (separate script, the `derive_stats.py` role of section 7): precision, recall, rank, release agreement, THROWER baseline and diff, completeness |
| `show_points.py` | prints a short view of one raw YAML for review |
| `IMPL-NOTES.md` | implementation choices and open questions |
| `test-runs/` | test runs on C-C10 and HB-B2 only (not prototype cases), with synthetic scoring fixtures |

The repository root is `/proj/misconfiguration-PG0/git-repos/Misconfiguration` (the `--repo` default). `--out` must be
outside the repository, and the tool refuses an `--out` inside it. Run Python with `-I`.

## 1. Freeze the tool (F1, before any prototype-case run)

```sh
cd /users/jason92/a18/prototype/derive
sha256sum derive_points.py allowlist.py yamlmini.py score_points.py > TOOL.sha256
cat TOOL.sha256
```

Every raw YAML also records the sha256 of `derive_points.py`, `allowlist.py` and `yamlmini.py` in `tool_sha256`, so
you can check a run against `TOOL.sha256`.

## 2. Run once per prototype case (step 7)

```sh
D=/users/jason92/a18/prototype/derive
OUT=/users/jason92/a18/prototype/derive/run-F1        # any directory outside the repository
python3 -I $D/derive_points.py --system cassandra --case B19 --group C-B19 --out $OUT
python3 -I $D/derive_points.py --system cassandra --case U3  --group C-U3  --out $OUT
python3 -I $D/derive_points.py --system hadoop    --case B8  --group H-B8  --out $OUT
python3 -I $D/derive_points.py --system hadoop    --case B13 --group H-B13 --out $OUT
python3 -I $D/derive_points.py --system hbase     --case B3  --group HB-B3 --out $OUT
python3 -I $D/derive_points.py --system hbase     --case S8  --group HB-S8 --out $OUT
python3 -I $D/derive_points.py --system hadoop    --case C1  --group H-C1  --out $OUT
# only if D6 swaps C-B19 for C-C6:
python3 -I $D/derive_points.py --system cassandra --case C6  --group C-C6  --out $OUT
```

The tool finds the case file by its title `# <case> — …` under `experiments/OOM-exp/<sys>/cases/`. If it reports zero
or several candidates, pass `--case-file <path>`. Each run prints the sha256 and writes:

- `$OUT/points/<group>.raw.yaml`: the raw output that gets hashed. It holds the points, `thrower`, `existing_points`,
  `frames_without_allocation`, `allowlist_drops` (lines removed by E7 or the held-out filter, with the reason) and
  `inputs_log` (every file opened, with the line ranges used).
- `$OUT/points/<group>.raw.yaml.sha256`: record this hash **before** anyone reviews the YAML.
- `$OUT/points/<group>.inputs.log`: the same inputs log as tab-separated text (path, kind, note).
- `$OUT/points/<group>.meta.json`: the time and the command line. It is kept out of the YAML so the hash is
  reproducible: the same repository state and tool version give the same bytes.

To view a run in short form: `python3 -I $D/show_points.py $OUT/points/C-B19.raw.yaml 20`.

## 3. Completeness run over the other `ledger = yes` groups (step 8)

The tool never reads `labels.jsonl` or `relabels.jsonl`. The session writes the group list itself: one line per group,
either `GROUP` (for single-case groups named `<prefix>-<case>`, with prefix C, H or HB) or
`GROUP<TAB>SYSTEM<TAB>CASE[,CASE…]` (for multi-case groups such as `C-internode-forged-peer`).

```sh
python3 -I $D/derive_points.py --groups-file /users/jason92/a18/prototype/derive/ledger-yes-groups.tsv \
    --exclude C-B19,C-U3,C-C6,H-B8,H-B13,HB-B3,HB-S8,H-C1 --out $OUT/completeness
```

This writes `$OUT/completeness/points/<group>__<case>.raw.yaml` (plus `.sha256`, `.inputs.log` and `.meta.json`) and
a summary in `_groups-run.tsv`.

## 4. Score (after the raw hashes are recorded)

```sh
# against the section 3.2 reference rows (read only now, only that table) and the reviewed final rows (one --final per case)
python3 -I $D/score_points.py $OUT/points/C-B19.raw.yaml $OUT/points/C-U3.raw.yaml $OUT/points/H-B8.raw.yaml \
    $OUT/points/H-B13.raw.yaml $OUT/points/HB-B3.raw.yaml $OUT/points/HB-S8.raw.yaml $OUT/points/H-C1.raw.yaml \
    --design /proj/misconfiguration-PG0/git-repos/Misconfiguration/paper/fix-patterns/prototype/DESIGN.md \
    --final $OUT/final/C-B19.final.yaml --final $OUT/final/C-U3.final.yaml \
    --completeness-dir $OUT/completeness/points \
    --out $OUT/review-stats.md
```

- This writes `review-stats.md` and `review-stats.json`. The header records the scorer's sha256, the line tolerance
  (default 5) and the sha256 of the section 3.2 table text. Compare that table hash with the one recorded at F1 (E7).
- `--ref-tsv FILE` replaces `--design` if the session prefers a normalized copy of the reference rows. The TSV columns
  are `case`, `site`, `allocation`, `size` and `release`.
- The table in `review-stats.md` shows how each reference site cell was parsed ("parsed tokens"), so a parse can be
  checked by hand. A bare `:line` with no file context matches on the line alone and is shown as "(weak)".

Final-rows format (written by the reviewer). Dropped rows stay in the file with `decision: "dropped"` and are ignored:

```yaml
case: "B19"
rows:
  - site: "SomeFile.java:184"
    allocation: "..."
    size: "..."
    release: "phantom"                  # or a site token such as Other.java:210
    decision: "kept"                    # kept / edited / added / dropped
    reason: "..."
    evidence_needed: "thrower only"     # thrower only / dump holder chain / clue row / protection-map lifetime
    tool_rank: 3                        # optional: the raw row this came from
```

## 5. Test runs done here (not prototype cases)

```sh
python3 -I $D/derive_points.py --system cassandra --case C10 --out $D/test-runs     # C-C10
python3 -I $D/derive_points.py --system hbase --case B2 --out $D/test-runs          # HB-B2
python3 -I $D/derive_points.py --groups-file $D/test-runs/fixtures/groups-test.tsv --exclude C-B19 --out $D/test-runs/completeness
python3 -I $D/score_points.py $D/test-runs/points/C-C10.raw.yaml $D/test-runs/points/HB-B2.raw.yaml \
    --ref-tsv $D/test-runs/fixtures/synthetic-ref.tsv --completeness-dir $D/test-runs/completeness/points \
    --out $D/test-runs/review-stats-synthetic.md
```

`synthetic-ref.tsv` is a made-up fixture that only exercises the scorer. Its numbers mean nothing.
