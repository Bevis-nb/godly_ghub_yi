from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QLabel, QPushButton, QSlider, QLineEdit, QMessageBox, QFrame, QSizePolicy,
    QGraphicsDropShadowEffect, QScrollArea, QComboBox, QCheckBox, QFileDialog
)
from PySide6.QtCore import Qt, Signal, QTimer, QPoint, QRect, QSize, QEvent
from PySide6.QtGui import (
    QPixmap, QImage, QMouseEvent, QWheelEvent, QColor,
    QPainter, QFont, QCursor
)

import sys
import os
import ast
import numpy as np
import cv2
import math
import time
import ctypes
import ctypes.wintypes
import threading
import random
import string

from driver.English_typemod import KMLJ
from driver.mouse_backend import (
    MOUSE_DRIVER_OPTIONS, MOUSE_DRIVER_LABELS, DEFAULT_MOUSE_DRIVER,
    create_mouse_driver, load_mouse_driver_setting, save_mouse_driver_setting,
)
from driver.dx_cv import capture_specify_area

try:
    import onnxruntime as ort
except ImportError:
    ort = None


# ===================== 防检测模块 =====================
class AntiDetection:
    """反检测工具类：隐藏窗口、伪装进程、保护线程"""

    WDA_EXCLUDEFROMCAPTURE = 0x00000011
    WDA_NONE = 0x00000000
    GWL_EXSTYLE = -20
    WS_EX_TOOLWINDOW = 0x00000080
    WS_EX_APPWINDOW = 0x00040000
    PROCESS_ALL_ACCESS = 0x001F0FFF
    ThreadHideFromDebugger = 0x11

    def __init__(self):
        self.user32 = ctypes.windll.user32
        self.kernel32 = ctypes.windll.kernel32
        self.ntdll = ctypes.windll.ntdll
        self._fake_title = self._generate_fake_title()
        self._original_title = None
        self._hwnd = None

    @staticmethod
    def _generate_fake_title():
        fake_names = [
            "Windows Update Assistant",
            "Microsoft Text Input Application",
            "Windows Security Health Service",
            "Runtime Broker",
            "Desktop Window Manager",
            "System Settings",
            "Windows Shell Experience Host",
            "Microsoft Windows Search Protocol Host",
            "Background Task Host",
            "Application Frame Host",
        ]
        return random.choice(fake_names)

    def setup_window_protection(self, hwnd):
        """设置窗口保护：仅反截屏（启动时不隐藏任务栏图标）"""
        self._hwnd = hwnd
        if hwnd is None or hwnd == 0:
            return
        # 1. 反截屏
        try:
            result = self.user32.SetWindowDisplayAffinity(hwnd, self.WDA_EXCLUDEFROMCAPTURE)
            if result:
                print("[AntiDetect] ✓ 窗口已从屏幕捕获中排除")
            else:
                print("[AntiDetect] ✗ SetWindowDisplayAffinity 失败")
        except Exception as e:
            print(f"[AntiDetect] SetWindowDisplayAffinity 异常: {e}")
        # 注意：不再在此处隐藏任务栏图标，由 Insert 键控制

    def hide_taskbar_icon(self, hwnd):
        """隐藏任务栏图标（Insert 隐藏窗口时调用）"""
        if hwnd is None or hwnd == 0:
            return
        try:
            ex_style = self.user32.GetWindowLongW(hwnd, self.GWL_EXSTYLE)
            ex_style |= self.WS_EX_TOOLWINDOW
            ex_style &= ~self.WS_EX_APPWINDOW
            self.user32.SetWindowLongW(hwnd, self.GWL_EXSTYLE, ex_style)
            # 强制刷新窗口样式使任务栏立即更新
            SWP_FRAMECHANGED = 0x0020
            SWP_NOMOVE = 0x0002
            SWP_NOSIZE = 0x0001
            SWP_NOZORDER = 0x0004
            SWP_NOACTIVATE = 0x0010
            self.user32.SetWindowPos(
                hwnd, None, 0, 0, 0, 0,
                SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE
            )
            print("[Stealth] ✓ 任务栏图标已隐藏")
        except Exception as e:
            print(f"[Stealth] 隐藏任务栏图标异常: {e}")

    def show_taskbar_icon(self, hwnd):
        """恢复任务栏图标（Insert 恢复窗口时调用）"""
        if hwnd is None or hwnd == 0:
            return
        try:
            ex_style = self.user32.GetWindowLongW(hwnd, self.GWL_EXSTYLE)
            ex_style &= ~self.WS_EX_TOOLWINDOW
            ex_style |= self.WS_EX_APPWINDOW
            self.user32.SetWindowLongW(hwnd, self.GWL_EXSTYLE, ex_style)
            SWP_FRAMECHANGED = 0x0020
            SWP_NOMOVE = 0x0002
            SWP_NOSIZE = 0x0001
            SWP_NOZORDER = 0x0004
            SWP_NOACTIVATE = 0x0010
            self.user32.SetWindowPos(
                hwnd, None, 0, 0, 0, 0,
                SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE
            )
            print("[Stealth] ✓ 任务栏图标已恢复")
        except Exception as e:
            print(f"[Stealth] 恢复任务栏图标异常: {e}")

    def set_fake_window_title(self, hwnd):
        if hwnd is None or hwnd == 0:
            return
        try:
            self.user32.SetWindowTextW(hwnd, self._fake_title)
            print(f"[AntiDetect] ✓ 窗口标题已伪装为: {self._fake_title}")
        except Exception as e:
            print(f"[AntiDetect] 窗口标题伪装异常: {e}")

    def hide_thread_from_debugger(self):
        try:
            handle = self.kernel32.GetCurrentThread()
            status = self.ntdll.NtSetInformationThread(
                handle, self.ThreadHideFromDebugger, None, 0
            )
            if status == 0:
                print(f"[AntiDetect] ✓ 线程 {threading.current_thread().name} 已隐藏")
            else:
                print(f"[AntiDetect] NtSetInformationThread 返回: 0x{status:08X}")
        except Exception as e:
            print(f"[AntiDetect] 隐藏线程异常: {e}")

    def hide_all_threads(self):
        for t in threading.enumerate():
            try:
                if hasattr(t, 'native_id') and t.native_id:
                    THREAD_SET_INFORMATION = 0x0020
                    handle = self.kernel32.OpenThread(
                        THREAD_SET_INFORMATION, False, t.native_id
                    )
                    if handle:
                        self.ntdll.NtSetInformationThread(
                            handle, self.ThreadHideFromDebugger, None, 0
                        )
                        self.kernel32.CloseHandle(handle)
            except Exception:
                pass
        print("[AntiDetect] ✓ 已尝试隐藏所有线程")

    def remove_window_protection(self, hwnd):
        if hwnd is None or hwnd == 0:
            return
        try:
            self.user32.SetWindowDisplayAffinity(hwnd, self.WDA_NONE)
        except Exception:
            pass

    @staticmethod
    def randomize_process_name():
        fake_names = [
            "svchost.exe", "conhost.exe", "dllhost.exe",
            "sihost.exe", "taskhostw.exe", "ctfmon.exe",
        ]
        try:
            sys.argv[0] = random.choice(fake_names)
            print(f"[AntiDetect] ✓ argv[0] 已伪装为: {sys.argv[0]}")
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
    VK_INSERT = 0x2D
    VK_END = 0x23

    def __init__(self):
        self.callbacks = {}
        self._hook = None
        self._thread = None
        self._stop = threading.Event()
        self.user32 = ctypes.windll.user32

        self.user32.CallNextHookEx.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_uint, ctypes.c_void_p,
        ]
        self.user32.CallNextHookEx.restype = ctypes.c_long

        self.user32.SetWindowsHookExW.argtypes = [
            ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint,
        ]
        self.user32.SetWindowsHookExW.restype = ctypes.c_void_p

        self.user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
        self.user32.UnhookWindowsHookEx.restype = ctypes.c_bool

        self.HOOKPROC = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_int, ctypes.c_uint, ctypes.c_void_p,
        )
        self._hook_proc = self.HOOKPROC(self._low_level_handler)

    def register(self, vk_code, callback):
        self.callbacks[vk_code] = callback

    def _low_level_handler(self, nCode, wParam, lParam):
        if nCode >= 0 and wParam in (self.WM_KEYDOWN, self.WM_SYSKEYDOWN):
            try:
                vk_code = ctypes.cast(lParam, ctypes.POINTER(ctypes.c_ulong)).contents.value
                if vk_code in self.callbacks:
                    self.callbacks[vk_code]()
            except Exception as e:
                print(f"[Hotkey] 回调异常: {e}")
        return self.user32.CallNextHookEx(self._hook, nCode, wParam, lParam)

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True, name="HotkeyListener")
        self._thread.start()

    def _run(self):
        self._hook = self.user32.SetWindowsHookExW(
            self.WH_KEYBOARD_LL, self._hook_proc, None, 0
        )
        if not self._hook:
            print("[Hotkey] ✗ 安装键盘钩子失败")
            return
        print("[Hotkey] ✓ 全局键盘钩子已安装")
        msg = ctypes.wintypes.MSG()
        while not self._stop.is_set():
            result = self.user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1)
            if result:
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
                print("[Hotkey] ✓ 键盘钩子已卸载")
            except Exception:
                pass


# ===================== 热键映射表 =====================
AIM_HOTKEY_OPTIONS = {
    "鼠标右键":          0x02,
    "鼠标左键":          0x01,
    "鼠标侧键1 (后退)":  0x05,
    "鼠标侧键2 (前进)":  0x06,
}

