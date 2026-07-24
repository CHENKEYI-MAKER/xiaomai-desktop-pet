#!/bin/zsh
set -euo pipefail
cd "${0:A:h}"

command -v docker >/dev/null || {
  echo "需要 Docker/Colima 才能交叉打包 Windows 版本。"
  exit 1
}

docker build --platform linux/amd64 \
  -f packaging/windows/Dockerfile \
  -t xiaomai-windows-builder .

docker run --platform linux/amd64 --rm \
  -v "$PWD:/src" \
  xiaomai-windows-builder \
  bash packaging/windows/build-in-container.sh

cp dist/XiaomaiDesktopPet.exe "dist/小埋桌宠-Windows-x64.exe"
echo "完成：$PWD/dist/小埋桌宠-Windows-x64.exe"
