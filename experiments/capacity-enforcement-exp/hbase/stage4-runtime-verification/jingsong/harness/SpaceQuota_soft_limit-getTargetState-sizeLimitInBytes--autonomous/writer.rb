java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.util.Bytes
tn = TableName.valueOf(ENV['TBL']); maxb = ENV['MAX_BATCHES'].to_i; per = ENV['PERIOD_S'].to_f
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
table = conn.getTable(tn); admin = conn.getAdmin; rnd = java.util.Random.new(42); row = 0
fam = Bytes.toBytes('f'); q = Bytes.toBytes('q')
(1..maxb).each do |b|
  t0 = Time.now; list = java.util.ArrayList.new
  40.times { v = Java::byte[102400].new; rnd.nextBytes(v)
             p = Put.new(Bytes.toBytes(format('%012d', row))); p.addColumn(fam, q, v); list.add(p); row += 1 }
  begin
    table.put(list); admin.flush(tn)
    puts "#{Time.now.to_f},#{b},#{b * 4096000},ok"
  rescue Java::JavaLang::Exception => e
    puts "#{Time.now.to_f},#{b},#{(b - 1) * 4096000},REJECTED #{e.toString[0, 300]}"; break
  end
  s = per - (Time.now - t0); sleep(s) if s > 0
end
table.close; conn.close