_HOTKEY_SHORT = {
    "鼠标右键":          "右键",
    "鼠标左键":          "左键",
    "鼠标侧键1 (后退)":  "侧键1",
    "鼠标侧键2 (前进)":  "侧键2",
}


# ===================== 全局样式表 =====================
GLOBAL_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0B0E17;
    color: #E0E6F0;
    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
    font-size: 13px;
}
QGroupBox {
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #141829, stop:1 #101322);
    border: 1px solid #1E2744;
    border-radius: 12px;
    margin-top: 14px;
    padding: 18px 10px 10px 10px;
    font-weight: 700;
    font-size: 13px;
    color: #7EB8FF;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 16px; top: 2px;
    padding: 0 8px;
    background-color: #0B0E17;
    border-radius: 4px;
    color: #5EEAD4;
    letter-spacing: 1px;
}
QLabel {
    color: #C0C8DC;
    background: transparent;
}
QPushButton {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #1A3A5C, stop:1 #0F2440);
    color: #7DD3FC;
    border: 1px solid #2563EB44;
    border-radius: 8px;
    padding: 8px 22px;
    font-weight: 700;
    font-size: 13px;
    letter-spacing: 1px;
}
QPushButton:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #1E4D7B, stop:1 #163A60);
    border: 1px solid #38BDF8;
    color: #BAE6FD;
}
QPushButton:pressed {
    background-color: #0C1E36;
    border: 1px solid #0EA5E9;
}
QPushButton:disabled {
    background-color: #111827;
    color: #374151;
    border: 1px solid #1F2937;
}
QPushButton#startBtn {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #065F46, stop:1 #064E3B);
    color: #6EE7B7;
    border: 1px solid #10B98144;
}
QPushButton#startBtn:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #047857, stop:1 #065F46);
    border: 1px solid #34D399;
    color: #A7F3D0;
}
QPushButton#stopBtn {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #7F1D1D, stop:1 #6B1A1A);
    color: #FCA5A5;
    border: 1px solid #EF444444;
}
QPushButton#stopBtn:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #991B1B, stop:1 #7F1D1D);
    border: 1px solid #F87171;
    color: #FECACA;
}
QPushButton#winBtn {
    background: transparent;
    border: none;
    border-radius: 0px;
    padding: 0px;
    font-size: 16px;
    font-weight: 400;
    color: #64748B;
    min-width: 46px;
    min-height: 36px;
    max-width: 46px;
    max-height: 36px;
    letter-spacing: 0px;
}
QPushButton#winBtn:hover {
    background-color: #1E293B;
    color: #E2E8F0;
    border: none;
}
QPushButton#closeBtn {
    background: transparent;
    border: none;
    border-radius: 0px;
    padding: 0px;
    font-size: 16px;
    font-weight: 400;
    color: #64748B;
    min-width: 46px;
    min-height: 36px;
    max-width: 46px;
    max-height: 36px;
    letter-spacing: 0px;
}
QPushButton#closeBtn:hover {
    background-color: #DC2626;
    color: #FFFFFF;
    border: none;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #1E293B;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    width: 18px; height: 18px; margin: -7px 0;
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5,
        fx:0.4, fy:0.4, stop:0 #7DD3FC, stop:1 #2563EB);
    border: 2px solid #0B0E17;
    border-radius: 9px;
}
QSlider::handle:horizontal:hover {
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5,
        fx:0.4, fy:0.4, stop:0 #BAE6FD, stop:1 #3B82F6);
}
QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #0EA5E9, stop:1 #6366F1);
    border-radius: 3px;
}
QLineEdit {
    background-color: #111827;
    color: #E0E6F0;
    border: 1px solid #1E2744;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
    selection-background-color: #2563EB;
}
QLineEdit:focus {
    border: 1px solid #3B82F6;
    background-color: #0F172A;
}
QComboBox {
    background-color: #111827;
    color: #E0E6F0;
    border: 1px solid #1E2744;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
    min-height: 28px;
}
QComboBox:hover {
    border: 1px solid #3B82F6;
    background-color: #0F172A;
}
QComboBox:focus {
    border: 1px solid #38BDF8;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 30px;
    border-left: 1px solid #1E2744;
    border-top-right-radius: 8px;
    border-bottom-right-radius: 8px;
    background: #1A1F35;
}
QComboBox::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #7DD3FC;
    margin-right: 6px;
}
QComboBox QAbstractItemView {
    background-color: #111827;
    color: #E0E6F0;
    border: 1px solid #1E2744;
    border-radius: 6px;
    selection-background-color: #2563EB;
    selection-color: #FFFFFF;
    padding: 4px;
    outline: none;
}
QComboBox QAbstractItemView::item {
    padding: 7px 12px;
    border-radius: 4px;
    min-height: 26px;
}
QComboBox QAbstractItemView::item:hover {
    background-color: #1E293B;
}
QComboBox QAbstractItemView::item:selected {
    background-color: #2563EB;
    color: #FFFFFF;
}
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical {
    background: #0B0E17; width: 8px; border-radius: 4px;
}
QScrollBar::handle:vertical {
    background: #1E2744; border-radius: 4px; min-height: 30px;
}
QScrollBar::handle:vertical:hover { background: #2563EB; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QMessageBox { background-color: #111827; }
QMessageBox QLabel { color: #E0E6F0; }
"""


# ===================== 辅助函数 =====================
def bbox_iou(boxA, boxB):
    xA = max(boxA[0], boxB[0])
    yA = max(boxA[1], boxB[1])
    xB = min(boxA[2], boxB[2])
    yB = min(boxA[3], boxB[3])
    interArea = max(0, xB - xA + 1) * max(0, yB - yA + 1)
    boxAArea = (boxA[2] - boxA[0] + 1) * (boxA[3] - boxA[1] + 1)
    boxBArea = (boxB[2] - boxB[0] + 1) * (boxB[3] - boxB[1] + 1)
    iou = interArea / float(boxAArea + boxBArea - interArea)
    return iou


# ===================== 自定义组件 =====================
class GlowLabel(QLabel):
    def __init__(self, text="", color="#5EEAD4", parent=None):
        super().__init__(text, parent)
        self._color = color
        self.setStyleSheet(f"color: {color}; font-weight: 700; background: transparent;")
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(12)
        shadow.setColor(QColor(color))
        shadow.setOffset(0, 0)
        self.setGraphicsEffect(shadow)


class StatusDot(QFrame):
    def __init__(self, color="#22C55E", parent=None):
        super().__init__(parent)
        self.setFixedSize(10, 10)
        self._color = color
        self._update_style()

    def set_color(self, color):
        self._color = color
        self._update_style()

    def _update_style(self):
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {self._color};
                border-radius: 5px;
                border: none;
            }}
        """)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(8)
        shadow.setColor(QColor(self._color))
        shadow.setOffset(0, 0)
        self.setGraphicsEffect(shadow)


# ===================== 自定义标题栏 =====================
class CustomTitleBar(QFrame):
    def __init__(self, parent_window):
        super().__init__(parent_window)
        self._window = parent_window
        self._drag_pos = None
        self._is_dragging = False
        self.setFixedHeight(42)
        self.setStyleSheet("""
            QFrame#titleBar {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0F172A, stop:0.5 #1E1B4B, stop:1 #0F172A);
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
                border-bottom-left-radius: 0px;
                border-bottom-right-radius: 0px;
                border: 1px solid #1E2744;
                border-bottom: none;
            }
        """)
        self.setObjectName("titleBar")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 4, 0)
        layout.setSpacing(0)

        icon_label = QLabel("⚡")
        icon_label.setStyleSheet("font-size: 18px; background: transparent; padding-right: 6px;")
        layout.addWidget(icon_label)

        title = QLabel("AIM ASSIST")
        title.setStyleSheet("""
            font-size: 14px; font-weight: 900; color: #E0E7FF;
            letter-spacing: 3px; background: transparent;
        """)
        layout.addWidget(title)

        sub = QLabel("  ONNX 目标锁定")
        sub.setStyleSheet("color: #6366F1; font-size: 10px; background: transparent;")
        layout.addWidget(sub)

        layout.addStretch()

        self.stealth_label = QLabel("🛡️")
        self.stealth_label.setStyleSheet("font-size: 12px; background: transparent; margin-right: 4px;")
        self.stealth_label.setToolTip("防检测已启用")
        layout.addWidget(self.stealth_label)
        layout.addSpacing(6)

        lbl_main = QLabel("主")
        lbl_main.setStyleSheet("color: #64748B; font-size: 10px; background: transparent; margin-right: 3px;")
        layout.addWidget(lbl_main)
        self.dot_main = StatusDot("#EF4444")
        layout.addWidget(self.dot_main)
        layout.addSpacing(10)
        lbl_rec = QLabel("识别")
        lbl_rec.setStyleSheet("color: #64748B; font-size: 10px; background: transparent; margin-right: 3px;")
        layout.addWidget(lbl_rec)
        self.dot_rec = StatusDot("#EF4444")
        layout.addWidget(self.dot_rec)
        layout.addSpacing(16)

        self.btn_min = QPushButton("─")
        self.btn_min.setObjectName("winBtn")
        self.btn_min.setToolTip("最小化")
        self.btn_min.clicked.connect(self._on_minimize)
        layout.addWidget(self.btn_min)

        self.btn_max = QPushButton("□")
        self.btn_max.setObjectName("winBtn")
        self.btn_max.setToolTip("最大化")
        self.btn_max.clicked.connect(self._on_maximize)
        layout.addWidget(self.btn_max)

        self.btn_close = QPushButton("✕")
        self.btn_close.setObjectName("closeBtn")
        self.btn_close.setToolTip("关闭")
        self.btn_close.clicked.connect(self._on_close)
        layout.addWidget(self.btn_close)

    def _on_minimize(self):
        self._window.showMinimized()

    def _on_maximize(self):
        if self._window.isMaximized():
            self._window.showNormal()
            self.btn_max.setText("□")
            self.btn_max.setToolTip("最大化")
        else:
            self._window.showMaximized()
            self.btn_max.setText("❐")
            self.btn_max.setToolTip("还原")

    def _on_close(self):
        self._window.close()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self._window.frameGeometry().topLeft()
            self._is_dragging = True
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._is_dragging and event.buttons() & Qt.LeftButton and self._drag_pos is not None:
            if self._window.isMaximized():
                self._window.showNormal()
                self.btn_max.setText("□")
                self.btn_max.setToolTip("最大化")
                geo = self._window.geometry()
                self._drag_pos = QPoint(geo.width() // 2, 20)
            self._window.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._is_dragging = False
        self._drag_pos = None

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._on_maximize()


# ===================== 可缩放无边框主窗口 =====================
class FramelessMainWindow(QMainWindow):
    EDGE_MARGIN = 6

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowMinMaxButtonsHint)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self._resize_edge = None
        self._resize_start_pos = None
        self._resize_start_geo = None
        self.setMouseTracking(True)
        if self.centralWidget():
            self.centralWidget().setMouseTracking(True)

    def _get_edge(self, pos):
        rect = self.rect()
        m = self.EDGE_MARGIN
        x, y = pos.x(), pos.y()
        w, h = rect.width(), rect.height()
        edge = None
        if x <= m and y <= m:       edge = "tl"
        elif x >= w - m and y <= m: edge = "tr"
        elif x <= m and y >= h - m: edge = "bl"
        elif x >= w - m and y >= h - m: edge = "br"
        elif x <= m:   edge = "l"
        elif x >= w - m: edge = "r"
        elif y <= m:   edge = "t"
        elif y >= h - m: edge = "b"
        return edge

    def _edge_cursor(self, edge):
        cursors = {
            "l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor,
            "t": Qt.SizeVerCursor, "b": Qt.SizeVerCursor,
            "tl": Qt.SizeFDiagCursor, "br": Qt.SizeFDiagCursor,
            "tr": Qt.SizeBDiagCursor, "bl": Qt.SizeBDiagCursor,
        }
        return cursors.get(edge, Qt.ArrowCursor)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton and not self.isMaximized():
            edge = self._get_edge(event.position().toPoint())
            if edge:
                self._resize_edge = edge
                self._resize_start_pos = event.globalPosition().toPoint()
                self._resize_start_geo = self.geometry()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._resize_edge and event.buttons() & Qt.LeftButton:
            delta = event.globalPosition().toPoint() - self._resize_start_pos
            geo = QRect(self._resize_start_geo)
            min_w, min_h = self.minimumWidth(), self.minimumHeight()
            if "r" in self._resize_edge:
                geo.setRight(geo.right() + delta.x())
            if "b" in self._resize_edge:
                geo.setBottom(geo.bottom() + delta.y())
            if "l" in self._resize_edge:
                new_left = geo.left() + delta.x()
                if geo.right() - new_left >= min_w:
                    geo.setLeft(new_left)
            if "t" in self._resize_edge:
                new_top = geo.top() + delta.y()
                if geo.bottom() - new_top >= min_h:
                    geo.setTop(new_top)
            if geo.width() >= min_w and geo.height() >= min_h:
                self.setGeometry(geo)
            event.accept()
            return
        if not self.isMaximized():
            edge = self._get_edge(event.position().toPoint())
            if edge:
                self.setCursor(self._edge_cursor(edge))
            else:
                self.unsetCursor()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._resize_edge = None
        self._resize_start_pos = None
        self._resize_start_geo = None
        self.unsetCursor()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QColor("#0B0E17"))
        painter.setPen(QColor("#1E2744"))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 12, 12)
        super().paintEvent(event)


