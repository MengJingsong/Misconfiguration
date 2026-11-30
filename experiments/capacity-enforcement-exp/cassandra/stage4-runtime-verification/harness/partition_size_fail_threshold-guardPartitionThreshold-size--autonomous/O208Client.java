import com.datastax.driver.core.*;
import java.nio.ByteBuffer;
import java.util.*;

public class O208Client {
    public static void main(String[] a) {
        String mode = a[0], user = a[1], pass = a[2];
        int n = a.length > 3 ? Integer.parseInt(a[3]) : 0, size = a.length > 4 ? Integer.parseInt(a[4]) : 0;
        Cluster cl = Cluster.builder().addContactPoint("127.0.0.1").withPort(19042).withCredentials(user, pass)
                            .withSocketOptions(new SocketOptions().setReadTimeoutMillis(120000)).build();
        Session s = cl.connect();
        Random r = new Random(208);
        int ok = 0, rej = 0; String err = null;
        switch (mode) {
            case "setup":
                s.execute("CREATE ROLE IF NOT EXISTS o208 WITH PASSWORD = 'o208' AND LOGIN = true");
                s.execute("CREATE KEYSPACE IF NOT EXISTS s3o208 WITH replication = {'class':'SimpleStrategy','replication_factor':1}");
                s.execute("CREATE TABLE IF NOT EXISTS s3o208.big (k int, c int, v blob, PRIMARY KEY (k, c)) WITH compression = {'enabled':'false'}");
                s.execute("CREATE TABLE IF NOT EXISTS s3o208.coll (k int PRIMARY KEY, l list<blob>) WITH compression = {'enabled':'false'}");
                s.execute("GRANT ALL PERMISSIONS ON KEYSPACE s3o208 TO o208");
                break;
            case "truncate":
                s.execute("TRUNCATE s3o208.big"); s.execute("TRUNCATE s3o208.coll"); break;
            case "rows": {
                PreparedStatement p = s.prepare("INSERT INTO s3o208.big (k, c, v) VALUES (1, ?, ?)");
                for (int i = 0; i < n; i++) { byte[] b = new byte[size]; r.nextBytes(b);
                    try { s.execute(p.bind(i, ByteBuffer.wrap(b))); ok++; } catch (Exception e) { rej++; if (err == null) err = e.toString(); } }
                break; }
            case "append": {
                PreparedStatement p = s.prepare("UPDATE s3o208.coll SET l = l + ? WHERE k = 1");
                for (int i = 0; i < n; i++) { byte[] b = new byte[size]; r.nextBytes(b);
                    try { s.execute(p.bind(Collections.singletonList(ByteBuffer.wrap(b)))); ok++; } catch (Exception e) { rej++; if (err == null) err = e.toString(); } }
                break; }
            case "whole": {
                List<ByteBuffer> l = new ArrayList<>();
                for (int i = 0; i < n; i++) { byte[] b = new byte[size]; r.nextBytes(b); l.add(ByteBuffer.wrap(b)); }
                try { s.execute(s.prepare("INSERT INTO s3o208.coll (k, l) VALUES (1, ?)").bind(l)); ok++; } catch (Exception e) { rej++; err = e.toString(); }
                break; }
            case "count": {
                long rows = s.execute("SELECT count(*) FROM s3o208.big WHERE k = 1").one().getLong(0);
                Row row = s.execute("SELECT l FROM s3o208.coll WHERE k = 1").one();
                System.out.println("O208COUNT rows=" + rows + " listItems=" + (row == null ? 0 : row.getList(0, ByteBuffer.class).size()));
                break; }
        }
        System.out.println("O208CLIENT mode=" + mode + " ok=" + ok + " rejected=" + rej + " firstErr=" + err);
        cl.close();
    }
}
