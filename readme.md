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