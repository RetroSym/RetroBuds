// RetroBuds 808: native Avkon app, full screen (the PyS60 runtime is stuck in a 360x480 compat window on Belle)
#include <eikstart.h>
#include <aknapp.h>
#include <aknappui.h>
#include <akndoc.h>
#include <avkon.hrh>
#include <eikbtgpc.h>
#include "view.h"
#include "app.hrh"

const TUid KUidRetroBuds808 = { 0xE7A3D50B };
// CAknAppUiBase::EAknTouchCompatibleFlag of S60 5.0+ (not in the 3.2 SDK): without it Belle runs the app in a scaled compat window
const TInt KAknTouchCompatibleFlag = 0x00800000;

class CBudsAppUi : public CAknAppUi
    {
public:
    void ConstructL()
        {
        BaseConstructL(EAknEnableSkin | EAppOrientationPortrait | KAknTouchCompatibleFlag);
        if (StatusPane()) StatusPane()->MakeVisible(EFalse);
        if (Cba()) Cba()->MakeVisible(EFalse);
        iView = CBudsView::NewL();
        AddToStackL(iView);
        }
    ~CBudsAppUi()
        {
        if (iView) RemoveFromStack(iView);
        delete iView;
        }
    void HandleCommandL(TInt aCommand)
        {
        if (aCommand == EEikCmdExit || aCommand == EAknSoftkeyExit || aCommand == EAknCmdExit) Exit();
        }
    void HandleForegroundEventL(TBool aForeground)
        {
        CAknAppUi::HandleForegroundEventL(aForeground);
        if (aForeground && iView) iView->Redraw();
        }
private:
    CBudsView* iView;
    };

class CBudsDocument : public CAknDocument
    {
public:
    CBudsDocument(CEikApplication& aApp) : CAknDocument(aApp) {}
    CEikAppUi* CreateAppUiL() { return new (ELeave) CBudsAppUi; }
    };

class CBudsApplication : public CAknApplication
    {
    CApaDocument* CreateDocumentL() { return new (ELeave) CBudsDocument(*this); }
    TUid AppDllUid() const { return KUidRetroBuds808; }
    };

LOCAL_C CApaApplication* NewApplication() { return new CBudsApplication; }
GLDEF_C TInt E32Main() { return EikStart::RunApplication(NewApplication); }
