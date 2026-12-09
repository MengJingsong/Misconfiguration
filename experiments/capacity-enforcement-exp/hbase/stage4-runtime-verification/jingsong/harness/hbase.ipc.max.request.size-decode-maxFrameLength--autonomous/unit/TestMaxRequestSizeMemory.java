/*
 * Stage-4 probe, order 48: hbase.ipc.max.request.size-decode-maxFrameLength--autonomous, unit tier B2 as amended
 * (A1-A4). Not upstream code. One @Test that runs the cases in a fixed order; every reading is printed as one "O48-..."
 * line or written to $O48_OUT/case-<idx>.csv; the frozen bands are applied by analyze_unit.py, not by assertions.
 *
 * Per case (B2a steps 1-6): a fresh NettyRpcServer (hosting TestProtobufRpcServiceImpl.SERVICE, FifoRpcScheduler(conf, 1))
 * with hbase.ipc.max.request.size = L and hbase.netty.rpcserver.allocator = MeteredPooledAllocator (a private pooled
 * direct allocator, one instance per server); a sampler records pinned() and used() every 20 ms; after 1.5 s the
 * SlowFrameSender opens K connections, declares F, sends F - 1 MiB, holds `hold` s, closes; 3 s later the server metrics
 * are read and the server is stopped. Cases (run): KA allocator known-answer check; W (discarded warm-up) L=32 MiB
 * F=8 MiB K=1 hold 3; the grid L in {32, 128, 1024} MiB x F in {24, 48, 96, 160} MiB, K=4, hold 10; the boundary pair
 * L=32 MiB, F=33554432 and F=33554433, K=1, hold 10. O48_MODE=instcheck: KA, W, then L=32 MiB with F=24 MiB and
 * F=48 MiB, K=1, hold 3.
 */
package org.apache.hadoop.hbase.ipc;

import java.io.BufferedWriter;
import java.io.FileWriter;
import java.lang.reflect.Field;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.net.InetSocketAddress;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.apache.hbase.thirdparty.com.google.common.collect.Lists;
import org.apache.hbase.thirdparty.io.netty.buffer.ByteBuf;

@Tag(RPCTests.TAG)
@Tag(MediumTests.TAG)
public class TestMaxRequestSizeMemory {

  static final long MIB = 1L << 20;
  static final String P = "O48-";
  static final String OUT = System.getenv().getOrDefault("O48_OUT", "target/o48");

  static long ctr(RpcServer s, String field) {
    try {
      Object src = s.metrics.getMetricsSource();
      for (Class<?> c = src.getClass(); c != null; c = c.getSuperclass()) {
        try {
          Field f = c.getDeclaredField(field);
          f.setAccessible(true);
          Object m = f.get(src);
          return (Long) m.getClass().getMethod("value").invoke(m);
        } catch (NoSuchFieldException e) {
          // next superclass
        }
      }
    } catch (Throwable t) {
      System.out.println(P + "METRICERR " + field + " " + t);
    }
    return -1;
  }

  /** Allocator known-answer check (A2): deltas of pinned() and used() for buffers of known size. */
  static void knownAnswer() {
    MeteredPooledAllocator a = new MeteredPooledAllocator();
    long p0 = a.pinned(), u0 = a.used();
    ByteBuf small = a.directBuffer(2048);
    long p1 = a.pinned(), u1 = a.used();
    ByteBuf huge = a.directBuffer((int) (24 * MIB));
    long p2 = a.pinned(), u2 = a.used();
    huge.release();
    long p3 = a.pinned(), u3 = a.used();
    small.release();
    long p4 = a.pinned(), u4 = a.used();
    System.out.println(P + "KA chunkSize=" + a.metric().chunkSize() + " directArenas=" + a.metric().numDirectArenas()
      + " p0=" + p0 + " u0=" + u0 + " small2048:p=" + (p1 - p0) + ",u=" + (u1 - u0) + " huge24MiB:p=" + (p2 - p1)
      + ",u=" + (u2 - u1) + " afterHugeRelease:p=" + (p3 - p0) + ",u=" + (u3 - u0) + " afterAllRelease:p=" + (p4 - p0)
      + ",u=" + (u4 - u0) + " isDirect=" + huge.isDirect());
  }

