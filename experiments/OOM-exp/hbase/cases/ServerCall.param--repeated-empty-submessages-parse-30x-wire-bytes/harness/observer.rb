# hbase:B4 observer (design §2.6; records harm to others, not an arm). Run: HADOOP_USER_NAME=victim hbase shell -n observer.rb
# env: B4_OBS_MODE=get|list, B4_OBS_LOG=<file>, B4_STOP=<stopfile>, B4_OBS_VLEN (default 10; 1024 for I1-thru).
# Creates 'b4obs' (f, r1 = B4_OBS_VLEN-byte value) first if absent; in get mode with B4_OBS_VLEN > 10 every sample is a put of
# r1 followed by a get (the stock-client put/get of I1-thru).
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Get
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.client.TableDescriptorBuilder
java_import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder
java_import org.apache.hadoop.hbase.util.Bytes
mode = ENV['B4_OBS_MODE'] || 'get'
out = File.open(ENV['B4_OBS_LOG'], 'a'); out.sync = true
stop = ENV['B4_STOP']
vlen = (ENV['B4_OBS_VLEN'] || '10').to_i
val = Bytes.toBytes('a' * vlen)
def now; (Time.now.to_f * 1000).to_i; end
tn = TableName.valueOf('b4obs')
setup = HBaseConfiguration.create
c0 = ConnectionFactory.createConnection(setup)
a0 = c0.getAdmin
unless a0.tableExists(tn)
  a0.createTable(TableDescriptorBuilder.newBuilder(tn).setColumnFamily(ColumnFamilyDescriptorBuilder.of('f')).build)
end
t0 = c0.getTable(tn)
t0.put(Put.new(Bytes.toBytes('r1')).addColumn(Bytes.toBytes('f'), Bytes.toBytes('q'), val))
t0.close; a0.close; c0.close
out.puts "#{now} SETUP_DONE user=#{org.apache.hadoop.hbase.security.User.getCurrent.getShortName}"
conf = HBaseConfiguration.create
conf.set('hbase.client.retries.number', '1')
conf.set('hbase.rpc.timeout', '2000')
conf.set('hbase.client.operation.timeout', '3000')
conn = ConnectionFactory.createConnection(conf)
until File.exist?(stop)
  t = now
  begin
    if mode == 'list'
      adm = conn.getAdmin
      n = adm.listTableNames.length
      adm.close
      res = "OK tables=#{n}"
    else
      tbl = conn.getTable(tn)
      tbl.put(Put.new(Bytes.toBytes('r1')).addColumn(Bytes.toBytes('f'), Bytes.toBytes('q'), val)) if vlen > 10
      r = tbl.get(Get.new(Bytes.toBytes('r1')))
      tbl.close
      res = r.isEmpty ? "EMPTY" : "OK len=#{r.value.length}"
    end
  rescue Exception => e
    ex = e.respond_to?(:java_class) ? e.java_class.name : e.class.name
    cause = (e.respond_to?(:getCause) && e.getCause) ? e.getCause.java_class.name : ''
    res = "FAIL #{ex} #{cause}"
  end
  out.puts "#{t} #{now - t} #{res}"
  d = 1000 - (now - t)
  sleep(d / 1000.0) if d > 0
end
conn.close rescue nil
out.puts "#{now} OBS_END"
exit
