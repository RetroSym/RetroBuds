// Galaxy Buds link: RFCOMM socket + Samsung frame protocol (port of the PyS60 Buds class)
#ifndef BUDS_H
#define BUDS_H
#include <e32base.h>
#include <es_sock.h>
#include <bt_sock.h>

enum
    {
    MSG_STATUS = 96, MSG_EXT = 97, MSG_GET_ALL = 38, MSG_NC = 120, MSG_EQ = 134,
    MSG_FIND_ON = 160, MSG_FIND_OFF = 161, MSG_VOICE = 122, MSG_SEAMLESS = 175, MSG_DTAP = 149,
    MSG_AMPLIFY = 126, MSG_LOCK = 144, MSG_TOUCHOPT = 146, MSG_HOLD_CYCLE = 121, MSG_NR_LEVEL = 131,
    MSG_AMB_VOL = 132, MSG_VDUR = 123, MSG_ANC1 = 111, MSG_CALLPATH = 110, MSG_SIDETONE = 139, MSG_SYNC = 133
    };

// what the buds reported; -1 = not reported yet
struct TBudsInfo
    {
    TInt l, r, c, nc, eq, tb, optl, optr, cycl, cycr, amb, nrl, vdur;
    TInt sync, seam, voice, anc1, dtap, side, callp;
    TInt ver;
    void Reset();
    };

void BudsLog(const char* aMsg, TInt aVal);

class MBudsObserver
    {
public:
    virtual void BudsChanged() = 0;
    };

class CBuds : public CActive
    {
public:
    static CBuds* NewL(MBudsObserver& aObs);
    ~CBuds();
    TBool Connected() const { return iState == EReading; }
    TBool Connecting() const { return iState == EConnecting; }
    void Connect();                           // async; BudsChanged() when the state changes
    void Disconnect();
    void Send(TInt aMsg, const TDesC8& aPayload);
    void Send(TInt aMsg);
    void Send1(TInt aMsg, TInt aByte);
    TBool HasAddr() const { return iHasAddr; }
    TBool FindPairedL();                      // registry scan: sets the address if buds are found
    void LoadCfg();
    void SaveCfg();
    void Forget();
    TBudsInfo iInfo;
    TBuf<24> iAddrText;
protected:
    void RunL();
    void DoCancel();
private:
    CBuds(MBudsObserver& aObs);
    void ConstructL();
    void StartRead();
    void Feed(const TDesC8& aData);
    void ParseExt(const TDesC8& aPl);
    void Handle(TInt aMsg, const TDesC8& aPl);
    TInt ParseAddr(const TDesC& aText, TBTDevAddr& aOut);
    enum TState { EIdle, EConnecting, EReading };
    MBudsObserver& iObs;
    TState iState;
    RSocketServ iSs;
    RSocket iSock;
    TBTSockAddr iAddr;
    TBool iHasAddr;
    TInt iChan;
    TBuf8<1024> iBuf;      // frame accumulator
    TBuf8<256> iRx;
    TSockXfrLength iLen;
    };

#endif
