# app_gui_qci.py — DocShift Q-Flow V2.0 (UI corporativa melhorada + LOGO)
# Requer: pip install customtkinter pillow pandas
#
# Mantém:
# - resolver runner (dev/empacotado)
# - converter subprocess com fallback + tail em erro
# - sanitize de Caracteristica
# - regra K para zerar Medicoes/Ferramenta no passo 1
# - OverrideDialog para edição manual (prefill só se K*)
# - montar PDF com lote no nome
# - botões Abrir pasta / Abrir resultado
# - threads nos 2 passos
#
# LOGO:
# - Usa logo.png ao lado do app (ou dentro do bundle via resource_path)
# - Clique na logo para trocar (opcional e útil)

import os, sys, re, platform, traceback, subprocess, threading
import tkinter as tk
from tkinter import filedialog, messagebox
from datetime import datetime

try:
    import customtkinter as ctk
except ImportError as _e:
    raise SystemExit(
        "Este layout usa CustomTkinter.\nInstale: pip install customtkinter\n"
        f"Detalhe: {type(_e).__name__}: {_e}"
    )

from PIL import Image

# ===============================
# VISUAL (mais “produto final”)
# ===============================
GREEN = "#0B8F4D"
GREEN_HOVER = "#087B42"
GREEN_LIGHT = "#E9F5EE"
BORDER = "#C9DED1"
TEXT = "#1F2937"
RED = "#D32F2F"
RED_HOVER = "#B71C1C"
WHITE = "#FFFFFF"
GRAY = "#6B7280"

APP_NAME = "DocShift"
APP_TITLE = "DocShift — Q-Flow V2.0"
DEFAULT_OUTPUT_DIRNAME = "saida_qci"

PREENCHEDOR_NAME = "preencher_qci"
CONVERTER_NAME = "converter"

LOGO_FILENAME = "logo.png"
LOGO_SIZE = (170, 52)  # ajuste fino aqui

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("green")


def resource_path(rel_path: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(__file__))
    return os.path.join(base, rel_path)


def open_path(path: str):
    if not path or not os.path.exists(path):
        return
    try:
        sysname = platform.system().lower()
        if sysname.startswith("win"):
            os.startfile(path)  # type: ignore
        elif sysname == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception as e:
        messagebox.showwarning("Não foi possível abrir", f"{path}\n\nErro: {e}")


# ===============================
# runner (dev/empacotado)
# ===============================
def _resolve_runner(base_name: str) -> list[str]:
    cand = []

    if getattr(sys, "frozen", False):
        cand += [
            os.path.join(os.path.dirname(sys.executable), base_name + ".exe"),
            resource_path(base_name + ".exe"),
        ]
        for p in cand:
            if os.path.exists(p):
                return [p]
        raise FileNotFoundError(
            f"{base_name}.exe não encontrado. "
            f"No app empacotado você PRECISA incluir {base_name}.exe no build (add-binary)."
        )

    here = os.path.dirname(__file__)
    cand += [
        os.path.join(here, base_name + ".exe"),
        os.path.join(here, base_name + ".py"),
        resource_path(base_name + ".exe"),
        resource_path(base_name + ".py"),
    ]
    for p in cand:
        if os.path.exists(p):
            if p.lower().endswith(".exe"):
                return [p]
            return [sys.executable, p]

    raise FileNotFoundError(f"{base_name} (.exe ou .py) não encontrado nas pastas esperadas.")


def _run_and_tail(cmd: list[str], cwd: str | None, env: dict, tolerate: bool) -> int:
    creationflags = 0
    startupinfo = None
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

    with subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        cwd=cwd,
        env=env,
        creationflags=creationflags,
        startupinfo=startupinfo,
    ) as proc:
        assert proc.stdout is not None
        lines = []
        for line in proc.stdout:
            lines.append(line.rstrip("\n"))
        ret = proc.wait()

    if ret != 0 and not tolerate:
        tail = "\n".join(lines[-60:])
        raise RuntimeError(
            f"Processo retornou código {ret}.\n\n--- Output ---\n{tail}\n--- Fim ---"
        )
    return ret


