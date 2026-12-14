#include <coemain.h>
#include <eikenv.h>
#include <w32std.h>
#include <apgcli.h>
#include <apacmdln.h>
#include <eikappui.h>
#include <eikon.hrh>
#include <e32math.h>
#include "view.h"
#include "app.hrh"

enum { A_PAGE = 1, A_NOISE, A_FLAG, A_CHOICE, A_EQ, A_FIND, A_MENU, A_PICK, A_PICKX, A_BTSET, A_CONNECT };
enum { F_TOUCH, F_TAP, F_DBL, F_TPL, F_HOLD, F_DCALL, F_HCALL, F_VOICE, F_SEAM, F_DTAP, F_AMP, F_ANC1, F_CALLP, F_SIDE, F_SYNC };
enum { C_NRL, C_AMB, C_VDUR, C_OPTL, C_OPTR, C_CYCL, C_CYCR };

static const TRgb KBg(0, 0, 0);
static const TRgb KFg(240, 245, 243);
static const TRgb KSub(134, 149, 143);
static const TRgb KAcc(47, 214, 163);
static const TRgb KOnAcc(0, 19, 13);
static const TRgb KCard(27, 30, 33);
static const TRgb KLine(29, 40, 36);
static const TRgb KOff(52, 57, 60);
static const TRgb KRed(230, 70, 70);
static const TRgb KGreen(60, 200, 110);
static const TRgb KAmber(240, 180, 40);

const TInt KHead = 56;
const TInt KContentTop = 57;
const TInt KContentBot = 584;
const TInt KPad = 16;

static const char* KPageTitles[5] = { "Galaxy Buds2 Pro", "Sound", "Touch controls", "Settings", "Find my earbuds" };
static const char* KNcNames[3] = { "ANC", "Off", "Ambient" };
static const TInt KNcWire[3] = { 1, 0, 2 };
static const char* KEqNames[6] = { "Balanced", "Bass boost", "Smooth", "Dynamic", "Clear", "Treble boost" };
static const char* KEqSubs[6] = { "Default", "Deep lows", "Soft highs", "Punchy", "Vocals", "Bright" };

static const char* KNrl[2] = { "Low", "High" };
static const char* KAmb[4] = { "Level 1", "Level 2", "Level 3", "Level 4" };
static const char* KVdur[3] = { "5 seconds", "10 seconds", "15 seconds" };
static const char* KOpt[4] = { "Voice assistant", "Noise control", "Volume", "Spotify" };
static const char* KCyc[3] = { "ANC, Off", "ANC, Ambient", "Ambient, Off" };

struct TChoice { const char* title; const char** names; TInt count; };
static const TChoice KChoices[7] = {
    { "Noise reduction", KNrl, 2 }, { "Ambient sound level", KAmb, 4 }, { "Voice detect ends after", KVdur, 3 },
    { "Hold action: left", KOpt, 4 }, { "Hold action: right", KOpt, 4 },
    { "Hold cycles: left", KCyc, 3 }, { "Hold cycles: right", KCyc, 3 } };
static const TInt KOptWire[4] = { 1, 2, 3, 4 };
static const TInt KCycWire[3][3] = { { 1, 0, 1 }, { 1, 1, 0 }, { 0, 1, 1 } };

struct TItem { char kind; TInt key; const char* label; const char* sub; };
static const TItem KHomeItems[3] = {
    { 'c', C_NRL, "Noise reduction", 0 }, { 'c', C_AMB, "Ambient sound level", 0 }, { 't', F_VOICE, "Voice detect", 0 } };
static const TItem KTouchItems[14] = {
    { 'h', 0, "GESTURES", 0 },
    { 't', F_TOUCH, "Touch controls", "Master switch" },
    { 't', F_TAP, "Single tap", "Play / pause" },
    { 't', F_DBL, "Double tap", "Next track" },
    { 't', F_TPL, "Triple tap", "Previous track" },
    { 't', F_HOLD, "Touch and hold", "Uses the action below" },
    { 'h', 0, "TOUCH AND HOLD ACTION", 0 },
    { 'c', C_OPTL, "Left earbud", 0 },
    { 'c', C_OPTR, "Right earbud", 0 },
    { 'h', 0, "DURING CALLS", 0 },
    { 't', F_DCALL, "Double tap", "Answer / end call" },
    { 't', F_HCALL, "Touch and hold", "Reject call" },
    { 'h', 0, "EARBUD EDGE", 0 },
    { 't', F_DTAP, "Double tap edge", "Volume up / down" } };
