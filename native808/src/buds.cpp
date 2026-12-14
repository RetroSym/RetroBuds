#include <f32file.h>
#include <btdevice.h>
#include <btmanclient.h>
#include <e32std.h>
#include "buds.h"

_LIT(KCfg, "C:\\Data\\retrobuds.cfg");

void TBudsInfo::Reset()
    {
    l = r = c = nc = eq = tb = optl = optr = cycl = cycr = amb = nrl = vdur = -1;
    sync = seam = voice = anc1 = dtap = side = callp = -1;
    ver = 0;
    }

static TUint16 Crc16(const TDesC8& d)
    {
    TUint32 crc = 0;
    for (TInt i = 0; i < d.Length(); i++)
        {
        crc ^= ((TUint32)d[i]) << 8;
        for (TInt k = 0; k < 8; k++)
            crc = (crc & 0x8000) ? (((crc & 0x7FFF) << 1) ^ 0x1021) : (crc << 1);
        crc &= 0xFFFF;
        }
    return (TUint16)crc;
    }

void BudsLog(const char* aMsg, TInt aVal)
    {
    RFs fs;
    if (fs.Connect() != KErrNone) return;
    RFile f;
    if (f.Open(fs, _L("E:\\retrobuds808_log.txt"), EFileWrite | EFileShareAny) != KErrNone)
        if (f.Create(fs, _L("E:\\retrobuds808_log.txt"), EFileWrite | EFileShareAny) != KErrNone) { fs.Close(); return; }
    TInt pos = 0;
    f.Seek(ESeekEnd, pos);
    TBuf8<96> l;
    l.Copy(TPtrC8((const TUint8*)aMsg).Left(70));
    l.Append(' ');
    l.AppendNum(aVal);
    l.Append(_L8("\r\n"));
    f.Write(l);
    f.Close();
    fs.Close();
    }

CBuds* CBuds::NewL(MBudsObserver& aObs)
    {
    CBuds* s = new (ELeave) CBuds(aObs);
    CleanupStack::PushL(s);
    s->ConstructL();
    CleanupStack::Pop(s);
    return s;
    }

CBuds::CBuds(MBudsObserver& aObs) : CActive(EPriorityStandard), iObs(aObs), iState(EIdle), iHasAddr(EFalse), iChan(20)
    {
    iInfo.Reset();
    }

void CBuds::ConstructL()
    {
    CActiveScheduler::Add(this);
    User::LeaveIfError(iSs.Connect());
    LoadCfg();
    }

CBuds::~CBuds()
    {
    Cancel();
    iSock.Close();
    iSs.Close();
    }

TInt CBuds::ParseAddr(const TDesC& aText, TBTDevAddr& aOut)
    {
    if (aText.Length() < 17) return KErrArgument;
    TBuf8<12> hex;
    for (TInt i = 0; i < 17; i++)
        if ((i % 3) != 2) hex.Append((TUint8)aText[i]);
    if (hex.Length() != 12) return KErrArgument;
    TBuf<12> w;
    w.Copy(hex);
    TUint8 b[6];
    for (TInt i = 0; i < 6; i++)
        {
        TLex lx(w.Mid(i * 2, 2));
        TUint v = 0;
        if (lx.Val(v, EHex) != KErrNone) return KErrArgument;
        b[i] = (TUint8)v;
        }
    aOut = TBTDevAddr(TPtrC8(b, 6));
    return KErrNone;
    }

void CBuds::LoadCfg()
    {
    RFs fs;
    if (fs.Connect() != KErrNone) return;
    RFile f;
    if (f.Open(fs, KCfg, EFileRead | EFileShareAny) == KErrNone)
        {
        TBuf8<64> d;
        f.Read(d);
        f.Close();
        TBuf<64> w;
        w.Copy(d);
        TInt nl = w.Locate('\n');
        TPtrC a = nl >= 0 ? w.Left(nl) : TPtrC(w);
        TBTDevAddr da;
        if (ParseAddr(a, da) == KErrNone)
            {
            iAddr.SetBTAddr(da);
            iAddrText.Copy(a.Left(17));
            iHasAddr = ETrue;
            if (nl >= 0)
                {
                TLex lx(w.Mid(nl + 1));
                TInt ch = 0;
                if (lx.Val(ch) == KErrNone && ch > 0 && ch < 31) iChan = ch;
                }
            }
        }
    fs.Close();
    }

