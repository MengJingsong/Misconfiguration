"""S1: one-line summary of a jstack/Thread.print of the NameNode (design §2.6 'Overlap'): per IPC handler, its phase in
the batched call. Usage: jsum.py <epoch_ms> < threads.txt. Prints: epoch_ms handlers=N lockwait=a build=b convert=c
serialize=d write=e other=f idle=g"""
import sys, re
txt = sys.stdin.read()
blocks = re.split(r"\n(?=\")", txt)
c = dict(handlers=0, lockwait=0, build=0, convert=0, serialize=0, write=0, other=0, idle=0)
for b in blocks:
    if not b.startswith('"IPC Server handler'):
        continue
    c["handlers"] += 1
    if "FSNamesystem.getBatchedListing" in b:
        if re.search(r"FSNamesystemLock\.readLock|ReentrantReadWriteLock\$ReadLock\.lock|AbstractQueuedSynchronizer\.acquireShared", b.split("FSNamesystem.getBatchedListing")[0]):
            c["lockwait"] += 1
        else:
            c["build"] += 1
    elif "ServerSideTranslatorPB.getBatchedListing" in b:
        c["convert"] += 1
    elif "setupResponse" in b:
        c["serialize"] += 1
    elif "processResponse" in b or "channelWrite" in b or "doRespond" in b:
        c["write"] += 1
    elif "CallQueueManager.take" in b or "LinkedBlockingQueue.take" in b or "FairCallQueue.take" in b:
        c["idle"] += 1
    else:
        c["other"] += 1
print(sys.argv[1], " ".join("%s=%d" % kv for kv in c.items()))
