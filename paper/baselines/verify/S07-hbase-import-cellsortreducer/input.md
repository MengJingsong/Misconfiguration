# S07-hbase input — BL1 claim to screen (hbase; DESIGN §9 Amendment 12 (b): stage 1 only)

Kit B (BL1-b, the code-paths prompt; ruled with the holder rule).

## Claim B002 (hbase-b2-01)

- constraint: (none named)
- location: hbase-mapreduce/.../mapreduce/Import.java:860; hbase-mapreduce/src/main/java/org/apache/hadoop/hbase/mapreduce/CellSortReducer.java:44; Import.java:891-893; Import.java:838

Claim text, as the analysis wrote it:

> **1. Bulk-load sort reducer keeps a whole row in memory (MapReduce reducer task)** - **Path:** `Import` with `-Dimport.bulk.output=...` (and without `import.bulk.hasLargeResult=true`) → `job.setReducerClass(CellSortReducer.class)` at `hbase-mapreduce/.../mapreduce/Import.java:860` → `CellSortReducer.reduce()`. `HFileOutputFormat2.configureIncrementalLoad` also selects this reducer for jobs whose map output is `Cell`. - **Memory held:** `hbase-mapreduce/src/main/java/org/apache/hadoop/hbase/mapreduce/CellSortReducer.java:44`. Every cell in the row is deep-cloned into the `TreeSet` created at line 41, with no size check, before anything is written out. A very wide row means OOM. - `Import.java:891-893` warns about exactly this and offers `-Dimport.bulk.hasLargeResult=true`, which switches to `CellReducer` (`Import.java:838`) and lets the framework do the sort instead.

Adjudicator a1 ruled P with this evidence:

> Import with bulk output sets CellSortReducer (Import.java:860; also HFileOutputFormat2.java:684) -> CellSortReducer.reduce deep-clones every cell of a row into the TreeSet (CellSortReducer.java:41-44) with no size limit, so a wide row grows reducer heap unbounded.

Adjudicator a2 ruled P with this evidence:

> Import bulk output (Import.java:860) -> CellSortReducer.reduce deep-clones every cell of a row into the TreeSet (CellSortReducer.java:41-44) with no size check; a wide row exhausts the reducer heap at shipped defaults (Import.java:891-893 warns).
