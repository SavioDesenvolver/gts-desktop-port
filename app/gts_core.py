"""
gts_core.py - everything the GUI and the build scripts need, in one place.

Reads/patch operations are delegated to the numbered tools in ../tools so there
is exactly one implementation of each binary transform.  The tools are loaded
by filename (they start with digits) and their ``main()`` is called with a
patched ``sys.argv``.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import sys

APP_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(APP_DIR)


def _root() -> str:
    """Project root: works both from source and from a frozen executable."""
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
        # The exe may live in dist/ or in a bundled folder; walk up a little to
        # find the folder that actually has the game data / tools.
        cand = base
        for _ in range(5):
            if (os.path.isfile(os.path.join(cand, "work", "Data", "mainData"))
                    or os.path.isdir(os.path.join(cand, "tools"))):
                return cand
            parent = os.path.dirname(cand)
            if parent == cand:
                break
            cand = parent
        return base
    return PROJECT_DIR


ROOT = _root()
TOOLS = os.path.join(ROOT, "tools")
if getattr(sys, "frozen", False):
    # In a one-file build the tools are unpacked next to the exe by PyInstaller.
    bundled = os.path.join(getattr(sys, "_MEIPASS", ROOT), "tools")
    if os.path.isdir(bundled):
        TOOLS = bundled
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

CONFIG = os.path.join(ROOT, "config")
DATA = os.path.join(ROOT, "work", "Data")
KEYMAP_JSON = os.path.join(CONFIG, "keymap.json")
PREFS_JSON = os.path.join(CONFIG, "playerprefs.json")

COMPANY = "Pulsar"
PRODUCT = "Grand Truck Simulator"

PROFILES = ("quality", "balanced", "performance", "potato")
PROFILE_LABELS = {
    "quality": "Qualidade",
    "balanced": "Equilibrado",
    "performance": "Desempenho",
    "potato": "Maximo FPS",
}

SLOTS = ("positive", "alt_positive", "negative", "alt_negative")
SLOT_LABELS = {
    "positive": "Tecla",
    "alt_positive": "Alternativa",
    "negative": "Negativa",
    "alt_negative": "Alt. negativa",
}

# friendly names for the actions the player actually uses
ACTION_LABELS = {
    "SteeringLeft": "Virar a esquerda",
    "SteeringRight": "Virar a direita",
    "Accel": "Acelerar",
    "Brake": "Frear",
    "Engine": "Ligar/desligar motor",
    "Reverse": "Re",
    "Horn": "Buzina",
    "Cam": "Trocar camera",
    "Lights": "Farois",
    "HighBeam": "Farol alto",
    "Map": "Mapa",
    "Pause": "Pausa",
    "Trailer": "Engatar reboque",
    "Cruise Control": "Piloto automatico",
    "Submit": "Confirmar",
    "Cancel": "Cancelar",
    "Jobs": "Trabalhos",
}


# --------------------------------------------------------------------- helpers
def tool_module(filename: str):
    name = "gts_tool_" + filename.replace(".py", "").replace("-", "_")
    if name in sys.modules:
        return sys.modules[name]
    path = os.path.join(TOOLS, filename)
    if not os.path.isfile(path):
        raise FileNotFoundError(path)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    # Re-point the tool's module-level defaults at the project folder, not at
    # PyInstaller's temporary unpack directory.
    if filename == "lib_unity4.py":
        mod.ROOT = ROOT
        mod.DEFAULT_DATA = DATA
        mod.CONFIG_DIR = CONFIG
    elif filename == "09_seed_prefs.py":
        if os.path.isfile(PREFS_JSON):
            mod.DEFAULT_PRESET = PREFS_JSON
    return mod


def run_tool(filename: str, argv: list[str]) -> tuple[int, str]:
    """Run a tool's main() in-process and capture its output."""
    mod = tool_module(filename)
    old_argv, old_out, old_err = sys.argv, sys.stdout, sys.stderr
    buf = io.StringIO()
    code = 0
    sys.argv = [filename] + list(argv)
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            mod.main()
    except SystemExit as e:
        code = int(e.code or 0)
    except Exception as e:  # noqa: BLE001 - surfaced in the GUI log
        code = 1
        buf.write(f"\n[erro] {type(e).__name__}: {e}\n")
    finally:
        sys.argv, sys.stdout, sys.stderr = old_argv, old_out, old_err
    return code, buf.getvalue()


def _unitypy():
    return tool_module("lib_unity4.py").load_unitypy()


def resolve_data(directory: str | None = None) -> str:
    for cand in (directory, DATA):
        if cand and os.path.isfile(os.path.join(cand, "mainData")):
            return cand
    return ""


def has_data() -> bool:
    return bool(resolve_data())


def game_exe() -> str:
    """A built Unity player, if the user placed one next to the toolkit."""
    cands = [
        os.path.join(ROOT, "build", "win64", "GrandTruckSimulator.exe"),
        os.path.join(ROOT, "game", "GrandTruckSimulator.exe"),
    ]
    for c in cands:
        if os.path.isfile(c):
            return c
    gdir = os.path.join(ROOT, "game")
    if os.path.isdir(gdir):
        for n in os.listdir(gdir):
            if n.lower().endswith(".exe"):
                return os.path.join(gdir, n)
    return ""


# ------------------------------------------------------------------- inventory
def inventory() -> dict:
    path = os.path.join(CONFIG, "asset_inventory.json")
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


