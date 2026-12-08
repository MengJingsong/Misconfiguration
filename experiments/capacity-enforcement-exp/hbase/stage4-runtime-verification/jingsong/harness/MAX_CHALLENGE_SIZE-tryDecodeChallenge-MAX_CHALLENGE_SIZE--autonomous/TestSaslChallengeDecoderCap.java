package org.apache.hadoop.hbase.security;

import java.io.IOException;
import java.io.InputStream;
import java.io.ByteArrayOutputStream;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryType;
import java.lang.reflect.Field;
import java.net.InetAddress;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.function.Supplier;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.security.provider.SaslAuthMethod;
import org.apache.hadoop.hbase.security.provider.SaslClientAuthenticationProvider;
import org.apache.hadoop.hbase.testclassification.SecurityTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.security.UserGroupInformation.AuthenticationMethod;
import org.apache.hadoop.security.token.Token;
import org.apache.hadoop.security.token.TokenIdentifier;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.apache.hbase.thirdparty.io.netty.buffer.ByteBuf;
import org.apache.hbase.thirdparty.io.netty.buffer.Unpooled;
import org.apache.hbase.thirdparty.io.netty.buffer.UnpooledByteBufAllocator;
import org.apache.hbase.thirdparty.io.netty.channel.ChannelHandlerContext;
import org.apache.hbase.thirdparty.io.netty.channel.ChannelInboundHandlerAdapter;
import org.apache.hbase.thirdparty.io.netty.channel.embedded.EmbeddedChannel;
import org.apache.hbase.thirdparty.io.netty.handler.codec.ByteToMessageDecoder;
import org.apache.hbase.thirdparty.io.netty.handler.codec.LengthFieldBasedFrameDecoder;

import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.UserInformation;

@Tag(SecurityTests.TAG)
@Tag(SmallTests.TAG)
public class TestSaslChallengeDecoderCap {

  private static final int CHUNK = 64 * 1024; // like one NIO read
  private static final byte[] ZEROS = new byte[CHUNK];
  private static final byte[] CLS =
    "javax.security.sasl.SaslException".getBytes(StandardCharsets.UTF_8);

  static final class CapProbe extends SaslChallengeDecoder {
    ByteBuf cum() { return internalBuffer(); }
  }

  /** Same framing, no limit: the decoder HBase uses after negotiation. */
  static final class UncappedProbe extends LengthFieldBasedFrameDecoder {
    UncappedProbe() { super(Integer.MAX_VALUE, 4, 4, 0, 0); }
    ByteBuf cum() { return internalBuffer(); }
  }