# ===============================
# PASSO 1: converter
# ===============================
def run_converter_subprocess(cpk_pdf_path: str, out_dir: str) -> str:
    if not os.path.exists(cpk_pdf_path):
        raise FileNotFoundError(f"CPK não existe: {cpk_pdf_path}")
    os.makedirs(out_dir, exist_ok=True)

    excel_out = os.path.join(out_dir, "CPK_convertido.xlsx")

    runner = _resolve_runner(CONVERTER_NAME)
    cmd1 = runner + ["--cpk", cpk_pdf_path, "--excel-out", excel_out]

    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"

    ret = _run_and_tail(cmd1, cwd=out_dir, env=env, tolerate=False)
    if ret == 0 and os.path.exists(excel_out):
        return excel_out

    # fallback (se o converter ignorar args)
    cmd2 = runner
    _run_and_tail(cmd2, cwd=out_dir, env=env, tolerate=False)

    if os.path.exists(excel_out):
        return excel_out

    cand = []
    for root, _, files in os.walk(out_dir):
        for f in files:
            if f.lower().endswith(".xlsx"):
                cand.append(os.path.join(root, f))
    cand = sorted(cand, key=os.path.getmtime, reverse=True)
    if cand:
        return cand[0]

    raise RuntimeError("Converter terminou mas não encontrei o CPK_convertido.xlsx.")


def _sanitize_excel_titles(excel_path: str):
    try:
        import pandas as pd

        df = pd.read_excel(excel_path)
        if "Caracteristica" not in df.columns:
            return

        pat = re.compile(r"(\d{1,3})(?:[.)]|[-:])?\s+(.+)$")

        def fix_one(v):
            s = str(v).strip() if pd.notna(v) else ""
            m = pat.search(s)
            if not m:
                return v
            num = m.group(1).zfill(2)
            rest = m.group(2)
            rest = re.sub(r"^\d{6,}\s+DWG_[A-Z0-9_]+\s*", "", rest, flags=re.I)
            rest = re.sub(r"\bLen\.?\b", "Len", rest, flags=re.I)
            rest = rest.replace("×", "x").replace("X", "x")
            rest = re.sub(r"\s+", " ", rest).strip()
            return f"{num} {rest}"

        df["Caracteristica"] = df["Caracteristica"].map(fix_one)
        df.to_excel(excel_path, index=False)
    except Exception:
        pass


def _blank_step2_fields(excel_path: str):
    """
    REGRA:
    - Se QUALQUER coluna de ferramenta/QS começar com 'K' => mantém Ferramenta e Medicoes.
    - Caso contrário => zera Ferramenta/QS e Medicoes.
    """
    import pandas as pd

    df = pd.read_excel(excel_path)

    if "Medicoes" not in df.columns:
        df["Medicoes"] = ""

    def _norm_col(c: str) -> str:
        return re.sub(r"[^a-z0-9]+", "", c.lower())

    tool_cols = []
    for c in df.columns:
        nc = _norm_col(str(c))
        if "ferramenta" in nc or nc == "qs":
            tool_cols.append(c)

    if not tool_cols:
        if "Ferramenta" not in df.columns:
            df["Ferramenta"] = ""
        tool_cols = ["Ferramenta"]

    def is_k_any_row(row) -> bool:
        for c in tool_cols:
            v = row.get(c, "")
            s = ("" if pd.isna(v) else str(v)).strip().upper()
            if s.startswith("K"):
                return True
        return False

    mask_k = df.apply(is_k_any_row, axis=1)

    df.loc[~mask_k, "Medicoes"] = ""
    for c in tool_cols:
        df.loc[~mask_k, c] = ""

    df.to_excel(excel_path, index=False)


def _get_lote_from_excel(excel_path: str) -> str:
    try:
        import pandas as _pd
        df = _pd.read_excel(excel_path)
    except Exception:
        return "lote"

    if "Lote" in df.columns:
        vals = [str(v).strip() for v in df["Lote"].tolist() if str(v).strip()]
        if vals:
            return vals[0]

    cols_map = {re.sub(r"\W+", "", str(c)).lower(): c for c in df.columns}
    for key in ("lote", "lot", "lotnumber", "lotno", "n_lote", "loteid"):
        if key in cols_map:
            c = cols_map[key]
            vals = [str(v).strip() for v in df[c].tolist() if str(v).strip()]
            if vals:
                return vals[0]
    return "lote"


def _safe_filename_component(s: str) -> str:
    s = str(s).strip() or "lote"
    s = s.replace(" ", "_")
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", s)
    return s[:60] or "lote"


