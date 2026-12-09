#!/usr/bin/env python3
"""14_audit_mats.py - audit every material reachable from a renderer.

Flags the situations that produce the visual bugs on desktop:

  * shader invalid / not a shader this desktop build can run
  * opaque shader + texture with meaningful alpha  (solid quads)
  * material with no _MainTex
  * _Color almost black (object renders as a silhouette)

Usage:
  python tools\\14_audit_mats.py                        # report on the table
  python tools\\14_audit_mats.py --data game\\GTS_Data
  python tools\\14_audit_mats.py --json out.json
  python tools\\14_audit_mats.py --match Fuel|Station  # so materiais desses objetos
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_unity4 as U  # noqa: E402

SKIP_SUFFIXES = (".android", ".gles", ".world", ".alpha", ".orig", ".bak",
                 ".resS", ".tmp", ".preui")

OPAQUE_SHADERS = {"Normal-Diffuse", "Diffuse", "VertexLit", "Normal-VertexLit",
                  "Specular", "Reflect-Diffuse", "Reflective/Diffuse",
                  "Mobile/Diffuse", "Mobile/VertexLit"}

KNOWN_DESKTOP = OPAQUE_SHADERS | {
    "Alpha-Diffuse", "Alpha-VertexLit", "AlphaTest-Diffuse",
    "AlphaTest-VertexLit", "Particle Add", "Particle Alpha",
    "Particle Multiply", "Particle Add Multiply", "Particle Add Soft",
    "Unlit/Texture", "Unlit/Color", "Skybox/Procedural",
    "Skybox/6 Sided", "Transparent/Diffuse",
}


def prop_name(pair) -> str:
    first = pair[0]
    return first.get("name") if isinstance(first, dict) else getattr(first, "name", str(first))


def alpha_fraction(tex_pptr) -> float:
    try:
        img = tex_pptr.read().image
    except Exception:
        return 0.0
    if img is None or getattr(img, "mode", "") not in ("RGBA", "LA", "P"):
        return 0.0
    img = img.convert("RGBA")
    if img.size[0] * img.size[1] > 1024 * 1024:
        img = img.resize((256, 256))
    hist = img.getchannel("A").histogram()
    total = sum(hist) or 1
    return sum(hist[:32]) / total


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=None)
    ap.add_argument("--json", default=None, help="grava o relatorio em json")
    ap.add_argument("--match", default=None,
                    help="regex: so mostra materiais usados por objetos com esse nome")
    args = ap.parse_args()

    UnityPy = U.load_unitypy()
    data = U.resolve_data_dir(args.data)
    env = UnityPy.load(data)
    pattern = re.compile(args.match, re.I) if args.match else None

    users: dict[tuple[str, int], set[str]] = defaultdict(set)
    info: dict[tuple[str, int], dict] = {}
    scanned = 0

    for obj in env.objects:
        if obj.type.name not in ("MeshRenderer", "SkinnedMeshRenderer"):
            continue
        base = os.path.basename(obj.assets_file.name)
        if base.lower().endswith(SKIP_SUFFIXES):
            continue
        try:
            d = obj.read()
            owner = d.m_GameObject.read().m_Name
        except Exception:
            continue
        scanned += 1
        for m in (getattr(d, "m_Materials", None) or []):
            try:
                mat = m.read()
                key = (os.path.basename(mat.assets_file.name), m.path_id)
            except Exception:
                continue
            users[key].add(owner)
            if key in info:
                continue
            shader = "?"
            try:
                shader = mat.m_Shader.read().m_Name
            except Exception:
                pass
            props = mat.m_SavedProperties
            texenv = list(props.m_TexEnvs or [])
            main = next((p for p in texenv if prop_name(p) == "_MainTex"), None)
            tex_pid = 0
            tex_name = ""
            alpha = 0.0
            if main is not None:
                tex_pptr = main[1].m_Texture if hasattr(main[1], "m_Texture") else None
                tex_pid = getattr(tex_pptr, "path_id", 0) or 0
                if tex_pptr is not None and tex_pid:
                    try:
                        tex_name = tex_pptr.read().m_Name
                    except Exception:
                        pass
                    alpha = alpha_fraction(tex_pptr)
            color = None
            for c in (props.m_Colors or []):
                if prop_name(c) == "_Color":
                    v = c[1]
                    color = (round(v.r, 3), round(v.g, 3), round(v.b, 3), round(v.a, 3))
            flags = []
            if shader in ("?", "", "Hidden/InternalErrorShader"):
                flags.append("SHADER-INVALIDO")
            elif shader not in KNOWN_DESKTOP:
                flags.append("SHADER-NAO-DESKTOP")
            if shader in OPAQUE_SHADERS and alpha > 0.10:
                flags.append(f"ALFA-EM-OPACO({alpha:.0%})")
            if main is None:
                flags.append("SEM-MAINTEX")
            if color and max(color[:3]) < 0.06:
                flags.append("COR-PRETA")
            info[key] = {
                "file": key[0], "path_id": key[1], "name": mat.m_Name,
                "shader": shader, "tex": tex_name, "tex_pid": tex_pid,
                "alpha": round(alpha, 3), "color": color, "flags": flags,
            }

    rows = []
    for key, owners in users.items():
        if pattern and not any(pattern.search(o) for o in owners):
            continue
        r = dict(info[key])
        r["users"] = len(owners)
        r["examples"] = sorted(owners)[:5]
        if pattern:
            r["examples"] = sorted(o for o in owners if pattern.search(o))[:8]
        rows.append(r)

    rows.sort(key=lambda r: (-len(r["flags"]), -r["users"], r["name"].lower()))
    problem = [r for r in rows if r["flags"]]
    print(f"renderers lidos: {scanned}   materiais usados: {len(rows)}   "
          f"com alerta: {len(problem)}\n")
    for r in rows:
        if not r["flags"] and not pattern:
            continue
        tag = ",".join(r["flags"]) if r["flags"] else "sem-alerta"
        print(f"[{tag}] {r['name']}  ({r['shader']})  users={r['users']}  "
              f"tex={r['tex'] or r['tex_pid']}  {r['file']} pid={r['path_id']}")
        if r["examples"]:
            print(f"    objetos: {', '.join(r['examples'])}")
        if r["color"]:
            print(f"    _Color: {r['color']}")

    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, indent=2, ensure_ascii=False)
        print(f"\n-> {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
