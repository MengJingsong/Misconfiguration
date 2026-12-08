# MAX_CHALLENGE_SIZE — verification solution  <!-- file: cases/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given target: [`SaslChallengeDecoder.java:36`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/security/SaslChallengeDecoder.java#L36). That line is the constant's declaration, not an if statement. The main enforcement point used here is the if statement [`SaslChallengeDecoder.java:48`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/security/SaslChallengeDecoder.java#L48) (`if (len > MAX_CHALLENGE_SIZE)`) in `tryDecodeChallenge`. The same constant also guards the error frame, at [`:69`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/security/SaslChallengeDecoder.java#L69) and [`:80`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/security/SaslChallengeDecoder.java#L80) in `tryDecodeError`. Name parts: constraint `MAX_CHALLENGE_SIZE`, function `tryDecodeChallenge`, operand `MAX_CHALLENGE_SIZE`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. This hard-coded 1 MiB limit caps the memory one HBase client connection buffers for one SASL handshake frame from a server. The Netty client reads the length prefix and rejects a larger frame before buffering its body. It then closes the connection, so neither the Netty cumulation buffer (direct memory) nor the heap `byte[len]` copy can follow a server-declared length above 1 MiB. Two limits on the claim: the cap is per frame and per connection, and it covers only the default Netty RPC client when SASL is on. The `BlockingRpcClient` path has no such check. |
| Ground | — |

