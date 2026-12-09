/*
 * Stage-4 probe, order 49 (hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous).
 * Unit tier B2 as amended (A1-A8). Not upstream code. Lives only in the per-case source copy on the node.
 *
 * One @Test per B2b label. Each arm: a fresh NettyRpcServer named o49-<label> (FifoRpcScheduler, 1 handler,
 * call-queue length 1000), a fresh NettyRpcClient, N async echo calls of 65,536 'a' each. The connection's doRespond
 * writes WITHOUT flush (as TestNettyChannelWritability does), then samples the channel's pending outbound bytes on the
 * event loop (the sample task queues behind the write task). A gate holds the single handler's first write of a phase
 * until every request of that phase has been dispatched (A3), so the writability back-pressure of 'valid-bp' cannot stop
 * the server from reading requests. Each written RpcResponse is wrapped in a counting delegate so the test sees every
 * done() (A5). The metrics counter maxOutboundBytesExceeded is read before and after the arm (the IPC metrics source is
 * shared by every non-master/non-RS server in the JVM, A4).
 *
 * O49_MODE=instcheck (env): every arm with N=24 and scaled thresholds (pre-freeze instrument check).
 * O49_MODE=run (default): the B2b values (N=128).
 */
package org.apache.hadoop.hbase.ipc;

import static org.apache.hadoop.hbase.ipc.TestProtobufRpcServiceImpl.SERVICE;

import java.net.InetSocketAddress;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.CompatibilityFactory;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.test.MetricsAssertHelper;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.apache.hadoop.hbase.util.NettyUnsafeUtils;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

import org.apache.hbase.thirdparty.com.google.common.collect.Lists;
import org.apache.hbase.thirdparty.io.netty.channel.Channel;

import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.EchoRequestProto;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestProtos.EchoResponseProto;
import org.apache.hadoop.hbase.shaded.ipc.protobuf.generated.TestRpcServiceProtos.TestProtobufRpcProto;

@Tag(RPCTests.TAG)
@Tag(MediumTests.TAG)
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
public class TestNettyFatalThresholdCap {

  private static final MetricsAssertHelper METRICS_ASSERT =
    CompatibilityFactory.getInstance(MetricsAssertHelper.class);

  private static final boolean INST = "instcheck".equals(System.getenv("O49_MODE"));
  private static final int N = INST ? 24 : 128;
  private static final int MSG_CHARS = 65536;
  private static final int F1 = INST ? 262144 : 1048576;
  private static final int F4 = INST ? 524288 : 4194304;
  private static final int IGN_HIGH = INST ? 1048576 : 2097152;
  private static final int BP_HIGH = INST ? 131072 : 524288;
  private static final int ONLINE_FIRST = INST ? 8 : 32;

  /** Per-arm state shared by the server subclass. */
  static final class Arm {
    final String label;
    final List<long[]> samples = Collections.synchronizedList(new ArrayList<>()); // {pending, open}
    final AtomicInteger dispatched = new AtomicInteger();
    volatile int gateTarget;
    volatile boolean gateTimedOut;
    final AtomicInteger doneCount = new AtomicInteger();
    final AtomicInteger writes = new AtomicInteger();

    Arm(String label, int gateTarget) {
      this.label = label;
      this.gateTarget = gateTarget;
    }
  }

