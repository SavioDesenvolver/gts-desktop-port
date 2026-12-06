"""
gts_gui.py - Grand Truck Simulator: desktop control panel.

A small Tk application around the binary patchers:

  * Controles      - edit every keyboard binding the game polls, with conflict
                     detection, then write them into the game data.
  * Desempenho     - pick a graphics profile, remove the 25/32 fps cap, seed the
                     PlayerPrefs the desktop build needs.
  * Ferramentas    - extract the APK, inventory assets, export PNG/OBJ, restore.
  * Registro       - everything the tools printed.

Nothing here needs the game to be running, and every change is reversible.
"""
from __future__ import annotations

import json
import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gts_core as core  # noqa: E402

BG = "#14161a"
PANEL = "#1b1e24"
FG = "#e6e8ec"
MUTED = "#9aa3b2"
ACCENT = "#f0a132"
OK = "#4ade80"
WARN = "#fbbf24"
ERR = "#f87171"

DESCRIPTIONS = {
    "quality": "Sombras altas, 16 luzes dinamicas, filtro AA 4x. Para GPUs fortes.",
    "balanced": "Sombras medias, 8 luzes, sem AA. Bom para notebooks com GPU.",
    "performance": "Sombras curtas, 6 luzes, texturas 1/2. Para GPU integrada.",
    "potato": "Sem sombras, 4 luzes, texturas 1/4, sem trafego. Para iGPU antiga.",
}

