#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
ditto -x -k dist/ChickDeskPet-macOS.zip "$tmp"
app="$tmp/蓝帽小鸡.app"
binary="$app/Contents/MacOS/ChickDeskPet"
codesign --verify --strict --all-architectures --verbose=2 "$app"
lipo -verify_arch arm64 x86_64 "$binary"
test -x "$binary"
"$binary" --smoke-test
