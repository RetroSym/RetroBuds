// btscan.pyd: Bluetooth device inquiry for PyS60 1.4.5 (S60 3rd Ed FP1/FP2).
// btscan.scan(timeout_seconds=12) -> [(addr "aa:bb:cc:dd:ee:ff", name u"", cod int), ...]
// Uses RHostResolver on the BTLinkManager protocol directly (no notifier UI).
#include <e32base.h>
#include <e32std.h>
#include <es_sock.h>
#include <bt_sock.h>
#include <btdevice.h>
#include <btmanclient.h>
#include <string.h>
#include "Python.h"
#include "symbian_python_ext_util.h"

static const TInt KNameTimeoutUs = 4000000;

// Waits for aStatus or aTimeoutUs; returns ETrue if it completed, EFalse on timeout (request cancelled by caller).
static TBool WaitFor(TRequestStatus& aStatus, RTimer& aTimer, TInt aTimeoutUs)
{
    TRequestStatus ts;
    aTimer.After(ts, aTimeoutUs);
    User::WaitForRequest(aStatus, ts);
    if (aStatus != KRequestPending) {
        aTimer.Cancel();
        User::WaitForRequest(ts);
        return ETrue;
    }
    return EFalse;
}

static PyObject* btscan_scan(PyObject* /*self*/, PyObject* args)
{
    int secs = 12;
    if (!PyArg_ParseTuple(args, "|i", &secs))
        return NULL;
    if (secs < 1) secs = 1;
    if (secs > 60) secs = 60;

    PyObject* list = PyList_New(0);
    if (!list) return NULL;

    RSocketServ ss;
    RHostResolver hr;
    RTimer timer;
    TInt err = ss.Connect();
    if (err == KErrNone) err = hr.Open(ss, KBTAddrFamily, KBTLinkManager);
    if (err == KErrNone) err = timer.CreateLocal();
    if (err != KErrNone) {
        hr.Close(); ss.Close(); timer.Close();
        Py_DECREF(list);
        PyErr_SetObject(PyExc_IOError, Py_BuildValue("(is)", err, "open resolver"));
        return NULL;
    }

    TInquirySockAddr addr;
    addr.SetIAC(KGIAC);
    addr.SetAction(KHostResInquiry | KHostResName | KHostResIgnoreCache);
    TNameEntry entry;
    TRequestStatus st;
    TInt firstErr = KErrNone;
    TTime now; now.HomeTime();
    TTime deadline = now + TTimeIntervalMicroSeconds(TInt64(secs) * 1000000);

    hr.GetByAddress(addr, entry, st);
    for (;;) {
        TTime t; t.HomeTime();
        TInt64 left = deadline.Int64() - t.Int64();
        if (left <= 0) { hr.Cancel(); User::WaitForRequest(st); break; }
        if (!WaitFor(st, timer, (TInt)left)) {
            hr.Cancel();
            User::WaitForRequest(st);
            break;
        }
        if (st.Int() != KErrNone) {
            if (st.Int() != KErrHostResNoMoreResults && st.Int() != KErrEof)
                firstErr = st.Int();
            break;
        }
        TInquirySockAddr res(entry().iAddr);
        TBTDevAddr bd = res.BTAddr();
        char abuf[20];
        for (int i = 0; i < 6; i++) {
            static const char hex[] = "0123456789abcdef";
            abuf[i*3]   = hex[bd[i] >> 4];
            abuf[i*3+1] = hex[bd[i] & 15];
            abuf[i*3+2] = ':';
        }
        abuf[17] = 0;
        TBuf<64> name;
        name.Copy(entry().iName.Left(64));
        TUint32 cod = ((TUint32)res.MajorServiceClass() << 13) |
                      ((TUint32)res.MajorClassOfDevice() << 8) |
                      (TUint32)res.MinorClassOfDevice();
        PyObject* tup = Py_BuildValue("(su#i)", abuf, (Py_UNICODE*)name.Ptr(), (int)name.Length(), (int)cod);
        if (tup) { PyList_Append(list, tup); Py_DECREF(tup); }
        hr.Next(entry, st);
    }

    hr.Close();
    ss.Close();
    timer.Close();
    if (firstErr != KErrNone && PyList_Size(list) == 0) {
        Py_DECREF(list);
        PyErr_SetObject(PyExc_IOError, Py_BuildValue("(is)", firstErr, "inquiry"));
        return NULL;
    }
    return list;
}


