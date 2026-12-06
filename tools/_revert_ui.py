"""Reverte somente os shaders de UI (NGUI) para o estado original .gles.

O restante dos shaders (3D) continua na versao desktop.  Usado quando o
mapeamento de UI do `10_desktop_shaders.py --ui` quebra textos/icones.

Como funciona: cada arquivo .gles e uma copia byte-a-byte do assets original
antes de qualquer troca de shader.  Restauramos, por path_id, apenas os
objetos Shader cujo nome original era de UI.  Materiais e demais shaders
ficam intactos.
"""
import os

import UnityPy

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "game", "GTS_Data")
PREFIXES = ("Unlit - Transparent Colored", "Unlit - Premultiplied Colored")
SKIP = (".android", ".gles", ".orig", ".bak", ".resS", ".world", ".test")


def main():
    total = 0
    for dirpath, _dirs, files in os.walk(DATA):
        for fn in files:
            if not fn.endswith(".gles") or fn.endswith(".preui.gles"):
                continue
            live = os.path.join(dirpath, fn[: -len(".gles")])
            if not os.path.isfile(live):
                continue

            benv = UnityPy.load(os.path.join(dirpath, fn))
            orig = {}
            for o in benv.objects:
                if o.type.name != "Shader":
                    continue
                try:
                    t = o.read_typetree()
                except Exception:
                    continue
                if t.get("m_Name", "").startswith(PREFIXES):
                    orig[o.path_id] = t
            if not orig:
                continue

            lenv = UnityPy.load(live)
            changed = 0
            sf = None
            for o in lenv.objects:
                if o.type.name != "Shader":
                    continue
                t = orig.get(o.path_id)
                if t is None:
                    continue
                o.save_typetree(t)
                sf = o.assets_file
                changed += 1
            if changed and sf is not None:
                with open(live, "wb") as fh:
                    fh.write(sf.save())
                print(f"  {os.path.basename(live)}: {changed} shader(s) de UI restaurado(s)")
                total += changed

    print(f"[OK] {total} shader(s) de UI revertidos")


if __name__ == "__main__":
    main()
