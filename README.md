# RetroBuds

Galaxy Buds2 Pro client for Nokia S60 phones, written in Python for S60 with a small native Bluetooth module.

## Supported phones

| Phone | Status |
|---|---|
| Nokia N79 | Tested on hardware |
| Nokia N82 (FP1) | Supported (separate native module build) |
| Nokia 808 PureView | **Untested on hardware.** The touch UI is written for its 360x640 screen only. |
| PyS60 2.0 build (`GalaxyBudsManager_pys60_2.sis`) | **Untested on hardware** |

## Features

- Battery level (left, right, case) shown as rings on the Home page
- Noise control: ANC, Ambient, Off (tap the dial to cycle ANC > Ambient > Off)
- Equalizer presets: Balanced, Bass boost, Smooth, Dynamic, Clear, Treble boost
- Toggles: Voice detect, Amplify ambient, Touch controls, Seamless connection, Double tap earbud edge
- Find my earbuds (ring on/off)
- Pairing from the phone through a native `btscan` module (inquiry scan and pair), with a manual address fallback

Three pages, shown as dots at the bottom:

| Page | Contents |
|---|---|
| Galaxy Buds2 Pro (Home) | L/R/case battery rings, connection state, noise dial |
| Sound | 6 equalizer tiles, Voice detect and Amplify ambient switches |
| Find my earbuds | START/STOP ring button, Touch controls / Seamless / Double tap pills |

Touch (when `appuifw.touch_enabled()` is true or the screen is 640 px or taller): tap targets, swipe left/right between pages, tap the dots, tap the three-dot overflow in the header for the menu below. A touch event callback is registered on every build, but PyS60 1.4.5 delivers no touch events.

Keys: Up/Down move the highlight, Left/Right switch page, Select activates (cycles noise on Home, applies EQ or toggles on the other pages). In the setup list Select applies and Left cancels.

Menu (Options, and the header overflow on touch): Connect, Refresh battery, Set up new buds, Pair with buds, Forget buds, Buds address, RFCOMM channel, About. On touch phones the Options menu also has "Noise control" (ANC, Off, Ambient) and "Controls" submenus.

## Install

Grab the `.sis` files from the [releases page](https://github.com/manojanasuri16/RetroBuds/releases). Version in source: 0.9.1.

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

## License

MIT, see [LICENSE](LICENSE).
