#!/usr/bin/env bash
# Builds a18-ledger.jar with JDK 8 (javac -source/-target 8, no dependencies) and the test classes.
# Usage: ./build.sh            (JAVA8_HOME overrides the JDK 8 location)
set -euo pipefail
cd "$(dirname "$0")"
J8=${JAVA8_HOME:-/usr/lib/jvm/java-8-openjdk-amd64}
rm -rf build && mkdir -p build/classes build/test-classes
"$J8/bin/javac" -version
"$J8/bin/javac" -source 8 -target 8 -encoding UTF-8 -Xlint:all -Werror -d build/classes \
  $(find src/main/java -name '*.java' | sort)
# Reproducible jar (tools/mkjar.py): fixed timestamps, sorted entries, minimal manifest.
printf 'Manifest-Version: 1.0\nImplementation-Title: a18-ledger\nImplementation-Version: F1\nCreated-By: javac 8\n' > build/MANIFEST.MF
python3 -I tools/mkjar.py build/a18-ledger.jar build/MANIFEST.MF build/classes
"$J8/bin/javac" -source 8 -target 8 -encoding UTF-8 -cp build/a18-ledger.jar -d build/test-classes \
  $(find src/test/java -name '*.java' | sort)
cp build/a18-ledger.jar a18-ledger.jar
sha256sum a18-ledger.jar | tee a18-ledger.jar.sha256
