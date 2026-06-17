"""
Окно импорта клиентов из Excel.
Включает генерацию шаблона и импорт с проверкой данных.
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

import database as db

C_BG     = "#ffffff"
C_HEADER = "#e67e22"
FONT     = ("Segoe UI", 10)
FONT_B   = ("Segoe UI", 10, "bold")


class ImportWindow:
    def __init__(self, parent, user: dict, on_done=None):
        self.parent  = parent
        self.user    = user
        self.on_done = on_done

        self.win = tk.Toplevel(parent)
        self.win.title("Импорт клиентов из Excel")
        self.win.configure(bg=C_BG)
        self.win.grab_set()
        self.win.resizable(False, False)

        self._build()
        self._center()

    def _build(self):
        tk.Label(self.win, text="📥 Импорт клиентов из Excel",
                 bg=C_HEADER, fg="#fff", font=("Segoe UI", 13, "bold"),
                 padx=16, pady=10).pack(fill="x")

        body = tk.Frame(self.win, bg=C_BG, padx=24, pady=16)
        body.pack(fill="both", expand=True)

        # шаг 1
        tk.Label(body, text="Шаг 1. Скачайте шаблон для заполнения",
                 bg=C_BG, fg="#2c3e50", font=FONT_B).pack(anchor="w", pady=(0, 4))

        tk.Label(body,
                 text="Шаблон содержит необходимые заголовки столбцов\n"
                      "и строку-пример (удалите её перед импортом).",
                 bg=C_BG, fg="#7f8c8d", font=FONT, justify="left").pack(anchor="w")

        tk.Button(body, text="📄 Скачать шаблон Excel",
                  bg=C_HEADER, fg="#fff", font=FONT_B,
                  relief="flat", cursor="hand2",
                  command=self._download_template).pack(anchor="w", pady=(8, 16))

        ttk.Separator(body, orient="horizontal").pack(fill="x", pady=4)

        # шаг 2
        tk.Label(body, text="Шаг 2. Загрузите заполненный файл",
                 bg=C_BG, fg="#2c3e50", font=FONT_B).pack(anchor="w", pady=(8, 4))

        tk.Label(body,
                 text="Программа проверит данные, исключит дубликаты\n"
                      "и сообщит об ошибках.",
                 bg=C_BG, fg="#7f8c8d", font=FONT, justify="left").pack(anchor="w")

        file_row = tk.Frame(body, bg=C_BG)
        file_row.pack(anchor="w", pady=8)

        self._file_var = tk.StringVar(value="Файл не выбран")
        tk.Label(file_row, textvariable=self._file_var,
                 bg="#f8f9fa", fg="#2c3e50", font=FONT,
                 width=38, anchor="w", padx=6,
                 relief="groove").pack(side="left")

        tk.Button(file_row, text="Обзор…",
                  bg="#3498db", fg="#fff", font=FONT,
                  relief="flat", cursor="hand2",
                  command=self._browse).pack(side="left", padx=8)

        # лог
        tk.Label(body, text="Результат импорта:",
                 bg=C_BG, fg="#2c3e50", font=FONT_B).pack(anchor="w", pady=(8, 2))

        self._log = tk.Text(body, height=8, width=58,
                            font=("Consolas", 9), relief="groove",
                            state="disabled", bg="#f8f9fa")
        self._log.pack(anchor="w")

        # кнопки
        btn_row = tk.Frame(self.win, bg="#f0f2f5", pady=12)
        btn_row.pack(fill="x")

        self._import_btn = tk.Button(btn_row, text="📥 Начать импорт",
                                     bg="#27ae60", fg="#fff", font=FONT_B,
                                     relief="flat", cursor="hand2",
                                     state="disabled",
                                     command=self._do_import)
        self._import_btn.pack(side="left", padx=20)

        tk.Button(btn_row, text="Закрыть",
                  bg="#bdc3c7", fg="#000", font=FONT,
                  relief="flat", cursor="hand2",
                  command=self.win.destroy).pack(side="left")

        self._file_path = None

    def _download_template(self):
        dest = filedialog.asksaveasfilename(
            parent=self.win,
            title="Сохранить шаблон",
            defaultextension=".xlsx",
            filetypes=[("Excel файлы", "*.xlsx")],
            initialfile="шаблон_импорта.xlsx",
        )
        if not dest:
            return
        ok, msg = db.generate_import_template(dest)
        if ok:
            messagebox.showinfo("Готово", f"Шаблон сохранён:\n{dest}", parent=self.win)
        else:
            messagebox.showerror("Ошибка", msg, parent=self.win)

    def _browse(self):
        path = filedialog.askopenfilename(
            parent=self.win,
            title="Выберите Excel-файл",
            filetypes=[("Excel файлы", "*.xlsx *.xls")],
        )
        if path:
            self._file_path = path
            self._file_var.set(Path(path).name)
            self._import_btn.config(state="normal")

    def _log_write(self, text: str):
        self._log.config(state="normal")
        self._log.insert("end", text + "\n")
        self._log.see("end")
        self._log.config(state="disabled")

    def _do_import(self):
        if not self._file_path:
            return

        self._log.config(state="normal")
        self._log.delete("1.0", "end")
        self._log.config(state="disabled")

        self._log_write(f"Файл: {self._file_path}")
        self._log_write("Импорт…")

        added, errors, messages = db.import_from_excel(self._file_path)

        for msg in messages:
            self._log_write(f"  ⚠ {msg}")

        self._log_write(f"\n✅ Добавлено:   {added}")
        self._log_write(f"❌ Ошибок:     {errors}")

        if added > 0:
            db.log_action(self.user["id"], "IMPORT_EXCEL",
                          "clients", None,
                          f"Импорт: добавлено {added}, ошибок {errors}")
            if self.on_done:
                self.on_done()

    def _center(self):
        self.win.update_idletasks()
        w, h = 540, 520
        x = (self.win.winfo_screenwidth()  - w) // 2
        y = (self.win.winfo_screenheight() - h) // 2
        self.win.geometry(f"{w}x{h}+{x}+{y}")
