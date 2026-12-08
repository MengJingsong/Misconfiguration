# B3c workload script of the case file (as filed), run with: MODE=... T=... N=... VS=... hbase shell -n wl.rb
# Stage-4 additions (A5): a "wrote_rows=" line after a write, so the log shows the write completed.
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.client.Get
java_import org.apache.hadoop.hbase.util.Bytes
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
t = conn.getTable(TableName.valueOf(ENV['T']))
n = ENV['N'].to_i; vs = ENV['VS'].to_i
fam = Bytes.toBytes('f'); q = Bytes.toBytes('q')
if ENV['MODE'] == 'write'
  v = Java::byte[vs].new; java.util.Random.new(42).nextBytes(v)
  n.times { |i| pu = Put.new(Bytes.toBytes('r%05d' % i)); pu.addColumn(fam, q, v); t.put(pu) }
  puts "wrote_rows=#{n}"
else
  got = 0
  n.times { |i| g = Get.new(Bytes.toBytes('r%05d' % i)); g.setCacheBlocks(true); got += t.get(g).getValue(fam, q).length }
  puts "read_bytes=#{got}"
end
t.close; conn.close
exit
