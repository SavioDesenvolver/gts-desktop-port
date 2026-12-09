#!/usr/bin/env python3
"""
11_build_native.py - monta a pasta jogavel no Windows a partir do APK extraido.

Fonte:  work/Data            (saida de 01_extract.py)
Modelo: instalacao do Unity 4.6.8f1 (PlaybackEngines/windowsstandalonesupport)

O que faz, em ordem:
  1. copia os dados do jogo;
  2. troca UnityEngine.dll e Mono/ pelas versoes desktop do player;
  3. troca "unity default resources" e "unity_builtin_extra" pelas versoes
     desktop da instalacao do Unity;
  4. marca os arquivos serializados como StandaloneWindows64;
  5. converte texturas ETC_RGB4 -> RGB24 (07_desktopize);
  6. troca shaders GLES por equivalentes desktop seguros (10_desktop_shaders);
  7. conserta materiais do mundo (12), os transparentes (13) e aponta os
     materiais para os shaders embutidos de verdade (15);
  8. liga MSAA 4x nas QualitySettings (08_antialias).

Uso:
  python tools/11_build_native.py
  python tools/11_build_native.py --data work/Data --out game
  python tools/11_build_native.py --unity "C:\\Users\\savio\\Unity46" --aa 8
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import struct
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import lib_unity4 as U  # noqa: E402

SKIP_SUFFIXES = (".orig", ".android", ".gles", ".bak", ".resS")


def _load_tool(filename: str):
    path = os.path.join(ROOT, "tools", filename)
    spec = importlib.util.spec_from_file_location(filename[:-3], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def template_dir(unity: str) -> str:
    return os.path.join(unity, "Data", "PlaybackEngines", "windowsstandalonesupport",
                        "Variations", "win64_nondevelopment")


def copy_data(src: str, dst: str) -> int:
    n = 0
    for dirpath, dirnames, filenames in os.walk(src):
        dirnames[:] = [d for d in dirnames if d not in ("_savetest", "__pycache__")]
        rel = os.path.relpath(dirpath, src)
        target = dst if rel == "." else os.path.join(dst, rel)
        os.makedirs(target, exist_ok=True)
        for fn in filenames:
            if fn.lower().endswith(SKIP_SUFFIXES):
                continue
            shutil.copy2(os.path.join(dirpath, fn), os.path.join(target, fn))
            n += 1
    return n


def patch_platform(data_dir: str) -> int:
    """Marca os arquivos serializados como BuildTarget 19 (StandaloneWindows64)."""
    changed = 0
    for dirpath, _dirs, files in os.walk(data_dir):
        for fn in files:
            if fn == "unity default resources":
                continue  # arquivo do modelo, ja vem no formato do player
            p = os.path.join(dirpath, fn)
            try:
                size = os.path.getsize(p)
            except OSError:
                continue
            if size < 48:
                continue
            with open(p, "rb") as f:
                head = f.read(48)
            try:
                _meta, fsize, ver, doff = struct.unpack_from(">IIII", head, 0)
            except struct.error:
                continue
            if not (5 <= ver <= 25 and fsize == size and 0 < doff <= size):
                continue
            if not head[20:28].startswith(b"4.6"):
                continue
            if struct.unpack_from("<i", head, 28)[0] == 19:
                continue
            with open(p, "r+b") as f:
                f.seek(28)
                f.write(struct.pack("<i", 19))
            changed += 1
    return changed


def main() -> int:
    ap = argparse.ArgumentParser(description="Monta a pasta nativa do GTS no Windows")
    ap.add_argument("--data", default=os.path.join(ROOT, "work", "Data"))
    ap.add_argument("--out", default=os.path.join(ROOT, "game"))
    ap.add_argument("--unity", default=os.environ.get("UNITY46", r"C:\Users\savio\Unity46"))
    ap.add_argument("--aa", type=int, default=4, choices=(0, 2, 4, 8))
    args = ap.parse_args()

    if not os.path.isfile(os.path.join(args.data, "mainData")):
        sys.exit(f"mainData nao encontrado em {args.data}")
    U.assert_game_closed()
    tpl = template_dir(args.unity)
    if not os.path.isdir(tpl):
        sys.exit(f"playback engine do Windows nao encontrado em {tpl}")

    out_data = os.path.join(args.out, "GTS_Data")
    if os.path.isdir(out_data):
        shutil.rmtree(out_data)

    print(f"[1/9] copiando dados de {args.data} ...")
    n = copy_data(args.data, out_data)
    print(f"      {n} arquivos")

    print("[1b/9] aplicando mapa de teclado (config/keymap.json) ...")
    km = _load_tool("04_keymap.py")
    km.cmd_apply(types.SimpleNamespace(
        data=out_data, file=os.path.join(ROOT, "config", "keymap.json"),
        dry_run=False))

    print("[2/9] aplicando UnityEngine.dll e Mono desktop ...")
    shutil.copy2(os.path.join(tpl, "Data", "Managed", "UnityEngine.dll"),
                 os.path.join(out_data, "Managed", "UnityEngine.dll"))
    shutil.copytree(os.path.join(tpl, "Data", "Mono"),
                    os.path.join(out_data, "Mono"), dirs_exist_ok=True)

    print("[3/9] aplicando recursos internos desktop ...")
    res_dir = os.path.join(out_data, "Resources")
    os.makedirs(res_dir, exist_ok=True)
    shutil.copy2(os.path.join(tpl, "Data", "Resources", "unity default resources"),
                 os.path.join(res_dir, "unity default resources"))
    builtin = os.path.join(args.unity, "Data", "Resources", "unity_builtin_extra")
    if not os.path.isfile(builtin):
        sys.exit(f"unity_builtin_extra nao encontrado: {builtin}")
    shutil.copy2(builtin, os.path.join(res_dir, "unity_builtin_extra"))

    print("[4/9] marcando arquivos como StandaloneWindows64 ...")
    print(f"      {patch_platform(out_data)} arquivo(s) ajustado(s)")

    print("[5/9] convertendo texturas ETC_RGB4 -> RGB24 ...")
    deskt = _load_tool("07_desktopize.py")
    res = deskt.convert(out_data, dry_run=False, skip_shaders=True)
    print(f"      {res['textures_converted']}/{res['textures_total']} texturas, "
          f"{res['files_changed']} arquivo(s)")

    print("[6/9] aplicando shaders desktop (mapeamento seguro) ...")
    shad = _load_tool("10_desktop_shaders.py")
    sres = shad.run(out_data, builtin, None, False, aggressive=False)
    print(f"      {sres['replaced']} shader(s) em {sres['files']} arquivo(s)")

    print("[7/9] corrigindo materiais do mundo ...")
    world = _load_tool("12_fix_world.py")
    wres = world.run(out_data, dry_run=False)
    print(f"      {wres['materials']} material(is)")
    for line in wres["details"]:
        print(line)

    print("[8/9] corrigindo materiais transparentes com shader opaco ...")
    alpha = _load_tool("13_fix_alpha_mats.py")
    ares = alpha.run(out_data, dry_run=False)
    print(f"      {ares['materials']} material(is)")
    for line in ares["details"]:
        print(line)

    print("[8b/9] apontando materiais para os shaders desktop embutidos ...")
    shref = _load_tool("15_fix_shader_refs.py")
    rres = shref.run(out_data, dry_run=False)
    print(f"      {rres['materials']} material(is)"
          + (f", {len(rres['skipped'])} sem unity_builtin_extra"
             if rres["skipped"] else ""))

    print(f"[9/9] configurando MSAA {args.aa}x ...")
    aa = _load_tool("08_antialias.py")
    ares = aa.apply_samples(out_data, args.aa)
    print(f"      {ares['levels']} nivel(is) de qualidade")

    exe = os.path.join(args.out, "GTS.exe")
    if not os.path.isfile(exe):
        shutil.copy2(os.path.join(tpl, "player_win.exe"), exe)
    print(f"\n[OK] pasta nativa pronta: {args.out}")
    print(f"     execute: {exe}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
