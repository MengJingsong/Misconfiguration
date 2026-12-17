# BL2a — off-the-shelf static analysis: result

CodeQL 2.27.0 `java-security-and-quality.qls` on the stage-1 databases; SpotBugs 4.10.5 default detectors on the official binary releases (Amendment 2). Candidates: alerts within 5 lines of a line an R case file cites (Amendment 5). Two blind adjudicators per system ruled every candidate (`prompts/BL2A-BRIEF.md`, Amendment 8); they agreed on every candidate, so no third adjudicator was needed. Details per rule: [`bl2a/summary.md`](bl2a/summary.md).

| System | CodeQL alerts | SpotBugs alerts | Candidates | Distinct rules among candidates | R groups with a candidate | Confirmed (C) by both | R rows matched |
|---|---|---|---|---|---|---|---|
| cassandra | 6,843 | 2,700 | 509 | 41 | 51/51 | 0 (agreement 509/509) | 0/55 |
| hadoop | 25,313 | 13,707 | 136 | 31 | 17/17 | 0 (agreement 136/136) | 0/19 |
| hbase | 24,779 | 8,024 | 57 | 14 | 11/11 | 0 (agreement 57/57) | 0/11 |
| pooled | 56,935 | 24,431 | 702 | | | 0 | 0/85 |

Every R group has at least one alert near its code, but no alert describes the held memory or the constraint it bypasses: the candidates are style, encapsulation, thread-safety, logging and exception rules, plus a few integer-overflow, resource-leak and ignored-return alerts at the right line about a different problem. The nearest misses the adjudicators named: `SpillRecord.java:80` resource leak (Hadoop B10), `CommitLogReplayer.java:518` ignored `offer()` result (Cassandra B8/R23/B15), `ValidationManager.java:62` cast (Cassandra C7), `DfsClientConf.java:237` overflow (Hadoop B9).
