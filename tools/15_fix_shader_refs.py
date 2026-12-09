"""
15_fix_shader_refs.py - aponta os materiais para os shaders DESKTOP embutidos.

O APK guarda cada shader compilado so para GLES.  O BuildTarget foi trocado para
Windows, mas o player nao consegue usar esses programas: ele cai no shader de
erro (branco/rosa) ou no fallback errado.

O `10_desktop_shaders.py` copia o *texto* (m_Script) do shader desktop para o
objeto local, mas NAO corrige `m_Dependencies` (a cadeia de fallback).  Resultado:
o shader local continua invalido para o D3D11.  O jeito seguro e nao usar o
objeto local: o material passa a apontar direto para o shader compilado que ja
existe em `Resources/unity_builtin_extra` (mesmo nome), que tem as dependencias
certas.

Dois ajustes especificos:

  * shaders `Reflect-*` (pintura/reflexo dos caminhoes) mostram o tanque/chassi
    como um bloco branco no desktop.  Como o cubemap nao funciona no player,
    trocamos por `Normal-Diffuse` (mantem a textura difusa);
  * materiais que 12/13 apontaram para um shader local (ex.: Alpha-Diffuse de
    sharedassets1) tambem sao redirecionados para o embutido equivalente.

Arquivos alterados ganham backup "<nome>.shref" e podem ser revertidos.

Uso:
  python tools/15_fix_shader_refs.py --show
  python tools/15_fix_shader_refs.py
  python tools/15_fix_shader_refs.py --data game/GTS_Data --dry-run
  python tools/15_fix_shader_refs.py --data game/GTS_Data --revert
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_unity4 as U  # noqa: E402

BACKUP_EXT = ".shref"
SKIP_NAMES = {"unity default resources", "unity_builtin_extra"}
SKIP_SUFFIXES = (".android", ".gles", ".orig", ".bak", ".resS", ".world",
                 ".alpha", ".chassitest", ".chassitest2", ".shref", ".tmp",
                 ".preui")

# reflexo: no desktop esses shaders desenham branco; a textura difusa e o que
# importa.  (Um modo "realista" futuro pode restaurar o reflexo corrigindo o
# cubemap.)
REFLECT_OVERRIDE = {
    "Reflect-Diffuse": "Normal-Diffuse",
    "Reflect-BumpSpec": "Normal-Diffuse",
    "Reflect-Bumped": "Normal-Diffuse",
    "Reflect-VertexLit": "Normal-Diffuse",
    "Reflect-Glossy": "Normal-Diffuse",
    "Reflect-Parallax": "Normal-Diffuse",
    "Reflect-ParallaxSpec": "Normal-Diffuse",
    "Reflect-BumpNolight": "Normal-Diffuse",
    "Reflect-BumpVertexLit": "Normal-Diffuse",
    "CarPaintReflective": "Normal-Diffuse",
    "CarPaintReflectiveSpec": "Normal-Diffuse",
}


def load_builtin(data_dir: str) -> dict[str, int]:
    """nome -> path id dos shaders em Resources/unity_builtin_extra."""
    UnityPy = U.load_unitypy()
    path = os.path.join(data_dir, "Resources", "unity_builtin_extra")
    if not os.path.isfile(path):
        sys.exit(f"unity_builtin_extra nao encontrado: {path}")
    env = UnityPy.load(path)
    out: dict[str, int] = {}
    for obj in env.objects:
        if obj.type.name != "Shader":
            continue
        try:
            name = obj.read_typetree().get("m_Name", "")
        except Exception:
            continue
        if name:
            out[name] = obj.path_id
    return out


def builtin_ext_index(sf) -> int | None:
    for i, ext in enumerate(getattr(sf, "externals", []) or []):
        if "unity_builtin_extra" in (ext.path or ""):
            return i
    return None


def plan(env, builtin: dict[str, int]) -> tuple[list[dict], list[str]]:
    items: list[dict] = []
    skipped: list[str] = []
    for obj in env.objects:
        if obj.type.name != "Material":
            continue
        sf = obj.assets_file
        base = os.path.basename(sf.name)
        if base in SKIP_NAMES or base.lower().endswith(SKIP_SUFFIXES):
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        mat = tree.get("m_Name", "")
        cur = tree.get("m_Shader") or {}
        cur_fid = cur.get("m_FileID", 0)
        cur_pid = cur.get("m_PathID", 0)
        try:
            shader_name = obj.read().m_Shader.read().m_Name or ""
        except Exception:
            shader_name = ""

        target = REFLECT_OVERRIDE.get(shader_name)
        why = "reflexo -> difuso" if target else ""
        if target is None and shader_name in builtin:
            target = shader_name
            why = "shader local -> embutido desktop"
        if target is None:
            continue
        if target not in builtin:
            skipped.append(f"{base}: {mat} (sem {target})")
            continue
        ext = builtin_ext_index(sf)
        want = (ext + 1 if ext is not None else 0, builtin[target])
        if ext is not None and (cur_fid, cur_pid) == want:
            continue  # ja esta certo
        if ext is None:
            skipped.append(f"{base}: {mat} ({shader_name} -> {target}, arquivo sem "
                           f"unity_builtin_extra nas dependencias)")
            continue
        items.append({"obj": obj, "base": base, "mat": mat,
                      "shader": shader_name, "target": target, "why": why,
                      "want": {"m_FileID": want[0], "m_PathID": want[1]},
                      "tree": tree})
    return items, skipped


def run(data_dir: str, dry_run: bool) -> dict:
    UnityPy = U.load_unitypy()
    builtin = load_builtin(data_dir)
    env = UnityPy.load(data_dir)
    items, skipped = plan(env, builtin)

    if not dry_run:
        changed: dict[str, object] = {}
        for it in items:
            tree = it["tree"]
            tree["m_Shader"] = dict(it["want"])
            it["obj"].save_typetree(tree)
            changed[it["obj"].assets_file.name] = it["obj"].assets_file
        for fname, sf in changed.items():
            original = os.path.join(data_dir, os.path.basename(fname))
            backup = original + BACKUP_EXT
            if not os.path.exists(backup):
                shutil.copy2(original, backup)
            U.save_serialized(sf, original)
    return {"materials": len(items), "skipped": skipped,
            "builtin": len(builtin), "dry_run": dry_run}


def revert(data_dir: str) -> int:
    n = 0
    for dirpath, _dirs, files in os.walk(data_dir):
        for fn in files:
            if not fn.endswith(BACKUP_EXT):
                continue
            bak = os.path.join(dirpath, fn)
            os.replace(bak, bak[: -len(BACKUP_EXT)])
            n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser(description="Aponta materiais para shaders desktop embutidos")
    ap.add_argument("--data", default=None)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--revert", action="store_true")
    args = ap.parse_args()

    data = U.resolve_data_dir(args.data)
    if args.revert:
        print(f"Revertidos {revert(data)} arquivo(s) a partir de backups .shref")
        return 0
    if not args.show:
        U.assert_game_closed()

    if args.show:
        UnityPy = U.load_unitypy()
        builtin = load_builtin(data)
        env = UnityPy.load(data)
        items, skipped = plan(env, builtin)
        print(f"Shaders embutidos: {len(builtin)}   materiais a corrigir: {len(items)}")
        for it in items:
            print(f"  {it['base']:42} {it['mat']:34} {it['shader']:24} -> "
                  f"{it['target']:18} ({it['why']})")
        for line in skipped:
            print("  ! " + line)
        return 0

    res = run(data, args.dry_run)
    print(f"Materiais ajustados: {res['materials']}"
          + (" (dry-run)" if res["dry_run"] else ""))
    for line in res["skipped"]:
        print("  ! " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
