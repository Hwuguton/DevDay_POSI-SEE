"""Linux X11 input control. Kept under this name for the application's API."""
import atexit
from Xlib import X, XK, display

_display = None


def _connection():
    global _display
    if _display is None:
        _display = display.Display()
    return _display


class InputLock:
    def __init__(self):
        self._locked = False
        atexit.register(self.unlock)

    @property
    def locked(self):
        return self._locked

    def lock(self):
        if self._locked:
            return True
        d = _connection()
        root = d.screen().root
        keyboard = root.grab_keyboard(False, X.GrabModeAsync, X.GrabModeAsync, X.CurrentTime)
        if keyboard != X.GrabSuccess:
            return False
        pointer = root.grab_pointer(False, X.ButtonPressMask | X.ButtonReleaseMask | X.PointerMotionMask,
                                    X.GrabModeAsync, X.GrabModeAsync, X.NONE, X.NONE, X.CurrentTime)
        if pointer != X.GrabSuccess:
            d.ungrab_keyboard(X.CurrentTime)
            d.sync()
            return False
        self._locked = True
        d.sync()
        return True

    def unlock(self):
        if self._locked:
            d = _connection()
            d.ungrab_keyboard(X.CurrentTime)
            d.ungrab_pointer(X.CurrentTime)
            d.sync()
            self._locked = False


def esc_pressed():
    d = _connection()
    escape = d.keysym_to_keycode(XK.string_to_keysym('Escape'))
    pressed = False
    while d.pending_events():
        event = d.next_event()
        if event.type == X.KeyPress and event.detail == escape:
            pressed = True
    keys = d.query_keymap()
    return pressed or bool(keys[escape // 8] & (1 << (escape % 8)))


def foreground_target():
    # The Linux distribution supports lock mode only.
    return None


def scroll(target, delta):
    return False