static const TItem KSetItems[10] = {
    { 'h', 0, "NOISE CONTROL", 0 },
    { 'c', C_CYCL, "Hold cycles, left", 0 },
    { 'c', C_CYCR, "Hold cycles, right", 0 },
    { 't', F_ANC1, "Works with one earbud", 0 },
    { 'c', C_VDUR, "Voice detect ends after", 0 },
    { 'h', 0, "CONNECTION", 0 },
    { 't', F_SEAM, "Seamless connection", 0 },
    { 't', F_CALLP, "Switch audio in calls", 0 },
    { 'h', 0, "SOUND", 0 },
    { 't', F_SYNC, "Adjust sound sync", 0 } };
static const TItem KEqItems[2] = {
    { 't', F_AMP, "Amplify ambient sound", 0 }, { 't', F_SIDE, "Hear own voice in calls", 0 } };

static const char* KMenuNames[6] = { "Connect", "Refresh battery", "Set up new buds", "Forget buds", "About", "Exit" };

// ------------------------------------------------------------------ setup
CBudsView* CBudsView::NewL()
    {
    CBudsView* s = new (ELeave) CBudsView;
    CleanupStack::PushL(s);
    s->ConstructL();
    CleanupStack::Pop(s);
    return s;
    }

void CBudsView::ConstructL()
    {
    CreateWindowL();
    CWsScreenDevice* sd = CCoeEnv::Static()->ScreenDevice();
    TSize sz = sd->SizeInPixels();
    iW = sz.iWidth;
    iH = sz.iHeight;
    iBmp = new (ELeave) CFbsBitmap;
    TDisplayMode m = sd->DisplayMode();
    if (m != EColor16MU && m != EColor64K) m = EColor16MU;
    User::LeaveIfError(iBmp->Create(sz, m));
    iDev = CFbsBitmapDevice::NewL(iBmp);
    User::LeaveIfError(iDev->CreateContext(iGc));
    for (TInt i = 0; i < KFlagCount; i++) iFlags[i] = 0;
    for (TInt i = 0; i < KChoiceCount; i++) iVals[i] = -1;
    iEq = -1;
    iSver = -1;
    iPage = 0;
    iBuds = CBuds::NewL(*this);
    iGuide = !iBuds->HasAddr();
    EnableDragEvents();
    Window().SetPointerGrab(ETrue);
    SetExtentToWholeScreen();
    ActivateL();
    iTimer = CPeriodic::NewL(CActive::EPriorityStandard);
    iTimer->Start(500000, 2000000, TCallBack(TickCb, this));
    Redraw();
    }

CBudsView::~CBudsView()
    {
    delete iTimer;
    delete iBuds;
    for (TInt i = 0; i < iFontCount; i++) iDev->ReleaseFont(iFonts[i]);
    delete iGc;
    delete iDev;
    delete iBmp;
    }

void CBudsView::SizeChanged() {}

void CBudsView::Draw(const TRect&) const
    {
    SystemGc().BitBlt(TPoint(0, 0), iBmp);
    }

// ------------------------------------------------------------------ drawing helpers
CFont* CBudsView::Font(TInt aPx, TBool aBold)
    {
    for (TInt i = 0; i < iFontCount; i++)
        if (iFontPx[i] == aPx && iFontBold[i] == aBold) return iFonts[i];
    TFontSpec spec = CCoeEnv::Static()->NormalFont()->FontSpecInTwips();
    spec.iHeight = aPx;
    spec.iFontStyle.SetBitmapType(EAntiAliasedGlyphBitmap);
    spec.iFontStyle.SetStrokeWeight(aBold ? EStrokeWeightBold : EStrokeWeightNormal);
    CFont* f = NULL;
    if (iDev->GetNearestFontToDesignHeightInPixels(f, spec) != KErrNone || !f)
        return (CFont*)CCoeEnv::Static()->NormalFont();
    if (iFontCount < 12)
        {
        iFonts[iFontCount] = f;
        iFontPx[iFontCount] = aPx;
        iFontBold[iFontCount] = aBold;
        iFontCount++;
        }
    return f;
    }

void CBudsView::Fill(const TRect& aR, TRgb aC)
    {
    iGc->SetPenStyle(CGraphicsContext::ENullPen);
    iGc->SetBrushStyle(CGraphicsContext::ESolidBrush);
    iGc->SetBrushColor(aC);
    iGc->DrawRect(aR);
    }

void CBudsView::RRect(const TRect& aR, TInt aRad, TRgb aC)
    {
    iGc->SetPenStyle(CGraphicsContext::ENullPen);
    iGc->SetBrushStyle(CGraphicsContext::ESolidBrush);
    iGc->SetBrushColor(aC);
    iGc->DrawRoundRect(aR, TSize(aRad, aRad));
    }

