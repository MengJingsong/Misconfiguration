create 't_site', 'f'
disable 't_off'
drop 't_off'
create 't_off', 'f', CONFIGURATION => {'hbase.server.keyvalue.maxsize' => '0'}
describe 't_site'
describe 't_off'
exit
