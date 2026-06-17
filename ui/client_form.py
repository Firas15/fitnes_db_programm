"""
Форма добавления / редактирования клиента. v3
Исправления:
  - при редактировании дата окончания пересчитывается при любом изменении
    типа абонемента ИЛИ даты оформления — статус всегда актуальный
  - при добавлении создаётся первый платёж автоматически
"""
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date
import calendar

import database as db
import config as cfg

C_BG     = "#ffffff"
C_HEADER = "#1a3a5c"
C_ACCENT = "#2ecc71"
C_TEXT   = "#2c3e50"
FONT     = ("Segoe UI", 10)
FONT_B   = ("Segoe UI", 10, "bold")

STATUS_PREVIEW = {
    "active":   ("🟢 Будет активным",    "#1a5c35"),
    "expiring": ("🟡 Скоро закончится",  "#7d6608"),
    "expired":  ("🔴 Уже истёк",         "#922b21"),
}


def _add_months(from_date: date, months: int) -> date:
    month = from_date.month + months
    year  = from_date.year + (month - 1) // 12
    month = (month - 1) % 12 + 1
    try:
        return from_date.replace(year=year, month=month)
    except ValueError:
        last = calendar.monthrange(year, month)[1]
        return from_date.replace(year=year, month=month, day=last)


def _parse_date(s: str):
    from datetime import datetime
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s.strip(), fmt).date()
        except Exception:
            pass
    return None


