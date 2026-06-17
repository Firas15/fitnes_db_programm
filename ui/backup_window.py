"""
Окно резервного копирования — SQLite и Excel.
"""
import tkinter as tk
from tkinter import filedialog, messagebox
from datetime import datetime

import database as db

C_BG     = "#ffffff"
C_HEADER = "#7f8c8d"
FONT     = ("Segoe UI", 10)
FONT_B   = ("Segoe UI", 10, "bold")


class BackupWindow:
    def __init__(self, parent, user: dict):
        self.parent = parent
        self.user   = user

        self.win = tk.Toplevel(parent)
        self.win.title("Резервное копирование")
        self.win.configure(bg=C_BG)
        self.win.grab_set()
        self.win.resizable(False, False)

        self._build()
        self._center()

    def _build(self):
        tk.Label(self.win, text="💾 Резервное копирование",
                 bg=C_HEADER, fg="#fff", font=("Segoe UI", 13, "bold"),
                 padx=16, pady=10).pack(fill="x")

        body = tk.Frame(self.win, bg=C_BG, padx=30, pady=24)
        body.pack(fill="both", expand=True)

        # SQLite backup
        tk.Label(body, text="📦 SQLite (.db)",
                 bg=C_BG, fg="#2c3e50", font=FONT_B).pack(anchor="w")
        tk.Label(body,
                 text="Полная копия базы данных в формате SQLite.\n"
                      "Можно использовать для восстановления.",
                 bg=C_BG, fg="#7f8c8d", font=FONT, justify="left").pack(anchor="w", pady=(2, 10))

        tk.Button(body, text="💾 Создать копию SQLite",
                  bg="#2c3e50", fg="#fff", font=FONT_B,
                  relief="flat", cursor="hand2", padx=12, pady=6,
                  command=self._backup_sqlite).pack(anchor="w")

        ttk.sep = tk.Frame(body, height=2, bg="#e0e0e0")
        ttk.sep.pack(fill="x", pady=20)

        # Excel backup
        tk.Label(body, text="📊 Excel (.xlsx)",
                 bg=C_BG, fg="#2c3e50", font=FONT_B).pack(anchor="w")
        tk.Label(body,
                 text="Экспорт всех клиентов и истории платежей\n"
                      "в виде читаемой таблицы Excel.",
                 bg=C_BG, fg="#7f8c8d", font=FONT, justify="left").pack(anchor="w", pady=(2, 10))

        tk.Button(body, text="📊 Экспортировать в Excel",
                  bg="#27ae60", fg="#fff", font=FONT_B,
                  relief="flat", cursor="hand2", padx=12, pady=6,
                  command=self._backup_excel).pack(anchor="w")

        tk.Button(self.win, text="Закрыть",
                  bg="#bdc3c7", fg="#000", font=FONT,
                  relief="flat", cursor="hand2",
                  command=self.win.destroy).pack(pady=12)

    def _ts(self):
        return datetime.now().strftime("%Y%m%d_%H%M%S")

    def _backup_sqlite(self):
        dest = filedialog.asksaveasfilename(
            parent=self.win,
            title="Сохранить резервную копию SQLite",
            defaultextension=".db",
            filetypes=[("SQLite база данных", "*.db")],
            initialfile=f"fitness_backup_{self._ts()}.db",
        )
        if not dest:
            return
        ok, msg = db.backup_sqlite(dest)
        if ok:
            db.log_action(self.user["id"], "BACKUP_SQLITE",
                          details=f"Резервная копия: {dest}")
            messagebox.showinfo("Готово", f"Резервная копия SQLite создана:\n{dest}",
                                parent=self.win)
        else:
            messagebox.showerror("Ошибка", msg, parent=self.win)

    def _backup_excel(self):
        dest = filedialog.asksaveasfilename(
            parent=self.win,
            title="Экспортировать в Excel",
            defaultextension=".xlsx",
            filetypes=[("Excel файл", "*.xlsx")],
            initialfile=f"fitness_export_{self._ts()}.xlsx",
        )
        if not dest:
            return
        ok, msg = db.backup_excel(dest)
        if ok:
            db.log_action(self.user["id"], "BACKUP_EXCEL",
                          details=f"Excel-экспорт: {dest}")
            messagebox.showinfo("Готово", f"Excel-файл сохранён:\n{dest}",
                                parent=self.win)
        else:
            messagebox.showerror("Ошибка", msg, parent=self.win)

    def _center(self):
        self.win.update_idletasks()
        w, h = 460, 400
        x = (self.win.winfo_screenwidth()  - w) // 2
        y = (self.win.winfo_screenheight() - h) // 2
        self.win.geometry(f"{w}x{h}+{x}+{y}")


# ── нужен ttk внутри backup_window ───────────────────────────────────────────
from tkinter import ttk