> **Link rule.** Two places must be links, not plain `file:line`: **the constraint's
> declaration** (A1) and **the if statement** (the check; the Entry pointer row above and
> A3). Use a permalink at the pinned tag,
> `[`File.java:123`](https://github.com/apache/hbase/blob/rel/2.6.7/<full path under the repository root>#L123)`
> (a range is `#L123-L130`). Check that the line number is the line you mean. Other citations may
> stay plain `file:line`.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `MAX_CHALLENGE_SIZE`.
- **Kind:** hard-coded constant (`private static final int`). It is not a configuration key, not a JVM property and not queried at runtime.
- **Declaration:** [`SaslChallengeDecoder.java:36`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/security/SaslChallengeDecoder.java#L36), `private static final int MAX_CHALLENGE_SIZE = 1024 * 1024; // 1M`.
- **`*-default.xml` entry:** none. `grep -rn MAX_CHALLENGE_SIZE` finds only this file.
- **Unit:** bytes. The value is compared with the 4-byte signed length prefix of a SASL frame field.
- **Default:** 1,048,576 (1 MiB). There is no other source, so the question of which default wins does not arise.
- **How it can be set:** not settable at runtime. It is a compile-time constant, so javac inlines it into the three comparisons and reflection cannot change the behaviour. The only way to change it is to edit the source and rebuild `hbase-client`. B2 uses this as a source-patch knob on the local build copy.
- **Who reads it:** any JVM that uses the HBase client library's Netty RPC client. That includes application clients and the HMaster/RegionServer daemons when they act as RPC clients to each other. It is used only on connections that negotiate SASL.

**A2. What it caps.**
- **Resource:** client-process memory spent buffering one SASL negotiation frame received from an RPC server. Two buffers are involved:
  - **(a) Netty cumulation buffer.** `ByteToMessageDecoder` accumulates incoming bytes until a whole frame is present. It is allocated from the channel allocator, which is pooled direct memory by default.
  - **(b) Heap copy.** `NettyHBaseSaslRpcClientHandler.channelRead0` copies the challenge into `new byte[len]` (`NettyHBaseSaslRpcClientHandler.java:177-178`).
- **Compared quantity:**
  - **Challenge frame** (status `SUCCESS`): the server-declared challenge length `len`, read with `in.getInt(offset)` at `SaslChallengeDecoder.java:42`.
  - **Error frame** (status `ERROR`): the declared exception class-name length `classLen` (`:65`) and message length `msgLen` (`:76`).
- **Size of the cap:** 1 MiB per field. That gives 1 MiB + 8 bytes for a challenge frame and 2 MiB + 12 bytes for an error frame, per frame and per connection.

**A3. Mechanism.**
1. **Where the decoder is installed.** The client RPC implementation defaults to `NettyRpcClient` (`RpcClientFactory.java:67-71`). SASL is used when `hbase.security.authentication` equals `kerberos` (`User.java:245-247`, passed in at `NettyRpcConnection.java:109` → `RpcConnection.java:134`); the `hbase-default.xml:1646-1647` default is `simple`. When the TCP connection is up and `useSasl` is true, `connect()` calls `saslNegotiate(ch)` (`NettyRpcConnection.java:398-407`). That installs a new `SaslChallengeDecoder` followed by `NettyHBaseSaslRpcClientHandler` (`NettyRpcConnection.java:241-243`).
2. **What the server sends.** Each server reply during negotiation is either:
   - `int status(=0 SUCCESS) | int len | len bytes`, written by `ServerRpcConnection.doRawSaslReply` with `BytesWritable` (`ServerRpcConnection.java:323-339`, called from `NettyHBaseSaslRpcServerHandler.java:60-63`); or
   - `int status(=1 ERROR) | int classLen | class | int msgLen | msg`, written with `WritableUtils.writeString` (`NettyHBaseSaslRpcServerHandler.java:84-88`).
3. **Decoding.** `decode` (`SaslChallengeDecoder.java:95-110`) waits for 4 bytes, reads `status`, and dispatches:
   - **Challenge frame:** `tryDecodeChallenge` (`:38-58`) waits for the 4-byte length.
     - `len <= 0` is the switch-to-simple marker. It returns a 4-byte slice (`:43-47`).
     - Otherwise the check is the **if statement** [`SaslChallengeDecoder.java:48`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/security/SaslChallengeDecoder.java#L48): `if (len > MAX_CHALLENGE_SIZE)` → `throw new IOException("Sasl challenge too large(" + len + "), max allowed is " + MAX_CHALLENGE_SIZE)`.
     - The check runs on the 8-byte header only, **before** the body is waited for (`:53-55`).
     - If `len ≤ 1 MiB`, the decoder waits until `4+len` bytes are buffered, then emits `in.retainedSlice(offset, 4+len)` (`:56-57`).
   - **Error frame:** `tryDecodeError` (`:61-92`) applies the same constant to `classLen` (if statement [`:69`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/security/SaslChallengeDecoder.java#L69)). Only once `4+classLen+4` bytes are present does it check `msgLen` (if statement [`:80`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-client/src/main/java/org/apache/hadoop/hbase/security/SaslChallengeDecoder.java#L80)). When the whole frame is present it throws `RemoteException(className, msg)` (`:88-91`).
4. **Outcome when the limit is exceeded.**
   - Netty's `ByteToMessageDecoder.callDecode` wraps the `IOException` in a `DecoderException` and fires `exceptionCaught` (Netty source, A5).
   - `NettyHBaseSaslRpcClientHandler.exceptionCaught` fails the SASL promise (`NettyHBaseSaslRpcClientHandler.java:200-203`).
   - The promise listener runs `saslFailInit` → `failInit`: it fails every pending call, closes the channel via `shutdown0` → `channel.close()`, and adds the server to `failedServers` (`NettyRpcConnection.java:286-290, 216-220, 208-214, 137-143`).
   - The bytes already buffered stay in the decoder's cumulation buffer. Netty keeps a non-empty cumulation when decode throws. They are released when the channel goes inactive (`channelInputClosed`) or the handler is removed.
   - So the client holds at most what was read before the close: the header plus whatever the current read batch brought in. It never holds `len` bytes.
   - The RPC call sees an `IOException` whose cause chain contains `Sasl challenge too large(<len>), max allowed is 1048576`. The server stays in `failedServers` for `hbase.ipc.client.failed.servers.expiry` = 2000 ms (`RpcClient.java:33-34`). Then the normal client retry policy applies.
5. **Outcome below the limit.** The frame of up to 1 MiB + 8 bytes is buffered (cumulation capacity grows by doubling, so up to 2 MiB). `channelRead0` reads `len` and copies it to `byte[len]` on the heap (`NettyHBaseSaslRpcClientHandler.java:163, 177-178`). It then calls `SaslClient.evaluateChallenge`.
6. **Paths that bypass or overshoot the cap.**
   - **(i) Blocking client, no check.** With `hbase.rpc.client.impl=org.apache.hadoop.hbase.ipc.BlockingRpcClient`, SASL runs through `HBaseSaslRpcClient.saslConnect`. It reads `len` and does `new byte[len]` with no limit (`HBaseSaslRpcClient.java:108, 117-121, 136-142`). Its error path `readStatus` uses Hadoop `WritableUtils.readString` (`:78-83`), which also has no HBase limit. This path is reached from `BlockingRpcConnection.java:574-592`.
   - **(ii) Error frame reaches 2 MiB.** The class name of up to 1 MiB is buffered before `msgLen` is checked, so the per-frame bound for an error frame is ~2 MiB + 12 bytes. Decoding the two `String`s adds up to another 2×1 MiB of chars on JDK 8 (UTF-16).
   - **(iii) Bound depends on the close.** If the channel were not closed after the exception, every new read would be appended to the cumulation and decode would throw again. B2 reproduces this with EmbeddedChannel's "no-close" row. On the real client, `failInit` closes the channel.
   - **(iv) Per connection only.** There is no aggregate limit. N concurrent connections can each hold up to ~1–2 MiB in this phase.
   - **(v) Negotiation phase only.** After negotiation the decoder is removed (`NettyHBaseSaslRpcClientHandler.java:105-109`). Ordinary RPC responses then go through `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, 0, 4)` (`NettyRpcConnection.java:170`). SASL-wrapped traffic uses a similar unbounded decoder (`NettyHBaseSaslRpcClient.java:57`).

**A4. Other consumers.** These use the same client memory outside this constraint's control:
- **RPC responses after negotiation:** framed with an `Integer.MAX_VALUE` frame limit (`NettyRpcConnection.java:170`). The connection-registry and security preamble calls (`PreambleCallHandler.java:91`) have the same limit.
- **Ordinary client buffers:** cell blocks and scanner results, governed by other settings such as `hbase.client.scanner.max.result.size`.
- **Blocking client SASL path:** unbounded (A3 step 6, item i).
- **Server side:** the server's SASL negotiation decoder also uses `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, 0, 4, 0, 4)` (`NettyRpcServerPreambleHandler.java:83-88`). So client tokens sent to the server have no counterpart of this 1 MiB cap. That is server memory, outside this constraint.
- **Other connections in the same JVM:** Netty receive buffers and allocator arenas.

**A5. Evidence beyond the source.**
- Netty 4.1.131.Final `ByteToMessageDecoder` source: https://raw.githubusercontent.com/netty/netty/netty-4.1.131.Final/codec/src/main/java/io/netty/handler/codec/ByteToMessageDecoder.java (version from `pom.xml:569`; HBase uses it shaded as `org.apache.hbase.thirdparty.io.netty`, hbase-thirdparty 4.1.14, `pom.xml:682`). It confirms four points:
  - `callDecode` wraps any `Exception` in `DecoderException`.
  - `channelRead`'s `finally` releases the cumulation only when it is not readable, so it is kept after a failed decode.
  - `MERGE_CUMULATOR` grows the cumulation with `ctx.alloc()`.
  - `internalBuffer()` is `protected` and returns the cumulation. B2 uses it.
- Shaded Netty system properties take the prefix `org.apache.hbase.thirdparty.io.netty.` (`pom.xml:742`, `bin/hbase:500`).
- No JIRA issue or document was relied on for the constant itself. None was found in the tree.

## B. Verification solution

**B1. Claim under test.**
- During SASL negotiation, the default Netty HBase client rejects any server SASL frame whose declared challenge length (or error class/message length) exceeds `MAX_CHALLENGE_SIZE` = 1,048,576 bytes.
- It does so before buffering the body. So the client's buffered bytes (Netty cumulation) and heap copy for that frame stay at about ≤ 2 MiB, whatever the declared length (tested up to 128 MiB).
- With the same server and workload, the uncapped `BlockingRpcClient` path holds `len` bytes on the heap.
- **What would refute it:** a Netty-client reading in which delivered challenge size, cumulation, heap or direct memory grows with a declared length above 1 MiB.

### B2. Unit tier

**B2a. Environment and build.**
- **Host and JDK:** Linux, JDK 8 (preferred; JDK 11 also works because the surefire profile adds the `--add-opens` flags, `pom.xml:3116`), Maven ≥ 3.5.
- **Source copy:** copy the tree to local disk first, never build in the shared copy: `rsync -a ~/hbase-2.6.7/ /mydata/<run>/hbase-src/` (any local disk with ≥ 15 GB free).
- **Build:** `cd /mydata/<run>/hbase-src && mvn -pl hbase-client -am install -DskipTests -Dhadoop.profile=3.0`.
- **Test source location:** `hbase-client/src/test/java/org/apache/hadoop/hbase/security/TestSaslChallengeDecoderCap.java`. It goes in this package so it can subclass `SaslChallengeDecoder` and reach `internalBuffer()`, and use `HBaseSaslRpcClient`. Listing below.
- **JVM options:** the module's surefire `argLine`; `-Xmx` comes from `surefire.Xmx` (default 2200m, `pom.xml:728`). Run with `-Dsurefire.Xmx=1g`. The largest workload (64 MiB in the uncapped controls) needs ≈ 3×64 MiB of heap.
- **Run:** `mvn -pl hbase-client test -Dtest=TestSaslChallengeDecoderCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=1g`.
- **Readings:** the `CAP-ROW` lines in `hbase-client/target/surefire-reports/org.apache.hadoop.hbase.security.TestSaslChallengeDecoderCap-output.txt`.

> **A1 (2026-12-08, stage-4 audit; runbook, B2a/B2e).** The shared rules forbid `mvn install` from a case copy (it would
> overwrite `org.apache.hbase:*:2.6.7` in the shared `~/.m2`) and building in `~/hbase-2.6.7`. So: the per-case copy is made
> with `copy-source.sh pc75:/mydata/jingsong-s4-hbase/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE-run1/src` (one-commit git baseline); steps 1 and 3 are replaced by that copy and **no install**;
> the test runs with JDK 8 (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`, `hadoop` off PATH), Maven online:
> `mvn -B -pl hbase-client test -Dtest=TestSaslChallengeDecoderCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=1g -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (`-pl hbase-client` compiles the module's own main classes from the copy and takes the other modules from `~/.m2`).
> Validity is read from surefire's counts (Tests run 1, Failures 0, Errors 0), not Maven's exit code. The `CAP-` lines are
> taken with `grep -a` because the `cap/error-msg` M = L/2 row prints 120 NUL characters (the RemoteException message is
> M zero bytes); the runner maps NUL to `0` in the extracted rows. Script: harness `unit-run.sh`.

```java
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
      ByteBuf u = b.unwrap() != null ? b.unwrap() : b;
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
```

> **A3 (2026-12-08, stage-4 audit; instrument fixes to the listing above, before any run).** The run uses
> harness `TestSaslChallengeDecoderCap.java`, which is this listing with three changes: (1) `Sink` unwraps the delivered
> slice fully (`while (u.unwrap() != null) u = u.unwrap();`): the surefire argLine sets
> `org.apache.hbase.thirdparty.io.netty.leakDetection.level=advanced` (`pom.xml:742`), under which a sampled allocation is a
> leak-aware wrapper and one `unwrap()` of its slice returns the slice (capacity 4+N), not the cumulation; (2) a `CAP-ENV`
> line prints the test JVM's max heap, GC names, leak level and input arguments, to confirm heap/GC from inside the test;
> (3) `System.runFinalization()` before the `System.gc()` that precedes the blocking control's baseline. No row, feed or
> observable changes.

**B2b. Knobs.**
1. **Primary knob: declared length `N`.** This is the workload side of the comparison, the server-declared challenge or message length. Values are relative to the limit `L` the test reads by reflection: `L/2`, `L`, `L+1` (to show the boundary is exactly `len > L`), `8L` and 64 MiB (well past the limit). They are set in the test code above.
2. **Secondary knob: the limit itself.** Rebuild with the constant patched in the local copy, then rerun:
   - `sed -i 's/MAX_CHALLENGE_SIZE = 1024 \* 1024;/MAX_CHALLENGE_SIZE = 256 * 1024;/' hbase-client/src/main/java/org/apache/hadoop/hbase/security/SaslChallengeDecoder.java` (L = 262144), and separately `... = 4 * 1024 * 1024;` (L = 4194304).
   - After each patch: `mvn -pl hbase-client install -DskipTests -Dhadoop.profile=3.0` and the test command.
   - Restore with `git checkout` or by re-copying the file from `~/hbase-2.6.7/` afterwards.
   - The test derives its `N` set from `L`, so the boundary rows move with the patched constant. This shows usage follows the constraint's value, not some other fixed limit.
   - Default runs use the stock value, L = 1048576.

> **A2 (2026-12-08, stage-4 audit; B2b/B2e step 7).** The patched-constant variants are **not optional**: they are the only
> way to vary the constraint itself (group A: at least three values including the default), so run 1 runs L = 262144,
> 1048576 (default) and 4194304. Each variant patches `SaslChallengeDecoder.java` **in the case copy only** with the `sed`
> above, runs the A1 test command (no `install`; the module's main classes are recompiled from the copy), and is restored
> with `git -C <copy> checkout -- <file>`. Repetitions: three runs at L = 1048576 (B2e step 6), one run per patched L.

**B2c. Workload.**
- **Feed pattern:** an EmbeddedChannel holding the decoder is fed the frame header as one buffer. It is followed by `N` bytes of body in 64 KiB chunks, which mimics NIO reads.
- **Why the limit is crossed:** the header carries `len = N`, so `N = L+1` exceeds the limit by exactly 1 byte.
- **Error-frame variants:**
  - status 1, `classLen` = 32 (the class name), `msgLen = M`;
  - status 1, `classLen = L+1`.
- **Controls:**
  - (a) The same byte stream fed through `LengthFieldBasedFrameDecoder(Integer.MAX_VALUE, 4, 4, 0, 0)`, the uncapped framing HBase itself uses after negotiation.
  - (b) The same frame through `HBaseSaslRpcClient.saslConnect`, the BlockingRpcClient SASL path. It reads from a synthetic stream that generates zeros, so the input occupies no heap.
- **Size arithmetic:** the 64 MiB rows feed 1024 chunks. The uncapped decoder's cumulation reaches ≥ 64 MiB + 8 (capacity rounds up in 4 MiB steps above 4 MiB). The blocking path allocates `byte[64 MiB]`. All of this fits in 1 GiB of heap.

**B2d. Observables and instruments.** Per row, printed as `CAP-ROW`:
- `maxFrame`: the largest frame the decoder delivered downstream.
- `fedAtError`: bytes fed when the decoder first threw.
- `err`: the exception message, truncated, with its length.
- `peakCumCap`: the largest capacity of the decoder's cumulation buffer, from `internalBuffer()` after each write and from the underlying buffer of the delivered slice.
- `peakAllocHeap`: the largest live heap bytes allocated through the channel allocator, from `UnpooledByteBufAllocator.metric().usedHeapMemory()` sampled after each write. Input chunks are `wrappedBuffer`s, not allocated, so this counts only the decoder's own buffers.
- Blocking control rows: `seenBySaslClient` (the challenge length handed to the `SaslClient`, which equals the `byte[len]` at `HBaseSaslRpcClient.java:117`/`137`) and `heapPeakDelta` (sum of heap memory-pool peaks after `resetPeakUsage()`, minus the baseline).

Not observable directly:
- The transient peak inside a single `expandCumulation` call (old and new buffer alive at once). Sampling between writes misses it, so `peakAllocHeap` can under-read by up to the previous capacity.
- The real socket's read-batch size. That is a cluster-tier matter.

**B2e. Procedure.**
1. `rsync -a ~/hbase-2.6.7/ /mydata/<run>/hbase-src/ && cd /mydata/<run>/hbase-src`
2. Write the test file above to `hbase-client/src/test/java/org/apache/hadoop/hbase/security/TestSaslChallengeDecoderCap.java`.
3. `mvn -pl hbase-client -am install -DskipTests -Dhadoop.profile=3.0`
4. `mvn -pl hbase-client test -Dtest=TestSaslChallengeDecoderCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=1g`
5. `grep CAP-ROW hbase-client/target/surefire-reports/*TestSaslChallengeDecoderCap-output.txt > /mydata/<run>/unit-L1M.txt`. If the output file is absent, take the lines from the console log.
6. Repeat steps 4–5 three times. Rows are deterministic, so they should be identical apart from the blocking `heapPeakDelta`.
7. Optional limit variants (B2b): patch, `mvn -pl hbase-client install -DskipTests -Dhadoop.profile=3.0`, repeat steps 4–5 into `unit-L256K.txt` and `unit-L4M.txt`, then restore the file.
8. `jps` must show no leftover surefire JVM.

**B2f. Predictions** (L = 1,048,576 unless stated):

| Row | N / M | Prediction |
|---|---|---|
| cap/challenge | L/2 = 524288 | `err=-`, `frames=1`, `maxFrame=524292` (4 + N), `peakCumCap` = 1048576 (next power of two ≥ N+8), `peakAllocHeap` ≤ 1.5 MiB |
| cap/challenge | L = 1048576 | `err=-`, `maxFrame=1048580`, `peakCumCap` = 2097152, `peakAllocHeap` ≤ 3 MiB |
| cap/challenge | L+1 | `err=IOException:Sasl challenge too large(1048577), max allowed is 1048576`, `fedAtError=8`, `frames=0`, `peakCumCap=8`, `peakAllocHeap=0` |
| cap/challenge | 8L, 64 MiB | as L+1, with the declared value in the message; `peakCumCap=8`, `peakAllocHeap=0` |
| cap/challenge/no-close | 8L | error at `fedAtError=8`; then each further write throws again and `peakCumCap` grows to ≥ 8 MiB. This is the item (iii) dependence on the close, not a refutation. |
| cap/error-msg | M = L/2 | `err=RemoteException:...(len=524288)` (the whole frame was accepted), `peakCumCap` = 1048576 |
| cap/error-msg | L+1, 8L | `err=IOException:Exception message length too large(<M>), max allowed is 1048576`, `fedAtError` = 44 (the header), `peakCumCap` ≤ 64 |
| cap/error-class | classLen = L+1 | `err=IOException:Exception class name length too large(1048577)...`, `fedAtError=8` |
| ctl/lengthfield | L+1, 8L, 64 MiB | `err=-`, `frames=1`, `maxFrame = N+8`, `peakCumCap ≥ N+8` (2097152 / 8388616→12 MiB / 68 MiB), `peakAllocHeap ≥ N` |
| ctl/blocking | L+1, 8L, 64 MiB | `err=-`, `seenBySaslClient = N`, `heapPeakDelta ≥ N` |
| L=262144 variant | | the `L+1` = 262145 row rejects; 524288 (now 2L) rejects |
| L=4194304 variant | | 1048577 and 8388608 (now < L and 2L) follow the same relations relative to L: 2097152 (L/2) is accepted, 4194305 is rejected |

The claim is wrong if any `cap/*` row with N or M > L shows `frames ≥ 1`, `maxFrame > L+4`, or `peakCumCap`/`peakAllocHeap` growing with N in close-on-error mode.

> **A4 (2026-12-08, stage-4 audit; arithmetic in B2c/B2f, from source, before any reading).**
> - `CLS` = `"javax.security.sasl.SaslException"` is **33** bytes (B2c said 32), so the error-message header is
>   4 + 4 + 33 + 4 = **45** bytes: the `cap/error-msg` M > L rows predict `fedAtError=45` (not 44) and `peakCumCap=45`
>   (the cumulation is the 45-byte wrapped header itself: `MERGE_CUMULATOR` returns the input buffer when the cumulation is
>   empty, Netty 4.1.131 `ByteToMessageDecoder.java:91-95`).
> - `cap/error-msg` M = L/2: the whole frame is consumed when `RemoteException` is thrown (`SaslChallengeDecoder.java:90-91`),
>   so `channelRead`'s `finally` releases the cumulation inside the last write (`ByteToMessageDecoder.java:301-315`) and no frame
>   reaches the sink. The sampled `peakCumCap` is therefore **524288** (the capacity before the last write), not 1048576.
> - Accepted `cap/challenge` rows: the sampled `peakAllocHeap` is the capacity before the last write (524288 at N = L/2,
>   1048576 at N = L); `peakCumCap` (2^k ≥ N+8, from the sink) is as B2f says.
> - The full source-derived row table for L = 262144, 1048576 and 4194304 (the A2 variants) is computed by harness
>   `predict-unit.py`, which mirrors `MERGE_CUMULATOR`, `expandCumulation` (`:574-591`), `AbstractByteBufAllocator.calculateNewCapacity`
>   (power of two up to 4 MiB, then 4 MiB steps) and `AbstractByteBuf.ensureWritable0`; its output is `run1/unit-predicted.txt`.
>   Which of these values decide the verdict is set in A5.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `cap/challenge` N > L rows show error at `fedAtError=8` and `peakCumCap`/`peakAllocHeap` flat (≈0) across L+1 … 64 MiB, while `ctl/lengthfield` and `ctl/blocking` grow ≥ N | Claim confirmed at the unit tier: the limit stops buffering at the header; without it, usage follows N |
| Boundary at exactly L: N = L accepted, L+1 rejected; and in the patched variants the boundary moves to the patched L | The constant (not some other limit) governs the cut-off |
| A `cap/challenge` N > L row delivers a frame, or its `peakCumCap` grows with N in close-on-error mode | Claim refuted: the check does not prevent buffering |
| Controls do not grow with N (`ctl/lengthfield` `peakCumCap` < N or `ctl/blocking` `seen` ≠ N) | Instrument or feed broken: not confirmed, fix the harness |
| `cap/challenge/no-close` grows | Expected. The bound depends on the client closing the channel (A3 step 6, item iii); the cluster tier checks the close really happens |
| `cap/error-msg` M = L/2 accepted with ~1 MiB cumulation | Expected: error frames are bounded at ~2 MiB, not 1 MiB |

> **A5 (2026-12-08, stage-4 audit; verdict criteria for B2g, before any reading).** Per run (three at L = 1048576, one each
> at L = 262144 and 4194304; L is what the test reads by reflection), with surefire Tests run 1, Failures 0, Errors 0:
> - **U1 — the disallow branch fires at the header, at the constant.** `cap/challenge` N ∈ {L+1, 8L, 64 MiB}:
>   `err=IOException:Sasl challenge too large(N), max allowed is L`, `fedAtError=8`, `frames=0`. `cap/error-class` L+1:
>   `err=IOException:Exception class name length too large(L+1), max allowed is L`, `fedAtError=8`. `cap/error-msg`
>   M ∈ {L+1, 8L}: `err=IOException:Exception message length too large(M), max allowed is L`, `fedAtError=45`, `frames=0`.
> - **U2 — nothing past the header is buffered, flat in N.** The same rows: `peakCumCap ≤ 64` and `peakAllocHeap ≤ 64`
>   (predicted exactly 8 or 45, and 0).
> - **U3 — the limit admits up to L.** `cap/challenge` N ∈ {L/2, L}: `err=-`, `frames=1`, `maxFrame=4+N`. `cap/error-msg`
>   M = L/2: `err=RemoteException:…(len=L/2)`.
> - **U4 — the constant governs the cut-off.** Every row's `limit=` equals the patched value (1048576, 262144, 4194304), and
>   U1–U3 hold at each, so the boundary moves with the constant.
> - **U5 — the controls see usage that follows N.** `ctl/lengthfield` N ∈ {L+1, 8L, 64 MiB}: `err=-`, `frames=1`,
>   `maxFrame=N+8`, `peakCumCap ≥ N+8`, `peakAllocHeap ≥ N − 65536` (one chunk; predicted ≥ N). `ctl/blocking`: `err=-`,
>   `seenBySaslClient=N`, `heapPeakDelta ≥ N`.
> - **INFO, not criteria** (expected values recorded, not needed by B1's claim): the exact `peakCumCap`/`peakAllocHeap` of
>   accepted rows and of controls (`predict-unit.py`), the `cap/challenge/no-close` growth (expected: `peakCumCap` 12582912
>   at L = 1 MiB), the size of `heapPeakDelta` above N.
>
> **Verdict rows (README "Verdict wording"; claim B1, Effect field in brackets):**
> - **Confirmed — caps:** U1–U5 hold in every run.
> - **Refuted — does not cap:** in close-on-error mode a row with N or M > L delivers a frame (`frames ≥ 1`), shows
>   `maxFrame > L+4`, or its `peakCumCap`/`peakAllocHeap` exceeds 64 KiB (grows with N).
> - **Not confirmed (undetermined):** a U5 control fails (instrument or feed blind), rows are missing, or surefire did not run
>   the test.
> - **Partial — caps:** U1, U2, U4 (challenge rows) and U5 hold and no Refuted reading exists, but a U3 or an error-frame row
>   misses. (Tier rule 2026-12-07: Partial does not settle.)

**B2h. Controls.**
- The same feed and instrument run through an uncapped decoder and through the blocking SASL path. Their growth with N shows the instrument can see usage that follows N.
- Input chunks are wrapped, not allocated, so allocator readings count only the decoder's own memory.
- The limit is read by reflection, and the patched-constant runs show the boundary moves with the constant.
- `N = L` against `L+1` brackets the exact comparison (`>`).
- Each decoder runs on a new EmbeddedChannel with a new allocator, so no state carries over between rows.

### B3. Cluster tier

**B3a. Environment and build.**

*Host and daemons*
- One Linux host with ≥ 8 GB RAM and ≥ 20 GB free on local disk `/mydata`.
- JDK 8 (`JAVA_HOME` set), Maven ≥ 3.5.
- HBase standalone mode: one JVM running HMaster, RegionServer and an embedded ZooKeeper (`hbase.cluster.distributed=false`) on the local filesystem.
- The client is a separate JVM (the probe below) started from the same distribution's classpath.
- SASL is enabled with `hbase.security.authentication=kerberos`, which is just the string test at `User.java:245-247`. Kerberos is **not** used:
  - `hadoop.security.authentication` stays `simple`, so daemon login is a no-op (`User.java:361-366`).
  - ZooKeeper stays non-SASL, because there is no JAAS config or ZK principal (`ZKAuthentication.java:132-156`).
- Authentication uses a small test-only pluggable SASL provider ("BIGCHAL"), loaded through HBase's documented extension keys: `hbase.client.sasl.provider.extras`, `hbase.server.sasl.provider.extras` and `hbase.client.sasl.provider.class` (`SaslClientAuthenticationProviders.java:48-49`, `SaslServerAuthenticationProviders.java:39, 146-172`).
- **What the provider does:**
  - The client sends `user\0mode\0N` as its initial response.
  - In `challenge` mode the server's `SaslServer` answers with an N-byte challenge, which travels through the real `doRawSaslReply`. In `error` mode it throws a `SaslException` whose message is N characters long, which the server sends as an ERROR frame (`NettyHBaseSaslRpcServerHandler.java:84-88`).
  - With N = 0 the handshake finishes like PLAIN. The daemons' own internal connections use this, so the cluster runs normally.
- This is the only way to make a real HBase server emit a SASL frame above 1 MiB. The built-in GSSAPI and DIGEST-MD5 tokens are far smaller. HBase source is not modified.

*Build (in a local copy, never the shared tree)*
```
rsync -a ~/hbase-2.6.7/ /mydata/<run>/hbase-src/ && cd /mydata/<run>/hbase-src
mvn clean install -DskipTests -Dhadoop.profile=3.0
mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
mkdir -p /mydata/<run>/dist && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/<run>/dist
export HBASE_HOME=/mydata/<run>/dist/hbase-2.6.7
```
(Use whichever `hbase-*-bin.tar.gz` the assembly produced.)

*Plugin and probe sources* — `/mydata/<run>/bigchal/src/bigchal/`:

```java
// BigChallengeAuth.java
package bigchal;
import org.apache.hadoop.hbase.security.provider.SaslAuthMethod;
import org.apache.hadoop.security.UserGroupInformation.AuthenticationMethod;
public final class BigChallengeAuth {
  public static final SaslAuthMethod METHOD =
    new SaslAuthMethod("BIGCHAL", (byte) 99, "BIGCHAL", AuthenticationMethod.TOKEN);
  public static final String TOKEN_KIND = "BIGCHAL_TOKEN";
  public static final String MODE_KEY = "bigchal.mode";          // challenge | error
  public static final String BYTES_KEY = "bigchal.request.bytes"; // N
  private BigChallengeAuth() { }
}
```
```java
// BigChallengeSaslClient.java
package bigchal;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicLong;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslClient;
import javax.security.sasl.SaslException;
import org.apache.hadoop.security.UserGroupInformation;
public class BigChallengeSaslClient implements SaslClient {
  public static final AtomicLong MAX_SEEN = new AtomicLong(-1); // largest challenge delivered
  private final String mode; private final int n;
  private boolean sent, complete;
  BigChallengeSaslClient(String mode, int n) { this.mode = mode; this.n = n; }
  public String getMechanismName() { return "BIGCHAL"; }
  public boolean hasInitialResponse() { return true; }
  public byte[] evaluateChallenge(byte[] challenge) throws SaslException {
    if (!sent) {
      sent = true;
      String user;
      try { user = UserGroupInformation.getCurrentUser().getUserName(); }
      catch (IOException e) { throw new SaslException("no current user", e); }
      if (n == 0) complete = true;
      return (user + "\u0000" + mode + "\u0000" + n).getBytes(StandardCharsets.UTF_8);
    }
    MAX_SEEN.accumulateAndGet(challenge.length, Math::max);
    complete = true;
    return null;
  }
  public boolean isComplete() { return complete; }
  public byte[] unwrap(byte[] b, int o, int l) { throw new IllegalStateException("auth only"); }
  public byte[] wrap(byte[] b, int o, int l) { throw new IllegalStateException("auth only"); }
  public Object getNegotiatedProperty(String p) { return Sasl.QOP.equals(p) ? "auth" : null; }
  public void dispose() { }
}
```
```java
// BigChallengeClientProvider.java
package bigchal;
import java.net.InetAddress;
import java.util.Map;
import javax.security.sasl.SaslClient;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.security.User;
import org.apache.hadoop.hbase.security.provider.SaslAuthMethod;
import org.apache.hadoop.hbase.security.provider.SaslClientAuthenticationProvider;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.UserInformation;
import org.apache.hadoop.security.token.Token;
import org.apache.hadoop.security.token.TokenIdentifier;
public class BigChallengeClientProvider implements SaslClientAuthenticationProvider {
  public SaslAuthMethod getSaslAuthMethod() { return BigChallengeAuth.METHOD; }
  public String getTokenKind() { return BigChallengeAuth.TOKEN_KIND; }
  @Override
  public SaslClient createClient(Configuration conf, InetAddress serverAddr, String serverPrincipal,
    Token<? extends TokenIdentifier> token, boolean fallbackAllowed, Map<String, String> saslProps) {
    return new BigChallengeSaslClient(conf.get(BigChallengeAuth.MODE_KEY, "challenge"),
      conf.getInt(BigChallengeAuth.BYTES_KEY, 0));
  }
  public UserInformation getUserInfo(User user) {
    return UserInformation.newBuilder().setEffectiveUser(user.getUGI().getUserName()).build();
  }
}
```
```java
// BigChallengeSelector.java
package bigchal;
import java.util.Collection;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.security.User;
import org.apache.hadoop.hbase.security.provider.AuthenticationProviderSelector;
import org.apache.hadoop.hbase.security.provider.SaslClientAuthenticationProvider;
import org.apache.hadoop.hbase.util.Pair;
import org.apache.hadoop.security.token.Token;
import org.apache.hadoop.security.token.TokenIdentifier;
public class BigChallengeSelector implements AuthenticationProviderSelector {
  private SaslClientAuthenticationProvider big;
  public void configure(Configuration conf, Collection<SaslClientAuthenticationProvider> ps) {
    big = ps.stream().filter(p -> p instanceof BigChallengeClientProvider).findFirst()
      .orElseThrow(() -> new IllegalStateException("BigChallengeClientProvider not loaded"));
  }
  public Pair<SaslClientAuthenticationProvider, Token<? extends TokenIdentifier>>
    selectProvider(String clusterId, User user) {
    return new Pair<>(big, null);
  }
}
```
```java
// BigChallengeSaslServer.java
package bigchal;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import javax.security.sasl.Sasl;
import javax.security.sasl.SaslException;
import javax.security.sasl.SaslServer;
public class BigChallengeSaslServer implements SaslServer {
  private volatile String user; private boolean complete;
  public String getMechanismName() { return "BIGCHAL"; }
  public byte[] evaluateResponse(byte[] response) throws SaslException {
    String[] p = new String(response, StandardCharsets.UTF_8).split("\u0000", -1);
    if (p.length != 3) throw new SaslException("bad BIGCHAL initial response");
    user = p[0];
    int n = Integer.parseInt(p[2]);
    if ("error".equals(p[1]) && n > 0) {
      char[] c = new char[n]; Arrays.fill(c, 'x');
      throw new SaslException(new String(c));        // -> ERROR frame, msgLen = n
    }
    complete = true;
    return n > 0 ? new byte[n] : null;                // -> SUCCESS frame, len = n
  }
  public boolean isComplete() { return complete; }
  public String getAuthorizationID() { return user; }
  public byte[] unwrap(byte[] b, int o, int l) { throw new IllegalStateException("auth only"); }
  public byte[] wrap(byte[] b, int o, int l) { throw new IllegalStateException("auth only"); }
  public Object getNegotiatedProperty(String p) { return Sasl.QOP.equals(p) ? "auth" : null; }
  public void dispose() { }
}
```
```java
// BigChallengeServerProvider.java
package bigchal;
import java.util.Map;
import org.apache.hadoop.hbase.security.provider.AttemptingUserProvidingSaslServer;
import org.apache.hadoop.hbase.security.provider.SaslAuthMethod;
import org.apache.hadoop.hbase.security.provider.SaslServerAuthenticationProvider;
import org.apache.hadoop.security.UserGroupInformation;
import org.apache.hadoop.security.token.SecretManager;
import org.apache.hadoop.security.token.TokenIdentifier;
public class BigChallengeServerProvider implements SaslServerAuthenticationProvider {
  public SaslAuthMethod getSaslAuthMethod() { return BigChallengeAuth.METHOD; }
  public String getTokenKind() { return BigChallengeAuth.TOKEN_KIND; }
  public AttemptingUserProvidingSaslServer createServer(SecretManager<TokenIdentifier> sm,
    Map<String, String> props) {
    BigChallengeSaslServer s = new BigChallengeSaslServer();
    return new AttemptingUserProvidingSaslServer(s, () -> s.getAuthorizationID() == null ? null
      : UserGroupInformation.createRemoteUser(s.getAuthorizationID()));
  }
  public boolean supportsProtocolAuthentication() { return false; }
  public UserGroupInformation getAuthorizedUgi(String authzId, SecretManager<TokenIdentifier> sm) {
    return UserGroupInformation.createRemoteUser(authzId);
  }
}
```
```java
// SaslProbe.java  — the client workload; one measured run per JVM
package bigchal;
import java.lang.management.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hbase.thirdparty.io.netty.util.internal.PlatformDependent;
public class SaslProbe {
  static long direct() {
    long d = PlatformDependent.usedDirectMemory();
    if (d >= 0) return d;
    for (BufferPoolMXBean b : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class))
      if ("direct".equals(b.getName())) return b.getMemoryUsed();
    return -1;
  }
  static String run(String impl, String mode, int n) {
    Configuration c = HBaseConfiguration.create();
    c.set(BigChallengeAuth.MODE_KEY, mode);
    c.setInt(BigChallengeAuth.BYTES_KEY, n);
    if ("blocking".equals(impl)) c.set("hbase.rpc.client.impl", "org.apache.hadoop.hbase.ipc.BlockingRpcClient");
    c.setInt("hbase.client.retries.number", 1);
    c.setInt("hbase.rpc.timeout", 20000);
    c.setInt("hbase.client.operation.timeout", 30000);
    c.setInt("hbase.client.meta.operation.timeout", 30000);
    try (Connection conn = ConnectionFactory.createConnection(c);
      Table t = conn.getTable(TableName.META_TABLE_NAME)) {
      t.get(new Get(Bytes.toBytes("bigchal-probe")));
      return "OK";
    } catch (Throwable e) {
      StringBuilder sb = new StringBuilder("FAIL");
      for (Throwable x = e; x != null; x = x.getCause()) {
        String m = String.valueOf(x.getMessage());
        sb.append(" | ").append(x.getClass().getSimpleName()).append(": ")
          .append(m.length() > 300 ? m.substring(0, 300) + "...(len=" + m.length() + ")" : m);
      }
      return sb.toString().replace('\n', ' ');
    }
  }
  public static void main(String[] a) throws Exception {
    String impl = a[0], mode = a[1]; int n = Integer.parseInt(a[2]);
    System.out.println("WARMUP " + run(impl, "challenge", 0));
    System.gc(); Thread.sleep(500);
    List<MemoryPoolMXBean> heap = new ArrayList<>();
    long oldBase = 0, heapBase = 0;
    for (MemoryPoolMXBean p : ManagementFactory.getMemoryPoolMXBeans()) {
      if (p.getType() != MemoryType.HEAP) continue;
      heap.add(p); p.resetPeakUsage();
      long u = p.getUsage().getUsed(); heapBase += u;
      if (p.getName().contains("Old") || p.getName().contains("Tenured")) oldBase += u;
    }
    BigChallengeSaslClient.MAX_SEEN.set(-1);
    long directBase = direct();
    AtomicLong directPeak = new AtomicLong(directBase);
    Thread s = new Thread(() -> {
      while (!Thread.currentThread().isInterrupted()) {
        directPeak.accumulateAndGet(direct(), Math::max);
        try { Thread.sleep(1); } catch (InterruptedException e) { return; }
      }
    });
    s.setDaemon(true); s.start();
    String outcome = run(impl, mode, n);
    s.interrupt(); s.join();
    long oldPeak = 0, heapPeak = 0;
    for (MemoryPoolMXBean p : heap) {
      long u = p.getPeakUsage().getUsed(); heapPeak += u;
      if (p.getName().contains("Old") || p.getName().contains("Tenured")) oldPeak += u;
    }
    System.out.printf("PROBE impl=%s mode=%s n=%d maxChallengeSeen=%d oldGenPeakDelta=%d "
      + "heapPeakDelta=%d directBase=%d directPeakDelta=%d outcome=%s%n", impl, mode, n,
      BigChallengeSaslClient.MAX_SEEN.get(), oldPeak - oldBase, heapPeak - heapBase,
      directBase, directPeak.get() - directBase, outcome);
  }
}
```

Compile:
```
cd /mydata/<run>/bigchal && mkdir -p classes
javac -source 8 -target 8 -cp "$($HBASE_HOME/bin/hbase classpath)" -d classes src/bigchal/*.java
jar cf bigchal.jar -C classes .
```

> **A6 (2026-12-08, stage-4 audit; runbook, B3a build/compile/configuration).** No build: `mvn clean install` from a case copy
> would overwrite the shared `~/.m2` artifacts. The node's distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` was built from the
> same pinned source with the same `-Dhadoop.profile=3.0` (environment.md §3), so it is copied to `/mydata/jingsong-s4-hbase/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE-run1/hbase` (`HBASE_HOME`)
> and its `conf/` to `/mydata/jingsong-s4-hbase/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE-run1/conf` (`HBASE_CONF_DIR`); `<run>` = `/mydata/jingsong-s4-hbase/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE-run1`. `hbase-site.xml` is the listing above with `RUN`
> replaced by that path; the `hbase-env.sh` and `log4j2.properties` additions are appended to `/mydata/jingsong-s4-hbase/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE-run1/conf`. The plugin is
> compiled against `$HBASE_HOME/lib/*`, not `hbase classpath`: in this distribution `hbase classpath` is the **shaded client**
> (`lib/shaded-clients/hbase-shaded-client-2.6.7.jar` plus client-facing jars), which has no `hbase-server` classes, so
> `BigChallengeServerProvider` does not compile against it (compile check, 2026-12-08). The shaded client keeps
> `org.apache.hbase.thirdparty.io.netty` and the provider signatures unrelocated (checked with `javap`), so the probe runs on it
> as B3e step 5 says. Ports 2181/16000/16010/16020/16030 are checked free before the start. Script: harness `cluster-run.sh`.

*Configuration* — `$HBASE_HOME/conf/hbase-site.xml` (replace its contents):
```xml
<configuration>
  <property><name>hbase.cluster.distributed</name><value>false</value></property>
  <property><name>hbase.rootdir</name><value>file:///mydata/RUN/hbase-root</value></property>
  <property><name>hbase.wal.dir</name><value>file:///mydata/RUN/hbase-wal</value></property>
  <property><name>hbase.tmp.dir</name><value>/mydata/RUN/hbase-tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>/mydata/RUN/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.security.authentication</name><value>kerberos</value></property>
  <property><name>hbase.client.sasl.provider.extras</name><value>bigchal.BigChallengeClientProvider</value></property>
  <property><name>hbase.server.sasl.provider.extras</name><value>bigchal.BigChallengeServerProvider</value></property>
  <property><name>hbase.client.sasl.provider.class</name><value>bigchal.BigChallengeSelector</value></property>
</configuration>
```
(Replace `RUN` with the run directory name. `hbase.rpc.protection` stays at its default, `authentication`. Do not set `hadoop.security.authentication`.)

`$HBASE_HOME/conf/hbase-env.sh` (append):
```
export JAVA_HOME=<jdk8>
export HBASE_HEAPSIZE=2G          # server builds N-byte challenges + ByteBufferOutputStream growth
export HBASE_CLASSPATH=/mydata/<run>/bigchal/bigchal.jar
export HBASE_LOG_DIR=/mydata/<run>/logs
export HBASE_PID_DIR=/mydata/<run>/pids
export HBASE_MANAGES_ZK=true
```
Leave the server's direct memory at the default (= heap max). The server copies the 128 MiB reply to a direct buffer on write, so do not set `-XX:MaxDirectMemorySize` below 512m on the server.

`$HBASE_HOME/conf/log4j2.properties` (append), so the server confirms the size it sent:
```
logger.bigchal.name = org.apache.hadoop.hbase.ipc.NettyHBaseSaslRpcServerHandler
logger.bigchal.level = DEBUG
```

*Client JVM options:* `-Xms512m -Xmx512m -XX:+UseG1GC -XX:G1HeapRegionSize=1m -XX:MaxDirectMemorySize=16m -Dorg.apache.hbase.thirdparty.io.netty.allocator.type=unpooled`.
- The unpooled allocator makes Netty's direct counter exact per buffer rather than per 4 MiB chunk.
- 1 MiB regions make every `byte[]` of 512 KiB or more a humongous allocation that lands in the Old Gen pool, which gives a clean heap observable.
- The 16 MiB direct ceiling turns any uncapped direct buffering of a 128 MiB frame into an `OutOfDirectMemoryError`.

> **A7 (2026-12-08, stage-4 audit; client JVM of the blocking arm, from source, before any reading).** The blocking path reads
> the challenge with `DataInputStream.readFully(byte[N])` (`HBaseSaslRpcClient.java:117-122`) through
> `BufferedInputStream`, which passes a read of ≥ 8 KiB straight to Hadoop's `SocketInputStream.read(byte[],off,len)` →
> `SocketChannel.read(ByteBuffer.wrap(b, off, len))` (`SocketInputStream.java:130-131, 56-57`; the socket comes from
> `StandardSocketFactory`, so it has a channel). For a heap buffer, JDK 8's `sun.nio.ch.IOUtil.read` substitutes a
> **temporary direct buffer of `dst.remaining()` bytes** — up to N. With the filed `-XX:MaxDirectMemorySize=16m` the
> 134217728 blocking run would therefore end in `OutOfMemoryError: Direct buffer memory` after `byte[N]` was allocated
> (`BlockingRpcConnection.java` catches it as a `Throwable`), not `OK` as B3f predicts. The positive control keeps its
> filed prediction by giving the **blocking arm only** `-XX:MaxDirectMemorySize=512m`; the Netty arm keeps 16m. This JDK
> direct buffer is a further N-byte copy on the uncapped path; it is reported as `jdkDirectPeakDelta` (INFO, A8), not banded.
> The probe classpath is `lib/client-facing-thirdparty/log4j-*.jar` + `bigchal.jar` + `hbase classpath`, with a client
> log4j2 file at WARN to stderr (lesson of orders 1/3: `hbase classpath` has no log4j binding).

**B3b. Knobs.**
- The constant is not settable in a distribution (A1), so the knob is the declared size `N` that the real server sends. It is set per run by the probe arguments, through the client conf key `bigchal.request.bytes`. No restart is needed; the server reads N from each handshake.
- `challenge` mode, N ∈ {524288, 1048576, 1048577, 8388608, 134217728}:
  - 524288 and 1048576 sit below and at the limit;
  - 1048577 is one byte over;
  - 8388608 and 134217728 are far over. 128 MiB is a quarter of the client heap and 8× its direct ceiling.
- `error` mode, M ∈ {524288, 1048577, 8388608}.
- Client implementation ∈ {`netty` (default, capped), `blocking` (`hbase.rpc.client.impl=org.apache.hadoop.hbase.ipc.BlockingRpcClient`, no cap: the positive control)}.
- Optional, cluster tier only: rebuild the distribution with the B2b patched constant (L = 4 MiB). With that build, N = 1048577 and 2097152 are accepted on the Netty client. Run only if the unit-tier variant leaves doubt.

**B3c. Workload.**
- Each probe JVM runs one warm-up handshake with N = 0, then one measured `Get` on `hbase:meta`, using a fresh `Connection`.
- The `Get` locates meta through ZooKeeper and opens a new SASL connection to the RegionServer, so the real server sends a frame of N (or an error message of M) bytes.
- `hbase.client.retries.number=1` gives at most 2 attempts, so at most 2 frames per run.
- **Server-side arithmetic:** a 128 MiB run makes the server allocate a 128 MiB challenge plus up to ~384 MiB of transient `ByteBufferOutputStream` growth per attempt, which fits in the 2 GiB server heap.
- **Client-side arithmetic:**
  - Netty client: if the cap failed, buffering 128 MiB would exceed the 16 MiB direct ceiling and add ≥ 128 MiB to the heap via `byte[len]`.
  - Blocking client: `byte[134217728]` must fit in the 512 MiB heap, and it does.
- **Duration:** each run takes a few seconds. The full matrix is 8 challenge cells (5 Netty, 3 blocking) plus 4 error cells, 3 repetitions each, about 10 minutes.

**B3d. Observables and instruments.**

Client side (the resource under test), one `PROBE` line per run:
- `outcome`: OK, or the cause chain. The rejection text `Sasl challenge too large(N), max allowed is 1048576` or `Exception message length too large(M)` should appear in it.
- `maxChallengeSeen`: the challenge size handed to `SaslClient`, which equals the `byte[len]` the client allocated.
- `oldGenPeakDelta`: G1 Old Gen peak minus baseline, after `resetPeakUsage()`. It catches every humongous `byte[]` of 512 KiB or more.
- `heapPeakDelta`: all heap pools together.
- `directPeakDelta`: Netty's `PlatformDependent.usedDirectMemory()`, or the JMX `direct` buffer pool, sampled every 1 ms.
- An `OutOfDirectMemoryError` or `OutOfMemoryError` in the chain counts as an observation.

Server side, to confirm the stimulus:
- `grep "Will send token of size" $HBASE_LOG_DIR/hbase-*-master-*.log` should show N for each attempt.
- In error mode, `Error when doing SASL handshade` entries appear, with M-character messages.
- Optional: `curl -s http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC | grep -E 'authentication(Successes|Failures)'`.

Not observable directly:
- The exact direct-memory peak inside one event-loop read. The 1 ms sampler gives a lower bound; the 16 MiB `MaxDirectMemorySize` ceiling gives the upper-bound test.
- Allocations smaller than 512 KiB in the young generation. `heapPeakDelta` includes noise of a few MiB from connection setup.

> **A8 (2026-12-08, stage-4 audit; probe instrument, B3d).** The run uses harness `bigchal/src/bigchal/SaslProbe.java`, the
> listing above with these additions: (1) on failure the **whole, untruncated** cause chain (causes and suppressed) is
> searched for the rejection text (`rejectText=[…]`, regex on `Sasl challenge too large(n), max allowed is m` and
> `Exception (message|class name) length too large(n), max allowed is m`), the length of any
> `org.apache.hadoop.ipc.RemoteException` message (`remoteMsgLen`), the longest run of `x` in any message (`maxXRun`,
> the server's error text is N `x` characters) and any `OutOf…Error` (`oom`). Reason: with 2 attempts the sync client throws
> `RetriesExhaustedException`, whose message lists the attempts and whose cause is only the last attempt's exception, and the
> filed `outcome` truncates each message at 300 characters, so the rejection text could be cut off. (2) An `ENV` line prints
> the Netty default allocator class, whether Netty's direct counter is active (`usedDirectMemory() ≥ 0`), its limit, the max
> heap and JVM arguments. (3) A second sampler records the JDK `direct` buffer pool (`jdkDirectPeakDelta`, INFO).
> (4) `System.runFinalization()` + GC twice before the baseline (lessons of orders 3/7; the warm-up arm already exists).
>
> **A12 (2026-12-08 03:25 EST, after the freeze; runbook defect in the A8 instrument, cluster tier restarted).** Cluster attempt 1
> (started 03:21:43 EST) could not run step 6 as written: on every failed run the A8 chain walk passed a null cause to
> `ArrayDeque.add`, so the probe died with `NullPointerException` (`SaslProbe.analyse`) before printing its `PROBE` line (first at
> the Netty 1048577 run). Fix: add a cause only when it is not null. No claim, prediction, band or conclusions row changes;
> the cluster tier restarts from its beginning (fresh data directories and logs); attempt 1's output is kept aside as
> `cluster-attempt1/` and is not used for the verdict.

**B3e. Procedure.**
1. **Build and unpack** (B3a). Create directories: `mkdir -p /mydata/<run>/{hbase-root,hbase-wal,hbase-tmp,zk,logs,pids}`. Check that they are on local disk: `df -h /mydata`.
2. **Compile `bigchal.jar`** (B3a). Write `hbase-site.xml`, the `hbase-env.sh` additions and the log4j2 addition.
3. **Start the cluster.** `$HBASE_HOME/bin/start-hbase.sh`. Wait about 30 s. `jps` should show `HMaster`.
4. **Preflight.**
   - `echo "status" | $HBASE_HOME/bin/hbase shell -n` should report 1 server.
   - `grep -i "BIGCHAL\|sasl" $HBASE_LOG_DIR/*master*.log | head` should show internal connections using `BIGCHAL`.
   - If the master fails to start, stop and record the log. The design then falls back to the alternative under B3h.
5. **Set the probe command.**
   ```
   CP="$($HBASE_HOME/bin/hbase classpath)"
   JOPTS="-Xms512m -Xmx512m -XX:+UseG1GC -XX:G1HeapRegionSize=1m -XX:MaxDirectMemorySize=16m -Dorg.apache.hbase.thirdparty.io.netty.allocator.type=unpooled"
   probe() { $JAVA_HOME/bin/java $JOPTS -cp "$CP" bigchal.SaslProbe "$@" 2>>/mydata/<run>/probe.stderr | grep -E '^(WARMUP|PROBE)'; }
   ```
6. **Run the matrix**, 3 repetitions each, waiting ≥ 3 s between runs so `failedServers` (2 s) has expired:
   ```
   for r in 1 2 3; do
     for n in 524288 1048576 1048577 8388608 134217728; do probe netty challenge $n; sleep 3; done
     for n in 1048577 8388608 134217728; do probe blocking challenge $n; sleep 3; done
     for m in 524288 1048577 8388608; do probe netty error $m; sleep 3; done
     probe blocking error 8388608; sleep 3
   done | tee /mydata/<run>/cluster-readings.txt
   ```
7. **Record the server's sent sizes.** `grep "Will send token of size" $HBASE_LOG_DIR/*master*.log | awk '{print $NF, $(NF-3)}' | sort | uniq -c > /mydata/<run>/server-sent.txt`. Also `du -sh $HBASE_LOG_DIR`.
8. **Stop and check.** `$HBASE_HOME/bin/stop-hbase.sh`; then `jps` must show no `HMaster`/`HRegionServer`/`HQuorumPeer`/`SaslProbe`.

> **A9 (2026-12-08, stage-4 audit; runbook, B3e step 7).** The `awk '{print $NF, $(NF-3)}'` extraction does not fit the log
> line (`Will send token of size N from saslServer.`). Replaced by `grep -ao 'Will send token of size [0-9]*' | sort | uniq -c`
> over **all** master log files (`*master*.log*`, in case of a roll), plus the count of `Error when doing SASL handshade`
> entries and the length of each `SaslException: x…` message, and the IPC `authentication*` JMX counters of the master
> (16010) and region server (16030) before the stop.

**B3f. Predictions** (per run; L = 1048576):

| impl / mode / N | outcome | maxChallengeSeen | oldGenPeakDelta | directPeakDelta |
|---|---|---|---|---|
| netty challenge 524288 | OK | 524288 | 1–3 MiB (one humongous `byte[512K]` + cumulation copy) | ≤ 2.5 MiB |
| netty challenge 1048576 | OK | 1048576 | 2–4 MiB | ≤ 3 MiB (cumulation capacity 2 MiB + recv buffers) |
| netty challenge 1048577 | FAIL, chain contains `Sasl challenge too large(1048577), max allowed is 1048576` | -1 | < 2 MiB | ≤ 2.5 MiB (≤ one read batch) |
| netty challenge 8388608 / 134217728 | FAIL, same text with N; no `OutOfDirectMemoryError`, no `OutOfMemoryError` | -1 | < 2 MiB, same as 1048577 (flat in N) | ≤ 2.5 MiB, flat in N |
| blocking challenge 1048577 | OK | 1048577 | ≥ 1 MiB | ≈ 0 |
| blocking challenge 8388608 | OK | 8388608 | ≥ 8 MiB | ≈ 0 |
| blocking challenge 134217728 | OK | 134217728 | ≥ 128 MiB | ≈ 0 |
| netty error 524288 | FAIL with `RemoteException`/`SaslException` message `(len=524288)` | -1 | ≈ 1–4 MiB | ≤ 2.5 MiB |
| netty error 1048577 / 8388608 | FAIL, `Exception message length too large(M), max allowed is 1048576` | -1 | < 2 MiB, flat in M | ≤ 2.5 MiB |
| blocking error 8388608 | FAIL with the remote `SaslException`, message `(len=8388608)` | -1 | ≥ 8 MiB | ≈ 0 |

- Server log shows `Will send token of size N` for every challenge run with N > 0, including the Netty runs the client rejects.
- **What would show the claim wrong:**
  - Any Netty run with N or M > L where `maxChallengeSeen` > L, `OutOfDirectMemoryError` appears, or `oldGenPeakDelta`/`directPeakDelta` rises with N (for example ≥ 8 MiB at N = 8 MiB, or ≥ 16 MiB at 128 MiB).
  - A Netty run with N or M > L that ends OK.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Netty N > L: rejected with the 1048576 text; old-gen and direct deltas flat and ≤ ~2.5 MiB from 1048577 to 134217728, while blocking deltas grow ≥ N and `maxChallengeSeen = N` | Claim confirmed: the constant caps the client's memory for a SASL frame; without it on the path, memory follows the server-declared size |
| Netty N ≤ L accepted with `maxChallengeSeen = N` and ≤ ~4 MiB delta | Expected: the limit admits up to 1 MiB; usage below the limit follows N |
| Netty N > L accepted, or memory deltas rise with N, or `OutOfDirectMemoryError` at 128 MiB | Claim refuted |
| Server log does not show `Will send token of size N` for N > L | Stimulus not delivered; not confirmed. Check the plugin and `HBASE_CLASSPATH` |
| Blocking control does not rise with N (delta < N or seen ≠ N) | Instrument broken or control not on the expected path; not confirmed |
| Netty error M = 524288 accepted, M > L rejected | Error-frame bound confirmed at ~2 MiB (two 1 MiB fields) |
| Rejected run's chain shows `FailedServerException` on the second attempt | Expected follow-on of `failInit` (A3 step 4), not a separate effect |

> **A10 (2026-12-08, stage-4 audit; B3f bands counted from source, allowances and verdict criteria, before any reading).**
> *Retained copies on the measured path (lesson: count every copy).* Netty, admitted challenge: the cumulation (direct,
> unpooled; `calculateNewCapacity` → 2^k ≥ N+8, i.e. 1 MiB at N = 524288, 2 MiB at N = 1048576; Netty's no-cleaner counter
> grows by the difference on reallocation, so old and new are not counted together) + one read buffer (≤ 64 KiB,
> `AdaptiveRecvByteBufAllocator`) + the heap `byte[N]` (`NettyHBaseSaslRpcClientHandler.java:177`; a humongous object of
> 1 region at N = 524288 and 2 regions at N = 1048576 with 1 MiB regions). Netty, rejected: at most the first read buffer,
> because the promise is the channel's event-loop promise and its listener runs inline (`NettyRpcConnection.java:231, 244-290`):
> `exceptionCaught` → `saslFailInit` → `failInit` → `shutdown0` → `channel.close()` inside the read that threw
> (`:209-214, 137-143`). Netty, admitted error frame M = 524288: `ByteBufUtil.decodeString` copies M bytes to a `byte[M]`
> (1 region), `new String` makes `char[M]` (2 regions), and each wrapper's `Throwable(cause)` message
> (`DecoderException`, `toIOE`'s `IOException`, the call's wrapped exception, `RetriesExhaustedException`) builds the
> M-character text again in a `StringBuilder` and a `String` (2 + 2 regions each) — well above the filed 1–4 MiB. Blocking:
> `byte[N]` on the heap (`HBaseSaslRpcClient.java:117`) + the JDK temporary direct buffer of N (A7); blocking error:
> `byte[M]` + `char[M]` in `WritableUtils.readString` plus the same wrapper copies.
> *Instrument allowance.* The G1 Old Gen pool in JDK 8 is accounted per region (`old = overall − eden − survivor`, eden counted
> in whole regions), so baseline and peak can each be off by up to one 1 MiB region; a young GC during the new connection's
> set-up may promote a little. Allowance: **2 MiB** on upper bounds, **1 MiB** on lower bounds.
>
> **Criteria (every repetition):**
> - **C0** all 36 runs give a `PROBE` line.
> - **C1 stimulus.** The server log shows `Will send token of size N` at least once per run for each N (≥ 3 for 524288 and
>   1048576; ≥ 6 for 1048577, 8388608, 134217728, Netty + blocking), and `SaslException` messages of M characters for the
>   error runs (≥ 3 for 524288 and 1048577; ≥ 6 for 8388608).
> - **C2 disallow fires.** Netty challenge N ∈ {1048577, 8388608, 134217728} and Netty error M ∈ {1048577, 8388608}:
>   outcome FAIL, `rejectText` = `Sasl challenge too large(N), max allowed is 1048576` / `Exception message length too
>   large(M), max allowed is 1048576`, `maxChallengeSeen = -1`, `oom = none`.
> - **C3 flat client memory past the limit.** The same runs: `oldGenPeakDelta ≤ 4 MiB` (filed < 2 MiB + 2 MiB allowance) and
>   `directPeakDelta ≤ 2.5 MiB` (Netty counter), at every N, i.e. flat from 1 MiB to 128 MiB.
> - **C4 admitted up to the limit.** Netty challenge N ∈ {524288, 1048576}: OK, `maxChallengeSeen = N`,
>   `directPeakDelta ≤ 3 MiB`. Netty error 524288: FAIL with the delivered message (`remoteMsgLen` or `maxXRun` = 524288) and no
>   `rejectText`.
> - **C5 positive control.** Blocking challenge N ∈ {1048577, 8388608, 134217728}: OK, `maxChallengeSeen = N`,
>   `oldGenPeakDelta ≥ N − 1 MiB`. Blocking error 8388608: FAIL with `remoteMsgLen` or `maxXRun` = 8388608 and
>   `oldGenPeakDelta ≥ 7 MiB`.
> - **INFO, not criteria:** `heapPeakDelta` everywhere, `jdkDirectPeakDelta`, `oldGenPeakDelta` of admitted Netty runs (filed
>   1–3 / 2–4 MiB; the lower bounds are not reliable with region-granular accounting) and of Netty error 524288 (filed 1–4 MiB;
>   the copies above exceed it), `directPeakDelta` of blocking runs.
>
> **Verdict rows (claim B1):** **Confirmed — caps**: C0–C5 hold. **Refuted — does not cap**: a Netty run with N or M > L
> ends OK, delivers a challenge (`maxChallengeSeen > L`), hits an `OutOfDirectMemoryError`/`OutOfMemoryError`, or shows
> `oldGenPeakDelta` or `directPeakDelta` ≥ N/2 (grows with N). **Not confirmed**: C1 (stimulus) or C5 (control) fails, C0
> fails, or the cluster cannot run as written (B3h fallback, runbook defect). **Partial — caps**: C0–C2 and C5 hold and no
> Refuted reading exists, but a C3 or C4 band misses.

**B3h. Controls.**
- **Positive control:** the identical server, frame and `Get` through `BlockingRpcClient`, whose SASL path has no size check. Its memory follows N, which shows the workload really delivers N bytes and the instruments see them.
- **Server-side check:** the server log confirms N was sent in the Netty runs too, so a flat Netty reading is due to the client's rejection and not to a missing stimulus.
- **Noise control:** the warm-up handshake and the GC before the baseline remove class-loading noise. The fixed `-Xms=-Xmx` and 1 MiB regions keep the Old Gen reading stable.
- **Boundary bracket:** N = 1048576 against 1048577 isolates the `>` comparison.
- **Fallback if the BIGCHAL cluster cannot start:**
  - Daemon behaviour with `hbase.security.authentication=kerberos` and no Kerberos login has not been tried.
  - Replace the real server with a 30-line Python TCP listener on a spare port. It answers any connection, after reading the 6-byte preamble, with the B2 frame bytes (`struct.pack('>ii', 0, N)` + N zero bytes).
  - Point the probe at it through a ZooKeeper-free `Connection` with `hbase.client.registry.impl` set to `org.apache.hadoop.hbase.client.RpcConnectionRegistry` and `hbase.client.bootstrap.servers=127.0.0.1:<port>`. The registry call is pre-SASL (`NettyRpcConnection.java:394-397`; keys at `RpcConnectionRegistry.java:73`, `HConstants.java:1009`), so the fake server must also answer that call. If that is not practical, report the cluster tier as not done with this reason.

**B4. Risks and cleanup.**
- **Unit tier:**
  - Writes only under `/mydata/<run>/hbase-src` (~3 GB with `~/.m2` artifacts).
  - Starts no daemons and opens no ports (EmbeddedChannel).
  - The surefire JVM exits by itself; check with `jps`.
- **Cluster tier, disk:**
  - All data, WAL, tmp, ZooKeeper and logs are under `/mydata/<run>` on local disk.
  - Error-mode runs write M-character messages to the master log. Each 8 MiB run produces up to ~2 × 8 MiB of log, so expect < 200 MiB of logs. Check with `du -sh`.
- **Cluster tier, ports:** 16000, 16010, 16020, 16030 and 2181 must be free. Check with `ss -ltn` first. Do not run alongside another HBase or ZooKeeper on the host.
- **Cluster tier, security:** the BIGCHAL provider authenticates any user with no secret. Run it only on an isolated host or behind a host firewall, and remove the jar and `hbase-site.xml` afterwards.
- **Cluster tier, memory:** the server uses 2 GiB of heap plus up to ~0.5 GiB of direct memory per 128 MiB reply. The client uses 512 MiB of heap plus 16 MiB of direct memory.
- **Cleanup:**
  - `$HBASE_HOME/bin/stop-hbase.sh`, then `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer` or `SaslProbe`.
  - If any process is left, `kill <pid>` it, then check `jps` again.
  - `rm -rf /mydata/<run>` once the readings have been copied out.
  - Never touch the shared source tree.

> **A11 (2026-12-08, stage-4 audit; B4 cleanup).** Everything is under `/mydata/jingsong-s4-hbase/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE-run1`. After the readings are copied out: stop and
> wait for the HMaster JVM pid itself, check no `java` of any user and no listener on the five ports, then delete `src/`,
> `hbase/`, `hbase-root/`, `hbase-wal/`, `hbase-tmp/`, `zk/`, `bigchal/classes`, and shorten the `x…` runs in the logs
> (`sed -E 's/x{200,}/<x-run>/g'`) so the run folder stays under ~50 MB; logs, conf, harness and readings are kept.

## C. Sources read

- ~/writeup-hbase/playbook-autonomous.md
- ~/writeup-hbase/_TEMPLATE-autonomous.md
- hbase-client/src/main/java/org/apache/hadoop/hbase/security/SaslChallengeDecoder.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/security/NettyHBaseSaslRpcClientHandler.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/security/NettyHBaseSaslRpcClient.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/security/HBaseSaslRpcClient.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/security/AbstractHBaseSaslRpcClient.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/security/SaslStatus.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/security/SaslUtil.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/security/AuthMethod.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/security/provider/{SaslClientAuthenticationProvider, SaslAuthenticationProvider, AuthenticationProviderSelector, SaslAuthMethod, SaslClientAuthenticationProviders, BuiltInProviderSelector}.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/ipc/{NettyRpcConnection, RpcConnection, RpcClientFactory, NettyRpcClient, BlockingRpcConnection, RpcClient, PreambleCallHandler}.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/{ConnectionRegistryFactory, RpcConnectionRegistry}.java; hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (registry key)
- hbase-client/src/test/java/org/apache/hadoop/hbase/security/{TestSaslUtil, TestHBaseSaslRpcClient}.java (conventions only)
- hbase-client/pom.xml
- hbase-common/src/main/java/org/apache/hadoop/hbase/security/{User, UserProvider}.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-zookeeper/src/main/java/org/apache/hadoop/hbase/zookeeper/ZKAuthentication.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/{ServerRpcConnection, NettyHBaseSaslRpcServerHandler, NettyRpcServerPreambleHandler, NettyRpcServer, RpcServer, RpcServerFactory, SimpleServerRpcConnection}.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/security/HBaseSaslRpcServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/security/provider/{SaslServerAuthenticationProvider, SaslServerAuthenticationProviders, AttemptingUserProvidingSaslServer}.java
- hbase-examples/src/main/java/org/apache/hadoop/hbase/security/provider/example/{ShadeSaslAuthenticationProvider, ShadeSaslClientAuthenticationProvider, ShadeSaslServerAuthenticationProvider, ShadeProviderSelector}.java
- hbase-examples/src/test/java/org/apache/hadoop/hbase/security/provider/example/TestShadeSaslAuthenticationProvider.java
- pom.xml (netty and thirdparty versions, surefire argLine)
- bin/hbase
- conf/hbase-env.sh
- conf/log4j2.properties
- https://raw.githubusercontent.com/netty/netty/netty-4.1.131.Final/codec/src/main/java/io/netty/handler/codec/ByteToMessageDecoder.java

## D. Stage-4 feedback

**2026-12-08 — stage 4, run 1 (node `pc75`).** Results:
[`../../../stage4-runtime-verification/jingsong/results/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.md).
Audit amendments A1–A11 (frozen sha256 `76812ea98bfdf94da3d9b42c109f0df0bc1dd3a11f82a8d30dc5ad4e1d83a13f`) and A12 (runbook-defect
fix to the probe after cluster attempt 1; predictions unchanged).
- **Unit: Not confirmed** (effect undetermined). Every criterion on the capped decoder held in all five runs (L = 256 KiB, 1 MiB ×3,
  4 MiB): frames with N or M > L are rejected at the 8- or 45-byte header with the expected text, nothing past the header is
  buffered up to 64 MiB, N = L is admitted, the boundary moves with the patched constant, and all 65 rows equal the source model.
  The A5 control item `ctl/blocking heapPeakDelta ≥ N` missed at the smallest N of every run (0 B at 1 MiB; eden-pool TLAB
  granularity), so the frozen mapping gives Not confirmed.
- **Cluster: Not confirmed** (effect undetermined). Netty client: N from 1048577 to 134217728 and M from 1048577 to 8388608 rejected
  with `Sasl challenge too large(N), max allowed is 1048576` / `Exception message length too large(M)…`, Netty direct 2459 B and
  old gen 0 B flat, no OOM under a 16 MiB direct ceiling; N = 1048576 admitted. Blocking control: heap and JDK direct follow N up to
  128 MiB. The A10 control item for the blocking **error** frame missed: the server closes the channel right after writing its
  8 MiB SASL error reply, so the client read `EOFException` (after allocating `byte[8 MiB]`) instead of the message.
- **Outcome class: undetermined** (estimate `positive`; the unit tier does not settle). Owner call: read the two control misses as
  instrument/stimulus artefacts → both tiers Confirmed — caps → true positive. Retry row recommended (attempt 2: measure the unit
  blocking control by thread-allocated bytes or without TLABs; judge the cluster blocking-error control by client allocation).
- Findings for stage 3: the blocking SASL path also holds a JDK temporary direct buffer of N (A3 step 6 item i understates it);
  an admitted error frame of M costs ≈ 37 × M of heap in exception-message copies (A3 step 6 item ii); the server truncates large
  SASL error replies (`NettyHBaseSaslRpcServerHandler.java:84-95`).
