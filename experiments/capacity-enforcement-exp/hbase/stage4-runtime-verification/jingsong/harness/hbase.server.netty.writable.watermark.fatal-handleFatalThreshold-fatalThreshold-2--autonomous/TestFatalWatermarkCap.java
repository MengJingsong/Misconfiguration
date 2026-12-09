/*
 * Stage-4 harness (unit tier B2) for case
 * hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous.
 * Not upstream code. Copied into hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/ of a per-case
 * source copy only. It asserts nothing about the claim: it prints raw readings (lines starting with
 * "S4 ") that unit-parse.py turns into band verdicts.
 *
 * U1: deterministic, no flush: every response is written with channel.write() inside the event loop
 *     and the pending operand is read before/after each write (exact).
 * U2: realistic slow reader: default doRespond (writeAndFlush) and a TCP relay whose server->client
 *     direction is gated (not read) for HOLD_MS.
 * K5: config gating (low/high set, fatal <= high -> fatal forced to 0).
 * Server-side direct memory: the server channels use their own PooledByteBufAllocator instance
 * (same class and defaults as PooledByteBufAllocator.DEFAULT, set through the key
 * hbase.netty.rpcserver.allocator), so pinnedDirectMemory() counts only the server channel's live
 * buffers (response direct copies and request frames).
 */
package org.apache.hadoop.hbase.ipc;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.CellUtil;
import org.apache.hadoop.hbase.CompatibilityFactory;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.security.User;
import org.apache.hadoop.hbase.test.MetricsAssertHelper;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.EnvironmentEdgeManager;
import org.apache.hadoop.hbase.util.NettyUnsafeUtils;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.apache.hbase.thirdparty.com.google.common.collect.Lists;
import org.apache.hbase.thirdparty.com.google.protobuf.BlockingService;
import org.apache.hbase.thirdparty.com.google.protobuf.RpcController;
import org.apache.hbase.thirdparty.com.google.protobuf.ServiceException;
import org.apache.hbase.thirdparty.io.netty.buffer.PooledByteBufAllocator;
import org.apache.hbase.thirdparty.io.netty.channel.Channel;

import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.AddrResponseProto;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.EchoRequestProto;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.EchoResponseProto;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.EmptyRequestProto;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.EmptyResponseProto;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.PauseRequestProto;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestRpcServiceProtos.TestProtobufRpcProto;

@Tag(RPCTests.TAG)
@Tag(MediumTests.TAG)
public class TestFatalWatermarkCap {

  private static final MetricsAssertHelper METRICS_ASSERT =
    CompatibilityFactory.getInstance(MetricsAssertHelper.class);

  static final int N = Integer.getInteger("s4.n", 64); // concurrent calls
  static final int C = 16; // cells per call
  static final int VLEN = 65536; // value bytes per cell
  static final long HOLD_MS = Long.getLong("s4.holdMs", 30000L);
  static final int REPS = Integer.getInteger("s4.reps", 3);
  static final String U1_VALUES = System.getProperty("s4.u1", "0,524288,4194304,16777216,33554432");
  static final String U2_VALUES = System.getProperty("s4.u2", "0,16777216");
  static final String MODE = System.getProperty("s4.mode", "u1"); // u1 (K5+U1) or u2 (U2)
  static final AtomicInteger SEQ = new AtomicInteger();

  /** Same class and defaults as PooledByteBufAllocator.DEFAULT; one instance per server. */
  public static class ServerAlloc extends PooledByteBufAllocator {
    static volatile ServerAlloc last;

    public ServerAlloc() {
      super(true);
      last = this;
    }
  }

  /**
   * A2: echo that returns C server-made heap KeyValues (the response cell block does not reference
   * the request buffer; TestProtobufRpcServiceImpl.echo echoes request cells whose buffer
   * CallRunner releases (call.cleanup()) before setResponse, a use-after-free that crashed the
   * JVM with 1 MiB of request cells).
   */
  static final class ServerCellsEcho implements TestProtobufRpcProto.BlockingInterface {
    private final List<Cell> cells = cells();