void CBudsView::Disc(TInt cx, TInt cy, TInt r, TRgb aC)
    {
    iGc->SetPenStyle(CGraphicsContext::ENullPen);
    iGc->SetBrushStyle(CGraphicsContext::ESolidBrush);
    iGc->SetBrushColor(aC);
    iGc->DrawEllipse(TRect(cx - r, cy - r, cx + r + 1, cy + r + 1));
    }

void CBudsView::Ring(TInt cx, TInt cy, TInt r, TInt w, TRgb aC)
    {
    iGc->SetBrushStyle(CGraphicsContext::ENullBrush);
    iGc->SetPenStyle(CGraphicsContext::ESolidPen);
    iGc->SetPenColor(aC);
    iGc->SetPenSize(TSize(w, w));
    iGc->DrawEllipse(TRect(cx - r, cy - r, cx + r + 1, cy + r + 1));
    iGc->SetPenSize(TSize(1, 1));
    }

// aAlign 0 left at x, 1 centred on x, 2 right at x; cy = vertical centre of the text
void CBudsView::Text(TInt x, TInt cy, const char* aT, TRgb aC, TInt aPx, TBool aBold, TInt aAlign)
    {
    TBuf<80> w;
    w.Copy(TPtrC8((const TUint8*)aT).Left(79));
    CFont* f = Font(aPx, aBold);
    TInt tw = f->TextWidthInPixels(w);
    if (aAlign == 1) x -= tw / 2;
    else if (aAlign == 2) x -= tw;
    iGc->UseFont(f);
    iGc->SetPenStyle(CGraphicsContext::ESolidPen);
    iGc->SetPenColor(aC);
    iGc->SetBrushStyle(CGraphicsContext::ENullBrush);
    iGc->DrawText(w, TPoint(x, cy + aPx * 35 / 100));
    iGc->DiscardFont();
    }

void CBudsView::Hit(const TRect& aR, TInt aAct, TInt aArg)
    {
    if (iHitCount >= KMaxHits) return;
    iHits[iHitCount].r = aR;
    iHits[iHitCount].act = aAct;
    iHits[iHitCount].arg = aArg;
    iHitCount++;
    }

void CBudsView::Redraw()
    {
    PaintAll();
    DrawNow();
    }

// ------------------------------------------------------------------ pages
void CBudsView::PaintAll()
    {
    Sync();
    iHitCount = 0;
    Fill(TRect(0, 0, iW, iH), KBg);
    if (iGuide) PaintGuide();
    else
        {
        switch (iPage)
            {
        case 0: PaintHome(); break;
        case 1: PaintSound(); break;
        case 2: PaintList(2); break;
        case 3: PaintList(3); break;
        default: PaintFind(); break;
            }
        }
    PaintHeader();
    if (!iGuide) PaintDots();
    if (iNote.Length())
        {
        TBuf8<48> n(iNote);
        n.Append(0);
        RRect(TRect(KPad, KContentBot - 50, iW - KPad, KContentBot - 8), 21, KOff);
        Text(iW / 2, KContentBot - 29, (const char*)n.Ptr(), KFg, 17, ETrue, 1);
        }
    if (iPick) PaintPick();
    }

void CBudsView::PaintHeader()
    {
    Fill(TRect(0, 0, iW, KHead), KBg);
    Text(KPad, KHead / 2, iGuide ? "Set up buds" : KPageTitles[iPage], KFg, 24, ETrue, 0);
    TRgb col = KRed;
    if (iBuds->Connected()) col = KGreen;
    else if (iBuds->Connecting()) col = KAmber;
    Disc(iW - 78, KHead / 2, 6, col);
    for (TInt k = 0; k < 3; k++) Disc(iW - 28, KHead / 2 + (k - 1) * 9, 3, KFg);
    Fill(TRect(0, KHead, iW, KHead + 1), KLine);
    Hit(TRect(iW - 112, 0, iW, KHead), A_MENU, 0);
    }

void CBudsView::PaintDots()
    {
    Fill(TRect(0, KContentBot, iW, iH), KBg);
    TInt y = (KContentBot + iH) / 2 + 4;
    for (TInt k = 0; k < 5; k++)
        {
        TInt cx = iW / 2 + (k - 2) * 26;
        Disc(cx, y, k == iPage ? 6 : 5, k == iPage ? KAcc : KOff);
        Hit(TRect(cx - 18, KContentBot, cx + 18, iH), A_PAGE, k);
        }
    }