# Which InputManager slots get an editable box.  "alt_negative" is preserved
# in the data but never shown: the shipped game does not use it.
VISIBLE_SLOTS = ("positive", "alt_positive", "negative")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Grand Truck Simulator - Desktop")
        self.geometry("980x660")
        self.minsize(860, 560)
        self.configure(bg=BG)
        self._busy = False
        self._rows: list[dict] = []
        self._entries: dict[str, dict[str, ttk.Entry]] = {}

        self._style()
        self._header()
        self._tabs()
        self._statusbar()

        self.refresh_all()

    # ------------------------------------------------------------------- chrome
    def _style(self):
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        s.configure(".", background=BG, foreground=FG, fieldbackground=PANEL,
                    bordercolor="#2c3038", focuscolor=ACCENT)
        s.configure("TFrame", background=BG)
        s.configure("Panel.TFrame", background=PANEL)
        s.configure("TLabel", background=BG, foreground=FG)
        s.configure("Muted.TLabel", background=BG, foreground=MUTED)
        s.configure("Panel.TLabel", background=PANEL, foreground=FG)
        s.configure("Title.TLabel", background=BG, foreground=FG,
                    font=("Segoe UI Semibold", 16))
        s.configure("Sub.TLabel", background=BG, foreground=MUTED,
                    font=("Segoe UI", 9))
        s.configure("TButton", padding=(12, 6), background="#262a32",
                    foreground=FG, borderwidth=0)
        s.map("TButton",
              background=[("active", "#323742"), ("disabled", "#1d2026")],
              foreground=[("disabled", "#5c636e")])
        s.configure("Accent.TButton", background=ACCENT, foreground="#16181c",
                    font=("Segoe UI Semibold", 9))
        s.map("Accent.TButton", background=[("active", "#ffb64d")])
        s.configure("TNotebook", background=BG, borderwidth=0)
        s.configure("TNotebook.Tab", background="#1b1e24", foreground=MUTED,
                    padding=(18, 9), borderwidth=0)
        s.map("TNotebook.Tab",
              background=[("selected", "#262a32")],
              foreground=[("selected", FG)])
        s.configure("TEntry", fieldbackground="#0f1114", foreground=FG,
                    insertcolor=FG, padding=5)
        s.configure("TRadiobutton", background=BG, foreground=FG)
        s.map("TRadiobutton", background=[("active", BG)])
        s.configure("TCheckbutton", background=BG, foreground=FG)
        s.map("TCheckbutton", background=[("active", BG)])
        s.configure("Treeview", background=PANEL, fieldbackground=PANEL,
                    foreground=FG, borderwidth=0, rowheight=22)
        s.configure("Treeview.Heading", background="#262a32", foreground=MUTED,
                    borderwidth=0)
        s.configure("TSpinbox", fieldbackground="#0f1114", foreground=FG,
                    arrowcolor=FG, padding=4)
        s.configure("Horizontal.TProgressbar", background=ACCENT,
                    troughcolor=PANEL, borderwidth=0)

    def _header(self):
        f = ttk.Frame(self, padding=(18, 14, 18, 6))
        f.pack(fill="x")
        ttk.Label(f, text="Grand Truck Simulator", style="Title.TLabel").pack(anchor="w")
        ttk.Label(f, text="Desktop control panel - teclado, desempenho e assets",
                  style="Sub.TLabel").pack(anchor="w")
        self.path_lbl = ttk.Label(f, text="", style="Sub.TLabel")
        self.path_lbl.pack(anchor="w", pady=(6, 0))

    def _statusbar(self):
        bar = ttk.Frame(self, padding=(18, 8))
        bar.pack(fill="x", side="bottom")
        self.status_dot = tk.Canvas(bar, width=10, height=10, bg=BG,
                                    highlightthickness=0)
        self.status_dot.pack(side="left")
        self._dot = self.status_dot.create_oval(1, 1, 9, 9, fill=MUTED, outline="")
        self.status_lbl = ttk.Label(bar, text="", style="Sub.TLabel")
        self.status_lbl.pack(side="left", padx=(8, 0))
        self.progress = ttk.Progressbar(bar, mode="indeterminate", length=120)

    def _tabs(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=14, pady=(4, 4))
        self._tab_controls()
        self._tab_perf()
        self._tab_tools()
        self._tab_log()

    # ------------------------------------------------------------------ tab: keys
    def _tab_controls(self):
        page = ttk.Frame(self.nb, padding=12)
        self.nb.add(page, text="Controles")

        top = ttk.Frame(page)
        top.pack(fill="x", pady=(0, 8))
        ttk.Label(top,
                  text="Clique numa caixa e pressione a tecla desejada. "
                       "Deixe em branco (Backspace/Delete) para desvincular.",
                  style="Sub.TLabel").pack(anchor="w")

        holder = ttk.Frame(page)
        holder.pack(fill="both", expand=True)

        canvas = tk.Canvas(holder, bg=BG, highlightthickness=0)
        scroll = ttk.Scrollbar(holder, orient="vertical", command=canvas.yview)
        self.rows_frame = ttk.Frame(canvas)
        self.rows_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        win = canvas.create_window((0, 0), window=self.rows_frame, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win, width=e.width))
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        def wheel(event):
            canvas.yview_scroll(int(-event.delta / 120), "units")
        canvas.bind_all("<MouseWheel>", wheel)

        bottom = ttk.Frame(page)
        bottom.pack(fill="x", pady=(10, 0))
        ttk.Button(bottom, text="Aplicar teclas", style="Accent.TButton",
                   command=self.apply_keys).pack(side="left")
        ttk.Button(bottom, text="Salvar .json", command=self.save_keys).pack(side="left", padx=6)
        ttk.Button(bottom, text="Carregar .json", command=self.load_keys).pack(side="left")
        ttk.Button(bottom, text="Restaurar padrao", command=self.restore).pack(side="left", padx=6)
        self.conf_lbl = ttk.Label(bottom, text="", style="Sub.TLabel")
        self.conf_lbl.pack(side="right")

    def _build_rows(self):
        for w in self.rows_frame.winfo_children():
            w.destroy()
        self._entries.clear()

        hdr = ttk.Frame(self.rows_frame)
        hdr.pack(fill="x", pady=(0, 4))
        hdr.grid_columnconfigure(4, weight=1)
        ttk.Label(hdr, text="Acao", width=26, style="Panel.TLabel").grid(
            row=0, column=0, sticky="w")
        for i, label in enumerate(("Tecla", "Alternativa", "Negativa")):
            ttk.Label(hdr, text=label, width=18, style="Panel.TLabel").grid(
                row=0, column=1 + i, sticky="w", padx=(0, 6))

        for row in self._rows:
            name = row["name"]
            box = ttk.Frame(self.rows_frame)
            box.pack(fill="x", pady=1)
            box.grid_columnconfigure(4, weight=1)
            label = core.ACTION_LABELS.get(name, name)
            ttk.Label(box, text=label, width=26).grid(row=0, column=0, sticky="w")
            ent = {}
            for i, slot in enumerate(VISIBLE_SLOTS):
                e = ttk.Entry(box, width=18)
                e.insert(0, row["slots"].get(slot, ""))
                e.grid(row=0, column=1 + i, sticky="w", padx=(0, 6))
                e.bind("<KeyRelease>", self._on_key)
                e.bind("<FocusIn>", lambda ev: ev.widget.selection_range(0, "end"))
                ent[slot] = e
            # alt_negative is preserved but has no widget: the shipped game never
            # uses it, and clearing it by accident is worse than hiding it.
            self._entries[name] = ent
        self._mark_conflicts()

    # Unity's own KeyCode spelling, produced from a Tk key event.
    @staticmethod
    def _event_to_key(event) -> str | None:
        ks = event.keysym
        lower = ks.lower()
        if lower in ("shift_l", "shift_r"):
            return "left shift" if lower.endswith("l") else "right shift"
        if lower in ("control_l", "control_r"):
            return "left ctrl" if lower.endswith("l") else "right ctrl"
        if lower in ("alt_l", "alt_r"):
            return "left alt" if lower.endswith("l") else "right alt"
        if lower in ("super_l", "super_r", "win_l", "win_r"):
            return "left cmd" if lower.endswith("l") else "right cmd"
        special = {
            "space": "space", "return": "return", "kp_enter": "return",
            "escape": "escape", "tab": "tab", "backspace": "backspace",
            "delete": "delete", "insert": "insert", "home": "home", "end": "end",
            "prior": "page up", "next": "page down",
            "up": "up", "down": "down", "left": "left", "right": "right",
            "quote": "quote", "semicolon": "semicolon", "comma": "comma",
            "period": "period", "slash": "slash", "backslash": "backslash",
            "bracketleft": "left bracket", "bracketright": "right bracket",
            "minus": "minus", "equal": "equals", "grave": "backquote",
        }
        if lower in special:
            return special[lower]
        if len(lower) == 2 and lower[0] == "f" and lower[1].isdigit():
            return lower
        if lower in ("caps_lock", "num_lock", "scroll_lock", "menu"):
            return None
        if event.char and event.char.isprintable() and event.char.strip():
            return event.char.lower()
        return None

    def _on_key(self, event):
        entry = event.widget
        if event.keysym in ("BackSpace", "Delete"):
            entry.delete(0, "end")
            self._mark_conflicts()
            return "break"
        if event.keysym == "Tab":
            return None  # keep focus traversal working
        key = self._event_to_key(event)
        if key is None:
            return "break"
        entry.delete(0, "end")
        entry.insert(0, key)
        self._mark_conflicts()
        return "break"

    def _collect_rows(self) -> list[dict]:
        rows = []
        for row in self._rows:
            name = row["name"]
            ent = self._entries.get(name, {})
            slots = dict(row["slots"])  # keeps alt_negative untouched
            for s in VISIBLE_SLOTS:
                if s in ent:
                    slots[s] = ent[s].get().strip()
            rows.append({"name": name, "slots": slots})
        return rows

    def _mark_conflicts(self):
        rows = self._collect_rows()
        conf = core.conflicts(rows)
        if conf:
            parts = [f"{k}: {', '.join(v)}" for k, v in list(conf.items())[:4]]
            self.conf_lbl.configure(text="Conflitos -> " + " | ".join(parts),
                                    foreground=WARN)
        else:
            self.conf_lbl.configure(text="Sem conflitos de tecla", foreground=MUTED)

    def apply_keys(self):
        rows = self._collect_rows()
        conf = core.conflicts(rows)
        if conf:
            msg = "\n".join(f"  {k} -> {', '.join(v)}" for k, v in conf.items())
            if not messagebox.askyesno(
                    "Teclas repetidas",
                    "Estas teclas estao em mais de uma acao:\n\n" + msg +
                    "\n\nAplicar mesmo assim?"):
                return
        ok, out = self._run_locked("Aplicando teclas...", core.apply_bindings, rows)
        if ok:
            self.log(out)
            self._set_status("Teclas gravadas no mainData.", OK)
            self.refresh_all()
        else:
            self.log(out, ERR)

    def save_keys(self):
        path = filedialog.asksaveasfilename(
            title="Salvar layout de teclas", defaultextension=".json",
            filetypes=[("JSON", "*.json")], initialfile="teclas-gts.json")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"bindings": {r["name"]: r["slots"] for r in self._collect_rows()}},
                      f, indent=2, ensure_ascii=False)
        self._set_status(f"Layout salvo em {os.path.basename(path)}", OK)

    def load_keys(self):
        path = filedialog.askopenfilename(
            title="Carregar layout de teclas",
            filetypes=[("JSON", "*.json"), ("Todos", "*.*")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            messagebox.showerror("Layout invalido", str(e))
            return
        bindings = data.get("bindings", data)
        for name, spec in bindings.items():
            ent = self._entries.get(name)
            if not ent:
                continue
            for slot in VISIBLE_SLOTS:
                if slot in spec:
                    ent[slot].delete(0, "end")
                    ent[slot].insert(0, spec[slot] or "")
        self._mark_conflicts()
        self._set_status(f"Layout carregado: {os.path.basename(path)}", OK)

    def restore(self):
        if not messagebox.askyesno("Restaurar", "Desfazer todas as alteracoes "
                                               "gravadas nos dados do jogo?"):
            return
        ok, out = self._run_locked("Restaurando...", core.restore_all)
        self.log(out, OK if ok else ERR)
        self._set_status("Dados restaurados do backup original.", OK)
        self.refresh_all()

    # ------------------------------------------------------------------ tab: perf
    def _tab_perf(self):
        page = ttk.Frame(self.nb, padding=12)
        self.nb.add(page, text="Desempenho")

        left = ttk.Frame(page)
        left.pack(side="left", fill="both", expand=True)
        ttk.Label(left, text="Perfil grafico", style="Title.TLabel",
                  font=("Segoe UI Semibold", 11)).pack(anchor="w")

        self.profile_var = tk.StringVar(value="balanced")
        for key in core.PROFILES:
            box = ttk.Frame(left)
            box.pack(fill="x", pady=3)
            ttk.Radiobutton(box, text=core.PROFILE_LABELS[key], value=key,
                            variable=self.profile_var).pack(anchor="w")
            ttk.Label(box, text="   " + DESCRIPTIONS[key], style="Sub.TLabel").pack(anchor="w")

        fps = ttk.Frame(left)
        fps.pack(fill="x", pady=(14, 0))
        ttk.Label(fps, text="Limite de FPS:").pack(side="left")
        self.fps_var = tk.StringVar(value="120")
        sp = ttk.Spinbox(fps, from_=0, to=240, increment=10, width=6,
                         textvariable=self.fps_var)
        sp.pack(side="left", padx=(8, 6))
        ttk.Label(fps, text="0 = nao alterar", style="Sub.TLabel").pack(side="left")
        ttk.Label(left,
                  text="O jogo original trava em 25/32 FPS. Valores acima de 127\n"
                       "sao aplicados como 120 porque a instrucao IL e de 1 byte.",
                  style="Sub.TLabel").pack(anchor="w", pady=(6, 0))

        aa = ttk.Frame(left)
        aa.pack(fill="x", pady=(10, 0))
        ttk.Label(aa, text="Antialiasing (MSAA):").pack(side="left")
        self.aa_var = tk.StringVar(value="4x")
        cb = ttk.Combobox(aa, textvariable=self.aa_var,
                          values=("Desligado", "2x", "4x", "8x"),
                          width=10, state="readonly")
        cb.pack(side="left", padx=(8, 6))
        ttk.Label(aa, text="suaviza as bordas em telas grandes", style="Sub.TLabel").pack(side="left")

        self.seed_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(left, text="Gravar PlayerPrefs (modo teclado, sem cap)",
                        variable=self.seed_var).pack(anchor="w", pady=(12, 0))

        act = ttk.Frame(left)
        act.pack(fill="x", pady=(14, 0))
        ttk.Button(act, text="Aplicar perfil", style="Accent.TButton",
                   command=self.apply_perf).pack(side="left")
        ttk.Button(act, text="Ver configuracoes", command=self.show_quality).pack(side="left", padx=6)

        right = ttk.Frame(page, padding=(16, 0, 0, 0))
        right.pack(side="left", fill="both", expand=True)
        ttk.Label(right, text="Niveis de qualidade no jogo", style="Title.TLabel",
                  font=("Segoe UI Semibold", 11)).pack(anchor="w", pady=(0, 6))
        cols = ("nome", "luzes", "sombra", "lod", "tex", "msaa")
        self.qtree = ttk.Treeview(right, columns=cols, show="headings", height=7)
        for c, w, t in (("nome", 90, "Nivel"), ("luzes", 60, "Luzes"),
                        ("sombra", 70, "Sombras"), ("lod", 50, "LOD"),
                        ("tex", 60, "Textura"), ("msaa", 55, "MSAA")):
            self.qtree.heading(c, text=t)
            self.qtree.column(c, width=w, anchor="center")
        self.qtree.pack(fill="both", expand=True)

        self.perf_info = ttk.Label(right, text="", style="Sub.TLabel",
                                   justify="left")
        self.perf_info.pack(anchor="w", pady=(10, 0))

    def _aa_samples(self) -> int:
        return {"Desligado": 0, "2x": 2, "4x": 4, "8x": 8}.get(self.aa_var.get(), 4)

    def apply_perf(self):
        profile = self.profile_var.get()
        try:
            fps = int(self.fps_var.get() or 0)
        except ValueError:
            messagebox.showerror("FPS invalido", "Informe um numero.")
            return
        ok, out = self._run_locked("Aplicando perfil...", core.apply_profile,
                                   profile, fps, self._aa_samples())
        self.log(out, OK if ok else ERR)
        if ok and self.seed_var.get():
            ok2, out2 = self._run_locked("Gravando PlayerPrefs...", core.seed_prefs)
            self.log(out2, OK if ok2 else WARN)
        self._set_status(f"Perfil '{core.PROFILE_LABELS[profile]}' aplicado.", OK)
        self.refresh_all()

    def show_quality(self):
        q = core.quality_summary()
        for i in self.qtree.get_children():
            self.qtree.delete(i)
        for i, lv in enumerate(q.get("levels", [])):
            self.qtree.insert("", "end", values=(
                lv["name"], lv["pixelLightCount"], lv["shadowDistance"],
                lv["lodBias"], lv["textureQuality"],
                lv.get("antiAliasing") if lv.get("antiAliasing") else "off"))
        kids = self.qtree.get_children()
        if kids:
            self.qtree.selection_set(kids[min(q.get("current", 0), len(kids) - 1)])

    # ----------------------------------------------------------------- tab: tools
    def _tab_tools(self):
        page = ttk.Frame(self.nb, padding=12)
        self.nb.add(page, text="Ferramentas")

        def item(title, desc, cmd, accent=False):
            box = ttk.Frame(page)
            box.pack(fill="x", pady=4)
            ttk.Label(box, text=title, width=26).pack(side="left")
            ttk.Label(box, text=desc, style="Sub.TLabel").pack(side="left")
            ttk.Button(box, text="Executar", style="Accent.TButton" if accent else "TButton",
                       command=cmd).pack(side="right")

        item("Extrair do APK", "reconstroi work/Data a partir do .apk", self.do_extract, True)
        item("Inventario de assets", "conta objetos, formatos e cenas", self.do_inventory)
        item("Exportar texturas", "ETC1/ETC2 -> PNG em Assets/Extracted", self.do_export_tex)
        item("Exportar malhas", "meshes -> OBJ", self.do_export_mesh)
        item("Exportar tudo", "texturas, malhas, audio e texto", self.do_export_all)
        item("Gravar PlayerPrefs", "modo teclado + sem cap de FPS", self.do_seed)
        item("Restaurar original", "volta mainData e DLL ao estado do APK", self.restore)

        ttk.Separator(page).pack(fill="x", pady=12)
        ttk.Label(page, text="Executar o jogo", style="Title.TLabel",
                  font=("Segoe UI Semibold", 11)).pack(anchor="w")
        self.launch_lbl = ttk.Label(page, text="", style="Sub.TLabel", justify="left")
        self.launch_lbl.pack(anchor="w", pady=(4, 6))
        ttk.Button(page, text="Iniciar jogo", style="Accent.TButton",
                   command=self.do_launch).pack(anchor="w")

    def do_extract(self):
        apk = filedialog.askopenfilename(
            title="Selecione o APK",
            filetypes=[("Android package", "*.apk"), ("Todos", "*.*")])
        if not apk:
            return
        ok, out = self._run_locked("Extraindo APK...", core.extract_apk, apk)
        self.log(out, OK if ok else ERR)
        self._set_status("APK extraido." if ok else "Falha ao extrair.", OK if ok else ERR)
        self.refresh_all()

    def do_inventory(self):
        ok, out = self._run_locked("Inventariando...", core.make_inventory)
        self.log(out, OK if ok else ERR)
        self.refresh_all()

    def _export(self, types):
        ok, out = self._run_locked("Exportando assets...", core.export_assets, types)
        self.log(out, OK if ok else ERR)
        self._set_status("Exportacao concluida." if ok else "Falha na exportacao.",
                         OK if ok else ERR)

    def do_export_tex(self):
        self._export("textures")

    def do_export_mesh(self):
        self._export("meshes")

    def do_export_all(self):
        self._export("textures,meshes,audio,text")

    def do_seed(self):
        ok, out = self._run_locked("Gravando PlayerPrefs...", core.seed_prefs)
        self.log(out, OK if ok else ERR)
        self._set_status("PlayerPrefs gravados." if ok else "Falha ao gravar.", OK if ok else ERR)

    def do_launch(self):
        ok, out = core.launch_game()
        self.log(out, OK if ok else WARN)
        if ok:
            self._set_status("Jogo iniciado.", OK)
        else:
            messagebox.showinfo("Jogo nao encontrado", out)

    # ------------------------------------------------------------------- tab: log
    def _tab_log(self):
        page = ttk.Frame(self.nb, padding=10)
        self.nb.add(page, text="Registro")
        self.log_text = tk.Text(page, bg="#0f1114", fg="#cfd4dc", insertbackground=FG,
                                relief="flat", wrap="word", font=("Consolas", 9),
                                padx=10, pady=8)
        sb = ttk.Scrollbar(page, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=sb.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.log_text.tag_configure("ok", foreground=OK)
        self.log_text.tag_configure("err", foreground=ERR)
        self.log_text.tag_configure("warn", foreground=WARN)

    # ------------------------------------------------------------------- plumbing
    def log(self, text: str, color: str | None = None):
        if not text:
            return
        tag = {OK: "ok", ERR: "err", WARN: "warn"}.get(color or "")
        self.log_text.insert("end", text.rstrip() + "\n", tag or ())
        self.log_text.see("end")

    def _set_status(self, text: str, color: str = MUTED):
        self.status_lbl.configure(text=text)
        self.status_dot.itemconfigure(self._dot, fill=color)

    def _run_locked(self, message, fn, *args):
        """Run a blocking operation in a worker thread, keeping the UI alive."""
        if self._busy:
            return 1, "Ocupado, aguarde a operacao atual terminar."
        self._busy = True
        self._set_status(message, ACCENT)
        self.progress.pack(side="right")
        self.progress.start(14)
        self.update_idletasks()

        box: dict = {}

        def work():
            try:
                box["result"] = fn(*args)
            except Exception as e:  # noqa: BLE001 - reported in the log
                box["result"] = (1, f"[erro] {type(e).__name__}: {e}")

        t = threading.Thread(target=work, daemon=True)
        t.start()

        done = tk.IntVar(self)

        def poll():
            if t.is_alive():
                self.after(80, poll)
            else:
                done.set(1)

        self.after(80, poll)
        self.wait_variable(done)          # keeps processing Tk events
        self.progress.stop()
        self.progress.pack_forget()
        self._busy = False
        return box.get("result", (1, "[erro] operacao sem resultado"))

    # -------------------------------------------------------------------- refresh
    def refresh_all(self):
        try:
            self._refresh_all()
        except Exception as e:  # noqa: BLE001 - keep the window usable
            self._set_status(f"Erro: {type(e).__name__}: {e}", ERR)
            self.log(f"[erro] {type(e).__name__}: {e}", ERR)

    def _refresh_all(self):
        data = core.resolve_data()
        if data:
            self.path_lbl.configure(text=f"Dados: {data}")
        else:
            self.path_lbl.configure(text="Dados: nao encontrados (use Ferramentas > Extrair)")

        self._rows = core.read_bindings()
        if self._rows:
            self._build_rows()
            self.show_quality()
            ok, msg = True, f"{len(self._rows)} acoes de teclado carregadas"
        else:
            ok, msg = False, "sem mainData - extraia o APK primeiro"

        caps = core.fps_cap()
        capped = any(v in (25, 32) for v in caps)
        if caps:
            self.perf_info.configure(
                text=("Cap de FPS na DLL: " + ", ".join(str(v) for v in caps) +
                      ("\n(ainda limitado a 25/32 -> aplique um perfil)" if capped else
                       "\n(cap removido)")))
        else:
            self.perf_info.configure(text="DLL: nao encontrada")

        exe = core.game_exe()
        if exe:
            self.launch_lbl.configure(
                text=f"Build encontrado: {exe}\nInicia com as teclas e o perfil aplicados.",
                foreground=FG)
        else:
            self.launch_lbl.configure(
                text="Nenhum build do jogo encontrado.\n"
                     "O jogo roda com o player do Unity 4.6.8f1: coloque a pasta\n"
                     "do build em  game/  e o botao abaixo passa a funcionar.",
                foreground=MUTED)

        if ok:
            self._set_status(msg, OK)
        else:
            self._set_status(msg, WARN)


def _crash_file() -> str:
    base = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.getcwd()
    return os.path.join(base, "gts-crash.log")


def _report_crash(exc_type, exc, tb):
    import traceback
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    try:
        with open(_crash_file(), "w", encoding="utf-8") as f:
            f.write(text)
    except Exception:
        pass
    try:
        from tkinter import messagebox
        messagebox.showerror("GTS - erro",
                             f"{exc_type.__name__}: {exc}\n\nDetalhes: {_crash_file()}")
    except Exception:
        pass


def main():
    sys.excepthook = _report_crash
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    try:
        app = App()
    except Exception as e:  # noqa: BLE001
        import traceback
        _report_crash(type(e), e, e.__traceback__)
        raise
    app.log("Grand Truck Simulator - control panel\n"
            "Tudo que este painel grava pode ser desfeito em Ferramentas > Restaurar.\n")
    if core.resolve_data():
        app.log(f"Dados do jogo: {core.resolve_data()}")
    else:
        app.log("Dados do jogo nao encontrados: use Ferramentas > Extrair do APK.\n"
                "Ou coloque este executavel ao lado da pasta work/Data.", WARN)
    app.mainloop()


if __name__ == "__main__":
    main()
