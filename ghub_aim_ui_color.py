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
import threading
import configparser
from collections import deque

from driver.English_typemod import KMLJ
from driver.mouse_backend import (
    MOUSE_DRIVER_OPTIONS, MOUSE_DRIVER_LABELS, DEFAULT_MOUSE_DRIVER,
    create_mouse_driver, load_mouse_driver_setting, save_mouse_driver_setting,
)
from driver.dx_cv import CV, capture_specify_area


# ===================== 热键映射表 =====================
AIM_HOTKEY_OPTIONS = {
    "鼠标右键": 0x02,   # VK_RBUTTON
    "鼠标左键": 0x01,   # VK_LBUTTON
    "鼠标侧键1 (后退)": 0x05,  # VK_XBUTTON1
    "鼠标侧键2 (前进)": 0x06,  # VK_XBUTTON2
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
    left: 12px;
    padding: 2px 8px;
    background-color: #313244;
    border-radius: 4px;
    color: #89b4fa;
}
QLabel {
    color: #cdd6f4;
    background: transparent;
}
QPushButton {
    background-color: #45475a;
    color: #cdd6f4;
    border: none;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: bold;
    font-size: 13px;
}
QPushButton:hover {
    background-color: #585b70;
}
QPushButton:pressed {
    background-color: #6c7086;
}
QPushButton:disabled {
    background-color: #313244;
    color: #585b70;
}
QSlider::groove:horizontal {
    border: none;
    height: 6px;
    background: #313244;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #89b4fa;
    border: 2px solid #89b4fa;
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 9px;
}
QSlider::handle:horizontal:hover {
    background: #74a0e8;
    border-color: #74a0e8;
}
QSlider::sub-page:horizontal {
    background: #89b4fa;
    border-radius: 3px;
}
QDialog {
    background-color: #1e1e2e;
    border: 1px solid #45475a;
}
QSizeGrip {
    background: transparent;
    width: 12px;
    height: 12px;
}
QComboBox {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: bold;
    min-height: 26px;
}
QComboBox:hover {
    border-color: #89b4fa;
    background-color: #3b3d54;
}
QComboBox:focus {
    border-color: #89b4fa;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 28px;
    border-left: 1px solid #45475a;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
    background: #45475a;
}
QComboBox::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #cdd6f4;
    margin-right: 6px;
}
QComboBox QAbstractItemView {
    background-color: #313244;
    color: #cdd6f4;
    border: 1px solid #45475a;
    border-radius: 4px;
    selection-background-color: #89b4fa;
    selection-color: #11111b;
    padding: 4px;
    outline: none;
}
QComboBox QAbstractItemView::item {
    padding: 6px 10px;
    border-radius: 4px;
    min-height: 24px;
}
QComboBox QAbstractItemView::item:hover {
    background-color: #45475a;
}
QComboBox QAbstractItemView::item:selected {
    background-color: #89b4fa;
    color: #11111b;
}
"""

# ===== 特殊按钮样式（内联使用，避免优先级冲突） =====
START_BTN_STYLE = """
    QPushButton {
        background-color: #a6e3a1;
        color: #11111b;
        border: none;
        border-radius: 6px;
        padding: 6px 14px;
        font-weight: bold;
        font-size: 14px;
    }
    QPushButton:hover {
        background-color: #94d989;
        color: #11111b;
    }
    QPushButton:pressed {
        background-color: #7cc97a;
        color: #11111b;
    }
    QPushButton:disabled {
        background-color: #313244;
        color: #585b70;
    }
"""

STOP_BTN_STYLE = """
    QPushButton {
        background-color: #f38ba8;
        color: #11111b;
        border: none;
        border-radius: 6px;
        padding: 6px 14px;
        font-weight: bold;
        font-size: 14px;
    }
    QPushButton:hover {
        background-color: #eb6f90;
        color: #11111b;
    }
    QPushButton:pressed {
        background-color: #d9567a;
        color: #11111b;
    }
    QPushButton:disabled {
        background-color: #313244;
        color: #585b70;
    }
"""

COLOR_BTN_STYLE = """
    QPushButton {
        background-color: #89b4fa;
        color: #11111b;
        border: none;
        border-radius: 6px;
        padding: 6px 14px;
        font-weight: bold;
        font-size: 13px;
    }
    QPushButton:hover {
        background-color: #74a0e8;
        color: #11111b;
    }
    QPushButton:pressed {
        background-color: #5b8ad4;
        color: #11111b;
    }
"""

FLOAT_BTN_STYLE = """
    QPushButton {
        background-color: #cba6f7;
        color: #11111b;
        border: none;
        border-radius: 6px;
        padding: 6px 14px;
        font-weight: bold;
        font-size: 13px;
    }
    QPushButton:hover {
        background-color: #b592e5;
        color: #11111b;
    }
    QPushButton:pressed {
        background-color: #a07ed3;
        color: #11111b;
    }
"""

CONFIRM_BTN_STYLE = """
    QPushButton {
        background-color: #a6e3a1;
        color: #11111b;
        border: none;
        border-radius: 6px;
        padding: 6px 14px;
        font-weight: bold;
        font-size: 13px;
    }
    QPushButton:hover {
        background-color: #94d989;
        color: #11111b;
    }
"""

CANCEL_BTN_STYLE = """
    QPushButton {
        background-color: #f38ba8;
        color: #11111b;
        border: none;
        border-radius: 6px;
        padding: 6px 14px;
        font-weight: bold;
        font-size: 13px;
    }
    QPushButton:hover {
        background-color: #eb6f90;
        color: #11111b;
    }
