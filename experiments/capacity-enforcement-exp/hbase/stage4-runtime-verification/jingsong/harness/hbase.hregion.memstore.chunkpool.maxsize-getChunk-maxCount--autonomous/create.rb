# order 66 (B3e step 4 as amended A6): create the 120-region table and list its regions (encoded name, start key)
create 't', 'f', {NUMREGIONS => 120, SPLITALGO => 'HexStringSplit'}
c = org.apache.hadoop.hbase.client.ConnectionFactory.createConnection(org.apache.hadoop.hbase.HBaseConfiguration.create)
rs = c.getAdmin.getRegions(org.apache.hadoop.hbase.TableName.valueOf('t'))
rs.each { |r| puts "REGION #{r.getEncodedName} #{org.apache.hadoop.hbase.util.Bytes.toStringBinary(r.getStartKey)}" }
puts "REGION-COUNT #{rs.size}"
c.close
exit
