CREATE KEYSPACE IF NOT EXISTS cdcks WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};
CREATE TABLE IF NOT EXISTS cdcks.t (k bigint PRIMARY KEY, v blob) WITH cdc = true;
CREATE TABLE IF NOT EXISTS cdcks.plain (k int PRIMARY KEY, v text) WITH cdc=false;
