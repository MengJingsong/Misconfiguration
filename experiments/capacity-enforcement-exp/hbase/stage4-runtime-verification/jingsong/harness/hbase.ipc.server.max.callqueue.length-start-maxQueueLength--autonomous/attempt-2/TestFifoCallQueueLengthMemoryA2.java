/*
 * Stage-4 probe, order 45, ATTEMPT 2 (stage 4-R design attempt-2-design.md, written 2026-12-08 before any attempt-2
 * reading): hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous. Not upstream code.
 * Derived from attempt 1's supplementary probe TestFifoCallQueueLengthMemoryDirect. The deciding request-memory reading
 * is HEAP + NETTY DIRECT together (attempt-1 defect D1: the frames sit in the pooled direct arena even with
 * hbase.netty.rpcserver.allocator=heap):
 *   heldAllB = [live-histogram Total(HOLD) - Total(BASE)] + [usedDirectMemory(HOLD) - usedDirectMemory(BASE)] of the
 *              server channel allocator's pool (HeapByteBufAllocator.DEFAULT -> its PooledByteBufAllocator delegate,
 *              whose direct arenas serve the socket reads, ioBuffer()). Heap-pool chunks are byte[] and are in Total.
 * Recorded only: heap-pool chunk/run bytes, direct-pool run bytes, the delegate's pinnedDirectMemory(), the global
 * Netty PlatformDependent.usedDirectMemory() (client + server), [B, [C, callQueueSizeInBytes, the server counter.
 * One ordered @Test so the arms run in a fixed order.
 *
 * In-JVM NettyRpcServer (hbase.netty.rpcserver.allocator=heap) hosting TestProtobufRpcServiceImpl.SERVICE with a
 * FifoRpcScheduler(conf, H=2), and an in-JVM NettyRpcClient with the async stub (B2c). Per arm:
 *   1. two pause(20 s) calls occupy both handlers (wait until getActiveRpcHandlerCount() == 2);
 *   2. BASE: pool metrics, then live-heap histogram (jcmd GC.class_histogram, after runFinalization + GC x2);
 *   3. flood: N async echo calls sharing ONE EchoRequestProto whose message is 1,048,576 ASCII chars;
 *   4. HOLD (flood sent + 3 s): counts (scheduler queueSize, executor queue, active, callQueueSizeInBytes, client
 *      callbacks by class, server exceptions.callQueueTooBig), pool metrics, live-heap histogram;
 *      the counts are read again after the histogram (the pauses must still be running);
 *   5. wait for every callback (<= 120 s), REL histogram + pool (recorded only), stop client, server and scheduler.
 * Run arms (O45_MODE=run, N = 150): W (discarded warm-up, L = 10), then L = 4, default (key unset -> 2 x 10 = 20), 100,
 * C1 (L = 100000, cap not binding), C2 (L = 100000 + hbase.ipc.server.max.callqueue.size = 32 MiB, positive control),
 * Z (L = 0: start() must throw IllegalArgumentException).
 * Instcheck arms (O45_MODE=instcheck, pre-freeze, smaller N): W (L=10, N=20), L = 4 (N=30), default (N=30),
 * C1 (L=100000, N=40), C2 (L=100000, byte cap 8 MiB, N=30), Z.
 * Every reading is printed as one "O45-..." line; the frozen bands are applied by analyze.py, not by assertions.
 */
package org.apache.hadoop.hbase.ipc;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.net.InetSocketAddress;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.Server;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.apache.hadoop.ipc.RemoteException;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.apache.hbase.thirdparty.io.netty.buffer.PoolArenaMetric;
import org.apache.hbase.thirdparty.io.netty.buffer.PoolChunkListMetric;
import org.apache.hbase.thirdparty.io.netty.buffer.PoolChunkMetric;
import org.apache.hbase.thirdparty.io.netty.buffer.PooledByteBufAllocator;
import org.apache.hbase.thirdparty.io.netty.buffer.PooledByteBufAllocatorMetric;

import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.EchoRequestProto;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.PauseRequestProto;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestRpcServiceProtos.TestProtobufRpcProto.Interface;

