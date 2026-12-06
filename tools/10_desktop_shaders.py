"""
10_desktop_shaders.py - troca shaders GLES por equivalentes desktop.

O APK guarda os shaders compilados apenas para GLES; o player Windows nao
consegue usa-los e cai no shader de erro (rosa) ou no shader padrao.  Nao e
possivel recompilar sem o editor licenciado, mas o proprio Unity 4.6 instala
os shaders embutidos ja compilados para desktop em
"Data/Resources/unity_builtin_extra".

Esta ferramenta copia o typetree desses shaders desktop para o lugar dos
shaders do jogo (mesmo path id), mantendo as referencias dos materiais.

  python tools/10_desktop_shaders.py --show
  python tools/10_desktop_shaders.py --data game/GTS_Data
  python tools/10_desktop_shaders.py --data game/GTS_Data --only sharedassets0.assets
  python tools/10_desktop_shaders.py --data game/GTS_Data --revert
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_unity4 as U

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_BUILTIN = os.path.join(
    os.environ.get("UNITY46", r"C:\Users\savio\Unity46"),
    "Data", "Resources", "unity_builtin_extra",
)
BACKUP_EXT = ".gles"

SKIP_NAMES = {"unity default resources", "unity_builtin_extra"}
SKIP_SUFFIXES = (".android", ".gles", ".orig", ".bak", ".resS", ".world", ".test")

# mapeamentos seguros: mesmo shader, agora na versao compilada para desktop
SAFE_EXACT = {
    "Unlit-Alpha": "Unlit-Alpha",
    "Mobile-Diffuse": "Mobile-Diffuse",
    "Mobile-VertexLit": "Mobile-VertexLit",
    "Mobile-Particle-Add": "Mobile-Particle-Add",
    "Mobile-Particle-Alpha": "Mobile-Particle-Alpha",
    "Particle Add": "Particle Add",
    "Particle Alpha Blend": "Particle Alpha Blend",
    "Alpha-VertexLit": "Alpha-VertexLit",
    "Alpha-Diffuse": "Alpha-Diffuse",
    "Illumin-Diffuse": "Illumin-Diffuse",
    # shaders 3D do jogo sem versao desktop identica: aproximacoes
    "Additive": "Particle Add",
    "CarPaintReflectiveSpec": "Reflect-BumpSpec",
    "CarPaintReflective": "Reflect-Diffuse",
    "TextureBlendx3": "Mobile-Diffuse",
    "WaterPlus_Mobile_Lite": "Mobile-Diffuse",
    "Projector Multiply": "Particle Multiply",
}

# mapeamentos por aproximacao exclusivos do modo --all
AGGRESSIVE_EXACT = {
    "": "",
}

# prefixos (UI do NGUI) -- so com --all
PREFIX = {
    "Unlit - Transparent Colored": "UI-Unlit-Transparent",
    "Unlit - Premultiplied Colored": "UI-Unlit-Transparent",
    "Unlit - Transparent Packed": "UI-Unlit-Transparent",
    "Unlit - Text": "UI-Unlit-Text",
    "Hidden/Unlit/Transparent Colored": "UI-Unlit-Transparent",
    "Hidden/Unlit/Premultiplied Colored": "UI-Unlit-Transparent",
}

# UI do NGUI segura: somente os atlas transparentes (nao mexe em texto/fonte)
UI_PREFIX = {
    "Unlit - Transparent Colored": "UI-Unlit-Transparent",
    "Unlit - Premultiplied Colored": "UI-Unlit-Transparent",
}


def target_for(name: str, aggressive: bool = False, ui: bool = False) -> str | None:
    if name in SAFE_EXACT:
        return SAFE_EXACT[name]
    if ui:
        for pref, dst in UI_PREFIX.items():
            if name.startswith(pref):
                return dst
    if aggressive:
        if name in AGGRESSIVE_EXACT:
            return AGGRESSIVE_EXACT[name] or None
        for pref, dst in PREFIX.items():
            if name.startswith(pref):
                return dst
    return None


def load_builtin(path: str) -> dict:
    UnityPy = U.load_unitypy()
    env = UnityPy.load(path)
    out = {}
    for obj in env.objects:
        if obj.type.name != "Shader":
            continue
        tree = obj.read_typetree()
        out[tree.get("m_Name", "")] = tree
    return out


def show(data_dir: str, builtin_path: str, aggressive: bool = False,
         ui: bool = False) -> None:
    builtin = load_builtin(builtin_path)
    UnityPy = U.load_unitypy()
    env = UnityPy.load(data_dir)
    print(f"Shaders desktop disponiveis: {len(builtin)}")
    for obj in env.objects:
        if obj.type.name != "Shader":
            continue
        base = os.path.basename(obj.assets_file.name)
        if base in SKIP_NAMES or base.lower().endswith(SKIP_SUFFIXES):
            continue
        tree = obj.read_typetree()
        name = tree.get("m_Name", "")
        dst = target_for(name, aggressive, ui)
        flag = f"-> {dst}" if dst else "(sem equivalente)"
        print(f'{base:44} {name or "<vazio>":36} {flag}')


def run(data_dir: str, builtin_path: str, only: str | None, dry_run: bool,
        aggressive: bool = False, ui: bool = False) -> dict:
    builtin = load_builtin(builtin_path)
    UnityPy = U.load_unitypy()
    env = UnityPy.load(data_dir)

    replaced = 0
    missing = []
    changed_files: dict[str, object] = {}
    details = []

    for obj in env.objects:
        if obj.type.name != "Shader":
            continue
        base = os.path.basename(obj.assets_file.name)
        if base in SKIP_NAMES or base.lower().endswith(SKIP_SUFFIXES):
            continue
        if only and base != only:
            continue
        tree = obj.read_typetree()
        name = tree.get("m_Name", "")
        dst = target_for(name, aggressive, ui)
        if not dst:
            missing.append((base, name))
            continue
        src_tree = builtin.get(dst)
        if src_tree is None:
            missing.append((base, name + f" (faltou {dst})"))
            continue
        if not dry_run:
            import copy
            new_tree = copy.deepcopy(src_tree)
            obj.save_typetree(new_tree)
        replaced += 1
        changed_files[obj.assets_file.name] = obj.assets_file
        details.append(f"  {base}: {name or '<vazio>'} -> {dst}")

    if not dry_run:
        for fname, sf in changed_files.items():
            original = os.path.join(data_dir, os.path.basename(fname))
            backup = original + BACKUP_EXT
            if not os.path.exists(backup):
                shutil.copy2(original, backup)
            payload = sf.save()
            with open(original, "wb") as fh:
                fh.write(payload)

    return {"replaced": replaced, "files": len(changed_files),
            "missing": missing, "details": details, "dry_run": dry_run}


def revert(data_dir: str) -> int:
    n = 0
    for dirpath, _dirs, files in os.walk(data_dir):
        for fn in files:
            if not fn.endswith(BACKUP_EXT):
                continue
            bak = os.path.join(dirpath, fn)
            original = bak[: -len(BACKUP_EXT)]
            shutil.copy2(bak, original)
            os.remove(bak)
            n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser(description="Troca shaders GLES por equivalentes desktop")
    ap.add_argument("--data", default=None)
    ap.add_argument("--builtin", default=DEFAULT_BUILTIN,
                    help="unity_builtin_extra do editor (shaders desktop)")
    ap.add_argument("--only", default=None, help="processa apenas um arquivo (nome base)")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--revert", action="store_true")
    ap.add_argument("--all", action="store_true",
                    help="inclui mapeamentos por aproximacao (car paint, UI NGUI, etc.)")
    ap.add_argument("--ui", action="store_true",
                    help="EXPERIMENTAL/PERIGOSO: mapeia os atlas de UI. Quebrou os "
                         "textos/icones do NGUI (caixas pretas) e foi revertido; "
                         "use tools/_revert_ui.py se testar.")
    args = ap.parse_args()

    data = U.resolve_data_dir(args.data)

    if args.revert:
        print(f"Revertidos {revert(data)} arquivo(s) a partir de backups .gles")
        return 0

    if not os.path.isfile(args.builtin):
        sys.exit(f"unity_builtin_extra nao encontrado: {args.builtin}")

    if args.show:
        show(data, args.builtin, args.all, args.ui)
        return 0

    res = run(data, args.builtin, args.only, args.dry_run, args.all, args.ui)
    print(f"Shaders substituidos: {res['replaced']} em {res['files']} arquivo(s)"
          + (" (dry-run)" if res["dry_run"] else ""))
    for line in res["details"]:
        print(line)
    if res["missing"]:
        print("Sem equivalente:")
        for base, name in res["missing"]:
            print(f"  {base}: {name or '<vazio>'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
