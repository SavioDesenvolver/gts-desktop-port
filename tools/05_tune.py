#!/usr/bin/env python3
"""
05_tune.py - Apply a desktop performance profile to the game's quality settings
and emit recommended PlayerPrefs defaults.

What it changes inside mainData:
  * QualitySettings  -> pixelLightCount, shadow distance/resolution, LOD bias,
                        texture quality, anti-aliasing, vSync, shadow mode,
                        starting quality level.
  * PlayerSettings   -> fullscreen / native resolution / run-in-background /
                        resizable window / no resolution dialog.

It also writes config/playerprefs.json, which the launcher (or packaging
script) copies into the game's PlayerPrefs store on first run so the game
starts in keyboard/PC mode with the right graphics toggles.

  python tools/05_tune.py --profile balanced
  python tools/05_tune.py --profile performance --data work/Data
  python tools/05_tune.py --show

Profiles: quality | balanced | performance | potato
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_unity4 as U

# shadows: 0=off 1=hard-only 2=all ; textureQuality: 0=full 1=half 2=quarter
# shadowResolution: 0=low 1=med 2=high 3=veryhigh
PROFILES = {
    "quality": {
        "current": 2,
        "levels": [
            dict(pixelLightCount=6,  shadowDistance=90.0,  lodBias=1.5, textureQuality=2, antiAliasing=0, shadows=1, shadowResolution=1),
            dict(pixelLightCount=10, shadowDistance=120.0, lodBias=2.0, textureQuality=1, antiAliasing=2, shadows=2, shadowResolution=2),
            dict(pixelLightCount=16, shadowDistance=160.0, lodBias=2.5, textureQuality=0, antiAliasing=4, shadows=2, shadowResolution=3),
        ],
        "prefs": {"textures": "Hi", "resolution": "Hi", "shadows": "on",
                  "trafficOn": 1, "fogOn": 1, "projectorsOn": 1, "limitedFPS": 0},
    },
    "balanced": {
        "current": 2,
        "levels": [
            dict(pixelLightCount=4, shadowDistance=50.0,  lodBias=1.1, textureQuality=2, antiAliasing=0, shadows=0, shadowResolution=1),
            dict(pixelLightCount=6, shadowDistance=90.0,  lodBias=1.4, textureQuality=1, antiAliasing=0, shadows=2, shadowResolution=2),
            dict(pixelLightCount=8, shadowDistance=120.0, lodBias=1.6, textureQuality=0, antiAliasing=0, shadows=2, shadowResolution=2),
        ],
        "prefs": {"textures": "Hi", "resolution": "Hi", "shadows": "on",
                  "trafficOn": 1, "fogOn": 1, "projectorsOn": 0, "limitedFPS": 0},
    },
    "performance": {
        "current": 1,
        "levels": [
            dict(pixelLightCount=2, shadowDistance=35.0,  lodBias=1.0, textureQuality=2, antiAliasing=0, shadows=0, shadowResolution=0),
            dict(pixelLightCount=4, shadowDistance=60.0,  lodBias=1.2, textureQuality=2, antiAliasing=0, shadows=1, shadowResolution=1),
            dict(pixelLightCount=6, shadowDistance=90.0,  lodBias=1.4, textureQuality=1, antiAliasing=0, shadows=2, shadowResolution=1),
        ],
        "prefs": {"textures": "Med", "resolution": "Med", "shadows": "on",
                  "trafficOn": 1, "fogOn": 1, "projectorsOn": 0, "limitedFPS": 0},
    },
    "potato": {
        "current": 0,
        "levels": [
            dict(pixelLightCount=1, shadowDistance=25.0,  lodBias=1.0, textureQuality=2, antiAliasing=0, shadows=0, shadowResolution=0),
            dict(pixelLightCount=2, shadowDistance=40.0,  lodBias=1.0, textureQuality=2, antiAliasing=0, shadows=0, shadowResolution=0),
            dict(pixelLightCount=4, shadowDistance=60.0,  lodBias=1.2, textureQuality=2, antiAliasing=0, shadows=1, shadowResolution=1),
        ],
        "prefs": {"textures": "Lo", "resolution": "Lo", "shadows": "off",
                  "trafficOn": 0, "fogOn": 0, "projectorsOn": 0, "limitedFPS": 0},
    },
}

QUALITY_FIELDS = ["pixelLightCount", "shadowDistance", "lodBias", "textureQuality",
                  "antiAliasing", "shadows", "shadowResolution", "anisotropicTextures",
                  "maximumLODLevel", "vSyncCount"]


def show(data_dir):
    UnityPy = U.load_unitypy()
    env = UnityPy.load(os.path.join(data_dir, "mainData"))
    q = U.find_object(env, "QualitySettings")
    if q is None:
        sys.exit("QualitySettings not found")
    d = q.read()
    print(f"current quality level: {d.m_CurrentQuality}")
    for i, lv in enumerate(d.m_QualitySettings):
        vals = {f: getattr(lv, f, None) for f in QUALITY_FIELDS}
        print(f"  [{i}] {getattr(lv,'name','?'):10} {vals}")


def apply_profile(data_dir, profile_name, dry_run=False):
    prof = PROFILES[profile_name]
    changed = {"quality": 0, "player": 0}

    def mut(env):
        q = U.find_object(env, "QualitySettings")
        if q is not None:
            d = q.read()
            d.m_CurrentQuality = prof["current"]
            for i, lv in enumerate(d.m_QualitySettings):
                spec = prof["levels"][min(i, len(prof["levels"]) - 1)]
                for field, val in spec.items():
                    if hasattr(lv, field):
                        cur = getattr(lv, field)
                        if cur != val:
                            setattr(lv, field, val)
                            changed["quality"] += 1
                if hasattr(lv, "vSyncCount"):
                    if getattr(lv, "vSyncCount") != 0:
                        lv.vSyncCount = 0
                        changed["quality"] += 1
            d.save()

        p = U.find_object(env, "PlayerSettings")
        if p is not None:
            d = p.read()
            want = dict(defaultIsFullScreen=True, defaultIsNativeResolution=True,
                        runInBackground=True, resizableWindow=True,
                        displayResolutionDialog=0, forceSingleInstance=False,
                        defaultScreenWidth=1280, defaultScreenHeight=720)
            for k, v in want.items():
                if hasattr(d, k) and getattr(d, k) != v:
                    try:
                        setattr(d, k, v)
                        changed["player"] += 1
                    except Exception:
                        pass
            d.save()
        return changed["quality"] + changed["player"]

    res = U.patch_maindata(data_dir, mut, dry_run=dry_run)
    return prof, res, changed


def write_prefs(prof, path):
    prefs = {
        "_comment": ("Seed these before first launch. isKeyboard=1 forces keyboard mode; "
                     "Direccion=volante makes LevelManager enable the keyboard InputManager "
                     "branch; limitedFPS=0 removes the 25 fps cap (pair with 06_patch_fps.py)."),
        "int": {
            "isKeyboard": 1,
            "notFirstBoot": 1,
            "nativeWidth": 1920,
            "nativeHeight": 1080,
            "ResoUserSaved": 1,
            "limitedFPS": int(prof["prefs"].get("limitedFPS", 0)),
            "trafficOn": int(prof["prefs"].get("trafficOn", 1)),
            "fogOn": int(prof["prefs"].get("fogOn", 1)),
            "lightsOn": 2,
            "projectorsOn": int(prof["prefs"].get("projectorsOn", 0)),
            "vegetationOn": 1,
            "music": 1,
            "pcVersion": 0,
        },
        "string": {
            "Direccion": "volante",
            "CamCockpitControl": "swipe",
            "textures": prof["prefs"].get("textures", "Hi"),
            "resolution": prof["prefs"].get("resolution", "Hi"),
            "shadows": prof["prefs"].get("shadows", "on"),
            "language": "Portuguese",
        },
        "float": {
            "sensivityArrows": 0.5,
            "sensivityVolante": 0.5,
            "sensivityJoystick": 0.5,
            "sensivityTilt": 0.5,
        },
    }
    U.dump_json(path, prefs)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=None)
    ap.add_argument("--profile", choices=list(PROFILES), default="balanced")
    ap.add_argument("--prefs-out", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--show", action="store_true")
    args = ap.parse_args()

    data = U.resolve_data_dir(args.data)
    if args.show:
        show(data)
        return

    prof, res, changed = apply_profile(data, args.profile, args.dry_run)
    verb = "Would patch" if args.dry_run else "Patched"
    print(f"[OK] profile '{args.profile}': {verb} {changed['quality']} quality field(s), "
          f"{changed['player']} player setting(s) in {data}")

    prefs_path = args.prefs_out or os.path.join(U.ensure_config_dir(), "playerprefs.json")
    write_prefs(prof, prefs_path)
    print(f"[OK] recommended PlayerPrefs -> {prefs_path}")
    print("     seed them before launch (isKeyboard, Direccion=volante, limitedFPS=0, ...)")


if __name__ == "__main__":
    main()