# ===============================
# PASSO 2: preencher/montar
# ===============================
def run_preencher_qci_subprocess(excel_path: str, qci_pdf_path: str, out_dir: str, cpk_path: str = "") -> str:
    if not os.path.exists(excel_path):
        raise FileNotFoundError(f"Excel não existe: {excel_path}")
    if not os.path.exists(qci_pdf_path):
        raise FileNotFoundError(f"QCI não existe: {qci_pdf_path}")

    os.makedirs(out_dir, exist_ok=True)

    lote = _safe_filename_component(_get_lote_from_excel(excel_path))
    ts = datetime.now().strftime("%Y-%m-%d")
    out_pdf = os.path.join(out_dir, f"QCI_Preenchido_{lote}_{ts}.pdf")

    runner = _resolve_runner(PREENCHEDOR_NAME)
    cmd = runner + [
        "--excel", excel_path,
        "--qci", qci_pdf_path,
        "--out", out_pdf,
        "--preserve", "1",
        "--win", "420",
        "--fuzz", "70",
        "--font", "10",
        "--fill-mode", "truncate",
        "--debug", "1",
    ]
    if cpk_path:
        cmd += ["--cpk-in", cpk_path]

    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"

    with subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        bufsize=1,
    ) as proc:
        assert proc.stdout is not None
        lines = []
        for line in proc.stdout:
            lines.append(line.rstrip("\n"))
        ret = proc.wait()

    if ret != 0:
        tail = "\n".join(lines[-60:])
        raise RuntimeError(
            f"montador retornou código {ret}.\n\n--- Output ---\n{tail}\n--- Fim ---"
        )

    if os.path.exists(out_pdf):
        return out_pdf

    cand = sorted(
        [p for p in os.listdir(out_dir) if p.lower().endswith(".pdf")],
        key=lambda x: os.path.getmtime(os.path.join(out_dir, x)),
        reverse=True,
    )
    if cand:
        return os.path.join(out_dir, cand[0])

    raise RuntimeError("Não foi possível localizar o arquivo de saída.")


