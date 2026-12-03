"""Interfaz de escritorio (CustomTkinter) para el analizador educativo de Kotlin.

Instalación: python -m pip install customtkinter
Ejecución: python interfaz.py
"""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from traduccion import Translator, ast_text
from compilador import compile_kotlin, run_jar

import customtkinter as ctk

from analizador import AnalysisResult, Lexer, analyze_kotlin


ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

BG = "#0b0f19"
PANEL = "#111827"
PANEL2 = "#192235"
BORDER = "#243147"
ACCENT = "#6366f1"
ACCENT_HOVER = "#4f46e5"
TXT = "#e2e8f0"
MUTED = "#94a3b8"
DIM = "#64748b"
GREEN = "#34d399"
RED = "#fb7185"
AMBER = "#fbbf24"

DEMO = '''// Ejemplo de Kotlin: variables, funciones y ciclos
fun sumar(a: Int, b: Int): Int {
    return a + b
}

fun main() {
    val a: Int = 10
    val b = 20
    val total = a + b

    println("Resultado: $total")
    println("Suma con función: " + sumar(a, b))

    if (total > 20) {
        println("El resultado es mayor que 20")
    } else {
        println("El resultado es 20 o menor")
    }

    for (i in 1..3) {
        println(i)
    }
}
'''


class NexoApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Analizador de Kotlin | Lenguajes y Autómatas II")
        self.geometry("1380x860")
        self.minsize(990, 660)
        self.configure(fg_color=BG)
        self.file_path: Path | None = None
        self.last_saved = DEMO
        self._programmatic_edit = False
        self._highlight_job: str | None = None
        self.current_result: AnalysisResult | None = None
        self.diagnostics = []
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.busy = False
        self.jar = None
        self.ir = ""

        self._tree_style()
        self._build_ui()
        self._replace_editor(DEMO)
        self._reset_analysis()
        self.editor.focus_set()

        self.bind_all("<Control-o>", lambda e: self._open_file())
        self.bind_all("<Control-s>", lambda e: self._save_file())
        self.bind_all("<Control-n>", lambda e: self._new_file())
        self.bind_all("<Control-Return>", lambda e: self._run_analysis())
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _tree_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Nexo.Treeview", background=PANEL, foreground=TXT, fieldbackground=PANEL,
            borderwidth=0, rowheight=27, font=("DejaVu Sans Mono", 10),
        )
        style.configure(
            "Nexo.Treeview.Heading", background="#202c43", foreground=MUTED,
            bordercolor=BORDER, relief="flat", font=("Helvetica", 10, "bold"),
        )
        style.map("Nexo.Treeview", background=[("selected", "#3730a3")],
                  foreground=[("selected", "#ffffff")])
        style.map("Nexo.Treeview.Heading", background=[("active", "#303e59")])

    def _frame(self, parent, **kwargs):
        return ctk.CTkFrame(parent, fg_color=PANEL, corner_radius=12,
                            border_width=1, border_color=BORDER, **kwargs)

    def _label(self, parent, text, *, size=12, color=TXT, bold=False, **kw):
        return ctk.CTkLabel(parent, text=text, text_color=color,
                            font=ctk.CTkFont(family="Helvetica", size=size,
                                             weight="bold" if bold else "normal"), **kw)

    def _build_ui(self):
        self.main = ctk.CTkFrame(self, fg_color="transparent")
        self.main.pack(fill="both", expand=True, padx=18, pady=16)
        self._header()
        self._workspace()
        self._bottom()

    def _header(self):
        header = ctk.CTkFrame(self.main, fg_color="transparent")
        header.pack(fill="x", pady=(0, 14))
        left = ctk.CTkFrame(header, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True)
        self._label(left, "Lenguajes y Autómatas II", size=23, bold=True).pack(anchor="w")
        self._label(left, "ENTORNO DE ANÁLISIS Y COMPILACIÓN KOTLIN/JVM", size=10,
                    color=DIM, bold=True).pack(anchor="w", pady=(2, 0))
        buttons = ctk.CTkFrame(header, fg_color="transparent")
        buttons.pack(side="right")
        specs = [
            ("01  Cargar", self._open_file, False, False),
            ("02  Analizar", self._run_analysis, True, False),
            ("03  Traducir", self._translate, False, False),
            ("04  Compilar", self._compile, False, False),
            ("05  Ejecutar", self._execute, False, True),
        ]
        self.action_buttons = {}
        for title, action, primary, disabled in specs:
            btn = ctk.CTkButton(
                buttons, text=title, command=action, width=99, height=36,
                fg_color=ACCENT if primary else PANEL,
                hover_color=ACCENT_HOVER if primary else PANEL2,
                border_width=0 if primary else 1, border_color=BORDER,
                text_color="white", text_color_disabled=DIM,
                state="disabled" if disabled else "normal", corner_radius=8,
                font=ctk.CTkFont(size=12, weight="bold"),
            )
            btn.pack(side="left", padx=(6, 0))
            self.action_buttons[title[:2]] = btn

    def _workspace(self):
        workspace = ctk.CTkFrame(self.main, fg_color="transparent")
        workspace.pack(fill="both", expand=True, pady=(0, 14))
        workspace.grid_columnconfigure(0, weight=6, uniform="work")
        workspace.grid_columnconfigure(1, weight=5, uniform="work")
        workspace.grid_rowconfigure(0, weight=1)
        self._editor_panel(workspace)
        self._right_panel(workspace)

    def _editor_panel(self, parent):
        outer = self._frame(parent)
        outer.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        outer.grid_rowconfigure(1, weight=1)
        outer.grid_columnconfigure(0, weight=1)
        head = ctk.CTkFrame(outer, fg_color=PANEL2, corner_radius=8, height=46)
        head.grid(row=0, column=0, sticky="ew", padx=1, pady=1)
        head.pack_propagate(False)
        self.filename_label = self._label(head, "Editor de código  /  programa.kt", color=MUTED)
        self.filename_label.pack(side="left", padx=13)
        self.save_btn = ctk.CTkButton(
            head, text="Guardar", command=self._save_file, width=80, height=27,
            fg_color="#2b3650", hover_color="#394965", corner_radius=6,
            font=ctk.CTkFont(size=11),
        )
        self.save_btn.pack(side="right", padx=8)
        ctk.CTkButton(
            head, text="Nuevo", command=self._new_file, width=65, height=27,
            fg_color="transparent", border_width=1, border_color=BORDER,
            hover_color="#29354c", corner_radius=6, font=ctk.CTkFont(size=11),
        ).pack(side="right")

        middle = ctk.CTkFrame(outer, fg_color=PANEL, corner_radius=0)
        middle.grid(row=1, column=0, sticky="nsew", padx=2, pady=2)
        middle.grid_rowconfigure(0, weight=1)
        middle.grid_columnconfigure(1, weight=1)
        self.gutter = tk.Canvas(middle, width=52, bg=PANEL, highlightthickness=0,
                                borderwidth=0)
        self.gutter.grid(row=0, column=0, sticky="ns")
        self.editor = tk.Text(
            middle, bg=PANEL, fg=TXT, insertbackground="#a5b4fc",
            selectbackground="#3730a3", selectforeground="white", relief="flat",
            borderwidth=0, highlightthickness=0, undo=True, maxundo=200,
            wrap="none", padx=11, pady=9, font=("DejaVu Sans Mono", 12),
            tabs=("32p",),
        )
        self.editor.grid(row=0, column=1, sticky="nsew")
        self.scroll_y = ctk.CTkScrollbar(middle, orientation="vertical",
                                         command=self.editor.yview, width=13)
        self.scroll_y.grid(row=0, column=2, sticky="ns")
        self.editor.configure(yscrollcommand=self._scroll_editor)
        self.editor.bind("<<Modified>>", self._on_modified)
        self.editor.bind("<KeyRelease>", self._update_cursor, add="+")
        self.editor.bind("<ButtonRelease-1>", self._update_cursor)
        self.editor.bind("<Configure>", lambda e: self._draw_line_numbers())
        self.gutter.bind("<MouseWheel>", self._gutter_wheel)
        self.editor.tag_configure("keyword", foreground="#c4b5fd")
        self.editor.tag_configure("type", foreground="#67e8f9")
        self.editor.tag_configure("string", foreground="#86efac")
        self.editor.tag_configure("number", foreground="#fbbf24")
        self.editor.tag_configure("comment", foreground="#64748b")
        self.editor.tag_configure("operator", foreground="#fda4af")
        self.editor.tag_configure("error", underline=True, foreground=RED)

        foot = ctk.CTkFrame(outer, fg_color=BG, height=32, corner_radius=8)
        foot.grid(row=2, column=0, sticky="ew", padx=1, pady=1)
        foot.pack_propagate(False)
        self.cursor_label = self._label(foot, "Línea 1, columna 1", size=11, color=DIM)
        self.cursor_label.pack(side="left", padx=12)
        self._label(foot, "UTF-8  •  Kotlin (.kt)  •  4 espacios", size=10,
                    color=DIM).pack(side="right", padx=12)

    def _right_panel(self, parent):
        right = ctk.CTkFrame(parent, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(0, weight=3)
        right.grid_rowconfigure(1, weight=4)
        self._errors_panel(right)
        self._tables_panel(right)

    def _errors_panel(self, parent):
        frame = self._frame(parent)
        frame.grid(row=0, column=0, sticky="nsew", pady=(0, 12))
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)
        head = ctk.CTkFrame(frame, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=12, pady=10)
        self._label(head, "Control de errores", bold=True, size=13).pack(side="left")
        self.errors_badge = self._label(head, "Sin analizar", size=10, color="#a5b4fc")
        self.errors_badge.pack(side="right")
        self.error_area = ctk.CTkScrollableFrame(frame, fg_color="transparent",
                                                 corner_radius=0, scrollbar_button_color="#28354d")
        self.error_area.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 9))
        self.error_area.grid_columnconfigure(0, weight=1)

    def _tables_panel(self, parent):
        frame = self._frame(parent)
        frame.grid(row=1, column=0, sticky="nsew")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)
        head = ctk.CTkFrame(frame, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 2))
        self._label(head, "Explorador del análisis", size=13, bold=True).pack(side="left")
        self.symbols_badge = self._label(head, "0 símbolos", size=10, color="#a5b4fc")
        self.symbols_badge.pack(side="right")
        self.tabs = ctk.CTkTabview(frame, fg_color=PANEL, segmented_button_fg_color=PANEL2,
                                   segmented_button_selected_color=ACCENT,
                                   segmented_button_selected_hover_color=ACCENT_HOVER,
                                   segmented_button_unselected_color="#263149",
                                   segmented_button_unselected_hover_color="#33415c",
                                   corner_radius=8, border_width=0)
        self.tabs.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 6))
        symbols_tab = self.tabs.add("Símbolos")
        tokens_tab = self.tabs.add("Tokens")
        ast_tab = self.tabs.add("AST")
        ir_tab = self.tabs.add("IR")
        output_tab = self.tabs.add("Consola")
        self.ast_box = self._viewer(ast_tab)
        ctk.CTkButton(ir_tab, text="Exportar IR", command=self._export_ir, height=25, width=100).pack(anchor="e", pady=(2, 4))
        self.ir_box = self._viewer(ir_tab)
        self.stdin = ctk.CTkEntry(output_tab, placeholder_text="Entrada opcional para readLine()")
        self.stdin.pack(fill="x", pady=(2, 4))
        self.output_box = self._viewer(output_tab)
        self.symbol_tree = self._tree(symbols_tab,
                                     ("Símbolo", "Tipo", "Valor", "Ámbito"),
                                     (115, 93, 102, 130))
        self.token_tree = self._tree(tokens_tab,
                                    ("Línea", "Col.", "Token", "Categoría"),
                                    (55, 50, 150, 110))
        self.symbol_tree.bind("<Double-1>", self._symbol_jump)
        self.token_tree.bind("<Double-1>", self._token_jump)

    def _viewer(self, parent):
        box = ctk.CTkTextbox(parent, fg_color=BG, text_color=TXT, font=("DejaVu Sans Mono", 11), wrap="none")
        box.pack(fill="both", expand=True)
        box.configure(state="disabled")
        return box

    @staticmethod
    def _show(box, value):
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.insert("1.0", value)
        box.configure(state="disabled")

    def _tree(self, parent, columns, widths):
        container = tk.Frame(parent, bg=PANEL)
        container.pack(fill="both", expand=True, padx=1, pady=2)
        tree = ttk.Treeview(container, columns=columns, show="headings",
                            style="Nexo.Treeview", selectmode="browse")
        for col, width in zip(columns, widths):
            tree.heading(col, text=col)
            tree.column(col, width=width, minwidth=46, stretch=True,
                        anchor="w" if col in {"Símbolo", "Token", "Ámbito"} else "center")
        scroll = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        return tree

    def _bottom(self):
        frame = self._frame(self.main)
        frame.pack(fill="x")
        header = ctk.CTkFrame(frame, fg_color="transparent")
        header.pack(fill="x", padx=13, pady=(9, 4))
        self._label(header, "Resultado del analizador", size=13, bold=True).pack(side="left")
        self.status_badge = self._label(header, "Pendiente", size=11, color=AMBER)
        self.status_badge.pack(side="left", padx=14)
        self.result_filename = self._label(header, "programa.kt  /  sin analizar", size=11, color=DIM)
        self.result_filename.pack(side="right")

        content = ctk.CTkFrame(frame, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=12, pady=(0, 9))
        content.grid_columnconfigure(0, weight=5)
        content.grid_columnconfigure(1, weight=2)
        self.logs = ctk.CTkTextbox(content, height=105, fg_color=PANEL,
                                   text_color=MUTED, font=("DejaVu Sans Mono", 11),
                                   corner_radius=8, border_width=0, wrap="word")
        self.logs.grid(row=0, column=0, sticky="nsew")
        self.logs.configure(state="disabled")
        metrics = ctk.CTkFrame(content, fg_color=BG, border_width=1,
                                border_color=BORDER, corner_radius=8)
        metrics.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        self._label(metrics, "ESTADÍSTICAS", size=10, color=DIM, bold=True).pack(
            anchor="w", padx=12, pady=(9, 5))
        metricrow = ctk.CTkFrame(metrics, fg_color="transparent")
        metricrow.pack(fill="x", padx=12)
        self.metric_values: dict[str, ctk.CTkLabel] = {}
        for key, title in [("symbols", "Símbolos"), ("errors", "Errores"), ("time", "Duración")]:
            area = ctk.CTkFrame(metricrow, fg_color="transparent")
            area.pack(side="left", expand=True, fill="x")
            metric = self._label(area, "—", size=17, bold=True)
            metric.pack(anchor="w")
            self.metric_values[key] = metric
            self._label(area, title, size=10, color=DIM).pack(anchor="w")
        self.phase_label = self._label(frame,
                                       "LÉXICO  •  SINTÁCTICO  •  SEMÁNTICO",
                                       size=10, color=DIM)
        self.phase_label.pack(anchor="w", padx=14, pady=(0, 10))

    def _scroll_editor(self, start, end):
        self.scroll_y.set(start, end)
        self.after_idle(self._draw_line_numbers)

    def _draw_line_numbers(self):
        if not hasattr(self, "gutter"): return
        self.gutter.delete("all")
        index = self.editor.index("@0,0")
        height = self.gutter.winfo_height()
        visited = set()
        while True:
            info = self.editor.dlineinfo(index)
            if not info: break
            y = info[1]
            if y > height: break
            line = int(index.split(".")[0])
            if line not in visited:
                self.gutter.create_text(42, y + 9, text=str(line), anchor="e",
                                        fill="#586780", font=("DejaVu Sans Mono", 10))
                visited.add(line)
            index = self.editor.index(f"{index}+1displaylines")
            if index == self.editor.index("end-1c") and line in visited:
                break

    def _gutter_wheel(self, event):
        self.editor.yview_scroll(-1 * (event.delta // 120), "units")
        return "break"

    def _on_modified(self, _event=None):
        if not self.editor.edit_modified(): return
        self.editor.edit_modified(False)
        if self._programmatic_edit: return
        self._update_cursor()
        self._update_file_title()
        self._reset_analysis()
        if self._highlight_job:
            self.after_cancel(self._highlight_job)
        self._highlight_job = self.after(160, self._highlight)

    def _update_cursor(self, _event=None):
        line, col = map(int, self.editor.index("insert").split("."))
        self.cursor_label.configure(text=f"Línea {line}, columna {col + 1}")
        self.after_idle(self._draw_line_numbers)

    def _replace_editor(self, text: str):
        self._programmatic_edit = True
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", text)
        self.editor.edit_modified(False)
        self.editor.mark_set("insert", "1.0")
        self._programmatic_edit = False
        self._highlight()
        self._update_cursor()
        self._update_file_title()

    def _highlight(self):
        self._highlight_job = None
        for tag in ("keyword", "type", "string", "number", "comment", "operator"):
            self.editor.tag_remove(tag, "1.0", "end")
        source = self.editor.get("1.0", "end-1c")
        tokens, _ = Lexer(source).tokenize()
        tags = {"KEYWORD": "keyword", "TYPE": "type", "STRING": "string",
                "CHAR": "string", "INT": "number", "LONG": "number",
                "DOUBLE": "number", "FLOAT": "number", "COMMENT": "comment", "OP": "operator"}
        for token in tokens:
            tag = tags.get(token.kind)
            if tag and token.lexeme:
                start = f"{token.line}.{token.column - 1}"
                self.editor.tag_add(tag, start, f"{start}+{len(token.lexeme)}c")

    def _update_file_title(self):
        name = self.file_path.name if self.file_path else "programa.kt"
        dirty = self.editor.get("1.0", "end-1c") != self.last_saved
        self.filename_label.configure(text=f"Editor de código  /  {name}{'  *' if dirty else ''}")
        self.title(f"{'* ' if dirty else ''}{name} | Analizador de Kotlin")

    def _confirm_discard(self) -> bool:
        if self.editor.get("1.0", "end-1c") == self.last_saved: return True
        choice = messagebox.askyesnocancel("Cambios sin guardar",
                                           "Hay cambios sin guardar. ¿Quieres guardarlos antes de continuar?",
                                           parent=self)
        if choice is None: return False
        if choice: return self._save_file()
        return True

    def _new_file(self):
        if self.busy: return
        if not self._confirm_discard(): return
        self.file_path = None
        self.last_saved = ""
        self._replace_editor("")
        self._reset_analysis()

    def _open_file(self):
        if self.busy: return
        if not self._confirm_discard(): return
        path = filedialog.askopenfilename(parent=self, title="Abrir archivo Kotlin",
                                          filetypes=[("Kotlin", "*.kt *.kts"), ("Todos", "*.*")])
        if not path: return
        try:
            content = Path(path).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            messagebox.showerror("No se pudo abrir", str(exc), parent=self)
            return
        self.file_path = Path(path)
        self.last_saved = content
        self._replace_editor(content)
        self._reset_analysis()

    def _save_file(self) -> bool:
        if self.busy: return False
        path = self.file_path
        if path is None:
            chosen = filedialog.asksaveasfilename(parent=self, defaultextension=".kt",
                                                   initialfile="programa.kt", title="Guardar Kotlin",
                                                   filetypes=[("Kotlin", "*.kt"), ("Todos", "*.*")])
            if not chosen: return False
            path = Path(chosen)
        content = self.editor.get("1.0", "end-1c")
        try:
            path.write_text(content, encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            messagebox.showerror("No se pudo guardar", str(exc), parent=self)
            return False
        self.file_path = path
        self.last_saved = content
        self._update_file_title()
        return True

    def _close(self):
        if self.busy:
            messagebox.showinfo("Proceso en curso", "Espera a que termine la compilación o ejecución.", parent=self)
            return
        if self._confirm_discard():
            self.pool.shutdown(wait=False)
            self.destroy()

    def _reset_analysis(self):
        self.current_result = None
        self.jar = None
        self.ir = ""
        self.action_buttons["05"].configure(state="disabled")
        for box in (self.ast_box, self.ir_box, self.output_box): self._show(box, "")
        self.diagnostics = []
        self.errors_badge.configure(text="Sin analizar", text_color="#a5b4fc")
        self.symbols_badge.configure(text="0 símbolos")
        self.status_badge.configure(text="Pendiente", text_color=AMBER)
        name = self.file_path.name if self.file_path else "programa.kt"
        self.result_filename.configure(text=f"{name}  /  sin analizar")
        for key in self.metric_values: self.metric_values[key].configure(text="—")
        self.phase_label.configure(text="LÉXICO  •  SINTÁCTICO  •  SEMÁNTICO")
        self._fill_logs("Usa «02  Analizar» o Ctrl+Enter para iniciar el análisis.\n"
                        "Después puedes traducir a IR, compilar a JAR y ejecutar.")
        self._clear_errors()
        self._empty_table(self.symbol_tree)
        self._empty_table(self.token_tree)
        self.editor.tag_remove("error", "1.0", "end")
        self._empty_msg("El analizador aún no se ha ejecutado.", color=MUTED)

    def _fill_logs(self, content: str):
        self.logs.configure(state="normal")
        self.logs.delete("1.0", "end")
        self.logs.insert("1.0", content)
        self.logs.configure(state="disabled")

    @staticmethod
    def _empty_table(tree):
        for iid in tree.get_children(): tree.delete(iid)

    def _clear_errors(self):
        for child in self.error_area.winfo_children(): child.destroy()

    def _empty_msg(self, message: str, *, color: str):
        self._label(self.error_area, message, size=12, color=color, wraplength=360,
                    justify="left").grid(row=0, column=0, sticky="w", padx=9, pady=10)

    def _jump(self, line: int, col: int):
        index = f"{line}.{max(0, col - 1)}"
        self.editor.mark_set("insert", index)
        self.editor.see(index)
        self.editor.focus_set()
        self._update_cursor()

    def _symbol_jump(self, _):
        if not self.current_result: return
        selection = self.symbol_tree.selection()
        if not selection: return
        idx = self.symbol_tree.index(selection[0])
        if idx < len(self.current_result.symbols):
            s = self.current_result.symbols[idx]
            self._jump(s.line, 1)

    def _token_jump(self, _):
        if not self.current_result: return
        selected = self.token_tree.selection()
        if not selected: return
        values = self.token_tree.item(selected[0], "values")
        if values: self._jump(int(values[0]), int(values[1]))

    def _run_analysis(self):
        if self.busy: return
        source = self.editor.get("1.0", "end-1c")
        try:
            result = analyze_kotlin(source)
        except Exception as exc:
            messagebox.showerror("Error del analizador",
                                 f"Ocurrió un problema interno durante el análisis:\n{exc}", parent=self)
            return
        self.current_result = result
        self.diagnostics = result.diagnostics
        self._clear_errors()
        self.editor.tag_remove("error", "1.0", "end")
        if result.diagnostics:
            self.errors_badge.configure(text=f"{len(result.diagnostics)} error(es)", text_color=RED)
            self.status_badge.configure(text="Con errores", text_color=RED)
            for i, error in enumerate(result.diagnostics[:100]):
                color = RED
                card = ctk.CTkFrame(self.error_area, fg_color="#251b2a", border_width=1,
                                    border_color="#603044", corner_radius=7)
                card.grid(row=i, column=0, sticky="ew", padx=2, pady=3)
                card.grid_columnconfigure(0, weight=1)
                summary = f"{error.phase}  •  L{error.line}:C{error.column}"
                self._label(card, summary, size=11, bold=True, color=color).grid(
                    row=0, column=0, sticky="w", padx=10, pady=(7, 1))
                self._label(card, error.message, size=11, color=TXT, wraplength=340,
                            justify="left").grid(row=1, column=0, sticky="w", padx=10, pady=(0, 6))
                ctk.CTkButton(card, text="Ir", command=lambda d=error: self._jump(d.line, d.column),
                              width=37, height=25, fg_color="#5b293f", hover_color="#7b344b",
                              font=ctk.CTkFont(size=11)).grid(row=0, column=1, rowspan=2,
                                                                sticky="e", padx=8)
                line_start = f"{error.line}.0"
                self.editor.tag_add("error", line_start, f"{line_start} lineend")
            if len(result.diagnostics) > 100:
                self._label(self.error_area, f"Y {len(result.diagnostics)-100} errores adicionales…",
                            color=AMBER).grid(row=100, column=0, sticky="w", padx=8, pady=6)
        else:
            self.errors_badge.configure(text="0 errores", text_color=GREEN)
            self.status_badge.configure(text="Análisis correcto", text_color=GREEN)
            self._empty_msg("✓  Sin errores detectados en el subconjunto soportado.", color=GREEN)

        self._empty_table(self.symbol_tree)
        for symbol in result.symbols:
            self.symbol_tree.insert("", "end", values=(symbol.name, symbol.type_name,
                                                        symbol.value, symbol.scope))
        self._empty_table(self.token_tree)
        for token in result.tokens:
            if token.kind in {"NEWLINE", "EOF"}: continue
            display = token.lexeme.replace("\n", "\\n").replace("\t", "\\t")
            if len(display) > 58: display = display[:55] + "..."
            self.token_tree.insert("", "end",
                                   values=(token.line, token.column, display, token.category))
        self.symbols_badge.configure(text=f"{len(result.symbols)} símbolos")
        self.metric_values["symbols"].configure(text=str(len(result.symbols)))
        self.metric_values["errors"].configure(text=str(len(result.diagnostics)))
        self.metric_values["time"].configure(text=f"{result.duration_ms:.1f} ms")
        phases = result.phases
        self.phase_label.configure(text="  •  ".join(f"{phase.upper()}: {status}"
                                                       for phase, status in phases.items()))
        name = self.file_path.name if self.file_path else "programa.kt"
        self.result_filename.configure(text=f"{name}  /  análisis finalizado")
        logs = []
        for phase in ("Léxico", "Sintáctico", "Semántico"):
            status = phases[phase]
            count = result.count(phase)
            if status == "Correcto":
                logs.append(f"[ OK ] {phase:<11} Completado sin errores.")
            elif status == "Con errores":
                logs.append(f"[ERROR] {phase:<11} {count} error(es) detectado(s).")
            else:
                logs.append(f"[  — ] {phase:<11} Omitido por errores de una fase anterior.")
        logs.append(f"Finalizado: {len(result.diagnostics)} error(es); {len(result.symbols)} símbolos; "
                    f"{result.duration_ms:.1f} ms.")
        self._fill_logs("\n".join(logs))
        self._show(self.ast_box, ast_text(result.ast) if result.phases["Sintáctico"] == "Correcto" else "AST no disponible: corrige el análisis sintáctico.")
        return result

    def _translate(self):
        if self.busy: return False
        result = self._run_analysis()
        if not result or not result.ok:
            messagebox.showwarning("Traducción bloqueada", "Corrige primero los errores del análisis.", parent=self)
            return False
        try:
            self.ir = Translator().translate(result.ast)
        except Exception as exc:
            messagebox.showerror("Error de traducción", str(exc), parent=self)
            return False
        self._show(self.ir_box, self.ir)
        self.tabs.set("IR")
        self.status_badge.configure(text="IR generado", text_color=GREEN)
        self._append_log("[ OK ] Traducción educativa a código intermedio completada.")
        return True

    def _append_log(self, value):
        self.logs.configure(state="normal")
        self.logs.insert("end", "\n" + value)
        self.logs.see("end")
        self.logs.configure(state="disabled")

    def _export_ir(self):
        if not self.ir:
            messagebox.showinfo("IR", "Genera el código intermedio primero.", parent=self)
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".ir", initialfile="programa.ir", filetypes=[("Código intermedio", "*.ir"), ("Texto", "*.txt")])
        if path:
            try: Path(path).write_text(self.ir, encoding="utf-8")
            except OSError as e: messagebox.showerror("Exportación", str(e), parent=self)

    def _compile(self):
        if self.busy or not self._translate(): return
        path = filedialog.asksaveasfilename(parent=self, title="Guardar JAR compilado", defaultextension=".jar", initialfile="programa.jar", filetypes=[("Java Archive", "*.jar")])
        if not path: return
        source = self.editor.get("1.0", "end-1c")
        name = self.file_path.name if self.file_path else "programa.kt"
        self.jar = None
        self._start_job(lambda: compile_kotlin(source, path, name), "Compilación", self._compiled)

    def _execute(self):
        if self.busy or not self.jar: return
        if not messagebox.askyesno("Ejecutar programa", "Ejecuta solo código de confianza. Java se ejecutará con tus permisos, sin aislamiento. ¿Continuar?", parent=self): return
        jar = self.jar
        data = self.stdin.get()
        self._start_job(lambda: run_jar(jar, data + "\n" if data else ""), "Ejecución", self._executed)

    def _start_job(self, work, name, callback):
        self.busy = True
        self.editor.configure(state="disabled")
        self.save_btn.configure(state="disabled")
        for button in self.action_buttons.values(): button.configure(state="disabled")
        self.tabs.set("Consola")
        self._show(self.output_box, name + " en curso…")
        self.status_badge.configure(text=name + " en curso", text_color=AMBER)
        future = self.pool.submit(work)
        def poll():
            if not future.done():
                self.after(100, poll); return
            self.busy = False
            self.editor.configure(state="normal")
            self.save_btn.configure(state="normal")
            for key, button in self.action_buttons.items(): button.configure(state="normal" if key != "05" else "disabled")
            try: callback(future.result())
            except Exception as exc:
                self._show(self.output_box, str(exc))
                self.status_badge.configure(text=name + " fallida", text_color=RED)
                self._append_log("[ERROR] " + name + ": " + str(exc))
            if self.jar: self.action_buttons["05"].configure(state="normal")
        self.after(100, poll)

    def _compiled(self, result):
        self._show(self.output_box, result.output)
        self.status_badge.configure(text="JAR generado" if result.ok else "Compilación fallida", text_color=GREEN if result.ok else RED)
        self._append_log("[ OK ] Compilación Kotlin/JVM completada." if result.ok else "[ERROR] Compilación Kotlin/JVM fallida. Consulta la consola.")
        if result.ok and result.runnable: self.jar = result.jar

    def _executed(self, result):
        self._show(self.output_box, result.output)
        self.status_badge.configure(text="Ejecución finalizada" if result.ok else "Ejecución fallida", text_color=GREEN if result.ok else RED)
        self._append_log("[ OK ] Ejecución finalizada." if result.ok else "[ERROR] Ejecución fallida o tiempo límite.")


if __name__ == "__main__":
    app = NexoApp()
    app.mainloop()