"""


# ===================== 自定义标题栏 =====================
class CustomTitleBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(38)
        self._parent = parent
        self._drag_pos = None
        self._is_dragging = False
        self.setStyleSheet("background: #181825; border-bottom: 1px solid #313244;")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 4, 0)
        layout.setSpacing(0)

        dot = QLabel("●")
        dot.setStyleSheet("color: #89b4fa; font-size: 16px; background: transparent;")
        layout.addWidget(dot)
        layout.addSpacing(6)

        self.title_label = QLabel("AIM ASSIST (DX_CV版本)")
        self.title_label.setStyleSheet(
            "color: #cdd6f4; font-size: 13px; font-weight: bold; background: transparent;"
        )
        layout.addWidget(self.title_label)
        layout.addStretch()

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

        self.btn_min = QPushButton("─")
        self.btn_min.setFixedSize(36, 28)
        self.btn_min.setStyleSheet(self._btn_style("#45475a", "#585b70", "#f9e2af"))
        self.btn_min.clicked.connect(self._minimize)
        layout.addWidget(self.btn_min)

        self.btn_max = QPushButton("□")
        self.btn_max.setFixedSize(36, 28)
        self.btn_max.setStyleSheet(self._btn_style("#45475a", "#585b70", "#a6e3a1"))
        self.btn_max.clicked.connect(self._toggle_maximize)
        layout.addWidget(self.btn_max)

        self.btn_close = QPushButton("✕")
        self.btn_close.setFixedSize(36, 28)
        self.btn_close.setStyleSheet(self._btn_style("#45475a", "#f38ba8", "#f38ba8"))
        self.btn_close.clicked.connect(self._close)
        layout.addWidget(self.btn_close)

    @staticmethod
    def _btn_style(bg, hover_bg, text_color):
        return (
            f"QPushButton {{ background: {bg}; color: {text_color}; border: none;"
            f"  border-radius: 4px; font-size: 14px; font-weight: bold; }}"
            f"QPushButton:hover {{ background: {hover_bg}; color: #11111b; }}"
            f"QPushButton:pressed {{ background: #6c7086; }}"
        )

    def update_fps(self, fps_value):
        color = "#a6e3a1" if fps_value >= 60 else "#f9e2af" if fps_value >= 30 else "#f38ba8"
        self.fps_label.setText(f"FPS: {fps_value:.0f}")
        self.fps_label.setStyleSheet(
            f"color: {color}; font-size: 11px; font-weight: bold;"
            "background: #252537; border: 1px solid #45475a;"
            "border-radius: 4px; padding: 2px 8px; margin-right: 8px;"
        )

    def update_max_btn(self):
        self.btn_max.setText("❐" if self._parent and self._parent.isMaximized() else "□")

    def _minimize(self):
        if self._parent:
            self._parent.showMinimized()

    def _toggle_maximize(self):
        if self._parent:
            if self._parent.isMaximized():
                self._parent.showNormal()
            else:
                self._parent.showMaximized()
            self.update_max_btn()

    def _close(self):
        if self._parent:
            self._parent.close()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self._parent.frameGeometry().topLeft()
            self._is_dragging = True
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._is_dragging and self._drag_pos is not None and (event.buttons() & Qt.LeftButton):
            if self._parent.isMaximized():
                self._parent.showNormal()
                self.update_max_btn()
                geo = self._parent.geometry()
                self._drag_pos = QPoint(geo.width() // 2, 18)
            self._parent.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._is_dragging = False
        self._drag_pos = None

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._toggle_maximize()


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
        if sleep_time_us <= 0:
            return
        freq = self._freq.value
        if freq <= 0:
            return
        start = ctypes.c_int64()
        end = ctypes.c_int64()
        self._kernel32.QueryPerformanceCounter(ctypes.byref(start))
        target_ticks = int(freq * sleep_time_us / 1e6)
        while True:
            if self.stop_event is not None and self.stop_event.is_set():
                return
            self._kernel32.QueryPerformanceCounter(ctypes.byref(end))
            if end.value - start.value >= target_ticks:
                return

    def smooth_move(self, x, y):
        if (x == 0 and y == 0) or (self.stop_event is not None and self.stop_event.is_set()):
            return
        distance = math.sqrt(x ** 2 + y ** 2)
        steps = int(min(max(distance / self.scale_factor, self.min_steps), self.max_steps))
        if steps <= 0:
            steps = 1
        error_x, error_y = 0.0, 0.0
        step_x_float = x / steps
        step_y_float = y / steps
        for _ in range(steps):
            if self.stop_event is not None and self.stop_event.is_set():
                return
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
            sx = self.smoothed_center[0] * (1 - a) + cx * a
            sy = self.smoothed_center[1] * (1 - a) + cy * a
            self.smoothed_center = (sx, sy)
        self.last_valid_center = (self.smoothed_center[0], self.smoothed_center[1])
        return self.smoothed_center

    def calculate_head_position(self, top_loc, bottom_loc):
        bbox_h = abs(bottom_loc[1] - top_loc[1])
        center_x = (top_loc[0] + bottom_loc[0]) / 2
        center_y = (top_loc[1] + bottom_loc[1]) / 2
        filtered = self.filter_center(center_x, center_y)
        if filtered is None:
            return None
        cx, cy = filtered
        offset_pixels = bbox_h * (abs(self.head_offset_pct) / 100)
        head_y = cy - (offset_pixels * np.sign(self.head_offset_pct))
        head_x = cx
        return head_x, head_y, bbox_h

    def calculate_move(self, aim_x, aim_y, win_w, win_h):
        move_x = (aim_x - win_w / 2) * self.x_speed
        move_y = (aim_y - win_h / 2) * self.y_speed
        max_distance = 40
        distance = math.sqrt(move_x ** 2 + move_y ** 2)
        if distance > max_distance:
            scale = max_distance / distance
            move_x *= scale
            move_y *= scale
        if abs(move_x) < self.dead_zone:
            move_x = 0
        if abs(move_y) < self.dead_zone:
            move_y = 0
        return move_x, move_y


# ===================== FPS 计数器 =====================
class FPSCounter:
    def __init__(self, window_size=60):
        self._timestamps = deque(maxlen=window_size)

    def tick(self):
        self._timestamps.append(time.perf_counter())

    def get_fps(self):
        if len(self._timestamps) < 2:
            return 0.0
        dt = self._timestamps[-1] - self._timestamps[0]
        if dt <= 0:
            return 0.0
        return (len(self._timestamps) - 1) / dt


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

        tol_layout = QHBoxLayout()
        tl = QLabel("容差")
        tl.setMinimumWidth(40)
        tol_layout.addWidget(tl)
        self.tol_slider = QSlider(Qt.Horizontal)
        self.tol_slider.setRange(0, 255)
        self.tol_slider.setValue(self.tolerance)
        self.tol_label = QLabel(f"{self.tolerance}")
        self.tol_label.setMinimumWidth(36)
        self.tol_label.setAlignment(Qt.AlignCenter)
        self.tol_slider.valueChanged.connect(self._on_tol_changed)
        tol_layout.addWidget(self.tol_slider)
        tol_layout.addWidget(self.tol_label)
        layout.addLayout(tol_layout)

        self.preview_label = QLabel("ps: " + self.build_ps())
        self.preview_label.setStyleSheet("color: #a6adc8; font-size: 11px; padding: 4px;")
        layout.addWidget(self.preview_label)

        btn_layout = QHBoxLayout()
        ok = QPushButton("✓  确定")
        ok.setMinimumHeight(32)
        ok.setStyleSheet(CONFIRM_BTN_STYLE)
        ok.clicked.connect(self.accept)
        cancel = QPushButton("✗  取消")
        cancel.setMinimumHeight(32)
        cancel.setStyleSheet(CANCEL_BTN_STYLE)
        cancel.clicked.connect(self.reject)
        btn_layout.addWidget(ok)
        btn_layout.addWidget(cancel)
        layout.addLayout(btn_layout)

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

    def _on_tol_changed(self, v):
        self.tolerance = v
        self.tol_label.setText(str(v))
        self.preview_label.setText("ps: " + self.build_ps())

    def build_ps(self):
        hex_color = self.current_color.name().lstrip('#').upper()
        tol = max(0, min(255, self.tolerance))
        tol_hex = f"{tol:02X}{tol:02X}{tol:02X}"
        return f"{hex_color}-{tol_hex}"


# ===================== 悬浮实时预览窗 =====================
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
        layout.setSpacing(0)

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
        size = int(self._base_size * self._scale)
        pix = QPixmap.fromImage(img).scaled(
            size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self.label.setPixmap(pix)

    def set_status_text(self, text: str):
        self.label.setPixmap(QPixmap())
        self.label.setText(text)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        elif event.button() == Qt.RightButton:
            self.close()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None

    def wheelEvent(self, event: QWheelEvent):
        delta = event.angleDelta().y()
        if delta > 0:
            self._scale = min(3.0, self._scale + 0.1)
        else:
            self._scale = max(0.5, self._scale - 0.1)
        new_size = int(self._base_size * self._scale)
        self.label.setMinimumSize(new_size, new_size)
        self.resize(new_size, new_size)
        event.accept()

    def closeEvent(self, event):
        self.closed.emit()
        super().closeEvent(event)


# ===================== 主窗口 =====================
class AimAssistMainWindow(QMainWindow):
    frame_ready = Signal(QImage)
    status_changed = Signal(str)
    fps_updated = Signal(float)

    RESIZE_MARGIN = 6

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setMinimumSize(1200, 830)

        # 加载 INI 配置文件中的预处理参数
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
        self.ps_string = self.build_ps_string()

        # ===== 热键设置 =====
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
        self.fps_counter = FPSCounter(window_size=60)

        self._resize_dir = None
        self._resize_start_pos = None
        self._resize_start_geo = None

        self.init_ui()
        self.init_mouse()
        self.init_detector()

        self.frame_ready.connect(self._on_frame_ready)
        self.status_changed.connect(self._on_status_changed)
        self.frame_ready.connect(self._on_floating_frame)
        self.fps_updated.connect(self._on_fps_updated)

        self.floating = FloatingPreview()
        self.floating.closed.connect(self._on_floating_closed)
        self.floating.move(20, 20)
        self.floating.hide()

        self.detect_thread = threading.Thread(target=self.detect_thread_func, daemon=True)
        self.detect_thread.start()

    def load_config(self):
        """读取外部预处理配置文件（饱和度、对比度、亮度）"""
        self.sat_scale = 2.1
        self.cont_scale = 1.1
        self.bright_offset = 2.0

        config_path = r"F:\Codex-project\val_ghub\driver\aim_assist_config.ini"
        
        if not os.path.exists(config_path):
            config_path = "driver/aim_assist_config.ini"

        if os.path.exists(config_path):
            try:
                config = configparser.ConfigParser()
                config.read(config_path, encoding='utf-8')
                if config.has_section('PREPROCESS'):
                    self.sat_scale = config.getfloat('PREPROCESS', 'saturation_scale', fallback=self.sat_scale)
                    self.cont_scale = config.getfloat('PREPROCESS', 'contrast_scale', fallback=self.cont_scale)
                    self.bright_offset = config.getfloat('PREPROCESS', 'brightness_offset', fallback=self.bright_offset)
                print(f"✅ 成功加载预处理配置: 饱和度={self.sat_scale}, 对比度={self.cont_scale}, 亮度={self.bright_offset}")
            except Exception as e:
                print(f"⚠️ 读取配置文件失败: {e}，将使用默认参数。")
        else:
            print("⚠️ 未找到 config.ini，使用默认预处理参数。")

    def preprocess_frame(self, bgr_img):
        """根据配置文件的参数对图像进行预处理增强"""
        if self.cont_scale != 1.0 or self.bright_offset != 0:
            bgr_img = cv2.convertScaleAbs(bgr_img, alpha=self.cont_scale, beta=self.bright_offset)
            
        if self.sat_scale != 1.0:
            hsv = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2HSV)
            h, s, v = cv2.split(hsv)
            s = np.clip(s.astype(np.float32) * self.sat_scale, 0, 255).astype(np.uint8)
            hsv = cv2.merge([h, s, v])
            bgr_img = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
            
        return bgr_img

    def build_ps_string(self):
        hex_color = self.target_color.name().lstrip('#').upper()
        tol = max(0, min(255, self.color_tolerance))
        tol_hex = f"{tol:02X}{tol:02X}{tol:02X}"
        return f"{hex_color}-{tol_hex}"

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
        # 释放旧驱动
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
                ('当前：' if ok else '失败：') +
                MOUSE_DRIVER_LABELS.get(name, name)
            )
            self.mouse_indicator.setStyleSheet(
                'font-weight: bold; color: %s; padding: 4px;'
                'background: #1e1e2e; border: 1px solid #45475a;'
                'border-radius: 4px; font-size: 11px;' % ('#89b4fa' if ok else '#f38ba8')
            )
        print(f'🖱 鼠标驱动已切换为：{text}')

    def init_detector(self):
        try:
            cap_x = self.screen_w // 2 - self.win_size_w // 2
            cap_y = self.screen_h // 2 - self.win_size_h // 2
            frame = capture_specify_area(
                cap_x, cap_y, cap_x + self.win_size_w, cap_y + self.win_size_h
            )
            if frame is not None:
                frame = self.preprocess_frame(frame)
                self.cv_detector = CV(img=frame, windowName='AimAssist')
        except Exception as e:
            print('init detector failed:', e)
            self.cv_detector = None

    def _get_hotkey_display_name(self):
        """返回当前热键的简短显示名"""
        short_names = {
            "鼠标右键": "右键",
            "鼠标左键": "左键",
            "鼠标侧键1 (后退)": "侧键1",
            "鼠标侧键2 (前进)": "侧键2",
        }
        return short_names.get(self.aim_hotkey_name, self.aim_hotkey_name)

    def init_ui(self):
        central = QWidget()
        central.setStyleSheet("background: #1e1e2e;")
        self.setCentralWidget(central)

        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(1, 1, 1, 1)
        root_layout.setSpacing(0)

        # ===== 自定义标题栏 =====
        self.title_bar = CustomTitleBar(self)
        root_layout.addWidget(self.title_bar)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("background: #313244; border: none;")
        sep.setFixedHeight(1)
        root_layout.addWidget(sep)

        # ===== 内容区 =====
        content = QWidget()
        content_layout = QHBoxLayout(content)
        content_layout.setSpacing(10)
        content_layout.setContentsMargins(12, 10, 12, 10)

        # ========== 左列 ==========
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setSpacing(6)
        left_layout.setContentsMargins(0, 0, 0, 0)

        # 状态
        status_group = QGroupBox('● 运行状态')
        status_lay = QVBoxLayout(status_group)
        status_lay.setContentsMargins(10, 10, 10, 10)
        self.status_label = QLabel('🔴 总开关：关闭 | 右键识别：关闭')
        self.status_label.setStyleSheet(
            'font-weight: bold; color: #f9e2af; padding: 6px;'
            'background: #1e1e2e; border-radius: 4px; font-size: 12px;'
        )
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setWordWrap(True)
        status_lay.addWidget(self.status_label)
        left_layout.addWidget(status_group)

        # 瞄准控制
        aim_group = QGroupBox('🎯 瞄准控制')
        aim_lay = QVBoxLayout(aim_group)
        aim_lay.setSpacing(6)
        aim_lay.setContentsMargins(10, 10, 10, 10)

        hint = QLabel('💡 点开始后持续截屏，按住热键识别+瞄准')
        hint.setStyleSheet('color: #a6adc8; font-size: 10px;')
        hint.setWordWrap(True)
        aim_lay.addWidget(hint)

        # ===== 热键选择 =====
        hotkey_lay = QHBoxLayout()
        hotkey_title = QLabel('🔑 瞄准热键：')
        hotkey_title.setMinimumWidth(80)
        hotkey_title.setStyleSheet("color: #cba6f7; font-weight: bold;")
        hotkey_lay.addWidget(hotkey_title)

        self.hotkey_combo = QComboBox()
        for name in AIM_HOTKEY_OPTIONS.keys():
            self.hotkey_combo.addItem(name)
        self.hotkey_combo.setCurrentText(self.aim_hotkey_name)
        self.hotkey_combo.currentTextChanged.connect(self._on_hotkey_changed)
        hotkey_lay.addWidget(self.hotkey_combo, stretch=1)
        aim_lay.addLayout(hotkey_lay)

        # ===== 鼠标驱动选择（罗技 / 易键鼠）=====
        mouse_lay = QHBoxLayout()
        mouse_title = QLabel('🖱 鼠标驱动：')
        mouse_title.setMinimumWidth(80)
        mouse_title.setStyleSheet("color: #89b4fa; font-weight: bold;")
        mouse_lay.addWidget(mouse_title)

        self.mouse_combo = QComboBox()
        for label in MOUSE_DRIVER_OPTIONS.keys():
            self.mouse_combo.addItem(label)
        self.mouse_combo.setCurrentText(
            MOUSE_DRIVER_LABELS.get(self.mouse_driver_name,
                                    MOUSE_DRIVER_LABELS[DEFAULT_MOUSE_DRIVER])
        )
        self.mouse_combo.currentTextChanged.connect(self._on_mouse_driver_changed)
        self._mouse_combo_ready = True
        mouse_lay.addWidget(self.mouse_combo, stretch=1)
        aim_lay.addLayout(mouse_lay)

        self.mouse_indicator = QLabel(
            '驱动：' + MOUSE_DRIVER_LABELS.get(self.mouse_driver_name,
                                              MOUSE_DRIVER_LABELS[DEFAULT_MOUSE_DRIVER])
        )
        self.mouse_indicator.setAlignment(Qt.AlignCenter)
        self.mouse_indicator.setStyleSheet(
            'font-weight: bold; color: #89b4fa; padding: 4px;'
            'background: #1e1e2e; border: 1px solid #45475a;'
            'border-radius: 4px; font-size: 11px;'
        )
        aim_lay.addWidget(self.mouse_indicator)

        # 当前热键指示
        self.hotkey_indicator = QLabel(f'当前：{self.aim_hotkey_name}')
        self.hotkey_indicator.setAlignment(Qt.AlignCenter)
        self.hotkey_indicator.setStyleSheet(
            'font-weight: bold; color: #cba6f7; padding: 4px;'
            'background: #1e1e2e; border: 1px solid #45475a; border-radius: 4px; font-size: 11px;'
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

        self.dir_label = QLabel('● 方向：CENTER')
        self.dir_label.setAlignment(Qt.AlignCenter)
        self.dir_label.setStyleSheet(
            'font-weight: bold; color: #a6e3a1; padding: 4px;'
            'background: #1e1e2e; border-radius: 4px;'
        )
        aim_lay.addWidget(self.dir_label)
        left_layout.addWidget(aim_group)

        # 识别区域控制（滑块动态调整FOV）
        area_group = QGroupBox('📐 识别区域 (FOV)')
        area_lay = QVBoxLayout(area_group)
        area_lay.setSpacing(6)
        area_lay.setContentsMargins(10, 10, 10, 10)

        wl = QHBoxLayout()
        self.w_label = QLabel(f'宽度 (X): {self.win_size_w}px')
        self.w_label.setMinimumWidth(80)
        self.w_label.setStyleSheet("color: #fab387; font-weight: bold;")
        self.w_slider = QSlider(Qt.Horizontal)
        self.w_slider.setRange(50, 600)
        self.w_slider.setValue(self.win_size_w)
        self.w_slider.valueChanged.connect(self.update_capture_w)
        wl.addWidget(self.w_label)
        wl.addWidget(self.w_slider)
        area_lay.addLayout(wl)

        hl = QHBoxLayout()
        self.h_label = QLabel(f'高度 (Y): {self.win_size_h}px')
        self.h_label.setMinimumWidth(80)
        self.h_label.setStyleSheet("color: #fab387; font-weight: bold;")
        self.h_slider = QSlider(Qt.Horizontal)
        self.h_slider.setRange(50, 600)
        self.h_slider.setValue(self.win_size_h)
        self.h_slider.valueChanged.connect(self.update_capture_h)
        hl.addWidget(self.h_label)
        hl.addWidget(self.h_slider)
        area_lay.addLayout(hl)
        left_layout.addWidget(area_group)

        # 鼠标速度
        speed_group = QGroupBox('🖱 鼠标速度')
        speed_lay = QVBoxLayout(speed_group)
        speed_lay.setSpacing(6)
        speed_lay.setContentsMargins(10, 10, 10, 10)

        xl = QHBoxLayout()
        self.x_speed_label = QLabel(f'X轴: {self.x_speed:.1f}x')
        self.x_speed_label.setMinimumWidth(72)
        self.x_speed_label.setStyleSheet("color: #89b4fa; font-weight: bold;")
        xl.addWidget(self.x_speed_label)
        self.x_speed_slider = QSlider(Qt.Horizontal)
        self.x_speed_slider.setRange(1, 50)
        self.x_speed_slider.setValue(int(self.x_speed * 10))
        self.x_speed_slider.valueChanged.connect(self.update_x_speed)
        xl.addWidget(self.x_speed_slider)
        speed_lay.addLayout(xl)

        yl = QHBoxLayout()
        self.y_speed_label = QLabel(f'Y轴: {self.y_speed:.1f}x')
        self.y_speed_label.setMinimumWidth(72)
        self.y_speed_label.setStyleSheet("color: #89b4fa; font-weight: bold;")
        yl.addWidget(self.y_speed_label)
        self.y_speed_slider = QSlider(Qt.Horizontal)
        self.y_speed_slider.setRange(1, 50)
        self.y_speed_slider.setValue(int(self.y_speed * 10))
        self.y_speed_slider.valueChanged.connect(self.update_y_speed)
        yl.addWidget(self.y_speed_slider)
        speed_lay.addLayout(yl)
        left_layout.addWidget(speed_group)

        # 颜色识别
        color_group = QGroupBox('🎨 颜色选取')
        color_lay = QVBoxLayout(color_group)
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
        left_layout.addWidget(color_group)

        left_layout.addStretch()

        # 控制按钮
        ctrl_group = QGroupBox('⚙ 控制')
        ctrl_lay = QHBoxLayout(ctrl_group)
        ctrl_lay.setSpacing(8)
        ctrl_lay.setContentsMargins(10, 10, 10, 10)

        self.start_btn = QPushButton('▶  开  始')
        self.start_btn.setMinimumHeight(38)
        self.start_btn.setStyleSheet(START_BTN_STYLE)
        self.start_btn.clicked.connect(self.start_aim)
        ctrl_lay.addWidget(self.start_btn)

        self.stop_btn = QPushButton('■  停  止')
        self.stop_btn.setMinimumHeight(38)
        self.stop_btn.setStyleSheet(STOP_BTN_STYLE)
        self.stop_btn.clicked.connect(self.stop_aim)
        self.stop_btn.setEnabled(False)
        ctrl_lay.addWidget(self.stop_btn)
        left_layout.addWidget(ctrl_group)

        # ========== 右列 ==========
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setSpacing(6)
        right_layout.setContentsMargins(0, 0, 0, 0)

        # CV 预览
        cv_group = QGroupBox('🎥 CV 实时监测 (已应用预处理)')
        cv_lay = QVBoxLayout(cv_group)
        cv_lay.setSpacing(6)
        cv_lay.setContentsMargins(10, 10, 10, 10)

        self.cv_view = QLabel('⏳ 等待检测...')
        self.cv_view.setMinimumSize(300, 300)
        self.cv_view.setAlignment(Qt.AlignCenter)
        self.cv_view.setStyleSheet(
            'border: 2px solid #45475a; background: #11111b; color: #a6e3a1;'
            'border-radius: 8px; font-size: 13px; font-weight: bold;'
        )
        cv_lay.addWidget(self.cv_view, stretch=1)

        # FPS 显示
        fps_bar = QHBoxLayout()
        self.fps_display = QLabel("🔄 FPS: --")
        self.fps_display.setAlignment(Qt.AlignCenter)
        self.fps_display.setFixedHeight(28)
        self.fps_display.setStyleSheet(
            "color: #a6e3a1; font-size: 13px; font-weight: bold;"
            "background: #1e1e2e; border: 1px solid #45475a;"
            "border-radius: 4px; padding: 2px 16px;"
        )
        fps_bar.addStretch()
        fps_bar.addWidget(self.fps_display)
        fps_bar.addStretch()
        cv_lay.addLayout(fps_bar)

        self.float_btn = QPushButton('🪟  打开/关闭 悬浮窗')
        self.float_btn.setMinimumHeight(32)
        self.float_btn.setStyleSheet(FLOAT_BTN_STYLE)
        self.float_btn.clicked.connect(self.toggle_floating)
        cv_lay.addWidget(self.float_btn)

        right_layout.addWidget(cv_group, stretch=1)

        # 快捷键
        help_group = QGroupBox('⌨ 快捷键')
        help_lay = QVBoxLayout(help_group)
        help_lay.setContentsMargins(10, 8, 10, 8)
        help_text = QLabel(
            "F4 → 退出  |  End → 偏移25%  |  PgUp/PgDn → 偏移±1%\n"
            "热键 → 按住启用  |  悬浮窗：左键拖/右键关/滚轮缩"
        )
        help_text.setStyleSheet(
            "color: #a6adc8; font-size: 10px; padding: 2px;"
            "background: #1e1e2e; border-radius: 4px;"
        )
        help_text.setWordWrap(True)
        help_lay.addWidget(help_text)
        right_layout.addWidget(help_group)

        # 组装左右
        content_layout.addWidget(left_widget, stretch=1)

        divider = QFrame()
        divider.setFrameShape(QFrame.VLine)
        divider.setStyleSheet("background: #45475a;")
        divider.setFixedWidth(1)
        content_layout.addWidget(divider)

        content_layout.addWidget(right_widget, stretch=1)

        root_layout.addWidget(content, stretch=1)

        # 底部
        bottom_bar = QHBoxLayout()
        bottom_bar.setContentsMargins(8, 0, 2, 2)
        ver_label = QLabel("v1.0  |  Color Vision Aim Assist")
        ver_label.setStyleSheet("color: #585b70; font-size: 10px;")
        bottom_bar.addWidget(ver_label)
        bottom_bar.addStretch()
        grip = QSizeGrip(self)
        grip.setFixedSize(14, 14)
        grip.setStyleSheet("background: transparent;")
        bottom_bar.addWidget(grip, alignment=Qt.AlignBottom | Qt.AlignRight)
        root_layout.addLayout(bottom_bar)

        self.resize(1200, 830)

    # ---------- 热键切换 ----------
    def _on_hotkey_changed(self, text):
        if text in AIM_HOTKEY_OPTIONS:
            self.aim_hotkey_name = text
            self.aim_hotkey_vk = AIM_HOTKEY_OPTIONS[text]
            self.hotkey_indicator.setText(f'当前：{text}')
            print(f'🔑 瞄准热键已切换为：{text} (VK=0x{self.aim_hotkey_vk:02X})')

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
        dialog = ColorPickerDialog(self, self.target_color, self.color_tolerance)
        if dialog.exec() == QDialog.Accepted:
            self.target_color = dialog.current_color
            self.color_tolerance = dialog.tolerance
            self.ps_string = self.build_ps_string()
            self._refresh_color_label()
            print('颜色已更新:', self.ps_string)

    # ---------- UI 回调 ----------
    def update_offset(self, value):
        self.head_offset_pct = value
        self.aim_system.head_offset_pct = value
        self.offset_label.setText(f'偏移：{value:+d}%')
        if value > 0:
            self.dir_label.setText('⬆ 方向：UP')
            self.dir_label.setStyleSheet(
                'font-weight: bold; color: #a6e3a1; padding: 4px;'
                'background: #1e1e2e; border-radius: 4px;'
            )
        elif value < 0:
            self.dir_label.setText('⬇ 方向：DOWN')
            self.dir_label.setStyleSheet(
                'font-weight: bold; color: #f38ba8; padding: 4px;'
                'background: #1e1e2e; border-radius: 4px;'
            )
        else:
            self.dir_label.setText('● 方向：CENTER')
            self.dir_label.setStyleSheet(
                'font-weight: bold; color: #f9e2af; padding: 4px;'
                'background: #1e1e2e; border-radius: 4px;'
            )

    def update_capture_w(self, value):
        self.win_size_w = value
        self.w_label.setText(f'宽度 (X): {value}px')

    def update_capture_h(self, value):
        self.win_size_h = value
        self.h_label.setText(f'高度 (Y): {value}px')

    def update_x_speed(self, value):
        self.x_speed = max(0.1, min(5.0, value / 10.0))
        self.aim_system.set_x_speed(self.x_speed)
        self.x_speed_label.setText(f'X轴: {self.x_speed:.1f}x')

    def update_y_speed(self, value):
        self.y_speed = max(0.1, min(5.0, value / 10.0))
        self.aim_system.set_y_speed(self.y_speed)
        self.y_speed_label.setText(f'Y轴: {self.y_speed:.1f}x')

    # ---------- 总开关 ----------
    def start_aim(self):
        self.aim_running = True
        self.aim_system.reset_filter()
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        hotkey_short = self._get_hotkey_display_name()
        self.status_changed.emit(f'🟢 总开关：开启 | ⏸ 等待{hotkey_short}')

    def stop_aim(self):
        self.aim_running = False
        self.recognition_enabled = False
        self.aim_system.reset_filter()
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        hotkey_short = self._get_hotkey_display_name()
        self.status_changed.emit(f'🔴 总开关：关闭 | {hotkey_short}识别：关闭')
        if self.floating.isVisible():
            self.floating.set_status_text('已停止')

    # ---------- 悬浮窗 ----------
    def toggle_floating(self):
        if self.floating.isVisible():
            self.floating.hide()
        else:
            self.floating.show()
            self.floating.raise_()

    def _on_floating_closed(self):
        print('悬浮预览已关闭')

    def _on_floating_frame(self, img):
        if hasattr(self, 'floating') and self.floating.isVisible():
            self.floating.set_image(img)

    # ---------- 检测线程 ----------
    def detect_thread_func(self):
        print('Detection thread started')
        
        local_w, local_h = self.win_size_w, self.win_size_h
        last_frame = np.zeros((local_h, local_w, 3), dtype=np.uint8)
        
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
                curr_w, curr_h = self.win_size_w, self.win_size_h
                
                cap_x = self.screen_w // 2 - curr_w // 2
                cap_y = self.screen_h // 2 - curr_h // 2
                frame = capture_specify_area(
                    cap_x, cap_y, cap_x + curr_w, cap_y + curr_h
                )
                
                if frame is not None:
                    if frame.shape[0] != curr_h or frame.shape[1] != curr_w:
                        continue
                        
                    frame = self.preprocess_frame(frame)
                    last_frame = frame.copy()
                else:
                    if last_frame.shape[0] != curr_h or last_frame.shape[1] != curr_w:
                        last_frame = np.zeros((curr_h, curr_w, 3), dtype=np.uint8)
                    frame = last_frame

                draw_frame = frame.copy()

                if self.recognition_enabled:
                    self.cv_detector.img = frame
                    top_loc, bottom_loc = None, None
                    try:
                        self.cv_detector.RGB颜色选取(ps=self.ps_string)
                        top_loc, bottom_loc = self.cv_detector.寻找二值图白色区域_加合并(
                            min_area=0, h=curr_h, w=curr_w, merge_threshold=35
                        )
                    except Exception as e:
                        print(f'Detection error: {e}')

                    if top_loc is not None and bottom_loc is not None:
                        result = self.aim_system.calculate_head_position(top_loc, bottom_loc)
                        if result is not None:
                            aim_x, aim_y, bbox_h = result
                            move_x, move_y = self.aim_system.calculate_move(
                                aim_x, aim_y, curr_w, curr_h
                            )
                            if move_x != 0 or move_y != 0:
                                self.smooth_mouse and self.smooth_mouse.smooth_move(move_x, move_y)

                            tx, ty = int(top_loc[0]), int(top_loc[1])
                            bx, by = int(bottom_loc[0]), int(bottom_loc[1])
                            cv2.rectangle(draw_frame, (tx, ty), (bx, by), (0, 0, 255), 2)
                            cx_, cy_ = int((tx + bx) / 2), int((ty + by) / 2)
                            cv2.circle(draw_frame, (cx_, cy_), 2, (255, 0, 0), -1)
                            cv2.circle(draw_frame, (int(aim_x), int(aim_y)), 3, (0, 255, 0), -1)

                # FPS
                self.fps_counter.tick()
                fps_val = self.fps_counter.get_fps()

                cv2.drawMarker(
                    draw_frame,
                    (curr_w // 2, curr_h // 2),
                    (255, 0, 0), cv2.MARKER_CROSS, 15, 1
                )
                status = "RUN" if self.recognition_enabled else "IDLE"
                cv2.putText(
                    draw_frame,
                    f"{status}  FPS:{fps_val:.0f}  OFF:{self.head_offset_pct:+d}%",
                    (5, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 255), 1
                )
                cv2.putText(
                    draw_frame,
                    f"X:{self.x_speed:.1f} Y:{self.y_speed:.1f}",
                    (5, curr_h - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 255), 1
                )

                self._emit_frame(draw_frame)

                frame_count += 1
                if frame_count % 8 == 0:
                    self.fps_updated.emit(fps_val)

                err_count = 0
                time.sleep(0.008)
            except Exception as e:
                err_count += 1
                print('检测错误：' + str(e))
                if err_count > 50:
                    print('连续错误过多，线程退出')
                    break
                time.sleep(0.1)

        print('Detection thread exited')

    # ---------- 线程 -> UI ----------
    def _emit_frame(self, bgr_frame):
        try:
            rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb.shape
            img = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888).copy()
            self.frame_ready.emit(img)
        except Exception:
            pass

    def _on_frame_ready(self, img):
        pix = QPixmap.fromImage(img).scaled(
            self.cv_view.width(), self.cv_view.height(),
            Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        self.cv_view.setPixmap(pix)

    def _on_status_changed(self, text):
        self.status_label.setText(text)

    def _on_fps_updated(self, fps_val):
        self.title_bar.update_fps(fps_val)
        color = "#a6e3a1" if fps_val >= 60 else "#f9e2af" if fps_val >= 30 else "#f38ba8"
        self.fps_display.setText(f"🔄 FPS: {fps_val:.1f}")
        self.fps_display.setStyleSheet(
            f"color: {color}; font-size: 13px; font-weight: bold;"
            "background: #1e1e2e; border: 1px solid #45475a;"
            "border-radius: 4px; padding: 2px 16px;"
        )

    # ---------- 定时器（使用动态热键） ----------
    def on_tick(self):
        if self.aim_running:
            key_down = bool(ctypes.windll.user32.GetAsyncKeyState(self.aim_hotkey_vk) & 0x8000)
        else:
            key_down = False
        self.recognition_enabled = key_down

        hotkey_short = self._get_hotkey_display_name()
        if self.aim_running:
            if self.recognition_enabled:
                self.status_changed.emit(f'🟢 总开关：开启 | 🎯 正在识别 [{hotkey_short}]')
            else:
                self.status_changed.emit(f'🟢 总开关：开启 | ⏸ 等待{hotkey_short}')
        else:
            self.status_changed.emit(f'🔴 总开关：关闭 | {hotkey_short}识别：关闭')

    # ---------- 边缘缩放 ----------
    def _get_resize_direction(self, pos):
        m = self.RESIZE_MARGIN
        rect = self.rect()
        x, y = pos.x(), pos.y()
        w, h = rect.width(), rect.height()
        left = x < m
        right = x > w - m
        top = y < m
        bottom = y > h - m
        if top and left:     return Qt.TopLeftCorner
        if top and right:    return Qt.TopRightCorner
        if bottom and left:  return Qt.BottomLeftCorner
        if bottom and right: return Qt.BottomRightCorner
        if left:   return Qt.LeftEdge
        if right:  return Qt.RightEdge
        if top:    return Qt.TopEdge
        if bottom: return Qt.BottomEdge
        return None

    def _update_cursor(self, direction):
        cursor_map = {
            Qt.LeftEdge: Qt.SizeHorCursor,
            Qt.RightEdge: Qt.SizeHorCursor,
            Qt.TopEdge: Qt.SizeVerCursor,
            Qt.BottomEdge: Qt.SizeVerCursor,
            Qt.TopLeftCorner: Qt.SizeFDiagCursor,
            Qt.BottomRightCorner: Qt.SizeFDiagCursor,
            Qt.TopRightCorner: Qt.SizeBDiagCursor,
            Qt.BottomLeftCorner: Qt.SizeBDiagCursor,
        }
        if direction in cursor_map:
            self.setCursor(cursor_map[direction])
        else:
            self.unsetCursor()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton and not self.isMaximized():
            d = self._get_resize_direction(event.pos())
            if d is not None:
                self._resize_dir = d
                self._resize_start_pos = event.globalPosition().toPoint()
                self._resize_start_geo = self.geometry()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._resize_dir is not None and (event.buttons() & Qt.LeftButton):
            delta = event.globalPosition().toPoint() - self._resize_start_pos
            geo = self._resize_start_geo
            min_w = self.minimumWidth()
            min_h = self.minimumHeight()
            new_geo = geo.__class__(geo)
            d = self._resize_dir
            if d in (Qt.RightEdge, Qt.TopRightCorner, Qt.BottomRightCorner):
                new_geo.setRight(max(geo.left() + min_w, geo.right() + delta.x()))
            if d in (Qt.LeftEdge, Qt.TopLeftCorner, Qt.BottomLeftCorner):
                new_geo.setLeft(min(geo.right() - min_w, geo.left() + delta.x()))
            if d in (Qt.BottomEdge, Qt.BottomLeftCorner, Qt.BottomRightCorner):
                new_geo.setBottom(max(geo.top() + min_h, geo.bottom() + delta.y()))
            if d in (Qt.TopEdge, Qt.TopLeftCorner, Qt.TopRightCorner):
                new_geo.setTop(min(geo.bottom() - min_h, geo.top() + delta.y()))
            self.setGeometry(new_geo)
            event.accept()
            return
        if not self.isMaximized():
            d = self._get_resize_direction(event.pos())
            self._update_cursor(d)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        self._resize_dir = None
        self._resize_start_pos = None
        self._resize_start_geo = None
        self.unsetCursor()
        super().mouseReleaseEvent(event)

    # ---------- 键盘 ----------
    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key_F4:
            self.close()
        elif key == Qt.Key_End:
            self.offset_slider.setValue(25)
        elif key == Qt.Key_PageUp:
            self.offset_slider.setValue(min(100, self.head_offset_pct + 1))
        elif key == Qt.Key_PageDown:
            self.offset_slider.setValue(max(-100, self.head_offset_pct - 1))
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self.stop_event.set()
        try:
            if self.mouse_driver is not None and hasattr(self.mouse_driver, 'close'):
                self.mouse_driver.close()
        except Exception:
            pass
        try:
            if hasattr(self, 'floating'):
                self.floating.close()
        except Exception:
            pass
        try:
            if self.detect_thread.is_alive():
                self.detect_thread.join(timeout=1)
        except Exception:
            pass
        super().closeEvent(event)


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyleSheet(GLOBAL_QSS)

    window = AimAssistMainWindow()

    tick_timer = QTimer()
    tick_timer.timeout.connect(window.on_tick)
    tick_timer.start(5)

    window.show()
    sys.exit(app.exec())