# -------------------------------------------------------------------- bindings
def read_bindings() -> list[dict]:
    """Return [{name, type, slots:{slot:key}}] for every keyboard-ish axis."""
    data = resolve_data()
    if not data:
        return []
    UnityPy = _unitypy()
    km = tool_module("04_keymap.py")
    env = UnityPy.load(os.path.join(data, "mainData"))
    _, im = km.get_input_manager(env)
    rows = []
    for ax in im.m_Axes:
        if int(ax.type) != 0:
            continue
        slots = {s: getattr(ax, km.ATTR[s], "") for s in SLOTS}
        if not any(slots.values()):
            continue
        rows.append({"name": ax.m_Name, "slots": slots})
    rows.sort(key=lambda r: (r["name"] not in km.GAMEPLAY, r["name"].lower()))
    return rows


def apply_bindings(rows: list[dict]) -> tuple[int, str]:
    data = resolve_data()
    if not data:
        return 1, "Pasta Data nao encontrada."
    km = tool_module("04_keymap.py")
    lib = tool_module("lib_unity4.py")
    bindings = {r["name"]: dict(r["slots"]) for r in rows}

    def mut(env):
        _, im = km.get_input_manager(env)
        n = km._apply_bindings(im, bindings)
        im.save()
        return n

    res = lib.patch_maindata(data, mut)
    return 0, f"{res['changed']} tecla(s) alterada(s)."


def conflicts(rows: list[dict]) -> dict[str, list[str]]:
    """Map key -> actions that use it (only keys used by more than one)."""
    seen: dict[str, list[str]] = {}
    for r in rows:
        for slot in SLOTS:
            k = (r["slots"].get(slot) or "").strip().lower()
            if k and not k.startswith("joystick"):
                seen.setdefault(k, []).append(r["name"])
    return {k: v for k, v in seen.items() if len(v) > 1}


# ------------------------------------------------------------------- profiling
def quality_summary() -> dict:
    data = resolve_data()
    if not data:
        return {}
    UnityPy = _unitypy()
    lib = tool_module("lib_unity4.py")
    env = UnityPy.load(os.path.join(data, "mainData"))
    q = lib.find_object(env, "QualitySettings")
    if q is None:
        return {}
    d = q.read()
    cur = int(d.m_CurrentQuality)
    levels = []
    for lv in d.m_QualitySettings:
        levels.append({
            "name": getattr(lv, "name", "?"),
            "pixelLightCount": getattr(lv, "pixelLightCount", None),
            "shadowDistance": getattr(lv, "shadowDistance", None),
            "lodBias": round(float(getattr(lv, "lodBias", 0.0)), 2),
            "shadows": getattr(lv, "shadows", None),
            "textureQuality": getattr(lv, "textureQuality", None),
            "antiAliasing": getattr(lv, "antiAliasing", None),
        })
    return {"current": cur, "levels": levels}


def fps_cap() -> list[int]:
    """FPS constants the DLL currently writes to Application.targetFrameRate."""
    dll = os.path.join(resolve_data() or DATA, "Managed", "Assembly-UnityScript.dll")
    if not os.path.isfile(dll):
        return []
    try:
        return tool_module("06_patch_fps.py").read_targets(dll)
    except Exception:
        return []


def apply_profile(profile: str, fps: int | None, aa: int | None = None) -> tuple[int, str]:
    data = resolve_data()
    log = []
    code, out = run_tool("05_tune.py", ["--profile", profile, "--data", data])
    log.append(out.strip())
    if code == 0 and aa is not None:
        code_aa, out_aa = run_tool("08_antialias.py",
                                   ["--data", data, "--samples", str(aa)])
        log.append(out_aa.strip())
        code = code or code_aa
    if code == 0 and fps:
        code2, out2 = run_tool("06_patch_fps.py",
                               ["--dll", os.path.join(data, "Managed", "Assembly-UnityScript.dll"),
                                "--fps", str(fps)])
        log.append(out2.strip())
        code = code or code2
    return code, "\n".join(x for x in log if x)


def set_antialias(samples: int) -> tuple[int, str]:
    data = resolve_data() or DATA
    return run_tool("08_antialias.py", ["--data", data, "--samples", str(samples)])


def restore_all() -> tuple[int, str]:
    data = resolve_data() or DATA
    log = []
    code, out = run_tool("04_keymap.py", ["reset", "--data", data])
    log.append(out.strip())
    dll = os.path.join(data, "Managed", "Assembly-UnityScript.dll")
    if os.path.isfile(dll + ".orig"):
        code2, out2 = run_tool("06_patch_fps.py", ["--dll", dll, "--restore"])
        log.append(out2.strip())
    return 0, "\n".join(x for x in log if x)


def seed_prefs() -> tuple[int, str]:
    return run_tool("09_seed_prefs.py", [])


def export_assets(types="textures,meshes,audio,text") -> tuple[int, str]:
    out = os.path.join(ROOT, "desktop", "Assets", "Extracted")
    return run_tool("03_export_assets.py",
                    ["--types", types, "--data", resolve_data() or DATA, "--out", out])


def extract_apk(apk: str) -> tuple[int, str]:
    return run_tool("01_extract.py",
                    (["--apk", apk] if apk else []) + ["--out", DATA])


def make_inventory() -> tuple[int, str]:
    return run_tool("02_inventory.py",
                    ["--data", resolve_data() or DATA,
                     "--out", os.path.join(CONFIG, "asset_inventory.json")])


def launch_game() -> tuple[int, str]:
    exe = game_exe()
    if not exe:
        return 1, ("Nenhum executavel do jogo encontrado.\n"
                   "Rode  python tools\\11_build_native.py  para montar  game\\GTS.exe,\n"
                   "ou aponte o painel para a pasta do jogo.")
    import subprocess
    subprocess.Popen([exe], cwd=os.path.dirname(exe))
    return 0, f"Jogo iniciado: {exe}"
