import random
import sys
import time
import ctypes
import ctypes.util
import queue
import threading
from pathlib import Path

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QCursor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget


def resource_path(name: str) -> str:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return str(root / name)


def app_icon_path() -> str:
    """Return the native icon format for the current operating system."""
    filename = "icon.ico" if sys.platform == "win32" else "icon.icns"
    return resource_path(f"assets/{filename}")


class DesktopPet(QWidget):
    MIN_SCALE = 0.35
    MAX_SCALE = 1.55

    def __init__(self):
        super().__init__()
        self.source = QPixmap(resource_path("assets/base_original_clean_v6.png"))
        self.mouse_layer = QPixmap(resource_path("assets/left_hand_mouse_original_recut_v7.png"))
        self.keyboard_arm_layer = QPixmap(resource_path("assets/right_hand_original_recut_v6.png"))
        self.mouse_source_box = (234, 362, 227, 224)
        self.keyboard_source_box = (871, 296, 70, 183)
        if (
            self.source.isNull()
            or self.mouse_layer.isNull()
            or self.keyboard_arm_layer.isNull()
        ):
            raise RuntimeError("无法载入桌宠图片")

        self.scale_factor = 0.50
        self.always_on_top = True
        self.drag_origin = QPoint()
        self.window_origin = QPoint()
        self.dragging = False
        self.interaction_index = 0
        self.bubble_text = ""
        self.bubble_opacity = 0.0
        self.anim_kind = ""
        self.anim_frame = 0
        self.base_pos = QPoint()
        self.visual_sx = 1.0
        self.visual_sy = 1.0
        self.visual_angle = 0.0
        self.cursor_offset_x = 0.0
        self.cursor_offset_y = 0.0
        self.key_bounce = 0.0
        self.last_key_time = 0.0
        self.typing_until = 0.0
        self.typing_phase = 0
        self.last_near_reaction = 0.0
        self.last_cursor_pos = QCursor.pos()
        self.mouse_motion_until = 0.0
        self.active_poll_until = 0.0
        self.mouse_frame_tick = 0
        self.mouse_hand_x = 0.0
        self.mouse_hand_y = 0.0
        self.mouse_hand_angle = 0.0
        # 右手默认保持原图的抬手姿势，按键时直接垂直下落，不做旋转。
        self.typing_hand_angle = 0.0
        self.typing_hand_offset_y = 0.0
        self.typing_hand_scale_y = 1.0
        self.typing_hand_press = 0.0
        self.typing_hand_flip_y = 1.0
        self.key_events = queue.SimpleQueue()
        self.keyboard_listener = None
        self.nsevent_monitor = None
        self.event_tap = None
        self.event_tap_runloop = None
        self.event_tap_callback = None
        self._pressed_keys = set()
        self._cg = None
        self.keyboard_permission = True
        self._setup_global_input()
        self._setup_keyboard_listener()
        self._setup_nsevent_monitor()
        self._setup_event_tap()

        self.dialogues = [
            "再摸一下嘛～", "键盘今天也很努力！", "摸鱼被发现啦！",
            "小埋充电中…", "今天也要开心呀！", "零食分你一口！",
            "工作先暂停三秒！", "哎呀，吓我一跳！", "嘿嘿，被你点到啦！",
        ]

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # 置顶只提升桌宠图层，不抢夺当前软件的键盘焦点。
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if sys.platform == "darwin":
            # Qt.Tool 在 macOS 应用失去焦点后可能被系统自动隐藏。
            self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setWindowTitle("小埋桌宠")
        self.setWindowIcon(QIcon(app_icon_path()))
        self._apply_window_flags()
        self._resize_for_scale()

        active_screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        screen = active_screen.availableGeometry()
        self.move(screen.right() - self.width() - 28, screen.bottom() - self.height() - 20)

        self.anim_timer = QTimer(self)
        # 互动动画采用约 40fps；相比 60fps 更省电，肉眼仍然足够流畅。
        self.anim_timer.setInterval(25)
        self.anim_timer.timeout.connect(self._animate)
        self.bubble_timer = QTimer(self)
        self.bubble_timer.setSingleShot(True)
        self.bubble_timer.timeout.connect(self._hide_bubble)
        self.input_timer = QTimer(self)
        # 自适应省电：静止时 10fps，检测到鼠标或键盘输入后临时恢复 25fps。
        self.input_timer.setInterval(100)
        self.input_timer.timeout.connect(self._follow_mouse_and_keyboard)
        self.input_timer.start()
        self._setup_tray_menu()
        if not self.keyboard_permission:
            QTimer.singleShot(700, self._show_keyboard_permission_hint)

    def _setup_tray_menu(self):
        """菜单栏图标用于调整桌宠和退出程序。"""
        self.tray = QSystemTrayIcon(QIcon(app_icon_path()), self)
        self.tray.setToolTip("小埋桌宠")
        menu = QMenu()

        self.tray_top_action = QAction("始终置顶", menu)
        self.tray_top_action.setCheckable(True)
        self.tray_top_action.setChecked(self.always_on_top)
        self.tray_top_action.triggered.connect(self._toggle_top)
        menu.addAction(self.tray_top_action)

        size_menu = menu.addMenu("调整大小")
        for label, value in [("迷你（50%）", 0.50), ("标准（75%）", 0.75),
                             ("大号（100%）", 1.00), ("特大（130%）", 1.30)]:
            action = size_menu.addAction(label)
            action.triggered.connect(lambda checked=False, v=value: self._set_scale(v))

        menu.addSeparator()
        menu.addAction("退出程序").triggered.connect(QApplication.quit)
        self.tray.setContextMenu(menu)
        self.tray.show()

    def _show_keyboard_permission_hint(self):
        self.bubble_text = "请在系统设置中允许“输入监控”后重启我～"
        self.bubble_opacity = 1.0
        self.bubble_timer.start(6000)
        self.update()

    def _setup_global_input(self):
        """直接调用 macOS CoreGraphics，不额外安装键盘监听库。"""
        if sys.platform != "darwin":
            return
        try:
            path = ctypes.util.find_library("ApplicationServices")
            self._cg = ctypes.CDLL(path)
            self._cg.CGEventSourceKeyState.argtypes = [ctypes.c_int, ctypes.c_ushort]
            self._cg.CGEventSourceKeyState.restype = ctypes.c_bool
            # 主动申请“输入监控”，否则 pynput 在其他应用中收不到字母键。
            if hasattr(self._cg, "CGPreflightListenEventAccess"):
                self._cg.CGPreflightListenEventAccess.restype = ctypes.c_bool
                self._cg.CGRequestListenEventAccess.restype = ctypes.c_bool
                self.keyboard_permission = bool(self._cg.CGPreflightListenEventAccess())
                if not self.keyboard_permission:
                    self.keyboard_permission = bool(self._cg.CGRequestListenEventAccess())
        except Exception:
            self._cg = None

    def _setup_keyboard_listener(self):
        """监听其他应用中的真实键盘输入，并主动请求 macOS 辅助功能权限。"""
        try:
            if sys.platform == "darwin":
                from ApplicationServices import AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt
                AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True})
            from pynput import keyboard
            self.keyboard_listener = keyboard.Listener(
                on_press=lambda _key: self.key_events.put(time.monotonic())
            )
            self.keyboard_listener.daemon = True
            self.keyboard_listener.start()
        except Exception:
            self.keyboard_listener = None

    def _setup_nsevent_monitor(self):
        """使用 macOS 原生 NSEvent 监听其他应用中的按键。"""
        try:
            from AppKit import NSEvent, NSEventMaskKeyDown
            self.nsevent_monitor = NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
                NSEventMaskKeyDown,
                lambda _event: self.key_events.put(time.monotonic()),
            )
        except Exception:
            self.nsevent_monitor = None

    def _setup_event_tap(self):
        """启动独立的 macOS CGEventTap，确保 Codex 等其他应用中的按键可被监听。"""
        def run_tap():
            try:
                from Quartz import (
                    CGEventMaskBit,
                    CGEventTapCreate,
                    CGEventTapEnable,
                    kCGEventKeyDown,
                    kCGHeadInsertEventTap,
                    kCGSessionEventTap,
                    kCGEventTapOptionListenOnly,
                )
                from CoreFoundation import (
                    CFMachPortCreateRunLoopSource,
                    CFRunLoopAddSource,
                    CFRunLoopGetCurrent,
                    CFRunLoopRun,
                    kCFRunLoopCommonModes,
                )

                def callback(_proxy, event_type, event, _refcon):
                    if event_type == kCGEventKeyDown:
                        self.key_events.put(time.monotonic())
                    return event

                self.event_tap_callback = callback
                self.event_tap = CGEventTapCreate(
                    kCGSessionEventTap,
                    kCGHeadInsertEventTap,
                    kCGEventTapOptionListenOnly,
                    CGEventMaskBit(kCGEventKeyDown),
                    callback,
                    None,
                )
                if self.event_tap is None:
                    return
                source = CFMachPortCreateRunLoopSource(None, self.event_tap, 0)
                self.event_tap_runloop = CFRunLoopGetCurrent()
                CFRunLoopAddSource(self.event_tap_runloop, source, kCFRunLoopCommonModes)
                CGEventTapEnable(self.event_tap, True)
                CFRunLoopRun()
            except Exception:
                self.event_tap = None

        threading.Thread(target=run_tap, name="XiaomaiKeyTap", daemon=True).start()

    def _apply_window_flags(self):
        # 使用普通无边框窗口而不是 Qt.Tool，避免切换到其他 Mac 应用时消失。
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Window
            | Qt.WindowType.NoDropShadowWindowHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        if self.always_on_top:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.show()
        if self.always_on_top:
            self.raise_()

    def _image_size(self) -> QSize:
        max_width = 520
        ratio = min(1.0, max_width / self.source.width())
        return QSize(
            max(120, int(self.source.width() * ratio * self.scale_factor)),
            max(90, int(self.source.height() * ratio * self.scale_factor)),
        )

    def _resize_for_scale(self):
        size = self._image_size()
        self.resize(size.width() + 28, size.height() + 86)
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        image_size = self._image_size()
        draw_w = image_size.width() * self.visual_sx
        draw_h = image_size.height() * self.visual_sy
        x = (self.width() - draw_w) / 2
        bottom = self.height() - 7
        y = bottom - draw_h
        painter.save()
        pivot_x = x + draw_w / 2
        pivot_y = y + draw_h
        painter.translate(pivot_x, pivot_y)
        painter.rotate(self.visual_angle)
        painter.translate(-pivot_x, -pivot_y)
        painter.drawPixmap(QRectF(x, y, draw_w, draw_h), self.source, QRectF(self.source.rect()))

        # 身体、桌面和键盘使用固定底图；左手和白色鼠标作为同一图层一起移动。
        painter.save()
        # 左臂现在是从原图完整抠出的整只手臂，以肩部连接点旋转，避免手腕断开。
        mouse_pivot_x = x + draw_w * (470 / 1254)
        mouse_pivot_y = y + draw_h * (370 / 885)
        painter.translate(mouse_pivot_x, mouse_pivot_y)
        painter.rotate(self.mouse_hand_angle)
        painter.translate(-mouse_pivot_x, -mouse_pivot_y)
        mx, my, mw, mh = self.mouse_source_box
        painter.drawPixmap(
            QRectF(
                x + draw_w * mx / 1254,
                y + draw_h * my / 885,
                draw_w * mw / 1254,
                draw_h * mh / 885,
            ),
            self.mouse_layer,
            QRectF(self.mouse_layer.rect()),
        )
        painter.restore()

        # 右手同样直接从原图抠出，以肩部为固定点转到键盘上。
        painter.save()
        # 翻转轴沿桌面的斜边：原图中从 (0,335) 到 (1254,520)，
        # 约倾斜 8.39°。先把该斜边旋转为水平线再垂直翻转。
        desk_axis_x = x + draw_w * (905 / 1254)
        desk_axis_y = y + draw_h * ((335 + (520 - 335) * 905 / 1254) / 885)
        desk_axis_angle = 8.39
        painter.translate(desk_axis_x, desk_axis_y)
        painter.rotate(desk_axis_angle)
        painter.scale(1.0, self.typing_hand_flip_y)
        painter.rotate(-desk_axis_angle)
        painter.translate(-desk_axis_x, -desk_axis_y)
        hand_pivot_x = x + draw_w * (905 / 1254)
        hand_pivot_y = y + draw_h * (520 / 885)
        painter.translate(hand_pivot_x, hand_pivot_y)
        painter.rotate(self.typing_hand_angle)
        painter.translate(-hand_pivot_x, -hand_pivot_y)
        kx, ky, kw, kh = self.keyboard_source_box
        painter.drawPixmap(
            QRectF(
                x + draw_w * kx / 1254,
                y + draw_h * ky / 885,
                draw_w * kw / 1254,
                draw_h * kh / 885,
            ),
            self.keyboard_arm_layer,
            QRectF(self.keyboard_arm_layer.rect()),
        )
        painter.restore()
        painter.restore()

        if self.bubble_text and self.bubble_opacity > 0:
            painter.setOpacity(self.bubble_opacity)
            font = QFont("PingFang SC", max(12, int(15 * min(1.2, self.scale_factor))))
            font.setWeight(QFont.Weight.DemiBold)
            painter.setFont(font)
            metrics = painter.fontMetrics()
            text_w = metrics.horizontalAdvance(self.bubble_text)
            bubble_w = min(self.width() - 18, text_w + 34)
            bubble_h = 42
            bx = max(8, min(self.width() - bubble_w - 8, (self.width() - bubble_w) / 2))
            by = 6

            path = QPainterPath()
            path.addRoundedRect(QRectF(bx, by, bubble_w, bubble_h), 16, 16)
            tail_x = min(bx + bubble_w - 34, max(bx + 28, self.width() * 0.62))
            path.moveTo(tail_x - 8, by + bubble_h - 1)
            path.lineTo(tail_x + 2, by + bubble_h + 12)
            path.lineTo(tail_x + 10, by + bubble_h - 1)
            path.closeSubpath()
            painter.setPen(QPen(QColor(96, 61, 35, 210), 2))
            painter.setBrush(QColor(255, 252, 235, 245))
            painter.drawPath(path)
            painter.setPen(QColor(75, 46, 29))
            painter.drawText(QRectF(bx, by, bubble_w, bubble_h), Qt.AlignmentFlag.AlignCenter, self.bubble_text)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_origin = event.globalPosition().toPoint()
            self.window_origin = self.pos()
            self.dragging = False
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self._show_menu(event.globalPosition().toPoint())
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            delta = event.globalPosition().toPoint() - self.drag_origin
            if delta.manhattanLength() > 4:
                self.dragging = True
                self.move(self.window_origin + delta)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and not self.dragging:
            self._start_interaction()
        event.accept()

    def wheelEvent(self, event):
        step = 0.08 if event.angleDelta().y() > 0 else -0.08
        self._set_scale(self.scale_factor + step)
        event.accept()

    def closeEvent(self, event):
        if self.nsevent_monitor is not None:
            try:
                from AppKit import NSEvent
                NSEvent.removeMonitor_(self.nsevent_monitor)
            except Exception:
                pass
        if self.event_tap_runloop is not None:
            try:
                from CoreFoundation import CFRunLoopStop
                CFRunLoopStop(self.event_tap_runloop)
            except Exception:
                pass
        if self.keyboard_listener is not None:
            try:
                self.keyboard_listener.stop()
            except Exception:
                pass
        super().closeEvent(event)

    def _set_scale(self, value):
        old_center = self.geometry().center()
        self.scale_factor = max(self.MIN_SCALE, min(self.MAX_SCALE, value))
        self._resize_for_scale()
        self.move(old_center - self.rect().center())

    def _show_menu(self, pos):
        menu = QMenu(self)
        size_menu = menu.addMenu("调整大小")
        for label, value in [("迷你（50%）", 0.50), ("标准（75%）", 0.75),
                             ("大号（100%）", 1.00), ("特大（130%）", 1.30)]:
            action = size_menu.addAction(label)
            action.triggered.connect(lambda checked=False, v=value: self._set_scale(v))
        menu.addSeparator()
        top_action = QAction("始终置顶", menu)
        top_action.setCheckable(True)
        top_action.setChecked(self.always_on_top)
        top_action.triggered.connect(self._toggle_top)
        menu.addAction(top_action)
        menu.addSeparator()
        quit_action = menu.addAction("退出程序")
        quit_action.triggered.connect(QApplication.quit)
        menu.exec(pos)

    def _toggle_top(self, checked):
        current_pos = self.pos()
        self.always_on_top = checked
        if hasattr(self, "tray_top_action"):
            self.tray_top_action.setChecked(checked)
        self._apply_window_flags()
        self.move(current_pos)

    def _start_interaction(self):
        if self.anim_timer.isActive():
            return
        self.bubble_text = random.choice(self.dialogues)
        self.bubble_opacity = 1.0
        self.bubble_timer.start(2200)
        self.anim_kind = ("jump", "squash", "shake")[self.interaction_index % 3]
        self.interaction_index += 1
        self.anim_frame = 0
        self.base_pos = self.pos()
        self.anim_timer.start()
        self.update()

    def _follow_mouse_and_keyboard(self):
        """桌宠持续朝向鼠标，并在检测到全局键盘输入时敲击回应。"""
        old_mouse_angle = self.mouse_hand_angle
        old_press = self.typing_hand_press
        old_flip = self.typing_hand_flip_y
        cursor = QCursor.pos()
        cursor_delta = cursor - self.last_cursor_pos
        self.last_cursor_pos = cursor
        center = self.frameGeometry().center()
        dx = cursor.x() - center.x()
        dy = cursor.y() - center.y()
        distance = max(1.0, (dx * dx + dy * dy) ** 0.5)

        # 真实鼠标的相对方向映射到图片内鼠标图层，移动范围限制在鼠标垫内。
        # 扩大鼠标手臂的跟随幅度，同时保持肩部连接点固定。
        target_angle = max(-16.0, min(16.0, dx / 110.0 + dy / 280.0))
        self.mouse_hand_angle += (target_angle - self.mouse_hand_angle) * 0.52

        now = time.monotonic()
        if cursor_delta.manhattanLength() >= 2:
            self.mouse_motion_until = now + 0.12
            self.active_poll_until = now + 0.35
            self.mouse_frame_tick += 1
        if distance < max(self.width(), self.height()) * 0.62 and now - self.last_near_reaction > 4.0:
            self.last_near_reaction = now
            if not self.anim_timer.isActive():
                self.bubble_text = random.choice(["鼠标来啦！", "抓到你啦～", "别挠我痒痒！"])
                self.bubble_opacity = 1.0
                self.bubble_timer.start(1500)

        key_down = set()
        # CGEventTap 正常工作时，按键会直接进入队列，无需每帧扫描近百个键码。
        # 只有事件监听创建失败时才启用轮询后备。
        if (
            self._cg is not None
            and self.event_tap is None
            and self.keyboard_listener is None
            and self.nsevent_monitor is None
        ):
            # 仅轮询常用键作为 pynput 的后备方案，避免每帧调用数百次系统 API。
            keycodes = list(range(0, 51)) + [
                53, 65, 67, 69, 71, 75, 76, 78,
                81, 82, 83, 84, 85, 86, 87, 88, 89,
                91, 92, 96, 97, 98, 100, 101, 103, 105, 107, 109,
                111, 113, 114, 115, 116, 117, 118, 119, 120, 121,
                122, 123, 124, 125, 126,
            ]
            try:
                key_down = {
                    code for code in keycodes
                    if (
                        self._cg.CGEventSourceKeyState(1, code)
                        or self._cg.CGEventSourceKeyState(0, code)
                    )
                }
            except Exception:
                self._cg = None

        listener_pressed = False
        try:
            while True:
                self.key_events.get_nowait()
                listener_pressed = True
        except queue.Empty:
            pass

        newly_pressed = key_down - self._pressed_keys
        self._pressed_keys = key_down
        if newly_pressed or listener_pressed:
            self.last_key_time = now
            self.typing_until = now + 0.22
            self.active_poll_until = now + 0.45
            self.typing_phase += 1
            if (newly_pressed or listener_pressed) and not self.bubble_text:
                self.bubble_text = random.choice(["哒哒哒！", "键盘收到！", "认真敲字中～", "这个字我会！"])
                self.bubble_opacity = 1.0
                self.bubble_timer.start(1200)
        # 每个按键只播放一次“垂直下落→回弹”。右手保持原始方向，
        # 不旋转、不翻转、不左右移动。
        if now < self.typing_until:
            import math
            progress = max(0.0, min(1.0, 1.0 - (self.typing_until - now) / 0.22))
            self.typing_hand_press = math.sin(math.pi * progress)
        else:
            self.typing_hand_press = 0.0

        # 只在发生互动时提高检测频率，静止后自动回到低功耗状态。
        target_interval = 40 if now < self.active_poll_until else 100
        if self.input_timer.interval() != target_interval:
            self.input_timer.setInterval(target_interval)
        self.typing_hand_flip_y = 1.0 - 2.0 * self.typing_hand_press
        self.typing_hand_scale_y = 1.0
        self.typing_hand_angle = 0.0
        self.typing_hand_offset_y = 0.0
        if not self.anim_timer.isActive():
            self.visual_sx += (1.0 - self.visual_sx) * 0.28
            self.visual_sy += (1.0 - self.visual_sy) * 0.28
        needs_repaint = (
            cursor_delta.manhattanLength() > 0
            or abs(self.mouse_hand_angle - old_mouse_angle) > 0.01
            or abs(self.typing_hand_press - old_press) > 0.01
            or abs(self.typing_hand_flip_y - old_flip) > 0.01
            or now < self.typing_until
        )
        if needs_repaint:
            self.update()

    def _hide_bubble(self):
        self.bubble_text = ""
        self.bubble_opacity = 0.0
        self.update()

    def _animate(self):
        import math
        self.anim_frame += 1
        t = self.anim_frame / 36.0
        if self.anim_kind == "jump":
            height = int(52 * math.sin(math.pi * min(t, 1.0)))
            self.move(self.base_pos.x(), self.base_pos.y() - height)
        elif self.anim_kind == "squash":
            pulse = math.sin(math.pi * min(t, 1.0))
            self.visual_sx = 1.0 + 0.22 * pulse
            self.visual_sy = 1.0 - 0.25 * pulse
            self.update()
        else:
            offset = int(12 * math.sin(self.anim_frame * 1.35) * (1.0 - min(t, 1.0)))
            self.move(self.base_pos.x() + offset, self.base_pos.y())

        if t >= 1.0:
            self.anim_timer.stop()
            self.move(self.base_pos)
            self.visual_sx = self.visual_sy = 1.0
            self.update()


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)
    pet = DesktopPet()
    pet.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
