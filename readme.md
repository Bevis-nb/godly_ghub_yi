## 新增功能说明

### 🛡️ 防检测机制 (`AntiDetection` 类)

| 功能 | 说明 |
|------|------|
| **反截屏保护** | `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)` — 窗口内容无法被 OBS/截图工具捕获 |
| **任务栏隐藏** | 设置 `WS_EX_TOOLWINDOW` 样式，窗口不在任务栏和 Alt+Tab 中显示 |
| **窗口标题伪装** | 系统层面窗口标题随机伪装为 "Runtime Broker"、"Desktop Window Manager" 等系统进程名 |
| **进程名伪装** | `sys.argv[0]` 修改为 `svchost.exe` 等系统进程名 |
| **控制台标题清除** | 控制台窗口标题改为 "Windows Command Processor" |
| **线程隐藏** | `NtSetInformationThread(ThreadHideFromDebugger)` 隐藏所有线程，防止调试器附加 |
| **线程名伪装** | 检测线程命名为 `SvcWorker` |

### ⌨️ 全局热键 (`GlobalHotkeyListener`)

| 按键 | 功能 |
|------|------|
| **Insert** | 切换窗口显示/隐藏（窗口隐藏后程序继续运行） |
| **End** | 安全退出整个程序（清理所有资源） |

- 使用 **低级键盘钩子** (`WH_KEYBOARD_LL`)，即使窗口隐藏/失焦也能响应
- 通过 Qt 信号确保线程安全（钩子回调 → 信号 → 主线程槽函数）

---

### 🖱 鼠标驱动可选：罗技 G HUB / 易键鼠

四个界面脚本（`ghub_aim_ui_color.py`、`ghub_aim_ui_onnx.py`、`ghub_aim_ui_color_protect.py`、`ghub_aim_ui_onnx_protect.py`）的「瞄准控制」面板中都新增了 **鼠标驱动** 下拉框：

| 选项 | 底层实现 | 说明 |
|------|----------|------|
| 罗技鼠标驱动 (G HUB) | `driver/English_typemod.py` → `KMLJ` (`km_lj.dll`) | 需要安装 G HUB / LGS 与罗技键鼠驱动 |
| 易键鼠 (msdk) | `driver/mouse.py`（鼠标）+ `driver/keyword.py`（键盘）+ `driver/common.py` (`msdk64.dll`) | 需要插入易键鼠硬件盒子 |

- 统一封装在 `driver/mouse_backend.py`：`create_mouse_driver()` 工厂，两者对外接口一致（`MoveR / MoveTo / LeftDown / LeftUp / RightDown / RightUp / LeftClick / RightClick / GetCursorPos / release / close`），`SmoothMouse` 无需感知底层驱动。
- 切换下拉框会 **立即重建驱动实例**，无需重启程序；罗技初始化失败或未插易键鼠盒子时会在弹窗和指示条上提示，且不会影响另一路的使用。
- 选择结果写入 `driver/aim_assist_config.ini` 的 `[settings] mouse_driver`（`logitech` / `yijianshu`），下次启动自动沿用。
- 程序退出（关闭窗口 / End 安全退出）时会自动松开按键并关闭易键鼠端口。
