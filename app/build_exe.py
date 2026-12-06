"""
build_exe.py - package the control panel into a single Windows executable.

  python app/build_exe.py

Produces  dist/GTS Desktop.exe  (one file, no Python needed on the target PC).
The bundled exe still needs the game data: keep it next to  work/Data  (or next
to a  Data  folder produced by tools/01_extract.py).
"""
from __future__ import annotations

import os
import subprocess
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(APP_DIR)
DIST = os.path.join(ROOT, "dist")
BUILD = os.path.join(ROOT, "build", "pyinstaller")
ICON = os.path.join(APP_DIR, "gts.ico")


def make_icon() -> str:
    """Draw a simple truck glyph so the exe has a real icon."""
    if os.path.isfile(ICON):
        return ICON
    from PIL import Image, ImageDraw

    S = 256
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, S - 8, S - 8), radius=48, fill=(20, 22, 26, 255))
    # trailer
    d.rounded_rectangle((36, 96, 150, 168), radius=10, fill=(240, 161, 50, 255))
    # cab
    d.rounded_rectangle((150, 112, 214, 168), radius=12, fill=(230, 232, 236, 255))
    d.rectangle((176, 120, 202, 140), fill=(20, 22, 26, 255))
    # chassis + wheels
    d.rectangle((36, 168, 214, 178), fill=(90, 96, 108, 255))
    for cx in (72, 128, 186):
        d.ellipse((cx - 20, 168, cx + 20, 208), fill=(12, 13, 15, 255))
        d.ellipse((cx - 8, 180, cx + 8, 196), fill=(150, 156, 168, 255))
    # headlight
    d.ellipse((204, 148, 214, 158), fill=(255, 232, 160, 255))
    img.save(ICON, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"[OK] icon -> {ICON}")
    return ICON


def main():
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        sys.exit("PyInstaller is required:  python -m pip install pyinstaller")

    icon = make_icon()

    # UnityPy's binary extension and its lzma table are not discoverable by
    # PyInstaller.  Pulling them in explicitly (instead of --collect-all)
    # avoids dragging pandas/scipy/sympy into the bundle through UnityPy.tools.
    import UnityPy
    upy = os.path.dirname(UnityPy.__file__)
    pyd = [f for f in os.listdir(upy) if f.startswith("UnityPyBoost") and f.endswith(".pyd")]
    tpk = os.path.join(upy, "resources", "lzma.tpk")

    args = [
        sys.executable, "-m", "PyInstaller",
        os.path.join(APP_DIR, "gts_gui.py"),
        "--name", "GTS Desktop",
        "--onefile",
        "--windowed",
        "--noconfirm",
        "--clean",
        "--icon", icon,
        "--distpath", DIST,
        "--workpath", BUILD,
        "--specpath", BUILD,
        "--hidden-import", "UnityPy",
        "--exclude-module", "pandas",
        "--exclude-module", "scipy",
        "--exclude-module", "sympy",
        "--exclude-module", "matplotlib",
        "--exclude-module", "torch",
        "--exclude-module", "IPython",
        "--exclude-module", "lxml",
    ]
    if pyd:
        args += ["--add-binary", f"{os.path.join(upy, pyd[0])}{os.pathsep}UnityPy"]
    if os.path.isfile(tpk):
        args += ["--add-data", f"{tpk}{os.pathsep}UnityPy/resources"]

    for src, dst in [
        (os.path.join(ROOT, "tools"), "tools"),
        (os.path.join(ROOT, "config"), "config"),
    ]:
        if os.path.isdir(src):
            args += ["--add-data", f"{src}{os.pathsep}{dst}"]

    print("[*] " + " ".join(args[:8]) + " ...")
    rc = subprocess.call(args)
    if rc != 0:
        sys.exit(rc)

    exe = os.path.join(DIST, "GTS Desktop.exe" if sys.platform == "win32" else "GTS Desktop")
    print(f"[OK] built -> {exe}")
    print("     copy it next to the game data (work/Data or Data) to use it.")


if __name__ == "__main__":
    main()
