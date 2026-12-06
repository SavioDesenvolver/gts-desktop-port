#!/usr/bin/env python3
"""
04_keymap.py - Read and rewrite the game's keyboard bindings.

The game already contains a full keyboard control scheme, defined in Unity's
InputManager (stored inside mainData).  This tool lets you inspect those
bindings and remap them without touching the game code.

  python tools/04_keymap.py dump  [--data DIR] [--out config/keymap.json]
  python tools/04_keymap.py show  [--data DIR]
  python tools/04_keymap.py apply [config/keymap.json] [--data DIR] [--dry-run]
  python tools/04_keymap.py set   "Accel=w" "Brake=s" "Horn=h" [--data DIR]
  python tools/04_keymap.py reset [--data DIR]        # restore mainData.orig

Bindings live in the four InputManager slots Unity uses:
  positive / alt_positive  -> the button that produces +1
  negative / alt_negative  -> the button that produces -1
The game's own defaults use the positive slot for most actions and the
negative slot for Trailer/Cruise Control, so keep a key in whichever slot it
was in unless you know you want to move it.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_unity4 as U

# Actions the game actually polls with Input.GetButton*/GetAxis.
GAMEPLAY = [
    "SteeringLeft", "SteeringRight", "Accel", "Brake", "Engine", "Reverse",
    "Horn", "Cam", "Lights", "HighBeam", "Map", "Pause", "Trailer",
    "Cruise Control", "Submit", "Cancel", "Jobs",
]

SLOTS = ("positive", "alt_positive", "negative", "alt_negative")
ATTR = {
    "positive": "positiveButton",
    "alt_positive": "altPositiveButton",
    "negative": "negativeButton",
    "alt_negative": "altNegativeButton",
}


def get_input_manager(env):
    obj = U.find_object(env, "InputManager")
    if obj is None:
        sys.exit("InputManager object not found in mainData")
    return obj, obj.read()


def axis_to_dict(ax) -> dict:
    d = {
        "type": "button" if int(ax.type) == 0 else ("mouse_move" if int(ax.type) == 1 else "joystick_axis"),
        "used_by_game": ax.m_Name in GAMEPLAY,
    }
    for slot in SLOTS:
        v = getattr(ax, ATTR[slot], "")
        if v:
            d[slot] = v
    return d


def cmd_dump(args):
    data = U.resolve_data_dir(args.data)
    UnityPy = U.load_unitypy()
    env = UnityPy.load(os.path.join(data, "mainData"))
    _, im = get_input_manager(env)
    bindings = {}
    for ax in im.m_Axes:
        bindings[ax.m_Name] = axis_to_dict(ax)
    out = {
        "version": 1,
        "note": ("Edit the key names then run: python tools/04_keymap.py apply. "
                 "Valid names: a-z, 0-9, space, return, escape, tab, left shift, "
                 "left ctrl, left alt, up/down/left/right, f1-f12, mouse 0-6, "
                 "joystick button 0-19. Leave a slot out to clear it."),
        "bindings": bindings,
    }
    dest = args.out or os.path.join(U.ensure_config_dir(), "keymap.json")
    U.dump_json(dest, out)
    print(f"[OK] Dumped {len(bindings)} input axes -> {dest}")
    print("     Keyboard actions used by the game:")
    for name in GAMEPLAY:
        b = bindings.get(name, {})
        keys = [b.get(s) for s in SLOTS if b.get(s)]
        if keys:
            print(f"       {name:15} {', '.join(keys)}")


def cmd_show(args):
    data = U.resolve_data_dir(args.data)
    UnityPy = U.load_unitypy()
    env = UnityPy.load(os.path.join(data, "mainData"))
    _, im = get_input_manager(env)
    for ax in im.m_Axes:
        if int(ax.type) != 0:
            continue
        keys = [getattr(ax, ATTR[s]) for s in SLOTS if getattr(ax, ATTR[s], "")]
        mark = "*" if ax.m_Name in GAMEPLAY else " "
        print(f" {mark} {ax.m_Name:16} {', '.join(keys) if keys else '(unbound)'}")


def _apply_bindings(im, bindings) -> int:
    changed = 0
    by_name = {ax.m_Name: ax for ax in im.m_Axes}
    for name, spec in bindings.items():
        ax = by_name.get(name)
        if ax is None:
            print(f"[!] unknown axis '{name}' - skipped")
            continue
        if int(ax.type) != 0:
            continue  # never retarget analog axes here
        for slot in SLOTS:
            if slot not in spec:
                continue
            new = U.normalize_key(spec[slot])
            old = getattr(ax, ATTR[slot], "")
            if new != old:
                setattr(ax, ATTR[slot], new)
                changed += 1
    return changed


def cmd_apply(args):
    data = U.resolve_data_dir(args.data)
    src = args.file or os.path.join(U.CONFIG_DIR, "keymap.json")
    if not os.path.isfile(src):
        sys.exit(f"keymap not found: {src}\nRun: python tools/04_keymap.py dump")
    cfg = U.load_json(src)
    bindings = cfg.get("bindings", cfg)

    warnings = []
    for name, spec in bindings.items():
        for slot in SLOTS:
            if slot in spec and not U.is_known_key(U.normalize_key(spec[slot])):
                warnings.append(f"{name}.{slot} = {spec[slot]!r}")

    def mut(env):
        _, im = get_input_manager(env)
        n = _apply_bindings(im, bindings)
        im.save()
        return n

    res = U.patch_maindata(data, mut, dry_run=args.dry_run)
    print(f"[OK] {'Would change' if args.dry_run else 'Applied'} {res['changed']} binding slot(s) from {src}")
    if warnings:
        print("[!] Unusual key names (Unity may ignore them): " + ", ".join(warnings))

    # verify by reloading
    if not args.dry_run and res["changed"]:
        UnityPy = U.load_unitypy()
        env = UnityPy.load(os.path.join(data, "mainData"))
        _, im = get_input_manager(env)
        by = {ax.m_Name: ax for ax in im.m_Axes}
        for name in GAMEPLAY:
            if name in bindings and name in by:
                ax = by[name]
                keys = [getattr(ax, ATTR[s]) for s in SLOTS if getattr(ax, ATTR[s], "")]
                print(f"     {name:16} -> {', '.join(keys) if keys else '(unbound)'}")


def cmd_set(args):
    data = U.resolve_data_dir(args.data)
    pairs = {}
    for item in args.pairs:
        if "=" not in item:
            sys.exit(f"expected Axis=key, got {item!r}")
        name, key = item.split("=", 1)
        pairs[name.strip()] = U.normalize_key(key)

    def mut(env):
        _, im = get_input_manager(env)
        by = {ax.m_Name: ax for ax in im.m_Axes}
        changed = 0
        for name, key in pairs.items():
            ax = by.get(name)
            if ax is None or int(ax.type) != 0:
                print(f"[!] {name}: not a keyboard action")
                continue
            # keep the slot the action already uses
            slot = "positive" if getattr(ax, "positiveButton", "") else (
                "negative" if getattr(ax, "negativeButton", "") else "positive")
            if getattr(ax, ATTR[slot]) != key:
                setattr(ax, ATTR[slot], key)
                changed += 1
            print(f"     {name:16} {slot} -> {key or '(unbound)'}")
        im.save()
        return changed

    res = U.patch_maindata(data, mut)
    print(f"[OK] Applied {res['changed']} change(s).")


def cmd_reset(args):
    data = U.resolve_data_dir(args.data)
    backup = os.path.join(data, "mainData.orig")
    if not os.path.isfile(backup):
        sys.exit("No mainData.orig backup exists (nothing has been patched yet).")
    import shutil
    shutil.copy2(backup, os.path.join(data, "mainData"))
    print(f"[OK] Restored mainData from {backup}")


def main():
    ap = argparse.ArgumentParser(description="Remap Grand Truck Simulator keyboard controls")
    ap.add_argument("--data", default=None, help="folder containing mainData (default: work/Data)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("dump"); d.add_argument("--out"); d.set_defaults(func=cmd_dump)
    s = sub.add_parser("show"); s.set_defaults(func=cmd_show)
    a = sub.add_parser("apply")
    a.add_argument("file", nargs="?"); a.add_argument("--dry-run", action="store_true")
    a.set_defaults(func=cmd_apply)
    t = sub.add_parser("set"); t.add_argument("pairs", nargs="+"); t.set_defaults(func=cmd_set)
    r = sub.add_parser("reset"); r.set_defaults(func=cmd_reset)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
