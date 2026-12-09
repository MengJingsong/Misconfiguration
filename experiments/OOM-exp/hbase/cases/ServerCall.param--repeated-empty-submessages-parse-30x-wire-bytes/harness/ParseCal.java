// hbase:B4 Cal (design §2.6, diagnostic unit tier): parse one F-frame exactly as ServerRpcConnection.processRequest
// does (direct frame -> SingleByteBuff -> the server's own ServerRpcConnection$ByteBuffByteInput -> unsafeWrap ->
// CodedInputStream with aliasing; RequestHeader then MutateRequest via ProtobufUtil.mergeFrom; build()), keep the
// result in a static field and sleep, so that `jmap -histo:live` can count it.
// Usage: java ... ParseCal <N> <idle-wait-s>   (prints IDLE, waits, parses, prints READY <N> <ms>, sleeps)
import java.io.ByteArrayOutputStream;
import java.lang.reflect.Constructor;
import java.nio.ByteBuffer;
import org.apache.hadoop.hbase.nio.ByteBuff;
import org.apache.hadoop.hbase.nio.SingleByteBuff;
import org.apache.hadoop.hbase.shaded.protobuf.ProtobufUtil;
import org.apache.hadoop.hbase.shaded.protobuf.generated.ClientProtos.MutateRequest;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.RequestHeader;
import org.apache.hbase.thirdparty.com.google.protobuf.ByteInput;
import org.apache.hbase.thirdparty.com.google.protobuf.CodedInputStream;
import org.apache.hbase.thirdparty.com.google.protobuf.Message;
import org.apache.hbase.thirdparty.com.google.protobuf.UnsafeByteOperations;

public class ParseCal {
  static volatile Object HELD;

  static byte[] varint(long n) {
    ByteArrayOutputStream o = new ByteArrayOutputStream();
    while (true) {
      int b = (int) (n & 0x7F);
      n >>>= 7;
      if (n != 0) o.write(b | 0x80); else { o.write(b); return o.toByteArray(); }
    }
  }

  static void put(ByteBuffer b, byte[]... parts) { for (byte[] p : parts) b.put(p); }

  static byte[] bytes(int... v) { byte[] r = new byte[v.length]; for (int i = 0; i < v.length; i++) r[i] = (byte) v[i]; return r; }

  public static void main(String[] a) throws Exception {
    long n = Long.parseLong(a[0]);
    int idle = Integer.parseInt(a[1]);
    // same layout as b4client.py (frame body without the 4-byte length prefix)
    byte[] rh = bytes(0x08, 0x02, 0x1A, 0x06, 'M', 'u', 't', 'a', 't', 'e', 0x20, 0x01);
    long lc = 3 + 2 * n;
    long lm = 5 + 1 + varint(lc).length + lc;
    long lp = 7 + 1 + varint(lm).length + lm;
    long t = 1 + rh.length + varint(lp).length + lp;
    ByteBuffer bb = ByteBuffer.allocateDirect((int) t);
    put(bb, varint(rh.length), rh, varint(lp), bytes(0x0A, 0x05, 0x08, 0x01, 0x12, 0x01, 'x'),
      bytes(0x12), varint(lm), bytes(0x0A, 0x01, 'r', 0x10, 0x02, 0x1A), varint(lc), bytes(0x0A, 0x01, 'f'));
    for (long i = 0; i < n; i++) { bb.put((byte) 0x12); bb.put((byte) 0x00); }
    bb.flip();
    System.out.println("FRAME T=" + t + " N=" + n);
    System.gc();
    System.out.println("IDLE");
    System.out.flush();
    Thread.sleep(idle * 1000L);

    ByteBuff buf = new SingleByteBuff(bb);
    Class<?> c = Class.forName("org.apache.hadoop.hbase.ipc.ServerRpcConnection$ByteBuffByteInput");
    Constructor<?> k = c.getDeclaredConstructor(ByteBuff.class, int.class);
    k.setAccessible(true);
    long t0 = System.nanoTime();
    ByteInput in = (ByteInput) k.newInstance(buf, buf.limit());
    CodedInputStream cis = UnsafeByteOperations.unsafeWrap(in, 0, buf.limit()).newCodedInput();
    cis.enableAliasing(true);
    int headerSize = cis.readRawVarint32();
    Message.Builder hb = RequestHeader.newBuilder();
    ProtobufUtil.mergeFrom(hb, cis, headerSize);
    RequestHeader header = (RequestHeader) hb.build();
    Message.Builder builder = MutateRequest.getDefaultInstance().newBuilderForType();
    cis.resetSizeCounter();
    int paramSize = cis.readRawVarint32();
    ProtobufUtil.mergeFrom(builder, cis, paramSize);
    MutateRequest param = (MutateRequest) builder.build();
    long ms = (System.nanoTime() - t0) / 1_000_000;
    HELD = param;
    System.out.println("READY " + param.getMutation().getColumnValue(0).getQualifierValueCount() + " " + ms
      + " method=" + header.getMethodName() + " paramSize=" + paramSize);
    System.out.flush();
    Thread.sleep(Long.MAX_VALUE);
  }
}
