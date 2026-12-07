# Stage 1 — HBase (structural preprocessing, CodeQL)

HBase instance of stage 1. The method is in
[`../../stage1-codeql-preprocessing/README.md`](../../stage1-codeql-preprocessing/README.md); the
queries are the Cassandra/Hadoop chain, **unchanged in logic** (the HBase `.ql` files differ from
Hadoop's only in `@id` and one comment word), documented in the Cassandra pack's
[README](../../../../codeql-queries/cassandra/queries/capacity-enforcement-exp/README.md). This file
records the HBase scope, database and output. **Done 2026-12-07**, with the stage-1 extension (enforcement
and capacity-set places) run at the same time, since it is part of the method since 2026-11-11.

## Source, scope, database

| | |
|---|---|
| Source | `apache/hbase` @ `rel/2.6.7` (commit `a1fad67`, tagged 2026-08-14), vendored unmodified at [`systems/hbase/source/`](../../../../systems/hbase/source/). Every `path` in the CSVs is relative to that tree. |
| Scope | `<module>/src/main/java/` of the 16 modules that run in the default deployment (HMaster, RegionServer, client library): hbase-common, hbase-client, hbase-server, hbase-procedure, hbase-zookeeper, hbase-replication, hbase-http, hbase-asyncfs, hbase-hadoop-compat, hbase-hadoop2-compat, hbase-metrics, hbase-metrics-api, hbase-logging, hbase-protocol, hbase-protocol-shaded, hbase-rsgroup (2,315 `.java` files). No tests, no generated code (`target/`). **Out of scope:** hbase-rest and hbase-thrift (optional gateways, owner 2026-12-07, as Hadoop's NFS gateway), hbase-mapreduce (offline tools), hbase-backup (feature off by default), hbase-hbtop, hbase-examples, hbase-endpoint (optional coprocessors), hbase-compression/* (optional codecs; default compression NONE), hbase-external-blockcache, hbase-extensions, hbase-it, hbase-testing-util, hbase-archetypes. Decided 2026-12-07; defined by `inMainSource` in [`codeql-queries/hbase/ifcheck/IfCheck.qll`](../../../../codeql-queries/hbase/ifcheck/IfCheck.qll). |
| Database | `/proj/misconfiguration-PG0/codeql-dbs/hbase-db` (outside the repo; 258 MB). Built by [`codeql-queries/scripts/build-hbase-db.sh`](../../../../codeql-queries/scripts/build-hbase-db.sh): traces `mvn clean install -DskipTests -Dhadoop.profile=3.0` (JDK 8, Maven 3.6.3, CodeQL 2.27.0) on a local-disk copy, the whole default reactor (53 modules, ≈ 9 min on 40 cores, BUILD SUCCESS first time). Same method as `hadoop-db`. |
| Queries | [`codeql-queries/hbase/queries/capacity-enforcement-exp/`](../../../../codeql-queries/hbase/queries/capacity-enforcement-exp/) |
| Results | `codeql-queries/results/hbase/` (**gitignored**, regenerate per machine; ≈ 14 min for all six queries) |

Build-time facts worth knowing:

- **Hadoop profile.** HBase 2.6 builds against Hadoop 2.10.2 by default; `-Dhadoop.profile=3.0` (Hadoop
  `3.4.3`, the pom's `hadoop-three.version`) matches the official `hbase-2.6.7-hadoop3` binaries and this study's
  Hadoop 3.4 line. It changes only which Hadoop jars resolve; no HBase source changes.
- **No build fix was needed** (Hadoop needed a Node/Yarn bump for a web-app module).
- **Generated code** goes to `target/` (protobuf, Jamon templates, `Version.java`), which the scope excludes;
  nothing generated lands in `src/main/java/`.

## Running it

```bash
export PATH="/proj/misconfiguration-PG0/tools/codeql:$PATH"
cd <checkout>/codeql-queries
./scripts/build-hbase-db.sh      # only if hbase-db does not exist yet (FORCE=1 to rebuild)
for q in NarrowedIfStatements HelperGuardedIfStatements EnforcementPlaces CapacitySetPlaces; do
  ./scripts/run-query.sh hbase hbase/queries/capacity-enforcement-exp/$q.ql
done
```

## Output

Columns are Hadoop's (`moduleDir` before `pkg`; `pkg` is the package directory under `org/apache/hadoop/hbase/`).

| File | Rows | magnitude | equality |
|---|---|---|---|
| `NarrowedIfStatements.csv` | 4,861 | 2,848 | 2,013 |
| `HelperGuardedIfStatements.csv` | 1,671 (326 distinct helpers) | 627 | 1,044 |
| **Pattern-(a) corpus** | **6,532** | **3,475** | **3,057** |
| `EnforcementPlaces.csv` (extension) | 3,635 | comparison 2,016, call 502, exception 28, method verdict 1,089 | |
| `CapacitySetPlaces.csv` (extension) | 2,652 | field 1,506, create 1,146 | |

Funnel: 19,876 `if` statements → 12,096 direct comparisons → 4,861 numeric non-trivial, plus 1,671
helper-guarded (a sibling query, not a funnel step).

Narrowed rows by module: hbase-server 2,741 · hbase-common 977 · hbase-client 854 · hbase-procedure 117 ·
hbase-zookeeper 46 · hbase-hadoop2-compat 27 · hbase-http 26 · hbase-asyncfs 21 · hbase-replication 20 ·
hbase-rsgroup 17 · hbase-metrics 13 · hbase-metrics-api 2.

For comparison: Cassandra's `if` corpus is 5,588 rows from 2,528 files, Hadoop's 10,842 from 6,754; HBase's is
6,532 from 2,315.

## Checks done on this output (2026-12-07)

- **Database completeness.** The database's source archive was compared with the in-scope files of the vendored
  tree: 2,304 of 2,315 extracted; the 11 not extracted are all `package-info.java` (package annotations only). No
  extra files.
- **Every row resolves.** In both `if` CSVs every `path` exists in `systems/hbase/source/` and every narrowed row's
  line holds an `if`.
- **Known checks are present**, e.g. `SimpleServerRpcConnection.java:300` `dataLength > maxRequestSize` and
  `NettyRpcFrameDecoder.java:78` `frameLength > maxFrameLength` (`hbase.ipc.max.request.size`),
  `HRegion.java:5113` `... + ... > blockingMemStoreSize` (`checkResources`), `StoreScanner.java:682`
  `totalBytesRead > maxRowSize` (`hbase.table.max.rowsize`), `RegionServerAccounting.java:163`
  (`isAboveHighWaterMark`, global memstore limit), `LruBlockCache.java:396` (`maxBlockSize`).

## Feeding stage 2

[`codeql-queries/scripts/make-stage2-batches.py`](../../../../codeql-queries/scripts/make-stage2-batches.py)
`--system=hbase` builds the batches; anchors come from
[`../stage2-ai-preprocessing/anchors.md`](../stage2-ai-preprocessing/anchors.md).

The structural blind spot of stage 1 applies unchanged: a capacity check written outside an `if`
condition is in no `if` CSV (the extension rows cover the comparison and call forms).
