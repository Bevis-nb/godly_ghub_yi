from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QPushButton, QSlider, QMessageBox, QDialog, QColorDialog, QFrame,
    QSizeGrip, QComboBox
)
from PySide6.QtCore import Qt, Signal, QTimer, QPoint, QSize
from PySide6.QtGui import QPixmap, QImage, QColor, QMouseEvent, QWheelEvent, QFont, QCursor

import sys
import os
import numpy as np
import cv2
import math
import time
import ctypes
import ctypes.wintypes
import threading
import configparser
import random
from collections import deque

from driver.English_typemod import KMLJ
from driver.mouse_backend import (
    MOUSE_DRIVER_OPTIONS, MOUSE_DRIVER_LABELS, DEFAULT_MOUSE_DRIVER,
    create_mouse_driver, load_mouse_driver_setting, save_mouse_driver_setting,
)
from driver.dx_cv import CV, capture_specify_area


# ===================== 防检测模块 =====================
class AntiDetection:
    WDA_EXCLUDEFROMCAPTURE = 0x00000011
    WDA_NONE = 0x00000000
    GWL_EXSTYLE = -20
    WS_EX_TOOLWINDOW = 0x00000080
    WS_EX_APPWINDOW = 0x00040000
    ThreadHideFromDebugger = 0x11

    # SetWindowPos flags
    SWP_FRAMECHANGED = 0x0020
    SWP_NOMOVE = 0x0002
    SWP_NOSIZE = 0x0001
    SWP_NOZORDER = 0x0004
    SWP_NOACTIVATE = 0x0010

    def __init__(self):
        self.user32 = ctypes.windll.user32
        self.kernel32 = ctypes.windll.kernel32
        self.ntdll = ctypes.windll.ntdll
        self._fake_title = self._generate_fake_title()
        self._hwnd = None

    @staticmethod
    def _generate_fake_title():
        fake_names = [
            "Windows Update Assistant", "Microsoft Text Input Application",
            "Windows Security Health Service", "Runtime Broker",
            "Desktop Window Manager", "System Settings",
            "Windows Shell Experience Host", "Background Task Host",
        ]
        return random.choice(fake_names)

    def setup_window_protection(self, hwnd):
        """仅反截屏，不动任务栏图标"""
        self._hwnd = hwnd
        if not hwnd:
            return
        try:
            result = self.user32.SetWindowDisplayAffinity(hwnd, self.WDA_EXCLUDEFROMCAPTURE)
            print(f"[AntiDetect] {'✓' if result else '✗'} 反截屏设置")
        except Exception as e:
            print(f"[AntiDetect] 反截屏异常: {e}")

    def hide_taskbar_icon(self, hwnd):
        """隐藏任务栏图标"""
        if not hwnd:
            return
        try:
            ex = self.user32.GetWindowLongW(hwnd, self.GWL_EXSTYLE)
            ex = (ex | self.WS_EX_TOOLWINDOW) & ~self.WS_EX_APPWINDOW
            self.user32.SetWindowLongW(hwnd, self.GWL_EXSTYLE, ex)
            self.user32.SetWindowPos(
                hwnd, None, 0, 0, 0, 0,
                self.SWP_FRAMECHANGED | self.SWP_NOMOVE | self.SWP_NOSIZE |
                self.SWP_NOZORDER | self.SWP_NOACTIVATE
            )
            print("[Stealth] ✓ 任务栏图标已隐藏")
        except Exception as e:
            print(f"[Stealth] 隐藏图标异常: {e}")

    def show_taskbar_icon(self, hwnd):
        """恢复任务栏图标"""
        if not hwnd:
            return
        try:
            ex = self.user32.GetWindowLongW(hwnd, self.GWL_EXSTYLE)
            ex = (ex & ~self.WS_EX_TOOLWINDOW) | self.WS_EX_APPWINDOW
            self.user32.SetWindowLongW(hwnd, self.GWL_EXSTYLE, ex)
            self.user32.SetWindowPos(
                hwnd, None, 0, 0, 0, 0,
                self.SWP_FRAMECHANGED | self.SWP_NOMOVE | self.SWP_NOSIZE |
                self.SWP_NOZORDER | self.SWP_NOACTIVATE
            )
            print("[Stealth] ✓ 任务栏图标已恢复")
        except Exception as e:
            print(f"[Stealth] 恢复图标异常: {e}")

    def set_fake_window_title(self, hwnd):
        if not hwnd:
            return
        try:
            self.user32.SetWindowTextW(hwnd, self._fake_title)
        except Exception:
            pass

    def hide_all_threads(self):
        THREAD_SET_INFORMATION = 0x0020
        for t in threading.enumerate():
            try:
                if hasattr(t, 'native_id') and t.native_id:
                    h = self.kernel32.OpenThread(THREAD_SET_INFORMATION, False, t.native_id)
                    if h:
                        self.ntdll.NtSetInformationThread(h, self.ThreadHideFromDebugger, None, 0)
                        self.kernel32.CloseHandle(h)
            except Exception:
                pass

    def remove_window_protection(self, hwnd):
        if not hwnd:
            return
        try:
            self.user32.SetWindowDisplayAffinity(hwnd, self.WDA_NONE)
        except Exception:
            pass

    @staticmethod
    def randomize_process_name():
        try:
            sys.argv[0] = random.choice(["svchost.exe", "conhost.exe", "dllhost.exe"])
        except Exception:
            pass

    @staticmethod
    def clear_console_title():
        try:
            ctypes.windll.kernel32.SetConsoleTitleW("Windows Command Processor")
        except Exception:
            pass


# ===================== 全局热键监听器 =====================
class GlobalHotkeyListener:
    WH_KEYBOARD_LL = 13
    WM_KEYDOWN = 0x0100
    WM_SYSKEYDOWN = 0x0104

    def __init__(self):
        self.callbacks = {}
        self._hook = None
        self._thread = None
        self._stop = threading.Event()
        self.user32 = ctypes.windll.user32
        self.user32.CallNextHookEx.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_uint, ctypes.c_void_p
        ]
        self.user32.CallNextHookEx.restype = ctypes.c_long
        self.user32.SetWindowsHookExW.argtypes = [
            ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint
        ]
        self.user32.SetWindowsHookExW.restype = ctypes.c_void_p
        self.user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
        self.user32.UnhookWindowsHookEx.restype = ctypes.c_bool
        self.HOOKPROC = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_int, ctypes.c_uint, ctypes.c_void_p
        )
        self._hook_proc = self.HOOKPROC(self._low_level_handler)

    def register(self, vk_code, callback):
        self.callbacks[vk_code] = callback

    def _low_level_handler(self, nCode, wParam, lParam):
        if nCode >= 0 and wParam in (self.WM_KEYDOWN, self.WM_SYSKEYDOWN):
            try:
                vk = ctypes.cast(lParam, ctypes.POINTER(ctypes.c_ulong)).contents.value
                if vk in self.callbacks:
                    self.callbacks[vk]()
            except Exception:
                pass
        return self.user32.CallNextHookEx(self._hook, nCode, wParam, lParam)

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True, name="SvcListener")
        self._thread.start()

    def _run(self):
        self._hook = self.user32.SetWindowsHookExW(
            self.WH_KEYBOARD_LL, self._hook_proc, None, 0
        )
        if not self._hook:
            return
        msg = ctypes.wintypes.MSG()
        while not self._stop.is_set():
            if self.user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                self.user32.TranslateMessage(ctypes.byref(msg))
                self.user32.DispatchMessageW(ctypes.byref(msg))
            else:
                time.sleep(0.005)

    def stop(self):
        self._stop.set()
        if self._hook:
            try:
                self.user32.UnhookWindowsHookEx(self._hook)
                self._hook = None
            except Exception:
                pass


# ===================== 热键映射 =====================
AIM_HOTKEY_OPTIONS = {
    "鼠标右键": 0x02,
    "鼠标左键": 0x01,
    "鼠标侧键1 (后退)": 0x05,
    "鼠标侧键2 (前进)": 0x06,
}

_HOTKEY_SHORT = {
    "鼠标右键": "右键",
    "鼠标左键": "左键",
    "鼠标侧键1 (后退)": "侧键1",
    "鼠标侧键2 (前进)": "侧键2",
}


