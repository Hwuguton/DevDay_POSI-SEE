"""Windows 입력 API: 화면 잠금(입력 차단), 대상 창 스크롤, 전역 Esc 감지.

Esc는 GetAsyncKeyState 폴링으로 감지하고, 화면 잠금 중에도 Esc만은 통과시킨다.
"""
import ctypes
import os
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

GA_ROOT = 2
WM_MOUSEWHEEL = 0x020A
INPUT_MOUSE = 0
MOUSEEVENTF_WHEEL = 0x0800
VK_ESCAPE = 0x1B

WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14
WM_KEYUP, WM_SYSKEYUP = 0x0101, 0x0105
# 잠금 직전에 누르고 있던 키·버튼이 눌린 채로 남지 않도록 '떼기'는 통과시킨다.
_PASS_MOUSE = {0x0202, 0x0205, 0x0208, 0x020C}  # L/R/M/X 버튼 떼기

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

LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = ctypes.c_void_p
user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE

_OWN_PID = os.getpid()


class InputLock:
    """화면 잠금: 키보드·마우스 입력을 시스템 전체에서 막는다. Esc만 통과.

    저수준 훅이라 관리자 권한이 필요 없고, 이 프로세스가 멈추거나 종료되면
    Windows가 훅을 건너뛰거나 제거하므로 입력이 영구히 막히지 않는다.
    Ctrl+Alt+Del은 훅으로 막을 수 없어 최후의 탈출구로 남는다.
    메시지 루프가 있는 스레드(Qt 메인 스레드)에서 lock()을 호출해야 한다.
    """

    def __init__(self):
        self._kb_hook = self._ms_hook = None
        # ctypes 콜백이 가비지 컬렉션되면 크래시하므로 참조를 유지한다.
        self._kb_proc = HOOKPROC(self._on_key)
        self._ms_proc = HOOKPROC(self._on_mouse)

    @property
    def locked(self) -> bool:
        return self._kb_hook is not None

    def lock(self) -> bool:
        if self.locked:
            return True
        hmod = kernel32.GetModuleHandleW(None)
        kb = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._kb_proc, hmod, 0)
        ms = user32.SetWindowsHookExW(WH_MOUSE_LL, self._ms_proc, hmod, 0)
        if not kb or not ms:
            for h in (kb, ms):
                if h:
                    user32.UnhookWindowsHookEx(h)
            return False
        self._kb_hook, self._ms_hook = kb, ms
        return True

    def rearm(self):
        """훅을 새로 걸고 이전 훅을 푼다.

        콜백이 LowLevelHooksTimeout보다 늦으면(카메라 처리로 GIL이 바쁠 때) Windows가 훅을
        알리지 않고 제거해 입력이 새어 나간다. 잠금 중 주기적으로 호출해 다시 건다.
        """
        if not self.locked:
            return
        old = (self._kb_hook, self._ms_hook)
        self._kb_hook = self._ms_hook = None
        if not self.lock():
            self._kb_hook, self._ms_hook = old   # 새로 걸지 못하면 기존 훅 유지
            return
        for h in old:
            if h:
                user32.UnhookWindowsHookEx(h)

    def unlock(self):
        for h in (self._kb_hook, self._ms_hook):
            if h:
                user32.UnhookWindowsHookEx(h)
        self._kb_hook = self._ms_hook = None

    def _on_key(self, code, wparam, lparam):
        if code >= 0:
            vk = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents.vkCode
            if vk != VK_ESCAPE and wparam not in (WM_KEYUP, WM_SYSKEYUP):
                return 1  # 입력 삼키기
        return user32.CallNextHookEx(None, code, wparam, lparam)

    def _on_mouse(self, code, wparam, lparam):
        if code >= 0 and wparam not in _PASS_MOUSE:
            return 1  # 이동·클릭·휠 모두 삼키기
        return user32.CallNextHookEx(None, code, wparam, lparam)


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