# ===================== YOLO ONNX 检测器 =====================
class ONNXDetector:
    def __init__(self, model_path, class_names=None, conf_thres=0.35, nms_thres=0.45):
        if ort is None:
            raise RuntimeError("未安装 onnxruntime，请先 pip install onnxruntime")
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"模型文件不存在: {model_path}")
        self.model_path = model_path
        self.conf_thres = conf_thres
        self.nms_thres = nms_thres
        self.session = ort.InferenceSession(model_path, providers=['CPUExecutionProvider'])
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name
        in_shape = self.session.get_inputs()[0].shape
        h, w = None, None
        if len(in_shape) == 4:
            h, w = in_shape[2], in_shape[3]
        if not isinstance(h, int) or not isinstance(w, int):
            h, w = 640, 640
            print(f"[WARN] 模型输入为动态尺寸 {in_shape}，回退到 {w}x{h}")
        self.input_h, self.input_w = h, w
        print(f"模型输入尺寸: {self.input_w}x{self.input_h}")
        self.class_names = list(class_names) if class_names else []
        if not self.class_names:
            try:
                meta = self.session.get_modelmeta()
                cmap = meta.custom_metadata_map or {}
                if 'names' in cmap:
                    nd = ast.literal_eval(cmap['names'])
                    if isinstance(nd, dict):
                        max_id = max(nd.keys()) if nd else -1
                        self.class_names = [str(nd.get(i, f"cls{i}")) for i in range(max_id + 1)]
                    elif isinstance(nd, (list, tuple)):
                        self.class_names = [str(x) for x in nd]
            except Exception as e:
                print(f"[WARN] 读取 metadata names 失败: {e}")
        if not self.class_names:
            out_shape = self.session.get_outputs()[0].shape
            feat_dim = None
            for d in out_shape[1:]:
                if isinstance(d, int):
                    feat_dim = d if feat_dim is None else min(feat_dim, d)
            if feat_dim is not None:
                nc = max(0, feat_dim - 4)
                self.class_names = [f"cls{i}" for i in range(nc)]
                print(f"[INFO] 从输出推断类别数: {nc}")
        print(f"类别: {self.class_names}")
        self.has_objectness = False
        out_shape = self.session.get_outputs()[0].shape
        feat_dim = None
        for d in out_shape[1:]:
            if isinstance(d, int):
                feat_dim = d if feat_dim is None else min(feat_dim, d)
        if feat_dim is not None and self.class_names:
            nc = len(self.class_names)
            if feat_dim == 5 + nc:
                self.has_objectness = True
                print("[INFO] 检测到 YOLOv5 风格输出 (5+nc)")
            else:
                print("[INFO] 按 YOLOv8/v11 风格输出 (4+nc) 解析")

    def preprocess(self, image):
        h, w = image.shape[:2]
        img_resized = cv2.resize(image, (self.input_w, self.input_h))
        img_rgb = cv2.cvtColor(img_resized, cv2.COLOR_BGR2RGB)
        blob = img_rgb.astype(np.float32) / 255.0
        blob = blob.transpose(2, 0, 1)
        blob = np.expand_dims(blob, axis=0)
        return blob, h, w

    def detect(self, image):
        if image is None or image.size == 0:
            return []
        blob, ori_h, ori_w = self.preprocess(image)
        output = self.session.run([self.output_name], {self.input_name: blob})[0]
        if output.ndim != 3:
            return []
        b, d1, d2 = output.shape
        preds = output[0].transpose(1, 0) if d1 < d2 else output[0]
        sx = ori_w / self.input_w
        sy = ori_h / self.input_h
        boxes, scores, class_ids = [], [], []
        for pred in preds:
            cx, cy, bw, bh = pred[0], pred[1], pred[2], pred[3]
            if self.has_objectness:
                obj = float(pred[4])
                if obj < self.conf_thres: continue
                cls_scores = pred[5:]
                if cls_scores.size == 0: continue
                cls_id = int(np.argmax(cls_scores))
                score = obj * float(cls_scores[cls_id])
            else:
                cls_scores = pred[4:]
                if cls_scores.size == 0: continue
                cls_id = int(np.argmax(cls_scores))
                score = float(cls_scores[cls_id])
            if score < self.conf_thres: continue
            x1 = max(0, min(ori_w - 1, int((cx - bw / 2) * sx)))
            y1 = max(0, min(ori_h - 1, int((cy - bh / 2) * sy)))
            x2 = max(0, min(ori_w - 1, int((cx + bw / 2) * sx)))
            y2 = max(0, min(ori_h - 1, int((cy + bh / 2) * sy)))
            if x2 <= x1 or y2 <= y1: continue
            boxes.append([x1, y1, x2 - x1, y2 - y1])
            scores.append(score)
            class_ids.append(cls_id)
        results = []
        if boxes:
            indices = cv2.dnn.NMSBoxes(boxes, scores, self.conf_thres, self.nms_thres)
            if len(indices) > 0:
                for i in np.array(indices).flatten():
                    x, y, w_, h_ = boxes[int(i)]
                    results.append({
                        "box": [x, y, x + w_, y + h_],
                        "score": scores[int(i)],
                        "class_id": class_ids[int(i)],
                    })
        return results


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

    def microsecond_sleep(self, sleep_time_us):
        if sleep_time_us <= 0: return
        freq = self._freq.value
        if freq <= 0: return
        start = ctypes.c_int64()
        end = ctypes.c_int64()
        self._kernel32.QueryPerformanceCounter(ctypes.byref(start))
        target_ticks = int(freq * sleep_time_us / 1e6)
        while True:
            if self.stop_event is not None and self.stop_event.is_set(): return
            self._kernel32.QueryPerformanceCounter(ctypes.byref(end))
            if end.value - start.value >= target_ticks: return

    def smooth_move(self, x, y):
        if (x == 0 and y == 0) or (self.stop_event is not None and self.stop_event.is_set()): return
        distance = math.sqrt(x ** 2 + y ** 2)
        steps = int(min(max(distance / self.scale_factor, self.min_steps), self.max_steps))
        if steps <= 0: steps = 1
        error_x, error_y = 0.0, 0.0
        step_x_float = x / steps
        step_y_float = y / steps
        for _ in range(steps):
            if self.stop_event is not None and self.stop_event.is_set(): return
            error_x += step_x_float
            error_y += step_y_float
            move_x = int(round(error_x))
            move_y = int(round(error_y))
            error_x -= move_x
            error_y -= move_y
            if move_x != 0 or move_y != 0:
                self.mouse.MoveR(move_x, move_y)
                self.microsecond_sleep(self.delay_us)