# ===================== 全局样式表 =====================
GLOBAL_QSS = """
QMainWindow {
    background-color: #1e1e2e;
    border: 1px solid #313244;
}
QWidget {
    color: #cdd6f4;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 12px;
}
QGroupBox {
    background-color: #252537;
    border: 1px solid #45475a;
    border-radius: 8px;
    margin-top: 14px;
    padding-top: 10px;
    font-weight: bold;
    color: #89b4fa;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px; padding: 2px 8px;
    background-color: #313244;
    border-radius: 4px; color: #89b4fa;
}
QLabel { color: #cdd6f4; background: transparent; }
QPushButton {
    background-color: #45475a; color: #cdd6f4; border: none;
    border-radius: 6px; padding: 6px 14px; font-weight: bold; font-size: 13px;
}
QPushButton:hover { background-color: #585b70; }
QPushButton:pressed { background-color: #6c7086; }
QPushButton:disabled { background-color: #313244; color: #585b70; }
QSlider::groove:horizontal {
    border: none; height: 6px; background: #313244; border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #89b4fa; border: 2px solid #89b4fa;
    width: 14px; height: 14px; margin: -6px 0; border-radius: 9px;
}
QSlider::handle:horizontal:hover { background: #74a0e8; border-color: #74a0e8; }
QSlider::sub-page:horizontal { background: #89b4fa; border-radius: 3px; }
QSlider::groove:vertical {
    border: none; width: 6px; background: #313244; border-radius: 3px;
}
QSlider::handle:vertical {
    background: #cba6f7; border: 2px solid #cba6f7;
    height: 14px; width: 14px; margin: 0 -6px; border-radius: 9px;
}
QSlider::handle:vertical:hover { background: #b592e5; border-color: #b592e5; }
QSlider::add-page:vertical { background: #cba6f7; border-radius: 3px; }
QDialog { background-color: #1e1e2e; border: 1px solid #45475a; }
QSizeGrip { background: transparent; width: 12px; height: 12px; }
QComboBox {
    background-color: #313244; color: #cdd6f4; border: 1px solid #45475a;
    border-radius: 6px; padding: 5px 10px; font-size: 12px; font-weight: bold; min-height: 26px;
}
QComboBox:hover { border-color: #89b4fa; background-color: #3b3d54; }
QComboBox::drop-down {
    subcontrol-origin: padding; subcontrol-position: top right; width: 28px;
    border-left: 1px solid #45475a; background: #45475a;
    border-top-right-radius: 6px; border-bottom-right-radius: 6px;
}
QComboBox::down-arrow {
    image: none; border-left: 5px solid transparent;
    border-right: 5px solid transparent; border-top: 6px solid #cdd6f4; margin-right: 6px;
}
QComboBox QAbstractItemView {
    background-color: #313244; color: #cdd6f4; border: 1px solid #45475a;
    selection-background-color: #89b4fa; selection-color: #11111b; padding: 4px; outline: none;
}
QComboBox QAbstractItemView::item { padding: 6px 10px; min-height: 24px; border-radius: 4px; }
QComboBox QAbstractItemView::item:hover { background-color: #45475a; }
"""

START_BTN_STYLE = """
    QPushButton {
        background-color: #a6e3a1; color: #11111b; border: none;
        border-radius: 6px; padding: 6px 14px; font-weight: bold; font-size: 14px;
    }
    QPushButton:hover { background-color: #94d989; }
    QPushButton:pressed { background-color: #7cc97a; }
    QPushButton:disabled { background-color: #313244; color: #585b70; }
"""
STOP_BTN_STYLE = """
    QPushButton {
        background-color: #f38ba8; color: #11111b; border: none;
        border-radius: 6px; padding: 6px 14px; font-weight: bold; font-size: 14px;
    }
    QPushButton:hover { background-color: #eb6f90; }
    QPushButton:pressed { background-color: #d9567a; }
    QPushButton:disabled { background-color: #313244; color: #585b70; }
"""
COLOR_BTN_STYLE = """
    QPushButton {
        background-color: #89b4fa; color: #11111b; border: none;
        border-radius: 6px; padding: 6px 14px; font-weight: bold;
    }
    QPushButton:hover { background-color: #74a0e8; }
"""
FLOAT_BTN_STYLE = """
    QPushButton {
        background-color: #cba6f7; color: #11111b; border: none;
        border-radius: 6px; padding: 6px 14px; font-weight: bold;
    }
    QPushButton:hover { background-color: #b592e5; }
"""
CONFIRM_BTN_STYLE = """
    QPushButton {
        background-color: #a6e3a1; color: #11111b; border: none;
        border-radius: 6px; padding: 6px 14px; font-weight: bold;
    }
    QPushButton:hover { background-color: #94d989; }
"""
CANCEL_BTN_STYLE = """
    QPushButton {
        background-color: #f38ba8; color: #11111b; border: none;
        border-radius: 6px; padding: 6px 14px; font-weight: bold;
    }
    QPushButton:hover { background-color: #eb6f90; }
"""


