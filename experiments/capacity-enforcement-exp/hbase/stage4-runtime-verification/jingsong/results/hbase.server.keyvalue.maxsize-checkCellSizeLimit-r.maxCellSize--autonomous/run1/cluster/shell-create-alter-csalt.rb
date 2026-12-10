create 'csalt', 'f'
alter 'csalt', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '1048576'}
describe 'csalt'
exit
