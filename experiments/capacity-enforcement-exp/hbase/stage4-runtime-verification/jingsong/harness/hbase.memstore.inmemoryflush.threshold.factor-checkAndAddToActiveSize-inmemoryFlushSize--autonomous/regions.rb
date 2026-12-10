# Order 71: list the encoded region names of table ENV['TABLE'] (used to select its log lines and JMX key)
c = org.apache.hadoop.hbase.client.ConnectionFactory.createConnection(org.apache.hadoop.hbase.HBaseConfiguration.create)
rs = c.getAdmin.getRegions(org.apache.hadoop.hbase.TableName.valueOf(ENV['TABLE']))
rs.each { |r| puts "REGION #{ENV['TABLE']} #{r.getEncodedName}" }
puts "REGION-COUNT #{rs.size}"
c.close
exit
