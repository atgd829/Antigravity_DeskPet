"""Windows system tray icon and native popup menu controller."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional
import win32con
import win32gui

from pet.config import UserSettings
from pet.win32_window import WM_TRAYICON

# Menu Command IDs
CMD_TOGGLE_VISIBLE = 1001
CMD_MODE_AUTO = 1002
CMD_MODE_WORK = 1003
CMD_MODE_REST = 1004
CMD_DROP_TO_FLOOR = 1005
CMD_TOGGLE_TOPMOST = 1006
CMD_TOGGLE_CLICK_THROUGH = 1007
CMD_TOGGLE_GRAVITY = 1008
CMD_TOGGLE_BUBBLES = 1009
CMD_QUIT = 1099

CMD_ACTION_BASE = 1100
ACTION_ITEMS = [
    ("idle", "待机呼吸 (idle)"),
    ("running_left", "向左小跑 (running_left)"),
    ("running_right", "向右小跑 (running_right)"),
    ("working", "专注工作 (working)"),
    ("waiting", "拍屏求关注 (waiting)"),
    ("failed", "跌倒爬起 (failed)"),
    ("idle_random_1", "打盹惊醒 (idle_random_1)"),
    ("idle_random_2", "打哈欠伸懒腰 (idle_random_2)"),
]

CMD_SCALE_BASE = 1200
SCALE_ITEMS = [
    (0.65, "小尺寸 (65%)"),
    (0.85, "默认尺寸 (85%)"),
    (1.00, "原始尺寸 (100%)"),
    (1.25, "大尺寸 (125%)"),
]


class TrayAndMenuController:
    """Manages Windows notification area icon and shared right-click menu."""

    def __init__(self, hwnd: int, ico_path: Path, tooltip: str = "蓝帽小鸡桌宠") -> None:
        self.hwnd = hwnd
        self.ico_path = ico_path
        self.tooltip = tooltip
        self._installed = False
        self._hicon: Optional[int] = None

    def install(self) -> bool:
        if self._installed:
            return True
        flags = win32con.LR_LOADFROMFILE | win32con.LR_DEFAULTSIZE
        try:
            self._hicon = win32gui.LoadImage(
                0, str(self.ico_path), win32con.IMAGE_ICON, 0, 0, flags
            )
        except Exception:
            self._hicon = win32gui.LoadIcon(0, win32con.IDI_APPLICATION)

        nid = (
            self.hwnd,
            1,
            win32gui.NIF_ICON | win32gui.NIF_MESSAGE | win32gui.NIF_TIP,
            WM_TRAYICON,
            self._hicon,
            self.tooltip,
        )
        try:
            win32gui.Shell_NotifyIcon(win32gui.NIM_ADD, nid)
            self._installed = True
            return True
        except Exception:
            if self._hicon:
                try:
                    win32gui.DestroyIcon(self._hicon)
                except Exception:
                    pass
                self._hicon = None
            self._installed = False
            return False

    def remove(self) -> None:
        if not self._installed:
            return
        try:
            win32gui.Shell_NotifyIcon(win32gui.NIM_DELETE, (self.hwnd, 1))
        except Exception:
            pass
        if self._hicon:
            try:
                win32gui.DestroyIcon(self._hicon)
            except Exception:
                pass
            self._hicon = None
        self._installed = False

    def show_context_menu(self, x: int, y: int, settings: UserSettings) -> None:
        """Build and display native Win32 popup menu with live checkmarks."""
        menu = win32gui.CreatePopupMenu()

        vis_label = "隐藏小鸡" if settings.visible else "显示小鸡"
        win32gui.AppendMenu(menu, win32con.MF_STRING, CMD_TOGGLE_VISIBLE, vis_label)
        win32gui.AppendMenu(menu, win32con.MF_SEPARATOR, 0, "")

        # Behavior modes
        self._append_checkable(menu, CMD_MODE_AUTO, "自由漫步模式", settings.behavior_mode == "auto")
        self._append_checkable(
            menu, CMD_MODE_WORK, "陪你工作模式", settings.behavior_mode == "companion_work"
        )
        self._append_checkable(
            menu, CMD_MODE_REST, "安静休息模式", settings.behavior_mode == "rest"
        )

        # Action submenu
        act_sub = win32gui.CreatePopupMenu()
        for idx, (state_key, label) in enumerate(ACTION_ITEMS):
            checked = settings.behavior_mode == "manual" and settings.manual_state == state_key
            self._append_checkable(act_sub, CMD_ACTION_BASE + idx, label, checked)
        win32gui.AppendMenu(menu, win32con.MF_POPUP, act_sub, "手动指定动作")

        # Scale submenu
        scale_sub = win32gui.CreatePopupMenu()
        for idx, (val, label) in enumerate(SCALE_ITEMS):
            self._append_checkable(
                scale_sub, CMD_SCALE_BASE + idx, label, abs(settings.scale - val) < 0.02
            )
        win32gui.AppendMenu(menu, win32con.MF_POPUP, scale_sub, "缩放尺寸")

        win32gui.AppendMenu(menu, win32con.MF_SEPARATOR, 0, "")
        self._append_checkable(menu, CMD_TOGGLE_TOPMOST, "窗口置顶", settings.topmost)
        self._append_checkable(
            menu, CMD_TOGGLE_CLICK_THROUGH, "鼠标穿透 (托盘可关闭)", settings.click_through
        )
        self._append_checkable(menu, CMD_TOGGLE_GRAVITY, "重力与跌落物理", settings.gravity_enabled)
        self._append_checkable(menu, CMD_TOGGLE_BUBBLES, "气泡台词提示", settings.bubbles_enabled)
        win32gui.AppendMenu(menu, win32con.MF_STRING, CMD_DROP_TO_FLOOR, "落回任务栏地面")
        win32gui.AppendMenu(menu, win32con.MF_SEPARATOR, 0, "")
        win32gui.AppendMenu(menu, win32con.MF_STRING, CMD_QUIT, "退出桌宠")

        win32gui.SetForegroundWindow(self.hwnd)
        win32gui.TrackPopupMenu(
            menu,
            win32con.TPM_LEFTALIGN | win32con.TPM_BOTTOMALIGN | win32con.TPM_RIGHTBUTTON,
            x,
            y,
            0,
            self.hwnd,
            None,
        )
        win32gui.PostMessage(self.hwnd, win32con.WM_NULL, 0, 0)
        win32gui.DestroyMenu(menu)

    @staticmethod
    def _append_checkable(menu: int, cmd_id: int, label: str, checked: bool) -> None:
        flags = win32con.MF_STRING | (win32con.MF_CHECKED if checked else win32con.MF_UNCHECKED)
        win32gui.AppendMenu(menu, flags, cmd_id, label)
