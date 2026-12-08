# Progress: local recall check (memtable), 2026-12-07

**State: complete (2026-12-07).** Results are in `README.md`.

- [x] **Scope fixed:** 30 files, with `ColumnFamilyStore.java` limited to lines 996–1444 (`raw/scope-files.txt`).
- [x] **Enumeration A** (blind, fresh agent): 31 rows → `raw/enumeration-A.csv` (+ notes).
- [x] **Enumeration B** (blind, fresh agent): 31 rows → `raw/enumeration-B.csv` (+ notes).
  - A first hand-back reported both as unfinished. They were still running at that point and were not relaunched;
    both finished normally.
- [x] **Adjudication** (fresh, blind agent): a union of 34 items → `raw/adjudication.csv`, and 32 included
  (21 clear, 11 borderline) → `reference.csv`.
- [x] **Pipeline match:**
  - mechanical part: `raw/pipeline-match-auto.csv`;
  - hand-checked part: `raw/pipeline-match.csv` and the recall table from `raw/recall-table.py`.
- [x] **`README.md`:** method, scope, recall table, misses, owner spot-check list.

Not done (outside the task): nothing is committed. The parent session commits.
