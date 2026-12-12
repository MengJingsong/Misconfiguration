# A18 derivation: review statistics

- Scorer: `score_points.py` sha256 `542ab96b49f1de1050dde309c4c9c9fd93d6d01562d6801a6e1babe6bd144e53`; line tolerance 5.
- Reference rows: /proj/misconfiguration-PG0/git-repos/Misconfiguration/paper/fix-patterns/prototype/DESIGN.md section 3.2 (11 rows; sha256 of the table text `4443aaaf1aadf677754ab75500e42395d69a3eac810661130e6aaf35579c0c38`).
- Final rows: 0 (none given).

| Group | raw sha256 | tool rows | ref rows | recall (ref) | precision (ref) | P@1 | P@5 | P@10 | final rows | recall (final) | precision (final) | THROWER recall (ref) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C-B19 | `9d4bb732a71d…` | 18 | 2 | 1.00 | 0.28 | 1.00 | 0.60 | 0.30 | - | - | - | 0.00 |
| C-U3 | `7c2bfc5ac6db…` | 4 | 2 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | - | - | - | 0.00 |
| H-B8 | `90646fe33f59…` | 76 | 1 | 1.00 | 0.09 | 1.00 | 0.60 | 0.40 | - | - | - | 0.00 |
| H-B13 | `ebd64c352a34…` | 98 | 2 | 1.00 | 0.15 | 0.00 | 0.60 | 0.40 | - | - | - | 0.00 |
| HB-B3 | `6a10117a87d9…` | 32 | 1 | 1.00 | 0.22 | 1.00 | 0.80 | 0.70 | - | - | - | 1.00 |
| HB-S8 | `ceb3e34bfad5…` | 101 | 1 | 1.00 | 0.02 | 0.00 | 0.00 | 0.00 | - | - | - | 0.00 |
| H-C1 | `018b983fc681…` | 15 | 1 | 1.00 | 0.07 | 0.00 | 0.00 | 0.10 | - | - | - | 0.00 |

## C-B19

Against the reference rows (rank = best-ranked matching tool row):

| Reference site | parsed tokens | rank | matching tool rows | release |
|---|---|---|---|---|
| `Compressor.decompress` `:184` [✓src] | Compressor.decompress, `:184 | 1 | 4 | release not among tool candidates |
| same, `:176-177` [✓src] | `:176-177 | 2 (weak) | 1 | ref release has no site token (manual check) |

