"""
lib_unity4.py - helpers shared by the GTS desktop-port tools.

Only depends on UnityPy (pip install UnityPy).  Unity 4.6.8f1 serialized files
carry full type trees, which UnityPy understands, so we can read *and* write
them without a Unity install.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATA = os.path.join(ROOT, "work", "Data")
CONFIG_DIR = os.path.join(ROOT, "config")

# ---------------------------------------------------------------------------
# Unity key-name handling
# ---------------------------------------------------------------------------
# InputManager "button" fields accept the lower-case names Unity uses for
# KeyCode, plus mouse/joystick pseudo keys.
ALIASES = {
    "ctrl": "left ctrl", "control": "left ctrl",
    "shift": "left shift", "alt": "left alt", "opt": "left alt",
    "enter": "return", "return": "return", "esc": "escape",
    "del": "delete", "ins": "insert",
    "pgup": "page up", "pageup": "page up",
    "pgdn": "page down", "pagedown": "page down",
    "spacebar": "space",
    "cmd": "left cmd", "win": "left cmd", "super": "left cmd",
    "lmb": "mouse 0", "rmb": "mouse 1", "mmb": "mouse 2",
    "apostrophe": "quote",
}

SPECIAL = {
    "backspace", "delete", "tab", "clear", "return", "pause", "escape",
    "space", "up", "down", "right", "left", "insert", "home", "end",
    "page up", "page down", "quote", "semicolon", "comma", "period",
    "slash", "backslash", "left bracket", "right bracket", "minus", "equals",
    "left shift", "right shift", "left ctrl", "right ctrl",
    "left alt", "right alt", "left cmd", "right cmd",
}


def normalize_key(value: str) -> str:
    """Normalise a user supplied key to the string Unity stores in InputManager."""
    if value is None:
        return ""
    v = str(value).strip().lower()
    if v in ("", "none", "null", "-", "off"):
        return ""
    v = ALIASES.get(v, v)
    if v.startswith("joystick"):
        return v
    if v.startswith("mouse"):
        return v
    if v in SPECIAL:
        return v
    if len(v) == 1:
        return v
    # f1..f15
    if v.startswith("f") and v[1:].isdigit() and 1 <= int(v[1:]) <= 15:
        return v
    return v  # let Unity decide; unknown names are simply ignored


def is_known_key(value: str) -> bool:
    if value == "":
        return True
    if value.startswith("joystick") or value.startswith("mouse"):
        return True
    if value in SPECIAL or len(value) == 1:
        return True
    if value.startswith("f") and value[1:].isdigit():
        return True
    return False


# ---------------------------------------------------------------------------
# load / save
# ---------------------------------------------------------------------------
def load_unitypy():
    try:
        import UnityPy
    except ImportError as e:
        raise RuntimeError(f"UnityPy indisponivel: {e}") from e
    return UnityPy


def resolve_data_dir(data: str | None) -> str:
    data = data or DEFAULT_DATA
    if not os.path.isdir(data):
        sys.exit(f"Data folder not found: {data}\nRun tools/01_extract.py first.")
    if not os.path.isfile(os.path.join(data, "mainData")):
        sys.exit(f"mainData not found inside {data}")
    return data


def find_object(env, type_name):
    for obj in env.objects:
        if obj.type.name == type_name:
            return obj
    return None


def patch_maindata(data_dir: str, mutator, dry_run: bool = False) -> dict:
    """
    Load <data_dir>/mainData, call mutator(env) which edits objects and calls
    .save() on them, then persist.  Returns a summary dict.
    """
    UnityPy = load_unitypy()
    path = os.path.join(data_dir, "mainData")
    backup = path + ".orig"

    env = UnityPy.load(path)
    n_changed = mutator(env)
    if dry_run:
        return {"changed": n_changed, "dry_run": True}

    if n_changed == 0:
        return {"changed": 0, "dry_run": False}

    if not os.path.exists(backup):
        shutil.copy2(path, backup)

    out_dir = os.path.join(os.path.dirname(path), "._patch_out")
    os.makedirs(out_dir, exist_ok=True)
    env.save(out_path=out_dir)
    new_file = os.path.join(out_dir, "mainData")
    if not os.path.isfile(new_file):
        sys.exit("UnityPy did not produce a patched mainData")
    shutil.move(new_file, path)
    try:
        os.rmdir(out_dir)
    except OSError:
        pass
    return {"changed": n_changed, "dry_run": False, "backup": backup}


def ensure_config_dir() -> str:
    os.makedirs(CONFIG_DIR, exist_ok=True)
    return CONFIG_DIR


def game_is_running() -> bool:
    """True if the ported player is open (Windows)."""
    if os.name != "nt":
        return False
    try:
        import subprocess
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq GTS.exe"],
            capture_output=True, text=True, timeout=10,
        )
        return "gts.exe" in (out.stdout or "").lower()
    except Exception:
        return False


def assert_game_closed() -> None:
    """Writing assets while the player holds them open truncates the file."""
    if game_is_running():
        sys.exit("GTS.exe esta aberto. Feche o jogo antes de gravar os assets.")


def save_serialized(sf, path: str) -> int:
    """Grava um SerializedFile de forma atomica (tmp + replace) e devolve o tamanho."""
    assert_game_closed()
    payload = sf.save()
    # O UnityPy mantem o arquivo original aberto (fsspec/mmap).  No Windows um
    # replace falha enquanto qualquer handle estiver aberto — inclusive o
    # nosso.  Fechar o leitor antes de trocar o arquivo resolve o PermissionError.
    try:
        reader = getattr(sf, "reader", None)
        if reader is not None:
            reader.dispose()
    except Exception:
        pass
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(payload)
    last = None
    # O Windows Defender/indexador/OneDrive costuma segurar o arquivo por alguns
    # segundos logo depois de escrever um asset grande.  Retentativas evitam
    # falhar o build inteiro no fim (o motivo real do lock era o reader do
    # UnityPy, ja fechado acima).
    for _ in range(20):
        try:
            os.replace(tmp, path)
            return len(payload)
        except PermissionError as exc:  # antivirus/indexer pode segurar o arquivo
            last = exc
            time.sleep(1.0)
    try:
        os.remove(tmp)
    except OSError:
        pass
    raise last



def load_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def dump_json(path: str, obj) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")
