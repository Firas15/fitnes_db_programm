"""
Редактор прайс-листа.
Позиции редактируются, удаляются, добавляются.
Порядок меняется кнопками ↑ ↓.
Изменения сразу отражаются в выпадающих списках форм.
"""
import tkinter as tk
from tkinter import ttk, messagebox

import database as db

C_BG     = "#ffffff"
C_HEADER = "#1a3a5c"
C_ACCENT = "#2ecc71"
C_TEXT   = "#2c3e50"
FONT     = ("Segoe UI", 10)
FONT_B   = ("Segoe UI", 10, "bold")

COLUMNS = [
    ("name",             "Название",          280, "w"),
    ("price",            "Цена (руб.)",        100, "center"),
    ("duration_months",  "Срок",               90,  "center"),
    ("is_active",        "Активна",            70,  "center"),
]


class PriceListEditor:
    def __init__(self, parent, user: dict):
        self.parent = parent
        self.user   = user

        self.win = tk.Toplevel(parent)
        self.win.title("Редактор прайс-листа")
        self.win.configure(bg=C_BG)
        self.win.grab_set()
        self.win.resizable(True, True)

        self._build()
        self._center()
        self._load()

    # ── UI ───────────────────────────────────────────────────────────────────

    def _build(self):
        tk.Label(self.win, text="💰 Редактор прайс-листа",
                 bg=C_HEADER, fg="#fff", font=("Segoe UI", 13, "bold"),
                 padx=16, pady=10).pack(fill="x")

        # тулбар
        bar = tk.Frame(self.win, bg="#f0f2f5", pady=7)
        bar.pack(fill="x", padx=8)

        tk.Button(bar, text="➕ Добавить позицию",
                  bg=C_ACCENT, fg="#000", font=FONT_B,
                  relief="flat", cursor="hand2", padx=10, pady=4,
                  command=self._add).pack(side="left", padx=4)

        tk.Button(bar, text="✏️ Редактировать",
                  bg="#3498db", fg="#fff", font=FONT_B,
                  relief="flat", cursor="hand2", padx=10, pady=4,
                  command=self._edit).pack(side="left", padx=4)

        tk.Button(bar, text="🗑 Удалить",
                  bg="#e74c3c", fg="#fff", font=FONT_B,
                  relief="flat", cursor="hand2", padx=10, pady=4,
                  command=self._delete).pack(side="left", padx=4)

        tk.Button(bar, text="▲ Вверх",
                  bg="#7f8c8d", fg="#fff", font=FONT,
                  relief="flat", cursor="hand2", padx=8, pady=4,
                  command=self._move_up).pack(side="left", padx=(20, 2))

        tk.Button(bar, text="▼ Вниз",
                  bg="#7f8c8d", fg="#fff", font=FONT,
                  relief="flat", cursor="hand2", padx=8, pady=4,
                  command=self._move_down).pack(side="left", padx=2)

        # таблица
        frame = tk.Frame(self.win, bg=C_BG, padx=8, pady=6)
        frame.pack(fill="both", expand=True)

        style = ttk.Style()
        style.configure("PL.Treeview",
                        font=FONT, rowheight=26,
                        background="#fff", fieldbackground="#fff")
        style.configure("PL.Treeview.Heading",
                        font=FONT_B, background=C_HEADER, foreground="#fff")
        style.map("PL.Treeview",
                  background=[("selected", "#2980b9")],
                  foreground=[("selected", "#fff")])

        col_ids = [c[0] for c in COLUMNS]
        self._tree = ttk.Treeview(frame, columns=col_ids,
                                  show="headings", style="PL.Treeview",
                                  selectmode="browse")

        for col_id, col_title, col_w, anchor in COLUMNS:
            self._tree.heading(col_id, text=col_title, anchor="center")
            self._tree.column(col_id, width=col_w, minwidth=40,
                              anchor=anchor, stretch=True)

        self._tree.tag_configure("inactive", foreground="#aaaaaa")
        self._tree.tag_configure("active",   foreground=C_TEXT)
        self._tree.tag_configure("razovoe",  foreground="#8e44ad")

        vsb = ttk.Scrollbar(frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        self._tree.bind("<Double-1>", lambda _: self._edit())

        # подсказка
        tk.Label(self.win,
                 text="🟣 Фиолетовый — разовая услуга (без даты окончания)  |  Серый — неактивная позиция",
                 bg="#f0f2f5", fg="#555", font=("Segoe UI", 9),
                 anchor="w", padx=12, pady=4).pack(fill="x")

        tk.Button(self.win, text="Закрыть",
                  bg="#bdc3c7", fg="#000", font=FONT,
                  relief="flat", cursor="hand2",
                  command=self.win.destroy).pack(pady=8)

    # ── данные ───────────────────────────────────────────────────────────────

    def _load(self):
        self._tree.delete(*self._tree.get_children())
        rows = db.get_price_list(active_only=False)
        for row in rows:
            dur = "разовое" if row["duration_months"] == 0 else f"{row['duration_months']} мес."
            active_lbl = "✔" if row["is_active"] else "—"
            tag = "inactive" if not row["is_active"] else ("razovoe" if row["duration_months"] == 0 else "active")
            self._tree.insert("", "end", iid=str(row["id"]), values=(
                row["name"],
                f"{row['price']:,.0f} ₽",
                dur,
                active_lbl,
            ), tags=(tag,))

    def _selected_id(self):
        sel = self._tree.selection()
        return int(sel[0]) if sel else None

    def _selected_index(self):
        sel = self._tree.selection()
        if not sel:
            return None
        children = self._tree.get_children()
        return list(children).index(sel[0])

    # ── действия ─────────────────────────────────────────────────────────────

    def _add(self):
        PriceItemForm(self.win, on_save=self._load)

    def _edit(self):
        pid = self._selected_id()
        if pid is None:
            messagebox.showinfo("Выберите позицию", "Выберите строку для редактирования.")
            return
        item = db.get_price_item(pid)
        PriceItemForm(self.win, item=item, on_save=self._load)

    def _delete(self):
        pid = self._selected_id()
        if pid is None:
            messagebox.showinfo("Выберите позицию", "Выберите строку для удаления.")
            return
        item = db.get_price_item(pid)
        name = item["name"] if item else f"ID {pid}"
        if not messagebox.askyesno("Удаление",
                                   f"Удалить позицию «{name}»?\n\n"
                                   "Если по этому типу уже есть клиенты или платежи,\n"
                                   "данные сохранятся — удаляется только позиция прайса."):
            return
        ok, msg = db.delete_price_item(pid)
        if ok:
            db.log_action(self.user["id"], "DELETE_PRICE_ITEM",
                          "price_list", pid, f"Удалена позиция: {name}")
            self._load()
        else:
            messagebox.showerror("Ошибка", msg)

    def _move_up(self):
        idx = self._selected_index()
        if idx is None or idx == 0:
            return
        children = list(self._tree.get_children())
        ids = [int(c) for c in children]
        ids[idx], ids[idx - 1] = ids[idx - 1], ids[idx]
        db.reorder_price_items(ids)
        sel = children[idx]
        self._load()
        self._tree.selection_set(sel)
        self._tree.see(sel)

    def _move_down(self):
        idx = self._selected_index()
        children = list(self._tree.get_children())
        if idx is None or idx >= len(children) - 1:
            return
        ids = [int(c) for c in children]
        ids[idx], ids[idx + 1] = ids[idx + 1], ids[idx]
        db.reorder_price_items(ids)
        sel = children[idx]
        self._load()
        self._tree.selection_set(sel)
        self._tree.see(sel)

    def _center(self):
        self.win.update_idletasks()
        w, h = 640, 500
        x = (self.win.winfo_screenwidth()  - w) // 2
        y = (self.win.winfo_screenheight() - h) // 2
        self.win.geometry(f"{w}x{h}+{x}+{y}")


# ─────────────────────────────────────────────────────────────────────────────
# Форма добавления / редактирования позиции прайса
# ─────────────────────────────────────────────────────────────────────────────

class PriceItemForm:
    def __init__(self, parent, item=None, on_save=None):
        self.parent    = parent
        self.item      = item
        self.on_save   = on_save
        self.edit_mode = item is not None

        self.win = tk.Toplevel(parent)
        self.win.title("Редактировать позицию" if self.edit_mode else "Добавить позицию")
        self.win.configure(bg=C_BG)
        self.win.grab_set()
        self.win.resizable(False, False)

        self._build()
        self._center()
        if self.edit_mode:
            self._fill(item)

    def _build(self):
        tk.Label(self.win,
                 text="Редактировать позицию" if self.edit_mode else "Новая позиция прайса",
                 bg=C_HEADER, fg="#fff", font=("Segoe UI", 12, "bold"),
                 padx=16, pady=10).pack(fill="x")

        body = tk.Frame(self.win, bg=C_BG, padx=24, pady=16)
        body.pack(fill="both", expand=True)

        def lbl(row, text):
            tk.Label(body, text=text, bg=C_BG, fg=C_TEXT,
                     font=FONT, anchor="w").grid(row=row, column=0, sticky="w", pady=6)

        # Название
        lbl(0, "Название *")
        self._name = ttk.Entry(body, font=FONT, width=36)
        self._name.grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=6)

        # Цена
        lbl(1, "Цена (руб.) *")
        self._price = ttk.Entry(body, font=FONT, width=16)
        self._price.grid(row=1, column=1, sticky="w", padx=(10, 0), pady=6)

        # Срок действия
        lbl(2, "Срок действия *")
        dur_frame = tk.Frame(body, bg=C_BG)
        dur_frame.grid(row=2, column=1, sticky="w", padx=(10, 0), pady=6)

        self._dur_var = tk.StringVar(value="1")
        self._dur_type = tk.StringVar(value="months")

        ttk.Entry(dur_frame, textvariable=self._dur_var,
                  font=FONT, width=6).pack(side="left")

        ttk.Combobox(dur_frame, textvariable=self._dur_type,
                     values=["мес. (абонемент)", "разовое посещение / услуга"],
                     state="readonly", font=FONT, width=26).pack(side="left", padx=8)

        tk.Label(body, text="0 = разовая услуга без даты окончания",
                 bg=C_BG, fg="#95a5a6", font=("Segoe UI", 8)).grid(
                     row=3, column=1, sticky="w", padx=(10, 0))

        # Активна
        self._active_var = tk.BooleanVar(value=True)
        tk.Checkbutton(body, text="Позиция активна (отображается в списках)",
                       variable=self._active_var,
                       bg=C_BG, fg=C_TEXT, font=FONT,
                       activebackground=C_BG, selectcolor=C_BG).grid(
                           row=4, column=0, columnspan=2, sticky="w", pady=6)

        body.columnconfigure(1, weight=1)

        # кнопки
        btn_row = tk.Frame(self.win, bg="#f0f2f5", pady=12)
        btn_row.pack(fill="x")

        tk.Button(btn_row, text="💾 Сохранить",
                  bg=C_ACCENT, fg="#000", font=FONT_B,
                  relief="flat", cursor="hand2",
                  command=self._save).pack(side="left", padx=20)

        tk.Button(btn_row, text="Отмена",
                  bg="#bdc3c7", fg="#000", font=FONT,
                  relief="flat", cursor="hand2",
                  command=self.win.destroy).pack(side="left")

    def _fill(self, item):
        self._name.insert(0, item["name"])
        self._price.insert(0, str(int(item["price"])))
        if item["duration_months"] == 0:
            self._dur_var.set("0")
            self._dur_type.set("разовое посещение / услуга")
        else:
            self._dur_var.set(str(item["duration_months"]))
            self._dur_type.set("мес. (абонемент)")
        self._active_var.set(bool(item["is_active"]))

    def _save(self):
        name = self._name.get().strip()
        if not name:
            messagebox.showwarning("Ошибка", "Введите название позиции.")
            return

        try:
            price = float(self._price.get().replace(",", ".").replace(" ", ""))
            if price < 0:
                raise ValueError
        except Exception:
            messagebox.showwarning("Ошибка", "Введите корректную цену (число ≥ 0).")
            return

        if "разовое" in self._dur_type.get():
            months = 0
        else:
            try:
                months = int(self._dur_var.get())
                if months < 1:
                    raise ValueError
            except Exception:
                messagebox.showwarning("Ошибка", "Введите срок в месяцах (целое число ≥ 1).")
                return

        is_active = 1 if self._active_var.get() else 0

        if self.edit_mode:
            ok, msg = db.update_price_item(self.item["id"], name, price, months, is_active)
        else:
            ok, msg = db.create_price_item(name, price, months)

        if ok:
            if self.on_save:
                self.on_save()
            self.win.destroy()
        else:
            messagebox.showerror("Ошибка", msg)

    def _center(self):
        self.win.update_idletasks()
        w, h = 520, 340
        x = (self.win.winfo_screenwidth()  - w) // 2
        y = (self.win.winfo_screenheight() - h) // 2
        self.win.geometry(f"{w}x{h}+{x}+{y}")