void CBudsView::BudRing(TInt cx, TInt cy, TInt pct, const char* aLabel)
    {
    const TInt R = 50;
    TRgb col = KAcc;
    if (pct >= 0 && pct < 20) col = KRed;
    else if (pct >= 0 && pct < 40) col = KAmber;
    Ring(cx, cy, R, 7, KOff);
    if (pct > 0)
        {
        TReal th = 6.283185307 * (pct > 100 ? 100 : pct) / 100.0;
        TReal sn, cs;
        Math::Sin(sn, th);
        Math::Cos(cs, th);
        TInt ex = cx + (TInt)(R * sn);
        TInt ey = cy - (TInt)(R * cs);
        iGc->SetBrushStyle(CGraphicsContext::ENullBrush);
        iGc->SetPenStyle(CGraphicsContext::ESolidPen);
        iGc->SetPenColor(col);
        iGc->SetPenSize(TSize(7, 7));
        if (pct >= 100) iGc->DrawEllipse(TRect(cx - R, cy - R, cx + R + 1, cy + R + 1));
        else iGc->DrawArc(TRect(cx - R, cy - R, cx + R + 1, cy + R + 1), TPoint(ex, ey), TPoint(cx, cy - R));
        iGc->SetPenSize(TSize(1, 1));
        }
    // earbud: a rounded body with a stem
    RRect(TRect(cx - 13, cy - 24, cx + 13, cy + 6), 22, KFg);
    RRect(TRect(cx - 4, cy - 2, cx + 6, cy + 24), 8, KFg);
    Disc(cx, cy - 8, 4, KOff);
    TBuf8<24> t;
    t.Append(_L8(aLabel));
    if (pct >= 0) { t.Append(' '); t.AppendNum(pct); t.Append('%'); }
    else t.Append(_L8(" --"));
    t.Append(0);
    Text(cx, cy + R + 22, (const char*)t.Ptr(), KFg, 20, ETrue, 1);
    }

void CBudsView::Switch(TInt rx, TInt cy, TBool on)
    {
    RRect(TRect(rx - 52, cy - 15, rx, cy + 15), 30, on ? KAcc : KOff);
    Disc(on ? rx - 15 : rx - 37, cy, 11, on ? KOnAcc : KSub);
    }

TInt CBudsView::ChoiceVal(TInt aKey) const { return iVals[aKey]; }

void CBudsView::ItemRow(TInt y, TInt h, TInt aKind, TInt aKey, const char* aLabel, const char* aSub)
    {
    TRect r(KPad, y, iW - KPad, y + h);
    RRect(r, 18, KCard);
    TInt cy = y + h / 2;
    if (aSub)
        {
        Text(KPad + 16, cy - 10, aLabel, KFg, 19, EFalse, 0);
        Text(KPad + 16, cy + 13, aSub, KSub, 14, EFalse, 0);
        }
    else Text(KPad + 16, cy, aLabel, KFg, 19, EFalse, 0);
    if (aKind == 't')
        {
        Switch(iW - KPad - 16, cy, iFlags[aKey] != 0);
        Hit(r, A_FLAG, aKey);
        }
    else
        {
        const char* v = "--";
        if (iVals[aKey] >= 0 && iVals[aKey] < KChoices[aKey].count) v = KChoices[aKey].names[iVals[aKey]];
        TBuf8<40> t;
        t.Append(_L8(v));
        t.Append(_L8(" >"));
        t.Append(0);
        Text(iW - KPad - 14, cy, (const char*)t.Ptr(), KAcc, 18, EFalse, 2);
        Hit(r, A_CHOICE, aKey);
        }
    }

void CBudsView::PaintHome()
    {
    TInt cx1 = iW / 4 + 6, cx2 = iW * 3 / 4 - 6, cy = 130;
    BudRing(cx1, cy, iBuds->iInfo.l, "L");
    BudRing(cx2, cy, iBuds->iInfo.r, "R");
    TBuf8<48> s;
    if (iBuds->iInfo.c >= 0) { s.Append(_L8("Case ")); s.AppendNum(iBuds->iInfo.c); s.Append(_L8("%   ")); }
    if (iBuds->Connected()) s.Append(_L8("Connected"));
    else if (iBuds->Connecting()) s.Append(_L8("Connecting..."));
    else s.Append(_L8("Not connected - tap to connect"));
    s.Append(0);
    Text(iW / 2, 238, (const char*)s.Ptr(), KSub, 16, EFalse, 1);
    if (!iBuds->Connected() && !iBuds->Connecting()) Hit(TRect(0, 222, iW, 256), A_CONNECT, 0);
    // noise control card
    TRect card(KPad, 262, iW - KPad, 384);
    RRect(card, 26, KCard);
    TInt ny = 312;
    Fill(TRect(72, ny - 2, 288, ny + 2), KOff);
    for (TInt k = 0; k < 3; k++)
        {
        TInt nx = 72 + k * 108;
        TBool sel = iBuds->iInfo.nc == KNcWire[k];
        Disc(nx, ny, 30, sel ? KAcc : KOff);
        TRgb gc = sel ? KOnAcc : KSub;
        if (k == 0) { Ring(nx, ny, 15, 3, gc); Disc(nx, ny, 5, gc); }
        else if (k == 1) { Disc(nx, ny, 11, gc); }
        else
            {
            Ring(nx, ny, 13, 3, gc);
            for (TInt d = 0; d < 8; d++)
                {
                TReal sn, cs;
                Math::Sin(sn, d * 0.785398);
                Math::Cos(cs, d * 0.785398);
                Disc(nx + (TInt)(21 * sn), ny - (TInt)(21 * cs), 2, gc);
                }
            }
        Text(nx, ny + 52, KNcNames[k], sel ? KAcc : KSub, 17, sel, 1);
        Hit(TRect(nx - 50, 270, nx + 50, 384), A_NOISE, k);
        }
    TInt y = 398;
    for (TInt i = 0; i < 3; i++)
        {
        ItemRow(y, 54, KHomeItems[i].kind, KHomeItems[i].key, KHomeItems[i].label, 0);
        y += 62;
        }
    }

