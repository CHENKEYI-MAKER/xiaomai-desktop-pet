# 小埋桌宠（macOS / Windows）

基于 PySide6 的透明、无边框桌面宠物。

- 支持 macOS 及 Windows 10/11 x64
- 左键拖动；单击依次触发跳跃、压扁回弹、左右抖动
- 滚轮缩放
- 右键菜单：调整大小、置顶开关、退出
- 随机中文对话气泡始终绘制在角色上方
- 从用户原图重新精细抠出的左右手图层：身体和桌面固定，打字时右手转向键盘，移动鼠标时只转动左手和白色鼠标
- 自适应省电：静止时降低检测频率，互动时自动恢复流畅度

## 下载

前往 [Releases](https://github.com/CHENKEYI-MAKER/xiaomai-desktop-pet/releases/latest) 下载：

- `小埋桌宠-macOS.zip`
- `小埋桌宠-Windows-x64.exe`
- `小埋桌宠-Windows-x64.zip`

## 隐私

键盘监听只用于触发本地敲键盘动画，不记录输入内容，不写入日志，也不通过网络发送任何数据。
macOS 首次运行时需要在“系统设置 → 隐私与安全性 → 输入监控”中允许本程序。

## 源码运行

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
.venv/bin/python main.py
```

## 打包

```bash
./build_macos.sh
```

Windows 10/11 x64 可直接双击：

```text
dist/小埋桌宠-Windows-x64.exe
```

Windows 版本为独立单文件程序，无需安装 Python。首次运行单文件程序时，
解压运行库可能需要几秒钟。若 SmartScreen 提示未知发布者，可选择
“更多信息”→“仍要运行”。

重新交叉打包 Windows x64 版本：

```bash
./build_windows.sh
```

## 许可

- 程序代码采用 [MIT License](LICENSE)。
- 小埋角色及图片素材不包含在 MIT 授权范围内，详见 [ASSETS_LICENSE.md](ASSETS_LICENSE.md)。