void CBuds::SaveCfg()
    {
    RFs fs;
    if (fs.Connect() != KErrNone) return;
    fs.MkDirAll(KCfg);
    RFile f;
    TInt re = f.Replace(fs, KCfg, EFileWrite);
    BudsLog("savecfg replace", re);
    if (re == KErrNone)
        {
        TBuf8<48> d;
        d.Copy(iAddrText);
        d.Append('\n');
        d.AppendNum(iChan);
        d.Append('\n');
        f.Write(d);
        f.Close();
        }
    fs.Close();
    }

void CBuds::Forget()
    {
    Disconnect();
    iHasAddr = EFalse;
    iAddrText.Zero();
    RFs fs;
    if (fs.Connect() == KErrNone) { fs.Delete(KCfg); fs.Close(); }
    }

// waits for CBTRegistryResponse inside a nested scheduler loop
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

TBool CBuds::FindPairedL()
    {
    RBTRegServ rs;
    RBTRegistry reg;
    TBool found = EFalse;
    if (rs.Connect() != KErrNone) return EFalse;
    if (reg.Open(rs) != KErrNone) { rs.Close(); return EFalse; }
    TBTRegistrySearch se;
    se.FindAll();
    TRequestStatus st;
    reg.CreateView(se, st);
    User::WaitForRequest(st);
    if (st.Int() >= 0)
        {
        CBTRegistryResponse* resp = NULL;
        TRAPD(e, resp = CBTRegistryResponse::NewL(reg));
        if (e == KErrNone && resp)
            {
            CRegWait* w = new CRegWait;
            if (w)
                {
                w->Go(resp);
                RBTDeviceArray& arr = resp->Results();
                for (TInt i = 0; i < arr.Count() && !found; i++)
                    {
                    CBTDevice* d = arr[i];
                    TBuf<64> nm;
                    if (d->IsValidDeviceName()) nm.Copy(d->DeviceName().Left(60));
                    TBuf<64> fn;
                    fn.Copy(d->FriendlyName().Left(60));
                    nm.Append(fn);
                    nm.LowerCase();
                    TBool match = nm.Find(_L("bud")) >= 0 || nm.Find(_L("galaxy")) >= 0;
                    if (!match && d->IsValidDeviceClass())
                        match = ((d->DeviceClass().DeviceClass() >> 8) & 31) == 4;
                    if (match)
                        {
                        TBuf<14> hex;
                        d->BDAddr().GetReadable(hex);
                        iAddrText.Zero();
                        for (TInt k = 0; k < 6; k++)
                            {
                            iAddrText.Append(hex.Mid(k * 2, 2));
                            if (k < 5) iAddrText.Append(':');
                            }
                        iAddr.SetBTAddr(d->BDAddr());
                        iHasAddr = ETrue;
                        found = ETrue;
                        }
                    }
                delete w;
                }
            delete resp;
            }
        reg.CloseView();
        }
    reg.Close();
    rs.Close();
    if (found) SaveCfg();
    return found;
    }

void CBuds::Connect()
    {
    if (!iHasAddr || iState != EIdle) return;
    iSock.Close();
    if (iSock.Open(iSs, _L("RFCOMM")) != KErrNone) { iObs.BudsChanged(); return; }
    iAddr.SetPort(iChan);
    iBuf.Zero();
    iState = EConnecting;
    BudsLog("connect ch", iChan);
    iSock.Connect(iAddr, iStatus);
    SetActive();
    iObs.BudsChanged();
    }

void CBuds::Disconnect()
    {
    Cancel();
    iSock.Close();
    iState = EIdle;
    }

void CBuds::DoCancel()
    {
    if (iState == EConnecting) iSock.CancelConnect();
    else if (iState == EReading) iSock.CancelRecv();
    }

void CBuds::StartRead()
    {
    iRx.Zero();
    iSock.RecvOneOrMore(iRx, 0, iStatus, iLen);
    SetActive();
    }

