#!/bin/sh
# Throwaway test package for btscan.pyd (UID 0xE7A3D5FF). Uninstall after use.
set -e
cd "$(dirname "$0")"
TOOLS=../../../retrosend/tools
PY=$TOOLS/mamba/py27/bin/python2
CERT=../../pys60/cert
$PY $TOOLS/ensymble/src/ensymble.py py2sis --uid=0xE7A3D5FF --appname=btscantest --version=0.0.1 --vendor=RetroBuds \
  --caps=LocalServices+NetworkServices+ReadUserData+WriteUserData+UserEnvironment+Location --extrasdir=root \
  --cert=$CERT/cert.pem --privkey=$CERT/key.pem app btscantest.sis </dev/null
