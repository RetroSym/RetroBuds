import imp, sys
f = open("E:\\btscan_test.txt", "w")
try:
    bt = imp.load_dynamic("btscan", "c:\\sys\\bin\\btscan.pyd")
    r = bt.scan(12)
    f.write("OK %d devices\n" % len(r))
    for a, n, c in r:
        f.write("%s|%s|%d\n" % (a, n.encode("utf-8"), c))
except:
    f.write("EXC %s %s\n" % (sys.exc_info()[0], sys.exc_info()[1]))
f.close()
