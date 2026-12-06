#!/usr/bin/env python3
"""
09_seed_prefs.py - Write the PlayerPrefs the desktop port expects, without
starting the game.

Unity stores PlayerPrefs outside the build:

  Windows   HKEY_CURRENT_USER\\Software\\<company>\\<product>
  Linux     ~/.config/unity3d/<company>/<product>/prefs
  macOS     ~/Library/Preferences/unity.<company>.<product>.plist

The Android build starts in touch mode and hard-caps the frame rate; both are
controlled by PlayerPrefs.  Seeding them means the very first desktop launch is
already in keyboard mode with no capped frame rate.

  python tools/09_seed_prefs.py                 # seed for this machine
  python tools/09_seed_prefs.py --show          # print current values
  python tools/09_seed_prefs.py --reset         # delete the key
  python tools/09_seed_prefs.py --prefs FILE    # use another json preset
"""
from __future__ import annotations

import argparse
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_PRESET = os.path.join(ROOT, "config", "playerprefs.json")

COMPANY = "Pulsar"
PRODUCT = "Grand Truck Simulator"


# --------------------------------------------------------------------- presets
def load_preset(path):
    if not os.path.isfile(path):
        sys.exit(f"preset not found: {path}\nRun: python tools/05_tune.py --profile balanced")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return {
        "int": data.get("int", {}),
        "string": data.get("string", {}),
        "float": data.get("float", {}),
    }


# --------------------------------------------------------------------- windows
def win_key():
    import winreg
    return winreg, r"Software\%s\%s" % (COMPANY, PRODUCT)


def win_seed(preset):
    winreg, sub = win_key()
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, sub, 0, winreg.KEY_WRITE) as k:
        for name, val in preset["int"].items():
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, int(val) & 0xFFFFFFFF)
        for name, val in preset["string"].items():
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, str(val))
        for name, val in preset["float"].items():
            # Unity stores prefs floats as a string in the registry value "f<name>"
            winreg.SetValueEx(k, "f" + name, 0, winreg.REG_SZ, repr(float(val)))
    return sub


def win_show():
    winreg, sub = win_key()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, sub, 0, winreg.KEY_READ) as k:
            n = winreg.QueryInfoKey(k)[1]
            rows = []
            for i in range(n):
                name, val, _ = winreg.EnumValue(k, i)
                rows.append((name, val))
            return rows
    except FileNotFoundError:
        return []


def win_reset():
    winreg, sub = win_key()
    return _delete_tree(winreg, winreg.HKEY_CURRENT_USER, sub)


def _delete_tree(winreg, root, path):
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ) as k:
            subs = []
            i = 0
            while True:
                try:
                    subs.append(winreg.EnumKey(k, i))
                    i += 1
                except OSError:
                    break
        for s in subs:
            _delete_tree(winreg, root, path + "\\" + s)
        winreg.DeleteKey(root, path)
        return True
    except FileNotFoundError:
        return False


# ----------------------------------------------------------------------- linux
def linux_path():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "unity3d", COMPANY, PRODUCT, "prefs")


def linux_seed(preset):
    path = linux_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lines = []
    for name, val in preset["int"].items():
        lines.append(f"{name}={int(val)}")
    for name, val in preset["string"].items():
        lines.append(f"{name}={val}")
    for name, val in preset["float"].items():
        lines.append(f"{name}={float(val)}")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return path


def linux_show():
    path = linux_path()
    if not os.path.isfile(path):
        return []
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return [tuple(l.rstrip("\n").split("=", 1)) for l in f if "=" in l]


def linux_reset():
    path = linux_path()
    if os.path.isfile(path):
        os.remove(path)
        return True
    return False


# ------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefs", default=DEFAULT_PRESET)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--reset", action="store_true")
    args = ap.parse_args()

    if sys.platform.startswith("win"):
        if args.show:
            rows = win_show()
            if not rows:
                print("(no PlayerPrefs key yet)")
            for k, v in rows:
                print(f"  {k:24} {v!r}")
            return
        if args.reset:
            ok = win_reset()
            print("[OK] removed key" if ok else "(key did not exist)")
            return
        sub = win_seed(load_preset(args.prefs))
        print(f"[OK] seeded HKCU\\{sub}")
        print("     isKeyboard=1, Direccion=volante, limitedFPS=0, ...")
        return

    if sys.platform.startswith("linux"):
        if args.show:
            for k, v in linux_show():
                print(f"  {k:24} {v!r}")
            return
        if args.reset:
            print("[OK] removed prefs" if linux_reset() else "(prefs did not exist)")
            return
        path = linux_seed(load_preset(args.prefs))
        print(f"[OK] seeded {path}")
        return

    sys.exit(f"PlayerPrefs seeding is not implemented for {sys.platform}")


if __name__ == "__main__":
    main()
