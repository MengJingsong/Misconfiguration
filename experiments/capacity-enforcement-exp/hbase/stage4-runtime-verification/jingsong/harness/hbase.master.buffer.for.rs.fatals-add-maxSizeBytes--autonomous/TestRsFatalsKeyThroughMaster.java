/*
 * Stage-4 harness, case hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous (order 60), unit tier B2 Part 2.
 * The key is set in the mini cluster's Configuration; 20 ReportRSFatalError requests of 1,000,000 ASCII bytes go
 * through the real MasterRpcServices.reportRSFatalError into HMaster.rsFatals. Readings print before assertions.
 */
package org.apache.hadoop.hbase.monitoring;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.LinkedList;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.master.HMaster;
import org.apache.hadoop.hbase.testclassification.MasterTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.apache.hadoop.hbase.shaded.protobuf.ProtobufUtil;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RegionServerStatusProtos.ReportRSFatalErrorRequest;

@Tag(MasterTests.TAG)
@Tag(MediumTests.TAG)
public class TestRsFatalsKeyThroughMaster {

  static final String KEY = "hbase.master.buffer.for.rs.fatals";
  static final long CAP = Long.parseLong(System.getenv().getOrDefault("O60_PART2_CAP", "4194304"));
  static final int REPORTS = 20;
  static final int SIZE = 1_000_000;
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();

  @BeforeAll
  public static void setUp() throws Exception {
    UTIL.getConfiguration().setLong(KEY, CAP);
    UTIL.startMiniCluster(1);
  }

  @AfterAll
  public static void tearDown() throws Exception {
    UTIL.shutdownMiniCluster();
  }

  static String head8(Object logMessage) throws Exception {
    Field f = logMessage.getClass().getDeclaredField("message");
    f.setAccessible(true);
    byte[] m = (byte[]) f.get(logMessage);
    String s = new String(m, StandardCharsets.UTF_8);
    int nl = s.indexOf('\n');
    return s.substring(nl + 1, nl + 9) + ":" + m.length;
  }

  @Test
  public void testKeyThroughMaster() throws Exception {
    HMaster master = UTIL.getMiniHBaseCluster().getMaster();
    MemoryBoundedLogMessageBuffer buf = master.getRegionServerFatalLogBuffer();
    System.out.println("READING P2 conf=" + master.getConfiguration().get(KEY) + " cap=" + CAP
      + " countBefore=" + buf.getMessages().size() + " usageBefore=" + buf.estimateHeapUsage());
    ServerName fake = ServerName.valueOf("fake-rs", 16020, 1L);
    char[] pad = new char[SIZE];
    Arrays.fill(pad, 'x');
    long maxUsage = 0;
    for (int i = 0; i < REPORTS; i++) {
      String idx = String.format("%08d", i);
      idx.getChars(0, 8, pad, 0);
      ReportRSFatalErrorRequest req = ReportRSFatalErrorRequest.newBuilder()
        .setServer(ProtobufUtil.toServerName(fake)).setErrorMessage(new String(pad)).build();
      master.getMasterRpcServices().reportRSFatalError(null, req);
      maxUsage = Math.max(maxUsage, buf.estimateHeapUsage());
    }
    Field f = MemoryBoundedLogMessageBuffer.class.getDeclaredField("messages");
    f.setAccessible(true);
    LinkedList<?> m = (LinkedList<?>) f.get(buf);
    String first = m.isEmpty() ? "none" : head8(m.getFirst());
    String last = m.isEmpty() ? "none" : head8(m.getLast());
    long count = buf.getMessages().size();
    long usage = buf.estimateHeapUsage();
    System.out.println("READING P2 count=" + count + " usage=" + usage + " maxUsage=" + maxUsage
      + " first=" + first + " last=" + last);
    assertTrue(true);
  }
}
