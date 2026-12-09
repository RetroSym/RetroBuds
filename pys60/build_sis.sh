#!/bin/sh
set -e
cd "$(dirname "$0")"
TOOLS=../../retrosend/tools
PY=$(cd $TOOLS && pwd)/mamba/py27/bin/python2
ENS=$TOOLS/ensymble/src/ensymble.py
VERSION=$(sed -n 's/^VERSION = u"\([0-9.]*\)".*/\1/p' rbuds_app.py)
mkdir -p build dist cert
if [ ! -f cert/key.pem ]; then
  openssl req -x509 -newkey rsa:1024 -sha1 -nodes -not_before 20080101000000Z -not_after 20371231000000Z \
    -subj "/CN=RetroBuds/O=RetroBuds" -keyout cert/key.pem -out cert/cert.pem
  openssl rsa -in cert/key.pem -traditional -out cert/key.pem
fi
RUNTIME=${RUNTIME:-1.4}   # target PyS60 runtime: 1.4 (1.4.5, Python 2.2) or 2.0 (Python 2.5)
OUT=dist/GalaxyBudsManager.sis
python3 ../../retrotorch/pys60/tools/check_py22.py rbuds_app.py launcher.py
rm -rf build/app && mkdir -p build/app
cp launcher.py build/app/default.py; cp rbuds_app.py build/app/
EXTRAS=""
for m in btscan btscan_fp1; do
  if [ -f ../native/out/$m.pyd ]; then
    mkdir -p build/app/root/sys/bin
    cp ../native/out/$m.pyd build/app/root/sys/bin/
    echo "including native module $m.pyd"
  fi
done
[ -d build/app/root ] && EXTRAS="--extrasdir=root"
CAPS_=${CAPS:-LocalServices+NetworkServices+ReadUserData+WriteUserData+UserEnvironment+Location}
if [ "$RUNTIME" = "2.0" ]; then
  # PyS60 2.0 (Python 2.5): packager generated from the 2.0 sources, recipe in
  # symbiolink/docs/PYS60-2.0.md. Native module: native/build25.sh -> out25/kf_btscan.pyd
  T=${PYS60_20:-$(cd ../../symbian-s60v3-toolchain/pys60-2.0.0 && pwd)}
  ENS20=$(pwd)/build/ensymble20
  [ -f ../native/out25/kf_btscan.pyd ] || { echo "run native/build25.sh first" >&2; exit 1; }
  $PY ../../symbiolink/scripts/ensymble20.py $T/src/src/tools/py2sis/ensymble $T/packager/PythonForS60 $ENS20
  rm -rf build/app/root
  mkdir -p build/app/extras/sys/bin
  cp ../native/out25/kf_btscan.pyd build/app/extras/sys/bin/
  OUT2=$(pwd)/dist/GalaxyBudsManager_pys60_2.sis
  (cd $ENS20 && $PY ensymble.py py2sis --uid=0xE7A3D5FC --appname=GalaxyBudsManager --version=$VERSION \
    --caption="Galaxy Buds Manager" --shortcaption="Buds Manager" --vendor=RetroBuds --icon=$(pwd)/../../icon.svg \
    --caps=$CAPS_ --heapsize=4k,4M --sourcecode --mode=pys60 --platform-uid=0x101f7961 --extrasdir=extras \
    --cert=$(pwd)/../../cert/cert.pem --privkey=$(pwd)/../../cert/key.pem $(pwd)/../../build/app $OUT2 </dev/null)
  rm -f $ENS20/debug.txt
  ls -la dist
  exit 0
fi
$PY $ENS py2sis --uid=0xE7A3D5FC --appname=GalaxyBudsManager --version=$VERSION --caption="Galaxy Buds Manager" --shortcaption="Buds Manager" \
  --vendor=RetroBuds --drive=C --icon=icon.svg --caps=${CAPS:-LocalServices+NetworkServices+ReadUserData+WriteUserData+UserEnvironment+Location} \
  --heapsize=4k,4M $EXTRAS --cert=cert/cert.pem --privkey=cert/key.pem build/app $OUT </dev/null
ls -la dist
