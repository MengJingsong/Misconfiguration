import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;
public class SlowReaderGets {
  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.rpc.timeout", 600000);
    conf.setInt("hbase.client.operation.timeout", 600000);
    int k = Integer.parseInt(a[1]);
    Semaphore sem = new Semaphore(k);
    AtomicLong ok = new AtomicLong(), err = new AtomicLong();
    try (AsyncConnection c = ConnectionFactory.createAsyncConnection(conf).get()) {
      AsyncTable<?> t = c.getTable(TableName.valueOf(a[0]));
      Get g = new Get(Bytes.toBytes("r"));
      long last = System.currentTimeMillis();
      while (true) {
        sem.acquire();
        t.get(g).whenComplete((r, e) -> { if (e == null) ok.incrementAndGet(); else err.incrementAndGet(); sem.release(); });
        if (System.currentTimeMillis() - last >= 1000) {
          System.out.println(System.currentTimeMillis() + " ok=" + ok + " err=" + err); last = System.currentTimeMillis();
        }
      }
    }
  }
}
