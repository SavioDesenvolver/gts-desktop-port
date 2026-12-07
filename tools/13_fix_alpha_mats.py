"""
13_fix_alpha_mats.py - corrige materiais com textura transparente mas shader opaco.

Dois materiais do APK usam texturas com alfa (arvore/vidro) mas foram
serializados com shader opaco. No Android o driver GLES ignorava o alfa; no
desktop o resultado sao retangulos opacos (verde/preto no arco de folhagem e
vidro preto no "anchor").

Alvos:
  * AtlasTrees (shader Normal-Diffuse) -> AlphaTest-Diffuse (cutout, ideal p/ folhagem)
  * anchor     (shader Normal-Diffuse) -> Alpha-VertexLit  (vidro transparente)

O shader alvo e sempre resolvido para um objeto Shader desktop existente em
"Resources/unity_builtin_extra" (ou, se houver, um material do mesmo arquivo
que ja use o shader desejado). Nada de compilar shader novo.

Os arquivos alterados ganham backup "<nome>.alpha" e podem ser revertidos.

Uso:
  python tools/13_fix_alpha_mats.py --show
  python tools/13_fix_alpha_mats.py --data game/GTS_Data
  python tools/13_fix_alpha_mats.py --data game/GTS_Data --revert
"""
from __future__ import annotations

import argparse
import copy
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_unity4 as U

BACKUP_EXT = ".alpha"
SKIP_NAMES = {"unity default resources", "unity_builtin_extra"}
SKIP_SUFFIXES = (".android", ".gles", ".orig", ".bak", ".world", ".alpha",
                 ".resS", ".test", ".preui")

# (nome do material, shader atual, shader alvo)
TARGETS = [
    ("AtlasTrees", "Normal-Diffuse", "AlphaTest-Diffuse"),
    ("anchor", "Normal-Diffuse", "Alpha-VertexLit"),
]


def _shader_name(obj) -> str:
    try:
        return obj.read().m_Shader.read().m_Name or ""
    except Exception:
        return "?"


def _file_key(obj) -> str:
    return os.path.basename(obj.assets_file.name)


def _collect(env):
    """Indexa materiais e shaders disponiveis."""
    mats = []
    shaders = {}          # (arquivo, nome) -> path_id
    mat_by_file = {}      # arquivo -> {nome_shader: m_Shader PPtr}
    for obj in env.objects:
        base = _file_key(obj)
        if base.lower().endswith(SKIP_SUFFIXES):
            continue
        if obj.type.name == "Shader":
            try:
                nm = obj.read().m_Name or ""
            except Exception:
                continue
            shaders[(base, nm)] = obj.path_id
        elif obj.type.name == "Material":
            try:
                tree = obj.read_typetree()
            except Exception:
                continue
            sh = _shader_name(obj)
            mats.append((obj, base, tree, sh))
            mat_by_file.setdefault(base, {}).setdefault(sh, tree.get("m_Shader"))
    return mats, shaders, mat_by_file


def _builtin_ptr(obj, shader_pid):
    """Monta um PPtr para o shader dentro do unity_builtin_extra externo."""
    for i, ext in enumerate(obj.assets_file.externals, start=1):
        path = (getattr(ext, "path", "") or "").replace("\\", "/").lower()
        if path.endswith("unity_builtin_extra"):
            return {"m_FileID": i, "m_PathID": shader_pid}
    return None


def _resolve_shader_ref(obj, base, target, shaders, mat_by_file):
    # 1) material do mesmo arquivo que ja usa o shader alvo
    ref = mat_by_file.get(base, {}).get(target)
    if ref:
        return copy.deepcopy(ref), "mesmo arquivo"
    # 2) shader desktop em Resources/unity_builtin_extra
    for fname in ("unity_builtin_extra", "Resources/unity_builtin_extra"):
        pid = shaders.get((fname, target))
        if pid is not None:
            ptr = _builtin_ptr(obj, pid)
            if ptr:
                return ptr, "unity_builtin_extra"
    return None, None


def plan(env):
    mats, shaders, mat_by_file = _collect(env)
    out = []
    for obj, base, tree, sh in mats:
        name = tree.get("m_Name", "")
        for mat_name, cur, tgt in TARGETS:
            if name != mat_name or sh != cur:
                continue
            ref, how = _resolve_shader_ref(obj, base, tgt, shaders, mat_by_file)
            out.append({
                "obj": obj, "base": base, "mat": name, "target": tgt,
                "how": how, "tree": tree, "ref": ref,
                "error": None if ref else "shader alvo nao encontrado",
            })
    return out


def apply_plan(items):
    details = []
    for it in items:
        if it["error"]:
            details.append(f"  ! {it['base']}: {it['mat']} - {it['error']}")
            continue
        tree = it["tree"]
        tree["m_Shader"] = copy.deepcopy(it["ref"])
        it["obj"].save_typetree(tree)
        details.append(f"  {it['base']}: {it['mat']} -> {it['target']} ({it['how']})")
    return details


def run(data_dir: str, dry_run: bool) -> dict:
    UnityPy = U.load_unitypy()
    env = UnityPy.load(data_dir)
    items = plan(env)

    if dry_run:
        details = [f"  {it['base']}: {it['mat']} -> {it['target']} ({it['how']})"
                   for it in items]
    else:
        details = apply_plan(items)
        changed = {}
        for it in items:
            if not it["error"]:
                changed[it["obj"].assets_file.name] = it["obj"].assets_file
        for fname, sf in changed.items():
            original = os.path.join(data_dir, os.path.basename(fname))
            backup = original + BACKUP_EXT
            if not os.path.exists(backup):
                shutil.copy2(original, backup)
            U.save_serialized(sf, original)

    return {"materials": len(items), "details": details, "dry_run": dry_run}


def revert(data_dir: str) -> int:
    n = 0
    for dirpath, _dirs, files in os.walk(data_dir):
        for fn in files:
            if not fn.endswith(BACKUP_EXT):
                continue
            bak = os.path.join(dirpath, fn)
            shutil.copy2(bak, bak[: -len(BACKUP_EXT)])
            os.remove(bak)
            n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser(description="Corrige materiais transparentes com shader opaco")
    ap.add_argument("--data", default=None)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--revert", action="store_true")
    args = ap.parse_args()

    data = U.resolve_data_dir(args.data)

    if args.revert:
        print(f"Revertidos {revert(data)} arquivo(s) a partir de backups .alpha")
        return 0

    if args.show:
        UnityPy = U.load_unitypy()
        env = UnityPy.load(data)
        items = plan(env)
        print(f"Materiais a corrigir: {len(items)}")
        for it in items:
            print(f"  {it['base']:40} {it['mat']:16} -> {it['target']:18}"
                  + (f"  [{it['error']}]" if it["error"] else "  (ok)"))
        return 0

    res = run(data, args.dry_run)
    print(f"Materiais corrigidos: {res['materials']}" + (" (dry-run)" if res["dry_run"] else ""))
    for line in res["details"]:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
