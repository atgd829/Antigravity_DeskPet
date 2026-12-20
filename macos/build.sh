#!/bin/bash
set -euo pipefail

macos_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
root="$(cd "$macos_dir/.." && pwd -P)"
build="$(mktemp -d "${TMPDIR:-/tmp}/ChickDeskPet.XXXXXXXX")"
trap 'rm -rf -- "$build"' EXIT

app="$build/蓝帽小鸡.app"
resources="$app/Contents/Resources"
executable="$app/Contents/MacOS/ChickDeskPet"
mkdir -p "$app/Contents/MacOS" "$resources/config"
plutil -lint "$macos_dir/Info.plist"
cp "$macos_dir/Info.plist" "$app/Contents/Info.plist"
cp "$root/config/animations.json" "$resources/config/"
cp -R "$root/frames" "$resources/"

sdk="$(xcrun --sdk macosx --show-sdk-path)"
for arch in x86_64 arm64; do
    xcrun --sdk macosx swiftc -swift-version 5 -O -sdk "$sdk" \
        -target "$arch-apple-macosx12.0" -framework AppKit \
        -module-name ChickDeskPet "$macos_dir"/*.swift -o "$build/$arch"
done
xcrun lipo -create "$build/x86_64" "$build/arm64" -output "$executable"
xcrun lipo "$executable" -verify_arch x86_64 arm64

iconset="$build/ChickDeskPet.iconset"
mkdir "$iconset"
for size in 16 32 128 256 512; do
    for scale in 1 2; do
        pixels=$((size * scale))
        suffix=""
        if [[ "$scale" == 2 ]]; then suffix="@2x"; fi
        sips -z "$pixels" "$pixels" "$resources/frames/idle/frame_01.png" \
            --out "$iconset/icon_${size}x${size}${suffix}.png" >/dev/null
    done
done
iconutil -c icns "$iconset" -o "$resources/ChickDeskPet.icns"

codesign --force --sign - "$app"
codesign --verify --strict --all-architectures --verbose=2 "$app"
archive="ChickDeskPet-macOS.zip"
ditto -c -k --keepParent "$app" "$build/$archive"
mkdir -p "$root/dist"
mv "$build/$archive" "$root/dist/$archive"
printf 'Created %s\n' "$root/dist/$archive"
