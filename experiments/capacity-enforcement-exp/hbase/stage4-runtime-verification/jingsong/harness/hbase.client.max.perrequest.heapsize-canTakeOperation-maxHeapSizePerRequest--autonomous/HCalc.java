import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.client.Durability;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.util.Bytes;
// Stage-4 harness o13, pre-freeze arithmetic helper: Put.heapSize() (the checker's operand, SimpleRequestController.java:170)
// and the serialized cell length (KeyValueCodec cell block: 4-byte length + KeyValue without tags) of the design's Puts.
// A workload input from the pinned code, not an observable of the claim.
public class HCalc {
  public static void main(String[] a) {
    // unit tier (B2c): row "a%07d"/"n%07d" (8 bytes), family cf, qualifier q, 10,000-byte value
    for (String r : new String[] { String.format("a%07d", 0), String.format("n%07d", 3199) }) {
      byte[] row = Bytes.toBytes(r);
      Put p = new Put(row).addColumn(Bytes.toBytes("cf"), Bytes.toBytes("q"), new byte[10000]);
      KeyValue kv = new KeyValue(row, Bytes.toBytes("cf"), Bytes.toBytes("q"), 1L, new byte[10000]);
      System.out.println("HCALC unit row=" + r + " rowlen=" + row.length + " h=" + p.heapSize()
        + " kvSerialized=" + kv.getSerializedSize(false) + " codecBytes=" + (4 + kv.getSerializedSize(false)));
    }
    // cluster tier (B3c): PE sequentialWrite Put: row = PE format(i) (26 digits), family info0, qualifier "0",
    // 10,000-byte value, SYNC_WAL (PerformanceEvaluation.java:2400-2425)
    for (long i : new long[] { 0, 1, 79999 }) {
      byte[] row = Bytes.toBytes(String.format("%026d", i));
      Put p = new Put(row).addColumn(Bytes.toBytes("info0"), Bytes.toBytes("0"), new byte[10000]);
      p.setDurability(Durability.SYNC_WAL);
      KeyValue kv = new KeyValue(row, Bytes.toBytes("info0"), Bytes.toBytes("0"), 1L, new byte[10000]);
      System.out.println("HCALC cluster i=" + i + " rowlen=" + row.length + " h=" + p.heapSize()
        + " kvSerialized=" + kv.getSerializedSize(false) + " codecBytes=" + (4 + kv.getSerializedSize(false)));
    }
  }
}
