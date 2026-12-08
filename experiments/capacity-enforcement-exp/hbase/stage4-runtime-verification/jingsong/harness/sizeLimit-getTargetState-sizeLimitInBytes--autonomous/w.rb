java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.util.Bytes
tn = TableName.valueOf(ENV['TBL']); max_mb = ENV['MAXMB'].to_i
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
tbl = conn.getTable(tn); adm = conn.getAdmin
rnd = java.util.Random.new(42); acc = 0; i = 0
(1..max_mb).each do |mb|
  puts_ = java.util.ArrayList.new
  16.times do
    v = Java::byte[65536].new; rnd.nextBytes(v)
    p = Put.new(Bytes.toBytes(format('r%09d', i))); i += 1
    p.addColumn(Bytes.toBytes('f'), Bytes.toBytes('q'), v); puts_.add(p)
  end
  begin
    tbl.put(puts_); acc += 1
  rescue Java::JavaIo::IOException => e
    STDOUT.puts "#{Time.now.to_f} REJECTED at batch #{mb}: #{e.message[0, 200]}"; break
  end
  adm.flush(tn) if mb % 4 == 0
  STDOUT.puts "#{Time.now.to_f} accepted_mb=#{acc}" if mb % 16 == 0
  sleep 0.5
end
adm.flush(tn); STDOUT.puts "DONE accepted_mb=#{acc}"
tbl.close; adm.close; conn.close
