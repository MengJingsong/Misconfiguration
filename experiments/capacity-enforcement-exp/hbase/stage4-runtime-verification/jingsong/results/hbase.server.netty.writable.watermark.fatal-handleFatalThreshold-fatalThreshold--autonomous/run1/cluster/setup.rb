create 't49', 'f'
put 't49', 'r', 'f:q', 'x' * 1048576
flush 't49'
puts "VALUELEN=" + get_table('t49').table.get(org.apache.hadoop.hbase.client.Get.new('r'.to_java_bytes)).getValue('f'.to_java_bytes, 'q'.to_java_bytes).length.to_s
exit