  static final class Sink extends ChannelInboundHandlerAdapter {
    long maxFrame = -1, maxUnderlyingCap = 0;
    int frames;
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
      ByteBuf b = (ByteBuf) msg;
      maxFrame = Math.max(maxFrame, b.readableBytes());
      // A3 (2026-12-08): unwrap fully; with -D...leakDetection.level=advanced (surefire argLine) a sampled cumulation is a
      // leak-aware wrapper whose slice's unwrap() is the slice itself, not the cumulation.
      ByteBuf u = b;
      while (u.unwrap() != null) {
        u = u.unwrap();
      }
      maxUnderlyingCap = Math.max(maxUnderlyingCap, u.capacity());
      frames++;
      b.release();
    }
  }

  static int limit() throws Exception {
    Field f = SaslChallengeDecoder.class.getDeclaredField("MAX_CHALLENGE_SIZE");
    f.setAccessible(true);
    return f.getInt(null);
  }

  static byte[] challengeHeader(int len) {
    return ByteBuffer.allocate(8).putInt(SaslStatus.SUCCESS.state).putInt(len).array();
  }

  static byte[] errorHeader(int msgLen) {
    return ByteBuffer.allocate(12 + CLS.length).putInt(SaslStatus.ERROR.state)
      .putInt(CLS.length).put(CLS).putInt(msgLen).array();
  }

  static byte[] errorClassHeader(int classLen) {
    return ByteBuffer.allocate(8).putInt(SaslStatus.ERROR.state).putInt(classLen).array();
  }

  static String describe(Throwable t) {
    Throwable c = t;
    while (c.getCause() != null && !(c instanceof IOException)) {
      c = c.getCause();
    }
    String m = String.valueOf(c.getMessage());
    return c.getClass().getSimpleName() + ":"
      + (m.length() > 120 ? m.substring(0, 120) + "...(len=" + m.length() + ")" : m);
  }

  static void feed(String label, int limit, ByteToMessageDecoder dec, Supplier<ByteBuf> cum,
    byte[] header, long payload, boolean closeOnError) {
    UnpooledByteBufAllocator alloc = new UnpooledByteBufAllocator(false); // heap, instrumented
    Sink sink = new Sink();
    EmbeddedChannel ch = new EmbeddedChannel();
    ch.config().setAllocator(alloc);
    ch.pipeline().addLast(dec, sink);
    long total = header.length + payload, fed = 0, fedAtError = -1, peakCap = 0, peakAlloc = 0;
    String err = "-";
    ByteBuf next = Unpooled.wrappedBuffer(header);
    while (next != null) {
      int n = next.readableBytes();
      boolean stop = false;
      try {
        ch.writeInbound(next);
      } catch (Throwable t) {
        if (fedAtError < 0) {
          fedAtError = fed + n;
          err = describe(t);
        }
        stop = closeOnError; // the real client closes the channel here
      }
      fed += n;
      peakCap = Math.max(peakCap, cum.get().capacity());
      peakAlloc = Math.max(peakAlloc, alloc.metric().usedHeapMemory());
      long left = total - fed;
      next = (stop || left <= 0) ? null
        : Unpooled.wrappedBuffer(ZEROS, 0, (int) Math.min(CHUNK, left));
    }
    peakCap = Math.max(peakCap, sink.maxUnderlyingCap);
    System.out.printf(
      "CAP-ROW %s limit=%d declared=%d fed=%d frames=%d maxFrame=%d fedAtError=%d "
        + "peakCumCap=%d peakAllocHeap=%d err=%s%n",
      label, limit, payload, fed, sink.frames, sink.maxFrame, fedAtError, peakCap, peakAlloc, err);
    try {
      ch.finishAndReleaseAll();
    } catch (Throwable ignored) {
      // decoder may rethrow on channelInactive; irrelevant to the reading
    }
  }

  // ---- blocking-path positive control -------------------------------------------------------

  static final class StubSaslClient implements SaslClient {
    long seen = -1;
    boolean complete;
    public String getMechanismName() { return "STUB"; }
    public boolean hasInitialResponse() { return false; }
    public byte[] evaluateChallenge(byte[] c) { seen = c.length; complete = true; return null; }
    public boolean isComplete() { return complete; }
    public byte[] unwrap(byte[] b, int o, int l) { throw new IllegalStateException(); }
    public byte[] wrap(byte[] b, int o, int l) { throw new IllegalStateException(); }
    public Object getNegotiatedProperty(String p) { return Sasl.QOP.equals(p) ? "auth" : null; }
    public void dispose() { }
  }

  static final class StubProvider implements SaslClientAuthenticationProvider {
    final StubSaslClient client = new StubSaslClient();
    public SaslAuthMethod getSaslAuthMethod() {
      return new SaslAuthMethod("STUB", (byte) 99, "STUB", AuthenticationMethod.TOKEN);
    }
    public String getTokenKind() { return "STUB"; }
    public UserInformation getUserInfo(User user) { return null; }
    @Override
    public SaslClient createClient(Configuration conf, InetAddress addr, String principal,
      Token<? extends TokenIdentifier> token, boolean fallbackAllowed, Map<String, String> p) {
      return client;
    }
  }

  static InputStream synthetic(byte[] header, long payload) {
    return new InputStream() {
      long pos = 0;
      final long total = header.length + payload;
      @Override
      public int read() {
        if (pos >= total) return -1;
        int b = pos < header.length ? header[(int) pos] & 0xff : 0;
        pos++;
        return b;
      }
      @Override
      public int read(byte[] b, int off, int len) {
        if (pos >= total) return -1;
        int n = (int) Math.min(len, total - pos);
        for (int i = 0; i < n; i++, pos++) {
          b[off + i] = pos < header.length ? header[(int) pos] : 0;
        }
        return n;
      }
    };
  }

  static void blocking(int limit, int len) throws Exception {
    StubProvider p = new StubProvider();
    HBaseSaslRpcClient c = new HBaseSaslRpcClient(new Configuration(false), p, null,
      InetAddress.getLoopbackAddress(), "", false);
    System.runFinalization(); // A3 (2026-12-08): finalization before the GC that precedes the baseline
    System.gc();
    long base = 0;
    for (MemoryPoolMXBean mp : ManagementFactory.getMemoryPoolMXBeans()) {
      if (mp.getType() == MemoryType.HEAP) { mp.resetPeakUsage(); base += mp.getUsage().getUsed(); }
    }
    String err = "-";
    try {
      c.saslConnect(synthetic(challengeHeader(len), len), new ByteArrayOutputStream());
    } catch (Throwable t) {
      err = describe(t);
    }
    long peak = 0;
    for (MemoryPoolMXBean mp : ManagementFactory.getMemoryPoolMXBeans()) {
      if (mp.getType() == MemoryType.HEAP) peak += mp.getPeakUsage().getUsed();
    }
    System.out.printf("CAP-ROW ctl/blocking limit=%d declared=%d seenBySaslClient=%d "
      + "heapPeakDelta=%d err=%s%n", limit, len, p.client.seen, peak - base, err);
  }

  @Test
  public void readings() throws Exception {
    int L = limit();
    // A3 (2026-12-08): confirm heap, GC and leak level from inside the test JVM
    StringBuilder gcs = new StringBuilder();
    for (java.lang.management.GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append(';');
    }
    System.out.printf("CAP-ENV limit=%d maxHeap=%d gc=%s leak=%s java=%s args=%s%n", L,
      Runtime.getRuntime().maxMemory(), gcs,
      System.getProperty("org.apache.hbase.thirdparty.io.netty.leakDetection.level"),
      System.getProperty("java.version"), ManagementFactory.getRuntimeMXBean().getInputArguments());
    long[] ns = { L / 2, L, L + 1L, 8L * L, 64L << 20 };
    for (long n : ns) {
      CapProbe d = new CapProbe();
      feed("cap/challenge", L, d, d::cum, challengeHeader((int) n), n, true);
    }
    CapProbe nc = new CapProbe();
    feed("cap/challenge/no-close", L, nc, nc::cum, challengeHeader(8 * L), 8L * L, false);
    for (long m : new long[] { L / 2, L + 1L, 8L * L }) {
      CapProbe d = new CapProbe();
      feed("cap/error-msg", L, d, d::cum, errorHeader((int) m), m, true);
    }
    CapProbe ec = new CapProbe();
    feed("cap/error-class", L, ec, ec::cum, errorClassHeader(L + 1), L + 1L, true);
    for (long n : new long[] { L + 1L, 8L * L, 64L << 20 }) {
      UncappedProbe u = new UncappedProbe();
      feed("ctl/lengthfield", L, u, u::cum, challengeHeader((int) n), n, true);
    }
    for (int n : new int[] { L + 1, 8 * L, 64 << 20 }) {
      blocking(L, n);
    }
  }
}
