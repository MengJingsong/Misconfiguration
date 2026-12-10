create 'i_site', 'f'
disable 'i_off'
drop 'i_off'
create 'i_off', 'f', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '0'}
describe 'i_site'
describe 'i_off'
exit
