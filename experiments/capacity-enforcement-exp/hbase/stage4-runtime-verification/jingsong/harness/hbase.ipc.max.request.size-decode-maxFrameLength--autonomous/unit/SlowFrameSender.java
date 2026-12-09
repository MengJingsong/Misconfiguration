/*
 * Stage-4 probe, order 48 (hbase.ipc.max.request.size-decode-maxFrameLength--autonomous). Not upstream code.
 * The SlowFrameSender of the case file's B3a, unchanged in what it sends and how it paces; amendment A2 adds only the
 * epoch-millisecond prefix "O48-SEND <ms>" to every line it prints and a "header-written" line per connection, so the
 * analysis can order sender events against the allocator samples. The cluster copy is this file without the package line.
 * args: host port service F K holdSec rateMiBps shortfallBytes
 */
package org.apache.hadoop.hbase.ipc;

import java.io.*;
import java.net.*;
import org.apache.hadoop.hbase.shaded.protobuf.ProtobufUtil;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RPCProtos.*;

public class SlowFrameSender {
  static void log(String s) {
    System.out.println("O48-SEND " + System.currentTimeMillis() + " " + s);
  }

  public static void main(String[] a) throws Exception {
    runAll(a[0], Integer.parseInt(a[1]), a[2], Long.parseLong(a[3]), Integer.parseInt(a[4]),
      Integer.parseInt(a[5]), Integer.parseInt(a[6]), Long.parseLong(a[7]));
  }

  public static void runAll(String h, int p, String svc, long F, int K, int hold, int rate, long sf)
      throws Exception {
    log("runAll start F=" + F + " K=" + K + " hold=" + hold + " rate=" + rate + " shortfall=" + sf);
    Thread[] t = new Thread[K];
    for (int i = 0; i < K; i++) {
      final int id = i;
      t[i] = new Thread(() -> {
        try {
          one(id, h, p, svc, F, hold, rate, sf);
        } catch (Exception e) {
          log("conn " + id + " ended: " + e);
        }
      });
      t[i].start();
    }
    for (Thread x : t) x.join();
    log("runAll done");
  }

  static void one(int id, String h, int p, String svc, long F, int hold, int rate, long sf)
      throws Exception {
    Socket s = new Socket(h, p);
    s.setTcpNoDelay(true);
    DataOutputStream out = new DataOutputStream(new BufferedOutputStream(s.getOutputStream(), 65536));
    DataInputStream in = new DataInputStream(s.getInputStream());
    Thread r = new Thread(() -> {
      try {
        while (true) {
          int n = in.readInt();
          byte[] b = new byte[n];
          in.readFully(b);
          ResponseHeader rh = ResponseHeader.parseDelimitedFrom(new ByteArrayInputStream(b));
          log("conn " + id + " response callId=" + rh.getCallId() + " exception="
            + (rh.hasException() ? rh.getException().getExceptionClassName() : "none"));
        }
      } catch (Exception e) {
        log("conn " + id + " closed: " + e);
      }
    });
    r.setDaemon(true);
    r.start();
    out.write(new byte[] { 'H', 'B', 'a', 's', 0, 80 });
    byte[] ch = ConnectionHeader.newBuilder()
      .setUserInfo(UserInformation.newBuilder().setEffectiveUser(System.getProperty("user.name")))
      .setServiceName(svc).setVersionInfo(ProtobufUtil.getVersionInfo()).build().toByteArray();
    out.writeInt(ch.length);
    out.write(ch);
    out.flush();
    ByteArrayOutputStream hb = new ByteArrayOutputStream();
    RequestHeader.newBuilder().setCallId(1).setMethodName("ClientService".equals(svc) ? "Mutate" : "echo")
      .setRequestParam(true).build().writeDelimitedTo(hb);
    out.writeInt((int) F); // low 32 bits = unsigned frame length
    out.write(hb.toByteArray());
    out.flush(); // length + header in one write
    log("conn " + id + " header-written F=" + F + " headerBytes=" + hb.size());
    long body = F - sf - hb.size(), sent = 0;
    byte[] z = new byte[65536];
    long t0 = System.nanoTime();
    try {
      while (sent < body) {
        int c = (int) Math.min(z.length, body - sent);
        out.write(z, 0, c);
        sent += c;
        long due = t0 + sent * 1_000_000_000L / (rate * 1048576L);
        long w = due - System.nanoTime();
        if (w > 0) Thread.sleep(w / 1_000_000, (int) (w % 1_000_000));
      }
      out.flush();
      log("conn " + id + " sent " + sent + " body bytes; holding");
      Thread.sleep(hold * 1000L);
      log("conn " + id + " hold-end");
    } catch (IOException e) {
      log("conn " + id + " write failed after " + sent + " body bytes: " + e);
    } finally {
      s.close();
    }
  }
}