# ===================== 自定义标题栏（整合 FPS + 运行状态） =====================
class CustomTitleBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(40)
        self._parent = parent
        self._drag_pos = None
        self._is_dragging = False
        self.setStyleSheet("background: #181825; border-bottom: 1px solid #313244;")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 4, 0)
        layout.setSpacing(0)

        dot = QLabel("●")
        dot.setStyleSheet("color: #89b4fa; font-size: 16px;")
        layout.addWidget(dot)
        layout.addSpacing(6)

        title = QLabel("AIM ASSIST")
        title.setStyleSheet("color: #cdd6f4; font-size: 13px; font-weight: bold;")
        layout.addWidget(title)

        sub = QLabel("  DX_CV Color")
        sub.setStyleSheet("color: #585b70; font-size: 10px;")
        layout.addWidget(sub)

        layout.addSpacing(16)

        # 运行状态（移到标题栏）
        self.status_label = QLabel("🔴 已停止")
        self.status_label.setStyleSheet(
            "color: #f9e2af; font-size: 11px; font-weight: bold;"
            "background: #252537; border: 1px solid #45475a;"
            "border-radius: 4px; padding: 2px 10px;"
        )
        self.status_label.setMinimumWidth(180)
        self.status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_label)

        layout.addStretch()

        # 隐身图标
        stealth = QLabel("🛡️")
        stealth.setStyleSheet("font-size: 13px; margin-right: 6px;")
        stealth.setToolTip("防检测启用 | Insert 隐藏/显示 | End 退出")
        layout.addWidget(stealth)

        # FPS（唯一的 FPS 显示）
        self.fps_label = QLabel("FPS: --")
        self.fps_label.setStyleSheet(
            "color: #a6e3a1; font-size: 11px; font-weight: bold;"
            "background: #252537; border: 1px solid #45475a;"
            "border-radius: 4px; padding: 2px 8px; margin-right: 8px;"
        )
        self.fps_label.setFixedWidth(80)
        self.fps_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.fps_label)
        layout.addSpacing(4)

        for text, size, style_fn, slot in [
            ("─", (36, 28), lambda: self._btn_style("#45475a", "#585b70", "#f9e2af"), "_minimize"),
            ("□", (36, 28), lambda: self._btn_style("#45475a", "#585b70", "#a6e3a1"), "_toggle_max"),
            ("✕", (36, 28), lambda: self._btn_style("#45475a", "#f38ba8", "#f38ba8"), "_close"),
        ]:
            btn = QPushButton(text)
            btn.setFixedSize(*size)
            btn.setStyleSheet(style_fn())
            btn.clicked.connect(getattr(self, slot))
            layout.addWidget(btn)
            if text == "□":
                self.btn_max = btn

    @staticmethod
    def _btn_style(bg, hover_bg, text_color):
        return (
            f"QPushButton {{ background: {bg}; color: {text_color}; border: none;"
            f"  border-radius: 4px; font-size: 14px; font-weight: bold; }}"
            f"QPushButton:hover {{ background: {hover_bg}; color: #11111b; }}"
        )

    def update_fps(self, fps_val):
        color = "#a6e3a1" if fps_val >= 60 else "#f9e2af" if fps_val >= 30 else "#f38ba8"
        self.fps_label.setText(f"FPS: {fps_val:.0f}")
        self.fps_label.setStyleSheet(
            f"color: {color}; font-size: 11px; font-weight: bold;"
            "background: #252537; border: 1px solid #45475a;"
            "border-radius: 4px; padding: 2px 8px; margin-right: 8px;"
        )

    def update_status(self, text, color="#f9e2af"):
        self.status_label.setText(text)
        self.status_label.setStyleSheet(
            f"color: {color}; font-size: 11px; font-weight: bold;"
            "background: #252537; border: 1px solid #45475a;"
            "border-radius: 4px; padding: 2px 10px;"
        )

    def _minimize(self):
        if self._parent:
            self._parent.showMinimized()

    def _toggle_max(self):
        if self._parent:
            if self._parent.isMaximized():
                self._parent.showNormal()
            else:
                self._parent.showMaximized()
            self.btn_max.setText("❐" if self._parent.isMaximized() else "□")

    def _close(self):
        if self._parent:
            self._parent.close()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self._parent.frameGeometry().topLeft()
            self._is_dragging = True

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._is_dragging and self._drag_pos and (event.buttons() & Qt.LeftButton):
            if self._parent.isMaximized():
                self._parent.showNormal()
                self.btn_max.setText("□")
                geo = self._parent.geometry()
                self._drag_pos = QPoint(geo.width() // 2, 18)
            self._parent.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._is_dragging = False
        self._drag_pos = None

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._toggle_max()


# ===================== 平滑鼠标 =====================
class SmoothMouse:
    _kernel32 = ctypes.WinDLL('kernel32')
    _freq = ctypes.c_int64()
    _kernel32.QueryPerformanceFrequency(ctypes.byref(_freq))

    def __init__(self, mouse_driver, stop_event=None):
        self.mouse = mouse_driver
        self.min_steps = 3
        self.max_steps = 15
        self.scale_factor = 8.0
        self.delay_us = 2000
        self.stop_event = stop_event

    def microsecond_sleep(self, us):
        if us <= 0:
            return
        freq = self._freq.value
        if freq <= 0:
            return
        start = ctypes.c_int64()
        end = ctypes.c_int64()
        self._kernel32.QueryPerformanceCounter(ctypes.byref(start))
        target = int(freq * us / 1e6)
        while True:
            if self.stop_event and self.stop_event.is_set():
                return
            self._kernel32.QueryPerformanceCounter(ctypes.byref(end))
            if end.value - start.value >= target:
                return

    def smooth_move(self, x, y):
        if (x == 0 and y == 0) or (self.stop_event and self.stop_event.is_set()):
            return
        dist = math.sqrt(x * x + y * y)
        steps = int(min(max(dist / self.scale_factor, self.min_steps), self.max_steps))
        if steps <= 0:
            steps = 1
        ex, ey = 0.0, 0.0
        sx, sy = x / steps, y / steps
        for _ in range(steps):
            if self.stop_event and self.stop_event.is_set():
                return
            ex += sx
            ey += sy
            mx, my = int(round(ex)), int(round(ey))
            ex -= mx
            ey -= my
            if mx != 0 or my != 0:
                self.mouse.MoveR(mx, my)
                self.microsecond_sleep(self.delay_us)


# ===================== 智能瞄准 =====================
class SmartAimSystem:
    def __init__(self):
        self.head_offset_pct = 36
        self.x_speed = 1.0
        self.y_speed = 1.0
        self.ema_alpha = 0.35
        self.jump_threshold = 40.0
        self.dead_zone = 2.0
        self.smoothed_center = None
        self.last_valid_center = None

    def set_x_speed(self, v):
        self.x_speed = max(0.1, min(5.0, v))

    def set_y_speed(self, v):
        self.y_speed = max(0.1, min(5.0, v))

    def reset_filter(self):
        self.smoothed_center = None
        self.last_valid_center = None

    def filter_center(self, cx, cy):
        if self.last_valid_center is not None:
            dx = cx - self.last_valid_center[0]
            dy = cy - self.last_valid_center[1]
            if math.sqrt(dx * dx + dy * dy) > self.jump_threshold:
                return None
        if self.smoothed_center is None:
            self.smoothed_center = (cx, cy)
        else:
            a = self.ema_alpha
            self.smoothed_center = (
                self.smoothed_center[0] * (1 - a) + cx * a,
                self.smoothed_center[1] * (1 - a) + cy * a,
            )
        self.last_valid_center = self.smoothed_center
        return self.smoothed_center

    def calculate_head_position(self, top_loc, bottom_loc):
        bbox_h = abs(bottom_loc[1] - top_loc[1])
        cx = (top_loc[0] + bottom_loc[0]) / 2
        cy = (top_loc[1] + bottom_loc[1]) / 2
        filtered = self.filter_center(cx, cy)
        if filtered is None:
            return None
        cx, cy = filtered
        offset = bbox_h * (abs(self.head_offset_pct) / 100)
        head_y = cy - (offset * np.sign(self.head_offset_pct))
        return cx, head_y, bbox_h

    def calculate_move(self, aim_x, aim_y, win_w, win_h):
        mx = (aim_x - win_w / 2) * self.x_speed
        my = (aim_y - win_h / 2) * self.y_speed
        dist = math.sqrt(mx * mx + my * my)
        if dist > 40:
            s = 40 / dist
            mx *= s
            my *= s
        if abs(mx) < self.dead_zone:
            mx = 0
        if abs(my) < self.dead_zone:
            my = 0
        return mx, my


# ===================== FPS 计数器 =====================
class FPSCounter:
    def __init__(self, window_size=60):
        self._ts = deque(maxlen=window_size)

    def tick(self):
        self._ts.append(time.perf_counter())

    def get_fps(self):
        if len(self._ts) < 2:
            return 0.0
        dt = self._ts[-1] - self._ts[0]
        return (len(self._ts) - 1) / dt if dt > 0 else 0.0


# ===================== 颜色选择对话框 =====================
class ColorPickerDialog(QDialog):
    def __init__(self, parent=None, initial_color=None, tolerance=0x10):
        super().__init__(parent)
        self.setWindowTitle("颜色选取")
        self.setMinimumWidth(360)
        self.current_color = initial_color or QColor(255, 255, 0)
        self.tolerance = tolerance
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(14, 14, 14, 14)

        self.color_label = QLabel()
        self.color_label.setFixedHeight(50)
        self.color_label.setAlignment(Qt.AlignCenter)
        self._update_color_label()
        layout.addWidget(self.color_label)

        pick_btn = QPushButton("🎨  打开系统取色器")
        pick_btn.setMinimumHeight(32)
        pick_btn.setStyleSheet(COLOR_BTN_STYLE)
        pick_btn.clicked.connect(self._pick_color)
        layout.addWidget(pick_btn)

        tol_lay = QHBoxLayout()
        tl = QLabel("容差")
        tl.setMinimumWidth(40)
        tol_lay.addWidget(tl)
        self.tol_slider = QSlider(Qt.Horizontal)
        self.tol_slider.setRange(0, 255)
        self.tol_slider.setValue(self.tolerance)
        self.tol_label = QLabel(f"{self.tolerance}")
        self.tol_label.setMinimumWidth(36)
        self.tol_label.setAlignment(Qt.AlignCenter)
        self.tol_slider.valueChanged.connect(self._on_tol)
        tol_lay.addWidget(self.tol_slider)
        tol_lay.addWidget(self.tol_label)
        layout.addLayout(tol_lay)

        self.preview_label = QLabel("ps: " + self.build_ps())
        self.preview_label.setStyleSheet("color: #a6adc8; font-size: 11px;")
        layout.addWidget(self.preview_label)

        btn_lay = QHBoxLayout()
        ok = QPushButton("✓  确定")
        ok.setMinimumHeight(32)
        ok.setStyleSheet(CONFIRM_BTN_STYLE)
        ok.clicked.connect(self.accept)
        cancel = QPushButton("✗  取消")
        cancel.setMinimumHeight(32)
        cancel.setStyleSheet(CANCEL_BTN_STYLE)
        cancel.clicked.connect(self.reject)
        btn_lay.addWidget(ok)
        btn_lay.addWidget(cancel)
        layout.addLayout(btn_lay)

    def _update_color_label(self):
        tc = "#11111b" if self.current_color.lightness() > 128 else "#cdd6f4"
        self.color_label.setText(self.current_color.name().upper())
        self.color_label.setStyleSheet(
            f"background: {self.current_color.name()}; color: {tc};"
            "font-weight: bold; font-size: 16px; border: 2px solid #45475a; border-radius: 6px;"
        )

    def _pick_color(self):
        c = QColorDialog.getColor(self.current_color, self, "选择颜色")
        if c.isValid():
            self.current_color = c
            self._update_color_label()
            self.preview_label.setText("ps: " + self.build_ps())

    def _on_tol(self, v):
        self.tolerance = v
        self.tol_label.setText(str(v))
        self.preview_label.setText("ps: " + self.build_ps())

    def build_ps(self):
        hex_c = self.current_color.name().lstrip('#').upper()
        t = max(0, min(255, self.tolerance))
        return f"{hex_c}-{t:02X}{t:02X}{t:02X}"


# ===================== 悬浮预览窗 =====================
class FloatingPreview(QWidget):
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.Tool)
        self._drag_pos = None
        self._base_size = 220
        self._scale = 1.0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        self.label = QLabel("等待检测...")
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setStyleSheet(
            "background: #11111b; color: #a6e3a1; border: 2px solid #a6e3a1;"
            "border-radius: 6px; font-size: 11px; font-weight: bold;"
        )
        self.label.setMinimumSize(self._base_size, self._base_size)
        layout.addWidget(self.label)
        self.resize(self._base_size, self._base_size)

    def set_image(self, img: QImage):
        if img.isNull():
            return
        s = int(self._base_size * self._scale)
        pix = QPixmap.fromImage(img).scaled(s, s, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.label.setPixmap(pix)

    def set_status_text(self, text):
        self.label.setPixmap(QPixmap())
        self.label.setText(text)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        elif e.button() == Qt.RightButton:
            self.close()

    def mouseMoveEvent(self, e):
        if self._drag_pos and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None

    def wheelEvent(self, e):
        d = e.angleDelta().y()
        self._scale = min(3.0, self._scale + 0.1) if d > 0 else max(0.5, self._scale - 0.1)
        s = int(self._base_size * self._scale)
        self.label.setMinimumSize(s, s)
        self.resize(s, s)

    def closeEvent(self, e):
        self.closed.emit()
        super().closeEvent(e)

    def apply_capture_protection(self):
        hwnd = int(self.winId())
        if hwnd:
            try:
                ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, 0x00000011)
            except Exception:
                pass


