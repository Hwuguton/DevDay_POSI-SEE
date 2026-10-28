import os

from posisee.app import main

# Some OpenCV wheels set Qt paths for their bundled Qt5, while this app uses Qt6.
for variable in ("QT_QPA_PLATFORM_PLUGIN_PATH", "QT_QPA_FONTDIR"):
    if "cv2" in os.environ.get(variable, ""):
        os.environ.pop(variable, None)

if __name__ == "__main__":
    main()
