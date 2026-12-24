#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p work/downloads
cd work
host=$(uname -s)-$(uname -m)

download() (
    name=$1
    url=$2
    mkdir -p "$name"
    cd "$name"
    curl -fsSL --retry 5 --retry-all-errors "$url" -o download.bin
    python3 -c 'import hashlib,sys; print(hashlib.sha256(open("download.bin","rb").read()).hexdigest(), sys.argv[1])' "$url" | tee -a ../downloads/sha256.txt
    case "$url" in
        *.AppImage)
            chmod +x download.bin
            ./download.bin --appimage-extract >/dev/null
            ;;
        *.dmg)
            hdiutil attach -nobrowse -readonly -mountpoint mount download.bin >/dev/null
            cp -R mount/*.app .
            hdiutil detach mount >/dev/null
            ;;
        *.tar.zip) unzip -p download.bin | tar xf - ;;
        *.zip) unzip -q download.bin ;;
        *) tar xzf download.bin ;;
    esac
    rm download.bin
)

github=https://github.com
pancake() {
    case $host in
        Linux-x86_64) suffix=linux-x64.tar.gz ;;
        Linux-aarch64) suffix=linux-arm64.tar.gz ;;
        Darwin-arm64) suffix=mac-arm64.zip ;;
    esac
    download "$1" "$github/ZimengXiong/PancakeSlicer/releases/download/v$2/PancakeSlicer-$2-$suffix"
}

for name in "$@"; do
    case $name in
        new) pancake new 0.6.0 ;;
        old) pancake old 0.5.15 ;;
        orca)
            case $host in
                Linux-x86_64) file=OrcaSlicer_Linux_AppImage_Ubuntu2404_V2.5.4.AppImage ;;
                Linux-aarch64) file=OrcaSlicer_Linux_AppImage_Ubuntu2404_aarch64_V2.5.4.AppImage ;;
                Darwin-arm64) file=OrcaSlicer_Mac_universal_V2.5.4.dmg ;;
            esac
            download orca "$github/OrcaSlicer/OrcaSlicer/releases/download/v2.5.4/$file"
            ;;
        bambu) download bambu "$github/bambulab/BambuStudio/releases/download/v02.09.02.65/BambuStudio_ubuntu24.04-v02.09.02.65-20261208142859.AppImage" ;;
        prusa) download prusa "$github/prusa3d/PrusaSlicer/releases/download/version_2.8.1/PrusaSlicer-2.8.1%2Blinux-x64-newer-distros-GTK3-202409181416.AppImage" ;;
        super) download super "$github/supermerill/SuperSlicer/releases/download/2.5.59.13/SuperSlicer_2.5.59.13_linux64_240701.tar.zip" ;;
        cura) download cura "$github/Ultimaker/Cura/releases/download/5.14.1/UltiMaker-Cura-5.14.1-linux-X64.AppImage" ;;
        gladius) download gladius "$github/GladiusSlicer/GladiusSlicer/releases/download/v0.3.0a/gladius_slicer.tar.gz" ;;
        three) download three https://registry.npmjs.org/three-slicer/-/three-slicer-0.5.0.tgz ;;
    esac
done
