# Instrument check for runbook defect 1 (A8): the filed w.rb without `include Java`, up to (not including) the connection.
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.util.Bytes
tn = TableName.valueOf('qcap_check'); i = 0
rnd = java.util.Random.new(42)
puts_ = java.util.ArrayList.new
16.times do
  v = Java::byte[65536].new; rnd.nextBytes(v)
  p = Put.new(Bytes.toBytes(format('r%09d', i))); i += 1
  p.addColumn(Bytes.toBytes('f'), Bytes.toBytes('q'), v); puts_.add(p)
end
STDOUT.puts "#{Time.now.to_f} CHECK built #{puts_.size} puts, heapSize of first #{puts_.get(0).heapSize}, table #{tn}"
begin
  raise java.io.IOException.new('probe')
rescue Java::JavaIo::IOException => e
  STDOUT.puts "CHECK rescue ok: #{e.message[0, 200]}"
end
