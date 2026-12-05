"""定位硬件驱动 DLL。

「驱动都用不了」最常见的原因不是代码，而是 DLL 根本不在引擎能看到的地方：
  * 罗技的 km_lj.dll 在主仓库的 driver/ 下，不在 mxmacro/native/prebuilt/
  * 易键鼠的 msdk64.dll 同理
  * PATH 里没有它们所在目录时，LoadLibrary("km_lj.dll") 直接失败

这里按候选目录顺序找，并区分「找到」和「没找到」，把真实路径回填给引擎，
这样界面能显示 / 手动指定，日志里也能直接看到结论。
"""
from __future__ import annotations

import os
import sys

LOGITECH_NAMES = ("km_lj.dll",)
YJS_NAMES_64 = ("msdk64.dll",)
YJS_NAMES_32 = ("msdk32.dll",)

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(_PKG_DIR)                 # 仓库根（含 main.py 的目录）
NATIVE_PREBUILT = os.path.join(PROJECT_DIR, "native", "prebuilt")
REPO_ROOT = PROJECT_DIR                                 # 单仓库布局：包目录就是仓库根
# 兼容旧布局（mxmacro/ 曾经嵌在别的仓库里，驱动 DLL 放在上一级 driver/）
_PARENT_DIR = os.path.dirname(PROJECT_DIR)


def candidate_dirs() -> list[str]:
    """按优先级排列的搜索目录"""
    dirs = [
        NATIVE_PREBUILT,                                  # 打包时把驱动放这里最省事
        os.path.join(PROJECT_DIR, "native"),
        os.path.join(PROJECT_DIR, "driver"),
        os.path.join(REPO_ROOT, "driver"),                # 仓库根的 driver/
        os.path.join(REPO_ROOT, "gg"),
        os.path.join(_PARENT_DIR, "driver"),              # 旧布局：上一级仓库的 driver/
    ]
    # 当前工作目录 + 可执行文件目录（打包成 exe 时会用到）
    dirs.append(os.getcwd())
    if getattr(sys, "frozen", False):
        dirs.append(os.path.dirname(sys.executable))
    dirs.append(_PKG_DIR)

    # 去重并保持顺序
    seen, out = set(), []
    for d in dirs:
        d = os.path.abspath(d)
        if d not in seen and os.path.isdir(d):
            seen.add(d)
            out.append(d)
    return out


def find_dll(names: tuple[str, ...], extra_dirs: list[str] | None = None) -> str | None:
    """在候选目录里找第一个存在的 DLL，返回绝对路径"""
    for d in (extra_dirs or []) + candidate_dirs():
        for name in names:
            p = os.path.join(d, name)
            if os.path.isfile(p):
                return p
    return None


def find_logitech(extra_dirs: list[str] | None = None) -> str | None:
    return find_dll(LOGITECH_NAMES, extra_dirs)


def find_yjs(extra_dirs: list[str] | None = None) -> str | None:
    names = YJS_NAMES_64 if sys.maxsize > 2 ** 32 else YJS_NAMES_32
    found = find_dll(names, extra_dirs)
    if found:
        return found
    # 位数不匹配时也报出来，好让用户知道该换 32/64 位版本
    other = YJS_NAMES_32 if names is YJS_NAMES_64 else YJS_NAMES_64
    return find_dll(other, extra_dirs)


def describe_search() -> str:
    """给日志/界面的搜索路径说明"""
    return "\n".join(f"  - {d}" for d in candidate_dirs())