class ClientForm:
    def __init__(self, parent, user: dict, client=None, on_save=None):
        self.parent    = parent
        self.user      = user
        self.client    = client
        self.on_save   = on_save
        self.edit_mode = client is not None

        self.win = tk.Toplevel(parent)
        self.win.title("Редактировать клиента" if self.edit_mode else "Добавить клиента")
        self.win.configure(bg=C_BG)
        self.win.grab_set()
        self.win.resizable(False, False)

        self._build()
        self._center()

        if self.edit_mode:
            self._fill(client)
        else:
            self._calc_end()

    # ── построение ───────────────────────────────────────────────────────────

    def _build(self):
        tk.Label(self.win,
                 text="Редактировать клиента" if self.edit_mode else "Добавить клиента",
                 bg=C_HEADER, fg="#fff", font=("Segoe UI", 13, "bold"),
                 padx=16, pady=10).pack(fill="x")

        body = tk.Frame(self.win, bg=C_BG, padx=24, pady=16)
        body.pack(fill="both", expand=True)

        def lbl(row, text):
            tk.Label(body, text=text, bg=C_BG, fg=C_TEXT,
                     font=FONT, anchor="w").grid(row=row, column=0, sticky="w", pady=5)

        def entry(row):
            e = ttk.Entry(body, font=FONT, width=30)
            e.grid(row=row, column=1, sticky="ew", padx=(10, 0), pady=5)
            return e

        # ФИО
        lbl(0, "ФИО *")
        self._full_name = entry(0)

        # Дата рождения
        lbl(1, "Дата рождения")
        self._birth_date = entry(1)
        tk.Label(body, text="ДД.ММ.ГГГГ", bg=C_BG, fg="#95a5a6",
                 font=("Segoe UI", 8)).grid(row=1, column=2, padx=4)

        # Телефон
        lbl(2, "Телефон")
        self._phone = entry(2)

        # Дата оформления
        lbl(3, "Дата оформления *")
        self._sub_start = entry(3)
        self._sub_start.insert(0, date.today().strftime("%d.%m.%Y"))
        tk.Label(body, text="ДД.ММ.ГГГГ", bg=C_BG, fg="#95a5a6",
                 font=("Segoe UI", 8)).grid(row=3, column=2, padx=4)
        # пересчёт при любом изменении поля
        self._sub_start.bind("<FocusOut>",  lambda _: self._calc_end())
        self._sub_start.bind("<KeyRelease>", lambda _: self._calc_end())

        # Тип абонемента
        lbl(4, "Тип абонемента *")
        self._sub_type = ttk.Combobox(
            body, values=list(cfg.SUBSCRIPTION_MONTHS.keys()),
            state="readonly", font=FONT, width=28)
        self._sub_type.grid(row=4, column=1, sticky="ew", padx=(10, 0), pady=5)
        self._sub_type.current(0)
        self._sub_type.bind("<<ComboboxSelected>>", lambda _: self._calc_end())

        # Дата окончания (авто) + превью статуса
        lbl(5, "Дата окончания")
        end_frame = tk.Frame(body, bg=C_BG)
        end_frame.grid(row=5, column=1, sticky="ew", padx=(10, 0), pady=5)

        self._sub_end_var = tk.StringVar()
        tk.Label(end_frame, textvariable=self._sub_end_var,
                 bg="#f8f9fa", fg="#1a5c35", font=FONT_B,
                 relief="groove", width=16, anchor="w", padx=6).pack(side="left")

        self._status_preview = tk.Label(end_frame, text="",
                                        bg=C_BG, fg="#888",
                                        font=("Segoe UI", 9), padx=8)
        self._status_preview.pack(side="left")

        # Студенческий билет
        self._student_var = tk.BooleanVar()
        self._student_var.trace_add("write", lambda *_: self._on_student_change())
        tk.Checkbutton(body,
                       text=f"Есть студенческий билет  (скидка {cfg.STUDENT_DISCOUNT_PERCENT}%)",
                       variable=self._student_var,
                       bg=C_BG, fg=C_TEXT, font=FONT,
                       activebackground=C_BG, selectcolor=C_BG).grid(
                           row=6, column=0, columnspan=2, sticky="w", pady=5)

        # Скидка
        lbl(7, "Скидка (%)")
        self._discount_var = tk.StringVar(value="0")
        ttk.Entry(body, textvariable=self._discount_var,
                  font=FONT, width=10).grid(row=7, column=1, sticky="w",
                                            padx=(10, 0), pady=5)

        # Отметка «больше не клиент» — только при редактировании
        if self.edit_mode:
            self._left_var = tk.BooleanVar(value=False)
            self._left_chk = tk.Checkbutton(
                body,
                text="⚫ Больше не является клиентом фитнес-клуба",
                variable=self._left_var,
                bg=C_BG, fg="#7f8c8d", font=FONT,
                activebackground=C_BG, selectcolor=C_BG)
            self._left_chk.grid(row=8, column=0, columnspan=2, sticky="w", pady=5)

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

    # ── логика ────────────────────────────────────────────────────────────────

    def _calc_end(self):
        """Пересчитать дату окончания и показать превью статуса."""
        start    = _parse_date(self._sub_start.get())
        sub_type = self._sub_type.get()

        if start and sub_type in cfg.SUBSCRIPTION_MONTHS:
            months = cfg.SUBSCRIPTION_MONTHS[sub_type]
            end    = _add_months(start, months)
            self._sub_end_var.set(end.strftime("%d.%m.%Y"))
            status = db.compute_status(end.isoformat())
            text, color = STATUS_PREVIEW.get(status, ("", "#888"))
            self._status_preview.config(text=text, fg=color)
        else:
            self._sub_end_var.set("—")
            self._status_preview.config(text="", fg="#888")

    def _on_student_change(self):
        if self._student_var.get():
            self._discount_var.set(str(cfg.STUDENT_DISCOUNT_PERCENT))
        else:
            self._discount_var.set("0")

    def _fill(self, c):
        """Заполнить форму данными существующего клиента."""
        self._full_name.insert(0, c["full_name"] or "")

        if c["birth_date"]:
            try:
                from datetime import datetime
                self._birth_date.insert(
                    0, datetime.fromisoformat(c["birth_date"]).strftime("%d.%m.%Y"))
            except Exception:
                self._birth_date.insert(0, c["birth_date"])

        self._phone.insert(0, c["phone"] or "")

        if c["subscription_start"]:
            try:
                from datetime import datetime
                sd = datetime.fromisoformat(c["subscription_start"])
                self._sub_start.delete(0, "end")
                self._sub_start.insert(0, sd.strftime("%d.%m.%Y"))
            except Exception:
                pass

        types = list(cfg.SUBSCRIPTION_MONTHS.keys())
        if c["subscription_type"] in types:
            self._sub_type.current(types.index(c["subscription_type"]))

        self._student_var.set(bool(c["has_student_card"]))
        self._discount_var.set(str(int(c["discount_percent"])))

        if self.edit_mode:
            self._left_var.set(c["status"] == "left")

        # после заполнения полей — пересчитать дату окончания и статус
        self._calc_end()

    def _save(self):
        full_name = self._full_name.get().strip()
        if not full_name:
            messagebox.showwarning("Ошибка", "ФИО обязательно для заполнения.")
            return

        sub_type = self._sub_type.get()
        if not sub_type:
            messagebox.showwarning("Ошибка", "Выберите тип абонемента.")
            return

        start_date = _parse_date(self._sub_start.get())
        if not start_date:
            messagebox.showwarning("Ошибка",
                                   "Неверный формат даты оформления.\n"
                                   "Используйте формат ДД.ММ.ГГГГ")
            return

        # дата окончания — всегда пересчитываем «вживую», не берём из Label
        months   = cfg.SUBSCRIPTION_MONTHS[sub_type]
        end_date = _add_months(start_date, months)

        birth_date = _parse_date(self._birth_date.get().strip())

        try:
            discount = float(self._discount_var.get().replace(",", "."))
        except Exception:
            discount = 0.0

        # статус — принудительный пересчёт по свежей дате окончания
        if self.edit_mode and self._left_var.get():
            status = "left"
        else:
            status = db.compute_status(end_date.isoformat())

        data = {
            "full_name":          full_name,
            "birth_date":         birth_date.isoformat() if birth_date else "",
            "phone":              self._phone.get().strip(),
            "subscription_start": start_date.isoformat(),
            "subscription_type":  sub_type,
            "subscription_end":   end_date.isoformat(),
            "has_student_card":   1 if self._student_var.get() else 0,
            "discount_percent":   discount,
            "status":             status,
        }

        if self.edit_mode:
            ok, msg = db.update_client(self.client["id"], data)
            if ok:
                db.log_action(self.user["id"], "EDIT_CLIENT",
                              "clients", self.client["id"],
                              f"Редактирован: {full_name}, статус: {status}")
                if self.on_save:
                    self.on_save()
                self.win.destroy()
            else:
                messagebox.showerror("Ошибка", str(msg))
        else:
            ok, result = db.create_client(data)
            if not ok:
                messagebox.showerror("Ошибка", str(result))
                return
            new_id = result

            # первый платёж
            price = cfg.SUBSCRIPTION_PRICES.get(sub_type, 0)
            total = price * (1 - discount / 100)
            db.add_payment(
                client_id         = new_id,
                payment_date      = start_date.isoformat(),
                amount            = price,
                subscription_type = sub_type,
                discount_percent  = discount,
                total_amount      = total,
                comment           = "Первичное оформление абонемента",
            )

            db.log_action(self.user["id"], "ADD_CLIENT",
                          "clients", new_id,
                          f"Добавлен: {full_name}, {sub_type}, {total:.0f} руб.")
            if self.on_save:
                self.on_save()
            self.win.destroy()

    def _center(self):
        self.win.update_idletasks()
        w = 560
        h = 490 if not self.edit_mode else 520
        x = (self.win.winfo_screenwidth()  - w) // 2
        y = (self.win.winfo_screenheight() - h) // 2
        self.win.geometry(f"{w}x{h}+{x}+{y}")
