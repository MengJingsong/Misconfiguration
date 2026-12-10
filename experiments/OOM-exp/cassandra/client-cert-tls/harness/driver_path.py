"""Put the Python driver that ships inside a Cassandra distribution (lib/cassandra-driver-internal-only-*.zip) on
sys.path, so the protocol v5 message and segment encoders can be used without installing anything. Python 3.9+.
The distribution directory is taken from the CASSANDRA_HOME environment variable."""
import glob, os, sys

C = os.environ.get('CASSANDRA_HOME')


def load():
    if not C:
        raise SystemExit('set CASSANDRA_HOME to the Cassandra distribution directory (the one that contains lib/)')
    lib = os.path.join(C, 'lib')

    def find_zip(prefix):
        z = glob.glob(os.path.join(lib, prefix + '*.zip'))
        return max(z) if z else None
    cql = find_zip('cassandra-driver-internal-only-')
    if cql is None:
        raise SystemExit('no cassandra-driver-internal-only-*.zip in ' + lib)
    ver = os.path.splitext(os.path.basename(cql))[0][len('cassandra-driver-internal-only-'):]
    sys.path.insert(0, os.path.join(cql, 'cassandra-driver-' + ver))
    for pre in ('pure_sasl-', 'wcwidth-', 'pyasyncore-'):
        z = find_zip(pre)
        if z:
            sys.path.insert(0, z)
