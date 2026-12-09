package org.apache.hadoop.hbase.ipc;

import java.io.*;
import java.net.Socket;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.hbase.shaded.protobuf.ProtobufUtil;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.ConnectionHeader;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.RequestHeader;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.ResponseHeader;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.UserInformation;

/** Raw HBase RPC client: announces a frame of length L (bytes after the 4-byte prefix), sends B bytes of it. */
public class O56StallSender implements Closeable {
  private final Socket sock;
  private final AtomicLong written = new AtomicLong();
  private volatile String response = "none";

  /** param: optional varint-delimited request param appended after the header (null = none). */
  public O56StallSender(String host, int port, String service, String method, long frameLen,
      long bodyBytes, byte[] param) throws IOException {
    sock = new Socket(host, port);
    sock.setTcpNoDelay(true);
    final DataOutputStream out =
      new DataOutputStream(new BufferedOutputStream(sock.getOutputStream(), 65536));
    out.write(new byte[] { 'H', 'B', 'a', 's', 0, 80 }); // preamble: RPC_HEADER, version 0, SIMPLE (80)
    ConnectionHeader ch = ConnectionHeader.newBuilder()
      .setUserInfo(UserInformation.newBuilder().setEffectiveUser(System.getProperty("user.name")))
      .setServiceName(service).setVersionInfo(ProtobufUtil.getVersionInfo()).build();
    out.writeInt(ch.getSerializedSize());
    ch.writeTo(out);
    out.flush();
    ByteArrayOutputStream hp = new ByteArrayOutputStream();
    RequestHeader.newBuilder().setCallId(1).setMethodName(method).setRequestParam(true).build()
      .writeDelimitedTo(hp);
    if (param != null) hp.write(param);
    final byte[] head = hp.toByteArray();
    if (bodyBytes < head.length) throw new IllegalArgumentException("B < header length " + head.length);
    Thread writer = new Thread(() -> {
      try {
        out.writeInt((int) frameLen); // frameLen <= 2^31-1 in all arms
        out.write(head);
        written.set(4 + head.length);
        byte[] zeros = new byte[65536];
        long left = bodyBytes - head.length;
        while (left > 0) {
          int n = (int) Math.min(zeros.length, left);
          out.write(zeros, 0, n);
          left -= n;
          written.addAndGet(n);
        }
        out.flush();
      } catch (IOException e) {
        System.out.println("WRITE_STOPPED after " + written.get() + " bytes: " + e);
      }
    }, "o56-writer");
    Thread reader = new Thread(() -> {
      try {
        DataInputStream in = new DataInputStream(new BufferedInputStream(sock.getInputStream()));
        in.readInt(); // total response length
        ResponseHeader rh = ResponseHeader.parseDelimitedFrom(in);
        response = rh.hasException() ? "EXCEPTION " + rh.getException().getExceptionClassName()
          : "OK callId=" + rh.getCallId();
      } catch (IOException e) {
        response = "EOF/" + e.getClass().getSimpleName();
      }
    }, "o56-reader");
    writer.setDaemon(true);
    reader.setDaemon(true);
    writer.start();
    reader.start();
  }

  public String response() { return response; }
  public long written() { return written.get(); }
  @Override public void close() throws IOException { sock.close(); }

  /** args: host port service method L B K holdSeconds */
  public static void main(String[] a) throws Exception {
    String host = a[0]; int port = Integer.parseInt(a[1]);
    long L = Long.parseLong(a[4]), B = Long.parseLong(a[5]);
    int k = Integer.parseInt(a[6]); int hold = Integer.parseInt(a[7]);
    List<O56StallSender> cs = new ArrayList<>();
    for (int i = 0; i < k; i++) cs.add(new O56StallSender(host, port, a[2], a[3], L, B, null));
    for (int s = 0; s < hold; s++) {
      Thread.sleep(1000);
      StringBuilder sb = new StringBuilder("t=" + (s + 1));
      for (int i = 0; i < k; i++) sb.append(" c").append(i).append(":written=")
        .append(cs.get(i).written()).append(",resp=").append(cs.get(i).response());
      System.out.println(sb);
    }
    for (O56StallSender c : cs) c.close();
    System.out.println("CLOSED");
  }
}