# ===================== 主窗口 =====================
class AimAssistMainWindow(QMainWindow):
    frame_ready = Signal(QImage)
    status_changed = Signal(str)
    fps_updated = Signal(float)
    toggle_visibility_signal = Signal()
    force_quit_signal = Signal()

    RESIZE_MARGIN = 6

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setMinimumSize(1100, 750)

        self.load_config()

        self.screen_w, self.screen_h = 1600, 900
        self.win_size_w, self.win_size_h = 150, 150

        self.aim_running = False
        self.recognition_enabled = False

        self.head_offset_pct = 36
        self.x_speed = 1.0
        self.y_speed = 1.0

        self.target_color = QColor(255, 255, 0)
        self.color_tolerance = 0x10
        self.ps_string = self._build_ps()

        self.aim_hotkey_name = "鼠标右键"
        self.aim_hotkey_vk = AIM_HOTKEY_OPTIONS[self.aim_hotkey_name]

        self.stop_event = threading.Event()
        # ===== 鼠标驱动选择（罗技 / 易键鼠）=====
        self.mouse_driver_name = load_mouse_driver_setting()
        self.mouse_status = ''
        self._mouse_combo_ready = False
        self.mouse_driver = None
        self.smooth_mouse = None
        self.aim_system = SmartAimSystem()
        self.cv_detector = None
        self.fps_counter = FPSCounter(60)

        self._resize_dir = None
        self._resize_start_pos = None
        self._resize_start_geo = None
        self._window_visible = True

        self.anti_detect = AntiDetection()
        self.anti_detect.randomize_process_name()
        self.anti_detect.clear_console_title()

        self.init_ui()
        self.init_mouse()
        self.init_detector()

        self.frame_ready.connect(self._on_frame_ready)
        self.status_changed.connect(self._on_status_text)
        self.frame_ready.connect(self._on_floating_frame)
        self.fps_updated.connect(self._on_fps)
        self.toggle_visibility_signal.connect(self._toggle_visibility_slot)
        self.force_quit_signal.connect(self._force_quit_slot)

        self.floating = FloatingPreview()
        self.floating.closed.connect(lambda: None)
        self.floating.move(20, 20)
        self.floating.hide()

        self.hotkey_listener = GlobalHotkeyListener()
        self.hotkey_listener.register(0x2D, lambda: self.toggle_visibility_signal.emit())
        self.hotkey_listener.register(0x23, lambda: self.force_quit_signal.emit())
        self.hotkey_listener.start()

        self.detect_thread = threading.Thread(
            target=self.detect_thread_func, daemon=True, name="SvcWorker"
        )
        self.detect_thread.start()

        QTimer.singleShot(200, self._apply_anti_detection)

    # ---------- 防检测 ----------
    def _apply_anti_detection(self):
        hwnd = int(self.winId())
        if hwnd:
            self.anti_detect.setup_window_protection(hwnd)
            self.anti_detect.set_fake_window_title(hwnd)
            self.anti_detect.hide_all_threads()
        if hasattr(self, 'floating'):
            self.floating.apply_capture_protection()
    
    # ---------- Insert / End ----------
    def _toggle_visibility_slot(self):
        hwnd = int(self.winId()) if self.winId() else 0
        if self._window_visible:
            self.hide()
            if hasattr(self, 'floating') and self.floating.isVisible():
                self.floating.hide()
            if hwnd:
                self.anti_detect.hide_taskbar_icon(hwnd)
            self._window_visible = False
        else:
            if hwnd:
                self.anti_detect.show_taskbar_icon(hwnd)
            self.show()
            self.raise_()
            self.activateWindow()
            self._window_visible = True

    def _force_quit_slot(self):
        self._cleanup_and_exit()

    def _cleanup_and_exit(self):
        self.stop_event.set()
        try:
            if self.mouse_driver is not None and hasattr(self.mouse_driver, 'close'):
                self.mouse_driver.close()
        except Exception:
            pass
        hwnd = int(self.winId()) if self.winId() else 0
        if hwnd:
            self.anti_detect.remove_window_protection(hwnd)
        if hasattr(self, 'hotkey_listener'):
            self.hotkey_listener.stop()
        if hasattr(self, 'floating'):
            try:
                self.floating.close()
            except Exception:
                pass
        if hasattr(self, 'detect_thread') and self.detect_thread.is_alive():
            self.detect_thread.join(timeout=1)
        QApplication.quit()

    # ---------- 配置 ----------
    def load_config(self):
        self.sat_scale = 2.1
        self.cont_scale = 1.1
        self.bright_offset = 2.0
        for p in [r"F:\Codex-project\val_ghub\driver\aim_assist_config.ini",
                   "driver/aim_assist_config.ini"]:
            if os.path.exists(p):
                try:
                    cfg = configparser.ConfigParser()
                    cfg.read(p, encoding='utf-8')
                    if cfg.has_section('PREPROCESS'):
                        self.sat_scale = cfg.getfloat('PREPROCESS', 'saturation_scale', fallback=self.sat_scale)
                        self.cont_scale = cfg.getfloat('PREPROCESS', 'contrast_scale', fallback=self.cont_scale)
                        self.bright_offset = cfg.getfloat('PREPROCESS', 'brightness_offset', fallback=self.bright_offset)
                except Exception:
                    pass
                break

    def preprocess_frame(self, img):
        if img is None:
            return None

        # 1. 调整对比度 (alpha) 与 亮度 (beta)
        if self.cont_scale != 1.0 or self.bright_offset != 0:
            img = cv2.convertScaleAbs(
                img, 
                alpha=self.cont_scale, 
                beta=self.bright_offset
            )

        # 2. 调整饱和度 (HSV 空间的 S 通道)
        if self.sat_scale != 1.0:
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
            h, s, v = cv2.split(hsv)
            # 转换为 float 计算以防 255 截断溢出
            s = np.clip(s.astype(np.float32) * self.sat_scale, 0, 255).astype(np.uint8)
            img = cv2.cvtColor(cv2.merge([h, s, v]), cv2.COLOR_HSV2BGR)

        return img

    def _build_ps(self):
        hx = self.target_color.name().lstrip('#').upper()
        t = max(0, min(255, self.color_tolerance))
        return f"{hx}-{t:02X}{t:02X}{t:02X}"

    def _hotkey_short(self):
        return _HOTKEY_SHORT.get(self.aim_hotkey_name, self.aim_hotkey_name)

    def init_mouse(self):
        try:
            self.mouse_driver = create_mouse_driver(self.mouse_driver_name)
            self.smooth_mouse = SmoothMouse(self.mouse_driver, self.stop_event)
            self.mouse_status = f'驱动：{MOUSE_DRIVER_LABELS.get(self.mouse_driver_name, self.mouse_driver_name)}'
            print(f'🖱 {self.mouse_status}')
        except Exception as e:
            self.mouse_driver = None
            self.mouse_status = f'驱动初始化失败：{e}'
            print(f'鼠标驱动初始化失败：{e}')
            QMessageBox.critical(self, '错误', f'鼠标驱动初始化失败：{e}')

    def _on_mouse_driver_changed(self, text):
        """切换鼠标驱动（罗技 / 易键鼠），立即重建驱动实例"""
        if not self._mouse_combo_ready:
            return
        name = MOUSE_DRIVER_OPTIONS.get(text)
        if not name or name == self.mouse_driver_name:
            return
        try:
            if self.mouse_driver is not None and hasattr(self.mouse_driver, 'close'):
                self.mouse_driver.close()
        except Exception:
            pass
        self.mouse_driver_name = name
        self.mouse_driver = None
        self.smooth_mouse = None
        self.init_mouse()
        save_mouse_driver_setting(name)
        if hasattr(self, 'mouse_indicator'):
            ok = self.mouse_driver is not None
            self.mouse_indicator.setText(
                ('当前：' if ok else '失败：') + MOUSE_DRIVER_LABELS.get(name, name)
            )
            self.mouse_indicator.setStyleSheet(
                'font-weight: bold; color: %s; padding: 4px;'
                'background: #1e1e2e; border: 1px solid #45475a;'
                'border-radius: 4px; font-size: 11px;' % ('#89b4fa' if ok else '#f38ba8')

            )
        print(f'🖱 鼠标驱动已切换为：{text}')

    def init_detector(self):
        try:
            cx = self.screen_w // 2 - self.win_size_w // 2
            cy = self.screen_h // 2 - self.win_size_h // 2
            frame = capture_specify_area(cx, cy, cx + self.win_size_w, cy + self.win_size_h)
            if frame is not None:
                frame = self.preprocess_frame(frame)
                self.cv_detector = CV(img=frame, windowName='AimAssist')
        except Exception as e:
            print(f'init detector failed: {e}')
            self.cv_detector = None

    # ==================== UI ====================
    def init_ui(self):
        central = QWidget()
        central.setStyleSheet("background: #1e1e2e;")
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)

        self.title_bar = CustomTitleBar(self)
        root.addWidget(self.title_bar)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("background: #313244; border: none;")
        sep.setFixedHeight(1)
        root.addWidget(sep)

        content = QWidget()
        content_lay = QHBoxLayout(content)
        content_lay.setSpacing(10)
        content_lay.setContentsMargins(12, 10, 12, 10)

        # ── 左列 ──
        left = QWidget()
        left_lay = QVBoxLayout(left)
        left_lay.setSpacing(6)
        left_lay.setContentsMargins(0, 0, 0, 0)

        # 瞄准控制
        aim_grp = QGroupBox('🎯 瞄准控制')
        aim_lay = QVBoxLayout(aim_grp)
        aim_lay.setSpacing(6)
        aim_lay.setContentsMargins(10, 10, 10, 10)

        hint = QLabel('💡 Insert 隐藏/显示 · End 退出')
        hint.setStyleSheet('color: #f9e2af; font-size: 10px; font-weight: bold;')
        hint.setWordWrap(True)
        aim_lay.addWidget(hint)

        hk_lay = QHBoxLayout()
        hk_title = QLabel('🔑 热键：')
        hk_title.setStyleSheet("color: #cba6f7; font-weight: bold;")
        hk_lay.addWidget(hk_title)
        self.hotkey_combo = QComboBox()
        for name in AIM_HOTKEY_OPTIONS:
            self.hotkey_combo.addItem(name)
        self.hotkey_combo.setCurrentText(self.aim_hotkey_name)
        self.hotkey_combo.currentTextChanged.connect(self._on_hotkey_changed)
        hk_lay.addWidget(self.hotkey_combo, stretch=1)
        aim_lay.addLayout(hk_lay)

        # ===== 鼠标驱动选择（罗技 / 易键鼠）=====
        ms_lay = QHBoxLayout()
        ms_title = QLabel('🖱 鼠标驱动：')
        ms_title.setStyleSheet("color: #89b4fa; font-weight: bold;")
        ms_lay.addWidget(ms_title)
        self.mouse_combo = QComboBox()
        for label in MOUSE_DRIVER_OPTIONS.keys():
            self.mouse_combo.addItem(label)
        self.mouse_combo.setCurrentText(
            MOUSE_DRIVER_LABELS.get(self.mouse_driver_name, MOUSE_DRIVER_LABELS[DEFAULT_MOUSE_DRIVER])
        )
        self.mouse_combo.currentTextChanged.connect(self._on_mouse_driver_changed)
        self._mouse_combo_ready = True
        ms_lay.addWidget(self.mouse_combo, stretch=1)
        aim_lay.addLayout(ms_lay)

        self.mouse_indicator = QLabel(
            '驱动：' + MOUSE_DRIVER_LABELS.get(self.mouse_driver_name, MOUSE_DRIVER_LABELS[DEFAULT_MOUSE_DRIVER])
        )
        self.mouse_indicator.setAlignment(Qt.AlignCenter)
        self.mouse_indicator.setMinimumHeight(28)
        self.mouse_indicator.setStyleSheet(
            'font-weight: bold; color: #89b4fa; padding: 5px 8px;'
            'background: #1e1e2e; border: 1px solid #45475a;'
            'border-radius: 6px; font-size: 11px;'
        )
        aim_lay.addWidget(self.mouse_indicator)

        self.hotkey_indicator = QLabel(f'当前：{self.aim_hotkey_name}')
        self.hotkey_indicator.setAlignment(Qt.AlignCenter)
        self.hotkey_indicator.setMinimumHeight(34)
        self.hotkey_indicator.setStyleSheet(
            'font-weight: bold; color: #cba6f7; padding: 6px 8px;'
            'background: #1e1e2e; border: 1px solid #45475a; border-radius: 6px; font-size: 12px;'
        )
        aim_lay.addWidget(self.hotkey_indicator)

        off_lay = QHBoxLayout()
        self.offset_label = QLabel(f'偏移：{self.head_offset_pct:+d}%')
        self.offset_label.setMinimumWidth(80)
        self.offset_label.setStyleSheet("color: #fab387; font-weight: bold;")
        off_lay.addWidget(self.offset_label)
        self.offset_slider = QSlider(Qt.Horizontal)
        self.offset_slider.setRange(-100, 100)
        self.offset_slider.setValue(self.head_offset_pct)
        self.offset_slider.valueChanged.connect(self.update_offset)
        off_lay.addWidget(self.offset_slider)
        aim_lay.addLayout(off_lay)

        self.dir_label = QLabel('● CENTER')
        self.dir_label.setAlignment(Qt.AlignCenter)
        self.dir_label.setMinimumHeight(26)
        self.dir_label.setStyleSheet(
            'font-weight: bold; color: #a6e3a1; padding: 4px;'
            'background: #1e1e2e; border-radius: 4px;'
        )
        aim_lay.addWidget(self.dir_label)
        left_lay.addWidget(aim_grp)

        # 鼠标速度
        speed_grp = QGroupBox('🖱 鼠标速度')
        speed_lay = QVBoxLayout(speed_grp)
        speed_lay.setSpacing(6)
        speed_lay.setContentsMargins(10, 10, 10, 10)

        for attr, label_text, color, slider_attr, label_attr in [
            ('x_speed', 'X轴', '#89b4fa', 'x_speed_slider', 'x_speed_label'),
            ('y_speed', 'Y轴', '#89b4fa', 'y_speed_slider', 'y_speed_label'),
        ]:
            row = QHBoxLayout()
            lbl = QLabel(f'{label_text}: {getattr(self, attr):.1f}x')
            lbl.setMinimumWidth(72)
            lbl.setStyleSheet(f"color: {color}; font-weight: bold;")
            setattr(self, label_attr, lbl)
            row.addWidget(lbl)
            sl = QSlider(Qt.Horizontal)
            sl.setRange(1, 50)
            sl.setValue(int(getattr(self, attr) * 10))
            setattr(self, slider_attr, sl)
            row.addWidget(sl)
            speed_lay.addLayout(row)
        self.x_speed_slider.valueChanged.connect(self.update_x_speed)
        self.y_speed_slider.valueChanged.connect(self.update_y_speed)
        left_lay.addWidget(speed_grp)


                # ── 图像预处理控制组 ──
        prep_grp = QGroupBox('🖼 图像预处理')
        prep_lay = QVBoxLayout(prep_grp)
        prep_lay.setSpacing(6)
        prep_lay.setContentsMargins(10, 10, 10, 10)

        # 1. 饱和度滑块 (0.0x ~ 5.0x，步长 0.1)
        sat_row = QHBoxLayout()
        self.sat_label = QLabel(f'饱和度: {self.sat_scale:.1f}x')
        self.sat_label.setMinimumWidth(85)
        self.sat_label.setStyleSheet("color: #fab387; font-weight: bold;")
        sat_row.addWidget(self.sat_label)

        self.sat_slider = QSlider(Qt.Horizontal)
        self.sat_slider.setRange(0, 50)  # 映射为 0.0 ~ 5.0
        self.sat_slider.setValue(int(self.sat_scale * 10))
        self.sat_slider.valueChanged.connect(self.update_saturation)
        sat_row.addWidget(self.sat_slider)
        prep_lay.addLayout(sat_row)

        # 2. 对比度滑块 (0.0x ~ 3.0x，步长 0.1)
        cont_row = QHBoxLayout()
        self.cont_label = QLabel(f'对比度: {self.cont_scale:.1f}x')
        self.cont_label.setMinimumWidth(85)
        self.cont_label.setStyleSheet("color: #89b4fa; font-weight: bold;")
        cont_row.addWidget(self.cont_label)

        self.cont_slider = QSlider(Qt.Horizontal)
        self.cont_slider.setRange(0, 30)  # 映射为 0.0 ~ 3.0
        self.cont_slider.setValue(int(self.cont_scale * 10))
        self.cont_slider.valueChanged.connect(self.update_contrast)
        cont_row.addWidget(self.cont_slider)
        prep_lay.addLayout(cont_row)

        # 3. 亮度偏移滑块 (-100 ~ +100，步长 1)
        bright_row = QHBoxLayout()
        self.bright_label = QLabel(f'亮度: {int(self.bright_offset):+d}')
        self.bright_label.setMinimumWidth(85)
        self.bright_label.setStyleSheet("color: #a6e3a1; font-weight: bold;")
        bright_row.addWidget(self.bright_label)

        self.bright_slider = QSlider(Qt.Horizontal)
        self.bright_slider.setRange(-100, 100)
        self.bright_slider.setValue(int(self.bright_offset))
        self.bright_slider.valueChanged.connect(self.update_brightness)
        bright_row.addWidget(self.bright_slider)
        prep_lay.addLayout(bright_row)

        left_lay.addWidget(prep_grp)

        # 颜色选取
        color_grp = QGroupBox('🎨 颜色选取')
        color_lay = QVBoxLayout(color_grp)
        color_lay.setSpacing(6)
        color_lay.setContentsMargins(10, 10, 10, 10)

        self.color_btn = QPushButton('🎨  打开颜色选取器')
        self.color_btn.setMinimumHeight(32)
        self.color_btn.setStyleSheet(COLOR_BTN_STYLE)
        self.color_btn.clicked.connect(self.open_color_picker)
        color_lay.addWidget(self.color_btn)

        self.color_info_label = QLabel()
        self.color_info_label.setMinimumHeight(28)
        self.color_info_label.setAlignment(Qt.AlignCenter)
        color_lay.addWidget(self.color_info_label)
        self._refresh_color_label()
        left_lay.addWidget(color_grp)

        # 控制
        ctrl_grp = QGroupBox('⚙ 控制')
        ctrl_lay = QHBoxLayout(ctrl_grp)
        ctrl_lay.setSpacing(8)
        ctrl_lay.setContentsMargins(10, 10, 10, 10)

        self.start_btn = QPushButton('▶  开始')
        self.start_btn.setMinimumHeight(38)
        self.start_btn.setStyleSheet(START_BTN_STYLE)
        self.start_btn.clicked.connect(self.start_aim)
        ctrl_lay.addWidget(self.start_btn)

        self.stop_btn = QPushButton('■  停止')
        self.stop_btn.setMinimumHeight(38)
        self.stop_btn.setStyleSheet(STOP_BTN_STYLE)
        self.stop_btn.clicked.connect(self.stop_aim)
        self.stop_btn.setEnabled(False)
        ctrl_lay.addWidget(self.stop_btn)
        left_lay.addWidget(ctrl_grp)

        # 隐身状态（在控制下方）
        self.stealth_bar = QLabel("🛡️ 防检测启用 | 👁 窗口可见")
        self.stealth_bar.setAlignment(Qt.AlignCenter)
        self.stealth_bar.setMinimumHeight(30)
        self.stealth_bar.setStyleSheet(
            "color: #a6e3a1; font-size: 11px; font-weight: bold; padding: 4px 8px;"
            "background: #252537; border: 1px solid #45475a; border-radius: 6px;"
        )
        left_lay.addWidget(self.stealth_bar)

        # 快捷键提示
        help_label = QLabel(
            "⌨ Insert→隐藏/显示  End→退出  F4→关闭\n"
            "   PgUp/PgDn→偏移±1%  热键→按住识别"
        )
        help_label.setStyleSheet("color: #585b70; font-size: 9px; padding: 4px;")
        help_label.setWordWrap(True)
        help_label.setAlignment(Qt.AlignCenter)
        left_lay.addWidget(help_label)

        left_lay.addStretch()

        # ── 右列 ──
        right = QWidget()
        right_lay = QVBoxLayout(right)
        right_lay.setSpacing(6)
        right_lay.setContentsMargins(0, 0, 0, 0)

        cv_grp = QGroupBox('🎥 CV 实时监测')
        cv_main_lay = QVBoxLayout(cv_grp)
        cv_main_lay.setSpacing(6)
        cv_main_lay.setContentsMargins(10, 10, 10, 10)

        # 预览区 + 右侧 Y 轴滑块
        preview_area = QHBoxLayout()
        preview_area.setSpacing(4)

        self.cv_view = QLabel('⏳ 等待检测...')
        self.cv_view.setMinimumSize(300, 300)
        self.cv_view.setAlignment(Qt.AlignCenter)
        self.cv_view.setStyleSheet(
            'border: 2px solid #45475a; background: #11111b; color: #a6e3a1;'
            'border-radius: 8px; font-size: 13px; font-weight: bold;'
        )
        preview_area.addWidget(self.cv_view, stretch=1)

        # Y轴（高度）垂直滑块
        y_cap_box = QVBoxLayout()
        y_cap_box.setSpacing(2)
        y_title = QLabel("H")
        y_title.setAlignment(Qt.AlignCenter)
        y_title.setStyleSheet("color: #cba6f7; font-size: 10px; font-weight: 800;")
        y_cap_box.addWidget(y_title)

        self.h_slider = QSlider(Qt.Vertical)
        self.h_slider.setRange(50, 600)
        self.h_slider.setValue(self.win_size_h)
        self.h_slider.setInvertedAppearance(True)
        self.h_slider.setFixedWidth(24)
        self.h_slider.valueChanged.connect(self._on_h_changed)
        y_cap_box.addWidget(self.h_slider, stretch=1)

        self.h_val_label = QLabel(f"{self.win_size_h}")
        self.h_val_label.setAlignment(Qt.AlignCenter)
        self.h_val_label.setStyleSheet("color: #cba6f7; font-size: 10px; font-weight: bold;")
        y_cap_box.addWidget(self.h_val_label)

        preview_area.addLayout(y_cap_box)
        cv_main_lay.addLayout(preview_area, stretch=1)

        # 下方 X 轴（宽度）水平滑块
        x_cap_box = QHBoxLayout()
        x_cap_box.setSpacing(4)

        x_title = QLabel("W")
        x_title.setStyleSheet("color: #89b4fa; font-size: 10px; font-weight: 800;")
        x_cap_box.addWidget(x_title)

        self.w_slider = QSlider(Qt.Horizontal)
        self.w_slider.setRange(50, 600)
        self.w_slider.setValue(self.win_size_w)
        self.w_slider.setFixedHeight(24)
        self.w_slider.valueChanged.connect(self._on_w_changed)
        x_cap_box.addWidget(self.w_slider, stretch=1)

        self.w_val_label = QLabel(f"{self.win_size_w}")
        self.w_val_label.setStyleSheet("color: #89b4fa; font-size: 10px; font-weight: bold;")
        self.w_val_label.setMinimumWidth(32)
        self.w_val_label.setAlignment(Qt.AlignCenter)
        x_cap_box.addWidget(self.w_val_label)

        # 尺寸综合标签
        self.cap_size_label = QLabel(f'📐 {self.win_size_w} × {self.win_size_h}')
        self.cap_size_label.setStyleSheet(
            "color: #f9e2af; font-size: 11px; font-weight: bold;"
            "background: #252537; border: 1px solid #45475a;"
            "border-radius: 4px; padding: 2px 10px; margin-left: 6px;"
        )
        self.cap_size_label.setAlignment(Qt.AlignCenter)
        self.cap_size_label.setMinimumWidth(100)
        x_cap_box.addWidget(self.cap_size_label)

        cv_main_lay.addLayout(x_cap_box)

        # 悬浮窗按钮
        self.float_btn = QPushButton('🪟  悬浮窗')
        self.float_btn.setMinimumHeight(30)
        self.float_btn.setStyleSheet(FLOAT_BTN_STYLE)
        self.float_btn.clicked.connect(self.toggle_floating)
        cv_main_lay.addWidget(self.float_btn)

        right_lay.addWidget(cv_grp, stretch=1)

        # 左右组合
        content_lay.addWidget(left, stretch=0)

        divider = QFrame()
        divider.setFrameShape(QFrame.VLine)
        divider.setStyleSheet("background: #45475a;")
        divider.setFixedWidth(1)
        content_lay.addWidget(divider)

        content_lay.addWidget(right, stretch=1)
        root.addWidget(content, stretch=1)

        # 底部
        bottom = QHBoxLayout()
        bottom.setContentsMargins(8, 0, 2, 2)
        ver = QLabel("v1.0 | Color Vision Aim Assist | 🛡️ Protected")
        ver.setStyleSheet("color: #585b70; font-size: 10px;")
        bottom.addWidget(ver)
        bottom.addStretch()
        grip = QSizeGrip(self)
        grip.setFixedSize(14, 14)
        bottom.addWidget(grip, alignment=Qt.AlignBottom | Qt.AlignRight)
        root.addLayout(bottom)

        self.resize(1100, 750)

    # ---------- 截屏尺寸回调 ----------
    def _on_w_changed(self, v):
        self.win_size_w = v
        self.w_val_label.setText(f"{v}")
        self.cap_size_label.setText(f'📐 {self.win_size_w} × {self.win_size_h}')

    def _on_h_changed(self, v):
        self.win_size_h = v
        self.h_val_label.setText(f"{v}")
        self.cap_size_label.setText(f'📐 {self.win_size_w} × {self.win_size_h}')

    # ---------- 热键 ----------
    def _on_hotkey_changed(self, text):
        if text in AIM_HOTKEY_OPTIONS:
            self.aim_hotkey_name = text
            self.aim_hotkey_vk = AIM_HOTKEY_OPTIONS[text]
            self.hotkey_indicator.setText(f'当前：{text}')

    # ---------- 颜色 ----------
    def _refresh_color_label(self):
        c = self.target_color
        tc = "#11111b" if c.lightness() > 128 else "#cdd6f4"
        self.color_info_label.setText(f"{c.name().upper()}  |  容差：{self.color_tolerance}")
        self.color_info_label.setStyleSheet(
            f"background: {c.name()}; color: {tc}; padding: 4px;"
            "border: 1px solid #45475a; border-radius: 4px; font-weight: bold; font-size: 12px;"
        )

    def open_color_picker(self):
        dlg = ColorPickerDialog(self, self.target_color, self.color_tolerance)
        if dlg.exec() == QDialog.Accepted:
            self.target_color = dlg.current_color
            self.color_tolerance = dlg.tolerance
            self.ps_string = self._build_ps()
            self._refresh_color_label()

    # ---------- 滑块回调 ----------
    def update_offset(self, v):
        self.head_offset_pct = v
        self.aim_system.head_offset_pct = v
        self.offset_label.setText(f'偏移：{v:+d}%')
        if v > 0:
            self.dir_label.setText('⬆ UP')
            self.dir_label.setStyleSheet('font-weight:bold;color:#a6e3a1;padding:4px;background:#1e1e2e;border-radius:4px;')
        elif v < 0:
            self.dir_label.setText('⬇ DOWN')
            self.dir_label.setStyleSheet('font-weight:bold;color:#f38ba8;padding:4px;background:#1e1e2e;border-radius:4px;')
        else:
            self.dir_label.setText('● CENTER')
            self.dir_label.setStyleSheet('font-weight:bold;color:#f9e2af;padding:4px;background:#1e1e2e;border-radius:4px;')

    def update_x_speed(self, v):
        self.x_speed = max(0.1, min(5.0, v / 10.0))
        self.aim_system.set_x_speed(self.x_speed)
        self.x_speed_label.setText(f'X轴: {self.x_speed:.1f}x')

    def update_y_speed(self, v):
        self.y_speed = max(0.1, min(5.0, v / 10.0))
        self.aim_system.set_y_speed(self.y_speed)
        self.y_speed_label.setText(f'Y轴: {self.y_speed:.1f}x')

    # ---------- 图片预处理调整滑块 ----------
    def update_saturation(self, v):
        self.sat_scale = max(0.0, v / 10.0)
        self.sat_label.setText(f'饱和度: {self.sat_scale:.1f}x')

    def update_contrast(self, v):
        self.cont_scale = max(0.0, v / 10.0)
        self.cont_label.setText(f'对比度: {self.cont_scale:.1f}x')

    def update_brightness(self, v):
        self.bright_offset = float(v)
        self.bright_label.setText(f'亮度: {int(self.bright_offset):+d}')

    # ---------- 开始/停止 ----------
    def start_aim(self):
        self.aim_running = True
        self.aim_system.reset_filter()
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)

    def stop_aim(self):
        self.aim_running = False
        self.recognition_enabled = False
        self.aim_system.reset_filter()
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        if self.floating.isVisible():
            self.floating.set_status_text('已停止')

    def toggle_floating(self):
        if self.floating.isVisible():
            self.floating.hide()
        else:
            self.floating.show()
            self.floating.raise_()
            self.floating.apply_capture_protection()

    # ---------- 检测线程 ----------
    def detect_thread_func(self):
        err_count = 0
        frame_count = 0

        while not self.stop_event.is_set():
            if not self.aim_running:
                time.sleep(0.01)
                continue
            if self.cv_detector is None:
                time.sleep(0.05)
                continue

            try:
                cw, ch = self.win_size_w, self.win_size_h
                cx = self.screen_w // 2 - cw // 2
                cy = self.screen_h // 2 - ch // 2
                frame = capture_specify_area(cx, cy, cx + cw, cy + ch)

                if frame is None or frame.shape[0] != ch or frame.shape[1] != cw:
                    time.sleep(0.008)
                    continue

                frame = self.preprocess_frame(frame)
                draw = frame.copy()

                if self.recognition_enabled:
                    self.cv_detector.img = frame
                    top_loc, bottom_loc = None, None
                    try:
                        self.cv_detector.RGB颜色选取(ps=self.ps_string)
                        top_loc, bottom_loc = self.cv_detector.寻找二值图白色区域_加合并(
                            min_area=0, h=ch, w=cw, merge_threshold=35
                        )
                    except Exception:
                        pass

                    if top_loc is not None and bottom_loc is not None:
                        result = self.aim_system.calculate_head_position(top_loc, bottom_loc)
                        if result is not None:
                            aim_x, aim_y, _ = result
                            mx, my = self.aim_system.calculate_move(aim_x, aim_y, cw, ch)
                            if mx != 0 or my != 0:
                                self.smooth_mouse and self.smooth_mouse.smooth_move(mx, my)
                            tx, ty = int(top_loc[0]), int(top_loc[1])
                            bx, by = int(bottom_loc[0]), int(bottom_loc[1])
                            cv2.rectangle(draw, (tx, ty), (bx, by), (0, 0, 255), 2)
                            cv2.circle(draw, ((tx + bx) // 2, (ty + by) // 2), 2, (255, 0, 0), -1)
                            cv2.circle(draw, (int(aim_x), int(aim_y)), 3, (0, 255, 0), -1)

                self.fps_counter.tick()
                fps = self.fps_counter.get_fps()

                cv2.drawMarker(draw, (cw // 2, ch // 2), (255, 0, 0), cv2.MARKER_CROSS, 15, 1)
                st = "RUN" if self.recognition_enabled else "IDLE"
                cv2.putText(draw, f"{st} FPS:{fps:.0f} OFF:{self.head_offset_pct:+d}%",
                            (5, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 255), 1)
                cv2.putText(draw, f"X:{self.x_speed:.1f} Y:{self.y_speed:.1f} {cw}x{ch}",
                            (5, ch - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 255), 1)

                self._emit_frame(draw)

                frame_count += 1
                if frame_count % 8 == 0:
                    self.fps_updated.emit(fps)

                err_count = 0
                time.sleep(0.008)

            except Exception as e:
                err_count += 1
                if err_count <= 3:
                    print(f'检测错误：{e}')
                if err_count > 50:
                    break
                time.sleep(0.1)

    def _emit_frame(self, bgr):
        try:
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb.shape
            img = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888).copy()
            self.frame_ready.emit(img)
        except Exception:
            pass

    # ---------- 信号槽 ----------
    def _on_frame_ready(self, img):
        pix = QPixmap.fromImage(img).scaled(
            self.cv_view.width(), self.cv_view.height(),
            Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self.cv_view.setPixmap(pix)

    def _on_floating_frame(self, img):
        if hasattr(self, 'floating') and self.floating.isVisible():
            self.floating.set_image(img)

    def _on_status_text(self, text):
        # 状态现在更新到标题栏
        color = "#a6e3a1" if "开启" in text or "识别" in text else "#f9e2af" if "等待" in text else "#f38ba8"
        self.title_bar.update_status(text, color)

    def _on_fps(self, fps):
        self.title_bar.update_fps(fps)

    # ---------- 主线程定时器 ----------
    def on_tick(self):
        if self.aim_running:
            key_down = bool(ctypes.windll.user32.GetAsyncKeyState(self.aim_hotkey_vk) & 0x8000)
        else:
            key_down = False
        self.recognition_enabled = key_down

        short = self._hotkey_short()
        if self.aim_running:
            if self.recognition_enabled:
                self.status_changed.emit(f'🟢 开启 | 🎯 识别中 [{short}]')
            else:
                self.status_changed.emit(f'🟢 开启 | ⏸ 等待{short}')
        else:
            self.status_changed.emit(f'🔴 已停止')

        # 更新隐身状态
        if hasattr(self, 'stealth_bar'):
            if self._window_visible:
                self.stealth_bar.setText("🛡️ 防检测启用 | 👁 窗口可见")
                self.stealth_bar.setStyleSheet(
                    "color: #a6e3a1; font-size: 11px; font-weight: bold; padding: 4px 8px;"
                    "background: #252537; border: 1px solid #45475a; border-radius: 6px;"
                )
            else:
                self.stealth_bar.setText("🛡️ 防检测启用 | 🔒 窗口隐藏")
                self.stealth_bar.setStyleSheet(
                    "color: #f38ba8; font-size: 11px; font-weight: bold; padding: 4px 8px;"
                    "background: #252537; border: 1px solid #45475a; border-radius: 6px;"
                )

    # ---------- 窗口缩放 ----------
    def _get_resize_dir(self, pos):
        m = self.RESIZE_MARGIN
        r = self.rect()
        x, y, w, h = pos.x(), pos.y(), r.width(), r.height()
        l = x < m
        ri = x > w - m
        t = y < m
        b = y > h - m
        if t and l: return Qt.TopLeftCorner
        if t and ri: return Qt.TopRightCorner
        if b and l: return Qt.BottomLeftCorner
        if b and ri: return Qt.BottomRightCorner
        if l: return Qt.LeftEdge
        if ri: return Qt.RightEdge
        if t: return Qt.TopEdge
        if b: return Qt.BottomEdge
        return None

    def _resize_cursor(self, d):
        c = {
            Qt.LeftEdge: Qt.SizeHorCursor, Qt.RightEdge: Qt.SizeHorCursor,
            Qt.TopEdge: Qt.SizeVerCursor, Qt.BottomEdge: Qt.SizeVerCursor,
            Qt.TopLeftCorner: Qt.SizeFDiagCursor, Qt.BottomRightCorner: Qt.SizeFDiagCursor,
            Qt.TopRightCorner: Qt.SizeBDiagCursor, Qt.BottomLeftCorner: Qt.SizeBDiagCursor,
        }
        self.setCursor(c.get(d, Qt.ArrowCursor)) if d else self.unsetCursor()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and not self.isMaximized():
            d = self._get_resize_dir(e.pos())
            if d is not None:
                self._resize_dir = d
                self._resize_start_pos = e.globalPosition().toPoint()
                self._resize_start_geo = self.geometry()
                return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._resize_dir and (e.buttons() & Qt.LeftButton):
            delta = e.globalPosition().toPoint() - self._resize_start_pos
            g = self._resize_start_geo
            mw, mh = self.minimumWidth(), self.minimumHeight()
            ng = type(g)(g)
            d = self._resize_dir
            if d in (Qt.RightEdge, Qt.TopRightCorner, Qt.BottomRightCorner):
                ng.setRight(max(g.left() + mw, g.right() + delta.x()))
            if d in (Qt.LeftEdge, Qt.TopLeftCorner, Qt.BottomLeftCorner):
                ng.setLeft(min(g.right() - mw, g.left() + delta.x()))
            if d in (Qt.BottomEdge, Qt.BottomLeftCorner, Qt.BottomRightCorner):
                ng.setBottom(max(g.top() + mh, g.bottom() + delta.y()))
            if d in (Qt.TopEdge, Qt.TopLeftCorner, Qt.TopRightCorner):
                ng.setTop(min(g.bottom() - mh, g.top() + delta.y()))
            self.setGeometry(ng)
            return
        if not self.isMaximized():
            self._resize_cursor(self._get_resize_dir(e.pos()))
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._resize_dir = None
        self.unsetCursor()
        super().mouseReleaseEvent(e)

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key_F4:
            self.close()
        elif k == Qt.Key_PageUp:
            self.offset_slider.setValue(min(100, self.head_offset_pct + 1))
        elif k == Qt.Key_PageDown:
            self.offset_slider.setValue(max(-100, self.head_offset_pct - 1))
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        self._cleanup_and_exit()
        super().closeEvent(e)


if __name__ == '__main__':
    AntiDetection.randomize_process_name()
    AntiDetection.clear_console_title()

    app = QApplication(sys.argv)
    app.setStyleSheet(GLOBAL_QSS)

    window = AimAssistMainWindow()

    tick_timer = QTimer()
    tick_timer.timeout.connect(window.on_tick)
    tick_timer.start(5)

    window.show()
    sys.exit(app.exec())