    @Override
    public EmptyResponseProto ping(RpcController c, EmptyRequestProto r) {
      return EmptyResponseProto.getDefaultInstance();
    }

    @Override
    public EchoResponseProto echo(RpcController c, EchoRequestProto r) {
      ((HBaseRpcController) c).setCellScanner(CellUtil.createCellScanner(cells));
      return EchoResponseProto.newBuilder().setMessage(r.getMessage()).build();
    }

    @Override
    public EmptyResponseProto error(RpcController c, EmptyRequestProto r)
      throws ServiceException {
      throw new ServiceException("error");
    }

    @Override
    public EmptyResponseProto pause(RpcController c, PauseRequestProto r) {
      return EmptyResponseProto.getDefaultInstance();
    }

    @Override
    public AddrResponseProto addr(RpcController c, EmptyRequestProto r) {
      return AddrResponseProto.newBuilder().setAddr("x").build();
    }
  }

  static final BlockingService SERVICE =
    TestProtobufRpcProto.newReflectiveBlockingService(new ServerCellsEcho());

  static void out(String s) {
    System.out.println("S4 " + s);
    System.out.flush();
  }

  private static List<Cell> cells() {
    List<Cell> cells = new ArrayList<>();
    byte[] v = new byte[VLEN];
    for (int i = 0; i < VLEN; i++) {
      v[i] = (byte) i;
    }
    for (int i = 0; i < C; i++) {
      cells.add(new KeyValue(Bytes.toBytes("r"), Bytes.toBytes("f"), Bytes.toBytes("q"), v));
    }
    return cells;
  }

