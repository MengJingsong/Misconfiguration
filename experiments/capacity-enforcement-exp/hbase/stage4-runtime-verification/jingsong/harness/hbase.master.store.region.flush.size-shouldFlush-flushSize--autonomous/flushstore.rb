# Order 57: force a flush of the master local region (Admin.flushMasterStore -> HMaster.flushMasterStore).
conn = org.apache.hadoop.hbase.client.ConnectionFactory.createConnection(org.apache.hadoop.hbase.HBaseConfiguration.create)
begin
  conn.getAdmin.flushMasterStore
  puts "FLUSHSTORE-DONE #{Time.now.to_f}"
ensure
  conn.close
end
exit