# ===============================
# OverrideDialog
# ===============================
class OverrideDialog(ctk.CTkToplevel):
    """
    - Prefill SOMENTE se ferramenta for K*
    - Detecção robusta: usa qualquer coluna que contenha "ferramenta" ou seja "qs"
    """

    def __init__(self, master, excel_path: str):
        super().__init__(master)
        self.title("Editar medições / QS")
        self.geometry("940x500")
        self.grab_set()
        self.configure(fg_color=WHITE)
        self.resizable(True, True)

        import pandas as pd
        self.pd = pd
        self.excel_path = excel_path
        self.df = pd.read_excel(excel_path)

        def _norm_col(c: str) -> str:
            return re.sub(r"[^a-z0-9]+", "", str(c).lower())

        self.tool_cols = []
        for c in self.df.columns:
            nc = _norm_col(c)
            if "ferramenta" in nc or nc == "qs":
                self.tool_cols.append(c)

        if not self.tool_cols:
            if "Ferramenta" not in self.df.columns:
                self.df["Ferramenta"] = ""
            self.tool_cols = ["Ferramenta"]

        self.col_qs = None
        for c in self.tool_cols:
            if "ferramenta" in _norm_col(c):
                self.col_qs = c
                break
        if self.col_qs is None:
            self.col_qs = self.tool_cols[0]

        # topo
        header = ctk.CTkFrame(self, fg_color=WHITE)
        header.pack(fill="x", padx=16, pady=(16, 10))
        ctk.CTkLabel(
            header,
            text="Alterações rápidas",
            font=("Segoe UI", 16, "bold"),
            text_color=TEXT
        ).pack(side="left")

        grid = ctk.CTkFrame(self, fg_color=WHITE)
        grid.pack(fill="both", expand=True, padx=16, pady=8)

        ctk.CTkLabel(grid, text="CARACTERÍSTICA", text_color=TEXT, font=("Segoe UI", 12, "bold")).grid(
            row=0, column=0, padx=10, pady=(10, 6), sticky="w"
        )

        self.chars = (
            sorted(self.df["Caracteristica"].astype(str).unique())
            if "Caracteristica" in self.df.columns
            else []
        )
        self.sel_char = tk.StringVar(value=(self.chars[0] if self.chars else ""))

        self.cb_char = ctk.CTkComboBox(
            grid,
            values=self.chars,
            variable=self.sel_char,
            width=560,
            command=lambda _v=None: self._load_current(),
        )
        self.cb_char.grid(row=0, column=1, columnspan=3, padx=10, pady=(10, 6), sticky="we")

        self.btn_prev = ctk.CTkButton(grid, text="Anterior", width=100, command=lambda: self._nav_char(-1))
        self.btn_next = ctk.CTkButton(grid, text="Próximo", width=100, command=lambda: self._nav_char(1))
        self.btn_prev.grid(row=0, column=4, padx=(6, 3), pady=(10, 6), sticky="e")
        self.btn_next.grid(row=0, column=5, padx=(3, 10), pady=(10, 6), sticky="e")

        ctk.CTkLabel(grid, text="FERRAMENTA (QS) — manual", text_color=TEXT, font=("Segoe UI", 12, "bold")).grid(
            row=1, column=0, padx=10, pady=6, sticky="w"
        )
        self.entry_qs = ctk.CTkEntry(grid, width=460)
        self.entry_qs.grid(row=1, column=1, padx=(0, 10), pady=6, sticky="w")

        ctk.CTkLabel(grid, text="MEDIÇÕES", text_color=TEXT, font=("Segoe UI", 12, "bold")).grid(
            row=2, column=0, padx=10, pady=(10, 6), sticky="nw"
        )

        self.med_frame = ctk.CTkScrollableFrame(grid, height=180, fg_color=WHITE)
        self.med_frame.grid(row=2, column=1, columnspan=4, padx=10, pady=(6, 6), sticky="nsew")

        self.med_entries = []

        self.btn_add = ctk.CTkButton(
            grid, text="+", width=36, fg_color=GREEN, hover_color=GREEN_HOVER, command=self._add_med
        )
        self.btn_add.grid(row=2, column=5, padx=(0, 10), pady=(6, 6), sticky="n")

        actions = ctk.CTkFrame(self, fg_color=WHITE)
        actions.pack(pady=(6, 16))

        ctk.CTkButton(
            actions, text="Aplicar",
            fg_color=GREEN, hover_color=GREEN_HOVER,
            command=self._apply_current
        ).pack(side="left", padx=6)

        ctk.CTkButton(actions, text="Concluir", command=self._save_and_close).pack(side="left", padx=6)

        ctk.CTkButton(
            actions, text="Cancelar",
            fg_color="#E5E7EB", text_color=TEXT, hover_color="#D1D5DB",
            command=self._close
        ).pack(side="left", padx=6)

        grid.columnconfigure(1, weight=1)
        grid.rowconfigure(2, weight=1)

        self._load_current()
        self.bind("<Control-Right>", lambda e: self._nav_char(1))
        self.bind("<Control-Left>", lambda e: self._nav_char(-1))

    def _nav_char(self, step: int):
        if not self.chars:
            return
        self._apply_current(autosave=True, silent=True)

        cur = self.sel_char.get()
        try:
            idx = self.chars.index(cur)
        except ValueError:
            idx = 0
        idx = max(0, min(len(self.chars) - 1, idx + step))
        self.sel_char.set(self.chars[idx])
        self.cb_char.set(self.chars[idx])
        self._load_current()
        self.cb_char.focus_set()

    def _row_idx(self):
        sel = self.sel_char.get()
        if "Caracteristica" not in self.df.columns:
            return None
        idx = self.df.index[self.df["Caracteristica"].astype(str) == sel]
        return idx[0] if len(idx) else None

    def _clear_meds(self):
        for e in self.med_entries:
            e.destroy()
        self.med_entries.clear()

    def _add_med(self, value: str = ""):
        e = ctk.CTkEntry(self.med_frame, width=140)
        e.insert(0, value)
        e.pack(side="left", padx=(0, 6), pady=6)
        self.med_entries.append(e)

    def _load_current(self):
        i = self._row_idx()
        self.entry_qs.delete(0, "end")
        self._clear_meds()
        self._add_med()

        if i is None:
            return

        def _cell_str(v) -> str:
            return "" if self.pd.isna(v) else str(v).strip()

        qs_val = ""
        for c in self.tool_cols:
            if c in self.df.columns:
                v = _cell_str(self.df.at[i, c])
                if v:
                    qs_val = v
                    break

        meds_raw = _cell_str(self.df.at[i, "Medicoes"]) if "Medicoes" in self.df.columns else ""
        is_k = qs_val.upper().startswith("K")
        if not is_k:
            return

        self.entry_qs.insert(0, qs_val)

        self._clear_meds()
        meds = []
        if meds_raw:
            meds_raw = re.sub(r"(?<=\d),(?=\d)", ".", meds_raw)
            parts = (
                re.split(r"[;|/\r\n]+|\s{2,}", meds_raw)
                if re.search(r"[;|/\r\n]|\s{2,}", meds_raw)
                else [meds_raw]
            )
            meds = [p.strip() for p in parts if p.strip()]

        if meds:
            for m in meds:
                self._add_med(m)
        else:
            self._add_med()

    def _apply_current(self, autosave=True, silent=False):
        i = self._row_idx()
        if i is None:
            if not silent:
                messagebox.showwarning("Atenção", "Selecione uma característica.")
            return

        novo_qs = (self.entry_qs.get() or "").strip()

        if self.col_qs in self.df.columns:
            self.df.at[i, self.col_qs] = novo_qs
        for c in self.tool_cols:
            if c in self.df.columns:
                self.df.at[i, c] = novo_qs

        vals = [e.get().strip() for e in self.med_entries]
        vals = [v.replace(",", ".") for v in vals if v != ""]
        if "Medicoes" not in self.df.columns:
            self.df["Medicoes"] = ""
        self.df.at[i, "Medicoes"] = "; ".join(vals) if vals else ""

        if autosave:
            self.df.to_excel(self.excel_path, index=False)
            if not silent:
                messagebox.showinfo("OK", "Alterações salvas na planilha.")

    def _save_and_close(self):
        self._apply_current(autosave=True, silent=True)
        self.grab_release()
        self.destroy()

    def _close(self):
        self.grab_release()
        self.destroy()


