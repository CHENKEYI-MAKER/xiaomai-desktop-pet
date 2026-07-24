#!/usr/bin/env bash
set -euo pipefail
xvfb-run -a wine64 C:\\Python310\\python.exe -m PyInstaller \
  --noconfirm --clean --onefile --windowed \
  --name "XiaomaiDesktopPet" \
  --icon assets/icon.ico \
  --add-data 'assets/base_original_clean_v6.png;assets' \
  --add-data 'assets/left_hand_mouse_original_recut_v7.png;assets' \
  --add-data 'assets/right_hand_original_recut_v6.png;assets' \
  --add-data 'assets/icon.ico;assets' \
  main.py
