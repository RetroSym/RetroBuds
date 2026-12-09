import sys
UID = "e7a3d5fc"
for d in ["C", "E"]:
    p = d + ":\\private\\" + UID + "\\"
    if p not in sys.path:
        sys.path.insert(0, p)
import appuifw
try:
    import rbuds_app
    rbuds_app.main()
except:
    import traceback
    appuifw.note(unicode(str(sys.exc_info()[1])), "error")