  static void runCase(int idx, String tag, long L, long F, int K, int hold) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setInt(RpcServer.MAX_REQUEST_SIZE, (int) L);
    conf.set(NettyRpcServer.HBASE_NETTY_ALLOCATOR_KEY, MeteredPooledAllocator.class.getName());
    conf.setInt("hbase.netty.worker.count", 8); // A2: bounds the event-loop threads each fresh server leaks
    MeteredPooledAllocator before = MeteredPooledAllocator.INSTANCE;
    RpcServer s = RpcServerFactory.createRpcServer(null, "o48-" + idx,
      Lists.newArrayList(new RpcServer.BlockingServiceAndInterface(TestProtobufRpcServiceImpl.SERVICE, null)),
      new InetSocketAddress("localhost", 0), conf, new FifoRpcScheduler(conf, 1));
    s.start();
    final MeteredPooledAllocator a = MeteredPooledAllocator.INSTANCE;
    InetSocketAddress addr = s.getListenerAddress();
    System.out.println(P + "SERVER idx=" + idx + " class=" + s.getClass().getSimpleName() + " netty="
      + (s instanceof NettyRpcServer) + " freshAllocator=" + (a != before) + " maxRequestSize=" + s.maxRequestSize
      + " port=" + addr.getPort());
    AtomicBoolean stop = new AtomicBoolean();
    final String csv = OUT + "/case-" + idx + ".csv";
    Thread sampler = new Thread(() -> {
      try (BufferedWriter w = new BufferedWriter(new FileWriter(csv))) {
        w.write("ms,pinned,used\n");
        while (!stop.get()) {
          w.write(System.currentTimeMillis() + "," + a.pinned() + "," + a.used() + "\n");
          Thread.sleep(20);
        }
        w.write(System.currentTimeMillis() + "," + a.pinned() + "," + a.used() + "\n");
      } catch (Exception e) {
        System.out.println(P + "SAMPLERERR " + e);
      }
    }, "o48-sampler");
    sampler.start();
    Thread.sleep(1500);
    long rtb0 = ctr(s, "exceptionRequestTooBig"), rb0 = ctr(s, "receivedBytes");
    long t0 = System.currentTimeMillis();
    System.out.println(P + "CASE idx=" + idx + " tag=" + tag + " L=" + L + " F=" + F + " K=" + K + " hold=" + hold
      + " t_connect=" + t0 + " requestTooBig0=" + rtb0 + " receivedBytes0=" + rb0);
    SlowFrameSender.runAll(addr.getHostString(), addr.getPort(), "TestProtobufRpcProto", F, K, hold, 200, MIB);
    long t1 = System.currentTimeMillis();
    Thread.sleep(3000);
    long rtb1 = ctr(s, "exceptionRequestTooBig"), rb1 = ctr(s, "receivedBytes");
    System.out.println(P + "END idx=" + idx + " t_sender_done=" + t1 + " requestTooBig1=" + rtb1 + " receivedBytes1="
      + rb1 + " dRequestTooBig=" + (rtb1 - rtb0) + " dReceivedBytes=" + (rb1 - rb0));
    s.stop();
    Thread.sleep(1000);
    stop.set(true);
    sampler.join();
    System.out.println(P + "STOPPED idx=" + idx + " t=" + System.currentTimeMillis() + " pinned=" + a.pinned()
      + " used=" + a.used());
  }

  @Test
  public void testMaxRequestSizeMemory() throws Exception {
    new java.io.File(OUT).mkdirs();
    String mode = System.getenv().getOrDefault("O48_MODE", "run");
    StringBuilder gc = new StringBuilder();
    for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) {
      gc.append(b.getName()).append(';');
    }
    System.out.println(P + "JVM mode=" + mode + " maxHeap=" + Runtime.getRuntime().maxMemory() + " maxDirect="
      + sun.misc.VM.maxDirectMemory() + " gc=" + gc + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments());
    knownAnswer();
    List<Object[]> cases = new ArrayList<>();
    cases.add(new Object[] { "W", 32 * MIB, 8 * MIB, 1, 3 });
    if (mode.equals("instcheck")) {
      cases.add(new Object[] { "IC-acc", 32 * MIB, 24 * MIB, 1, 3 });
      cases.add(new Object[] { "IC-rej", 32 * MIB, 48 * MIB, 1, 3 });
    } else {
      for (long L : new long[] { 32 * MIB, 128 * MIB, 1024 * MIB }) {
        for (long F : new long[] { 24 * MIB, 48 * MIB, 96 * MIB, 160 * MIB }) {
          cases.add(new Object[] { "G", L, F, 4, 10 });
        }
      }
      cases.add(new Object[] { "B-eq", 32 * MIB, 33554432L, 1, 10 });
      cases.add(new Object[] { "B-plus1", 32 * MIB, 33554433L, 1, 10 });
    }
    int idx = 0;
    for (Object[] c : cases) {
      runCase(idx++, (String) c[0], (Long) c[1], (Long) c[2], (Integer) c[3], (Integer) c[4]);
      Thread.sleep(1000);
    }
    System.out.println(P + "DONE cases=" + idx);
  }
}
