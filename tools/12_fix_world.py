"""
12_fix_world.py - conserta os materiais do mapa (terreno, agua, skidmarks).

O mapa usa shaders que nao existem no desktop:

  * "VPaint/Lit/Blend 3 Textures" (nome interno; objeto sem nome) mistura TRES
    texturas pelas cores dos vertices (_Texture1/_Texture2/_Texture3).
    Ao trocar pelo Mobile-Diffuse desktop, o material nao tem _MainTex, entao
    o player desenha as cores de vertice cruas: aquele degrade vermelho/roxo/azul.
  * "WaterPlus_Mobile_Lite" tambem cai no Mobile-Diffuse; a agua recebe as cores
    de vertice (tinta) e vira um degrade.

Como nao da para compilar um shader novo sem o editor, esta ferramenta faz o
melhor equivalente estatico:

  * terreno: _MainTex recebe _Texture1 (o gramado), shader = Normal-Diffuse
    (iluminado por pixel, ignora cor de vertice) e _Color volta para branco;
  * agua: shader = Normal-Diffuse, mantendo _MainTex (water_fallback) e branco;
  * skidmarks: shader = Alpha-Diffuse, mantendo a textura com alfa.

Os arquivos alterados ganham backup "<nome>.world" e podem ser revertidos.

Uso:
  python tools/12_fix_world.py --show
  python tools/12_fix_world.py --data game/GTS_Data
  python tools/12_fix_world.py --data game/GTS_Data --revert
"""
from __future__ import annotations

import argparse
import copy
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_unity4 as U

BACKUP_EXT = ".world"
SKIP_NAMES = {"unity default resources", "unity_builtin_extra"}
SKIP_SUFFIXES = (".android", ".gles", ".orig", ".bak", ".world", ".resS")

WHITE = {"r": 1.0, "g": 1.0, "b": 1.0, "a": 1.0}


def _name(pair) -> str:
    first = pair[0]
    if isinstance(first, dict):
        return first.get("name", "")
    return str(first)


def _set_name(pair, name: str) -> list:
    """Devolve o par como lista (tuple nao aceita atribuicao)."""
    first = pair[0]
    if isinstance(first, dict):
        first["name"] = name
        return list(pair) if isinstance(pair, tuple) else pair
    return [{**first, "name": name}, pair[1]] if isinstance(first, dict) else [name, pair[1]]


def _shader_name(obj) -> str:
    try:
        return obj.read().m_Shader.read().m_Name or ""
    except Exception:
        return "?"


def _collect_refs(env) -> dict:
    """PPtr de m_Shader de alguns materiais de referencia, por arquivo."""
    refs = {}
    for obj in env.objects:
        if obj.type.name != "Material":
            continue
        base = os.path.basename(obj.assets_file.name)
        if base in SKIP_NAMES or base.lower().endswith(SKIP_SUFFIXES):
            continue
        try:
            tree = obj.read_typetree()
            sh = _shader_name(obj)
        except Exception:
            continue
        if sh in ("Normal-Diffuse", "Alpha-Diffuse"):
            refs.setdefault((base, sh), tree.get("m_Shader"))
    return refs


def plan(env) -> list[dict]:
    """Descobre o que cada material precisa (sem gravar)."""
    refs = _collect_refs(env)
    out = []
    for obj in env.objects:
        if obj.type.name != "Material":
            continue
        base = os.path.basename(obj.assets_file.name)
        if base in SKIP_NAMES or base.lower().endswith(SKIP_SUFFIXES):
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        props = tree.get("m_SavedProperties", {})
        tex = props.get("m_TexEnvs", []) or []
        names = {_name(p) for p in tex}
        mat = tree.get("m_Name", "")
        action = None
        target = None

        if "_Texture1" in names:
            action = "terreno (blend 3 texturas -> _Texture1)"
            target = "Normal-Diffuse"
        elif "_DUDVFoamMap" in names or mat.startswith("WaterPlus"):
            action = "agua"
            target = "Normal-Diffuse"
        elif mat == "Skidmarks":
            action = "skidmarks"
            target = "Alpha-Diffuse"

        if not action:
            continue
        ref = refs.get((base, target))
        if ref is None:
            out.append({"obj": obj, "base": base, "mat": mat, "action": action,
                        "target": target, "tree": tree, "error": "sem referencia de shader"})
            continue
        out.append({"obj": obj, "base": base, "mat": mat, "action": action,
                    "target": target, "tree": tree, "ref": ref})
    return out


def apply_plan(items: list[dict]) -> list[str]:
    details = []
    for it in items:
        if "error" in it:
            details.append(f"  ! {it['base']}: {it['mat']} - {it['error']}")
            continue
        tree = it["tree"]
        props = tree.setdefault("m_SavedProperties", {})
        tex = props.setdefault("m_TexEnvs", [])

        # terreno: _MainTex <- _Texture1
        if "_Texture1" in {_name(p) for p in tex}:
            src = next(p for p in tex if _name(p) == "_Texture1")
            existing = next((p for p in tex if _name(p) == "_MainTex"), None)
            value = copy.deepcopy(src[1])
            if existing is None:
                tex.append([{"name": "_MainTex"}, value])
            elif isinstance(existing, dict):
                existing["second"] = value
            else:
                tex[tex.index(existing)] = [{"name": "_MainTex"}, value]

        # cor branca (o material antigo tinha cinza 0.61 e tintas de vertice)
        cols = props.get("m_Colors", []) or []
        for i, c in enumerate(cols):
            if _name(c) != "_Color":
                continue
            if isinstance(c, dict):
                c["second"] = dict(WHITE)
            else:
                cols[i] = [{"name": "_Color"}, dict(WHITE)]
        props["m_Colors"] = cols

        tree["m_Shader"] = copy.deepcopy(it["ref"])
        it["obj"].save_typetree(tree)
        details.append(f"  {it['base']}: {it['mat']} -> {it['target']} ({it['action']})")
    return details


def run(data_dir: str, dry_run: bool) -> dict:
    UnityPy = U.load_unitypy()
    env = UnityPy.load(data_dir)
    items = plan(env)

    if not dry_run:
        details = apply_plan(items)
        changed: dict[str, object] = {}
        for it in items:
            if "error" not in it:
                changed[it["obj"].assets_file.name] = it["obj"].assets_file
        for fname, sf in changed.items():
            original = os.path.join(data_dir, os.path.basename(fname))
            backup = original + BACKUP_EXT
            if not os.path.exists(backup):
                shutil.copy2(original, backup)
            payload = sf.save()
            with open(original, "wb") as fh:
                fh.write(payload)
    else:
        details = [f"  {it['base']}: {it['mat']} -> {it.get('target')} ({it['action']})"
                   for it in items]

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
    ap = argparse.ArgumentParser(description="Conserta materiais do mapa para o desktop")
    ap.add_argument("--data", default=None)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--revert", action="store_true")
    args = ap.parse_args()

    data = U.resolve_data_dir(args.data)

    if args.revert:
        print(f"Revertidos {revert(data)} arquivo(s) a partir de backups .world")
        return 0

    if args.show:
        UnityPy = U.load_unitypy()
        env = UnityPy.load(data)
        items = plan(env)
        print(f"Materiais a corrigir: {len(items)}")
        for it in items:
            print(f"  {it['base']:40} {it['mat']:28} {it['action']}"
                  + (f"  [{it['error']}]" if "error" in it else ""))
        return 0

    res = run(data, args.dry_run)
    print(f"Materiais corrigidos: {res['materials']}" + (" (dry-run)" if res["dry_run"] else ""))
    for line in res["details"]:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
