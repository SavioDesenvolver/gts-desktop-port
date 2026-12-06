"""
_test_colors.py - troca _MainTex de materiais por uma textura solida para
descobrir qual material desenha uma area da tela.

Uso:
  python tools/_test_colors.py AsphaltCloseups0106_7_S=color_green texturaTerreno=color_red
  python tools/_test_colors.py --revert
"""
from __future__ import annotations

import os
import shutil
import sys

import UnityPy

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "game", "GTS_Data")
TARGET_FILE = "sharedassets1.assets"
BACKUP = os.path.join(DATA, TARGET_FILE + ".pretest")


def tex_pptr(env, name):
    for o in env.objects:
        if o.type.name != "Texture2D":
            continue
        if o.assets_file.name != TARGET_FILE:
            continue
        try:
            d = o.read()
        except Exception:
            continue
        if d.m_Name == name:
            return {"m_FileID": 0, "m_PathID": o.path_id}
    return None


def _name(pair):
    first = pair[0]
    if isinstance(first, dict):
        return first.get("name", "")
    return getattr(first, "name", str(first))


def apply(pairs):
    env = UnityPy.load(DATA)
    changed = 0
    for mat_name, tex_name in pairs:
        pptr = tex_pptr(env, tex_name)
        if pptr is None:
            print(f"[!] textura nao encontrada: {tex_name}")
            continue
        found = False
        for o in env.objects:
            if o.type.name != "Material" or o.assets_file.name != TARGET_FILE:
                continue
            try:
                tree = o.read_typetree()
            except Exception:
                continue
            if tree.get("m_Name") != mat_name:
                continue
            tex = tree.setdefault("m_SavedProperties", {}).setdefault("m_TexEnvs", [])
            slot = None
            for i, p in enumerate(tex):
                if _name(p) == "_MainTex":
                    slot = i
                    break
            entry = {"m_Scale": {"x": 1, "y": 1}, "m_Offset": {"x": 0, "y": 0},
                     "m_Texture": dict(pptr)}
            if slot is None:
                tex.append([{"name": "_MainTex"}, entry])
            else:
                tex[slot] = [{"name": "_MainTex"}, entry]
            o.save_typetree(tree)
            found = True
            changed += 1
            print(f"[OK] {mat_name}._MainTex -> {tex_name}")
        if not found:
            print(f"[!] material nao encontrado: {mat_name}")

    if not changed:
        return

    sf = None
    for o in env.objects:
        if o.assets_file.name == TARGET_FILE:
            sf = o.assets_file
            break
    if sf is None:
        sys.exit("assets file nao encontrado")

    if not os.path.exists(BACKUP):
        shutil.copy2(os.path.join(DATA, TARGET_FILE), BACKUP)
    payload = sf.save()
    with open(os.path.join(DATA, TARGET_FILE), "wb") as fh:
        fh.write(payload)
    print(f"[OK] gravado {TARGET_FILE} (backup {os.path.basename(BACKUP)})")


def revert():
    if not os.path.exists(BACKUP):
        sys.exit("sem backup .pretest")
    shutil.copy2(BACKUP, os.path.join(DATA, TARGET_FILE))
    os.remove(BACKUP)
    print("[OK] revertido")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--revert":
        revert()
    else:
        pairs = []
        for a in sys.argv[1:]:
            if "=" in a:
                m, t = a.split("=", 1)
                pairs.append((m.strip(), t.strip()))
        if not pairs:
            sys.exit(__doc__)
        apply(pairs)
