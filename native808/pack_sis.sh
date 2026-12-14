#!/bin/sh
# Packs build/fp2/out/* into dist/RetroBuds808.sis, self-signed (cert/ is made once, git-ignore it).
# Platform dependency: S60 3rd Edition (0x101F7961), as every app of this repo set.
set -e
cd "$(dirname "$0")"
NOKIA=$(cd ../.. && pwd)
TOOLS=${TOOLS:-$NOKIA/retrosend/tools}
PY=${PY:-$TOOLS/mamba/py27/bin/python2}
ENS=${ENS:-$TOOLS/ensymble/src/ensymble.py}
VERSION=${1:-$(sed -n 's/^#define RB_VERSION "\([0-9.]*\)".*/\1/p' src/app.hrh)}
O=build/fp2/out
mkdir -p cert
if [ ! -f cert/key.pem ]; then
  openssl req -x509 -newkey rsa:1024 -sha1 -nodes -not_before 20080101000000Z -not_after 20371231000000Z \
    -subj "/CN=RetroBuds/O=RetroBuds" -keyout cert/key.pem -out cert/cert.pem 2>/dev/null
  openssl rsa -in cert/key.pem -traditional -out cert/key.pem 2>/dev/null
fi
S=build/sis
rm -rf "$S" && mkdir -p "$S/sys/bin" "$S/resource/apps" "$S/private/10003a3f/import/apps"
cp "$O/retrobuds808.exe" "$S/sys/bin/"
cp "$O/retrobuds808.rsc" "$O/retrobuds808_aif.mif" "$S/resource/apps/"
cp "$O/retrobuds808_reg.rsc" "$S/private/10003a3f/import/apps/"
mkdir -p dist
"$PY" "$ENS" simplesis --uid=0xE7A3D50B --version="$VERSION" --caption="Galaxy Buds Manager" --vendor="RetroBuds" \
  --cert=cert/cert.pem --privkey=cert/key.pem "$S" dist/RetroBuds808.sis </dev/null >build/simplesis.log 2>&1 \
  || { cat build/simplesis.log; exit 1; }
echo "dist/RetroBuds808.sis: $(wc -c <dist/RetroBuds808.sis) bytes"
