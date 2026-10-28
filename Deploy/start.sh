#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ "${XDG_SESSION_TYPE:-}" == "wayland" || -n "${WAYLAND_DISPLAY:-}" ]]; then
    echo 'POSI-SEE requires an X11 desktop session for system-wide input locking. Log in using Xorg.' >&2
    exit 1
fi
if [[ -z "${DISPLAY:-}" ]]; then
    echo 'No graphical display. Run this script in a local X11 desktop session with a webcam.' >&2
    exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
    echo 'Run bash install.sh first.' >&2
    exit 1
fi
export QT_QPA_PLATFORM=xcb
# OpenCV wheels can inject an incompatible Qt plugin path when imported.
exec .venv/bin/python run.py "$@"