void CBudsView::PaintSound()
    {
    TInt tw = (iW - KPad * 3) / 2, th = 86, gap = 12;
    for (TInt i = 0; i < 6; i++)
        {
        TInt x = KPad + (i % 2) * (tw + KPad);
        TInt y = KContentTop + gap + (i / 2) * (th + gap);
        TBool sel = i == iEq;
        RRect(TRect(x, y, x + tw, y + th), 22, sel ? KAcc : KCard);
        Text(x + 16, y + th * 40 / 100, KEqNames[i], sel ? KOnAcc : KFg, 19, ETrue, 0);
        Text(x + 16, y + th * 72 / 100, KEqSubs[i], sel ? KOnAcc : KSub, 15, EFalse, 0);
        Hit(TRect(x, y, x + tw, y + th), A_EQ, i);
        }
    TInt ty = KContentTop + gap + 3 * (th + gap) + 10;
    for (TInt j = 0; j < 2; j++)
        ItemRow(ty + j * 64, 54, KEqItems[j].kind, KEqItems[j].key, KEqItems[j].label, 0);
    }

TInt CBudsView::ListTotal(TInt aPage) const
    {
    const TItem* it = aPage == 2 ? KTouchItems : KSetItems;
    TInt n = aPage == 2 ? 14 : 10;
    TInt h = 8;
    for (TInt i = 0; i < n; i++) h += it[i].kind == 'h' ? 40 : (it[i].sub ? 66 : 54);
    return h;
    }

void CBudsView::PaintList(TInt aPage)
    {
    const TItem* it = aPage == 2 ? KTouchItems : KSetItems;
    TInt n = aPage == 2 ? 14 : 10;
    TInt maxs = ListTotal(aPage) - (KContentBot - KContentTop);
    if (maxs < 0) maxs = 0;
    if (iScroll > maxs) iScroll = maxs;
    if (iScroll < 0) iScroll = 0;
    TInt y = KContentTop + 8 - iScroll;
    for (TInt i = 0; i < n; i++)
        {
        TInt h = it[i].kind == 'h' ? 40 : (it[i].sub ? 62 : 50);
        TInt step = it[i].kind == 'h' ? 40 : h + 4;
        if (y + h > KContentTop && y < KContentBot)
            {
            if (it[i].kind == 'h') Text(KPad + 6, y + 24, it[i].label, KAcc, 14, ETrue, 0);
            else ItemRow(y, h, it[i].kind, it[i].key, it[i].label, it[i].sub);
            }
        y += step;
        }
    if (maxs > 0)
        {
        TInt bh = 60;
        TInt by = KContentTop + 4 + (KContentBot - KContentTop - 8 - bh) * iScroll / maxs;
        RRect(TRect(iW - 6, by, iW - 3, by + bh), 3, KOff);
        }
    }

void CBudsView::PaintFind()
    {
    TInt R = 80, cx = iW / 2, cy = 190;
    Ring(cx, cy, R + 14, 3, KLine);
    Disc(cx, cy, R, iRinging ? KRed : KAcc);
    Text(cx, cy, iRinging ? "STOP" : "START", KOnAcc, 30, ETrue, 1);
    Hit(TRect(cx - R, cy - R, cx + R, cy + R), A_FIND, 0);
    Text(cx, cy + R + 50, iRinging ? "Ringing both buds" : "Tap to ring both buds", KFg, 20, ETrue, 1);
    Text(cx, cy + R + 82, "Take the buds out of your ears first.", KSub, 15, EFalse, 1);
    Text(cx, cy + R + 104, "It is loud.", KSub, 15, EFalse, 1);
    }

