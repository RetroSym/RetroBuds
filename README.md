# RetroBuds

Galaxy Buds2 Pro client for Nokia S60 phones, written in Python for S60 with a small native Bluetooth module.

## Supported phones

| Phone | Status |
|---|---|
| Nokia N79 | Tested on hardware |
| Nokia N82 (FP1) | Supported (separate native module build) |
| Nokia 808 PureView | **Tested on hardware.** Use the native build `RetroBuds-808` (full 360x640 screen, no Python needed). The PyS60 2.0 build also works but Belle runs it in a 360x480 window. |
| PyS60 2.0 build (`GalaxyBudsManager_pys60_2.sis`) | Tested on the 808 (v0.9.2 to 0.10); 0.11.1 not re-run on hardware |

## Native Nokia 808 app

`native808/` is a C++ (Avkon) rewrite for the Nokia 808 only: full 360x640 screen (the PyS60 runtime gets a scaled 360x480 window on Belle), same pages and Galaxy Buds protocol, no Python runtime. UID 0xE7A3D50B. It reads the same `C:\Data\retrobuds.cfg`; do not run it together with the PyS60 app (one RFCOMM link to the buds). Build: `sh native808/build.sh`. Tested on a real 808 with Galaxy Buds2 Pro: connect, noise control, EQ page, touch controls, hold actions and hold cycles (read back from the buds), Exit.

## Features

- v0.10: redesigned touch UI (rounded cards, tap-any-mode ANC / Off / Ambient selector, toggle rows). First run shows a pairing guide: pair the buds in the phone Bluetooth settings, come back, and the app finds them in the phone Bluetooth list (`btscan.paired()`) and connects by itself.
- Battery level (left, right, case) shown as rings on the Home page
- Noise control: ANC, Ambient, Off (tap the dial to cycle ANC > Ambient > Off)
- Equalizer presets: Balanced, Bass boost, Smooth, Dynamic, Clear, Treble boost
- Toggles: Voice detect, Amplify ambient, Touch controls, Seamless connection, Double tap earbud edge
- Find my earbuds (ring on/off)
- Pairing from the phone through a native `btscan` module (inquiry scan and pair), with a manual address fallback

The PyS60 app has five pages (dots at the bottom): Home, Sound, Touch controls (gestures, hold actions, call gestures), Settings (hold cycles, voice detect duration, seamless connection, sound sync) and Find my earbuds. The older three-page layout:

| Page | Contents |
|---|---|
| Galaxy Buds2 Pro (Home) | L/R/case battery rings, connection state, noise dial |
| Sound | 6 equalizer tiles, Voice detect and Amplify ambient switches |
| Find my earbuds | START/STOP ring button, Touch controls / Seamless / Double tap pills |

Touch (when `appuifw.touch_enabled()` is true or the screen is 640 px or taller): tap targets, swipe left/right between pages, tap the dots, tap the three-dot overflow in the header for the menu below. A touch event callback is registered on every build, but PyS60 1.4.5 delivers no touch events.

Keys: Up/Down move the highlight, Left/Right switch page, Select activates (cycles noise on Home, applies EQ or toggles on the other pages). In the setup list Select applies and Left cancels.

Menu (Options, and the header overflow on touch): Connect, Refresh battery, Set up new buds, Pair with buds, Forget buds, Buds address, RFCOMM channel, About. On touch phones the Options menu also has "Noise control" (ANC, Off, Ambient) and "Controls" submenus.

## Install

Grab the `.sis` files from the [releases page](https://github.com/RetroSym/RetroBuds/releases). Versions: PyS60 app 0.11.1, native 808 app 0.1.3.

- Standard build (`pys60/build_sis.sh`, `GalaxyBudsManager.sis` in `pys60/dist/`): needs the **Python for S60 1.4.5** runtime. Used on N79/N82.
- PyS60 2.0 build (`RUNTIME=2.0`, `GalaxyBudsManager_pys60_2.sis`): needs the **PyS60 2.0** runtime and the touch events it provides. Untested on hardware.

Release asset names may differ from the build output names. The SIS is self-signed (UID 0xE7A3D5FC), so the phone must allow installing self-signed apps.

## Usage

1. Open Options > "Set up new buds" (also runs on first start when no address is saved). Put the buds in pairing mode (lid open, hold the case button until the light flashes), pick them from the scan list (or "Enter address manually"), accept the pairing request, passcode 0000 if asked.
2. The app then connects and saves the address (`C:\Data\retrobuds.cfg`). It retries every 8 seconds while offline. Use "Pair with buds" to redo pairing for the saved address.
3. For music and calls, connect the audio profile in the phone's Bluetooth > Paired devices.

Log: `E:\retrobuds_log.txt` (falls back to `C:\Data\retrobuds_log.txt`).

## Build

Needs the Symbian toolchain layout the scripts expect (sibling directories `retrosend/tools`, `retrotorch`, `symbiolink`, `symbian-sdk` and `symbian-s60v3-toolchain`).

```
pys60/build_sis.sh              # PyS60 1.4.5 SIS -> pys60/dist/GalaxyBudsManager.sis
RUNTIME=2.0 pys60/build_sis.sh  # PyS60 2.0 SIS -> pys60/dist/GalaxyBudsManager_pys60_2.sis (run native/build25.sh first)
native/build.sh                 # btscan.pyd + btscan_fp1.pyd -> native/out (symbian-sdk, FP2 and FP1)
native/build25.sh               # kf_btscan.pyd -> native/out25 (symbian-s60v3-toolchain, PyS60 2.0)
```

`build_sis.sh` bundles `btscan.pyd` and `btscan_fp1.pyd` from `native/out` if they exist. The 2.0 build requires `native/out25/kf_btscan.pyd`. `native/build_test_sis.sh` builds a native test SIS.

## Known limits

- The RFCOMM channel is fixed at 20 (default). PyS60 only discovers 0x1101 services and Bluetooth service discovery is denied on the N79, so there is no probing. Change it via the "RFCOMM channel" menu item (only the saved channel is tried).
- Without the native scan module the address must be entered by hand (the default offered is the author's buds).
- Noise control, EQ and find commands are sent, but the audible noise control effect was not confirmed.
- Reading from the buds uses blocking recv right after a send; non-blocking recv returned no data on the phone.
- Self-signed installs allow only LocalServices, NetworkServices, ReadUserData, WriteUserData, UserEnvironment and Location.

## Credit

If you build on this, a link back to this repository is appreciated.

## License

MIT, see [LICENSE](LICENSE).
