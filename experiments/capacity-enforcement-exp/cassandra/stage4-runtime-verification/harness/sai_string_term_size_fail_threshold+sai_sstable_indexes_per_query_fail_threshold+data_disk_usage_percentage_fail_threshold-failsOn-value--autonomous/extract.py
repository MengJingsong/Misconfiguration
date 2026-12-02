# S4-A1(b): VERIFY lines from the ant testsome log (prefix up to "VERIFY," stripped). If a line turns out to be split over
# several log lines, that is handled after the run and recorded in results section 3.
import sys
for line in open(sys.argv[1], errors='replace'):
    i = line.find('VERIFY,')
    if i >= 0:
        print(line[i:].rstrip('\n'))
