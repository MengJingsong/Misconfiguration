/**
 * HBase-specific predicates for the `capacity-enforcement-exp` query pipeline.
 *
 * The system-agnostic comparison predicates (`isNumeric`, `opClass`,
 * `isCandidateComparison`, `operandName`) live in `common/lib/IfCheckCore.qll`
 * and are re-exported from here, so queries keep a single `import ifcheck.IfCheck`.
 * This file adds what depends on HBase's layout, the counterpart of
 * `hadoop/ifcheck/IfCheck.qll`.
 *
 * Paths are relative to the database's source root, which is a copy of
 * `systems/hbase/source/` (apache/hbase @ rel/2.6.7), so they map 1:1 onto that tree.
 *
 * See ../queries/capacity-enforcement-exp/README.md for the HBase specifics and
 * ../../cassandra/queries/capacity-enforcement-exp/README.md for the pipeline itself.
 */

import java
import common.lib.IfCheckCore

/**
 * Stage-1 scope for HBase: hand-written main source (`<module>/src/main/java/`) of the
 * modules that run in the default deployment (Master, RegionServer, the client library
 * and what they load): hbase-common, hbase-client, hbase-server, hbase-procedure,
 * hbase-zookeeper, hbase-replication, hbase-http, hbase-asyncfs, hbase-hadoop-compat,
 * hbase-hadoop2-compat, hbase-metrics, hbase-metrics-api, hbase-logging,
 * hbase-protocol, hbase-protocol-shaded, hbase-rsgroup.
 *
 * Excludes tests (`src/test/`), code generated during the build (under `target/`,
 * e.g. protobuf and Jamon classes), and the optional daemons and tools: hbase-rest and
 * hbase-thrift (optional gateways, out of scope, owner 2026-12-07, as Hadoop's NFS
 * gateway), hbase-mapreduce (offline MapReduce tools), hbase-backup (feature off by
 * default), hbase-hbtop, hbase-examples, hbase-endpoint (optional coprocessors),
 * hbase-compression/* (optional codecs; default compression is NONE),
 * hbase-external-blockcache, hbase-extensions, hbase-it, hbase-testing-util,
 * hbase-archetypes. Decided 2026-12-07.
 */
predicate inMainSource(File f) {
  exists(string p, string m | p = f.getRelativePath() and m = p.regexpCapture("([^/]+)/src/main/java/.*", 1) |
    m =
      [
        "hbase-common", "hbase-client", "hbase-server", "hbase-procedure", "hbase-zookeeper",
        "hbase-replication", "hbase-http", "hbase-asyncfs", "hbase-hadoop-compat",
        "hbase-hadoop2-compat", "hbase-metrics", "hbase-metrics-api", "hbase-logging",
        "hbase-protocol", "hbase-protocol-shaded", "hbase-rsgroup"
      ] and
    not p.matches("%/target/%")
  )
}

/**
 * The Maven module directory of `f`: its path up to `/src/main/java/`, e.g.
 * `hbase-server`. First batching key; `pkgDir` subdivides within a module.
 */
string mavenModule(File f) { result = f.getRelativePath().regexpCapture("(.*)/src/main/java/.*", 1) }

/**
 * The package directory of `f` relative to `org/apache/hadoop/hbase`, e.g.
 * `regionserver`, `ipc`, `io/hfile`. Files directly under `org/apache/hadoop/hbase`
 * yield `(root)`; files outside it (e.g. `com/google/protobuf`) use their full
 * package directory.
 */
string pkgDir(File f) {
  exists(string inSrc, string rest |
    inSrc = f.getRelativePath().regexpCapture(".*/src/main/java/(.*)", 1) and
    (
      if inSrc.matches("org/apache/hadoop/hbase/%")
      then rest = inSrc.suffix("org/apache/hadoop/hbase/".length())
      else rest = inSrc
    )
  |
    if rest.matches("%/%")
    then result = rest.regexpCapture("(.*)/[^/]*", 1)
    else result = "(root)"
  )
}
