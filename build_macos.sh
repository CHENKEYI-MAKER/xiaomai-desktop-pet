#!/bin/zsh
set -euo pipefail
cd "${0:A:h}"

rm -rf build "dist/小埋桌宠.app"
.venv/bin/pyinstaller \
  --noconfirm \
  --clean \
  --windowed \
  --name "小埋桌宠" \
  --osx-bundle-identifier "com.chenkeyi.xiaomai.desktop-pet" \
  --icon assets/icon.icns \
  --add-data "assets/base_original_clean_v6.png:assets" \
  --add-data "assets/left_hand_mouse_original_recut_v7.png:assets" \
  --add-data "assets/right_hand_original_recut_v6.png:assets" \
  --add-data "assets/icon.icns:assets" \
  main.py

codesign --force --deep --sign - \
  --requirements '=designated => identifier "com.chenkeyi.xiaomai.desktop-pet"' \
  "dist/小埋桌宠.app"
echo "完成：$PWD/dist/小埋桌宠.app"
