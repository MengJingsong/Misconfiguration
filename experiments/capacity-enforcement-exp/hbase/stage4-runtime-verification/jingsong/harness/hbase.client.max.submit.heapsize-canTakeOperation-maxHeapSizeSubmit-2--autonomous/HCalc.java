import org.apache.hadoop.hbase.client.Durability;
import org.apache.hadoop.hbase.ExtendedCell;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.util.Bytes;
// Stage-4 harness o12, pre-freeze arithmetic helper: Put.heapSize() of the design's Puts (a workload input, not an
// observable). Unit tier (B2c): row DUMMY_BYTES_1 / DUMMY_BYTES_3, family DUMMY_BYTES_1, qualifier Bytes.toBytes(i),
// 10,000-byte value. Cluster tier (B3c): PerformanceEvaluation sequentialWrite row format(i) (26 bytes), family
// "info0", qualifier "0", 10,000-byte value, SYNC_WAL.
public class HCalc {
  public static void main(String[] a) {
    byte[] d1 = Bytes.toBytes("DUMMY_BYTES_1"), d3 = Bytes.toBytes("DUMMY_BYTES_3");
    for (int i : new int[] { 0, 1, 799 }) {
      Put p1 = new Put(d1).addColumn(d1, Bytes.toBytes(i), new byte[10000]);
      Put p3 = new Put(d3).addColumn(d1, Bytes.toBytes(i), new byte[10000]);
      System.out.println("HCALC unit i=" + i + " h1=" + p1.heapSize() + " h3=" + p3.heapSize());
    }
    for (long i : new long[] { 0, 1, 9999 }) {
      byte[] row = new byte[26];
      long d = i;
      for (int k = 25; k >= 0; k--) { row[k] = (byte) ((d % 10) + '0'); d /= 10; }
      Put p = new Put(row).addColumn(Bytes.toBytes("info0"), Bytes.toBytes("0"), new byte[10000]);
      p.setDurability(Durability.SYNC_WAL);
      System.out.println("HCALC pe i=" + i + " h=" + p.heapSize() + " cellSerializedLen=" + ((ExtendedCell) p.get(Bytes.toBytes("info0"), Bytes.toBytes("0")).get(0)).getSerializedSize(false));
    }
  }
}
