"""
Форма добавления / редактирования клиента. v5
- Телефон: оператор вводит свободно (+79300700975 или 89300700975),
  нормализация в +7 (9XX) XXX-XX-XX происходит только при сохранении
- Список абонементов из БД
- Статус пересчитывается принудительно при сохранении
"""
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date
import calendar

import database as db

C_BG     = "#ffffff"
C_HEADER = "#1a3a5c"
C_ACCENT = "#2ecc71"
C_TEXT   = "#2c3e50"
FONT     = ("Segoe UI", 10)
FONT_B   = ("Segoe UI", 10, "bold")

STATUS_PREVIEW = {
    "active":   ("🟢 Будет активным",   "#1a5c35"),
    "expiring": ("🟡 Скоро закончится", "#7d6608"),
    "expired":  ("🔴 Уже истёк",        "#922b21"),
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


def _normalize_phone(raw: str) -> str:
    """
    Принимает любой ввод (+79300700975, 89300700975, 9300700975 и т.п.),
    возвращает +7 (9XX) XXX-XX-XX.
    Если цифр недостаточно — возвращает исходную строку без изменений.
    """
    digits = "".join(c for c in raw if c.isdigit())
    if digits.startswith("7") and len(digits) == 11:
        digits = digits[1:]
    elif digits.startswith("8") and len(digits) == 11:
        digits = digits[1:]

    if len(digits) != 10:
        return raw.strip()   # не трогаем — оператор сам разберётся

    return f"+7 ({digits[0:3]}) {digits[3:6]}-{digits[6:8]}-{digits[8:10]}"


def _load_price_items():
    return [(r["name"], r["price"], r["duration_months"])
            for r in db.get_price_list(active_only=True)]


class ClientForm:
    def __init__(self, parent, user: dict, client=None, on_save=None):
        self.parent    = parent
        self.user      = user
        self.client    = client
        self.on_save   = on_save
        self.edit_mode = client is not None

        self._price_items = _load_price_items()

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
            e = ttk.Entry(body, font=FONT, width=32)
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

        # Телефон — свободный ввод, нормализация при сохранении
        lbl(2, "Телефон")
        self._phone = entry(2)
        tk.Label(body, text="+79300700975 или 89300700975",
                 bg=C_BG, fg="#95a5a6",
                 font=("Segoe UI", 8)).grid(row=2, column=2, padx=4)

        # Дата оформления
        lbl(3, "Дата оформления *")
        self._sub_start = entry(3)
        self._sub_start.insert(0, date.today().strftime("%d.%m.%Y"))
        tk.Label(body, text="ДД.ММ.ГГГГ", bg=C_BG, fg="#95a5a6",
                 font=("Segoe UI", 8)).grid(row=3, column=2, padx=4)
        self._sub_start.bind("<FocusOut>",   lambda _: self._calc_end())
        self._sub_start.bind("<KeyRelease>", lambda _: self._calc_end())

        # Тип абонемента
        lbl(4, "Тип абонемента *")
        names = [p[0] for p in self._price_items]
        self._sub_type = ttk.Combobox(body, values=names,
                                      state="readonly", font=FONT, width=34)
        self._sub_type.grid(row=4, column=1, sticky="ew", padx=(10, 0), pady=5)
        if names:
            self._sub_type.current(0)
        self._sub_type.bind("<<ComboboxSelected>>", lambda _: self._calc_end())

        # Цена по прайсу
        lbl(5, "Цена по прайсу")
        self._price_lbl = tk.Label(body, text="—", bg=C_BG, fg="#555", font=FONT)
        self._price_lbl.grid(row=5, column=1, sticky="w", padx=(10, 0))

        # Дата окончания + превью статуса
        lbl(6, "Дата окончания")
        end_frame = tk.Frame(body, bg=C_BG)
        end_frame.grid(row=6, column=1, sticky="ew", padx=(10, 0), pady=5)

        self._sub_end_var = tk.StringVar()
        tk.Label(end_frame, textvariable=self._sub_end_var,
                 bg="#f8f9fa", fg="#1a5c35", font=FONT_B,
                 relief="groove", width=18, anchor="w", padx=6).pack(side="left")

        self._status_preview = tk.Label(end_frame, text="",
                                        bg=C_BG, fg="#888",
                                        font=("Segoe UI", 9), padx=8)
        self._status_preview.pack(side="left")

        # Скидка
        lbl(7, "Скидка (%)")
        disc_frame = tk.Frame(body, bg=C_BG)
        disc_frame.grid(row=7, column=1, sticky="w", padx=(10, 0), pady=5)
        self._discount_var = tk.StringVar(value="0")
        ttk.Entry(disc_frame, textvariable=self._discount_var,
                  font=FONT, width=8).pack(side="left")
        tk.Label(disc_frame, text="  (0 = без скидки)",
                 bg=C_BG, fg="#95a5a6", font=("Segoe UI", 8)).pack(side="left")
        self._discount_var.trace_add("write", lambda *_: self._calc_end())

        # Итого
        lbl(8, "Итого к оплате")
        self._total_lbl = tk.Label(body, text="—",
                                   bg=C_BG, fg="#1a5c35",
                                   font=("Segoe UI", 11, "bold"))
        self._total_lbl.grid(row=8, column=1, sticky="w", padx=(10, 0))

        # «Больше не клиент» — только при редактировании
        if self.edit_mode:
            self._left_var = tk.BooleanVar(value=False)
            tk.Checkbutton(body,
                           text="⚫ Больше не является клиентом фитнес-клуба",
                           variable=self._left_var,
                           bg=C_BG, fg="#7f8c8d", font=FONT,
                           activebackground=C_BG, selectcolor=C_BG).grid(
                               row=9, column=0, columnspan=2, sticky="w", pady=5)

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

        self._calc_end()

    # ── логика ───────────────────────────────────────────────────────────────

    def _get_selected_price_item(self):
        name = self._sub_type.get()
        for n, price, months in self._price_items:
            if n == name:
                return price, months
        return 0, 1

    def _calc_end(self):
        start         = _parse_date(self._sub_start.get())
        price, months = self._get_selected_price_item()

        self._price_lbl.config(text=f"{price:,.0f} ₽" if price else "—")

        try:
            disc = float(self._discount_var.get().replace(",", "."))
        except Exception:
            disc = 0.0
        total = price * (1 - disc / 100)
        self._total_lbl.config(
            text=f"{total:,.0f} ₽" + (f"  (скидка {disc:.0f}%)" if disc else ""))

        if months == 0:
            self._sub_end_var.set("разовая услуга")
            self._status_preview.config(text="", fg="#888")
        elif start:
            end    = _add_months(start, months)
            self._sub_end_var.set(end.strftime("%d.%m.%Y"))
            status = db.compute_status(end.isoformat())
            text, color = STATUS_PREVIEW.get(status, ("", "#888"))
            self._status_preview.config(text=text, fg=color)
        else:
            self._sub_end_var.set("—")
            self._status_preview.config(text="", fg="#888")

    def _fill(self, c):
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

        names = [p[0] for p in self._price_items]
        if c["subscription_type"] in names:
            self._sub_type.current(names.index(c["subscription_type"]))
        elif c["subscription_type"]:
            self._sub_type.set(c["subscription_type"])

        self._discount_var.set(str(int(c["discount_percent"])))

        if self.edit_mode:
            self._left_var.set(c["status"] == "left")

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
                                   "Используйте ДД.ММ.ГГГГ")
            return

        price, months = self._get_selected_price_item()

        if months > 0:
            end_date    = _add_months(start_date, months)
            sub_end_iso = end_date.isoformat()
        else:
            end_date    = None
            sub_end_iso = ""

        birth_date = _parse_date(self._birth_date.get().strip())

        try:
            discount = float(self._discount_var.get().replace(",", "."))
        except Exception:
            discount = 0.0

        # нормализация телефона при сохранении
        phone = _normalize_phone(self._phone.get())

        if self.edit_mode and self._left_var.get():
            status = "left"
        else:
            status = db.compute_status(sub_end_iso)

        data = {
            "full_name":          full_name,
            "birth_date":         birth_date.isoformat() if birth_date else "",
            "phone":              phone,
            "subscription_start": start_date.isoformat(),
            "subscription_type":  sub_type,
            "subscription_end":   sub_end_iso,
            "has_student_card":   0,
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
        w = 580
        h = 510 if not self.edit_mode else 540
        x = (self.win.winfo_screenwidth()  - w) // 2
        y = (self.win.winfo_screenheight() - h) // 2
        self.win.geometry(f"{w}x{h}+{x}+{y}")
