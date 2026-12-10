# Order 71: B3a load script as filed (BufferedMutator, N puts of row %010d, f:q, 1024-byte value), plus one timing line.
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.util.Bytes
t = ENV['TABLE']; n = ENV['N'].to_i; start = (ENV['START'] || '0').to_i
t0 = Time.now.to_f
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
m = conn.getBufferedMutator(TableName.valueOf(t))
fam = Bytes.toBytes('f'); q = Bytes.toBytes('q'); v = Java::byte[1024].new
(start...(start + n)).each do |i|
  p = Put.new(Bytes.toBytes('%010d' % i)); p.addColumn(fam, q, v); m.mutate(p)
end
m.flush; m.close; conn.close
puts "LOADED #{n} into #{t}"
puts "LOAD-TIME #{t} start=#{t0} end=#{Time.now.to_f} mutator=#{m.java_class.name rescue m.class}"
exit
