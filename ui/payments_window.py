"""
Окно истории платежей клиента. v2
Поддерживает: просмотр, добавление, редактирование, удаление платежей.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date

import database as db


C_BG     = "#ffffff"
C_HEADER = "#1abc9c"
C_TEXT   = "#2c3e50"
FONT     = ("Segoe UI", 10)
FONT_B   = ("Segoe UI", 10, "bold")

COLUMNS = [
    ("id",                "ID",           45,  "center"),
    ("payment_date",      "Дата оплаты", 100,  "center"),
    ("subscription_type", "Абонемент",   115,  "center"),
    ("amount",            "Сумма",        90,  "center"),
    ("discount_percent",  "Скидка",       65,  "center"),
    ("total_amount",      "Итого",        90,  "center"),
    ("comment",           "Комментарий", 220,  "w"),
]


class PaymentsWindow:
    def __init__(self, parent, client):
        self.parent = parent
        self.client = client

        self.win = tk.Toplevel(parent)
        self.win.title(f"История платежей — {client['full_name']}")
        self.win.configure(bg=C_BG)
        self.win.resizable(True, True)

        self._build()
        self._center()
        self._load()

    # ── UI ───────────────────────────────────────────────────────────────────

    def _build(self):
        # заголовок
        tk.Label(self.win,
                 text=f"💳 История платежей: {self.client['full_name']}",
                 bg=C_HEADER, fg="#fff", font=("Segoe UI", 12, "bold"),
                 padx=16, pady=10).pack(fill="x")

        # тулбар
        bar = tk.Frame(self.win, bg="#f0f2f5", pady=7)
        bar.pack(fill="x", padx=8)

        tk.Button(bar, text="➕ Добавить платёж",
                  bg="#27ae60", fg="#fff", font=FONT_B,
                  relief="flat", cursor="hand2", padx=10, pady=4,
                  command=self._add_payment).pack(side="left", padx=4)

        tk.Button(bar, text="✏️ Редактировать",
                  bg="#3498db", fg="#fff", font=FONT_B,
                  relief="flat", cursor="hand2", padx=10, pady=4,
                  command=self._edit_payment).pack(side="left", padx=4)

        tk.Button(bar, text="🗑 Удалить",
                  bg="#e74c3c", fg="#fff", font=FONT_B,
                  relief="flat", cursor="hand2", padx=10, pady=4,
                  command=self._delete_payment).pack(side="left", padx=4)

        # таблица
        frame = tk.Frame(self.win, bg=C_BG, padx=8, pady=6)
        frame.pack(fill="both", expand=True)

        style = ttk.Style()
        style.configure("Pay.Treeview",
                        font=FONT, rowheight=25,
                        background="#ffffff", fieldbackground="#ffffff")
        style.configure("Pay.Treeview.Heading",
                        font=FONT_B, background="#1a3a5c", foreground="#fff")
        style.map("Pay.Treeview",
                  background=[("selected", "#2980b9")],
                  foreground=[("selected", "#fff")])

        col_ids = [c[0] for c in COLUMNS]
        self._tree = ttk.Treeview(frame, columns=col_ids,
                                  show="headings", style="Pay.Treeview",
                                  selectmode="browse")

        for col_id, col_title, col_w, anchor in COLUMNS:
            self._tree.heading(col_id, text=col_title, anchor="center")
            self._tree.column(col_id, width=col_w, minwidth=40,
                              anchor=anchor, stretch=True)

        vsb = ttk.Scrollbar(frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        self._tree.bind("<Double-1>", lambda _: self._edit_payment())

        # итог
        self._total_lbl = tk.Label(self.win, text="",
                                   bg="#f0f2f5", fg="#1a3a5c",
                                   font=FONT_B, anchor="e", padx=16, pady=6)
        self._total_lbl.pack(fill="x")

        tk.Button(self.win, text="Закрыть",
                  bg="#bdc3c7", fg="#000", font=FONT,
                  relief="flat", cursor="hand2",
                  command=self.win.destroy).pack(pady=8)

    # ── данные ───────────────────────────────────────────────────────────────

    def _load(self):
        self._tree.delete(*self._tree.get_children())
        rows = db.get_payments_by_client(self.client["id"])
        total_paid = 0.0
        for row in rows:
            disc = f"{row['discount_percent']:.0f}%" if row["discount_percent"] else "—"
            self._tree.insert("", "end", iid=str(row["id"]), values=(
                row["id"],
                row["payment_date"],
                row["subscription_type"],
                f"{row['amount']:,.0f} ₽",
                disc,
                f"{row['total_amount']:,.0f} ₽",
                row["comment"] or "",
            ))
            total_paid += row["total_amount"] or 0

        n = len(rows)
        self._total_lbl.config(
            text=f"Платежей: {n}   |   Всего оплачено: {total_paid:,.0f} ₽")

    def _selected_id(self):
        sel = self._tree.selection()
        return int(sel[0]) if sel else None

    # ── действия ─────────────────────────────────────────────────────────────

    def _add_payment(self):
        PaymentForm(self.win, self.client, on_save=self._load)

    def _edit_payment(self):
        pid = self._selected_id()
        if pid is None:
            messagebox.showinfo("Выберите платёж",
                                "Выберите строку платежа для редактирования.")
            return
        pay = db.get_payment_by_id(pid)
        if pay:
            PaymentForm(self.win, self.client, payment=pay, on_save=self._load)

    def _delete_payment(self):
        pid = self._selected_id()
        if pid is None:
            messagebox.showinfo("Выберите платёж",
                                "Выберите строку платежа для удаления.")
            return
        if not messagebox.askyesno("Удаление платежа",
                                   "Удалить выбранный платёж?\n"
                                   "Это действие нельзя отменить."):
            return
        ok, msg = db.delete_payment(pid)
        if ok:
            self._load()
        else:
            messagebox.showerror("Ошибка", msg)

    def _center(self):
        self.win.update_idletasks()
        w, h = 820, 440
        x = (self.win.winfo_screenwidth()  - w) // 2
        y = (self.win.winfo_screenheight() - h) // 2
        self.win.geometry(f"{w}x{h}+{x}+{y}")


# ─────────────────────────────────────────────────────────────────────────────
# Форма добавления / редактирования платежа
# ─────────────────────────────────────────────────────────────────────────────

class PaymentForm:
    def __init__(self, parent, client, payment=None, on_save=None):
        self.parent    = parent
        self.client    = client
        self.payment   = payment       # None → добавление
        self.on_save   = on_save
        self.edit_mode = payment is not None

        self.win = tk.Toplevel(parent)
        self.win.title("Редактировать платёж" if self.edit_mode else "Добавить платёж")
        self.win.configure(bg=C_BG)
        self.win.grab_set()
        self.win.resizable(False, False)

        self._build()
        self._center()
        if self.edit_mode:
            self._fill(payment)
        else:
            self._recalc()

    def _build(self):
        tk.Label(self.win,
                 text="Редактировать платёж" if self.edit_mode else "Добавить платёж",
                 bg="#1a3a5c", fg="#fff", font=("Segoe UI", 12, "bold"),
                 padx=16, pady=10).pack(fill="x")

        body = tk.Frame(self.win, bg=C_BG, padx=24, pady=16)
        body.pack(fill="both", expand=True)

        def lbl(row, text):
            tk.Label(body, text=text, bg=C_BG, fg=C_TEXT,
                     font=FONT, anchor="w").grid(row=row, column=0,
                                                 sticky="w", pady=6)

        # Дата оплаты
        lbl(0, "Дата оплаты *")
        self._date_var = tk.StringVar(value=date.today().strftime("%d.%m.%Y"))
        ttk.Entry(body, textvariable=self._date_var,
                  font=FONT, width=18).grid(row=0, column=1, sticky="w",
                                            padx=(10, 0), pady=6)
        tk.Label(body, text="ДД.ММ.ГГГГ", bg=C_BG, fg="#95a5a6",
                 font=("Segoe UI", 8)).grid(row=0, column=2, padx=4)

        # Тип абонемента
        lbl(1, "Тип абонемента *")
        types = [r["name"] for r in db.get_price_list(active_only=True)]
        self._type_var = tk.StringVar()
        type_cb = ttk.Combobox(body, textvariable=self._type_var,
                               values=types, state="readonly",
                               font=FONT, width=20)
        type_cb.grid(row=1, column=1, sticky="w", padx=(10, 0), pady=6)
        type_cb.current(0)
        type_cb.bind("<<ComboboxSelected>>", lambda _: self._recalc())

        # Скидка
        lbl(2, "Скидка (%)")
        self._disc_var = tk.StringVar(value="0")
        disc_entry = ttk.Entry(body, textvariable=self._disc_var,
                               font=FONT, width=10)
        disc_entry.grid(row=2, column=1, sticky="w", padx=(10, 0), pady=6)
        disc_entry.bind("<KeyRelease>", lambda _: self._recalc())

        # Цена до скидки (авто)
        lbl(3, "Базовая стоимость")
        self._price_var = tk.StringVar()
        tk.Label(body, textvariable=self._price_var,
                 bg=C_BG, fg="#555", font=FONT).grid(
                     row=3, column=1, sticky="w", padx=(10, 0))

        # Итого (авто)
        lbl(4, "К оплате")
        self._total_var = tk.StringVar()
        tk.Label(body, textvariable=self._total_var,
                 bg=C_BG, fg="#1a5c35",
                 font=("Segoe UI", 11, "bold")).grid(
                     row=4, column=1, sticky="w", padx=(10, 0))

        # Комментарий
        lbl(5, "Комментарий")
        self._comment_var = tk.StringVar()
        ttk.Entry(body, textvariable=self._comment_var,
                  font=FONT, width=30).grid(row=5, column=1, sticky="ew",
                                            padx=(10, 0), pady=6)

        body.columnconfigure(1, weight=1)

        # кнопки
        btn_row = tk.Frame(self.win, bg="#f0f2f5", pady=12)
        btn_row.pack(fill="x")

        tk.Button(btn_row, text="💾 Сохранить",
                  bg=C_HEADER, fg="#fff", font=FONT_B,
                  relief="flat", cursor="hand2",
                  command=self._save).pack(side="left", padx=20)

        tk.Button(btn_row, text="Отмена",
                  bg="#bdc3c7", fg="#000", font=FONT,
                  relief="flat", cursor="hand2",
                  command=self.win.destroy).pack(side="left")

    def _recalc(self):
        sub_type = self._type_var.get()
        price_row = db.get_price_by_name(sub_type)
        price = price_row["price"] if price_row else 0
        try:
            disc = float(self._disc_var.get().replace(",", "."))
        except Exception:
            disc = 0.0
        total = price * (1 - disc / 100)
        self._price_var.set(f"{price:,.0f} ₽")
        self._total_var.set(f"{total:,.0f} ₽" + (f"  (скидка {disc:.0f}%)" if disc else ""))
        self._price = price
        self._total = total
        self._disc  = disc

    def _fill(self, p):
        self._date_var.set(p["payment_date"])
        types = [r["name"] for r in db.get_price_list(active_only=True)]
        if p["subscription_type"] in types:
            self._type_var.set(p["subscription_type"])
        self._disc_var.set(str(int(p["discount_percent"])))
        self._comment_var.set(p["comment"] or "")
        self._recalc()

    def _save(self):
        from datetime import datetime
        date_raw = self._date_var.get().strip()
        for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
            try:
                pay_date = datetime.strptime(date_raw, fmt).date().isoformat()
                break
            except Exception:
                pay_date = None

        if not pay_date:
            messagebox.showwarning("Ошибка",
                                   "Неверный формат даты. Используйте ДД.ММ.ГГГГ")
            return

        sub_type = self._type_var.get()
        if not sub_type:
            messagebox.showwarning("Ошибка", "Выберите тип абонемента.")
            return

        self._recalc()

        if self.edit_mode:
            ok, msg = db.update_payment(
                payment_id        = self.payment["id"],
                payment_date      = pay_date,
                amount            = self._price,
                subscription_type = sub_type,
                discount_percent  = self._disc,
                total_amount      = self._total,
                comment           = self._comment_var.get().strip(),
            )
        else:
            ok, msg = db.add_payment(
                client_id         = self.client["id"],
                payment_date      = pay_date,
                amount            = self._price,
                subscription_type = sub_type,
                discount_percent  = self._disc,
                total_amount      = self._total,
                comment           = self._comment_var.get().strip(),
            )

        if ok:
            if self.on_save:
                self.on_save()
            self.win.destroy()
        else:
            messagebox.showerror("Ошибка", str(msg))

    def _center(self):
        self.win.update_idletasks()
        w, h = 460, 380
        x = (self.win.winfo_screenwidth()  - w) // 2
        y = (self.win.winfo_screenheight() - h) // 2
        self.win.geometry(f"{w}x{h}+{x}+{y}")
