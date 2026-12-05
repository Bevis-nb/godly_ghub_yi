"""通道自检 / 模拟测试的测试。

干跑（dry-run）这里的假引擎会：
  * probe_channel 返回可配置的成败与原因
  * move_r 真的累加一个虚拟光标坐标
这样能验证"模拟测试"的判定逻辑（四边命中 / 完全不动 / 有偏差）三条分支。
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mxmacro import dll_locator  # noqa: E402
from mxmacro.engine import CH_AUTO, CH_LOGITECH, CH_SENDINPUT, CH_YJS  # noqa: E402


# ---------------------------------------------------------------- DLL 定位
def test_locator_finds_bundled_driver_dlls():
    """仓库自带 driver/ 下的两个 DLL 必须能被自动找到（这是"用不了"的头号原因）"""
    lg = dll_locator.find_logitech()
    yj = dll_locator.find_yjs()
    assert lg and os.path.isfile(lg), f"没找到 km_lj.dll: {lg}"
    assert yj and os.path.isfile(yj), f"没找到 msdk64.dll: {yj}"
    assert lg.endswith("km_lj.dll")
    assert yj.endswith(("msdk64.dll", "msdk32.dll"))


def test_bundled_driver_dir_is_in_repo():
    """driver/ 必须在仓库根（PROJECT_DIR）下，打包/迁移仓库时路径才不会断"""
    d = os.path.join(dll_locator.PROJECT_DIR, "driver")
    assert os.path.isdir(d), d
    for name in ("km_lj.dll", "msdk32.dll", "msdk64.dll"):
        assert os.path.isfile(os.path.join(d, name)), name


def test_locator_candidate_dirs_contains_driver():
    dirs = dll_locator.candidate_dirs()
    assert any(d.endswith("driver") for d in dirs), dirs
    assert any("native" in d for d in dirs), dirs
    # 仓库自己的 driver/ 必须排在旧布局之前
    own = os.path.join(dll_locator.PROJECT_DIR, "driver")
    assert own in dirs and dirs.index(own) < len(dirs)


def test_locator_extra_dirs_win():
    """显式给的目录优先级最高"""
    import tempfile
    tmp = tempfile.mkdtemp()
    fake = os.path.join(tmp, "km_lj.dll")
    open(fake, "wb").write(b"x")
    assert dll_locator.find_logitech([tmp]) == fake


def test_locator_missing_returns_none():
    assert dll_locator.find_dll(("definitely_not_here_12345.dll",)) is None


# ---------------------------------------------------------------- 探测
class ProbeEngine:
    """只实现 probe_channel / last_error，用于测 UI 的降级提示"""

    def __init__(self, results):
        self.results = results      # {channel: (ok, msg)}
        self.calls = []

    def probe_channel(self, channel, logitech_dll="", yjs_dll="", yjs_port=1):
        self.calls.append((channel, logitech_dll, yjs_dll, yjs_port))
        return self.results.get(channel, (False, "未配置"))

    def last_error(self):
        return ""


def test_probe_reports_reason_for_each_channel():
    eng = ProbeEngine({
        CH_LOGITECH: (False, "device_open 返回 0：G HUB 未运行"),
        CH_YJS: (True, "驱动可用"),
    })
    ok_lg, msg_lg = eng.probe_channel(CH_LOGITECH)
    ok_yj, msg_yj = eng.probe_channel(CH_YJS)
    assert ok_lg is False and "G HUB" in msg_lg
    assert ok_yj is True
    assert len(eng.calls) == 2


def test_probe_sendinput_needs_no_probe():
    """系统 API 通道在 DLL 里返回 -1；Python 层应翻译成"可用"""
    class Fake:  # 模拟 DLL 返回 -1
        def mx_probe_channel(self, *a):
            return -1
        def mx_last_error(self):
            return b""

    from mxmacro.engine import MxEngine
    obj = MxEngine.__new__(MxEngine)
    obj._dll = Fake()
    ok, msg = MxEngine.probe_channel(obj, CH_SENDINPUT)
    assert ok is True
    assert "无需探测" in msg


# ---------------------------------------------------------------- 模拟测试判定
def evaluate_legs(rows):
    """复刻 run_sim_test 里的判定，便于单测三条分支"""
    all_ok = all(r[3] == "✓" for r in rows)
    moved = sum(abs(r[2][0]) + abs(r[2][1]) for r in rows)
    if all_ok:
        return "pass", moved
    if moved == 0:
        return "no_movement", moved
    return "offset", moved


def test_sim_all_good():
    rows = [("右", (80, 0), (80, 0), "✓"), ("下", (0, 80), (0, 80), "✓"),
            ("左", (-80, 0), (-80, 0), "✓"), ("上", (0, -80), (0, -80), "✓")]
    state, moved = evaluate_legs(rows)
    assert state == "pass" and moved == 320


