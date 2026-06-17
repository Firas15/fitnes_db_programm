"""
Окно продления абонемента.
При продлении автоматически создаётся запись в истории платежей.
"""
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date
import calendar

import database as db
import config as cfg

C_BG     = "#ffffff"
C_HEADER = "#9b59b6"
FONT     = ("Segoe UI", 10)
FONT_B   = ("Segoe UI", 10, "bold")


def _add_months(from_date: date, months: int) -> date:
    month = from_date.month + months
    year  = from_date.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    try:
        return from_date.replace(year=year, month=month)
    except ValueError:
        last = calendar.monthrange(year, month)[1]
        return from_date.replace(year=year, month=month, day=last)


class RenewWindow:
    def __init__(self, parent, user: dict, client, on_save=None):
        self.parent  = parent
        self.user    = user
        self.client  = client
        self.on_save = on_save

        self.win = tk.Toplevel(parent)
        self.win.title("Продление абонемента")
        self.win.configure(bg=C_BG)
        self.win.grab_set()
        self.win.resizable(False, False)

        self._build()
        self._center()
        self._recalc()

    def _build(self):
        tk.Label(self.win, text="🔄 Продление абонемента",
                 bg=C_HEADER, fg="#fff", font=("Segoe UI", 13, "bold"),
                 padx=16, pady=10).pack(fill="x")

        body = tk.Frame(self.win, bg=C_BG, padx=24, pady=16)
        body.pack(fill="both", expand=True)

        def lbl(row, text, col=0):
            tk.Label(body, text=text, bg=C_BG, fg="#2c3e50",
                     font=FONT, anchor="w").grid(row=row, column=col,
                                                 sticky="w", pady=6)

        # имя клиента (только чтение)
        lbl(0, "Клиент:")
        tk.Label(body, text=self.client["full_name"],
                 bg=C_BG, fg="#1a3a5c", font=FONT_B).grid(
                     row=0, column=1, sticky="w", padx=10)

        # текущий абонемент
        lbl(1, "Текущий тип:")
        tk.Label(body, text=self.client["subscription_type"] or "—",
                 bg=C_BG, fg="#555", font=FONT).grid(
                     row=1, column=1, sticky="w", padx=10)

        # текущее окончание
        lbl(2, "Текущее окончание:")
        tk.Label(body, text=self.client["subscription_end"] or "—",
                 bg=C_BG, fg="#e74c3c", font=FONT_B).grid(
                     row=2, column=1, sticky="w", padx=10)

        ttk.Separator(body, orient="horizontal").grid(
            row=3, column=0, columnspan=3, sticky="ew", pady=10)

        # новый тип
        lbl(4, "Новый абонемент *:")
        types = list(cfg.SUBSCRIPTION_MONTHS.keys())
        self._sub_type = ttk.Combobox(body, values=types,
                                      state="readonly", font=FONT, width=22)
        self._sub_type.grid(row=4, column=1, sticky="w", padx=10, pady=6)
        self._sub_type.current(0)
        self._sub_type.bind("<<ComboboxSelected>>", lambda _: self._recalc())

        # дата начала продления
        lbl(5, "Начало продления:")
        self._start_var = tk.StringVar(value=date.today().strftime("%d.%m.%Y"))
        start_entry = ttk.Entry(body, textvariable=self._start_var, font=FONT, width=16)
        start_entry.grid(row=5, column=1, sticky="w", padx=10, pady=6)
        start_entry.bind("<FocusOut>", lambda _: self._recalc())
        tk.Label(body, text="ДД.ММ.ГГГГ", bg=C_BG, fg="#95a5a6",
                 font=("Segoe UI", 8)).grid(row=5, column=2, padx=4)

        # новое окончание (авто)
        lbl(6, "Новое окончание:")
        self._end_var = tk.StringVar()
        tk.Label(body, textvariable=self._end_var,
                 bg="#f0fff4", fg="#1a5c35", font=FONT_B,
                 relief="groove", width=18, anchor="w", padx=6).grid(
                     row=6, column=1, sticky="w", padx=10, pady=6)

        # студенческий билет
        lbl(7, "Студ. билет:")
        self._student_var = tk.BooleanVar(
            value=bool(self.client["has_student_card"]))
        self._student_var.trace_add("write", lambda *_: self._recalc())
        tk.Checkbutton(body, text=f"Скидка {cfg.STUDENT_DISCOUNT_PERCENT}%",
                       variable=self._student_var,
                       bg=C_BG, fg="#2c3e50", font=FONT,
                       activebackground=C_BG,
                       selectcolor=C_BG).grid(
                           row=7, column=1, sticky="w", padx=10)

        # цена до скидки
        lbl(8, "Стоимость:")
        self._price_var = tk.StringVar()
        tk.Label(body, textvariable=self._price_var,
                 bg=C_BG, fg="#555", font=FONT).grid(
                     row=8, column=1, sticky="w", padx=10)

        # итоговая цена
        lbl(9, "К оплате:")
        self._total_var = tk.StringVar()
        tk.Label(body, textvariable=self._total_var,
                 bg=C_BG, fg="#1a5c35", font=("Segoe UI", 12, "bold")).grid(
                     row=9, column=1, sticky="w", padx=10)

        # комментарий
        lbl(10, "Комментарий:")
        self._comment = ttk.Entry(body, font=FONT, width=30)
        self._comment.grid(row=10, column=1, sticky="ew", padx=10, pady=6)

        body.columnconfigure(1, weight=1)

        # кнопки
        btn_row = tk.Frame(self.win, bg="#f0f2f5", pady=12)
        btn_row.pack(fill="x")

        tk.Button(btn_row, text="💳 История платежей",
                  bg="#1abc9c", fg="#fff", font=FONT,
                  relief="flat", cursor="hand2",
                  command=self._show_payments).pack(side="left", padx=20)

        tk.Button(btn_row, text="✅ Продлить",
                  bg="#9b59b6", fg="#fff", font=FONT_B,
                  relief="flat", cursor="hand2",
                  command=self._save).pack(side="right", padx=20)

        tk.Button(btn_row, text="Отмена",
                  bg="#bdc3c7", fg="#000", font=FONT,
                  relief="flat", cursor="hand2",
                  command=self.win.destroy).pack(side="right", padx=4)

    def _parse_date(self, s: str):
        from datetime import datetime
        for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(s.strip(), fmt).date()
            except Exception:
                pass
        return None

    def _recalc(self):
        sub_type = self._sub_type.get()
        months   = cfg.SUBSCRIPTION_MONTHS.get(sub_type, 1)
        price    = cfg.SUBSCRIPTION_PRICES.get(sub_type, 0)

        start = self._parse_date(self._start_var.get())
        if start:
            end = _add_months(start, months)
            self._end_var.set(end.strftime("%d.%m.%Y"))
        else:
            self._end_var.set("—")

        self._price_var.set(f"{price:,.0f} руб.")

        if self._student_var.get():
            disc = cfg.STUDENT_DISCOUNT_PERCENT
        else:
            disc = float(self.client["discount_percent"] or 0)
            if not self._student_var.get():
                disc = 0

        total = price * (1 - disc / 100)
        self._total_var.set(f"{total:,.0f} руб."
                            + (f"  (скидка {disc:.0f}%)" if disc else ""))
        self._disc  = disc
        self._price = price
        self._total = total

    def _save(self):
        sub_type = self._sub_type.get()
        start    = self._parse_date(self._start_var.get())
        end_str  = self._end_var.get()
        end      = self._parse_date(end_str)

        if not start:
            messagebox.showwarning("Ошибка", "Неверный формат даты начала.")
            return
        if not end:
            messagebox.showwarning("Ошибка", "Ошибка расчёта даты окончания.")
            return

        # обновить клиента
        data = dict(self.client)
        data["subscription_type"]  = sub_type
        data["subscription_start"] = start.isoformat()
        data["subscription_end"]   = end.isoformat()
        data["has_student_card"]   = 1 if self._student_var.get() else 0
        data["discount_percent"]   = self._disc
        # удалить ключи, которые не являются столбцами
        for k in ("id", "created_at", "updated_at"):
            data.pop(k, None)

        ok, msg = db.update_client(self.client["id"], data)
        if not ok:
            messagebox.showerror("Ошибка обновления клиента", msg)
            return

        # создать платёж
        ok2, msg2 = db.add_payment(
            client_id         = self.client["id"],
            payment_date      = date.today().isoformat(),
            amount            = self._price,
            subscription_type = sub_type,
            discount_percent  = self._disc,
            total_amount      = self._total,
            comment           = self._comment.get().strip(),
        )
        if not ok2:
            messagebox.showwarning("Платёж не записан", msg2)

        db.log_action(self.user["id"], "RENEW_SUBSCRIPTION",
                      "clients", self.client["id"],
                      f"Продление: {self.client['full_name']}, {sub_type}, {self._total:.0f} руб.")

        messagebox.showinfo("Готово", "Абонемент успешно продлён!")
        if self.on_save:
            self.on_save()
        self.win.destroy()

    def _show_payments(self):
        from ui.payments_window import PaymentsWindow
        PaymentsWindow(self.win, self.client)

    def _center(self):
        self.win.update_idletasks()
        w, h = 500, 520
        x = (self.win.winfo_screenwidth()  - w) // 2
        y = (self.win.winfo_screenheight() - h) // 2
        self.win.geometry(f"{w}x{h}+{x}+{y}")
