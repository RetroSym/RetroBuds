// Full-screen UI control (360x640 on the 808): all pages drawn into an offscreen bitmap
#ifndef VIEW_H
#define VIEW_H
#include <coecntrl.h>
#include <fbs.h>
#include <bitdev.h>
#include <bitstd.h>
#include "buds.h"

const TInt KMaxHits = 80;
const TInt KFlagCount = 16;
const TInt KChoiceCount = 7;

struct THit { TRect r; TInt act; TInt arg; };

class CBudsView : public CCoeControl, public MBudsObserver
    {
public:
    static CBudsView* NewL();
    ~CBudsView();
    void BudsChanged();
    void Redraw();
private:
    void ConstructL();
    void Draw(const TRect& aRect) const;
    void SizeChanged();
    void HandlePointerEventL(const TPointerEvent& aEvent);
    // drawing
    CFont* Font(TInt aPx, TBool aBold);
    void Fill(const TRect& aR, TRgb aC);
    void RRect(const TRect& aR, TInt aRad, TRgb aC);
    void Disc(TInt cx, TInt cy, TInt r, TRgb aC);
    void Ring(TInt cx, TInt cy, TInt r, TInt w, TRgb aC);
    void Text(TInt x, TInt cy, const char* aT, TRgb aC, TInt aPx, TBool aBold, TInt aAlign);
    void Hit(const TRect& aR, TInt aAct, TInt aArg);
    void PaintAll();
    void PaintHeader();
    void PaintDots();
    void PaintHome();
    void PaintSound();
    void PaintList(TInt aPage);
    void PaintFind();
    void PaintGuide();
    void PaintPick();
    void BudRing(TInt cx, TInt cy, TInt pct, const char* aLabel);
    void Switch(TInt rx, TInt cy, TBool on);
    void ItemRow(TInt y, TInt h, TInt aKind, TInt aKey, const char* aLabel, const char* aSub);
    TInt ChoiceVal(TInt aKey) const;
    // actions
    void Tap(const TPoint& aPt);
    void Act(TInt aAct, TInt aArg);
    void Sync();
    void SetNoise(TInt aMode);
    void DoFlag(TInt aKey);
    void DoChoice(TInt aKey);
    void SetChoice(TInt aKey, TInt aIdx);
    void SendTouch();
    TBool Need();
    void Note(const char* aText);
    void OpenPick(const char* aTitle, const char** aItems, TInt aCount, TInt aCur, TInt aKind, TInt aKey);
    void OpenMenu();
    void Tick();
    static TInt TickCb(TAny* aSelf);
    void OpenBtSettings();
    TInt ListTotal(TInt aPage) const;
private:
    CBuds* iBuds;
    CFbsBitmap* iBmp;
    CFbsBitmapDevice* iDev;
    CFbsBitGc* iGc;
    CFont* iFonts[12];
    TInt iFontPx[12];
    TBool iFontBold[12];
    TInt iFontCount;
    TInt iW, iH;
    THit iHits[KMaxHits];
    TInt iHitCount;
    TInt iPage;
    TInt iScroll;
    TInt iFlags[KFlagCount];
    TInt iVals[KChoiceCount];
    TInt iEq;
    TBool iRinging;
    TInt iSver;
    TBuf8<48> iNote;
    TInt iNoteLeft;
    CPeriodic* iTimer;
    TInt iTicks;
    TInt iRetryIn;
    TBool iGuide;
    // pick overlay
    TBool iPick;
    TBuf8<40> iPickTitle;
    const char** iPickItems;
    TInt iPickCount, iPickCur, iPickKind, iPickKey;
    // pointer
    TBool iDown;
    TBool iMoved;
    TPoint iDownPt, iLastPt;
    TInt iScrollStart;
    };

#endif
