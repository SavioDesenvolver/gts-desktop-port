"""
07_desktopize.py - deixa os assets Android utilizaveis no player Windows.

O APK usa texturas ETC_RGB4 (formato 34) e shaders compilados para GLES.
O Direct3D nao entende nenhum dos dois.  Esta ferramenta:

  * converte toda Texture2D ETC_RGB4 para RGB24 (formato 3), recriando a
    cadeia de mipmaps original;
  * marca os shaders do jogo como "nao compilados" (m_ShaderIsBaked = False),
    forcando o player desktop a compilar o ShaderLab guardado em m_Script.

Os arquivos alterados ganham backup "<nome>.android" e podem ser revertidos
com --revert.

Uso:
  python tools/07_desktopize.py --data work/Data
  python tools/07_desktopize.py --data work/Data --dry-run
  python tools/07_desktopize.py --data work/Data --revert
"""
from __future__ import annotations

import argparse
import math
import os
import shutil
import sys

from lib_unity4 import load_unitypy, resolve_data_dir

ETC_RGB4 = 34
RGB24 = 3
BACKUP_EXT = ".android"

# arquivos de recursos internos do player: nao mexer neles
SKIP_NAMES = {"unity default resources", "unity_builtin_extra"}


def _mip_count(width: int, height: int) -> int:
    return int(math.floor(math.log2(max(width, height)))) + 1


def _iter_asset_objects(env):
    for obj in env.objects:
        fname = obj.assets_file.name
        base = os.path.basename(fname)
        if base in SKIP_NAMES:
            continue
        yield obj


def convert(data_dir: str, dry_run: bool, skip_shaders: bool = False) -> dict:
    UnityPy = load_unitypy()
    env = UnityPy.load(data_dir)

    tex_total = 0
    tex_converted = 0
    shaders_unbaked = 0
    changed_files: dict[str, object] = {}
    details: list[str] = []

    for obj in _iter_asset_objects(env):
        if obj.type.name == "Texture2D":
            tex_total += 1
            d = obj.read()
            if d.m_TextureFormat != ETC_RGB4:
                continue
            w, h = d.m_Width, d.m_Height
            mips = _mip_count(w, h) if d.m_MipMap else 1
            if not dry_run:
                try:
                    img = d.image
                except Exception as exc:
                    details.append(f"  ! {d.m_Name}: falha ao decodificar ({exc})")
                    continue
                d.set_image(img, target_format=RGB24, mipmap_count=mips)
                d.save()
            tex_converted += 1
            changed_files[obj.assets_file.name] = obj.assets_file
            details.append(f"  tex {d.m_Name[:40]:40} {w}x{h} ETC->RGB24 mips={mips}")

        elif obj.type.name == "Shader":
            if skip_shaders:
                continue
            try:
                tree = obj.read_typetree()
            except Exception:
                continue
            if not tree.get("m_ShaderIsBaked"):
                continue
            if dry_run:
                shaders_unbaked += 1
                continue
            tree["m_ShaderIsBaked"] = False
            obj.save_typetree(tree)
            shaders_unbaked += 1
            changed_files[obj.assets_file.name] = obj.assets_file
            name = tree.get("m_Name", "?")
            details.append(f"  shader unbaked: {name}")

    if not dry_run:
        for fname, sf in changed_files.items():
            original = os.path.join(data_dir, os.path.basename(fname))
            if not os.path.isfile(original):
                details.append(f"  ! arquivo nao encontrado: {original}")
                continue
            backup = original + BACKUP_EXT
            if not os.path.exists(backup):
                shutil.copy2(original, backup)
            # IMPORTANTE: gerar os bytes ANTES de abrir/truncar o destino;
            # o save() ainda le objetos nao modificados do arquivo original.
            payload = sf.save()
            with open(original, "wb") as fh:
                fh.write(payload)

    return {
        "textures_total": tex_total,
        "textures_converted": tex_converted,
        "shaders_unbaked": shaders_unbaked,
        "files_changed": len(changed_files),
        "details": details,
        "dry_run": dry_run,
    }


def revert(data_dir: str) -> int:
    restored = 0
    for dirpath, _dirnames, filenames in os.walk(data_dir):
        for fn in filenames:
            if not fn.endswith(BACKUP_EXT):
                continue
            backup = os.path.join(dirpath, fn)
            original = backup[: -len(BACKUP_EXT)]
            shutil.copy2(backup, original)
            os.remove(backup)
            restored += 1
    return restored


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Converte texturas/shaders Android para o player Windows")
    ap.add_argument("--data", default=None, help="pasta Data do jogo (padrao: work/Data)")
    ap.add_argument("--dry-run", action="store_true", help="so relata, sem gravar")
    ap.add_argument("--revert", action="store_true", help="restaura os backups .android")
    ap.add_argument("--skip-shaders", action="store_true",
                    help="nao mexe em shaders (use quando 10_desktop_shaders cuida deles)")
    args = ap.parse_args(argv)

    data_dir = resolve_data_dir(args.data)

    if args.revert:
        n = revert(data_dir)
        print(f"Revertidos {n} arquivo(s) a partir de backups .android em {data_dir}")
        return 0

    result = convert(data_dir, args.dry_run, skip_shaders=args.skip_shaders)
    print(f"Texturas: {result['textures_total']} encontradas, "
          f"{result['textures_converted']} ETC_RGB4 convertidas para RGB24")
    print(f"Shaders marcados para recompilar: {result['shaders_unbaked']}")
    print(f"Arquivos alterados: {result['files_changed']}")
    if result["dry_run"]:
        print("(dry-run: nada foi gravado)")
    for line in result["details"][:60]:
        print(line)
    if len(result["details"]) > 60:
        print(f"  ... {len(result['details']) - 60} linha(s) omitida(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
