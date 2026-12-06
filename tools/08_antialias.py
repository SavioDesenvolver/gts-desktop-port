#!/usr/bin/env python3
"""
08_antialias.py - liga/desliga MSAA nas QualitySettings do jogo.

O GTS foi feito para telas pequenas de celular; em 1080p/1440p as bordas
ficam serrilhadas.  O player desktop da Unity 4.6 respeita o campo
"antiAliasing" de cada nivel de qualidade (0, 2, 4 ou 8 amostras).

O valor e gravado em mainData (com backup mainData.orig) e vale para todos
os niveis de qualidade, garantindo que o nivel ativo tambem receba MSAA.

  python tools/08_antialias.py --show
  python tools/08_antialias.py --samples 4
  python tools/08_antialias.py --samples 0        # desliga
  python tools/08_antialias.py --samples 8 --data work/Data --dry-run
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib_unity4 as U

VALID = (0, 2, 4, 8)


def _quality(env):
    q = U.find_object(env, "QualitySettings")
    if q is None:
        sys.exit("QualitySettings nao encontrado em mainData")
    return q


def show(data_dir: str) -> None:
    UnityPy = U.load_unitypy()
    env = UnityPy.load(os.path.join(data_dir, "mainData"))
    d = _quality(env).read()
    print(f"Nivel atual: {d.m_CurrentQuality}")
    for i, lv in enumerate(d.m_QualitySettings):
        aa = getattr(lv, "antiAliasing", None)
        mark = "  <- ativo" if i == int(d.m_CurrentQuality) else ""
        print(f"  [{i}] {getattr(lv, 'name', '?'):10} MSAA={aa}{mark}")


def apply_samples(data_dir: str, samples: int, dry_run: bool = False) -> dict:
    changed = {"levels": 0, "before": []}

    def mut(env):
        d = _quality(env).read()
        changed["before"] = [getattr(lv, "antiAliasing", None) for lv in d.m_QualitySettings]
        for lv in d.m_QualitySettings:
            if hasattr(lv, "antiAliasing") and getattr(lv, "antiAliasing") != samples:
                setattr(lv, "antiAliasing", samples)
                changed["levels"] += 1
        if changed["levels"]:
            d.save()
        return changed["levels"]

    res = U.patch_maindata(data_dir, mut, dry_run=dry_run)
    return {**changed, **res}


def main() -> int:
    ap = argparse.ArgumentParser(description="Configura MSAA (anti-serrilhado) do GTS")
    ap.add_argument("--data", default=None, help="pasta Data do jogo (padrao: work/Data)")
    ap.add_argument("--samples", type=int, choices=VALID, default=4,
                    help="amostras de MSAA: 0, 2, 4 ou 8 (padrao: 4)")
    ap.add_argument("--show", action="store_true", help="apenas mostra a configuracao atual")
    ap.add_argument("--dry-run", action="store_true", help="nao grava nada")
    args = ap.parse_args()

    data = U.resolve_data_dir(args.data)
    if args.show:
        show(data)
        return 0

    res = apply_samples(data, args.samples, args.dry_run)
    antes = ", ".join("?" if v is None else str(v) for v in res["before"])
    verb = "Aplicaria" if res.get("dry_run") else "Aplicado"
    print(f"[OK] MSAA {args.samples}x {verb.lower()} em {res['levels']} nivel(is) "
          f"de qualidade (antes: [{antes}])")
    print(f"     arquivo: {os.path.join(data, 'mainData')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
