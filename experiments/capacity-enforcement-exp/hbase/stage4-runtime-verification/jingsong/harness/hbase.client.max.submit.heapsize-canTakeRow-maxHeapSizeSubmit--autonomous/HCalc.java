import org.apache.hadoop.hbase.client.Durability;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.util.Bytes;
// Pre-freeze arithmetic helper (o10): Put.heapSize() of the design's Puts. A workload input, not an observable.
public class HCalc {
  public static void main(String[] a) {
    byte[] f = Bytes.toBytes("f"), q = Bytes.toBytes("q");
    // unit tier (B2c): row = [bucket byte] + Bytes.toBytes(i), 10,000-byte value
    for (int i : new int[] { 0, 1, 25999 }) {
      Put p = new Put(Bytes.add(new byte[] { (byte) (i % 4) }, Bytes.toBytes(i))).addColumn(f, q, new byte[10000]);
      System.out.println("HCALC unit i=" + i + " h=" + p.heapSize());
    }
    // U5 big Put (A-amended): 8 cells x 1,048,576-byte values, qualifiers q0..q7
    Put big = new Put(Bytes.add(new byte[] { 0 }, Bytes.toBytes(-1)));
    for (int k = 0; k < 8; k++) big.addColumn(f, Bytes.toBytes("q" + k), new byte[1048576]);
    System.out.println("HCALC big h=" + big.heapSize());
    // cluster tier (B3c): row = ['a' + i % buckets] + Bytes.toBytes(i), SKIP_WAL
    for (int i : new int[] { 0, 1, 25999 }) {
      Put p = new Put(Bytes.add(new byte[] { (byte) ('a' + i % 2) }, Bytes.toBytes(i))).addColumn(f, q, new byte[10000]);
      p.setDurability(Durability.SKIP_WAL);
      System.out.println("HCALC cluster i=" + i + " h=" + p.heapSize());
    }
  }
}
