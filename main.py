"""
main.py — точка входа приложения «Электронная база данных учёта клиентов фитнес-клуба».

Запуск: python main.py
"""
import sys
import os
import tkinter as tk
from tkinter import messagebox

# Добавить корневую директорию в sys.path
sys.path.insert(0, os.path.dirname(__file__))


def main():
    # 1. Инициализация базы данных (создаётся автоматически при первом запуске)
    try:
        import database as db
        db.init_database()
    except Exception as exc:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Ошибка БД",
                             f"Не удалось инициализировать базу данных:\n{exc}")
        sys.exit(1)

    # 2. Главное окно
    root = tk.Tk()
    root.title("Фитнес-клуб — Учёт клиентов")

    # Иконка (не обязательна, не падаем если нет файла)
    try:
        root.iconbitmap("icon.ico")
    except Exception:
        pass

    from ui.login_window import LoginWindow
    LoginWindow(root)

    root.mainloop()


if __name__ == "__main__":
    main()
