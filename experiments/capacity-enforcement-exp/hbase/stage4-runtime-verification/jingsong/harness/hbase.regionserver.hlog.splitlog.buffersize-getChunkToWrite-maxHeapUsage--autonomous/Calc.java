// o110: accounted heap per WAL entry and KeyValue.heapSize for the PE cells of the cluster tier (B3c), from HBase's own code.
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.ClassSize;
import org.apache.hadoop.hbase.wal.WALEdit;
public class Calc {
  public static void main(String[] a) {
    for (int v : new int[] { 10240, 100 }) {
      byte[] row = new byte[26];
      KeyValue kv = new KeyValue(row, Bytes.toBytes("info0"), Bytes.toBytes("0"), 1L, KeyValue.Type.Put, new byte[v]);
      // as decoded from the WAL: new KeyValue(bytes,0,len) of the serialized cell
      byte[] ser = new byte[kv.getSerializedSize(true)];
      System.arraycopy(kv.getBuffer(), kv.getOffset(), ser, 0, ser.length);
      KeyValue dec = new KeyValue(ser, 0, ser.length);
      WALEdit e = new WALEdit(); e.add(dec);
      long acc = e.heapSize() + ClassSize.align(2 * ClassSize.REFERENCE);
      System.out.println("valueLen=" + v + " kvLen=" + ser.length + " kvHeap=" + dec.heapSize() + " entryAccounted=" + acc
        + " ARRAYLIST=" + ClassSize.ARRAYLIST + " REF=" + ClassSize.REFERENCE);
    }
  }
}
