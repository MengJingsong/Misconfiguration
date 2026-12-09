t = get_table('t3')
r = t.table.get(org.apache.hadoop.hbase.client.Get.new('c1'.to_java_bytes))
v = r.getValue('f'.to_java_bytes, 'q'.to_java_bytes)
puts "GOTLEN c1 #{v.nil? ? -1 : v.length}"
exit
