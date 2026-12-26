#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build
swiftc -swift-version 5 -target arm64-apple-macosx14.0 -O -emit-library guide/Vision.swift -o build/VisionBridge.dylib -Xlinker -install_name -Xlinker @rpath/VisionBridge.dylib