  private static NettyRpcServer createServer(Configuration conf, Arm arm) throws Exception {
    InetSocketAddress bind = new InetSocketAddress("localhost", 0);
    FifoRpcScheduler scheduler = new FifoRpcScheduler(conf, 1) {
      @Override
      public boolean dispatch(CallRunner task) {
        boolean ok = super.dispatch(task);
        if (ok) {
          arm.dispatched.incrementAndGet();
        } else {
          System.out.println("O49R " + arm.label + " dispatch-rejected");
        }
        return ok;
      }
    };
    return new NettyRpcServer(null, "o49-" + arm.label,
      Lists.newArrayList(new RpcServer.BlockingServiceAndInterface(SERVICE, null)), bind, conf,
      scheduler, true) {
      @Override
      protected NettyServerRpcConnection createNettyServerRpcConnection(Channel channel) {
        return new NettyServerRpcConnection(this, channel) {
          @Override
          protected void doRespond(RpcResponse resp) {
            // gate (A3): hold the write until every request of the current phase is dispatched
            long t0 = System.nanoTime();
            while (arm.dispatched.get() < arm.gateTarget) {
              if (System.nanoTime() - t0 > TimeUnit.SECONDS.toNanos(10)) {
                arm.gateTimedOut = true;
                break;
              }
              try {
                Thread.sleep(1);
              } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                break;
              }
            }
            // A1b: ServerCall.getResponse() and NettyServerCall.sendResponseIfReady() are both synchronized on the
            // call; this thread holds that lock while it waits for the sample below, so the encoder (event loop) must
            // not call resp.getResponse(): take the BufferChain here, in the lock holder's thread.
            final BufferChain bc = resp.getResponse();
            RpcResponse counted = new RpcResponse() {
              @Override
              public BufferChain getResponse() {
                return bc;
              }

              @Override
              public void done() {
                arm.doneCount.incrementAndGet();
                resp.done();
              }
            };
            arm.writes.incrementAndGet();
            channel.write(counted); // no flush (B2c)
            try {
              long[] s = channel.eventLoop()
                .submit(() -> new long[] { NettyUnsafeUtils.getTotalPendingOutboundBytes(channel),
                  channel.isOpen() ? 1 : 0 })
                .get(10, TimeUnit.SECONDS);
              arm.samples.add(s);
            } catch (Exception e) {
              System.out.println("O49E " + arm.label + " sample-failed " + e);
            }
          }
        };
      }
    };
  }

  private static long counter(NettyRpcServer server) {
    return METRICS_ASSERT.getCounter("maxOutboundBytesExceeded", server.metrics.getMetricsSource());
  }

  private static void send(TestProtobufRpcProto.Interface stub, EchoRequestProto req, int n,
    CountDownLatch latch, AtomicLong ok, AtomicLong err) {
    for (int i = 0; i < n; i++) {
      HBaseRpcController pcrc = new HBaseRpcControllerImpl();
      stub.echo(pcrc, req, (EchoResponseProto r) -> {
        if (r != null && !pcrc.failed()) {
          ok.incrementAndGet();
        } else {
          err.incrementAndGet();
        }
        latch.countDown();
      });
    }
  }

  private void runArm(String label, int fatal, int low, int high, boolean online) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.rpc.timeout", 5000);
    conf.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, 1000); // A2
    conf.setInt(NettyRpcServer.CHANNEL_WRITABLE_FATAL_WATERMARK_KEY, online ? 0 : fatal);
    conf.setInt(NettyRpcServer.CHANNEL_WRITABLE_LOW_WATERMARK_KEY, low);
    conf.setInt(NettyRpcServer.CHANNEL_WRITABLE_HIGH_WATERMARK_KEY, high);
    Arm arm = new Arm(label, online ? ONLINE_FIRST : N);
    System.out.println("O49MARK start " + label + " epochms " + System.currentTimeMillis());
    NettyRpcServer server = createServer(conf, arm);
    long effBefore = server.getWriteBufferFatalThreshold();
    long effAfter = effBefore;
    long probePending = -1;
    long probeOpen = -1;
    AtomicLong ok = new AtomicLong();
    AtomicLong err = new AtomicLong();
    boolean latchDone;
    long c0;
    long c1;
    int openAfter;
    String msg = new String(new char[MSG_CHARS]).replace('\0', 'a');
    EchoRequestProto req = EchoRequestProto.newBuilder().setMessage(msg).build();
    try (NettyRpcClient client = new NettyRpcClient(conf)) {
      server.start();
      c0 = counter(server);
      TestProtobufRpcProto.Interface stub =
        TestProtobufRpcServiceImpl.newStub(client, server.getListenerAddress());
      CountDownLatch latch = new CountDownLatch(N);
      if (!online) {
        send(stub, req, N, latch, ok, err);
      } else {
        send(stub, req, ONLINE_FIRST, latch, ok, err);
        long t0 = System.currentTimeMillis();
        while (arm.samples.size() < ONLINE_FIRST && System.currentTimeMillis() - t0 < 20000) {
          Thread.sleep(5);
        }
        Configuration conf2 = new Configuration(conf);
        conf2.setInt(NettyRpcServer.CHANNEL_WRITABLE_FATAL_WATERMARK_KEY, fatal);
        arm.gateTarget = N; // the next write waits until all N requests are dispatched
        server.onConfigurationChange(conf2);
        effAfter = server.getWriteBufferFatalThreshold();
        // probe without a write: the check is write-driven, so the channel must still be open
        for (Channel ch : server.allChannels) {
          long[] p = ch.eventLoop().submit(() -> new long[] {
            NettyUnsafeUtils.getTotalPendingOutboundBytes(ch), ch.isOpen() ? 1 : 0 }).get();
          probePending = Math.max(probePending, p[0]);
          probeOpen = p[1];
        }
        System.out.println("O49P " + label + " afterChange effF=" + effAfter + " probePending="
          + probePending + " probeOpen=" + probeOpen);
        send(stub, req, N - ONLINE_FIRST, latch, ok, err);
      }
      latchDone = latch.await(30, TimeUnit.SECONDS);
      Thread.sleep(200); // let close listeners finish
      c1 = counter(server);
      openAfter = server.getNumOpenConnections();
    }
    int doneBeforeStop = arm.doneCount.get();
    long max = 0;
    int firstZero = -1;
    long r0 = arm.samples.isEmpty() ? -1 : arm.samples.get(0)[0];
    StringBuilder sb = new StringBuilder();
    synchronized (arm.samples) {
      for (int i = 0; i < arm.samples.size(); i++) {
        long[] s = arm.samples.get(i);
        max = Math.max(max, s[0]);
        if (firstZero < 0 && s[0] == 0 && i > 0) {
          firstZero = i;
        }
        sb.append("O49S ").append(label).append(' ').append(i).append(' ').append(s[0]).append(' ')
          .append(s[1]).append('\n');
      }
    }
    System.out.print(sb);
    server.stop();
    System.out.println("O49U label=" + label + " mode=" + (INST ? "instcheck" : "run") + " F=" + fatal
      + " low=" + low + " high=" + high + " N=" + N + " effFstart=" + effBefore + " effFend=" + effAfter
      + " R=" + r0 + " nSamples=" + arm.samples.size() + " writes=" + arm.writes.get() + " maxPending="
      + max + " firstZeroIdx=" + firstZero + " counterDelta=" + (c1 - c0) + " openConnsAfter="
      + openAfter + " doneBeforeStop=" + doneBeforeStop + " dispatched=" + arm.dispatched.get()
      + " gateTimedOut=" + arm.gateTimedOut + " ok=" + ok.get() + " err=" + err.get() + " latchDone="
      + latchDone + " probePending=" + probePending + " probeOpen=" + probeOpen);
    System.out.println("O49MARK end " + label + " epochms " + System.currentTimeMillis());
  }

  @Test
  @Order(1)
  public void off() throws Exception {
    runArm("off", 0, 0, 0, false);
  }

  @Test
  @Order(2)
  public void f1m() throws Exception {
    runArm("f1m", F1, 0, 0, false);
  }

  @Test
  @Order(3)
  public void f4m() throws Exception {
    runArm("f4m", F4, 0, 0, false);
  }

  @Test
  @Order(4)
  public void ignored() throws Exception {
    runArm("ignored", F1, 1, IGN_HIGH, false);
  }

  @Test
  @Order(5)
  public void validBp() throws Exception {
    runArm("valid-bp", F1, 1, BP_HIGH, false);
  }

  @Test
  @Order(6)
  public void online() throws Exception {
    runArm("online", F1, 0, 0, true);
  }
}
