/*
 * Stage-4 harness, case hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous (o13).
 * B2a of the case file, as amended A2 (2026-12-08): the filed recording wrapper (ROUNDS / ROWS, INCLUDEd rows only) plus
 * SKIPS, which attributes every SKIP the real checker returns. A shadow SimpleRequestController.RequestHeapSizeChecker with
 * the same limit is fed exactly the inputs the real one gets (canTakeOperation, then notifyFinal with the combined code,
 * reset on reset), so its answer is the per-request heap checker's own decision: heapSkip = SKIP where the shadow said SKIP
 * (the disallow arm of SimpleRequestController.java:514-517), otherSkip = SKIP for another reason (task-count race).
 * The wrapper only observes: it returns the inner code unchanged. Not upstream code; runs from a per-case source copy only.
 */
package org.apache.hadoop.hbase.client;

import java.io.InterruptedIOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HRegionLocation;
import org.apache.hadoop.hbase.ServerName;

public class RecordingRequestController extends SimpleRequestController {
  /** one map per submit round: server -> sum of Mutation.heapSize() of INCLUDEd rows */
  public static final List<Map<ServerName, Long>> ROUNDS = Collections.synchronizedList(new ArrayList<>());
  public static final List<Map<ServerName, Integer>> ROWS = Collections.synchronizedList(new ArrayList<>());
  /** A2: one map per submit round: server -> {heapSkip, otherSkip} */
  public static final List<Map<ServerName, long[]>> SKIPS = Collections.synchronizedList(new ArrayList<>());

  private final long limit;

  public RecordingRequestController(Configuration conf) {
    super(conf);
    this.limit = conf.getLong(HBASE_CLIENT_MAX_PERREQUEST_HEAPSIZE, DEFAULT_HBASE_CLIENT_MAX_PERREQUEST_HEAPSIZE);
  }

  public static void clear() {
    ROUNDS.clear();
    ROWS.clear();
    SKIPS.clear();
  }

  @Override
  public Checker newChecker() {
    final Checker inner = super.newChecker();
    final RequestHeapSizeChecker shadow = new RequestHeapSizeChecker(limit);
    final Map<ServerName, Long> bytes = new HashMap<>();
    final Map<ServerName, Integer> rows = new HashMap<>();
    final Map<ServerName, long[]> skips = new HashMap<>();
    ROUNDS.add(bytes);
    ROWS.add(rows);
    SKIPS.add(skips);
    return new Checker() {
      @Override
      public ReturnCode canTakeRow(HRegionLocation loc, Row row) {
        long h = (row instanceof Mutation) ? ((Mutation) row).heapSize() : 0;
        ReturnCode own = shadow.canTakeOperation(loc, h);
        ReturnCode c = inner.canTakeRow(loc, row);
        shadow.notifyFinal(c, loc, h);
        if (c == ReturnCode.INCLUDE) {
          bytes.merge(loc.getServerName(), h, Long::sum);
          rows.merge(loc.getServerName(), 1, Integer::sum);
        } else if (c == ReturnCode.SKIP) {
          skips.computeIfAbsent(loc.getServerName(), k -> new long[2])[own == ReturnCode.SKIP ? 0 : 1]++;
        }
        return c;
      }

      @Override
      public void reset() throws InterruptedIOException {
        inner.reset();
        shadow.reset();
      }
    };
  }
}
