// Known-answer check of the cluster heap-dump instrument (jhat OQL with referrers), before the freeze.
// Holds: a byte[9437184] as the value of a shaded-Guava LoadingCache built like DictionaryCache.CACHE,
// a ByteArrayOutputStream whose buffer is byte[16777216], and a byte[1048576] (below the 8 MiB threshold).
// Expected OQL rows: 9437184 referenced by ...cache.LocalCache$StrongValueReference; 16777216 by java.io.ByteArrayOutputStream.
import java.io.ByteArrayOutputStream;
import java.util.concurrent.TimeUnit;
import org.apache.hbase.thirdparty.com.google.common.cache.CacheBuilder;
import org.apache.hbase.thirdparty.com.google.common.cache.CacheLoader;
import org.apache.hbase.thirdparty.com.google.common.cache.LoadingCache;

public class HoldBytes {
  public static void main(String[] a) throws Exception {
    LoadingCache<String, byte[]> c = CacheBuilder.newBuilder().maximumSize(100)
      .expireAfterAccess(10, TimeUnit.MINUTES).build(new CacheLoader<String, byte[]>() {
        @Override
        public byte[] load(String s) {
          return new byte[9437184];
        }
      });
    c.get("k");
    ByteArrayOutputStream bo = new ByteArrayOutputStream(16777216);
    bo.write(1);
    byte[] small = new byte[1048576];
    System.out.println("READY " + c.size() + " " + bo.size() + " " + small.length);
    Thread.sleep(Long.parseLong(a[0]) * 1000L);
    System.out.println("END " + c.getIfPresent("k").length + bo.size() + small.length);
  }
}
