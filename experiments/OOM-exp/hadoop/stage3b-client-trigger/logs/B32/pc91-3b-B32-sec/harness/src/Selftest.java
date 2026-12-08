// U32 harness self-test (design §2.5): decode the preambles with the distribution's shaded protobuf before any run.
import java.io.*;
import java.util.*;
import org.apache.hadoop.thirdparty.protobuf.CodedInputStream;
import org.apache.hadoop.thirdparty.protobuf.CodedOutputStream;
import org.apache.hadoop.thirdparty.protobuf.InvalidProtocolBufferException;
import org.apache.hadoop.hdfs.protocol.proto.DataTransferProtos.OpReadBlockProto;
import org.apache.hadoop.hdfs.protocolPB.PBHelperClient;

public class Selftest {
  static boolean ok = true;
  static void check(String what, boolean c) { System.out.println((c ? "PASS " : "FAIL ") + what); if (!c) ok = false; }
  static byte[] cat(byte[] a, byte[] b) { byte[] r = Arrays.copyOf(a, a.length + b.length); System.arraycopy(b, 0, r, a.length, b.length); return r; }

  static boolean run() throws Exception {
    HeaderStall.LOG = new PrintWriter(new OutputStreamWriter(System.out), true);
    // 1. varint encoder against the shaded CodedOutputStream
    long[] vals = {0, 1, 127, 128, 300, 16383, 16384, 65536, 1048576, 268435456L, 2147475456L, 2147479552L, 2147483647L};
    for (long v : vals) {
      ByteArrayOutputStream mine = new ByteArrayOutputStream(); HeaderStall.varint(mine, v);
      ByteArrayOutputStream ref = new ByteArrayOutputStream(); CodedOutputStream co = CodedOutputStream.newInstance(ref);
      co.writeUInt32NoTag((int) v); co.flush();
      check("varint " + v + " = CodedOutputStream (" + HeaderStall.hex(mine.toByteArray()) + ")", Arrays.equals(mine.toByteArray(), ref.toByteArray())
          && HeaderStall.vlen(v) == ref.size());
    }
    // 2. stall preamble bytes and decode
    byte[] p = HeaderStall.stallPreamble();
    check("stall preamble = 00 1C 51 FF FF FF FF 07 0A 80 E0 FF FF 07 12 80 C0 FF FF 07 (" + HeaderStall.hex(p) + ")",
        HeaderStall.hex(p).equals("00 1C 51 FF FF FF FF 07 0A 80 E0 FF FF 07 12 80 C0 FF FF 07") && p.length == 20);
    DataInputStream di = new DataInputStream(new ByteArrayInputStream(p));
    check("version 28", di.readShort() == 28);
    check("op 81 READ_BLOCK", di.readByte() == 81);
    CodedInputStream cis = CodedInputStream.newInstance(Arrays.copyOfRange(p, 3, p.length));
    check("L0 = 2147483647", cis.readRawVarint32() == 2147483647);
    check("tag 0x0A (field 1, wire type 2)", cis.readTag() == 0x0A);
    int l1 = cis.readRawVarint32(); check("L1 = 2147479552 (" + l1 + ")", l1 == 2147479552);
    check("tag 0x12 (field 2, wire type 2)", cis.readTag() == 0x12);
    int s = cis.readRawVarint32(); check("S = 2147475456 (" + s + ")", s == 2147475456);
    check("limit margins 6+L1 <= 2^31-1 and 12+S <= 6+L1", 6L + l1 <= 2147483647L && 12L + s <= 6L + l1);
    // 3. full parse as the DataNode does it, truncated after 64 KiB: must fail with truncatedMessage, not size/negative
    byte[] body = new byte[65536]; Arrays.fill(body, (byte) 'a');
    try {
      OpReadBlockProto.parseFrom(PBHelperClient.vintPrefixed(new ByteArrayInputStream(cat(Arrays.copyOfRange(p, 3, p.length), body))));
      check("stall parse fails", false);
    } catch (InvalidProtocolBufferException e) {
      check("stall parse -> truncated message (" + e.getMessage() + ")", e.getMessage().contains("ended unexpectedly"));
    }
    // 4. UF: truncated parse, and a closed (correct length) parse keeps the unknown fields
    byte[] u = HeaderStall.ufPreamble();
    check("uf preamble = 00 1C 51 FF FF FF FF 07 (" + HeaderStall.hex(u) + ")", HeaderStall.hex(u).equals("00 1C 51 FF FF FF FF 07"));
    byte[] trip = new byte[9000]; for (int k = 0; k < trip.length; k++) trip[k] = HeaderStall.TRIPLET[k % 3];
    byte[] trip2 = new byte[9002]; for (int k = 0; k < trip2.length; k++) trip2[k] = HeaderStall.TRIPLET[k % 3];
    // EOF at a triplet boundary ends the message (missing required fields); EOF inside a triplet is a truncated field.
    try {
      OpReadBlockProto.parseFrom(PBHelperClient.vintPrefixed(new ByteArrayInputStream(cat(Arrays.copyOfRange(u, 3, u.length), trip))));
      check("uf parse fails", false);
    } catch (InvalidProtocolBufferException e) {
      check("uf parse, EOF at a triplet boundary -> missing required fields (" + e.getMessage() + ")", e.getMessage().contains("missing required fields"));
    }
    try {
      OpReadBlockProto.parseFrom(PBHelperClient.vintPrefixed(new ByteArrayInputStream(cat(Arrays.copyOfRange(u, 3, u.length), trip2))));
      check("uf parse fails", false);
    } catch (InvalidProtocolBufferException e) {
      check("uf parse, EOF inside a triplet payload -> truncated message (" + e.getMessage() + ")", e.getMessage().contains("ended unexpectedly"));
    }
    OpReadBlockProto part = OpReadBlockProto.newBuilder().mergeFrom(trip).buildPartial();
    check("uf triplets = unknown field 15 x 3000 (" + part.getUnknownFields().getField(15).getLengthDelimitedList().size() + ")",
        part.getUnknownFields().getField(15).getLengthDelimitedList().size() == 3000);
    // 5. CC encoding (stock Sender) parses back to a complete op with the 1 MiB name
    StringBuilder sb = new StringBuilder(); for (int k = 0; k < 1048576; k++) sb.append('a');
    ByteArrayOutputStream bo = new ByteArrayOutputStream(); DataOutputStream d = new DataOutputStream(bo);
    Complete.write(d, "BP-1-127.0.0.1-1", sb.toString()); d.flush();
    DataInputStream ci = new DataInputStream(new ByteArrayInputStream(bo.toByteArray()));
    check("CC version/op", ci.readShort() == 28 && ci.readByte() == 81);
    OpReadBlockProto cc = OpReadBlockProto.parseFrom(PBHelperClient.vintPrefixed(ci));
    check("CC complete, clientName " + cc.getHeader().getClientName().length() + " B, block " + cc.getHeader().getBaseHeader().getBlock().getBlockId(),
        cc.getHeader().getClientName().length() == 1048576 && cc.getHeader().getBaseHeader().getBlock().getBlockId() == 1L && cc.getLen() == 1L);
    // 6. F encoding (hand-written lengths, streamed name) parses back
    HeaderStall.Conn c = new HeaderStall.Conn(); ByteArrayOutputStream fo = new ByteArrayOutputStream(); c.out = fo;
    HeaderStall.bpid = "BP-1-127.0.0.1-1";
    HeaderStall.sendFin(c, 3000000L, new java.util.concurrent.atomic.AtomicLong());
    DataInputStream fi = new DataInputStream(new ByteArrayInputStream(fo.toByteArray()));
    check("F version/op", fi.readShort() == 28 && fi.readByte() == 81);
    OpReadBlockProto f = OpReadBlockProto.parseFrom(PBHelperClient.vintPrefixed(fi));
    check("F complete, clientName " + f.getHeader().getClientName().length() + " B, offset " + f.getOffset() + " len " + f.getLen() + ", nothing left " + (fi.available() == 0),
        f.getHeader().getClientName().length() == 3000000 && f.getOffset() == 0 && f.getLen() == 1 && fi.available() == 0);
    System.out.println(ok ? "SELFTEST OK" : "SELFTEST FAILED");
    return ok;
  }
}
