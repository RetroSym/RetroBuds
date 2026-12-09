#!/bin/sh
# Builds kf_btscan.pyd for PyS60 2.0 (Python 2.5) into out25/. Needs the python25 SDK
# plug-in in symbian-s60v3-toolchain/s60_32 (symbiolink/docs/PYS60-2.0.md section 2).
set -e
cd "$(dirname "$0")"
S=$(cd ../../symbian-s60v3-toolchain && pwd)
export EPOCROOT=$S/s60_32/
export PATH=$S/gnupoc-bin:$S/csl-gcc/bin:$PATH
cd group25
bldmake bldfiles
abld build gcce urel
cd ..
mkdir -p out25
cp "$EPOCROOT/epoc32/release/gcce/urel/kf_btscan.pyd" out25/
ls -la out25
