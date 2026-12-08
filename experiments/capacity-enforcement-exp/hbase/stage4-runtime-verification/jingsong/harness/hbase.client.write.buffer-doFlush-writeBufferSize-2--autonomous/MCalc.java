import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.util.Bytes;
// Pre-freeze arithmetic helper: Put.heapSize() of the two workloads' Puts (an input of the design, not an observable).
public class MCalc {
  public static void main(String[] a) {
    for (int vs : new int[] { 1000, 65536 }) {
      Put p = new Put(Bytes.toBytes(String.format("r%010d", 0))).addColumn(Bytes.toBytes("f"), Bytes.toBytes("q"), new byte[vs]);
      System.out.println("MCALC value=" + vs + " m=" + p.heapSize());
    }
  }
}
