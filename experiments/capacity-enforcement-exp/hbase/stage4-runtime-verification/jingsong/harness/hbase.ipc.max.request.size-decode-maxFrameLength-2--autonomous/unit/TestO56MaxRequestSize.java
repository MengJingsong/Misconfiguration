/*
 * Stage-4 probe, order 56 (hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous), unit tier B2.
 * Appendix B of the case file as filed, with amendment A2 (2026-12-08, before any reading): a unique server name per
 * limit ("o56-<MiB>"), an allocator known-answer line ("O56 KA"), an "O56 LIMITS" line, an "O56 SERVER" line per server
 * and an "O56 ARM-START" marker per arm, so the analysis can attribute each WARN line to its arm. Nothing else changed.
 */
package org.apache.hadoop.hbase.ipc;

import java.io.ByteArrayOutputStream;
import java.lang.management.ManagementFactory;
import java.net.InetSocketAddress;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.apache.hbase.thirdparty.com.google.common.collect.Lists;
import org.apache.hbase.thirdparty.io.netty.buffer.ByteBufAllocatorMetric;
import org.apache.hbase.thirdparty.io.netty.buffer.UnpooledByteBufAllocator;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.EchoRequestProto;

@Tag(RPCTests.TAG)
@Tag(MediumTests.TAG)
public class TestO56MaxRequestSize {
  private static final Logger LOG = LoggerFactory.getLogger(TestO56MaxRequestSize.class);
  private static final int MIB = 1024 * 1024;
  private static final ByteBufAllocatorMetric MET = UnpooledByteBufAllocator.DEFAULT.metric();
  private static final boolean SIMPLE = "simple".equals(System.getProperty("o56.impl"));
  private static volatile long peak;

  private static long used() {
    if (SIMPLE) { System.gc(); return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed(); }
    return MET.usedHeapMemory() + MET.usedDirectMemory();
  }

  private static long settle() throws InterruptedException { // unchanged for 1 s, max 30 s
    long last = used(); int stable = 0;
    for (int i = 0; i < 300 && stable < 10; i++) {
      Thread.sleep(100); long u = used(); stable = (u == last) ? stable + 1 : 0; last = u;
    }
    return last;
  }

  private RpcServer start(int limit) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setInt(RpcServer.MAX_REQUEST_SIZE, limit);
    conf.set(NettyRpcServer.HBASE_NETTY_ALLOCATOR_KEY, "unpooled");
    conf.setBoolean("hbase.netty.nativetransport", false);
    conf.set("hbase.rpc.server.impl",
      SIMPLE ? SimpleRpcServer.class.getName() : NettyRpcServer.class.getName());
    RpcServer s = RpcServerFactory.createRpcServer(null, "o56-" + (limit / MIB),
      Lists.newArrayList(new RpcServer.BlockingServiceAndInterface(TestProtobufRpcServiceImpl.SERVICE, null)),
      new InetSocketAddress("localhost", 0), conf, new FifoRpcScheduler(conf, 1), !SIMPLE);
    s.start();
    LOG.info("O56 SERVER limit={} name=o56-{} class={} maxRequestSize={} port={}", limit, limit / MIB,
      s.getClass().getSimpleName(), s.maxRequestSize, s.getListenerAddress().getPort());
    return s;
  }

  private void arm(int port, int lim, String name, long L, long B, byte[] param, int k) throws Exception {
    long base = settle(); peak = base;
    LOG.info("O56 ARM-START limit={} arm={} L={} B={} k={} base={} t_ms={}", lim, name, L, B, k, base,
      System.currentTimeMillis());
    O56StallSender[] cs = new O56StallSender[k];
    for (int i = 0; i < k; i++)
      cs[i] = new O56StallSender("localhost", port, "TestProtobufRpcProto", "echo", L, B, param);
    Thread.sleep(2000);
    long st = settle();
    LOG.info("O56 RESULT impl={} limit={} arm={} L={} B={} k={} delta_stable={} delta_peak={} response={} written={}",
      SIMPLE ? "simple" : "netty", lim, name, L, B, k, st - base, peak - base, cs[0].response(), cs[0].written());
    for (O56StallSender c : cs) c.close();
    long after = settle();
    LOG.info("O56 RELEASE limit={} arm={} delta_after_close={}", lim, name, after - base);
  }

  @Test
  public void testRequestBufferFollowsLimit() throws Exception {
    Thread sampler = new Thread(() -> {
      while (true) { long u = SIMPLE ? 0 : used(); if (u > peak) peak = u;
        try { Thread.sleep(1); } catch (InterruptedException e) { return; } }
    });
    sampler.setDaemon(true); sampler.start();
    LOG.info("O56 LIMITS o56.limits={} o56.impl={}", System.getProperty("o56.limits"), System.getProperty("o56.impl"));
    { // instrument known-answer (A2): a 1 MiB direct buffer from the server's allocator moves used() by exactly 1 MiB
      long u0 = used();
      org.apache.hbase.thirdparty.io.netty.buffer.ByteBuf kb = UnpooledByteBufAllocator.DEFAULT.directBuffer(MIB);
      long u1 = used();
      kb.release();
      long u2 = used();
      LOG.info("O56 KA alloc_delta={} release_delta={} expected={}", u1 - u0, u2 - u0, MIB);
    }
    ByteArrayOutputStream p = new ByteArrayOutputStream();
    EchoRequestProto.newBuilder().setMessage("o56").build().writeDelimitedTo(p);
    byte[] echo = p.toByteArray();
    for (String m : System.getProperty("o56.limits", "4,16,64").split(",")) {
      int lim = Integer.parseInt(m.trim()) * MIB;
      RpcServer s = start(lim);
      int port = s.getListenerAddress().getPort();
      try {
        arm(port, lim, "warmup", lim + 1L, 64 * 1024, null, 1);
        arm(port, lim, "S-under", lim, lim - 1L, null, 1);
        arm(port, lim, "S-over", lim + 1L, lim, null, 1);
        arm(port, lim, "F-eq", lim, lim, echo, 1);
        arm(port, lim, "F-over", lim + 1L, lim + 1L, echo, 1);
        arm(port, lim, "K4", lim, lim - 1L, null, 4);
        if (SIMPLE) arm(port, lim, "S-under-small-B", lim, 1024, null, 1);
      } finally {
        s.stop();
      }
    }
    LOG.info("O56 DONE");
  }
}