# ===================== 智能瞄准 =====================
class SmartAimSystem:
    def __init__(self):
        self.head_offset_pct = 36
        self.x_speed = 1.0
        self.y_speed = 1.0

    def set_x_speed(self, v):
        self.x_speed = max(0.1, min(5.0, v))

    def set_y_speed(self, v):
        self.y_speed = max(0.1, min(5.0, v))

    def reset_filter(self):
        pass

    def calculate_head_position(self, x1, y1, x2, y2):
        bbox_h = abs(y2 - y1)
        center_x = (x1 + x2) / 2
        center_y = (y1 + y2) / 2
        offset_pixels = bbox_h * (abs(self.head_offset_pct) / 100)
        head_y = center_y - (offset_pixels * np.sign(self.head_offset_pct))
        return center_x, head_y, bbox_h

    def calculate_move(self, aim_x, aim_y, win_w, win_h):
        move_x = (aim_x - win_w / 2) * self.x_speed
        move_y = (aim_y - win_h / 2) * self.y_speed
        max_distance = 40
        distance = math.sqrt(move_x ** 2 + move_y ** 2)
        if distance > max_distance:
            scale = max_distance / distance
            move_x *= scale
            move_y *= scale
        return move_x, move_y


# ===================== 悬浮实时预览窗 =====================
class FloatingPreview(QWidget):
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("实时检测")
        self._drag_pos = None
        self._base_size = 240
        self._scale = 1.0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(0)
        self.label = QLabel("等待检测...")
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setStyleSheet("""
            background: #0B0E17; color: #5EEAD4;
            border: 2px solid #1E2744; border-radius: 10px;
            font-size: 12px; font-weight: 600;
        """)
        self.label.setMinimumSize(self._base_size, self._base_size)
        layout.addWidget(self.label)
        self.resize(self._base_size + 12, self._base_size + 12)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(QColor(11, 14, 23, 220))
        painter.setPen(QColor(30, 39, 68))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 12, 12)

    def set_image(self, img: QImage):
        if img.isNull(): return
        size = int(self._base_size * self._scale)
        pix = QPixmap.fromImage(img).scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.label.setPixmap(pix)

    def set_status_text(self, text: str):
        self.label.setPixmap(QPixmap())
        self.label.setText(text)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.RightButton:
            self.close()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        self._scale = min(3.0, self._scale + 0.1) if delta > 0 else max(0.5, self._scale - 0.1)
        new_size = int(self._base_size * self._scale)
        self.label.setMinimumSize(new_size, new_size)
        self.resize(new_size + 12, new_size + 12)
        event.accept()

    def closeEvent(self, event):
        self.closed.emit()
        super().closeEvent(event)

    def apply_capture_protection(self):
        hwnd = int(self.winId())
        if hwnd:
            try:
                ctypes.windll.user32.SetWindowDisplayAffinity(hwnd, 0x00000011)
            except Exception:
                pass