void CBuds::RunL()
    {
    TInt err = iStatus.Int();
    BudsLog("runl state/err", iState * 1000 + (err < 0 ? -err : err));
    if (iState == EConnecting)
        {
        if (err != KErrNone) { iSock.Close(); iState = EIdle; iObs.BudsChanged(); return; }
        iState = EReading;
        SaveCfg();
        Send(MSG_GET_ALL);
        StartRead();
        iObs.BudsChanged();
        return;
        }
    if (err != KErrNone || iRx.Length() == 0)
        {
        iSock.Close();
        iState = EIdle;
        iObs.BudsChanged();
        return;
        }
    Feed(iRx);
    StartRead();
    }

void CBuds::Send(TInt aMsg) { Send(aMsg, KNullDesC8); }
void CBuds::Send1(TInt aMsg, TInt aByte)
    {
    TBuf8<1> b;
    b.Append((TUint8)aByte);
    Send(aMsg, b);
    }

void CBuds::Send(TInt aMsg, const TDesC8& aPl)
    {
    if (iState != EReading) return;
    TBuf8<80> body;
    body.Append((TUint8)aMsg);
    body.Append(aPl);
    TInt n = body.Length() + 2;
    TUint16 c = Crc16(body);
    TBuf8<96> fr;
    fr.Append(0xFD);
    fr.Append((TUint8)(n & 255));
    fr.Append((TUint8)((n >> 8) & 3));
    fr.Append(body);
    fr.Append((TUint8)(c & 255));
    fr.Append((TUint8)(c >> 8));
    fr.Append(0xDD);
    TRequestStatus st;
    iSock.Write(fr, st);
    User::WaitForRequest(st);
    }

void CBuds::Feed(const TDesC8& aData)
    {
    if (iBuf.Length() + aData.Length() > iBuf.MaxLength()) iBuf.Zero();
    iBuf.Append(aData);
    for (;;)
        {
        TInt i = iBuf.Locate(0xFD);
        if (i < 0) { iBuf.Zero(); return; }
        if (i > 0) iBuf.Delete(0, i);
        if (iBuf.Length() < 3) return;
        TInt n = iBuf[1] + (iBuf[2] & 3) * 256;
        TInt tot = n + 4;
        if (tot > 600) { iBuf.Delete(0, 1); continue; }
        if (iBuf.Length() < tot) return;
        if (iBuf[tot - 1] == 0xDD && tot >= 7)
            {
            TBuf8<600> pl;
            pl.Copy(iBuf.Mid(4, tot - 7));
            Handle(iBuf[3], pl);
            }
        iBuf.Delete(0, tot);
        }
    }

void CBuds::ParseExt(const TDesC8& p)
    {
    TInt n = p.Length();
    TBudsInfo& i = iInfo;
    i.sync = p[8] == 1;
    i.eq = p[9];
    i.tb = p[10];
    i.optl = (p[11] >> 4) & 15;
    i.optr = p[11] & 15;
    i.nc = p[12];
    if (n > 19) i.seam = p[19] == 0;
    if (n > 21) { i.cycr = p[21] & 7; i.cycl = (p[21] >> 4) & 7; }
    if (n > 24) { i.amb = p[23]; i.nrl = p[24]; }
    if (n > 28) { i.voice = p[26] == 1; i.vdur = p[27]; i.anc1 = p[28] == 1; }
    if (n > 33) { i.dtap = p[32] == 1; i.side = p[33] == 1; }
    if (n > 34) i.callp = p[34] == 0;
    }

void CBuds::Handle(TInt aMsg, const TDesC8& p)
    {
    if ((aMsg == MSG_STATUS || aMsg == MSG_EXT) && p.Length() >= 8)
        {
        iInfo.l = p[2];
        iInfo.r = p[3];
        iInfo.c = p[7];
        if (aMsg == MSG_EXT && p.Length() > 12) ParseExt(p);
        }
    else if (aMsg == 119 && p.Length() >= 1)
        iInfo.nc = p[0];
    else
        return;
    iInfo.ver++;
    iObs.BudsChanged();
    }
