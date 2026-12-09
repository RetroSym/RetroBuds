# RetroBuds

Galaxy Buds2 Pro client for Nokia S60 phones, written in Python for S60 with a small native Bluetooth module.

## Supported phones

| Phone | Status |
|---|---|
| Nokia N79 | Tested on hardware |
| Nokia N82 (FP1) | Supported (separate native module build) |
| Nokia 808 PureView | **Untested on hardware.** The touch UI is written for its 360x640 screen only. |
| PyS60 2.0 build (`*-pys60-2.0.sis`) | **Untested on hardware** |

## Features

- Battery level (left, right, case)
- Noise control: ANC, Ambient, Off
- Equalizer presets: Balanced, Bass boost, Smooth, Dynamic, Clear, Treble boost
- Voice detect, touch controls, amplify ambient toggles
- Find my earbuds (ring on/off)
- Pairing from the phone through a native `btscan` module (inquiry scan and pair)

On touch phones (screen height 640 or more, or PyS60 2.0 touch) the app uses a tappable UI; otherwise it uses the d-pad menus.

## Install

Grab the `.sis` files from the [releases page](https://github.com/manojanasuri16/RetroBuds/releases).

- `RetroBuds-<version>.sis`: needs the **Python for S60 1.4.5** runtime installed. Non-touch UI on N79/N82.
- `RetroBuds-<version>-pys60-2.0.sis`: needs the **PyS60 2.0** runtime. Gives the touch UI. Untested on hardware.

The SIS is self-signed, so the phone must allow installing self-signed apps.

## Usage

1. Use "Set up new buds" / "Pair with buds" in the menu to pair (the phone asks to accept pairing; the passcode is 0000).
2. Connect. The app asks for the buds' Bluetooth address (`aa:bb:cc:dd:ee:ff`) and remembers it.

## Build

Needs the Symbian toolchain layout the scripts expect (sibling directories `retrosend/tools`, `symbian-sdk` or `symbian-s60v3-toolchain`).

```
pys60/build_sis.sh              # PyS60 1.4.5 SIS -> pys60/dist/
RUNTIME=2.0 pys60/build_sis.sh  # PyS60 2.0 SIS (run native/build25.sh first)
native/build.sh                 # btscan.pyd + btscan_fp1.pyd (1.4.5)
native/build25.sh               # kf_btscan.pyd (PyS60 2.0)
```

`build_sis.sh` bundles the native modules from `native/out` automatically if they exist.

## Known limits

- The RFCOMM channel is fixed at 20 (default). PyS60 only discovers 0x1101 services and Bluetooth service discovery is denied on the N79, so there is no probing. Change it via the "RFCOMM channel" menu item.
- The Bluetooth address must be entered by hand (the default offered is the author's buds).
- Noise control, EQ and find commands are sent, but the audible noise control effect was not confirmed.
- Reading from the buds uses blocking recv right after a send; non-blocking recv returned no data on the phone.
- Self-signed installs allow only LocalServices, NetworkServices, ReadUserData, WriteUserData, UserEnvironment and Location.

## License

MIT, see [LICENSE](LICENSE).
