#!/usr/bin/env python3
"""
make.py - one command that runs the whole port pipeline.

  python make.py                 # extract -> inventory -> tune -> export
  python make.py --apk PATH      # use another APK
  python make.py --profile potato --fps 144
  python make.py --skip-export   # data patches only (fast)

Steps, in order:
  1. 01_extract.py       APK -> work/Data (reassembles the .splitN chunks)
  2. 02_inventory.py     counts assets -> config/asset_inventory.json
  3. 04_keymap.py dump   writes config/keymap.json from the game's own defaults
  4. 05_tune.py          applies the graphics profile + PlayerPrefs preset
  5. 06_patch_fps.py     lifts the hard 25/32 fps cap in the managed DLL
  6. 03_export_assets.py PNG/OBJ/audio for a desktop re-import
  7. 11_build_native.py  (--native) monta game/ com texturas/shaders desktop

Every step is idempotent: running it twice is safe, and
   python tools/04_keymap.py reset
restores mainData from the pre-patch backup.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(ROOT, "tools")
PY = sys.executable


def run(script, *args, check=True):
    cmd = [PY, os.path.join(TOOLS, script), *args]
    print("\n== " + script + (" " + " ".join(args) if args else "") + " ==")
    rc = subprocess.call(cmd)
    if check and rc != 0:
        sys.exit(f"[!] {script} failed with exit code {rc}")
    return rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk", default=None)
    ap.add_argument("--profile", default="balanced",
                    choices=["quality", "balanced", "performance", "potato"])
    ap.add_argument("--fps", type=int, default=120,
                    help="frame-rate target written into the DLL (0 = leave)")
    ap.add_argument("--skip-extract", action="store_true")
    ap.add_argument("--skip-export", action="store_true")
    ap.add_argument("--native", action="store_true",
                    help="tambem monta game/ (exige o Unity 4.6.8f1 instalado)")
    ap.add_argument("--aa", type=int, default=4, choices=[0, 2, 4, 8],
                    help="MSAA aplicado ao montar a pasta nativa (0/2/4/8)")
    ap.add_argument("--types", default="textures,meshes,audio,text")
    args = ap.parse_args()

    if not args.skip_extract:
        run("01_extract.py", *(["--apk", args.apk] if args.apk else []))

    run("02_inventory.py")
    run("04_keymap.py", "dump")
    run("05_tune.py", "--profile", args.profile)

    dll = os.path.join(ROOT, "work", "Data", "Managed", "Assembly-UnityScript.dll")
    if args.fps and os.path.isfile(dll):
        run("06_patch_fps.py", "--dll", dll, "--fps", str(args.fps), check=False)

    if not args.skip_export:
        run("03_export_assets.py", "--types", args.types, check=False)

    if args.native:
        run("11_build_native.py", "--aa", str(args.aa), check=False)

    print("\n" + "=" * 64)
    print(" data   :", os.path.join(ROOT, "work", "Data"))
    print(" config :", os.path.join(ROOT, "config"))
    print(" assets :", os.path.join(ROOT, "desktop", "Assets", "Extracted"))
    if args.native:
        print(" jogo   :", os.path.join(ROOT, "game", "GTS.exe"))
    print(" painel : python app/gts_gui.py      (ou dist/GTS Desktop.exe)")
    print("=" * 64)


if __name__ == "__main__":
    main()
