"""
Главное окно — таблица клиентов, поиск, фильтрация.
Изменения v2:
  - мультивыбор строк (Ctrl/Shift+клик), удаление нескольких сразу
  - цветные кнопки-фильтры вместо радиокнопок
  - столбец «Дата оформления»
  - выравнивание заголовков: anchor=center + stretch=YES
"""
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date

import database as db
import config as cfg

C_BG     = "#f0f2f5"
C_HEADER = "#1a3a5c"
C_ACCENT = "#2ecc71"
C_TEXT   = "#2c3e50"
C_PANEL  = "#ffffff"

ROW_COLORS = {
    "active":   "#d5f5e3",
    "expiring": "#fef9e7",
    "expired":  "#fadbd8",
    "left":     "#e8e8e8",
}
ROW_FG = {
    "active":   "#1a5c35",
    "expiring": "#7d6608",
    "expired":  "#922b21",
    "left":     "#555555",
}

STATUS_LABELS = {
    "active":   "Активный",
    "expiring": "Скоро закончится",
    "expired":  "Абонемент истёк",
    "left":     "Больше не клиент",
}

# Кнопки фильтра: (значение, текст, цвет фона, цвет текста)
FILTER_BTNS = [
    ("all",      "Все",            "#4a6fa5", "#ffffff"),
    ("active",   "🟢 Активные",   "#27ae60", "#ffffff"),
    ("expiring", "🟡 Скоро",      "#f39c12", "#ffffff"),
    ("expired",  "🔴 Истёкшие",   "#e74c3c", "#ffffff"),
    ("left",     "⚫ Ушедшие",    "#7f8c8d", "#ffffff"),
]

COLUMNS = [
    ("id",                 "ID",               50,  "center"),
    ("full_name",          "ФИО",             200,  "w"),
    ("phone",              "Телефон",          130,  "center"),
    ("subscription_start", "Дата оформления",  110,  "center"),
    ("subscription_type",  "Абонемент",        105,  "center"),
    ("subscription_end",   "Окончание",        100,  "center"),
    ("status",             "Статус",           155,  "center"),
    ("discount_percent",   "Скидка",            60,  "center"),
]

FONT      = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI", 10, "bold")


