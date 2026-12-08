import org.apache.hadoop.hbase.client.Durability;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.util.Bytes;
// Pre-freeze arithmetic helper (o11): Put.heapSize() and the serialized cell length of the design's Puts.
// A workload input taken from the pinned code, not an observable of the claim.
public class HCalc {
  public static void main(String[] a) {
    byte[][] keys = { Bytes.toBytes("DUMMY_BYTES_1"), Bytes.toBytes("DUMMY_BYTES_2"), Bytes.toBytes("DUMMY_BYTES_3") };
    // unit tier (B2c): row cycles DUMMY_BYTES_1/2/3, family DUMMY_BYTES_1, qualifier Bytes.toBytes(i), 10,240-byte value
    for (int i : new int[] { 0, 1, 2, 3071 }) {
      Put p = new Put(keys[i % 3]).addColumn(keys[0], Bytes.toBytes(i), new byte[10240]);
      System.out.println("HCALC unit i=" + i + " h=" + p.heapSize());
    }
    // cluster tier (B3c): PE SequentialWrite/RandomWrite Put: row = PE format(i) (26 bytes), family info0, qualifier "0",
    // 10,240-byte value, SYNC_WAL (writeToWAL default true)
    for (long i : new long[] { 0, 1, 19999 }) {
      byte[] row = Bytes.toBytes(String.format("%026d", i));
      Put p = new Put(row).addColumn(Bytes.toBytes("info0"), Bytes.toBytes("0"), new byte[10240]);
      p.setDurability(Durability.SYNC_WAL);
      KeyValue kv = new KeyValue(row, Bytes.toBytes("info0"), Bytes.toBytes("0"), 1L, new byte[10240]);
      System.out.println("HCALC cluster i=" + i + " rowlen=" + row.length + " h=" + p.heapSize()
        + " kvSerialized=" + kv.getSerializedSize(true) + " codecBytes=" + (4 + kv.getSerializedSize(true)));
    }
  }
}