static int HexVal(char c)
{
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

// btscan.pair(addr, channel=20, timeout_seconds=40) -> (connect_err, open_err, auth_err)
static PyObject* btscan_pair(PyObject* /*self*/, PyObject* args)
{
    const char* a;
    int channel = 20, secs = 40;
    if (!PyArg_ParseTuple(args, "s|ii", &a, &channel, &secs))
        return NULL;
    if (secs < 1) secs = 1;
    if (secs > 120) secs = 120;
    TBuf8<6> raw;
    int n = 0; while (a[n] && n < 18) n++;
    if (n != 17) return Py_BuildValue("i", KErrArgument);
    for (int i = 0; i < 6; i++) {
        int h = HexVal(a[i*3]), l = HexVal(a[i*3+1]);
        if (h < 0 || l < 0) return Py_BuildValue("i", KErrArgument);
        raw.Append((TUint8)(h * 16 + l));
    }
    RSocketServ ss;
    RSocket sock;
    RTimer timer;
    TInt err = ss.Connect();
    if (err == KErrNone) err = sock.Open(ss, KBTAddrFamily, KSockStream, KRFCOMM);
    if (err == KErrNone) err = timer.CreateLocal();
    if (err != KErrNone) {
        sock.Close(); ss.Close(); timer.Close();
        PyErr_SetObject(PyExc_IOError, Py_BuildValue("(is)", err, "open socket"));
        return NULL;
    }
    TBTDevAddr dev(raw);
    TBTSockAddr sa;
    sa.SetBTAddr(dev);
    sa.SetPort(channel);
    TRequestStatus st;
    sock.Connect(sa, st);
    TInt connErr, openErr = KErrNotReady, authErr = KErrNotReady;
    if (WaitFor(st, timer, secs * 1000000)) {
        connErr = st.Int();
    } else {
        sock.CancelConnect();
        User::WaitForRequest(st);
        connErr = KErrTimedOut;
    }
    if (connErr == KErrNone) {
        // Authenticate() is synchronous and cannot be cancelled: blocks until the pairing dialog is done (~30s max).
        RBTPhysicalLinkAdapter ad;
        openErr = ad.Open(ss, sock);
        if (openErr == KErrNone) authErr = ad.Authenticate();
        ad.Close();
    }
    if (connErr != KErrNone || authErr != KErrNone) {
        // Fallback: adapter by device address, no RFCOMM socket needed
        sock.Close();
        RBTPhysicalLinkAdapter ad2;
        TInt o2 = ad2.Open(ss, dev);
        if (o2 == KErrNone) {
            TInt a2 = ad2.Authenticate();
            if (connErr != KErrNone || authErr != KErrNone) { openErr = o2; authErr = a2; }
        } else if (connErr != KErrNone) {
            openErr = o2; authErr = KErrNotReady;
        }
        ad2.Close();
    }
    sock.Close();
    ss.Close();
    timer.Close();
    return Py_BuildValue("(iii)", connErr, openErr, authErr);
}


static int ParseAddr(const char* a, TBTDevAddr& out)
{
    int n = 0; while (a[n] && n < 18) n++;
    if (n != 17) return KErrArgument;
    TBuf8<6> raw;
    for (int i = 0; i < 6; i++) {
        int h = HexVal(a[i*3]), l = HexVal(a[i*3+1]);
        if (h < 0 || l < 0) return KErrArgument;
        raw.Append((TUint8)(h * 16 + l));
    }
    out = TBTDevAddr(raw);
    return KErrNone;
}

// btscan.is_paired(addr) -> 1 paired, 0 not found/not paired, negative = registry error
static PyObject* btscan_is_paired(PyObject* /*self*/, PyObject* args)
{
    const char* a;
    if (!PyArg_ParseTuple(args, "s", &a)) return NULL;
    TBTDevAddr dev;
    TInt err = ParseAddr(a, dev);
    if (err != KErrNone) return Py_BuildValue("i", err);
    RBTRegServ rs;
    RBTRegistry reg;
    err = rs.Connect();
    if (err == KErrNone) err = reg.Open(rs);
    if (err != KErrNone) { reg.Close(); rs.Close(); return Py_BuildValue("i", err); }
    TBTNamelessDevice nd;
    nd.SetAddress(dev);
    TRequestStatus st;
    reg.GetDevice(nd, st);
    User::WaitForRequest(st);
    int res;
    if (st.Int() == KErrNone) res = (nd.IsValidPaired() && nd.IsValidLinkKey()) ? 1 : 0;
    else if (st.Int() == KErrNotFound) res = 0;
    else res = st.Int();
    reg.Close();
    rs.Close();
    return Py_BuildValue("i", res);
}

// btscan.unpair(addr) -> Symbian error code (0 ok; KErrNotFound counts as ok-ish, returned as is)
static PyObject* btscan_unpair(PyObject* /*self*/, PyObject* args)
{
    const char* a;
    if (!PyArg_ParseTuple(args, "s", &a)) return NULL;
    TBTDevAddr dev;
    TInt err = ParseAddr(a, dev);
    if (err != KErrNone) return Py_BuildValue("i", err);
    RBTRegServ rs;
    RBTRegistry reg;
    err = rs.Connect();
    if (err == KErrNone) err = reg.Open(rs);
    if (err != KErrNone) { reg.Close(); rs.Close(); return Py_BuildValue("i", err); }
    TRequestStatus st;
    reg.UnpairDevice(dev, st);
    User::WaitForRequest(st);
    err = st.Int();
    reg.Close();
    rs.Close();
    return Py_BuildValue("i", err);
}


// Active object that waits for CBTRegistryResponse inside a nested scheduler loop.
class CRegWait : public CActive
{
public:
    CRegWait() : CActive(EPriorityStandard) { CActiveScheduler::Add(this); }
    ~CRegWait() { Cancel(); }
    void Go(CBTRegistryResponse* aResp)
    {
        aResp->Start(iStatus);
        SetActive();
        iWait.Start();
    }
    void RunL() { iWait.AsyncStop(); }
    void DoCancel() {}
    CActiveSchedulerWait iWait;
};

// btscan.paired() -> [(addr, name u"")] of devices in the phone's Bluetooth registry, [] on error
static PyObject* btscan_paired(PyObject* /*self*/, PyObject* /*args*/)
{
    PyObject* list = PyList_New(0);
    if (!list) return NULL;
    RBTRegServ rs;
    RBTRegistry reg;
    TInt err = rs.Connect();
    if (err == KErrNone) err = reg.Open(rs);
    if (err != KErrNone) { reg.Close(); rs.Close(); return list; }
    TBTRegistrySearch se;
    se.FindAll();
    TRequestStatus st;
    reg.CreateView(se, st);
    User::WaitForRequest(st);
    if (st.Int() >= 0) {
        CBTRegistryResponse* resp = NULL;
        TRAPD(e, resp = CBTRegistryResponse::NewL(reg));
        if (e == KErrNone && resp) {
            CRegWait* w = new CRegWait;
            if (w) {
                w->Go(resp);
                RBTDeviceArray& arr = resp->Results();
                for (TInt i = 0; i < arr.Count(); i++) {
                    CBTDevice* d = arr[i];
                    TBuf<14> hex;
                    d->BDAddr().GetReadable(hex);
                    char a[18];
                    for (int k = 0; k < 6; k++) {
                        a[k * 3] = (char)hex[k * 2];
                        a[k * 3 + 1] = (char)hex[k * 2 + 1];
                        a[k * 3 + 2] = ':';
                    }
                    a[17] = 0;
                    TBuf<64> nm;
                    nm.Copy(d->FriendlyName().Left(60));
                    if (nm.Length() == 0 && d->IsValidDeviceName()) nm.Copy(d->DeviceName().Left(60));
                    int cod = 0;
                    if (d->IsValidDeviceClass()) cod = (int)d->DeviceClass().DeviceClass();
                    PyObject* t = Py_BuildValue("(su#i)", a, (const char*)nm.Ptr(), nm.Length(), cod);
                    if (t) { PyList_Append(list, t); Py_DECREF(t); }
                }
                delete w;
            }
            delete resp;
        }
        reg.CloseView();
    }
    reg.Close();
    rs.Close();
    return list;
}

static const PyMethodDef btscan_methods[] = {
    {"scan", (PyCFunction)btscan_scan, METH_VARARGS, "scan(timeout_seconds=12) -> [(addr, name, cod)]"},
    {"pair", (PyCFunction)btscan_pair, METH_VARARGS, "pair(addr, channel=20, timeout_seconds=40) -> error code"},
    {"is_paired", (PyCFunction)btscan_is_paired, METH_VARARGS, "is_paired(addr) -> 1/0/neg err"},
    {"paired", (PyCFunction)btscan_paired, METH_NOARGS, "paired() -> [(addr, name)]"},
    {"unpair", (PyCFunction)btscan_unpair, METH_VARARGS, "unpair(addr) -> err"},
    {NULL, NULL, 0, NULL}
};

extern "C" {
DL_EXPORT(void) initbtscan(void)
{
    Py_InitModule("btscan", (PyMethodDef*)btscan_methods);
}
}
