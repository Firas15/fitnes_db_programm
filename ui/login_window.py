"""
Окно авторизации — Фитнес-клуб.
"""
import tkinter as tk
from tkinter import ttk

import database as db
from auth import verify_password

BG       = "#1a2f4a"
FG       = "#ffffff"
BTN_BG   = "#2ecc71"
FONT     = ("Segoe UI", 11)
FONT_H   = ("Segoe UI", 14, "bold")


class LoginWindow:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Вход — Учёт клиентов фитнес-клуба")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self._build()
        self._center()

    def _build(self):
        outer = tk.Frame(self.root, bg=BG, padx=50, pady=40)
        outer.pack()

        tk.Label(outer, text="🏋 Фитнес-клуб",
                 bg=BG, fg="#2ecc71", font=("Segoe UI", 13, "bold")).pack()
        tk.Label(outer, text="Электронная база данных учёта клиентов",
                 bg=BG, fg=FG, font=FONT_H, wraplength=360,
                 justify="center").pack(pady=(4, 24))

        frame = tk.Frame(outer, bg=BG)
        frame.pack()

        tk.Label(frame, text="Логин:", bg=BG, fg=FG, font=FONT).grid(
            row=0, column=0, sticky="w", pady=8)
        self._username = ttk.Entry(frame, font=FONT, width=26)
        self._username.grid(row=0, column=1, padx=(12, 0), pady=8)

        tk.Label(frame, text="Пароль:", bg=BG, fg=FG, font=FONT).grid(
            row=1, column=0, sticky="w", pady=8)
        self._password = ttk.Entry(frame, font=FONT, width=26, show="•")
        self._password.grid(row=1, column=1, padx=(12, 0), pady=8)

        self._password.bind("<Return>", lambda _: self._login())

        tk.Button(outer, text="  Войти  ", font=("Segoe UI", 12, "bold"),
                  bg=BTN_BG, fg="#000000", activebackground="#27ae60",
                  activeforeground=FG, relief="flat", cursor="hand2",
                  command=self._login).pack(pady=(20, 6))

        self._status = tk.Label(outer, text="", bg=BG, fg="#e74c3c", font=FONT)
        self._status.pack()

        # подсказка
        tk.Label(outer, text="По умолчанию: operator / operator123",
                 bg=BG, fg="#7f8c8d", font=("Segoe UI", 9)).pack(pady=(12, 0))

        self._username.focus_set()

    def _center(self):
        self.root.update_idletasks()
        w, h = 460, 360
        x = (self.root.winfo_screenwidth()  - w) // 2
        y = (self.root.winfo_screenheight() - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _login(self):
        username = self._username.get().strip()
        password = self._password.get()

        if not username or not password:
            self._status.config(text="Введите логин и пароль")
            return

        user = db.get_user_by_username(username)
        if user is None or not user["is_active"]:
            self._status.config(text="Пользователь не найден или отключён")
            return

        if not verify_password(password, user["salt"], user["password_hash"]):
            self._status.config(text="Неверный пароль")
            return

        db.log_action(user["id"], "LOGIN", details=f"Вход: {username}")
        self._open_main(dict(user))

    def _open_main(self, user: dict):
        for widget in self.root.winfo_children():
            widget.destroy()
        self.root.configure(bg="#f0f2f5")

        from ui.main_window import MainWindow
        MainWindow(self.root, user)
