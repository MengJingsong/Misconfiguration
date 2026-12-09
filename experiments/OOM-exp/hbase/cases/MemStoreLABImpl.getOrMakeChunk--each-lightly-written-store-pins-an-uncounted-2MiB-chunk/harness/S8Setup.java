// OOM-exp hbase:S8 stage-2 harness (design §2.5): stock HBase 2.6.7 client, default client settings.
// User from HADOOP_USER_NAME (simple auth). Two invocations per run (the JVM's user is fixed at start):
//   S8Setup victim                    as user victim: create table victim (f), load 100 rows x 1 KiB
//   S8Setup trickle <R> <families>    as user tenant: createTableAsync(trickle, families a.., split keys r00001..r{R-1}),
//                                     then wait until getAllRegionLocations() returns R located regions and the RS JMX
//                                     regionCount = R + 3; budget 30 min (exit 4 = O8 invalid run)
import java.io.InputStream;
import java.net.URL;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HRegionLocation;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.RegionLocator;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.util.Bytes;

public class S8Setup {
  static void log(String s) {
    System.out.println(System.currentTimeMillis() + " " + s);
    System.out.flush();
  }

  static long jmxRegionCount() {
    try (InputStream in = new URL(
      "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server").openStream()) {
      String s = new String(readAll(in), "UTF-8");
      Matcher m = Pattern.compile("\"regionCount\"\\s*:\\s*(\\d+)").matcher(s);
      return m.find() ? Long.parseLong(m.group(1)) : -1;
    } catch (Exception e) {
      return -2;
    }
  }

  static byte[] readAll(InputStream in) throws Exception {
    java.io.ByteArrayOutputStream b = new java.io.ByteArrayOutputStream();
    byte[] buf = new byte[65536];
    int n;
    while ((n = in.read(buf)) > 0) b.write(buf, 0, n);
    return b.toByteArray();
  }

  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    try (Connection c = ConnectionFactory.createConnection(conf); Admin admin = c.getAdmin()) {
      if (a[0].equals("victim")) {
        TableName v = TableName.valueOf("victim");
        admin.createTable(TableDescriptorBuilder.newBuilder(v)
          .setColumnFamily(ColumnFamilyDescriptorBuilder.of(Bytes.toBytes("f"))).build());
        byte[] val = new byte[1024];
        java.util.Arrays.fill(val, (byte) 0x56);
        try (Table t = c.getTable(v)) {
          java.util.List<Put> ps = new java.util.ArrayList<>();
          for (int i = 0; i < 100; i++) {
            ps.add(new Put(Bytes.toBytes(String.format("v%03d", i))).addColumn(Bytes.toBytes("f"),
              Bytes.toBytes("q"), val));
          }
          t.put(ps);
        }
        log("SETUP victim created, 100 rows x 1 KiB");
        return;
      }
      int R = Integer.parseInt(a[1]);
      int F = Integer.parseInt(a[2]);
      TableName tn = TableName.valueOf("trickle");
      TableDescriptorBuilder b = TableDescriptorBuilder.newBuilder(tn);
      for (int f = 0; f < F; f++) {
        b.setColumnFamily(ColumnFamilyDescriptorBuilder.of(Bytes.toBytes(String.valueOf((char) ('a' + f)))));
      }
      byte[][] splits = new byte[R - 1][];
      for (int i = 1; i < R; i++) splits[i - 1] = Bytes.toBytes(String.format("r%05d", i));
      long t0 = System.currentTimeMillis();
      admin.createTableAsync(b.build(), splits);
      log("SETUP trickle createTableAsync submitted R=" + R + " families=" + F);
      long deadline = t0 + 30 * 60 * 1000L;
      int lastLocated = -1;
      while (true) {
        int located = 0;
        try (RegionLocator rl = c.getRegionLocator(tn)) {
          List<HRegionLocation> locs = rl.getAllRegionLocations();
          for (HRegionLocation l : locs) {
            if (l != null && l.getServerName() != null) located++;
          }
        } catch (Exception e) {
          log("SETUP locator exception " + e);
        }
        long rc = jmxRegionCount();
        if (located != lastLocated) {
          log("SETUP progress located=" + located + " rsRegionCount=" + rc + " elapsedMs="
            + (System.currentTimeMillis() - t0));
          lastLocated = located;
        }
        if (located == R && rc == R + 3) {
          log("SETUP_DONE R=" + R + " families=" + F + " located=" + located + " rsRegionCount=" + rc
            + " elapsedMs=" + (System.currentTimeMillis() - t0));
          break;
        }
        if (System.currentTimeMillis() > deadline) {
          log("SETUP_TIMEOUT located=" + located + " rsRegionCount=" + rc);
          System.exit(4);
        }
        Thread.sleep(5000);
      }
    }
    System.exit(0);
  }
}