# ===============================
# UI helpers
# ===============================
def step_block(master, title: str):
    frame = ctk.CTkFrame(master, fg_color=GREEN_LIGHT, corner_radius=10, border_width=1, border_color=BORDER)
    frame.pack(fill="x", padx=24, pady=12)

    header = ctk.CTkLabel(
        frame,
        text=title,
        fg_color=GREEN,
        text_color=WHITE,
        corner_radius=8,
        height=34,
        anchor="w",
        padx=14,
        font=("Segoe UI", 13, "bold"),
    )
    header.pack(fill="x", padx=8, pady=8)

    body = ctk.CTkFrame(frame, fg_color=WHITE, corner_radius=8)
    body.pack(fill="x", padx=8, pady=(0, 10))

    return frame, body


def outline_button(master, text: str, command, width: int = 150):
    return ctk.CTkButton(
        master,
        text=text,
        fg_color=WHITE,
        text_color=TEXT,
        border_width=1,
        border_color=BORDER,
        hover_color="#F3F4F6",
        command=command,
        height=32,
        width=width,
    )


# ===============================
# APP
# ===============================
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("980x640")
        self.minsize(920, 560)
        self.configure(fg_color=WHITE)

        self.cpk_pdf_path = ""
        self.qci_pdf_path = ""
        self.output_dir = ""
        self.excel_path = ""
        self.result_path = ""
        self.logo_path = resource_path(LOGO_FILENAME)

        # ===== HEADER (LOGO + TÍTULO) =====
        top = ctk.CTkFrame(self, fg_color=WHITE)
        top.pack(fill="x", padx=24, pady=(16, 8))
        top.grid_columnconfigure(1, weight=1)

        self.logo_lbl = ctk.CTkLabel(top, text="")
        self.logo_lbl.grid(row=0, column=0, sticky="w")

        self._load_logo_if_any(self.logo_path)

        # clique para trocar a logo (opcional)
        self.logo_lbl.bind("<Button-1>", lambda e: self._pick_logo())

        ctk.CTkLabel(
            top,
            text=APP_TITLE,
            font=("Segoe UI", 20, "bold"),
            text_color=TEXT
        ).grid(row=0, column=1, sticky="e")

        # ===== CONTENT =====
        content = ctk.CTkFrame(self, fg_color=WHITE)
        content.pack(fill="both", expand=True)

        # ===== PASSO 1 =====
        _, p1 = step_block(content, "PASSO 1 - Processamento CPK")

        row1 = ctk.CTkFrame(p1, fg_color=WHITE)
        row1.pack(fill="x", padx=14, pady=8)

        self.btn_pick_cpk = ctk.CTkButton(
            row1,
            text="Escolher CPK.pdf",
            fg_color=GREEN,
            hover_color=GREEN_HOVER,
            width=170,
            command=self._pick_cpk,
        )
        self.btn_pick_cpk.pack(side="left")

        self.entry_cpk = ctk.CTkEntry(row1)
        self.entry_cpk.pack(side="left", fill="x", expand=True, padx=12)

        # status como "badge"
        self.status_p1 = ctk.CTkLabel(
            p1,
            text="",
            fg_color="#D1FAE5",
            text_color=GREEN,
            corner_radius=12,
            padx=12,
            pady=4,
            font=("Segoe UI", 11, "bold"),
        )
        self.status_p1.pack(anchor="e", padx=16, pady=(0, 8))

        # ===== PASSO 2 =====
        _, p2 = step_block(content, "PASSO 2 - Montagem QCI")

        row2 = ctk.CTkFrame(p2, fg_color=WHITE)
        row2.pack(fill="x", padx=14, pady=8)

        self.btn_pick_qci = ctk.CTkButton(
            row2,
            text="Escolher QCI.pdf",
            fg_color=GREEN,
            hover_color=GREEN_HOVER,
            width=170,
            state="disabled",
            command=self._pick_qci,
        )
        self.btn_pick_qci.pack(side="left")

        self.entry_qci = ctk.CTkEntry(row2)
        self.entry_qci.pack(side="left", fill="x", expand=True, padx=12)

        self.btn_run_step2 = ctk.CTkButton(
            p2,
            text="Executar Montagem",
            fg_color=GREEN,
            hover_color=GREEN_HOVER,
            height=38,
            font=("Segoe UI", 12, "bold"),
            state="disabled",
            command=self._run_step2,
        )
        self.btn_run_step2.pack(anchor="e", padx=16, pady=(4, 8))

        self.lbl_result = ctk.CTkLabel(p2, text="Resultado: —", text_color=GRAY, font=("Segoe UI", 11))
        self.lbl_result.pack(anchor="w", padx=16, pady=(0, 8))

        tools = ctk.CTkFrame(p2, fg_color=WHITE)
        tools.pack(fill="x", padx=16, pady=(0, 10))

        self.btn_open_folder = outline_button(
            tools, "Abrir pasta",
            lambda: open_path(self.output_dir),
            width=140
        )
        self.btn_open_file = outline_button(
            tools, "Abrir resultado",
            lambda: open_path(self.result_path),
            width=160
        )
        self.btn_open_folder.pack(side="left", padx=(0, 10))
        self.btn_open_file.pack(side="left")

        # estados iniciais
        self.btn_open_folder.configure(state="disabled")
        self.btn_open_file.configure(state="disabled")

        # ===== RESET =====
        ctk.CTkButton(
            content,
            text="Iniciar Novo Relatório",
            fg_color=RED,
            hover_color=RED_HOVER,
            height=48,
            font=("Segoe UI", 14, "bold"),
            command=self._reset,
        ).pack(fill="x", padx=40, pady=16)

        # ===== FOOTER =====
        ctk.CTkLabel(self, text="By: Ronnie Corá", text_color=GRAY, font=("Segoe UI", 10)).pack(pady=(0, 12))

    # ===============================
    # LOGO
    # ===============================
    def _load_logo_if_any(self, path: str):
        if not path or not os.path.exists(path):
            # mantém espaço sem quebrar layout
            self.logo_lbl.configure(text="", image=None)
            return
        try:
            img = Image.open(path)
            self._logo_ctk = ctk.CTkImage(light_image=img, dark_image=img, size=LOGO_SIZE)
            self.logo_lbl.configure(image=self._logo_ctk, text="")
        except Exception:
            self.logo_lbl.configure(text="", image=None)

    def _pick_logo(self):
        path = filedialog.askopenfilename(
            title="Selecione a LOGO (PNG)",
            filetypes=[("PNG", "*.png")]
        )
        if not path:
            return
        self.logo_path = path
        self._load_logo_if_any(path)

    # ===============================
    # AÇÕES UI
    # ===============================
    def _pick_cpk(self):
        path = filedialog.askopenfilename(title="Selecione o CPK.pdf", filetypes=[("PDF", "*.pdf")])
        if not path:
            return

        self.cpk_pdf_path = path
        self.entry_cpk.delete(0, "end")
        self.entry_cpk.insert(0, path)

        base_dir = os.path.dirname(path)
        out_dir = os.path.abspath(os.path.join(base_dir, DEFAULT_OUTPUT_DIRNAME))
        os.makedirs(out_dir, exist_ok=True)
        self.output_dir = out_dir

        # reset de resultados
        self.status_p1.configure(text="")
        self.excel_path = ""
        self.qci_pdf_path = ""
        self.entry_qci.delete(0, "end")
        self.lbl_result.configure(text="Resultado: —")
        self.result_path = ""

        self.btn_open_folder.configure(state="disabled")
        self.btn_open_file.configure(state="disabled")

        # trava UI enquanto roda
        self.btn_pick_cpk.configure(state="disabled")
        self.btn_pick_qci.configure(state="disabled")
        self.btn_run_step2.configure(state="disabled")

        def worker():
            try:
                excel = run_converter_subprocess(self.cpk_pdf_path, self.output_dir)

                # pós-processamentos
                try:
                    _sanitize_excel_titles(excel)
                except Exception:
                    pass
                try:
                    _blank_step2_fields(excel)
                except Exception:
                    pass

                def ui_ok():
                    self.excel_path = excel
                    self.status_p1.configure(text="✔ Coleta executada com sucesso")
                    self.btn_pick_qci.configure(state="normal")
                    self.btn_pick_cpk.configure(state="normal")
                    self.btn_open_folder.configure(state="normal")

                self.after(0, ui_ok)

            except Exception as e:
                tb = traceback.format_exc()

                def ui_err():
                    messagebox.showerror("Erro", f"Ocorreu um erro:\n\n{repr(e)}\n\n{tb}")
                    self.btn_pick_cpk.configure(state="normal")

                self.after(0, ui_err)

        threading.Thread(target=worker, daemon=True).start()

    def _pick_qci(self):
        path = filedialog.askopenfilename(title="Selecione o QCI.pdf (template)", filetypes=[("PDF", "*.pdf")])
        if not path:
            return
        self.qci_pdf_path = path
        self.entry_qci.delete(0, "end")
        self.entry_qci.insert(0, path)

        if self.excel_path:
            self.btn_run_step2.configure(state="normal")

    def _run_step2(self):
        if not self.excel_path:
            messagebox.showwarning("Passo 2", "Execute o Passo 1 (Coleta).")
            return
        if not self.qci_pdf_path:
            messagebox.showwarning("Passo 2", "Selecione o template QCI.")
            return

        if messagebox.askyesno("Editar dados", "Gostaria de preencher medições e QS antes de montar?"):
            dlg = OverrideDialog(self, self.excel_path)
            self.wait_window(dlg)

        # trava UI enquanto roda
        self.btn_run_step2.configure(state="disabled")
        self.btn_pick_qci.configure(state="disabled")
        self.btn_pick_cpk.configure(state="disabled")

        def worker():
            try:
                result = run_preencher_qci_subprocess(
                    self.excel_path,
                    self.qci_pdf_path,
                    self.output_dir,
                    cpk_path=self.cpk_pdf_path,
                )

                def ui_ok():
                    self.result_path = result
                    self.lbl_result.configure(text=f"Resultado: {result}")
                    self.btn_open_file.configure(state="normal")
                    self.btn_open_folder.configure(state="normal")
                    self.btn_run_step2.configure(state="normal")
                    self.btn_pick_qci.configure(state="normal")
                    self.btn_pick_cpk.configure(state="normal")

                self.after(0, ui_ok)

            except Exception as e:
                tb = traceback.format_exc()

                def ui_err():
                    messagebox.showerror("Erro", f"Ocorreu um erro:\n\n{repr(e)}\n\n{tb}")
                    self.btn_run_step2.configure(state="normal")
                    self.btn_pick_qci.configure(state="normal")
                    self.btn_pick_cpk.configure(state="normal")

                self.after(0, ui_err)

        threading.Thread(target=worker, daemon=True).start()

    def _reset(self):
        self.cpk_pdf_path = ""
        self.qci_pdf_path = ""
        self.excel_path = ""
        self.result_path = ""
        self.output_dir = ""

        self.entry_cpk.delete(0, "end")
        self.entry_qci.delete(0, "end")
        self.status_p1.configure(text="")
        self.lbl_result.configure(text="Resultado: —")

        self.btn_pick_cpk.configure(state="normal")
        self.btn_pick_qci.configure(state="disabled")
        self.btn_run_step2.configure(state="disabled")
        self.btn_open_folder.configure(state="disabled")
        self.btn_open_file.configure(state="disabled")


if __name__ == "__main__":
    app = App()
    app.mainloop()
