# Loader of the case file's B3c (unchanged logic): NCELLS Puts, 8-byte row key (long i), f:q, VLEN-byte value,
# through a BufferedMutator. Prints LOADED <n> <seconds> at the end (added for the run log).
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.util.Bytes
n = ENV['NCELLS'].to_i; vlen = ENV['VLEN'].to_i
t0 = Time.now
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
bm = conn.getBufferedMutator(TableName.valueOf(ENV['TABLE']))
f = Bytes.toBytes('f'); q = Bytes.toBytes('q'); v = Java::byte[vlen].new
n.times { |i| p = Put.new(Bytes.java_send(:toBytes, [Java::long], i)); p.addColumn(f, q, v); bm.mutate(p) }
bm.close; conn.close
puts "LOADED #{n} table=#{ENV['TABLE']} seconds=#{(Time.now - t0).round(1)}"
exit
