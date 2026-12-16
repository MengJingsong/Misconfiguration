# E1 desk check: Cassandra B16 (OC-282 +5), tightened limits

Paths: case `C=experiments/OOM-exp/cassandra/cases/tombstone_failure_threshold--range-marker-bound-bytes/`, source `S=cassandra-src/` (5.0.9, `build.xml:36`).

## 1. Knobs a reviewer would retune
| Knob | Default | Range | What it charges | Where it is checked |
|---|---|---|---|---|
| `tombstone_failure_threshold` | 100,000 (`S/conf/cassandra.yaml:1815`, `Config.java:535`) | any int, no validation (`DatabaseDescriptor.java:2847-2850`) | **marker count** | per marker during the scan, before serialization (`ReadCommand.java:582-601`). The OOM is in `LocalDataResponse.build` (`ReadResponse.java:197-201`) |
| `local_read_size_fail_threshold` | **off** (`read_thresholds_enabled` false, thresholds null; `Config.java:526-530`, yaml:2015-2026) | bytes | `unsharedHeapSize()` per marker (`ReadCommand.java:699-702`), which **leaves out the bound** (`RangeTombstoneBoundMarker.java:164-167`) | during the scan. It charged 4.87 MB against ≥1,070 MiB held (IC). At 64 MiB, `E-RT-2G` OOMed 3/3 |
| `coordinator_read_size_fail_threshold` | off | bytes | size of the client result set (`SelectStatement.java:1039-1075`). The result has 0 rows, so it charges 0 | after the replica has built the response. Cannot fire |
| `row_index_read_size_fail_threshold` | off (yaml:2027-2030) | bytes | size of the BIG partition index (`RowIndexEntry.java:356,376-412`). **Includes the bounds** (an IndexInfo holds the first and last bound of each 64 KiB block) | when the index entry is read, **before the scan**. `t` Index.db is 400 MB (`C/logs/LOAD`), so 64 MiB would **abort every `t` read** |

Not applicable: the partition guardrails (they only log, at sstable write; yaml:2112-2131) and `column_value_size` (regular columns only; yaml:2133-2136). Maximum clustering size: 65,535 B (`ClusteringPrefix.java:272-289`, yaml:2135). Unverified: the range-deletion (slice) path does not call `validate()` (`ModificationStatement.java:762-788`, vs `:815` for rows). Stay at 65,535 B.

## 2. Tightened values
- Tombstone threshold **10,000** (1/10; there is no documented minimum). Normal reads are unaffected (the warn threshold is 1,000). Control: table `n`, 4,999 ranges with 1,000 B bounds (9,998 markers), c=32 at 31,744 MiB. Expect 0 aborts and survival.
- `local_read_size_fail` 64 MiB (as in E-RT). Catching the payload would need a limit under about 0.5 MB, and that breaks ordinary multi-row reads.
- `row_index_read_size_fail` 64 MiB (my choice; the default is null, so there is no 1/10).

## 3. Prediction at 31,744 MiB
- **Threshold 10k.** The attacker adapts to 4,999 ranges with **65,535 B** bounds (5.5× larger), i.e. 9,998 markers. That gives R ≈ 625 MiB per read (the original is about 1.1–1.6 GiB): buffer capacity about 714 MiB, transient about 1.2 GiB. Marker scans are still not cancelled at timeout (`C/…md` finding 2), so ReadStage again fills its 32 permits: about 32 × 0.7 GiB ≈ 22 GiB held plus transients, against the 20.7–26 GiB old-gen at the original OOMs. Expect an **OOM at c ≈ 12–32 (likely, not certain)**. Result: **trigger cost raised about 2–5×** (c=6 → 12–32), **not closed**. At 2 GiB, expect OOM at c≈2. The fixed 12 KB payload is simply rejected (`I-2G` 0/3).
- **local_read_size 64 MiB:** no change. Charged K is 0.5–4.9 MB, so the guard never fires. Expect OOM at c=6, 3/3, the same as REP. This is the clean bypass.
- **coordinator_read_size:** no effect.
- **row_index_read_size 64 MiB: likely CLOSES** the compacted single-sstable BIG layout, because the read is refused before the scan. An attacker who keeps the index under 64 MiB is limited to bounds of about 4.5 KB, i.e. ≤ 430 MiB per response. 32 permits × about 0.5–0.7 GiB ≈ 16–23 GiB is probably **no OOM at 31,744 MiB**, but probably an OOM at ≤ 8 GiB. Evasions I have not tested: markers held in the memtable (`memtable_allocation_type: heap_buffers`, yaml:825; no row index), the partition split across sstables, or the BTI format.

## 4. Harness reuse
`C/harness` is reusable as is. `B16Load load <tbl> <ranges> <boundBytes>` already takes the size as a parameter. Changes:
- `victim-ctl.sh:38-42`: add arms `I` at 31744M, `RI` (`read_thresholds_enabled` + `row_index_read_size_fail_threshold: 64MiB`) and `R` at 31744M.
- `load-data.sh`: load tables `x` (4999 × 65000) and `n`. The x Index.db is about 1.3 GB (1 marker per block), so use a 16G load heap (OC-277 write buffer).

Node: ms0611 (aarch64, 62 GiB; its own default heap is 31,744 MiB). Each lifetime takes about 3 min to start and 2–9 min for the sweep `6,8,12,16,24,32:90`, so about 12 min. Total with LOAD, I sweep + 2 REP, R, RI and control: about 1.5–2 h.

## 5. Risks and unknowns
- The c_fail band is wide: G1 fragmentation and timeout pile-up drive it.
- The write-side index buffer for 64 KiB bounds (OC-277) could fail the LOAD. Fall back to s=48,000.
- The row-index guard may close the defect; the paper must not claim "no limit helps".
- ms0611 and `/mydata/s4/b16-w4` are unchecked.

## 6. Verdict: **KEEP (strong for the byte guard; weak for the count)**
B16 supports the sentence best through `local_read_size`. It is the reviewer's natural "byte limit", it charges heap size without the bound, and tightening it cannot help without breaking normal reads; Tightening the tombstone count 10× only raises the trigger cost: bounds 5.5× larger plus about 2–5× more concurrent reads. It also rejects the original payload, so report it as "cost raised", not "no help". Honesty caveat: `row_index_read_size`, a different off-by-default byte guard, charges the bound bytes and very likely stops this layout. Run it and report it.
