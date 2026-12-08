import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.ClassSize;
// Instrument check (before freeze): the deterministic Mutation.heapSize() of the two workloads' puts.
public class HeapSizeCheck {
  public static void main(String[] a) {
    byte[] cf = Bytes.toBytes("f"), cq = Bytes.toBytes("q");
    long hu = new Put(Bytes.toBytes(String.format("row%08d", 0))).addColumn(cf, cq, new byte[1024]).heapSize();
    long hc = new Put(Bytes.toBytes(String.format("row%09d", 0))).addColumn(cf, cq, new byte[10240]).heapSize();
    long hw = new Put(Bytes.toBytes(String.format("warm%04d", 0))).addColumn(cf, cq, new byte[10240]).heapSize();
    System.out.println("UNIT_h=" + hu + " CLUSTER_h=" + hc + " WARM_h=" + hw
      + " REFERENCE=" + ClassSize.REFERENCE + " ARRAY=" + ClassSize.ARRAY + " useUnsafeLayout=" + ClassSize.useUnsafeLayout());
  }
}