class MainWindow:
    def __init__(self, root: tk.Tk, user: dict):
        self.root = root
        self.user = user
        self.root.title("Фитнес-клуб — Учёт клиентов")
        self.root.configure(bg=C_BG)
        self.root.state("zoomed")

        self._filter_active = "all"   # текущий фильтр
        self._filter_btn_widgets = {}  # val -> Button

        self._build_ui()
        self._refresh()
        self._show_startup_notifications()

    # ── UI ───────────────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── шапка ────────────────────────────────────────────────────────────
        top = tk.Frame(self.root, bg=C_HEADER, height=52)
        top.pack(fill="x")
        top.pack_propagate(False)

        tk.Label(top, text="🏋 Фитнес-клуб", bg=C_HEADER,
                 fg=C_ACCENT, font=("Segoe UI", 14, "bold")).pack(side="left", padx=18)

        tk.Label(top, text=f"Оператор: {self.user['full_name']}",
                 bg=C_HEADER, fg="#bdc3c7", font=FONT).pack(side="right", padx=18)

        tk.Button(top, text="Выход", bg="#c0392b", fg="#fff",
                  font=FONT, relief="flat", cursor="hand2",
                  activebackground="#e74c3c", activeforeground="#fff",
                  command=self._logout).pack(side="right", padx=(0, 8), pady=10)

        # ── тулбар ───────────────────────────────────────────────────────────
        toolbar = tk.Frame(self.root, bg=C_PANEL, pady=8)
        toolbar.pack(fill="x")

        btns = [
            ("➕ Добавить",          self._add_client,      C_ACCENT,  "#000"),
            ("✏️ Редактировать",     self._edit_client,     "#3498db", "#fff"),
            ("🗑 Удалить",           self._delete_client,   "#e74c3c", "#fff"),
            ("🔄 Продлить абонемент",self._renew_client,    "#9b59b6", "#fff"),
            ("💳 История платежей",  self._payments_client, "#1abc9c", "#fff"),
            ("📥 Импорт Excel",      self._import_excel,    "#e67e22", "#fff"),
            ("💾 Резервная копия",   self._backup,          "#7f8c8d", "#fff"),
            ("📋 Журнал действий",   self._audit_log,       "#2c3e50", "#fff"),
            ("💰 Прайс-лист",          self._pricelist_editor,"#d35400", "#fff"),
        ]
        for text, cmd, bg, fg in btns:
            tk.Button(toolbar, text=text, command=cmd,
                      bg=bg, fg=fg, font=("Segoe UI", 9, "bold"),
                      relief="flat", cursor="hand2", padx=10, pady=5,
                      activebackground=bg).pack(side="left", padx=4)

        # ── строка поиска ─────────────────────────────────────────────────────
        search_row = tk.Frame(self.root, bg=C_BG, pady=6)
        search_row.pack(fill="x", padx=12)

        tk.Label(search_row, text="🔍 Поиск:", bg=C_BG,
                 fg=C_TEXT, font=FONT_BOLD).pack(side="left")

        self._search_var = tk.StringVar()
        self._search_var.trace_add("write", lambda *_: self._refresh())
        ttk.Entry(search_row, textvariable=self._search_var,
                  font=FONT, width=30).pack(side="left", padx=(6, 0))

        # ── цветные кнопки фильтра ────────────────────────────────────────────
        filter_row = tk.Frame(self.root, bg=C_BG, pady=4)
        filter_row.pack(fill="x", padx=12)

        tk.Label(filter_row, text="Фильтр:", bg=C_BG,
                 fg=C_TEXT, font=FONT_BOLD).pack(side="left", padx=(0, 8))

        for val, text, bg, fg in FILTER_BTNS:
            btn = tk.Button(
                filter_row, text=text,
                bg=bg, fg=fg,
                font=("Segoe UI", 9, "bold"),
                relief="flat", cursor="hand2",
                padx=10, pady=4,
                activebackground=bg,
                bd=0,
                command=lambda v=val: self._set_filter(v),
            )
            btn.pack(side="left", padx=3)
            self._filter_btn_widgets[val] = btn

        self._update_filter_buttons()

        # ── таблица ───────────────────────────────────────────────────────────
        table_frame = tk.Frame(self.root, bg=C_BG)
        table_frame.pack(fill="both", expand=True, padx=12, pady=(4, 8))

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview",
                        font=FONT, rowheight=26,
                        background="#ffffff", fieldbackground="#ffffff",
                        foreground=C_TEXT)
        style.configure("Treeview.Heading",
                        font=FONT_BOLD, background=C_HEADER,
                        foreground="#ffffff", relief="flat")
        style.map("Treeview",
                  background=[("selected", "#2980b9")],
                  foreground=[("selected", "#ffffff")])

        col_ids = [c[0] for c in COLUMNS]
        # ← мультивыбор (extended)
        self._tree = ttk.Treeview(table_frame, columns=col_ids,
                                  show="headings", selectmode="extended")

        for col_id, col_title, col_w, anchor in COLUMNS:
            self._tree.heading(col_id, text=col_title,
                               anchor="center",
                               command=lambda c=col_id: self._sort_by(c))
            self._tree.column(col_id, width=col_w, minwidth=40,
                              anchor=anchor, stretch=True)

        for status, color in ROW_COLORS.items():
            self._tree.tag_configure(status, background=color,
                                     foreground=ROW_FG[status])

        vsb = ttk.Scrollbar(table_frame, orient="vertical",
                            command=self._tree.yview)
        hsb = ttk.Scrollbar(table_frame, orient="horizontal",
                            command=self._tree.xview)
        self._tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self._tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        self._tree.bind("<Double-1>", lambda _: self._edit_client())

        # ── строка статуса ────────────────────────────────────────────────────
        self._status_bar = tk.Label(self.root, text="", bg=C_HEADER,
                                    fg="#bdc3c7", font=("Segoe UI", 9),
                                    anchor="w", padx=12)
        self._status_bar.pack(fill="x", side="bottom")

        self._sort_col = "full_name"
        self._sort_asc = True

    # ── фильтр ───────────────────────────────────────────────────────────────

    def _set_filter(self, val: str):
        self._filter_active = val
        self._update_filter_buttons()
        self._refresh()

    def _update_filter_buttons(self):
        """Активная кнопка — с белой рамкой/отступом, остальные обычные."""
        for val, btn in self._filter_btn_widgets.items():
            if val == self._filter_active:
                btn.config(relief="solid", bd=2,
                           highlightbackground="#ffffff",
                           highlightthickness=2,
                           pady=3)
            else:
                btn.config(relief="flat", bd=0, pady=4)

    # ── данные ───────────────────────────────────────────────────────────────

    def _refresh(self):
        query  = self._search_var.get().strip()
        status = self._filter_active
        rows   = db.search_clients(query, status if status != "all" else "")

        col = self._sort_col
        rows = sorted(rows, key=lambda r: (r[col] or ""), reverse=not self._sort_asc)

        self._tree.delete(*self._tree.get_children())
        for row in rows:
            s     = row["status"]
            label = STATUS_LABELS.get(s, s)
            disc  = f"{int(row['discount_percent'])}%" if row["discount_percent"] else "—"

            # дата оформления в формате ДД.ММ.ГГГГ
            sub_start = row["subscription_start"] or ""
            if sub_start and "-" in sub_start:
                try:
                    from datetime import datetime
                    sub_start = datetime.fromisoformat(sub_start).strftime("%d.%m.%Y")
                except Exception:
                    pass

            sub_end = row["subscription_end"] or "—"
            if sub_end and sub_end != "—" and "-" in sub_end:
                try:
                    from datetime import datetime
                    sub_end = datetime.fromisoformat(sub_end).strftime("%d.%m.%Y")
                except Exception:
                    pass

            self._tree.insert("", "end", iid=str(row["id"]),
                values=(
                    row["id"],
                    row["full_name"],
                    row["phone"] or "—",
                    sub_start or "—",
                    row["subscription_type"] or "—",
                    sub_end,
                    label,
                    disc,
                ),
                tags=(s,))

        total = len(rows)
        sel   = len(self._tree.selection())
        sel_info = f"   |   Выбрано: {sel}" if sel else ""
        self._status_bar.config(
            text=f"Показано: {total}{sel_info}   |   Сегодня: {date.today().strftime('%d.%m.%Y')}")

        self._tree.bind("<<TreeviewSelect>>", lambda _: self._on_select())

    def _on_select(self):
        sel = len(self._tree.selection())
        total = len(self._tree.get_children())
        sel_info = f"   |   Выбрано: {sel}" if sel else ""
        self._status_bar.config(
            text=f"Показано: {total}{sel_info}   |   Сегодня: {date.today().strftime('%d.%m.%Y')}")

    def _sort_by(self, col: str):
        if self._sort_col == col:
            self._sort_asc = not self._sort_asc
        else:
            self._sort_col = col
            self._sort_asc = True
        self._refresh()

    def _selected_ids(self) -> list[int]:
        return [int(iid) for iid in self._tree.selection()]

    def _selected_id(self) -> int | None:
        ids = self._selected_ids()
        return ids[0] if ids else None

    # ── уведомления ──────────────────────────────────────────────────────────

    def _show_startup_notifications(self):
        expired, expiring = db.get_expiry_notifications()
        if not expired and not expiring:
            return

        win = tk.Toplevel(self.root)
        win.title("⚠️ Уведомления об абонементах")
        win.configure(bg="#fff")
        win.grab_set()
        win.resizable(False, False)

        tk.Label(win, text="⚠️ Уведомления об абонементах",
                 bg=C_HEADER, fg="#fff", font=("Segoe UI", 13, "bold"),
                 padx=16, pady=10).pack(fill="x")

        body = tk.Frame(win, bg="#fff", padx=20, pady=10)
        body.pack(fill="both", expand=True)

        if expired:
            tk.Label(body, text=f"🔴 Абонемент истёк ({len(expired)} чел.):",
                     bg="#fff", fg="#c0392b",
                     font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(8, 2))
            txt = tk.Text(body, height=min(len(expired), 6), width=55,
                          font=FONT, bg="#fadbd8", relief="flat")
            txt.pack(anchor="w")
            for c in expired:
                txt.insert("end", f"  • {c['full_name']}  —  до {c['subscription_end'] or '—'}\n")
            txt.config(state="disabled")

        if expiring:
            tk.Label(body, text=f"🟡 Скоро закончится ({len(expiring)} чел.):",
                     bg="#fff", fg="#d68910",
                     font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(12, 2))
            txt2 = tk.Text(body, height=min(len(expiring), 6), width=55,
                           font=FONT, bg="#fef9e7", relief="flat")
            txt2.pack(anchor="w")
            for c in expiring:
                txt2.insert("end", f"  • {c['full_name']}  —  до {c['subscription_end'] or '—'}\n")
            txt2.config(state="disabled")

        tk.Button(win, text="Понятно", font=FONT_BOLD,
                  bg=C_ACCENT, fg="#000", relief="flat", cursor="hand2",
                  command=win.destroy).pack(pady=14)

        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        x = (win.winfo_screenwidth()  - w) // 2
        y = (win.winfo_screenheight() - h) // 2
        win.geometry(f"+{x}+{y}")

    # ── действия ─────────────────────────────────────────────────────────────

    def _add_client(self):
        from ui.client_form import ClientForm
        ClientForm(self.root, self.user, on_save=self._refresh)

    def _edit_client(self):
        cid = self._selected_id()
        if cid is None:
            messagebox.showinfo("Выберите клиента",
                                "Выберите одного клиента для редактирования.")
            return
        client = db.get_client_by_id(cid)
        from ui.client_form import ClientForm
        ClientForm(self.root, self.user, client=client, on_save=self._refresh)

    def _delete_client(self):
        ids = self._selected_ids()
        if not ids:
            messagebox.showinfo("Выберите клиентов",
                                "Выберите одного или нескольких клиентов для удаления.\n"
                                "Используйте Ctrl+клик или Shift+клик для мультивыбора.")
            return

        if len(ids) == 1:
            client = db.get_client_by_id(ids[0])
            name = client["full_name"] if client else f"ID {ids[0]}"
            question = f"Удалить клиента «{name}»?\nВсе платежи также будут удалены."
        else:
            question = (f"Удалить {len(ids)} выбранных клиентов?\n"
                        "Все их платежи также будут удалены.")

        if not messagebox.askyesno("Подтверждение удаления", question):
            return

        errors = []
        for cid in ids:
            client = db.get_client_by_id(cid)
            name = client["full_name"] if client else f"ID {cid}"
            ok, msg = db.delete_client(cid)
            if ok:
                db.log_action(self.user["id"], "DELETE_CLIENT",
                              "clients", cid, f"Удалён: {name}")
            else:
                errors.append(f"{name}: {msg}")

        self._refresh()
        if errors:
            messagebox.showwarning("Часть записей не удалена",
                                   "\n".join(errors))

    def _renew_client(self):
        cid = self._selected_id()
        if cid is None:
            messagebox.showinfo("Выберите клиента",
                                "Выберите клиента для продления абонемента.")
            return
        client = db.get_client_by_id(cid)
        from ui.renew_window import RenewWindow
        RenewWindow(self.root, self.user, client, on_save=self._refresh)

    def _payments_client(self):
        cid = self._selected_id()
        if cid is None:
            messagebox.showinfo("Выберите клиента",
                                "Выберите клиента для просмотра платежей.")
            return
        client = db.get_client_by_id(cid)
        from ui.payments_window import PaymentsWindow
        PaymentsWindow(self.root, client)

    def _import_excel(self):
        from ui.import_window import ImportWindow
        ImportWindow(self.root, self.user, on_done=self._refresh)

    def _backup(self):
        from ui.backup_window import BackupWindow
        BackupWindow(self.root, self.user)

    def _audit_log(self):
        from ui.audit_window import AuditWindow
        AuditWindow(self.root)

    def _pricelist_editor(self):
        from ui.pricelist_editor import PriceListEditor
        PriceListEditor(self.root, self.user)

    def _logout(self):
        db.log_action(self.user["id"], "LOGOUT",
                      details=f"Выход: {self.user['username']}")
        for w in self.root.winfo_children():
            w.destroy()
        self.root.configure(bg="#1a2f4a")
        from ui.login_window import LoginWindow
        LoginWindow(self.root)