void CBudsView::PaintGuide()
    {
    TInt y = 110;
    Text(iW / 2, y, "Pair your buds first", KFg, 24, ETrue, 1);
    const char* L[6] = { "1. Open the case, hold the button", "    until the light blinks.",
                         "2. Open Bluetooth settings below", "    and pair 'Galaxy Buds2 Pro'.",
                         "3. Come back here. The app finds", "    the buds and connects by itself." };
    for (TInt i = 0; i < 6; i++) Text(KPad + 10, y + 56 + i * 30, L[i], i % 2 ? KSub : KFg, 18, EFalse, 0);
    TRect b(KPad + 20, 400, iW - KPad - 20, 462);
    RRect(b, 31, KAcc);
    Text(iW / 2, 431, "Open Bluetooth settings", KOnAcc, 20, ETrue, 1);
    Hit(b, A_BTSET, 0);
    Text(iW / 2, 500, "Waiting for the buds...", KSub, 16, EFalse, 1);
    }

void CBudsView::OpenPick(const char* aTitle, const char** aItems, TInt aCount, TInt aCur, TInt aKind, TInt aKey)
    {
    iPickTitle.Copy(_L8(aTitle));
    iPickTitle.Append(0);
    iPickItems = aItems;
    iPickCount = aCount;
    iPickCur = aCur;
    iPickKind = aKind;
    iPickKey = aKey;
    iPick = ETrue;
    Redraw();
    }

void CBudsView::PaintPick()
    {
    // modal list: covers the screen, tap outside = cancel
    iHitCount = 0;
    Hit(TRect(0, 0, iW, iH), A_PICKX, 0);      // first = lowest priority (taps test the last hit first)
    Fill(TRect(0, 0, iW, iH), KBg);
    TInt rh = 56;
    TInt h = 70 + iPickCount * rh + 12;
    TInt y0 = (iH - h) / 2;
    if (y0 < 8) y0 = 8;
    RRect(TRect(KPad, y0, iW - KPad, y0 + h), 24, KCard);
    Text(KPad + 22, y0 + 36, (const char*)iPickTitle.Ptr(), KFg, 21, ETrue, 0);
    for (TInt i = 0; i < iPickCount; i++)
        {
        TInt y = y0 + 70 + i * rh;
        TBool sel = i == iPickCur;
        if (sel) RRect(TRect(KPad + 10, y, iW - KPad - 10, y + rh - 6), 16, KOff);
        Text(KPad + 30, y + (rh - 6) / 2, iPickItems[i], sel ? KAcc : KFg, 19, sel, 0);
        Hit(TRect(KPad, y, iW - KPad, y + rh), A_PICK, i);
        }
    }

// ------------------------------------------------------------------ state
void CBudsView::BudsChanged()
    {
    if (!iBuds->Connected()) iRetryIn = 3;
    Redraw();
    }

void CBudsView::Sync()
    {
    TBudsInfo& i = iBuds->iInfo;
    if (i.ver == iSver) return;
    iSver = i.ver;
    if (i.tb >= 0)
        {
        iFlags[F_TOUCH] = (i.tb & 128) != 0;
        iFlags[F_TAP] = (i.tb & 8) != 0;
        iFlags[F_DBL] = (i.tb & 4) != 0;
        iFlags[F_TPL] = (i.tb & 2) != 0;
        iFlags[F_HOLD] = (i.tb & 1) != 0;
        iFlags[F_DCALL] = (i.tb & 16) != 0;
        iFlags[F_HCALL] = (i.tb & 32) != 0;
        }
    if (i.seam >= 0) iFlags[F_SEAM] = i.seam;
    if (i.voice >= 0) iFlags[F_VOICE] = i.voice;
    if (i.anc1 >= 0) iFlags[F_ANC1] = i.anc1;
    if (i.dtap >= 0) iFlags[F_DTAP] = i.dtap;
    if (i.side >= 0) iFlags[F_SIDE] = i.side;
    if (i.callp >= 0) iFlags[F_CALLP] = i.callp;
    if (i.sync >= 0) iFlags[F_SYNC] = i.sync;
    if (i.nrl >= 0) { iVals[C_NRL] = i.nrl > 1 ? 1 : i.nrl; iVals[C_AMB] = i.amb > 3 ? 3 : i.amb; }
    if (i.vdur >= 0) iVals[C_VDUR] = i.vdur > 2 ? 2 : i.vdur;
    for (TInt k = 0; k < 4; k++)
        {
        if (i.optl == KOptWire[k]) iVals[C_OPTL] = k;
        if (i.optr == KOptWire[k]) iVals[C_OPTR] = k;
        }
    TInt cl = i.cycl, cr = i.cycr;
    for (TInt s = 0; s < 2; s++)
        {
        TInt b = s ? cr : cl;
        TInt k = b == 5 ? 0 : (b == 6 ? 1 : (b == 3 ? 2 : -1));
        if (k >= 0) iVals[s ? C_CYCR : C_CYCL] = k;
        }
    if (i.eq >= 1 && i.eq <= 6) iEq = i.eq - 1;
    }

