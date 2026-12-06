#!/usr/bin/env python3
"""
02_inventory.py - Produce a machine-readable inventory of the game's assets.

  python tools/02_inventory.py [--data DIR] [--out config/asset_inventory.json]
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import UnityPy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATA = os.path.join(ROOT, "work", "Data")

TEXFMT = {
    1: "Alpha8", 2: "ARGB4444", 3: "RGB24", 4: "RGBA32", 5: "ARGB32",
    7: "RGB565", 10: "DXT1", 12: "DXT5", 13: "RGBA4444", 14: "BGRA32",
    30: "PVRTC_RGB2", 31: "PVRTC_RGBA2", 32: "PVRTC_RGB4", 33: "PVRTC_RGBA4",
    34: "ETC_RGB4", 47: "ETC2_RGB", 48: "ETC2_RGBA1", 49: "ETC2_RGBA8",
}


def serialized_files(data):
    out = []
    for n in sorted(os.listdir(data)):
        p = os.path.join(data, n)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                h = f.read(40)
            if b"4.6.8f1" in h:
                out.append(n)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=DEFAULT_DATA)
    ap.add_argument("--out", default=os.path.join(ROOT, "config", "asset_inventory.json"))
    args = ap.parse_args()
    data = args.data

    files = serialized_files(data)
    types = collections.Counter()
    texfmt = collections.Counter()
    audio = collections.Counter()
    shaders = set()
    scenes = []
    scripts = 0
    errors = 0

    for n in files:
        try:
            env = UnityPy.load(os.path.join(data, n))
        except Exception:
            errors += 1
            continue
        for obj in env.objects:
            t = obj.type.name
            types[t] += 1
            try:
                if t == "Texture2D":
                    d = obj.read()
                    texfmt[TEXFMT.get(int(getattr(d, "m_TextureFormat", -1)),
                                      f"fmt={getattr(d,'m_TextureFormat',-1)}")] += 1
                elif t == "AudioClip":
                    d = obj.read()
                    audio[str(getattr(d, "m_Type", "?"))] += 1
                elif t == "Shader":
                    shaders.add(getattr(obj.read(), "m_Name", "") or "")
                elif t == "MonoScript":
                    scripts += 1
            except Exception:
                pass

    # scene order from BuildSettings
    try:
        env = UnityPy.load(os.path.join(data, "mainData"))
        for obj in env.objects:
            if obj.type.name == "BuildSettings":
                for lv in obj.read().levels:
                    scenes.append(getattr(lv, "m_Name", str(lv)))
    except Exception:
        pass

    inv = {
        "unity_version": "4.6.8f1",
        "target_platform": "Android (GLES 2.0)",
        "serialized_files": len(files),
        "parse_errors": errors,
        "scene_order": scenes,
        "object_types": dict(types.most_common()),
        "texture_formats": dict(texfmt.most_common()),
        "audio_types": dict(audio.most_common()),
        "shader_names": sorted(s for s in shaders if s),
        "monoscripts": scripts,
    }
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(inv, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"[OK] {len(files)} serialized files, {errors} parse errors -> {args.out}")
    print("  scenes :", " -> ".join(scenes) if scenes else "(unknown)")
    print("  objects:", ", ".join(f"{k}={v}" for k, v in list(types.most_common(8))))
    print("  textures:", ", ".join(f"{k}={v}" for k, v in texfmt.most_common()))
    print("  shaders :", len(shaders))


if __name__ == "__main__":
    main()
