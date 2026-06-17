"""
Окно просмотра журнала действий оператора.
"""
import tkinter as tk
from tkinter import ttk

import database as db

C_BG     = "#ffffff"
C_HEADER = "#2c3e50"
FONT     = ("Segoe UI", 10)
FONT_B   = ("Segoe UI", 10, "bold")

COLUMNS = [
    ("created_at", "Дата и время",  140),
    ("username",   "Пользователь",  110),
    ("action",     "Действие",      160),
    ("table_name", "Таблица",        90),
    ("record_id",  "ID записи",      70),
    ("details",    "Детали",         300),
]

ACTION_LABELS = {
    "LOGIN":             "Вход в систему",
    "LOGOUT":            "Выход из системы",
    "ADD_CLIENT":        "Добавление клиента",
    "EDIT_CLIENT":       "Редактирование клиента",
    "DELETE_CLIENT":     "Удаление клиента",
    "RENEW_SUBSCRIPTION":"Продление абонемента",
    "IMPORT_EXCEL":      "Импорт Excel",
    "BACKUP_SQLITE":     "Резервная копия (SQLite)",
    "BACKUP_EXCEL":      "Резервная копия (Excel)",
}


class AuditWindow:
    def __init__(self, parent):
        self.win = tk.Toplevel(parent)
        self.win.title("Журнал действий")
        self.win.configure(bg=C_BG)
        self.win.resizable(True, True)

        self._build()
        self._center()
        self._load()

    def _build(self):
        tk.Label(self.win, text="📋 Журнал действий оператора",
                 bg=C_HEADER, fg="#fff", font=("Segoe UI", 13, "bold"),
                 padx=16, pady=10).pack(fill="x")

        # панель поиска
        bar = tk.Frame(self.win, bg="#f0f2f5", pady=6)
        bar.pack(fill="x", padx=12)

        tk.Label(bar, text="🔍 Фильтр:", bg="#f0f2f5", fg="#2c3e50",
                 font=FONT_B).pack(side="left")

        self._filter_var = tk.StringVar()
        self._filter_var.trace_add("write", lambda *_: self._apply_filter())
        ttk.Entry(bar, textvariable=self._filter_var,
                  font=FONT, width=30).pack(side="left", padx=8)

        tk.Button(bar, text="Обновить", bg=C_HEADER, fg="#fff",
                  font=FONT, relief="flat", cursor="hand2",
                  command=self._load).pack(side="right", padx=4)

        # таблица
        frame = tk.Frame(self.win, bg=C_BG, padx=10, pady=8)
        frame.pack(fill="both", expand=True)

        style = ttk.Style()
        style.configure("Audit.Treeview",
                        font=FONT, rowheight=22,
                        background="#fff", fieldbackground="#fff")
        style.configure("Audit.Treeview.Heading",
                        font=FONT_B, background=C_HEADER, foreground="#fff")

        col_ids = [c[0] for c in COLUMNS]
        self._tree = ttk.Treeview(frame, columns=col_ids,
                                  show="headings", style="Audit.Treeview")
        for col_id, col_title, col_w in COLUMNS:
            self._tree.heading(col_id, text=col_title)
            self._tree.column(col_id, width=col_w, minwidth=40)

        vsb = ttk.Scrollbar(frame, orient="vertical", command=self._tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=self._tree.xview)
        self._tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        self._count_lbl = tk.Label(self.win, text="", bg=C_HEADER,
                                   fg="#bdc3c7", font=("Segoe UI", 9),
                                   anchor="w", padx=12)
        self._count_lbl.pack(fill="x", side="bottom")

        tk.Button(self.win, text="Закрыть",
                  bg="#bdc3c7", fg="#000", font=FONT,
                  relief="flat", cursor="hand2",
                  command=self.win.destroy).pack(pady=8, side="bottom")

        self._all_rows = []

    def _load(self):
        self._all_rows = db.get_audit_log(limit=1000)
        self._apply_filter()

    def _apply_filter(self):
        query = self._filter_var.get().strip().lower()
        self._tree.delete(*self._tree.get_children())
        count = 0
        for row in self._all_rows:
            action_label = ACTION_LABELS.get(row["action"], row["action"])
            values = (
                row["created_at"],
                row["username"] or "—",
                action_label,
                row["table_name"] or "—",
                row["record_id"] or "—",
                row["details"] or "—",
            )
            if query and not any(query in str(v).lower() for v in values):
                continue
            self._tree.insert("", "end", values=values)
            count += 1

        self._count_lbl.config(text=f"Записей: {count}")

    def _center(self):
        self.win.update_idletasks()
        w, h = 980, 520
        x = (self.win.winfo_screenwidth()  - w) // 2
        y = (self.win.winfo_screenheight() - h) // 2
        self.win.geometry(f"{w}x{h}+{x}+{y}")
