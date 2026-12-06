#!/usr/bin/env python3
"""
03_export_assets.py - Export the game's assets to a plain folder so they can be
re-imported into a native Unity 4.6.8f1 desktop project.

Android builds store 85 textures as ETC1 (ETC_RGB4), which desktop GPUs cannot
sample, and ship GLES shader variants.  Re-importing the assets on the desktop
platform is therefore required for a correct native build.  This tool exports:

  Textures -> PNG  (ETC1 / ETC2 / RGBA4444 / ARGB32 ... all decoded)
  Meshes   -> OBJ
  Audio    -> OGG/WAV when decodable (best effort)
  Text     -> .txt

  python tools/03_export_assets.py                 # everything
  python tools/03_export_assets.py --types textures
  python tools/03_export_assets.py --limit 20 --types textures,meshes
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import UnityPy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATA = os.path.join(ROOT, "work", "Data")
DEFAULT_OUT = os.path.join(ROOT, "desktop", "Assets", "Extracted")

_bad = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe(name: str, fallback: str) -> str:
    name = (name or "").strip()
    name = _bad.sub("_", name)
    name = name.strip(". ")
    if not name:
        name = fallback
    return name[:120]


def serialized_files(data):
    for n in sorted(os.listdir(data)):
        p = os.path.join(data, n)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                h = f.read(40)
            if b"4.6.8f1" in h:
                yield n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=DEFAULT_DATA)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--types", default="textures,meshes,audio,text")
    ap.add_argument("--limit", type=int, default=0, help="max objects per type (0 = all)")
    args = ap.parse_args()
    want = {t.strip() for t in args.types.split(",") if t.strip()}

    for sub in ("Textures", "Meshes", "Audio", "Text"):
        os.makedirs(os.path.join(args.out, sub), exist_ok=True)

    manifest = []
    counts = {k: 0 for k in ("Texture2D", "Mesh", "AudioClip", "TextAsset")}
    fails = {k: 0 for k in counts}
    seen = set()

    for n in serialized_files(args.data):
        try:
            env = UnityPy.load(os.path.join(args.data, n))
        except Exception as e:
            print(f"[!] {n}: {type(e).__name__}")
            continue
        for obj in env.objects:
            t = obj.type.name
            if t not in counts:
                continue
            if (t == "Texture2D" and "textures" not in want) or \
               (t == "Mesh" and "meshes" not in want) or \
               (t == "AudioClip" and "audio" not in want) or \
               (t == "TextAsset" and "text" not in want):
                continue
            if args.limit and counts[t] >= args.limit:
                continue
            key = (n, obj.path_id)
            if key in seen:
                continue
            seen.add(key)
            try:
                d = obj.read()
            except Exception:
                fails[t] += 1
                continue
            name = safe(getattr(d, "m_Name", "") or getattr(d, "name", ""), f"{t}_{obj.path_id}")
            try:
                if t == "Texture2D":
                    img = d.image
                    sub = "Textures"; ext = ".png"
                    path = os.path.join(args.out, sub, f"{name}__{obj.path_id}.png")
                    img.save(path)
                    meta = {"width": img.size[0], "height": img.size[1],
                            "format": int(getattr(d, "m_TextureFormat", -1))}
                elif t == "Mesh":
                    obj_text = d.export()
                    if not isinstance(obj_text, str):
                        raise ValueError("mesh export returned non-string")
                    path = os.path.join(args.out, "Meshes", f"{name}__{obj.path_id}.obj")
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(obj_text)
                    sub = "Meshes"; ext = ".obj"; meta = {"vertices": obj_text.count("\nv ")}
                elif t == "TextAsset":
                    txt = getattr(d, "m_Script", "")
                    path = os.path.join(args.out, "Text", f"{name}__{obj.path_id}.txt")
                    with open(path, "w", encoding="utf-8", errors="replace") as f:
                        f.write(str(txt))
                    sub = "Text"; ext = ".txt"; meta = {}
                else:  # AudioClip
                    samples = getattr(d, "samples", None)
                    if not isinstance(samples, dict):
                        raise ValueError("no decodable samples")
                    sub = "Audio"
                    for sk, sv in samples.items():
                        magic = sv[:4]
                        ext = ".ogg" if magic == b"OggS" else (".wav" if magic == b"RIFF" else ".bin")
                        path = os.path.join(args.out, sub, f"{safe(sk, name)}__{obj.path_id}{ext}")
                        with open(path, "wb") as f:
                            f.write(sv)
                        manifest.append({"type": t, "name": sk, "file": n,
                                         "path_id": obj.path_id, "out": path})
                    counts[t] += 1
                    continue
            except Exception as e:
                fails[t] += 1
                continue

            counts[t] += 1
            manifest.append({"type": t, "name": name, "file": n, "path_id": obj.path_id,
                             "out": path, **meta})
            if sum(counts.values()) % 100 == 0:
                print(f"  ... {counts}")

    mpath = os.path.join(args.out, "export_manifest.json")
    with open(mpath, "w", encoding="utf-8") as f:
        json.dump({"counts": counts, "failed": fails, "assets": manifest},
                  f, indent=2, ensure_ascii=False)
    print(f"[OK] exported: {counts}  failed-read: {fails}")
    print(f"[OK] manifest -> {mpath}")


if __name__ == "__main__":
    main()
