#!/usr/bin/env python3
"""
06_patch_fps.py - Raise the game's hard FPS cap.

MenuManager forces Application.targetFrameRate to 25 (limitedFPS=1) or 32
(limitedFPS=0).  Those constants live in the managed MethodBody IL as
    ldc.i4.s <value> ; call Application::set_targetFrameRate
so they can be patched in place without recompiling anything.

  python tools/06_patch_fps.py --dll work/Data/Managed/Assembly-UnityScript.dll --fps 144
  python tools/06_patch_fps.py --dll ... --restore
"""
import argparse
import os
import struct
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def memberref_token(pe, name="set_targetFrameRate"):
    for rid, row in enumerate(pe.net.mdtables.MemberRef.rows, 1):
        try:
            if str(row.Name) == name:
                return 0x0A000000 | rid, str(getattr(row, "Name", ""))
        except Exception:
            continue
    return None, None


def find_sites(data, token):
    """Yield offsets of 'call token' with the preceding ldc.i4* value."""
    sites = []
    needle = b"\x28" + struct.pack("<I", token)
    start = 0
    while True:
        i = data.find(needle, start)
        if i < 0:
            break
        start = i + 1
        val = None
        op = None
        # ldc.i4.s (1F xx) immediately before the call
        if i >= 2 and data[i - 2] == 0x1F:
            op = "ldc.i4.s"
            val = data[i - 1]
        # ldc.i4 (20 xx xx xx xx) immediately before
        elif i >= 5 and data[i - 5] == 0x20:
            op = "ldc.i4"
            val = struct.unpack("<i", data[i - 4:i])[0]
        if op is not None:
            sites.append((i, op, val))
    return sites


def read_targets(dll_path):
    """Return the frame-rate constants currently passed to set_targetFrameRate."""
    import dnfile
    pe = dnfile.dnPE(dll_path)
    try:
        token, _ = memberref_token(pe)
        if token is None:
            return []
        with open(dll_path, "rb") as f:
            data = f.read()
        return [val for _off, _op, val in find_sites(data, token)]
    finally:
        try:
            pe.close()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dll", required=True)
    ap.add_argument("--fps", type=int, default=144)
    ap.add_argument("--restore", action="store_true")
    args = ap.parse_args()

    if not os.path.isfile(args.dll):
        sys.exit(f"dll not found: {args.dll}")
    backup = args.dll + ".orig"

    if args.restore:
        if not os.path.isfile(backup):
            sys.exit("no .orig backup")
        import shutil
        shutil.copy2(backup, args.dll)
        print(f"[OK] restored {args.dll}")
        return

    try:
        import dnfile
    except ImportError:
        sys.exit("dnfile required:  python -m pip install dnfile")

    pe = dnfile.dnPE(args.dll)
    token, _ = memberref_token(pe)
    if token is None:
        sys.exit("could not find MemberRef Application::set_targetFrameRate")

    data = bytearray(open(args.dll, "rb").read())
    sites = find_sites(data, token)
    pe.close()
    print(f"[*] set_targetFrameRate token 0x{token:08X}; found {len(sites)} call site(s)")
    for off, op, val in sites:
        print(f"    @0x{off:06X}  {op} {val}")

    new = args.fps
    if not (1 <= new <= 1000):
        sys.exit("fps out of range")

    import shutil
    if not os.path.exists(backup):
        shutil.copy2(args.dll, backup)

    changed = 0
    for off, op, val in sites:
        if val not in (25, 32):
            continue  # leave the 60 fps multiplayer cap alone
        if op == "ldc.i4.s":
            if new > 127:
                # ldc.i4.s only holds sbyte; the slot cannot grow, so clamp
                target = 120
            else:
                target = new
            data[off - 1] = target & 0xFF
            changed += 1
        else:
            struct.pack_into("<i", data, off - 4, new)
            changed += 1

    with open(args.dll, "wb") as f:
        f.write(data)
    print(f"[OK] patched {changed} FPS constant(s) -> {new} (backup: {backup})")

    # verify
    pe2 = dnfile.dnPE(args.dll)
    tok2, _ = memberref_token(pe2)
    data2 = open(args.dll, "rb").read()
    print("[verify]")
    for off, op, val in find_sites(data2, tok2):
        print(f"    @0x{off:06X}  {op} {val}")


if __name__ == "__main__":
    main()
