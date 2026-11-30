# o167 frozen predictions (copied verbatim from case-amended.md B2f and B3f), frozen 2026-11-30T01:57:41Z before any run or reading

**B2f. Predictions.** All stated before any run.
- **`est_bytes`:** exact, because the formula is deterministic: N·(220+L).
- **Footprint:** `F_max ≤ 4093` for every stock run (`≤ 8189` for B=8192), and `F_min_nonfinal ≥ 4081 − L`.
- **File sizes:** approximate, within ±1%.

`F_data` is the footprint of a full data block (`4 + k·(L+9)`). `F_ptr` is the footprint of a full pointer block (`4 + k_ptr·(L+8)`), and counts only when level 0 overflows at least once. The CSV column `F_max` is the larger of the two that occur.

| Run | B | L | N | k_first | F_data | F_ptr (full) | F_max (CSV) | data_blocks | levels | block_buf_bytes | est_bytes | file_bytes ≈ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | 4096 | 16 | 10⁴ | 163 | 4079 | — (level 0 holds 61 entries, 1468) | 4079 | 62 | 1 | 8 192 | 2 360 000 | 1.27 MB |
| R2 | 4096 | 16 | 10⁵ | 163 | 4079 | 4084 | 4084 | 614 | 2 | 12 288 | 23 600 000 | 12.60 MB |
| R3 | 4096 | 16 | 10⁶ | 163 | 4079 | 4084 | 4084 | 6135 | 2 | 12 288 | 236 000 000 | 125.85 MB |
| R4 | 4096 | 64 | 10⁵ | 55 | 4019 | 4036 | 4036 | 1819 | 2 | 12 288 | 28 400 000 | 22.5 MB |
| R5 | 4096 | 256 | 10⁵ | 15 | 3979 | 3964 | 3979 | 6667 | 4 | 20 480 | 47 600 000 | 56.6 MB |
| R6 | 4096 | 1000 | 10⁴ | 4 | 4040 | 4036 | 4040 | 2500 | 6 | 28 672 | 12 200 000 | 23.9 MB |
| R2′ | 8192 | 16 | 10⁵ | 327 | 8179 | — (level 0 holds 305 of 341) | 8179 | 306 | 1 | 16 384 | 23 600 000 | 12.54 MB |
| R3′ | 8192 | 16 | 10⁶ | 327 | 8179 | 8188 | 8188 | 3059 | 2 | 24 576 | 236 000 000 | 125.4 MB |

Relations:
- `deep_bytes(R3)/deep_bytes(R2)` and `file_bytes(R3)/file_bytes(R2)` are each in [9, 11]. `block_buf_bytes` stays ≤ 28 KiB in every run.
- `deep_bytes` with B=8192 is within ±2% of the same run with B=4096, because `add()` never reads `BLOCK_SIZE`.
- `file_bytes` with B=8192 is within ±2% of B=4096, even though the per-block buffer doubles.
- Every `F_max` is ≤ `BLOCK_SIZE` − 3 (the check allows a new footprint of at most `sizeAfter − 2` = 4093; data blocks at most `sizeAfter − 6`, because `ptrLength` counts 9 bytes where 5 are written).

C1 (both builds):
- `segments` = 23: 22 full segments of 4444 terms, plus a remainder of 2232.
- `maxEst` = 1 048 784.
- `maxDeep` ≈ `deep_bytes(R2)`/22.5, within ±20%.


**B3f. Predictions.** Per-row SI bytes depend only on L, through k and the 80-byte one-token trees: about 126 B/row at L=16 and about 566 B/row at L=256 (including pointer levels).

| Table | Σ SI bytes ≈ | Notes |
|---|---|---|
| `t16` | 12.6 MB | ±2%, plus ≤ 30 KiB per extra SSTable if the memtable flushed more than once |
| `t16m` | 125.9 MB | ratio `t16m`/`t16` in [9.5, 10.5] |
| `t256` | 56.6 MB | |
| `pc_def` | ≈ `t16` (±2%) | 0 "Flushed index segment" lines |
| `pc_cap` | ≈ `t16` (±2%) | 23 "Flushed index segment" lines (22 at the cap plus 1 inline remainder, `PerSSTableIndexWriter.java:299-303`); temporary `_n` files deleted afterwards |

Instrument 3: if any `MutableBlock` or `MutableDataBlock` instances are seen, there are ≤ 3 per concurrently finishing SASI builder (levels+1 = 3 for N=10⁶, L=16).

