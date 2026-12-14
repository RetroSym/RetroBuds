# RetroBuds 808 (native)

Full-screen native C++ (Avkon) Galaxy Buds client for the Nokia 808 PureView (Belle). The PyS60 app is stuck in a 360x480
compat window on Belle; a native exe gets the whole 360x640 screen. Same pages and protocol as the PyS60 app
(Home, Sound, Touch controls, Settings, Find my earbuds), same `C:\Data\retrobuds.cfg` (buds address, RFCOMM channel).

- Build: `sh build.sh` (S60 3.2 SDK in `symbian-sdk`, gcce urel) -> `dist/RetroBuds808.sis`, UID 0xE7A3D50B.
- `src/buds.cpp` RFCOMM socket, Samsung frame (CRC16-XMODEM), status parse. `src/view.cpp` all UI, touch only.
- Log: `E:\retrobuds808_log.txt` (connect result codes).
- Do not run it together with the PyS60 app: only one RFCOMM link to the buds (connect fails with -11).
- No Touch-compat flag = scaled window: `app.cpp` passes `KAknTouchCompatibleFlag` (0x00800000) to BaseConstructL.