void CBudsView::Note(const char* aText)
    {
    iNote.Copy(_L8(aText));
    iNoteLeft = 3;
    }

TBool CBudsView::Need()
    {
    if (iBuds->Connected()) return ETrue;
    Note("Not connected");
    if (!iBuds->Connecting()) iBuds->Connect();
    Redraw();
    return EFalse;
    }

void CBudsView::SetNoise(TInt aMode)
    {
    if (!Need()) return;
    iBuds->Send1(MSG_NC, KNcWire[aMode]);
    iBuds->iInfo.nc = KNcWire[aMode];
    Redraw();
    }

void CBudsView::SendTouch()
    {
    TBuf8<7> pl;
    const TInt keys[7] = { F_TOUCH, F_TAP, F_DBL, F_TPL, F_HOLD, F_DCALL, F_HCALL };
    for (TInt k = 0; k < 7; k++) pl.Append(iFlags[keys[k]] ? 1 : 0);
    iBuds->Send(MSG_LOCK, pl);
    }

void CBudsView::DoFlag(TInt aKey)
    {
    if (!Need()) return;
    iFlags[aKey] = !iFlags[aKey];
    TInt n = iFlags[aKey] ? 1 : 0;
    switch (aKey)
        {
    case F_TOUCH: case F_TAP: case F_DBL: case F_TPL: case F_HOLD: case F_DCALL: case F_HCALL:
        SendTouch(); break;
    case F_VOICE: iBuds->Send1(MSG_VOICE, n); break;
    case F_SEAM: iBuds->Send1(MSG_SEAMLESS, 1 - n); break;      // inverted on the wire
    case F_DTAP: iBuds->Send1(MSG_DTAP, n); break;
    case F_AMP: iBuds->Send1(MSG_AMPLIFY, n); break;
    case F_ANC1: iBuds->Send1(MSG_ANC1, n); break;
    case F_CALLP: iBuds->Send1(MSG_CALLPATH, 1 - n); break;     // inverted on the wire
    case F_SIDE: iBuds->Send1(MSG_SIDETONE, n); break;
    case F_SYNC: iBuds->Send1(MSG_SYNC, n); break;
        }
    Redraw();
    }

void CBudsView::DoChoice(TInt aKey)
    {
    if (!Need()) return;
    OpenPick(KChoices[aKey].title, KChoices[aKey].names, KChoices[aKey].count, iVals[aKey], 1, aKey);
    }

void CBudsView::SetChoice(TInt aKey, TInt aIdx)
    {
    iVals[aKey] = aIdx;
    switch (aKey)
        {
    case C_NRL: iBuds->Send1(MSG_NR_LEVEL, aIdx); break;
    case C_AMB: iBuds->Send1(MSG_AMB_VOL, aIdx); break;
    case C_VDUR: iBuds->Send1(MSG_VDUR, aIdx); break;
    case C_OPTL: case C_OPTR:
        {
        TBuf8<2> pl;
        pl.Append(KOptWire[iVals[C_OPTL] < 0 ? 0 : iVals[C_OPTL]]);
        pl.Append(KOptWire[iVals[C_OPTR] < 0 ? 0 : iVals[C_OPTR]]);
        iBuds->Send(MSG_TOUCHOPT, pl);
        break;
        }
    default:
        {
        TBuf8<6> pl;
        TInt a = iVals[C_CYCL] < 0 ? 0 : iVals[C_CYCL];
        TInt b = iVals[C_CYCR] < 0 ? 0 : iVals[C_CYCR];
        for (TInt k = 0; k < 3; k++) pl.Append(KCycWire[a][k]);
        for (TInt k = 0; k < 3; k++) pl.Append(KCycWire[b][k]);
        iBuds->Send(MSG_HOLD_CYCLE, pl);
        break;
        }
        }
    }

void CBudsView::OpenMenu()
    {
    OpenPick("Buds", KMenuNames, 6, -1, 2, 0);
    }

void CBudsView::OpenBtSettings()
    {
    RApaLsSession ls;
    if (ls.Connect() != KErrNone) return;
    CApaCommandLine* cl = CApaCommandLine::NewLC();
    cl->SetExecutableNameL(_L("Z:\\sys\\bin\\gsapp.exe"));
    cl->SetCommandL(EApaCommandRun);
    ls.StartApp(*cl);
    CleanupStack::PopAndDestroy(cl);
    ls.Close();
    }