@Tag(RPCTests.TAG)
@Tag(MediumTests.TAG)
public class TestFifoCallQueueLengthMemoryA2 {

  static final int MIB = 1 << 20;
  static final int H = 2;
  static final int PAUSE_MS = 20000;
  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";
  static final String P = "O45-";
  /** One shared request (B2c step 4): the client keeps one copy only. Built before the warm-up arm. */
  static EchoRequestProto REQ;

  static long pid() {
    return Long.parseLong(ManagementFactory.getRuntimeMXBean().getName().split("@")[0]);
  }

  /** Live-heap histogram of this JVM after finalization + GC: {Total bytes, [B bytes, [C bytes}. */
  static long[] histo(String label) throws Exception {
    for (int i = 0; i < 2; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    Process p =
      new ProcessBuilder(JCMD, Long.toString(pid()), "GC.class_histogram").redirectErrorStream(true).start();
    long total = -1, bytesB = -1, charsC = -1;
    try (BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream()))) {
      String line;
      while ((line = r.readLine()) != null) {
        String[] f = line.trim().split("\\s+");
        if (f.length == 3 && f[0].equals("Total")) {
          total = Long.parseLong(f[2]);
        } else if (f.length == 4 && f[3].equals("[B")) {
          bytesB = Long.parseLong(f[2]);
        } else if (f.length == 4 && f[3].equals("[C")) {
          charsC = Long.parseLong(f[2]);
        }
      }
    }
    p.waitFor(60, TimeUnit.SECONDS);
    System.out.println(P + "HISTO label=" + label + " total=" + total + " bytesB=" + bytesB + " charsC=" + charsC);
    return new long[] { total, bytesB, charsC };
  }

  /** Netty heap pool of HeapByteBufAllocator.DEFAULT: {chunk bytes in use, bytes of allocated runs, chunk size}. */
  static long[] pool() {
    try {
      Field f = HeapByteBufAllocator.class.getDeclaredField("delegate");
      f.setAccessible(true);
      PooledByteBufAllocator d = (PooledByteBufAllocator) f.get(HeapByteBufAllocator.DEFAULT);
      PooledByteBufAllocatorMetric m = d.metric();
      long runs = 0, druns = 0;
      for (PoolArenaMetric a : m.heapArenas()) {
        for (PoolChunkListMetric l : a.chunkLists()) {
          for (PoolChunkMetric c : l) {
            runs += (long) c.chunkSize() - c.freeBytes();
          }
        }
      }
      for (PoolArenaMetric a : m.directArenas()) {
        for (PoolChunkListMetric l : a.chunkLists()) {
          for (PoolChunkMetric c : l) {
            druns += (long) c.chunkSize() - c.freeBytes();
          }
        }
      }
      long pinned = d.pinnedDirectMemory();
      long global = org.apache.hbase.thirdparty.io.netty.util.internal.PlatformDependent.usedDirectMemory();
      return new long[] { m.usedHeapMemory(), runs, m.chunkSize(), m.usedDirectMemory(), druns, pinned, global, 1 };
    } catch (Throwable t) {
      System.out.println(P + "POOLERR " + t);
      return new long[] { -1, -1, -1, -1, -1, -1, -1, 0 };
    }
  }

  static long serverTooBig(RpcServer s) {
    try {
      Object src = s.metrics.getMetricsSource();
      for (Class<?> c = src.getClass(); c != null; c = c.getSuperclass()) {
        try {
          Field f = c.getDeclaredField("exceptionsCallQueueTooBig");
          f.setAccessible(true);
          Object ctr = f.get(src);
          return (Long) ctr.getClass().getMethod("value").invoke(ctr);
        } catch (NoSuchFieldException e) {
          // next superclass
        }
      }
    } catch (Throwable t) {
      System.out.println(P + "METRICERR " + t);
    }
    return -1;
  }

  static String allocatorClass(RpcServer s) {
    try {
      Field f = NettyRpcServer.class.getDeclaredField("channelAllocator");
      f.setAccessible(true);
      return f.get(s).getClass().getName();
    } catch (Throwable t) {
      return "ERR:" + t;
    }
  }

  /**
   * Client-side classification of one failed call: tooBigLen = CallQueueTooBigException from the length check
   * (message "too many items queued"), tooBigBytes = from the byte check ("max.callqueue.size too small"), other.
   */
  static String classify(Throwable e) {
    for (Throwable t = e; t != null; t = t.getCause()) {
      String cls = t.getClass().getName();
      if (t instanceof RemoteException) {
        cls = ((RemoteException) t).getClassName();
      }
      String m = String.valueOf(t.getMessage());
      if (cls.endsWith(".CallQueueTooBigException")) {
        if (m.contains("too many items queued")) {
          return "tooBigLen";
        }
        if (m.contains("max.callqueue.size too small")) {
          return "tooBigBytes";
        }
        return "tooBigOther";
      }
      if (t.getCause() == t) {
        break;
      }
    }
    return "other";
  }

  static final class Counts {
    final AtomicInteger ok = new AtomicInteger(), len = new AtomicInteger(), bytes = new AtomicInteger(),
        tbo = new AtomicInteger(), other = new AtomicInteger(), done = new AtomicInteger();
    volatile String firstOther = "", firstLen = "", firstBytes = "";

    String line() {
      return "ok=" + ok.get() + " tooBigLen=" + len.get() + " tooBigBytes=" + bytes.get() + " tooBigOther="
        + tbo.get() + " other=" + other.get() + " done=" + done.get();
    }
  }

  static Server mockServer() {
    Server s = mock(Server.class, withSettings().stubOnly());
    when(s.getServerName()).thenReturn(ServerName.valueOf("localhost", 1, 1));
    when(s.isAborted()).thenReturn(false);
    return s;
  }

  static Configuration conf(int maxLen, long byteCap) {
    Configuration conf = HBaseConfiguration.create();
    conf.set(NettyRpcServer.HBASE_NETTY_ALLOCATOR_KEY, "heap");
    conf.setLong("hbase.ipc.server.max.callqueue.size", byteCap);
    if (maxLen >= 0) {
      conf.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, maxLen);
    }
    return conf;
  }

  /** One arm. maxLen < 0 = key unset (default H x 10). */
  static void arm(String tag, int maxLen, long byteCap, int n) throws Exception {
    String name = maxLen < 0 ? "default" : Integer.toString(maxLen);
    Configuration conf = conf(maxLen, byteCap);
    FifoRpcScheduler sched = new FifoRpcScheduler(conf, H);
    RpcServer server = RpcServerFactory.createRpcServer(mockServer(), "fifoCq",
      new ArrayList<>(Arrays.asList(new RpcServer.BlockingServiceAndInterface(TestProtobufRpcServiceImpl.SERVICE,
        null))),
      new InetSocketAddress("localhost", 0), conf, sched);
    long t0 = System.currentTimeMillis();
    NettyRpcClient client = null;
    try {
      server.start();
      System.out.println(P + "CONF tag=" + tag + " L=" + name + " serverClass=" + server.getClass().getName()
        + " allocator=" + allocatorClass(server) + " maxQueueLength=" + sched.maxQueueLength + " handlers="
        + sched.handlerCount + " maxQueueSizeInBytes=" + server.maxQueueSizeInBytes + " offered=" + n);
      client = new NettyRpcClient(HBaseConfiguration.create());
      Interface stub = TestProtobufRpcServiceImpl.newStub(client, server.getListenerAddress());
      // 1. fill the handlers
      final AtomicInteger pausesDone = new AtomicInteger();
      for (int i = 0; i < H; i++) {
        HBaseRpcController c = new HBaseRpcControllerImpl();
        c.setCallTimeout(120000);
        stub.pause(c, PauseRequestProto.newBuilder().setMs(PAUSE_MS).build(), r -> pausesDone.incrementAndGet());
      }
      long tw = System.currentTimeMillis();
      while (sched.getActiveRpcHandlerCount() < H && System.currentTimeMillis() - tw < 10000) {
        Thread.sleep(20);
      }
      long tPause = System.currentTimeMillis();
      System.out.println(P + "PAUSES tag=" + tag + " L=" + name + " active=" + sched.getActiveRpcHandlerCount()
        + " queueSize=" + sched.queueSize.get() + " waitMs=" + (tPause - tw));
      // 2. baseline
      long tooBig0 = serverTooBig(server);
      long[] pool0 = pool();
      long[] base = histo(tag + "-L" + name + "-base");
      // 3. flood
      final Counts cnt = new Counts();
      long tf = System.currentTimeMillis();
      for (int i = 0; i < n; i++) {
        final HBaseRpcController c = new HBaseRpcControllerImpl();
        c.setCallTimeout(120000);
        stub.echo(c, REQ, r -> {
          if (c.failed()) {
            String k = classify(c.getFailed());
            if (k.equals("tooBigLen")) {
              cnt.len.incrementAndGet();
              if (cnt.firstLen.isEmpty()) {
                cnt.firstLen = String.valueOf(c.getFailed());
              }
            } else if (k.equals("tooBigBytes")) {
              cnt.bytes.incrementAndGet();
              if (cnt.firstBytes.isEmpty()) {
                cnt.firstBytes = String.valueOf(c.getFailed());
              }
            } else if (k.equals("tooBigOther")) {
              cnt.tbo.incrementAndGet();
            } else {
              cnt.other.incrementAndGet();
              if (cnt.firstOther.isEmpty()) {
                cnt.firstOther = String.valueOf(c.getFailed());
              }
            }
          } else if (r != null) {
            cnt.ok.incrementAndGet();
          } else {
            cnt.other.incrementAndGet();
          }
          cnt.done.incrementAndGet();
        });
      }
      long tSent = System.currentTimeMillis();
      // 4. HOLD sample at flood sent + 3 s
      Thread.sleep(Math.max(0, tSent + 3000 - System.currentTimeMillis()));
      int qs = sched.queueSize.get(), eq = sched.getGeneralQueueLength(), act = sched.getActiveRpcHandlerCount();
      long bytes = server.callQueueSizeInBytes.sum();
      String cl = cnt.line();
      long tooBig1 = serverTooBig(server);
      long[] pool1 = pool();
      long[] hold = histo(tag + "-L" + name + "-hold");
      int qs2 = sched.queueSize.get(), act2 = sched.getActiveRpcHandlerCount();
      long tHold = System.currentTimeMillis();
      System.out.println(P + "HOLD tag=" + tag + " L=" + name + " maxQueueLength=" + sched.maxQueueLength
        + " offered=" + n + " queueSize=" + qs + " execQueue=" + eq + " active=" + act + " callQueueBytes=" + bytes
        + " " + cl + " pending=" + (n - cnt.done.get()) + " serverTooBigDelta=" + (tooBig1 - tooBig0)
        + " queueSizeAfterHisto=" + qs2 + " activeAfterHisto=" + act2 + " pausesDone=" + pausesDone.get()
        + " heldTotalB=" + (hold[0] - base[0]) + " heldBytesB=" + (hold[1] - base[1]) + " heldCharsC="
        + (hold[2] - base[2]) + " poolChunkB=" + (pool1[0] - pool0[0]) + " poolRunB=" + (pool1[1] - pool0[1])
        + " poolChunkSize=" + pool1[2] + " dirChunkB=" + (pool1[3] - pool0[3]) + " dirRunB=" + (pool1[4] - pool0[4])
        + " heldAllB=" + (hold[0] - base[0] + pool1[3] - pool0[3]) + " poolOk=" + (pool0[7] * pool1[7])
        + " dirPinnedB=" + (pool1[5] - pool0[5]) + " nettyGlobalDirectB=" + (pool1[6] - pool0[6]) + " floodSendMs=" + (tSent - tf) + " sampleAfterPauseMs="
        + (tHold - tPause));
      // 5. drain and release
      long td = System.currentTimeMillis();
      while ((cnt.done.get() < n || pausesDone.get() < H) && System.currentTimeMillis() - td < 120000) {
        Thread.sleep(50);
      }
      Thread.sleep(1000);
      long[] rel = histo(tag + "-L" + name + "-release");
      long[] pool2 = pool();
      System.out.println(P + "FINAL tag=" + tag + " L=" + name + " " + cnt.line() + " pending="
        + (n - cnt.done.get()) + " pausesDone=" + pausesDone.get() + " queueSize=" + sched.queueSize.get()
        + " serverTooBigDelta=" + (serverTooBig(server) - tooBig0) + " releasedTotalB=" + (rel[0] - base[0])
        + " releasedBytesB=" + (rel[1] - base[1]) + " poolChunkRelB=" + (pool2[0] - pool0[0]) + " dirChunkRelB="
        + (pool2[3] - pool0[3]) + " dirPinnedRelB=" + (pool2[5] - pool0[5]) + " firstLen="
        + cnt.firstLen.replace('\n', ' ') + " firstBytes=" + cnt.firstBytes.replace('\n', ' ') + " firstOther="
        + cnt.firstOther.replace('\n', ' '));
    } finally {
      if (client != null) {
        client.close();
      }
      server.stop();
      System.out.println(P + "ARMEND tag=" + tag + " L=" + name + " elapsedMs=" + (System.currentTimeMillis() - t0));
    }
  }

  /** Z: L = 0, start() must throw IllegalArgumentException (A1: ArrayBlockingQueue(0), entry line 63). */
  static void armZ() throws IOException {
    Configuration conf = conf(0, 2147483648L);
    FifoRpcScheduler sched = new FifoRpcScheduler(conf, H);
    RpcServer server = RpcServerFactory.createRpcServer(mockServer(), "fifoCq",
      new ArrayList<>(Arrays.asList(new RpcServer.BlockingServiceAndInterface(TestProtobufRpcServiceImpl.SERVICE,
        null))),
      new InetSocketAddress("localhost", 0), conf, sched);
    String outcome;
    try {
      server.start();
      outcome = "started";
    } catch (Throwable t) {
      StackTraceElement top = t.getStackTrace().length > 0 ? t.getStackTrace()[0] : null;
      outcome = "threw " + t.getClass().getName() + " at " + top;
    } finally {
      server.stop();
    }
    System.out.println(P + "Z L=0 maxQueueLength=" + sched.maxQueueLength + " start=" + outcome);
  }

  @Test
  public void testAll() throws Exception {
    String mode = System.getenv().getOrDefault("O45_MODE", "run");
    System.out.println(P + "JVM pid=" + pid() + " mode=" + mode + " maxHeap=" + Runtime.getRuntime().maxMemory()
      + " args=" + ManagementFactory.getRuntimeMXBean().getInputArguments() + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().stream().map(g -> g.getName())
        .reduce((a, b) -> a + "," + b).orElse("?")
      + " nettyPageSize=" + PooledByteBufAllocator.defaultPageSize() + " nettyMaxOrder="
      + PooledByteBufAllocator.defaultMaxOrder() + " nettyHeapArenas=" + PooledByteBufAllocator.defaultNumHeapArena()
      + " nettyUseCacheForAllThreads=" + PooledByteBufAllocator.defaultUseCacheForAllThreads());
    char[] msg = new char[MIB];
    Arrays.fill(msg, 'a');
    REQ = EchoRequestProto.newBuilder().setMessage(new String(msg)).build();
    msg = null;
    System.out.println(P + "REQ serializedSize=" + REQ.getSerializedSize());
    long t0 = System.currentTimeMillis();
    if (mode.equals("instcheck")) {
      arm("W", 10, 2147483648L, 20); // discarded warm-up arm
      arm("U", 4, 2147483648L, 30);
      arm("U", -1, 2147483648L, 30); // key unset: 2 x 10 = 20
      arm("C1", 100000, 2147483648L, 40);
      arm("C2", 100000, 8388608L, 30);
      armZ();
    } else {
      arm("W", 10, 2147483648L, 150); // discarded warm-up arm (A2)
      arm("U", 4, 2147483648L, 150);
      arm("U", -1, 2147483648L, 150); // key unset: 2 x 10 = 20
      arm("U", 100, 2147483648L, 150);
      arm("C1", 100000, 2147483648L, 150);
      arm("C2", 100000, 33554432L, 150);
      armZ();
    }
    System.out.println(P + "END elapsedMs=" + (System.currentTimeMillis() - t0));
  }
}