THROWER vs D1 (reference rows (no final rows given)): THROWER rows none; D1 sites covered by THROWER: none; D1 sites not in THROWER: `Compressor.decompress` `:184` [✓src]; same, `:176-177` [✓src]; THROWER rows not in D1: none. THROWER: phantom only; D1: `Envelope.release()` in `releaseItem` (`PreV5Handlers.java:1; `finally`.

## C-U3

Against the reference rows (rank = best-ranked matching tool row):

| Reference site | parsed tokens | rank | matching tool rows | release |
|---|---|---|---|---|
| `UnfilteredSerializer.readComplexColumn` `:680-688` [✓src] | UnfilteredSerializer.readComplexColumn, `:680-688 | - | 0 | no matching tool row |
| `ReadResponse.build` `:197-203` [✓src] | ReadResponse.build, `:197-203 | - | 0 | no matching tool row |

THROWER vs D1 (reference rows (no final rows given)): THROWER rows systems/cassandra/source/src/java/org/apache/cassandra/utils/ByteBufferUtil.java:449; D1 sites covered by THROWER: none; D1 sites not in THROWER: `UnfilteredSerializer.readComplexColumn` `:680-688` [✓src]; `ReadResponse.build` `:197-203` [✓src]; THROWER rows not in D1: systems/cassandra/source/src/java/org/apache/cassandra/utils/ByteBufferUtil.java:449. THROWER: phantom only; D1: end of `LocalReadRunnable` (`StorageProxy.java:2197-2230` [✓; response handed off; phantom.

## H-B8

Against the reference rows (rank = best-ranked matching tool row):

| Reference site | parsed tokens | rank | matching tool rows | release |
|---|---|---|---|---|
| `IndexCache.readIndexFileToCache` `:102-103`, `:119`, `:130` [✓src] | IndexCache.readIndexFileToCache, `:102-103, `:119, `:130 | 1 | 7 | ref phantom, tool proposes candidates |

THROWER vs D1 (reference rows (no final rows given)): THROWER rows none; D1 sites covered by THROWER: none; D1 sites not in THROWER: `IndexCache.readIndexFileToCache` `:102-103`, `:119`, `:130` [✓src]; THROWER rows not in D1: none. THROWER: phantom only; D1: ledger reclaimer eviction / `removeMap` / OOM-catch removal;.

## H-B13

Against the reference rows (rank = best-ranked matching tool row):

| Reference site | parsed tokens | rank | matching tool rows | release |
|---|---|---|---|---|
| `RawLocalFileSystem.listStatus` `:805-812` [✓src] | RawLocalFileSystem.listStatus, `:805-812 | 2 | 5 | ref release has no site token (manual check) |
| `StringUtils.join` via `ContainerLaunch:780` [✓src] | StringUtils.join | 33 | 10 | ref release has no site token (manual check) |

THROWER vs D1 (reference rows (no final rows given)): THROWER rows systems/hadoop/source/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/util/ExitUtil.java:286; D1 sites covered by THROWER: none; D1 sites not in THROWER: `RawLocalFileSystem.listStatus` `:805-812` [✓src]; `StringUtils.join` via `ContainerLaunch:780` [✓src]; THROWER rows not in D1: systems/hadoop/source/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/util/ExitUtil.java:286. THROWER: phantom only; D1: `finally` of `handleContainerExitWithFailure`; same.

## HB-B3

Against the reference rows (rank = best-ranked matching tool row):

| Reference site | parsed tokens | rank | matching tool rows | release |
|---|---|---|---|---|
| `ByteBufferOutputStream.allocate`/`checkSizeAndGrow` `:78-81`, `:98-103` [✓src] inside `CellBlockBuilder.decompress` (hbase-client) | ByteBufferOutputStream.allocate, `:78-81, `:98-103, CellBlockBuilder.decompress | 1 | 7 | tool phantom |

THROWER vs D1 (reference rows (no final rows given)): THROWER rows systems/hbase/source/hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBufferOutputStream.java:80; D1 sites covered by THROWER: `ByteBufferOutputStream.allocate`/`checkSizeAndGrow` `:78-81`, `:98-103` [✓src] inside `CellBlockBuilder.decompress` (hbase-client); D1 sites not in THROWER: none; THROWER rows not in D1: none. THROWER: phantom only; D1: old buffer after the copy; catch `ServerRpcConnection.java:6.

## HB-S8

Against the reference rows (rank = best-ranked matching tool row):

| Reference site | parsed tokens | rank | matching tool rows | release |
|---|---|---|---|---|
| `MemStoreLABImpl.getOrMakeChunk` `:335` [✓src] → `ChunkCreator:177-209` | MemStoreLABImpl.getOrMakeChunk, `:335 | 12 | 2 | ref release has no site token (manual check) |

THROWER vs D1 (reference rows (no final rows given)): THROWER rows systems/hbase/source/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OnheapChunk.java:41; D1 sites covered by THROWER: none; D1 sites not in THROWER: `MemStoreLABImpl.getOrMakeChunk` `:335` [✓src] → `ChunkCreator:177-209`; THROWER rows not in D1: systems/hbase/source/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OnheapChunk.java:41. THROWER: phantom only; D1: `close` → `recycleChunks` → `putbackChunks`: transfer to the.

## H-C1

Against the reference rows (rank = best-ranked matching tool row):

| Reference site | parsed tokens | rank | matching tool rows | release |
|---|---|---|---|---|
| `Server$Connection.readAndProcess` `:2544` [✓src] | Server$Connection.readAndProcess, `:2544 | 7 | 1 | release not among tool candidates |

THROWER vs D1 (reference rows (no final rows given)): THROWER rows systems/hadoop/source/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/util/ExitUtil.java:233; D1 sites covered by THROWER: none; D1 sites not in THROWER: `Server$Connection.readAndProcess` `:2544` [✓src]; THROWER rows not in D1: systems/hadoop/source/hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/util/ExitUtil.java:233. THROWER: phantom only; D1: frame complete `:2553`; `closeConnection`.

## Completeness (other ledger = yes groups)

Build sites: reference rows (11 rows). Groups with at least one proposed point the build does not cover: **37 / 40** (any row), 37 (top-5), 32 (top-1).

| Group | case | rows | uncovered | uncovered in top-5 | uncovered top-1 |
|---|---|---|---|---|---|
| C-B10 | B10 | 0 | 0 | 0 | 0 |
| C-B12 | B12 | 22 | 19 | 5 | 1 |
| C-B15 | B15 | 11 | 11 | 5 | 1 |
| C-B16 | B16 | 35 | 30 | 2 | 0 |
| C-B20 | B20 | 42 | 41 | 5 | 1 |
| C-B21 | B21 | 48 | 44 | 2 | 0 |
| C-B23 | B23 | 42 | 42 | 5 | 1 |
| C-B26 | B26 | 34 | 29 | 5 | 1 |
| C-B27 | B27 | 5 | 5 | 5 | 1 |
| C-B28 | B28 | 26 | 26 | 5 | 1 |
| C-B6 | B6 | 7 | 7 | 5 | 1 |
| C-B8 | B8 | 24 | 24 | 5 | 1 |
| C-B9 | B9 | 1 | 1 | 1 | 1 |
| C-C10 | C10 | 60 | 57 | 4 | 0 |
| C-C1 | C1 | 14 | 14 | 5 | 1 |
| C-C2 | C2 | 45 | 42 | 5 | 1 |
| C-C7 | C7 | 62 | 60 | 5 | 1 |
| C-C8 | C8 | 0 | 0 | 0 | 0 |
| C-R1-V | R1-V | 0 | 0 | 0 | 0 |
| C-R12 | R12 | 58 | 58 | 5 | 1 |
| C-R13 | R13 | 61 | 60 | 5 | 1 |
| C-R14 | R14 | 18 | 18 | 5 | 1 |
| C-R20 | R20 | 28 | 28 | 5 | 1 |
| C-R23 | R23 | 14 | 14 | 5 | 1 |
| C-R7 | R7 | 35 | 33 | 3 | 0 |
| C-S1 | S1 | 21 | 17 | 3 | 0 |
| C-S2 | S2 | 21 | 21 | 5 | 1 |
| C-U13 | U13 | 54 | 50 | 5 | 1 |
| C-U14 | U14 | 83 | 79 | 5 | 1 |
| C-U17 | U17 | 75 | 71 | 5 | 1 |
| C-U7 | U7 | 65 | 65 | 5 | 1 |
| H-B10 | B10 | 83 | 76 | 5 | 1 |
| H-C7 | C7 | 59 | 58 | 5 | 1 |
| H-batched-listing | B30 | 51 | 50 | 5 | 1 |
| H-batched-listing | S1 | 74 | 72 | 5 | 1 |
| H-concat-blocks | B9 | 60 | 57 | 5 | 1 |
| HB-B1 | B1 | 56 | 55 | 5 | 1 |
| HB-B2 | B2 | 25 | 25 | 5 | 1 |
| HB-B4 | B4 | 26 | 26 | 5 | 1 |
| HB-B6 | B6 | 16 | 16 | 5 | 1 |
| HB-U5 | U5 | 26 | 26 | 5 | 1 |