void CBudsView::Act(TInt aAct, TInt aArg)
    {
    switch (aAct)
        {
    case A_PAGE: iPage = aArg; iScroll = 0; break;
    case A_NOISE: SetNoise(aArg); return;
    case A_FLAG: DoFlag(aArg); return;
    case A_CHOICE: DoChoice(aArg); return;
    case A_EQ:
        if (!Need()) return;
        iEq = aArg;
        iBuds->Send1(MSG_EQ, aArg + 1);
        break;
    case A_FIND:
        if (!Need()) return;
        iRinging = !iRinging;
        if (iRinging) iBuds->Send(MSG_FIND_ON); else iBuds->Send(MSG_FIND_OFF);
        break;
    case A_MENU: OpenMenu(); return;
    case A_CONNECT: if (!iBuds->Connecting()) iBuds->Connect(); break;
    case A_BTSET: OpenBtSettings(); return;
    case A_PICKX: iPick = EFalse; break;
    case A_PICK:
        {
        iPick = EFalse;
        if (iPickKind == 1) SetChoice(iPickKey, aArg);
        else
            {
            switch (aArg)
                {
            case 0: iBuds->Disconnect(); iBuds->Connect(); break;
            case 1: if (iBuds->Connected()) iBuds->Send(MSG_GET_ALL); else Note("Not connected"); break;
            case 2: iBuds->Forget(); iGuide = ETrue; break;
            case 3: iBuds->Forget(); iGuide = ETrue; break;
            case 4: Note("RetroBuds 808 native " RB_VERSION); break;
            case 5: CEikonEnv::Static()->EikAppUi()->HandleCommandL(EEikCmdExit); return;
                }
            }
        break;
        }
        }
    Redraw();
    }

void CBudsView::Tap(const TPoint& aPt)
    {
    for (TInt k = iHitCount - 1; k >= 0; k--)
        {
        if (iHits[k].r.Contains(aPt))
            {
            TInt a = iHits[k].act, g = iHits[k].arg;
            Act(a, g);
            return;
            }
        }
    }

TInt CBudsView::TickCb(TAny* aSelf)
    {
    static_cast<CBudsView*>(aSelf)->Tick();
    return 0;
    }

void CBudsView::Tick()
    {
    iTicks++;
    TBool redraw = EFalse;
    if (iNoteLeft > 0 && --iNoteLeft == 0) { iNote.Zero(); redraw = ETrue; }
    if (!iBuds->HasAddr())
        {
        iGuide = ETrue;
        TBool f = EFalse;
        TRAPD(e, f = iBuds->FindPairedL());
        if (e == KErrNone && f) { iGuide = EFalse; iBuds->Connect(); redraw = ETrue; }
        }
    else if (iGuide) { iGuide = EFalse; redraw = ETrue; }
    if (iBuds->HasAddr() && !iBuds->Connected() && !iBuds->Connecting())
        {
        if (iRetryIn > 0) iRetryIn--;
        else iBuds->Connect();
        }
    if (iBuds->Connected() && iTicks % 15 == 0) iBuds->Send(MSG_GET_ALL);
    if (redraw) Redraw();
    }

// ------------------------------------------------------------------ pointer
void CBudsView::HandlePointerEventL(const TPointerEvent& aEvent)
    {
    TPoint p = aEvent.iPosition;
    switch (aEvent.iType)
        {
    case TPointerEvent::EButton1Down:
        iDown = ETrue; iMoved = EFalse; iDownPt = iLastPt = p; iScrollStart = iScroll;
        break;
    case TPointerEvent::EDrag:
        if (!iDown) break;
        {
        TInt dx = p.iX - iDownPt.iX, dy = p.iY - iDownPt.iY;
        if (!iMoved && (Abs(dx) > 14 || Abs(dy) > 14)) iMoved = ETrue;
        if (iMoved && !iPick && !iGuide && (iPage == 2 || iPage == 3) && Abs(dy) > Abs(dx))
            {
            iScroll = iScrollStart - dy;
            PaintAll();
            DrawNow();
            }
        iLastPt = p;
        }
        break;
    case TPointerEvent::EButton1Up:
        if (!iDown) break;
        iDown = EFalse;
        if (!iMoved) Tap(p);
        else if (!iPick && !iGuide)
            {
            TInt dx = p.iX - iDownPt.iX, dy = p.iY - iDownPt.iY;
            if (Abs(dx) > 70 && Abs(dx) > Abs(dy) * 2)
                {
                iPage = (iPage + (dx < 0 ? 1 : 4)) % 5;
                iScroll = 0;
                Redraw();
                }
            }
        break;
    default: break;
        }
    }
