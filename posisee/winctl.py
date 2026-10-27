"""Windows 입력 API: 포그라운드 창 기억, 대상 창 스크롤, 전역 Esc 감지.

키보드 후킹 대신 GetAsyncKeyState 폴링을 써서 다른 프로그램으로 가는 Esc를 막지 않는다.
"""
import ctypes
import os
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)

GA_ROOT = 2
WM_MOUSEWHEEL = 0x020A
INPUT_MOUSE = 0
MOUSEEVENTF_WHEEL = 0x0800
VK_ESCAPE = 0x1B

ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short

_OWN_PID = os.getpid()


def _root(hwnd):
    return user32.GetAncestor(hwnd, GA_ROOT) if hwnd else None


def _pid(hwnd) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def is_own_window(hwnd) -> bool:
    return bool(hwnd) and _pid(hwnd) == _OWN_PID


def foreground_target():
    """개입 시작 시 스크롤 대상. POSI-SEE 자신이면 None."""
    hwnd = _root(user32.GetForegroundWindow())
    if not hwnd or is_own_window(hwnd):
        return None
    return hwnd


def _usable(hwnd) -> bool:
    return (bool(hwnd) and user32.IsWindow(hwnd) and user32.IsWindowVisible(hwnd)
            and not user32.IsIconic(hwnd) and not is_own_window(hwnd))


def scroll(target, delta: int) -> bool:
    """대상 창에만 휠 스크롤을 보낸다. 보낼 수 없으면 False."""
    if not _usable(target):
        return False

    cursor = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(cursor))
    under = user32.WindowFromPoint(cursor)
    fg = _root(user32.GetForegroundWindow())

    # 대상이 포그라운드이고 커서도 대상 위에 있으면 실제 휠 입력과 같은 경로로 보낸다.
    if fg == target and _root(under) == target:
        inp = INPUT(type=INPUT_MOUSE)
        inp.u.mi = MOUSEINPUT(0, 0, delta & 0xFFFFFFFF, MOUSEEVENTF_WHEEL, 0, 0)
        return user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)) == 1

    # 그 외에는 대상 창 중앙의 자식 창에 휠 메시지를 직접 보낸다. 다른 창은 건드리지 않는다.
    rect = wintypes.RECT()
    if not user32.GetWindowRect(target, ctypes.byref(rect)):
        return False
    center = wintypes.POINT((rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2)
    child = user32.WindowFromPoint(center)
    if _root(child) != target:
        child = target
    wparam = (delta & 0xFFFF) << 16
    lparam = ((center.y & 0xFFFF) << 16) | (center.x & 0xFFFF)
    return bool(user32.PostMessageW(child, WM_MOUSEWHEEL, wparam, lparam))


def esc_pressed() -> bool:
    """마지막 호출 이후 Esc가 눌렸거나 눌려 있으면 True. 입력을 가로채지 않는다."""
    state = user32.GetAsyncKeyState(VK_ESCAPE)
    return bool(state & 0x8000) or bool(state & 0x0001)
