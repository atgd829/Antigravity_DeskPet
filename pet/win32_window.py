"""Win32 per-pixel alpha layered window renderer for sprite & speech bubble."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import Callable, Optional
import win32api
import win32con
import win32gui
from PIL import Image, ImageDraw, ImageFont

from pet.assets import PremultipliedFrame, rgba_image_to_premultiplied_bgra

WM_TRAYICON = win32con.WM_USER + 20
WM_TASKBARCREATED = win32gui.RegisterWindowMessage("TaskbarCreated")
ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
DIB_RGB_COLORS = 0
BI_RGB = 0


class SIZE(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", ctypes.c_ubyte),
        ("BlendFlags", ctypes.c_ubyte),
        ("SourceConstantAlpha", ctypes.c_ubyte),
        ("AlphaFormat", ctypes.c_ubyte),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


_user32 = ctypes.windll.user32
_gdi32 = ctypes.windll.gdi32

_user32.UpdateLayeredWindow.argtypes = [
    wintypes.HWND,
    wintypes.HDC,
    ctypes.POINTER(wintypes.POINT),
    ctypes.POINTER(SIZE),
    wintypes.HDC,
    ctypes.POINTER(wintypes.POINT),
    wintypes.COLORREF,
    ctypes.POINTER(BLENDFUNCTION),
    wintypes.DWORD,
]
_user32.UpdateLayeredWindow.restype = wintypes.BOOL

_gdi32.CreateDIBSection.argtypes = [
    wintypes.HDC,
    ctypes.POINTER(BITMAPINFOHEADER),
    wintypes.UINT,
    ctypes.POINTER(ctypes.c_void_p),
    wintypes.HANDLE,
    wintypes.DWORD,
]
_gdi32.CreateDIBSection.restype = wintypes.HBITMAP
_gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
_gdi32.SelectObject.restype = wintypes.HGDIOBJ
_gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
_gdi32.DeleteObject.restype = wintypes.BOOL
_gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
_gdi32.CreateCompatibleDC.restype = wintypes.HDC
_gdi32.DeleteDC.argtypes = [wintypes.HDC]
_gdi32.DeleteDC.restype = wintypes.BOOL
_user32.GetDC.argtypes = [wintypes.HWND]
_user32.GetDC.restype = wintypes.HDC
_user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
_user32.ReleaseDC.restype = ctypes.c_int


class LayeredSurface:
    """Reusable GDI DIBSection surface for zero-flicker UpdateLayeredWindow calls."""

    def __init__(self) -> None:
        self.width = 0
        self.height = 0
        self.hbmp: Optional[int] = None
        self.bits_ptr = ctypes.c_void_p()
        self.mem_dc: Optional[int] = None

    def _ensure_surface(self, screen_dc: int, width: int, height: int) -> None:
        if self.hbmp and self.width == width and self.height == height:
            return
        self.dispose()
        self.mem_dc = _gdi32.CreateCompatibleDC(screen_dc)
        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = width
        bmi.biHeight = -height  # negative = top-down DIB matching PIL row order
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = BI_RGB
        self.bits_ptr = ctypes.c_void_p()
        self.hbmp = _gdi32.CreateDIBSection(
            screen_dc,
            ctypes.byref(bmi),
            DIB_RGB_COLORS,
            ctypes.byref(self.bits_ptr),
            None,
            0,
        )
        if not self.hbmp or not self.bits_ptr.value:
            raise RuntimeError("CreateDIBSection failed")
        _gdi32.SelectObject(self.mem_dc, self.hbmp)
        self.width = width
        self.height = height

    def render(self, hwnd: int, frame: PremultipliedFrame, x: int, y: int, opacity: int = 255) -> None:
        """Blit a premultiplied BGRA frame to a layered HWND at screen (x, y)."""
        screen_dc = _user32.GetDC(0)
        try:
            self._ensure_surface(screen_dc, frame.width, frame.height)
            ctypes.memmove(self.bits_ptr.value, frame.bgra, len(frame.bgra))
            pt_dst = wintypes.POINT(int(x), int(y))
            pt_src = wintypes.POINT(0, 0)
            sz = SIZE(frame.width, frame.height)
            blend = BLENDFUNCTION(AC_SRC_OVER, 0, max(0, min(255, opacity)), AC_SRC_ALPHA)
            _user32.UpdateLayeredWindow(
                hwnd,
                screen_dc,
                ctypes.byref(pt_dst),
                ctypes.byref(sz),
                self.mem_dc,
                ctypes.byref(pt_src),
                0,
                ctypes.byref(blend),
                ULW_ALPHA,
            )
        finally:
            _user32.ReleaseDC(0, screen_dc)

    def dispose(self) -> None:
        if self.hbmp:
            _gdi32.DeleteObject(self.hbmp)
            self.hbmp = None
        if self.mem_dc:
            _gdi32.DeleteDC(self.mem_dc)
            self.mem_dc = None
        self.width = 0
        self.height = 0


class LayeredPetWindow:
    """Native Win32 layered tool window with per-pixel alpha and mouse handling."""

    _class_counter = 0

    def __init__(
        self,
        title: str = "AntigravityChickPet",
        topmost: bool = True,
        click_through: bool = False,
    ) -> None:
        LayeredPetWindow._class_counter += 1
        self.class_name = f"AntigravityDeskPetClass_{LayeredPetWindow._class_counter}"
        self.surface = LayeredSurface()

        self.on_drag_start: Optional[Callable[[int, int], None]] = None
        self.on_drag_move: Optional[Callable[[int, int], None]] = None
        self.on_drag_end: Optional[Callable[[int, int], None]] = None
        self.on_double_click: Optional[Callable[[], None]] = None
        self.on_right_click: Optional[Callable[[int, int], None]] = None
        self.on_tray_event: Optional[Callable[[int], None]] = None
        self.on_menu_command: Optional[Callable[[int], None]] = None
        self.on_taskbar_created: Optional[Callable[[], None]] = None

        hinst = win32api.GetModuleHandle(None)
        wc = win32gui.WNDCLASS()
        wc.hInstance = hinst
        wc.lpszClassName = self.class_name
        wc.style = win32con.CS_HREDRAW | win32con.CS_VREDRAW | win32con.CS_DBLCLKS
        wc.hCursor = win32gui.LoadCursor(0, win32con.IDC_HAND)
        wc.lpfnWndProc = self._wnd_proc
        self._atom = win32gui.RegisterClass(wc)

        ex_style = (
            win32con.WS_EX_LAYERED
            | win32con.WS_EX_TOOLWINDOW
            | win32con.WS_EX_NOACTIVATE
        )
        if topmost:
            ex_style |= win32con.WS_EX_TOPMOST
        if click_through:
            ex_style |= win32con.WS_EX_TRANSPARENT

        self.hwnd = win32gui.CreateWindowEx(
            ex_style,
            self.class_name,
            title,
            win32con.WS_POPUP,
            0,
            0,
            184,
            184,
            0,
            0,
            hinst,
            None,
        )

    def _wnd_proc(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if msg == win32con.WM_LBUTTONDOWN:
            win32gui.SetCapture(hwnd)
            if self.on_drag_start:
                x, y = win32gui.GetCursorPos()
                self.on_drag_start(x, y)
            return 0
        if msg == win32con.WM_MOUSEMOVE:
            if win32gui.GetCapture() == hwnd and self.on_drag_move:
                x, y = win32gui.GetCursorPos()
                self.on_drag_move(x, y)
            return 0
        if msg == win32con.WM_LBUTTONUP:
            if win32gui.GetCapture() == hwnd:
                win32gui.ReleaseCapture()
            if self.on_drag_end:
                x, y = win32gui.GetCursorPos()
                self.on_drag_end(x, y)
            return 0
        if msg == win32con.WM_LBUTTONDBLCLK:
            if self.on_double_click:
                self.on_double_click()
            return 0
        if msg == win32con.WM_RBUTTONUP:
            if self.on_right_click:
                x, y = win32gui.GetCursorPos()
                self.on_right_click(x, y)
            return 0
        if msg == WM_TRAYICON:
            if self.on_tray_event:
                self.on_tray_event(lparam)
            return 0
        if msg == win32con.WM_COMMAND:
            cmd_id = win32api.LOWORD(wparam)
            if self.on_menu_command:
                self.on_menu_command(cmd_id)
            return 0
        if msg == WM_TASKBARCREATED:
            if self.on_taskbar_created:
                self.on_taskbar_created()
            return 0
        if msg == win32con.WM_DESTROY:
            self.surface.dispose()
            win32gui.PostQuitMessage(0)
            return 0
        return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)

    def render(self, frame: PremultipliedFrame, x: int, y: int) -> None:
        self.surface.render(self.hwnd, frame, x, y)

    def show(self) -> None:
        win32gui.ShowWindow(self.hwnd, win32con.SW_SHOWNOACTIVATE)

    def hide(self) -> None:
        win32gui.ShowWindow(self.hwnd, win32con.SW_HIDE)

    def set_topmost(self, topmost: bool) -> None:
        insert_after = win32con.HWND_TOPMOST if topmost else win32con.HWND_NOTOPMOST
        win32gui.SetWindowPos(
            self.hwnd,
            insert_after,
            0,
            0,
            0,
            0,
            win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE,
        )

    def set_click_through(self, enabled: bool) -> None:
        ex_style = win32gui.GetWindowLong(self.hwnd, win32con.GWL_EXSTYLE)
        if enabled:
            ex_style |= win32con.WS_EX_TRANSPARENT
        else:
            ex_style &= ~win32con.WS_EX_TRANSPARENT
        win32gui.SetWindowLong(self.hwnd, win32con.GWL_EXSTYLE, ex_style)

    def destroy(self) -> None:
        if self.hwnd and win32gui.IsWindow(self.hwnd):
            win32gui.DestroyWindow(self.hwnd)


class SpeechBubbleWindow:
    """Click-through floating speech bubble rendered with per-pixel alpha."""

    _class_counter = 0

    def __init__(self) -> None:
        SpeechBubbleWindow._class_counter += 1
        self.class_name = f"AntigravityBubbleClass_{SpeechBubbleWindow._class_counter}"
        self.surface = LayeredSurface()
        self._font = self._load_font(15)
        self._current_frame: Optional[PremultipliedFrame] = None
        self._visible = False

        hinst = win32api.GetModuleHandle(None)
        wc = win32gui.WNDCLASS()
        wc.hInstance = hinst
        wc.lpszClassName = self.class_name
        wc.lpfnWndProc = win32gui.DefWindowProc
        win32gui.RegisterClass(wc)

        ex_style = (
            win32con.WS_EX_LAYERED
            | win32con.WS_EX_TOOLWINDOW
            | win32con.WS_EX_TOPMOST
            | win32con.WS_EX_TRANSPARENT
            | win32con.WS_EX_NOACTIVATE
        )
        self.hwnd = win32gui.CreateWindowEx(
            ex_style,
            self.class_name,
            "ChickBubble",
            win32con.WS_POPUP,
            0,
            0,
            100,
            40,
            0,
            0,
            hinst,
            None,
        )

    @staticmethod
    def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        for candidate in [
            r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\simhei.ttf",
            r"C:\Windows\Fonts\segoeui.ttf",
        ]:
            try:
                return ImageFont.truetype(candidate, size=size)
            except Exception:
                continue
        return ImageFont.load_default()

    def set_text(self, text: str) -> None:
        """Rasterize a cute rounded speech pill for the given text."""
        dummy = Image.new("RGBA", (10, 10))
        draw = ImageDraw.Draw(dummy)
        bbox = draw.textbbox((0, 0), text, font=self._font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]

        pad_x, pad_y = 14, 9
        tail_h = 7
        w = max(60, tw + pad_x * 2 + 8)
        h = th + pad_y * 2 + tail_h + 8

        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)

        # Soft drop shadow
        d.rounded_rectangle(
            [4, 4, w - 3, h - tail_h - 2],
            radius=13,
            fill=(20, 35, 55, 45),
        )
        # Cream pill body with sky-blue border
        body_rect = [2, 2, w - 5, h - tail_h - 4]
        d.rounded_rectangle(
            body_rect,
            radius=13,
            fill=(255, 253, 245, 245),
            outline=(135, 185, 220, 255),
            width=2,
        )
        # Little speech pointer triangle
        cx = w // 2
        y_base = h - tail_h - 5
        d.polygon(
            [(cx - 6, y_base), (cx + 6, y_base), (cx, h - 3)],
            fill=(255, 253, 245, 245),
        )
        d.line([(cx - 6, y_base), (cx, h - 3), (cx + 6, y_base)], fill=(135, 185, 220, 255), width=2)

        text_x = (w - 3 - tw) // 2 - bbox[0]
        text_y = pad_y - bbox[1]
        d.text((text_x, text_y), text, font=self._font, fill=(55, 52, 48, 255))

        self._current_frame = rgba_image_to_premultiplied_bgra(im)

    def update_position(self, pet_x: int, pet_y: int, pet_w: int) -> None:
        if not self._visible or not self._current_frame:
            return
        bx = pet_x + (pet_w - self._current_frame.width) // 2
        by = max(4, pet_y - self._current_frame.height + 6)
        self.surface.render(self.hwnd, self._current_frame, bx, by)

    def show(self, pet_x: int, pet_y: int, pet_w: int) -> None:
        if not self._current_frame:
            return
        self._visible = True
        self.update_position(pet_x, pet_y, pet_w)
        win32gui.ShowWindow(self.hwnd, win32con.SW_SHOWNOACTIVATE)

    def hide(self) -> None:
        self._visible = False
        if self.hwnd and win32gui.IsWindow(self.hwnd):
            win32gui.ShowWindow(self.hwnd, win32con.SW_HIDE)

    def destroy(self) -> None:
        self.surface.dispose()
        if self.hwnd and win32gui.IsWindow(self.hwnd):
            win32gui.DestroyWindow(self.hwnd)