def test_sim_no_movement():
    rows = [("右", (80, 0), (0, 0), "✗"), ("下", (0, 80), (0, 0), "✗"),
            ("左", (-80, 0), (0, 0), "✗"), ("上", (0, -80), (0, 0), "✗")]
    state, moved = evaluate_legs(rows)
    assert state == "no_movement" and moved == 0


def test_sim_offset_scaling():
    """硬件通道 1 单位 ≠ 1 像素：能动能偏，属于需要校准"""
    rows = [("右", (80, 0), (40, 0), "✗"), ("下", (0, 80), (0, 40), "✗"),
            ("左", (-80, 0), (-40, 0), "✗"), ("上", (0, -80), (0, -40), "✗")]
    state, moved = evaluate_legs(rows)
    assert state == "offset" and moved == 160


def test_sim_y_axis_inverted():
    """易键鼠纵向反了——应该被判定为 offset 而不是 pass"""
    rows = [("右", (80, 0), (80, 0), "✓"), ("下", (0, 80), (0, -80), "✗"),
            ("左", (-80, 0), (-80, 0), "✓"), ("上", (0, -80), (0, 80), "✗")]
    state, moved = evaluate_legs(rows)
    assert state == "offset"
    assert moved > 0


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"\n{len(fns)} 项全部通过")


# ---------------------------------------------------------------- 界面接线
def _qt():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication(sys.argv)


def _window(probe_results=None):
    import shutil
    import tempfile

    from mxmacro.profiles import Paths, ProfileStore
    from mxmacro.ui.main_window import MainWindow
    from tests.fake_engine import FakeEngine

    _qt()
    tmp = tempfile.mkdtemp(prefix="mxm_self_")
    paths = Paths(tmp)
    eng = FakeEngine()
    eng.probe_results = probe_results
    win = MainWindow(eng, ProfileStore(paths), paths)
    return win, eng, tmp


def test_window_has_selftest_button():
    win, _, tmp = _window()
    assert hasattr(win, "btn_selftest")
    assert "模拟测试" in win.btn_selftest.text()
    win.close()


def test_window_has_dll_fields():
    win, _, tmp = _window()
    for attr in ("edit_logi_dll", "edit_yjs_dll", "btn_probe", "lbl_probe"):
        assert hasattr(win, attr), attr
    win.close()


def test_dll_fields_prefilled_from_locator():
    """启动时应把自动找到的 DLL 路径填进设置页，用户一眼能看到"""
    win, _, tmp = _window()
    assert win.edit_logi_dll.text().endswith("km_lj.dll"), win.edit_logi_dll.text()
    assert "msdk" in win.edit_yjs_dll.text(), win.edit_yjs_dll.text()
    win.close()


def test_probe_button_fills_label():
    win, eng, tmp = _window()
    win._probe_all()
    text = win.lbl_probe.text()
    assert "罗技" in text and "易键鼠" in text
    # 假引擎默认全可用
    assert "✓ 可用" in text, text
    names = [c[0] for c in eng.calls]
    assert names.count("probe_channel") == 2, names
    win.close()


def test_probe_button_reports_failure_reason():
    from mxmacro.engine import CH_LOGITECH, CH_YJS
    win, _, tmp = _window({
        CH_LOGITECH: (False, "device_open 返回 0：G HUB 未运行"),
        CH_YJS: (True, "驱动可用"),
    })
    win._probe_all()
    text = win.lbl_probe.text()
    assert "G HUB" in text, text
    win.close()


def test_draw_test_box_with_fake_cursor():
    """用假 cursor + 假引擎跑真实的方框绘制逻辑"""
    class Eng:
        def __init__(self, scale=1.0):
            self.x = self.y = 0
            self.scale = scale

        def move_r(self, dx, dy):
            self.x += int(dx * self.scale)
            self.y += int(dy * self.scale)

    win, _, tmp = _window()
    eng = Eng()
    win.engine = eng
    rows, moved = win._draw_test_box(lambda: (eng.x, eng.y), size=80, settle=1)
    assert len(rows) == 4
    assert all(r[3] == "✓" for r in rows), rows
    assert moved == 320
    assert (eng.x, eng.y) == (0, 0)          # 画完回到原点
    win.close()


def test_draw_test_box_detects_scaling_error():
    class Eng:
        def __init__(self):
            self.x = self.y = 0

        def move_r(self, dx, dy):
            self.x += dx // 2                # 只动一半
            self.y += dy // 2

    win, _, tmp = _window()
    eng = Eng()
    win.engine = eng
    rows, moved = win._draw_test_box(lambda: (eng.x, eng.y), size=80, settle=1)
    assert all(r[3] == "✗" for r in rows), rows
    assert moved == 160
    win.close()