  private static Configuration serverConf(int fatal) {
    Configuration conf = HBaseConfiguration.create();
    conf.setInt(NettyRpcServer.CHANNEL_WRITABLE_FATAL_WATERMARK_KEY, fatal);
    // A1: FifoRpcScheduler(conf, 1) would cap the call queue at 1 x 10 = 10 calls.
    conf.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, 1000);
    // A1: own event-loop group per server, small (stop() does not shut it down).
    conf.setInt("hbase.netty.worker.count", 1);
    // A1: isolated server allocator, same class/defaults as PooledByteBufAllocator.DEFAULT.
    conf.set(NettyRpcServer.HBASE_NETTY_ALLOCATOR_KEY, ServerAlloc.class.getName());
    return conf;
  }

  private static Configuration clientConf() {
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.rpc.timeout", 60000);
    return conf;
  }

  interface Sampler {
    void sample(Channel ch, RpcResponse resp);
  }

  private static NettyRpcServer createServer(Configuration conf, String name, boolean noFlush,
    List<long[]> samples) throws IOException {
    ArrayList<RpcServer.BlockingServiceAndInterface> services =
      Lists.newArrayList(new RpcServer.BlockingServiceAndInterface(SERVICE, null));
    return new NettyRpcServer(null, name, services, new InetSocketAddress("localhost", 0), conf,
      new FifoRpcScheduler(conf, 1), false) {
      @Override
      protected NettyServerRpcConnection createNettyServerRpcConnection(Channel channel) {
        if (!noFlush) {
          return super.createNettyServerRpcConnection(channel);
        }
        return new NettyServerRpcConnection(this, channel) {
          @Override
          protected void doRespond(RpcResponse resp) {
            channel.eventLoop().execute(() -> {
              long before = NettyUnsafeUtils.getTotalPendingOutboundBytes(channel);
              boolean open = channel.isOpen();
              channel.write(resp);
              long after = NettyUnsafeUtils.getTotalPendingOutboundBytes(channel);
              long pinned = ServerAlloc.last.pinnedDirectMemory();
              samples.add(new long[] { before, after, open ? 1 : 0, pinned });
            });
          }
        };
      }
    };
  }

  private static long counter(NettyRpcServer s) {
    return METRICS_ASSERT.getCounter("maxOutboundBytesExceeded", s.metrics.getMetricsSource());
  }

  /** Issues N async echo calls; returns the latch that counts completions. */
  private static CountDownLatch issue(NettyRpcClient client, InetSocketAddress addr,
    List<Cell> cells, AtomicInteger ok, AtomicInteger failed, List<String> errs)
    throws IOException {
    TestProtobufRpcProto.Interface stub = TestProtobufRpcProto.newStub(client.createRpcChannel(
      ServerName.valueOf(addr.getHostName(), addr.getPort(), EnvironmentEdgeManager.currentTime()),
      User.getCurrent(), 0));
    CountDownLatch done = new CountDownLatch(N);
    EchoRequestProto req = EchoRequestProto.newBuilder().setMessage("hello").build();
    for (int i = 0; i < N; i++) {
      HBaseRpcController pcrc = new HBaseRpcControllerImpl(); // A2: request carries no cells
      pcrc.setCallTimeout(60000);
      stub.echo(pcrc, req, resp -> {
        if (pcrc.failed() || resp == null) {
          failed.incrementAndGet();
          if (errs.size() < 3) {
            errs.add(String.valueOf(pcrc.getFailed()));
          }
        } else {
          ok.incrementAndGet();
        }
        done.countDown();
      });
    }
    return done;
  }

  private static void waitQuiet(List<long[]> samples, long quietMs, long maxMs)
    throws InterruptedException {
    long end = System.currentTimeMillis() + maxMs;
    int last = -1;
    long lastChange = System.currentTimeMillis();
    while (System.currentTimeMillis() < end) {
      int n = samples.size();
      if (n != last) {
        last = n;
        lastChange = System.currentTimeMillis();
      } else if (System.currentTimeMillis() - lastChange >= quietMs) {
        return;
      }
      Thread.sleep(50);
    }
  }

  private static void gc() {
    for (int i = 0; i < 2; i++) {
      System.runFinalization();
      System.gc();
    }
  }

  void u1(int fatal, int rep) throws Exception {
    String name = "fatalcap-u1-" + fatal + "-" + rep + "-" + SEQ.incrementAndGet();
    List<long[]> samples = new CopyOnWriteArrayList<>();
    NettyRpcServer server = createServer(serverConf(fatal), name, true, samples);
    AtomicInteger ok = new AtomicInteger(), failed = new AtomicInteger();
    List<String> errs = new CopyOnWriteArrayList<>();
    long c0 = 0, c1 = 0, pinned0 = -1, pinnedPeakAll = -1, pinnedEnd = -1;
    boolean completed = false;
    try (NettyRpcClient client = new NettyRpcClient(clientConf())) {
      server.start();
      c0 = counter(server);
      gc();
      pinned0 = ServerAlloc.last.pinnedDirectMemory();
      CountDownLatch done = issue(client, server.getListenerAddress(), cells(), ok, failed, errs);
      if (fatal == 0) {
        // wait for all N responses to be written (not flushed), then flush
        long end = System.currentTimeMillis() + 120000;
        while (samples.size() < N && System.currentTimeMillis() < end) {
          Thread.sleep(20);
        }
        pinnedPeakAll = maxCol(samples, 3);
        for (Channel c : server.allChannels) {
          c.eventLoop().execute(c::flush);
        }
        completed = done.await(120, TimeUnit.SECONDS);
      } else {
        completed = done.await(120, TimeUnit.SECONDS);
        waitQuiet(samples, 2000, 60000);
        pinnedPeakAll = maxCol(samples, 3);
      }
      Thread.sleep(500);
      pinnedEnd = ServerAlloc.last.pinnedDirectMemory();
      c1 = counter(server);
    } finally {
      server.stop();
    }
    long peak = 0, s = -1, rejBefore = -1;
    int accepted = 0, i = 0;
    for (long[] x : samples) {
      out(String.format("SAMPLE U1 F=%d rep=%d i=%d before=%d after=%d open=%d pinned=%d", fatal,
        rep, i++, x[0], x[1], x[2], x[3]));
      peak = Math.max(peak, x[1]);
      if (x[2] == 1 && x[1] > x[0]) {
        accepted++;
        if (s < 0) {
          s = x[1] - x[0];
        }
      }
      if (x[2] == 1 && x[1] <= x[0] && rejBefore < 0) {
        rejBefore = x[0];
      }
    }
    out(String.format(
      "SUMMARY U1 F=%d rep=%d S=%d peak=%d accepted=%d writes=%d rejBefore=%d counter=%d okCalls=%d"
        + " failedCalls=%d completed=%b pinned0=%d pinnedPeak=%d pinnedEnd=%d err=%s",
      fatal, rep, s, peak, accepted, samples.size(), rejBefore, c1 - c0, ok.get(), failed.get(),
      completed, pinned0, pinnedPeakAll, pinnedEnd, errs.isEmpty() ? "-" : errs.get(0)
        .replace(' ', '_').substring(0, Math.min(120, errs.get(0).length()))));
  }

  private static long maxCol(List<long[]> l, int col) {
    long m = -1;
    for (long[] x : l) {
      m = Math.max(m, x[col]);
    }
    return m;
  }

  /** Minimal relay; the server->client direction is copied only while gateOpen. */
  static final class Relay implements AutoCloseable {
    final ServerSocket ss;
    final InetSocketAddress target;
    volatile boolean gateOpen = false;
    volatile boolean closed = false;
    final List<Socket> sockets = new CopyOnWriteArrayList<>();
    final AtomicLong s2c = new AtomicLong();

    Relay(InetSocketAddress target) throws IOException {
      this.target = target;
      this.ss = new ServerSocket(0, 50, java.net.InetAddress.getByName("localhost"));
      Thread t = new Thread(this::acceptLoop, "s4-relay-accept");
      t.setDaemon(true);
      t.start();
    }

    int port() {
      return ss.getLocalPort();
    }

    void acceptLoop() {
      try {
        while (!closed) {
          Socket c = ss.accept();
          Socket up = new Socket();
          up.setReceiveBufferSize(65536);
          up.connect(target);
          sockets.add(c);
          sockets.add(up);
          pump(c, up, false, "s4-relay-c2s");
          pump(up, c, true, "s4-relay-s2c");
        }
      } catch (IOException e) {
        // closed
      }
    }

    void pump(Socket from, Socket to, boolean gated, String name) {
      Thread t = new Thread(() -> {
        byte[] buf = new byte[65536];
        try {
          InputStream in = from.getInputStream();
          OutputStream os = to.getOutputStream();
          while (!closed) {
            if (gated && !gateOpen) {
              Thread.sleep(5);
              continue;
            }
            int n = in.read(buf);
            if (n < 0) {
              break;
            }
            os.write(buf, 0, n);
            if (gated) {
              s2c.addAndGet(n);
            }
          }
        } catch (Exception e) {
          // closed
        }
        closeQuietly();
      }, name);
      t.setDaemon(true);
      t.start();
    }

    void closeQuietly() {
      closed = true;
      for (Socket s : sockets) {
        try {
          s.close();
        } catch (IOException e) {
          // ignore
        }
      }
      try {
        ss.close();
      } catch (IOException e) {
        // ignore
      }
    }

    @Override
    public void close() {
      closeQuietly();
    }
  }

  void u2(int fatal, int rep) throws Exception {
    String name = "fatalcap-u2-" + fatal + "-" + rep + "-" + SEQ.incrementAndGet();
    NettyRpcServer server = createServer(serverConf(fatal), name, false, null);
    AtomicInteger ok = new AtomicInteger(), failed = new AtomicInteger();
    List<String> errs = new CopyOnWriteArrayList<>();
    long c0, c1, pinned0, pinnedEnd, maxSample = 0, lastSample = -1, maxPinned = 0;
    boolean completed;
    int nsamples = 0;
    try (NettyRpcClient client = new NettyRpcClient(clientConf())) {
      server.start();
      c0 = counter(server);
      gc();
      pinned0 = ServerAlloc.last.pinnedDirectMemory();
      try (Relay relay = new Relay(server.getListenerAddress())) {
        CountDownLatch done = issue(client, new InetSocketAddress("localhost", relay.port()),
          cells(), ok, failed, errs);
        long t0 = System.currentTimeMillis();
        long nextPrint = t0;
        while (System.currentTimeMillis() - t0 < HOLD_MS) {
          long v = server.getTotalAndMaxNettyOutboundBytes().getSecond();
          long p = ServerAlloc.last.pinnedDirectMemory();
          maxSample = Math.max(maxSample, v);
          maxPinned = Math.max(maxPinned, p);
          lastSample = v;
          nsamples++;
          long now = System.currentTimeMillis();
          if (now >= nextPrint) {
            out(String.format("SAMPLE U2 F=%d rep=%d t=%d max=%d pinned=%d", fatal, rep, now - t0,
              v, p));
            nextPrint += 1000;
          }
          Thread.sleep(10);
        }
        out(String.format("HOLDEND U2 F=%d rep=%d last=%d s2cBytes=%d", fatal, rep, lastSample,
          relay.s2c.get()));
        if (fatal == 0) {
          relay.gateOpen = true;
          completed = done.await(120, TimeUnit.SECONDS);
        } else {
          relay.closeQuietly();
          completed = done.await(120, TimeUnit.SECONDS);
        }
      }
      Thread.sleep(2000);
      pinnedEnd = ServerAlloc.last.pinnedDirectMemory();
      c1 = counter(server);
    } finally {
      server.stop();
    }
    out(String.format(
      "SUMMARY U2 F=%d rep=%d maxSample=%d lastHoldSample=%d nsamples=%d counter=%d okCalls=%d"
        + " failedCalls=%d completed=%b pinned0=%d pinnedMaxHold=%d pinnedEnd=%d err=%s",
      fatal, rep, maxSample, lastSample, nsamples, c1 - c0, ok.get(), failed.get(), completed,
      pinned0, maxPinned, pinnedEnd, errs.isEmpty() ? "-" : errs.get(0).replace(' ', '_')
        .substring(0, Math.min(120, errs.get(0).length()))));
  }

  @Test
  public void runAll() throws Exception {
    out("START n=" + N + " C=" + C + " VLEN=" + VLEN + " holdMs=" + HOLD_MS + " reps=" + REPS
      + " maxHeap=" + Runtime.getRuntime().maxMemory() + " jvm="
      + java.lang.management.ManagementFactory.getRuntimeMXBean().getInputArguments() + " mode="
      + MODE);
    if (MODE.equals("u2")) {
      for (int rep = 1; rep <= REPS; rep++) {
        for (String f : U2_VALUES.split(",")) {
          if (!f.isEmpty()) {
            u2(Integer.parseInt(f), rep);
          }
        }
      }
      out("END");
      return;
    }
    // K5: gating (no workload)
    Configuration k5 = serverConf(16777216);
    k5.setInt(NettyRpcServer.CHANNEL_WRITABLE_LOW_WATERMARK_KEY, 8388608);
    k5.setInt(NettyRpcServer.CHANNEL_WRITABLE_HIGH_WATERMARK_KEY, 16777216);
    NettyRpcServer k5s = createServer(k5, "fatalcap-k5-" + SEQ.incrementAndGet(), false, null);
    try {
      out("K5 fatalAfterConstruction=" + k5s.getWriteBufferFatalThreshold()
        + " backpressureEnabled=" + k5s.isWritabilityBackpressureEnabled());
    } finally {
      k5s.stop();
    }
    if (System.getProperty("s4.warmup", "true").equals("true")) {
      // discarded warm-up arm (class loading, JIT, first connection)
      out("WARMUP begin");
      u1(16777216, -1);
      out("WARMUP end");
    }
    for (int rep = 1; rep <= REPS; rep++) {
      for (String f : U1_VALUES.split(",")) {
        if (!f.isEmpty()) {
          u1(Integer.parseInt(f), rep);
        }
      }
    }
    out("END");
  }
}
