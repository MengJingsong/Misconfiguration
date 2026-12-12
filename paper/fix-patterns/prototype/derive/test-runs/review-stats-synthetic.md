# A18 derivation: review statistics

- Scorer: `score_points.py` sha256 `542ab96b49f1de1050dde309c4c9c9fd93d6d01562d6801a6e1babe6bd144e53`; line tolerance 5.
- Reference rows: test-runs/fixtures/synthetic-ref.tsv (3 rows; sha256 of the table text `b2bbf6aa1378f1d373fcbb94cc55bf7b1518ef2cdc987739908891ceed4e7fa1`).
- Final rows: 0 (none given).

| Group | raw sha256 | tool rows | ref rows | recall (ref) | precision (ref) | P@1 | P@5 | P@10 | final rows | recall (final) | precision (final) | THROWER recall (ref) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C-C10 | `a11488cb9ac6…` | 60 | 1 | 1.00 | 0.05 | 0.00 | 0.40 | 0.30 | - | - | - | 0.00 |
| HB-B2 | `cd9c218fa92e…` | 25 | 2 | 1.00 | 0.12 | 1.00 | 0.60 | 0.30 | - | - | - | 0.50 |

## C-C10

Against the reference rows (rank = best-ranked matching tool row):

| Reference site | parsed tokens | rank | matching tool rows | release |
|---|---|---|---|---|
| ReadResponse.java:338 | ReadResponse.java:338 | 2 | 3 | agree (phantom) |

THROWER vs D1 (reference rows (no final rows given)): THROWER rows systems/cassandra/source/src/java/org/apache/cassandra/io/util/DataOutputBuffer.java:178; D1 sites covered by THROWER: none; D1 sites not in THROWER: ReadResponse.java:338; THROWER rows not in D1: systems/cassandra/source/src/java/org/apache/cassandra/io/util/DataOutputBuffer.java:178. THROWER: phantom only; D1: phantom.

## HB-B2

Against the reference rows (rank = best-ranked matching tool row):

| Reference site | parsed tokens | rank | matching tool rows | release |
|---|---|---|---|---|
| MemoryBoundedLogMessageBuffer.java:102, MasterRpcServices.reportRSFatalError:623 | MemoryBoundedLogMessageBuffer.java:102, MasterRpcServices.reportRSFatalError:623 | 1 | 3 | tool phantom |
| `:625` | `:625 | 4 (weak) | 2 | agree (phantom) |

THROWER vs D1 (reference rows (no final rows given)): THROWER rows systems/hbase/source/hbase-server/src/main/java/org/apache/hadoop/hbase/monitoring/MemoryBoundedLogMessageBuffer.java:102; D1 sites covered by THROWER: MemoryBoundedLogMessageBuffer.java:102, MasterRpcServices.reportRSFatalError:623; D1 sites not in THROWER: `:625`; THROWER rows not in D1: none. THROWER: phantom only; D1: MemoryBoundedLogMessageBuffer.java:58; phantom.

## Completeness (other ledger = yes groups)

Build sites: reference rows (3 rows). Groups with at least one proposed point the build does not cover: **2 / 2** (any row), 2 (top-5), 1 (top-1).

| Group | case | rows | uncovered | uncovered in top-5 | uncovered top-1 |
|---|---|---|---|---|---|
| C-C10 | C10 | 60 | 57 | 3 | 1 |
| HB-B2 | B2 | 25 | 22 | 2 | 0 |

