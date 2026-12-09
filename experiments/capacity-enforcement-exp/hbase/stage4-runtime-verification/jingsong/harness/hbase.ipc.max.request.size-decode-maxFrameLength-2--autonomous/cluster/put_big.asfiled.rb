java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.util.Bytes
n = ENV['NCELLS'].to_i
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
t = conn.getTable(TableName.valueOf('o56'))
val = Java::byte[1048576].new
java.util.Random.new(42).nextBytes(val)
p = Put.new(Bytes.toBytes("row-#{n}-#{java.lang.System.nanoTime}"))
n.times { |i| p.addColumn(Bytes.toBytes('f'), Bytes.toBytes("q#{i}"), val) }
t0 = java.lang.System.currentTimeMillis
begin
  t.put(p)
  puts "RESULT ok ncells=#{n} ms=#{java.lang.System.currentTimeMillis - t0}"
rescue java.lang.Throwable => e
  puts "RESULT fail ncells=#{n} ms=#{java.lang.System.currentTimeMillis - t0} #{e.java_class.name}: #{e.message.to_s[0, 300]}"
end
t.close
conn.close
exit