# ===================== 主窗口 =====================
class AimAssistMainWindow(FramelessMainWindow):
    frame_ready = Signal(QImage)
    status_changed = Signal(str)
    toggle_visibility_signal = Signal()
    force_quit_signal = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle('Aim Assist')
        self.setMinimumSize(1100, 830)

        self.screen_w, self.screen_h = 1600, 900
        self.win_size_w, self.win_size_h = 320, 320

        self.aim_running = False
        self.recognition_enabled = False
        self.locked_target = None

        self.head_offset_pct = 36
        self.x_speed = 1.0
        self.y_speed = 1.0

        self.model_path = ""
        self.class_names = None
        self.conf_thres = 0.35
        self.nms_thres = 0.45

        # 分类过滤
        self.class_filter_enabled = False
        self.target_class_id = 0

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
        self.detector = None

        self._frame_times = []
        self._window_visible = True

        # 防检测
        self.anti_detect = AntiDetection()
        self.anti_detect.randomize_process_name()
        self.anti_detect.clear_console_title()

        self.init_ui()
        self.init_mouse()
        # 不自动加载模型，等用户选择

        self.frame_ready.connect(self._on_frame_ready)
        self.status_changed.connect(self._on_status_changed)
        self.frame_ready.connect(self._on_floating_frame)

        self.toggle_visibility_signal.connect(self._toggle_visibility_slot)
        self.force_quit_signal.connect(self._force_quit_slot)

        self.floating = FloatingPreview()
        self.floating.closed.connect(self._on_floating_closed)
        self.floating.move(20, 20)
        self.floating.hide()

        self.hotkey_listener = GlobalHotkeyListener()
        self.hotkey_listener.register(0x2D, self._on_insert_pressed)
        self.hotkey_listener.register(0x23, self._on_end_pressed)
        self.hotkey_listener.start()

        self.detect_thread = threading.Thread(
            target=self.detect_thread_func, daemon=True, name="SvcWorker"
        )
        self.detect_thread.start()

        QTimer.singleShot(200, self._apply_anti_detection)

    def _apply_anti_detection(self):
        hwnd = int(self.winId())
        if hwnd:
            self.anti_detect.setup_window_protection(hwnd)
            self.anti_detect.set_fake_window_title(hwnd)
            self.anti_detect.hide_thread_from_debugger()
            self.anti_detect.hide_all_threads()
            print("[AntiDetect] ✓ 所有防检测措施已应用")
        if hasattr(self, 'floating'):
            self.floating.apply_capture_protection()

    def _on_insert_pressed(self):
        self.toggle_visibility_signal.emit()

    def _on_end_pressed(self):
        self.force_quit_signal.emit()

    def _toggle_visibility_slot(self):
        """主线程槽：切换窗口显隐 + 任务栏图标联动"""
        hwnd = int(self.winId()) if self.winId() else 0

        if self._window_visible:
            # ── 隐藏 ──
            self.hide()
            if hasattr(self, 'floating') and self.floating.isVisible():
                self.floating.hide()
            # 隐藏窗口后再移除任务栏图标
            if hwnd:
                self.anti_detect.hide_taskbar_icon(hwnd)
            self._window_visible = False
            print("[Stealth] 窗口已隐藏 (按 Insert 恢复)")
        else:
            # ── 恢复 ──
            # 先恢复任务栏图标，再显示窗口
            if hwnd:
                self.anti_detect.show_taskbar_icon(hwnd)
            self.show()
            self.raise_()
            self.activateWindow()
            self._window_visible = True
            print("[Stealth] 窗口已显示")

    def _force_quit_slot(self):
        print("[Exit] End 键触发退出")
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
            self.floating.close()
        if hasattr(self, 'detect_thread') and self.detect_thread.is_alive():
            self.detect_thread.join(timeout=1)
        QApplication.quit()

    def _hotkey_short(self):
        return _HOTKEY_SHORT.get(self.aim_hotkey_name, self.aim_hotkey_name)

    # ---------- 初始化 ----------
    def init_mouse(self):
        try:
            self.mouse_driver = create_mouse_driver(self.mouse_driver_name)
            self.smooth_mouse = SmoothMouse(self.mouse_driver, self.stop_event)
            self.mouse_status = f'驱动：{MOUSE_DRIVER_LABELS.get(self.mouse_driver_name, self.mouse_driver_name)}'
            print(f'🖱 {self.mouse_status}')
        except Exception as e:
            self.mouse_driver = None
            self.mouse_status = f'驱动初始化失败：{e}'
            print('初始化鼠标驱动失败：' + str(e))
            QMessageBox.critical(self, '错误', '无法初始化鼠标驱动：' + str(e))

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
                'font-weight: 700; font-size: 11px; color: %s;'
                'background: #0F172A; border: 1px solid #334155;'
                'border-radius: 6px; padding: 4px 8px;' % ('#38BDF8' if ok else '#F87171')
            )
        print(f'🖱 鼠标驱动已切换为：{text}')

    def init_detector(self):
        if not self.model_path or not os.path.exists(self.model_path):
            self.detector = None
            self._refresh_model_info(error="未选择模型文件")
            return
        try:
            self.detector = ONNXDetector(
                model_path=self.model_path,
                class_names=self.class_names,
                conf_thres=self.conf_thres,
                nms_thres=self.nms_thres,
            )
            print(f"ONNX 模型加载成功: {self.model_path}")
            self._refresh_model_info()
            # 更新分类滑块范围
            if self.detector.class_names:
                max_cls = max(0, len(self.detector.class_names) - 1)
                self.cls_slider.setRange(0, max_cls)
                if self.target_class_id > max_cls:
                    self.target_class_id = 0
                    self.cls_slider.setValue(0)
                self._update_cls_label_names()
        except Exception as e:
            print("ONNX 模型加载失败:", e)
            self.detector = None
            self._refresh_model_info(error=str(e))
            QMessageBox.warning(self, '模型加载失败', f'无法加载 ONNX 模型：\n{e}')

    def _update_cls_label_names(self):
        """根据模型实际类名更新分类标签"""
        if self.detector and self.detector.class_names and self.target_class_id < len(self.detector.class_names):
            name = self.detector.class_names[self.target_class_id]
            suffix = " ✓" if self.class_filter_enabled else ""
            self.cls_label.setText(f'分类 {self.target_class_id}: {name}{suffix}')
        else:
            suffix = " ✓" if self.class_filter_enabled else ""
            self.cls_label.setText(f'目标分类  {self.target_class_id}{suffix}')

    def _refresh_model_info(self, error=None):
        if not hasattr(self, 'model_info_label'):
            return
        if self.detector is None:
            err_text = error or "未选择模型"
            self.model_info_label.setText(f'⚠ {err_text}')
            self.model_info_label.setStyleSheet('color: #F87171; font-size: 11px;')
            return
        d = self.detector
        names = ", ".join(d.class_names) if d.class_names else "未知"
        self.model_info_label.setText(
            f'📐 {d.input_w}×{d.input_h}   🏷 {names}   '
            f'📊 {"5+nc" if d.has_objectness else "4+nc"}   '
            f'🎯 conf {self.conf_thres:.2f}  nms {self.nms_thres:.2f}'
        )
        self.model_info_label.setStyleSheet('color: #94A3B8; font-size: 11px;')

    # ==================== UI 布局 ====================
    def init_ui(self):
        central = QWidget()
        central.setMouseTracking(True)
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)
        root_layout.setSpacing(0)
        root_layout.setContentsMargins(1, 0, 1, 1)

        self.title_bar = CustomTitleBar(self)
        root_layout.addWidget(self.title_bar)

        body_container = QWidget()
        body_container.setMouseTracking(True)
        body_container_layout = QVBoxLayout(body_container)
        body_container_layout.setSpacing(8)
        body_container_layout.setContentsMargins(12, 8, 12, 12)

        body_layout = QHBoxLayout()
        body_layout.setSpacing(12)

        # ────────── 左侧面板（滚动区域） ──────────
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFixedWidth(380)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        left_panel = QWidget()
        left_panel.setMouseTracking(True)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setSpacing(8)
        left_layout.setContentsMargins(0, 0, 4, 0)

        # ── 状态栏 ──
        status_group = QGroupBox('◉ 状态')
        status_gl = QHBoxLayout(status_group)
        status_gl.setContentsMargins(12, 8, 12, 8)
        self.status_label = QLabel(f'总开关：关闭  |  {self._hotkey_short()}识别：关闭')
        self.status_label.setStyleSheet('font-weight: 600; color: #94A3B8; font-size: 12px;')
        self.status_label.setWordWrap(True)
        status_gl.addWidget(self.status_label)
        left_layout.addWidget(status_group)

        # ── 瞄准控制 ──
        aim_group = QGroupBox('🎯 瞄准控制')
        aim_layout = QVBoxLayout(aim_group)
        aim_layout.setSpacing(8)
        aim_layout.setContentsMargins(12, 10, 12, 12)

        hint = QLabel('💡 Insert 隐藏/显示 · End 退出程序')
        hint.setStyleSheet('color: #F59E0B; font-size: 10px; padding: 2px 0; font-weight: 600;')
        aim_layout.addWidget(hint)

        # 热键选择
        hotkey_layout = QHBoxLayout()
        hotkey_icon = QLabel("🔑")
        hotkey_icon.setStyleSheet("font-size: 14px; background: transparent;")
        hotkey_layout.addWidget(hotkey_icon)
        hotkey_title = QLabel("瞄准热键")
        hotkey_title.setStyleSheet("color: #C084FC; font-weight: 700; font-size: 12px; background: transparent;")
        hotkey_title.setMinimumWidth(62)
        hotkey_layout.addWidget(hotkey_title)
        self.hotkey_combo = QComboBox()
        for name in AIM_HOTKEY_OPTIONS.keys():
            self.hotkey_combo.addItem(name)
        self.hotkey_combo.setCurrentText(self.aim_hotkey_name)
        self.hotkey_combo.currentTextChanged.connect(self._on_hotkey_changed)
        hotkey_layout.addWidget(self.hotkey_combo, stretch=1)
        aim_layout.addLayout(hotkey_layout)

        # ===== 鼠标驱动选择（罗技 / 易键鼠）=====
        mouse_layout = QHBoxLayout()
        mouse_icon = QLabel("🖱")
        mouse_icon.setStyleSheet("font-size: 14px; background: transparent;")
        mouse_layout.addWidget(mouse_icon)
        mouse_title = QLabel("鼠标驱动")
        mouse_title.setStyleSheet("color: #38BDF8; font-weight: 700; font-size: 12px; background: transparent;")
        mouse_title.setMinimumWidth(62)
        mouse_layout.addWidget(mouse_title)
        self.mouse_combo = QComboBox()
        for label in MOUSE_DRIVER_OPTIONS.keys():
            self.mouse_combo.addItem(label)
        self.mouse_combo.setCurrentText(
            MOUSE_DRIVER_LABELS.get(self.mouse_driver_name, MOUSE_DRIVER_LABELS[DEFAULT_MOUSE_DRIVER])
        )
        self.mouse_combo.currentTextChanged.connect(self._on_mouse_driver_changed)
        self._mouse_combo_ready = True
        mouse_layout.addWidget(self.mouse_combo, stretch=1)
        aim_layout.addLayout(mouse_layout)

        self.mouse_indicator = QLabel(
            '  🖱 ' + MOUSE_DRIVER_LABELS.get(self.mouse_driver_name, MOUSE_DRIVER_LABELS[DEFAULT_MOUSE_DRIVER])
        )
        self.mouse_indicator.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.mouse_indicator.setMinimumHeight(30)
        self.mouse_indicator.setStyleSheet(
            'font-weight: 700; font-size: 11px; color: #38BDF8;'
            'background: #0F172A; border: 1px solid #334155;'
            'border-radius: 6px; padding: 5px 10px;'
        )
        aim_layout.addWidget(self.mouse_indicator)

        # 热键指示器 —— 加大高度
        self.hotkey_indicator = QLabel(f'  ⚡ 当前热键：{self.aim_hotkey_name}')
        self.hotkey_indicator.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.hotkey_indicator.setMinimumHeight(38)
        self.hotkey_indicator.setStyleSheet("""
            font-weight: 700; font-size: 12px; color: #C084FC;
            background: #1A0A2E; border: 1px solid #7C3AED44;
            border-radius: 8px; padding: 8px 12px;
            margin-top: 2px; margin-bottom: 2px;
        """)
        aim_layout.addWidget(self.hotkey_indicator)

        # 偏移
        offset_layout = QHBoxLayout()
        self.offset_label = GlowLabel(f'偏移  {self.head_offset_pct:+d}%', "#F59E0B")
        self.offset_label.setMinimumWidth(90)
        offset_layout.addWidget(self.offset_label)
        self.offset_slider = QSlider(Qt.Horizontal)
        self.offset_slider.setRange(-100, 100)
        self.offset_slider.setValue(self.head_offset_pct)
        self.offset_slider.valueChanged.connect(self.update_offset)
        offset_layout.addWidget(self.offset_slider)
        aim_layout.addLayout(offset_layout)

        self.dir_label = QLabel('▲ UP')
        self.dir_label.setAlignment(Qt.AlignCenter)
        self.dir_label.setMinimumHeight(28)
        self.dir_label.setStyleSheet("""
            font-weight: 800; font-size: 13px; color: #34D399;
            background: #052E16; border-radius: 6px; padding: 4px;
        """)
        aim_layout.addWidget(self.dir_label)
        left_layout.addWidget(aim_group)

        # ── 鼠标速度 ──
        speed_group = QGroupBox('🖱 鼠标速度')
        speed_layout = QVBoxLayout(speed_group)
        speed_layout.setContentsMargins(12, 10, 12, 12)
        speed_layout.setSpacing(8)

        x_row = QHBoxLayout()
        self.x_speed_label = GlowLabel(f'X  {self.x_speed:.1f}×', "#38BDF8")
        self.x_speed_label.setMinimumWidth(70)
        x_row.addWidget(self.x_speed_label)
        self.x_speed_slider = QSlider(Qt.Horizontal)
        self.x_speed_slider.setRange(1, 50)
        self.x_speed_slider.setValue(int(self.x_speed * 10))
        self.x_speed_slider.valueChanged.connect(self.update_x_speed)
        x_row.addWidget(self.x_speed_slider)
        speed_layout.addLayout(x_row)

        y_row = QHBoxLayout()
        self.y_speed_label = GlowLabel(f'Y  {self.y_speed:.1f}×', "#A78BFA")
        self.y_speed_label.setMinimumWidth(70)
        y_row.addWidget(self.y_speed_label)
        self.y_speed_slider = QSlider(Qt.Horizontal)
        self.y_speed_slider.setRange(1, 50)
        self.y_speed_slider.setValue(int(self.y_speed * 10))
        self.y_speed_slider.valueChanged.connect(self.update_y_speed)
        y_row.addWidget(self.y_speed_slider)
        speed_layout.addLayout(y_row)
        left_layout.addWidget(speed_group)

        # ── ONNX 模型 ──
        model_group = QGroupBox('🧠 ONNX 模型')
        model_layout = QVBoxLayout(model_group)
        model_layout.setSpacing(8)
        model_layout.setContentsMargins(12, 10, 12, 12)

        # 模型文件选择
        path_layout = QHBoxLayout()
        path_icon = QLabel("📁")
        path_icon.setStyleSheet("font-size: 13px; background: transparent;")
        path_layout.addWidget(path_icon)
        self.model_edit = QLineEdit(self.model_path)
        self.model_edit.setPlaceholderText("点击右侧按钮选择 .onnx 模型文件...")
        self.model_edit.setReadOnly(True)
        path_layout.addWidget(self.model_edit, stretch=1)
        self.browse_btn = QPushButton('选择文件')
        self.browse_btn.setFixedWidth(80)
        self.browse_btn.setMinimumHeight(32)
        self.browse_btn.setStyleSheet("""
            QPushButton {
                background-color: #1E293B;
                color: #7DD3FC;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 4px 12px;
                font-weight: 600;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #334155;
                border: 1px solid #38BDF8;
                color: #BAE6FD;
            }
        """)
        self.browse_btn.clicked.connect(self._browse_model_file)
        path_layout.addWidget(self.browse_btn)
        model_layout.addLayout(path_layout)

        # 当前模型文件名显示
        self.model_name_label = QLabel('未选择模型')
        self.model_name_label.setStyleSheet("""
            color: #64748B; font-size: 10px; font-weight: 600;
            background: #0D1117; border: 1px solid #161B22;
            border-radius: 4px; padding: 4px 8px;
        """)
        self.model_name_label.setAlignment(Qt.AlignCenter)
        model_layout.addWidget(self.model_name_label)

        # 置信度
        conf_layout = QHBoxLayout()
        self.conf_label = GlowLabel(f'置信度  {self.conf_thres:.2f}', "#34D399")
        self.conf_label.setMinimumWidth(100)
        conf_layout.addWidget(self.conf_label)
        self.conf_slider = QSlider(Qt.Horizontal)
        self.conf_slider.setRange(5, 95)
        self.conf_slider.setValue(int(round(self.conf_thres * 100)))
        self.conf_slider.valueChanged.connect(self.update_conf)
        conf_layout.addWidget(self.conf_slider)
        model_layout.addLayout(conf_layout)

        # NMS
        nms_layout = QHBoxLayout()
        self.nms_label = GlowLabel(f'NMS IoU  {self.nms_thres:.2f}', "#FB923C")
        self.nms_label.setMinimumWidth(100)
        nms_layout.addWidget(self.nms_label)
        self.nms_slider = QSlider(Qt.Horizontal)
        self.nms_slider.setRange(10, 95)
        self.nms_slider.setValue(int(round(self.nms_thres * 100)))
        self.nms_slider.valueChanged.connect(self.update_nms)
        nms_layout.addWidget(self.nms_slider)
        model_layout.addLayout(nms_layout)

        # ===== 分类过滤 =====
        filter_divider = QFrame()
        filter_divider.setFrameShape(QFrame.HLine)
        filter_divider.setStyleSheet("background: #1E2744; max-height: 1px; border: none; margin: 4px 0;")
        model_layout.addWidget(filter_divider)

        filter_row = QHBoxLayout()
        self.class_filter_checkbox = QCheckBox("启用分类过滤")
        self.class_filter_checkbox.setChecked(self.class_filter_enabled)
        self.class_filter_checkbox.setStyleSheet("""
            QCheckBox {
                color: #F472B6;
                font-weight: 700;
                font-size: 12px;
                spacing: 6px;
                background: transparent;
            }
            QCheckBox::indicator {
                width: 16px;
                height: 16px;
                border-radius: 4px;
                border: 1px solid #1E2744;
                background: #111827;
            }
            QCheckBox::indicator:hover {
                border: 1px solid #F472B6;
            }
            QCheckBox::indicator:checked {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #EC4899, stop:1 #8B5CF6);
                border: 1px solid #F472B6;
            }
        """)
        self.class_filter_checkbox.stateChanged.connect(self.update_class_filter_enabled)
        filter_row.addWidget(self.class_filter_checkbox)
        filter_row.addStretch()
        model_layout.addLayout(filter_row)

        cls_layout = QHBoxLayout()
        self.cls_label = GlowLabel(f'目标分类  {self.target_class_id}', "#F472B6")
        self.cls_label.setMinimumWidth(120)
        cls_layout.addWidget(self.cls_label)
        self.cls_slider = QSlider(Qt.Horizontal)
        self.cls_slider.setRange(0, 3)
        self.cls_slider.setValue(self.target_class_id)
        self.cls_slider.setTickPosition(QSlider.TicksBelow)
        self.cls_slider.setTickInterval(1)
        self.cls_slider.setSingleStep(1)
        self.cls_slider.setPageStep(1)
        self.cls_slider.setEnabled(self.class_filter_enabled)
        self.cls_slider.valueChanged.connect(self.update_target_class)
        cls_layout.addWidget(self.cls_slider)
        model_layout.addLayout(cls_layout)

        # 模型信息
        self.model_info_label = QLabel('未选择模型')
        self.model_info_label.setStyleSheet('color: #94A3B8; font-size: 10px;')
        self.model_info_label.setWordWrap(True)
        model_layout.addWidget(self.model_info_label)
        left_layout.addWidget(model_group)

        # ── 控制按钮 ──
        ctrl_group = QGroupBox('⚙ 控制')
        ctrl_layout = QHBoxLayout(ctrl_group)
        ctrl_layout.setContentsMargins(12, 10, 12, 12)
        ctrl_layout.setSpacing(10)

        self.start_btn = QPushButton('▶  开 始')
        self.start_btn.setObjectName("startBtn")
        self.start_btn.setMinimumHeight(38)
        self.start_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.start_btn.clicked.connect(self.start_aim)
        ctrl_layout.addWidget(self.start_btn)

        self.stop_btn = QPushButton('■  停 止')
        self.stop_btn.setObjectName("stopBtn")
        self.stop_btn.setMinimumHeight(38)
        self.stop_btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.stop_btn.clicked.connect(self.stop_aim)
        self.stop_btn.setEnabled(False)
        ctrl_layout.addWidget(self.stop_btn)
        left_layout.addWidget(ctrl_group)

        # 快捷键提示
        hotkey_bar = QFrame()
        hotkey_bar.setStyleSheet("""
            QFrame { background: #0D1117; border-radius: 8px; border: 1px solid #161B22; }
        """)
        hk_layout = QVBoxLayout(hotkey_bar)
        hk_layout.setContentsMargins(10, 8, 10, 8)
        hk_text = QLabel(
            "⌨ Insert 隐藏/显示 · End 退出\n"
            "   PgUp/Dn 偏移 · [ ] 置信度 · , . NMS"
        )
        hk_text.setStyleSheet("color: #374151; font-size: 9px; background: transparent;")
        hk_text.setAlignment(Qt.AlignCenter)
        hk_layout.addWidget(hk_text)
        left_layout.addWidget(hotkey_bar)

        # 防检测状态
        stealth_bar = QFrame()
        stealth_bar.setStyleSheet("""
            QFrame { background: #0A0F1A; border-radius: 8px; border: 1px solid #1E274488; }
        """)
        sb_layout = QHBoxLayout(stealth_bar)
        sb_layout.setContentsMargins(10, 6, 10, 6)
        stealth_icon = QLabel("🛡️")
        stealth_icon.setStyleSheet("font-size: 14px; background: transparent;")
        sb_layout.addWidget(stealth_icon)
        self.stealth_status = QLabel("防检测：启用中")
        self.stealth_status.setStyleSheet(
            "color: #22C55E; font-size: 10px; font-weight: 600; background: transparent;")
        sb_layout.addWidget(self.stealth_status)
        sb_layout.addStretch()
        left_layout.addWidget(stealth_bar)

        left_layout.addStretch()
        left_scroll.setWidget(left_panel)
        body_layout.addWidget(left_scroll)

        # ────────── 右侧面板 ──────────
        right_panel = QWidget()
        right_panel.setMouseTracking(True)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setSpacing(8)
        right_layout.setContentsMargins(0, 0, 0, 0)

        cv_group = QGroupBox('📷 CV 实时监测')
        cv_layout = QVBoxLayout(cv_group)
        cv_layout.setSpacing(8)
        cv_layout.setContentsMargins(12, 8, 12, 10)

        # === 预览区域 + 侧边Y轴滑块 ===
        preview_area = QHBoxLayout()
        preview_area.setSpacing(6)

        self.cv_view = QLabel('等待检测...\n\n请先选择 ONNX 模型文件')
        self.cv_view.setMinimumSize(400, 400)
        self.cv_view.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.cv_view.setAlignment(Qt.AlignCenter)
        self.cv_view.setStyleSheet("""
            border: 2px solid #1E2744;
            border-radius: 10px;
            background: #070A12;
            color: #334155;
            font-size: 14px;
            font-weight: 600;
        """)
        preview_area.addWidget(self.cv_view, stretch=1)

        # Y轴截屏高度滑块（垂直，放在预览右侧）
        y_cap_container = QVBoxLayout()
        y_cap_container.setSpacing(2)
        y_cap_title = QLabel("H")
        y_cap_title.setAlignment(Qt.AlignCenter)
        y_cap_title.setStyleSheet("color: #A78BFA; font-size: 10px; font-weight: 800; background: transparent;")
        y_cap_container.addWidget(y_cap_title)

        self.cap_h_slider = QSlider(Qt.Vertical)
        self.cap_h_slider.setRange(64, 960)
        self.cap_h_slider.setValue(self.win_size_h)
        self.cap_h_slider.setInvertedAppearance(True)  # 上大下小
        self.cap_h_slider.setFixedWidth(28)
        self.cap_h_slider.setStyleSheet("""
            QSlider::groove:vertical {
                width: 6px; background: #1E293B; border-radius: 3px;
            }
            QSlider::handle:vertical {
                height: 18px; width: 18px; margin: 0 -7px;
                background: qradialgradient(cx:0.5, cy:0.5, radius:0.5,
                    fx:0.4, fy:0.4, stop:0 #C4B5FD, stop:1 #7C3AED);
                border: 2px solid #0B0E17; border-radius: 9px;
            }
            QSlider::sub-page:vertical {
                background: #1E293B; border-radius: 3px;
            }
            QSlider::add-page:vertical {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #8B5CF6, stop:1 #6366F1);
                border-radius: 3px;
            }
        """)
        self.cap_h_slider.valueChanged.connect(self._on_cap_h_changed)
        y_cap_container.addWidget(self.cap_h_slider, stretch=1)

        self.cap_h_val = QLabel(f"{self.win_size_h}")
        self.cap_h_val.setAlignment(Qt.AlignCenter)
        self.cap_h_val.setStyleSheet("color: #A78BFA; font-size: 10px; font-weight: 700; background: transparent;")
        y_cap_container.addWidget(self.cap_h_val)

        preview_area.addLayout(y_cap_container)
        cv_layout.addLayout(preview_area, stretch=1)

        # === 下方 X轴截屏宽度滑块 ===
        x_cap_container = QHBoxLayout()
        x_cap_container.setSpacing(4)

        x_cap_title = QLabel("W")
        x_cap_title.setStyleSheet("color: #38BDF8; font-size: 10px; font-weight: 800; background: transparent;")
        x_cap_container.addWidget(x_cap_title)

        self.cap_w_slider = QSlider(Qt.Horizontal)
        self.cap_w_slider.setRange(64, 960)
        self.cap_w_slider.setValue(self.win_size_w)
        self.cap_w_slider.setFixedHeight(28)
        self.cap_w_slider.valueChanged.connect(self._on_cap_w_changed)
        x_cap_container.addWidget(self.cap_w_slider, stretch=1)

        self.cap_w_val = QLabel(f"{self.win_size_w}")
        self.cap_w_val.setStyleSheet("color: #38BDF8; font-size: 10px; font-weight: 700; background: transparent;")
        self.cap_w_val.setMinimumWidth(32)
        self.cap_w_val.setAlignment(Qt.AlignCenter)
        x_cap_container.addWidget(self.cap_w_val)

        # 截屏尺寸综合显示
        self.cap_size_label = GlowLabel(f'截屏 {self.win_size_w}×{self.win_size_h}', "#22D3EE")
        self.cap_size_label.setStyleSheet(
            "color: #22D3EE; font-size: 11px; font-weight: 700; background: transparent; margin-left: 8px;")
        self.cap_size_label.setMinimumWidth(100)
        x_cap_container.addWidget(self.cap_size_label)

        cv_layout.addLayout(x_cap_container)

        # === 信息栏 ===
        preview_info_bar = QFrame()
        preview_info_bar.setStyleSheet("""
            QFrame { background: #0D1117; border-radius: 6px; border: 1px solid #161B22; }
        """)
        pi_layout = QHBoxLayout(preview_info_bar)
        pi_layout.setContentsMargins(10, 6, 10, 6)

        self.fps_label = GlowLabel("FPS: --", "#22D3EE")
        self.fps_label.setStyleSheet("color: #22D3EE; font-size: 11px; font-weight: 600; background: transparent;")
        pi_layout.addWidget(self.fps_label)

        self.det_count_label = GlowLabel("检测: 0", "#A78BFA")
        self.det_count_label.setStyleSheet(
            "color: #A78BFA; font-size: 11px; font-weight: 600; background: transparent;")
        pi_layout.addWidget(self.det_count_label)

        self.hotkey_status_label = GlowLabel(f"🔑 {self._hotkey_short()}", "#C084FC")
        self.hotkey_status_label.setStyleSheet(
            "color: #C084FC; font-size: 11px; font-weight: 600; background: transparent;")
        pi_layout.addWidget(self.hotkey_status_label)

        self.visibility_label = GlowLabel("👁 可见", "#22C55E")
        self.visibility_label.setStyleSheet(
            "color: #22C55E; font-size: 11px; font-weight: 600; background: transparent;")
        pi_layout.addWidget(self.visibility_label)

        pi_layout.addStretch()

        self.float_btn = QPushButton('🪟 悬浮窗')
        self.float_btn.setMinimumHeight(28)
        self.float_btn.setFixedWidth(100)
        self.float_btn.clicked.connect(self.toggle_floating)
        pi_layout.addWidget(self.float_btn)

        cv_layout.addWidget(preview_info_bar)
        right_layout.addWidget(cv_group)

        body_layout.addWidget(right_panel, stretch=1)
        body_container_layout.addLayout(body_layout, 1)

        root_layout.addWidget(body_container, 1)
        self.resize(1100, 830)

    # ---------- 截屏尺寸回调 ----------
    def _on_cap_w_changed(self, value):
        # 强制偶数，避免某些截图API问题
        value = max(64, value & ~1)
        self.win_size_w = value
        self.cap_w_val.setText(f"{value}")
        self.cap_size_label.setText(f'截屏 {self.win_size_w}×{self.win_size_h}')
        self.locked_target = None

    def _on_cap_h_changed(self, value):
        value = max(64, value & ~1)
        self.win_size_h = value
        self.cap_h_val.setText(f"{value}")
        self.cap_size_label.setText(f'截屏 {self.win_size_w}×{self.win_size_h}')
        self.locked_target = None

    # ---------- 模型文件选择 ----------
    def _browse_model_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择 ONNX 模型文件",
            os.getcwd(),
            "ONNX 模型 (*.onnx);;所有文件 (*.*)"
        )
        if file_path:
            self.model_path = file_path
            self.model_edit.setText(file_path)
            # 显示文件名
            fname = os.path.basename(file_path)
            fsize = os.path.getsize(file_path) / (1024 * 1024)
            self.model_name_label.setText(f'📄 {fname}  ({fsize:.1f} MB)')
            self.model_name_label.setStyleSheet("""
                color: #5EEAD4; font-size: 10px; font-weight: 600;
                background: #0D1117; border: 1px solid #164E63;
                border-radius: 4px; padding: 4px 8px;
            """)
            # 加载模型
            self.init_detector()

    # ---------- 分类过滤回调 ----------
    def update_class_filter_enabled(self, state):
        self.class_filter_enabled = bool(state)
        self.cls_slider.setEnabled(self.class_filter_enabled)
        self._update_cls_label_names()
        self.locked_target = None
        if self.class_filter_enabled:
            print(f"[Filter] ✓ 分类过滤已启用，仅识别 class_id = {self.target_class_id}")
        else:
            print("[Filter] ✗ 分类过滤已关闭，识别所有分类")

    def update_target_class(self, value):
        self.target_class_id = int(value)
        self._update_cls_label_names()
        self.locked_target = None
        print(f"[Filter] 目标分类切换为: {self.target_class_id}")

    # ---------- 热键切换 ----------
    def _on_hotkey_changed(self, text):
        if text in AIM_HOTKEY_OPTIONS:
            self.aim_hotkey_name = text
            self.aim_hotkey_vk = AIM_HOTKEY_OPTIONS[text]
            short = self._hotkey_short()
            self.hotkey_indicator.setText(f'  ⚡ 当前热键：{text}')
            self.hotkey_status_label.setText(f"🔑 {short}")
            print(f'🔑 瞄准热键已切换为：{text} (VK=0x{self.aim_hotkey_vk:02X})')

    # ---------- UI 回调 ----------
    def update_offset(self, value):
        self.head_offset_pct = value
        self.aim_system.head_offset_pct = value
        self.offset_label.setText(f'偏移  {value:+d}%')
        if value > 0:
            self.dir_label.setText('▲ UP')
            self.dir_label.setStyleSheet(
                "font-weight:800;font-size:13px;color:#34D399;background:#052E16;border-radius:6px;padding:4px;")
        elif value < 0:
            self.dir_label.setText('▼ DOWN')
            self.dir_label.setStyleSheet(
                "font-weight:800;font-size:13px;color:#F87171;background:#2A0A0A;border-radius:6px;padding:4px;")
        else:
            self.dir_label.setText('● CENTER')
            self.dir_label.setStyleSheet(
                "font-weight:800;font-size:13px;color:#FBBF24;background:#1C1917;border-radius:6px;padding:4px;")

    def update_x_speed(self, value):
        self.x_speed = max(0.1, min(5.0, value / 10.0))
        self.aim_system.set_x_speed(self.x_speed)
        self.x_speed_label.setText(f'X  {self.x_speed:.1f}×')

    def update_y_speed(self, value):
        self.y_speed = max(0.1, min(5.0, value / 10.0))
        self.aim_system.set_y_speed(self.y_speed)
        self.y_speed_label.setText(f'Y  {self.y_speed:.1f}×')

    def update_conf(self, value):
        self.conf_thres = max(0.05, min(0.95, value / 100.0))
        self.conf_label.setText(f'置信度  {self.conf_thres:.2f}')
        if self.detector is not None:
            self.detector.conf_thres = self.conf_thres
        self._refresh_model_info()

    def update_nms(self, value):
        self.nms_thres = max(0.10, min(0.95, value / 100.0))
        self.nms_label.setText(f'NMS IoU  {self.nms_thres:.2f}')
        if self.detector is not None:
            self.detector.nms_thres = self.nms_thres
        self._refresh_model_info()

    # ---------- 总开关 ----------
    def start_aim(self):
        if self.detector is None:
            QMessageBox.warning(self, '无法开始', 'ONNX 模型未加载，请先选择模型文件。')
            return
        self.aim_running = True
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        short = self._hotkey_short()
        self.status_changed.emit(f'总开关：开启  |  {short}识别：等待{short}')

    def stop_aim(self):
        self.aim_running = False
        self.recognition_enabled = False
        self.locked_target = None
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        short = self._hotkey_short()
        self.status_changed.emit(f'总开关：关闭  |  {short}识别：关闭')
        if self.floating.isVisible():
            self.floating.set_status_text('已停止')

    # ---------- 悬浮窗 ----------
    def toggle_floating(self):
        if self.floating.isVisible():
            self.floating.hide()
        else:
            self.floating.show()
            self.floating.raise_()
            self.floating.apply_capture_protection()

    def _on_floating_closed(self):
        pass

    def _on_floating_frame(self, img):
        if hasattr(self, 'floating') and self.floating.isVisible():
            self.floating.set_image(img)

    # ---------- 检测线程 ----------
    def detect_thread_func(self):
        try:
            anti = AntiDetection()
            anti.hide_thread_from_debugger()
        except Exception:
            pass

        print('Detection thread started')
        err_count = 0
        err_warned = False

        while not self.stop_event.is_set():
            if not self.aim_running:
                time.sleep(0.01)
                continue
            if self.detector is None:
                time.sleep(0.1)
                continue
            try:
                # 每帧读取最新的截屏尺寸（线程安全：int赋值是原子的）
                w = self.win_size_w
                h = self.win_size_h

                cap_x = self.screen_w // 2 - w // 2
                cap_y = self.screen_h // 2 - h // 2
                frame = capture_specify_area(cap_x, cap_y, cap_x + w, cap_y + h)
                if frame is None:
                    frame = np.zeros((h, w, 3), dtype=np.uint8)

                draw_frame = frame.copy()
                det_count = 0

                if self.recognition_enabled:
                    detections = []
                    try:
                        detections = self.detector.detect(frame)
                        err_count = 0
                        err_warned = False
                    except Exception as e:
                        err_count += 1
                        if err_count <= 3:
                            print(f"Inference error: {e}")
                        elif not err_warned:
                            print("Inference error 持续出现，后续不再打印")
                            err_warned = True

                    # ===== 分类过滤 =====
                    if self.class_filter_enabled and detections:
                        detections = [d for d in detections if d["class_id"] == self.target_class_id]

                    det_count = len(detections)
                    chosen = None
                    if detections:
                        if self.locked_target is not None:
                            best_iou = 0
                            best_det = None
                            for det in detections:
                                iou = bbox_iou(self.locked_target["box"], det["box"])
                                if iou > best_iou:
                                    best_iou = iou
                                    best_det = det
                            if best_iou > 0.3:
                                self.locked_target = best_det
                                chosen = best_det
                            else:
                                self.locked_target = None

                        if self.locked_target is None:
                            def target_key(det):
                                x1, y1, x2, y2 = det["box"]
                                cx = (x1 + x2) / 2
                                cy = (y1 + y2) / 2
                                dist = math.hypot(cx - w / 2, cy - h / 2)
                                return (round(dist / 30.0), cx)

                            sorted_dets = sorted(detections, key=target_key)
                            self.locked_target = sorted_dets[0]
                            chosen = self.locked_target

                    if detections:
                        for det in detections:
                            x1, y1, x2, y2 = det["box"]
                            is_chosen = (chosen is not None and det is chosen)
                            color = (0, 255, 0) if is_chosen else (128, 128, 128)
                            cv2.rectangle(draw_frame, (x1, y1), (x2, y2), color, 2)
                            cid = det["class_id"]
                            cname = self.detector.class_names[cid] if cid < len(
                                self.detector.class_names) else str(cid)
                            cv2.putText(draw_frame, f"{cname} {det['score']:.2f}",
                                        (x1, max(12, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)

                    if chosen is not None:
                        x1, y1, x2, y2 = chosen["box"]
                        aim_x, aim_y, bbox_h = self.aim_system.calculate_head_position(x1, y1, x2, y2)
                        move_x, move_y = self.aim_system.calculate_move(aim_x, aim_y, w, h)
                        if move_x != 0 or move_y != 0:
                            self.smooth_mouse and self.smooth_mouse.smooth_move(move_x, move_y)
                        cx, cy = int((x1 + x2) / 2), int((y1 + y2) / 2)
                        cv2.circle(draw_frame, (cx, cy), 2, (255, 0, 0), -1)
                        cv2.circle(draw_frame, (int(aim_x), int(aim_y)), 3, (0, 255, 0), -1)
                else:
                    self.locked_target = None

                cv2.drawMarker(draw_frame, (w // 2, h // 2),
                               (255, 0, 0), cv2.MARKER_CROSS, 15, 1)
                status = "RUN" if self.recognition_enabled else "IDLE"
                hotkey_short = self._hotkey_short()
                filter_info = f" CLS:{self.target_class_id}" if self.class_filter_enabled else ""
                cv2.putText(draw_frame,
                            f"{status} OFF:{self.head_offset_pct:+d}% "
                            f"X:{self.x_speed:.1f} Y:{self.y_speed:.1f} ",
                            (5, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 255), 1)

                self._emit_frame(draw_frame, det_count)
                time.sleep(0.008)
            except Exception as e:
                print('检测错误：' + str(e))
                time.sleep(0.1)

        print('Detection thread exited')

    # ---------- 线程 -> UI ----------
    def _emit_frame(self, bgr_frame, det_count=0):
        try:
            rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
            h_, w_, ch = rgb.shape
            img = QImage(rgb.data, w_, h_, ch * w_, QImage.Format_RGB888).copy()
            img.det_count = det_count
            self.frame_ready.emit(img)
        except Exception:
            pass

    def _on_frame_ready(self, img):
        pix = QPixmap.fromImage(img).scaled(
            self.cv_view.width(), self.cv_view.height(),
            Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.cv_view.setPixmap(pix)

        now = time.time()
        self._frame_times.append(now)
        self._frame_times = [t for t in self._frame_times if now - t < 1.0]
        self.fps_label.setText(f"FPS: {len(self._frame_times)}")

        det_count = getattr(img, 'det_count', 0)
        self.det_count_label.setText(f"检测: {det_count}")

    def _on_status_changed(self, text):
        self.status_label.setText(text)
        parts = text.split('|')
        if len(parts) >= 1:
            self.title_bar.dot_main.set_color("#22C55E" if '开启' in parts[0] else "#EF4444")
        if len(parts) >= 2:
            if '开启' in parts[1]:
                self.title_bar.dot_rec.set_color("#22C55E")
            elif '等待' in parts[1]:
                self.title_bar.dot_rec.set_color("#F59E0B")
            else:
                self.title_bar.dot_rec.set_color("#EF4444")

    # ---------- 主线程定时器 ----------
    def on_tick(self):
        if self.aim_running:
            key_down = bool(ctypes.windll.user32.GetAsyncKeyState(self.aim_hotkey_vk) & 0x8000)
        else:
            key_down = False
        self.recognition_enabled = key_down

        short = self._hotkey_short()
        run = '开启' if self.aim_running else '关闭'
        if self.aim_running:
            if self.recognition_enabled:
                rec_text = f'{short}识别：开启'
            else:
                rec_text = f'{short}识别：等待{short}'
        else:
            rec_text = f'{short}识别：关闭'
        self.status_changed.emit(f'总开关：{run}  |  {rec_text}')

        if hasattr(self, 'visibility_label'):
            if self._window_visible:
                self.visibility_label.setText("👁 可见")
                self.visibility_label.setStyleSheet(
                    "color: #22C55E; font-size: 11px; font-weight: 600; background: transparent;")
            else:
                self.visibility_label.setText("🔒 隐藏")
                self.visibility_label.setStyleSheet(
                    "color: #EF4444; font-size: 11px; font-weight: 600; background: transparent;")

    # ---------- 键盘 ----------
    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key_F4:
            self.close()
        elif key == Qt.Key_PageUp:
            self.offset_slider.setValue(min(100, self.head_offset_pct + 1))
        elif key == Qt.Key_PageDown:
            self.offset_slider.setValue(max(-100, self.head_offset_pct - 1))
        elif key == Qt.Key_BracketLeft:
            self.conf_slider.setValue(max(5, self.conf_slider.value() - 1))
        elif key == Qt.Key_BracketRight:
            self.conf_slider.setValue(min(95, self.conf_slider.value() + 1))
        elif key == Qt.Key_Comma:
            self.nms_slider.setValue(max(10, self.nms_slider.value() - 1))
        elif key == Qt.Key_Period:
            self.nms_slider.setValue(min(95, self.nms_slider.value() + 1))
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self._cleanup_and_exit()
        super().closeEvent(event)


if __name__ == '__main__':
    AntiDetection.randomize_process_name()
    AntiDetection.clear_console_title()

    app = QApplication(sys.argv)
    app.setStyleSheet(GLOBAL_STYLESHEET)

    font = QFont("Segoe UI", 10)
    font.setStyleHint(QFont.SansSerif)
    app.setFont(font)

    window = AimAssistMainWindow()

    tick_timer = QTimer()
    tick_timer.timeout.connect(window.on_tick)
    tick_timer.start(5)

    window.show()
    sys.exit(app.exec())