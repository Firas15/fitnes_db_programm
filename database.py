"""
Слой базы данных — Электронная база данных учёта клиентов фитнес-клуба.

БД SQLite создаётся автоматически при первом запуске.
Путь к файлу берётся из config.ini.
"""
import sqlite3
from pathlib import Path
from datetime import date, timedelta
from typing import Optional, List

import config as _cfg


# ── соединение ────────────────────────────────────────────────────────────────

def get_connection():
    db_path = _cfg.get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ── инициализация схемы ───────────────────────────────────────────────────────

def init_database():
    from auth import hash_password
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT    NOT NULL UNIQUE,
            password_hash TEXT    NOT NULL,
            salt          TEXT    NOT NULL,
            full_name     TEXT    NOT NULL,
            is_active     INTEGER NOT NULL DEFAULT 1,
            created_at    TEXT    DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS clients (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name           TEXT    NOT NULL,
            birth_date          TEXT,
            phone               TEXT,
            subscription_start  TEXT,
            subscription_type   TEXT,
            subscription_end    TEXT,
            has_student_card    INTEGER NOT NULL DEFAULT 0,
            discount_percent    REAL    NOT NULL DEFAULT 0,
            status              TEXT    NOT NULL DEFAULT 'active'
                CHECK(status IN ('active','expiring','expired','left')),
            created_at          TEXT    DEFAULT (datetime('now','localtime')),
            updated_at          TEXT    DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS payments (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id       INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
            payment_date    TEXT    NOT NULL,
            amount          REAL    NOT NULL,
            subscription_type TEXT  NOT NULL,
            discount_percent  REAL  NOT NULL DEFAULT 0,
            total_amount    REAL    NOT NULL,
            comment         TEXT,
            created_at      TEXT    DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS audit_log (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER REFERENCES users(id),
            action     TEXT NOT NULL,
            table_name TEXT,
            record_id  INTEGER,
            details    TEXT,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );
    """)

    # Создать оператора по умолчанию если нет пользователей
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        salt, pw_hash = hash_password("operator123")
        cur.execute(
            "INSERT INTO users (username, password_hash, salt, full_name) VALUES (?,?,?,?)",
            ("operator", pw_hash, salt, "Оператор"),
        )

    conn.commit()
    conn.close()


# ── пользователи ──────────────────────────────────────────────────────────────

def get_user_by_username(username: str):
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    conn.close()
    return row


def get_all_users():
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, username, full_name, is_active, created_at FROM users ORDER BY id"
    ).fetchall()
    conn.close()
    return rows


def create_user(username: str, password: str, full_name: str):
    from auth import hash_password
    conn = get_connection()
    try:
        salt, pw_hash = hash_password(password)
        conn.execute(
            "INSERT INTO users (username, password_hash, salt, full_name) VALUES (?,?,?,?)",
            (username, pw_hash, salt, full_name),
        )
        conn.commit()
        return True, "Пользователь создан"
    except Exception:
        return False, "Пользователь с таким логином уже существует"
    finally:
        conn.close()


def update_user(user_id: int, full_name: str, is_active: int, new_password=None):
    from auth import hash_password
    conn = get_connection()
    try:
        if new_password:
            salt, pw_hash = hash_password(new_password)
            conn.execute(
                "UPDATE users SET full_name=?, is_active=?, password_hash=?, salt=? WHERE id=?",
                (full_name, is_active, pw_hash, salt, user_id),
            )
        else:
            conn.execute(
                "UPDATE users SET full_name=?, is_active=? WHERE id=?",
                (full_name, is_active, user_id),
            )
        conn.commit()
        return True, "Пользователь обновлён"
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


# ── статусы клиентов ──────────────────────────────────────────────────────────

def compute_status(subscription_end: str, manual_left: bool = False) -> str:
    """Вычислить статус по дате окончания абонемента."""
    if manual_left:
        return "left"
    if not subscription_end:
        return "active"
    try:
        end = date.fromisoformat(subscription_end)
        today = date.today()
        delta = (end - today).days
        if delta < 0:
            return "expired"
        elif delta <= _cfg.EXPIRY_WARNING_DAYS:
            return "expiring"
        else:
            return "active"
    except Exception:
        return "active"


def recalculate_statuses():
    """Пересчитать статусы всех клиентов (кроме 'left') по текущей дате."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, subscription_end, status FROM clients"
    ).fetchall()
    for row in rows:
        if row["status"] == "left":
            continue
        new_status = compute_status(row["subscription_end"])
        if new_status != row["status"]:
            conn.execute(
                "UPDATE clients SET status=?, updated_at=datetime('now','localtime') WHERE id=?",
                (new_status, row["id"])
            )
    conn.commit()
    conn.close()


# ── клиенты ───────────────────────────────────────────────────────────────────

_CLIENT_SELECT = """
    SELECT
        id,
        full_name,
        birth_date,
        phone,
        subscription_start,
        subscription_type,
        subscription_end,
        has_student_card,
        discount_percent,
        status,
        created_at,
        updated_at
    FROM clients
"""


def get_all_clients():
    recalculate_statuses()
    conn = get_connection()
    rows = conn.execute(_CLIENT_SELECT + " ORDER BY full_name").fetchall()
    conn.close()
    return rows


def get_client_by_id(client_id: int):
    conn = get_connection()
    row = conn.execute(_CLIENT_SELECT + " WHERE id=?", (client_id,)).fetchone()
    conn.close()
    return row


def search_clients(query: str = "", status_filter: str = ""):
    recalculate_statuses()
    conn = get_connection()
    conditions = []
    params = []

    if query:
        q = f"%{query}%"
        conditions.append("(full_name LIKE ? OR phone LIKE ?)")
        params += [q, q]

    if status_filter and status_filter != "all":
        conditions.append("status = ?")
        params.append(status_filter)

    where = ""
    if conditions:
        where = " WHERE " + " AND ".join(conditions)

    rows = conn.execute(
        _CLIENT_SELECT + where + " ORDER BY full_name",
        params
    ).fetchall()
    conn.close()
    return rows


def create_client(data: dict) -> tuple:
    conn = get_connection()
    try:
        # вычислить статус
        data["status"] = compute_status(data.get("subscription_end", ""))
        cols = ", ".join(data.keys())
        placeholders = ", ".join(["?"] * len(data))
        cur = conn.execute(
            f"INSERT INTO clients ({cols}) VALUES ({placeholders})",
            list(data.values())
        )
        conn.commit()
        return True, cur.lastrowid
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


def update_client(client_id: int, data: dict) -> tuple:
    conn = get_connection()
    try:
        # пересчитать статус если не 'left'
        if data.get("status") != "left":
            data["status"] = compute_status(data.get("subscription_end", ""))
        set_parts = [f"{k}=?" for k in data.keys()]
        set_parts.append("updated_at=datetime('now','localtime')")
        conn.execute(
            f"UPDATE clients SET {', '.join(set_parts)} WHERE id=?",
            list(data.values()) + [client_id],
        )
        conn.commit()
        return True, "Запись обновлена"
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


def delete_client(client_id: int) -> tuple:
    conn = get_connection()
    try:
        conn.execute("DELETE FROM clients WHERE id=?", (client_id,))
        conn.commit()
        return True, "Запись удалена"
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


# ── платежи ───────────────────────────────────────────────────────────────────

def get_payment_by_id(payment_id: int):
    conn = get_connection()
    row = conn.execute(
        """SELECT id, client_id, payment_date, amount, subscription_type,
                  discount_percent, total_amount, comment
           FROM payments WHERE id=?""",
        (payment_id,)
    ).fetchone()
    conn.close()
    return row


def update_payment(payment_id: int, payment_date: str, amount: float,
                   subscription_type: str, discount_percent: float,
                   total_amount: float, comment: str = "") -> tuple:
    conn = get_connection()
    try:
        conn.execute(
            """UPDATE payments
               SET payment_date=?, amount=?, subscription_type=?,
                   discount_percent=?, total_amount=?, comment=?
               WHERE id=?""",
            (payment_date, amount, subscription_type,
             discount_percent, total_amount, comment, payment_id)
        )
        conn.commit()
        return True, "Платёж обновлён"
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


def delete_payment(payment_id: int) -> tuple:
    conn = get_connection()
    try:
        conn.execute("DELETE FROM payments WHERE id=?", (payment_id,))
        conn.commit()
        return True, "Платёж удалён"
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


def get_payments_by_client(client_id: int):
    conn = get_connection()
    rows = conn.execute(
        """SELECT id, payment_date, amount, subscription_type,
                  discount_percent, total_amount, comment, created_at
           FROM payments WHERE client_id=? ORDER BY id DESC""",
        (client_id,)
    ).fetchall()
    conn.close()
    return rows


def add_payment(client_id: int, payment_date: str, amount: float,
                subscription_type: str, discount_percent: float,
                total_amount: float, comment: str = "") -> tuple:
    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO payments
               (client_id, payment_date, amount, subscription_type,
                discount_percent, total_amount, comment)
               VALUES (?,?,?,?,?,?,?)""",
            (client_id, payment_date, amount, subscription_type,
             discount_percent, total_amount, comment)
        )
        conn.commit()
        return True, "Платёж добавлен"
    except Exception as e:
        return False, str(e)
    finally:
        conn.close()


# ── уведомления при запуске ───────────────────────────────────────────────────

def get_expiry_notifications():
    """Вернуть (expired_clients, expiring_clients) для уведомления при старте."""
    recalculate_statuses()
    conn = get_connection()
    expired = conn.execute(
        _CLIENT_SELECT + " WHERE status='expired' ORDER BY subscription_end"
    ).fetchall()
    expiring = conn.execute(
        _CLIENT_SELECT + " WHERE status='expiring' ORDER BY subscription_end"
    ).fetchall()
    conn.close()
    return list(expired), list(expiring)


# ── резервное копирование ─────────────────────────────────────────────────────

def backup_sqlite(dest_path: str) -> tuple:
    """Создать резервную копию БД в виде .db файла."""
    import shutil
    try:
        src = str(_cfg.get_db_path())
        shutil.copy2(src, dest_path)
        return True, "Резервная копия SQLite создана"
    except Exception as e:
        return False, str(e)


def backup_excel(dest_path: str) -> tuple:
    """Экспортировать данные в Excel (.xlsx)."""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment

        wb = openpyxl.Workbook()

        # ── лист Клиенты ──────────────────────────────────────────────────────
        ws_clients = wb.active
        ws_clients.title = "Клиенты"

        STATUS_LABELS = {
            "active":   "Активный",
            "expiring": "Скоро закончится",
            "expired":  "Абонемент истёк",
            "left":     "Больше не клиент",
        }

        client_headers = [
            "ID", "ФИО", "Дата рождения", "Телефон",
            "Дата оформления", "Тип абонемента", "Дата окончания",
            "Студенческий билет", "Скидка (%)", "Статус",
            "Дата создания", "Дата изменения"
        ]
        ws_clients.append(client_headers)
        for cell in ws_clients[1]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill("solid", fgColor="1a3a5c")
            cell.font = Font(bold=True, color="FFFFFF")

        conn = get_connection()
        clients = conn.execute(_CLIENT_SELECT + " ORDER BY full_name").fetchall()
        for c in clients:
            ws_clients.append([
                c["id"], c["full_name"], c["birth_date"], c["phone"],
                c["subscription_start"], c["subscription_type"], c["subscription_end"],
                "Да" if c["has_student_card"] else "Нет",
                c["discount_percent"],
                STATUS_LABELS.get(c["status"], c["status"]),
                c["created_at"], c["updated_at"]
            ])

        # ── лист История платежей ─────────────────────────────────────────────
        ws_pay = wb.create_sheet("История платежей")
        pay_headers = [
            "ID платежа", "ID клиента", "ФИО клиента", "Дата оплаты",
            "Сумма (до скидки)", "Тип абонемента", "Скидка (%)",
            "Итого", "Комментарий"
        ]
        ws_pay.append(pay_headers)
        for cell in ws_pay[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1a3a5c")

        payments = conn.execute(
            """SELECT p.id, p.client_id, c.full_name, p.payment_date,
                      p.amount, p.subscription_type, p.discount_percent,
                      p.total_amount, p.comment
               FROM payments p
               LEFT JOIN clients c ON p.client_id = c.id
               ORDER BY p.id DESC"""
        ).fetchall()
        for p in payments:
            ws_pay.append([
                p["id"], p["client_id"], p["full_name"], p["payment_date"],
                p["amount"], p["subscription_type"], p["discount_percent"],
                p["total_amount"], p["comment"]
            ])

        conn.close()

        # авто-ширина столбцов
        for ws in [ws_clients, ws_pay]:
            for col in ws.columns:
                max_len = max((len(str(cell.value or "")) for cell in col), default=10)
                ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 40)

        wb.save(dest_path)
        return True, f"Excel-файл сохранён"
    except Exception as e:
        return False, str(e)


# ── импорт из Excel ───────────────────────────────────────────────────────────

def generate_import_template(dest_path: str) -> tuple:
    """Создать пустой шаблон Excel для импорта клиентов."""
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Клиенты"

        headers = [
            "ФИО", "Дата рождения (ДД.ММ.ГГГГ)", "Телефон",
            "Дата оформления (ДД.ММ.ГГГГ)", "Тип абонемента",
            "Есть студенческий билет (Да/Нет)"
        ]
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1a3a5c")

        # пример строки
        ws.append([
            "Иванов Иван Иванович", "01.01.1990", "+7 (900) 000-00-00",
            "01.01.2025", "3 месяца", "Нет"
        ])
        example_cell = ws.cell(row=2, column=1)
        example_cell.font = Font(color="888888", italic=True)

        for col in ws.columns:
            max_len = max((len(str(cell.value or "")) for cell in col), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 40)

        # лист справка
        ws2 = wb.create_sheet("Справка")
        ws2.append(["Допустимые значения «Тип абонемента»:"])
        for t in ["1 месяц", "3 месяца", "6 месяцев", "12 месяцев"]:
            ws2.append(["", t])
        ws2.append([])
        ws2.append(["Строка 2 на листе «Клиенты» — пример, удалите перед импортом."])

        wb.save(dest_path)
        return True, "Шаблон создан"
    except Exception as e:
        return False, str(e)


def import_from_excel(file_path: str) -> tuple:
    """Импортировать клиентов из Excel. Возвращает (added, errors, messages)."""
    try:
        import openpyxl
        from datetime import datetime

        wb = openpyxl.load_workbook(file_path, data_only=True)
        ws = wb.active

        VALID_TYPES = set(_cfg.SUBSCRIPTION_MONTHS.keys())
        added = 0
        errors = 0
        messages = []

        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if not any(row):
                continue

            full_name      = str(row[0]).strip() if row[0] else ""
            birth_date_raw = str(row[1]).strip() if row[1] else ""
            phone          = str(row[2]).strip() if row[2] else ""
            start_raw      = str(row[3]).strip() if row[3] else ""
            sub_type       = str(row[4]).strip() if row[4] else ""
            student_raw    = str(row[5]).strip().lower() if row[5] else "нет"

            # валидация
            if not full_name:
                messages.append(f"Строка {row_idx}: пустое ФИО — пропущено")
                errors += 1
                continue

            if sub_type not in VALID_TYPES:
                messages.append(f"Строка {row_idx} ({full_name}): неверный тип абонемента «{sub_type}» — пропущено")
                errors += 1
                continue

            # разобрать даты
            def parse_date(s):
                for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
                    try:
                        return datetime.strptime(s, fmt).date().isoformat()
                    except Exception:
                        pass
                return None

            birth_date = parse_date(birth_date_raw)
            sub_start  = parse_date(start_raw)

            if not sub_start:
                sub_start = date.today().isoformat()

            # рассчитать дату окончания
            months = _cfg.SUBSCRIPTION_MONTHS[sub_type]
            start_dt = date.fromisoformat(sub_start)
            month = start_dt.month + months
            year  = start_dt.year + (month - 1) // 12
            month = (month - 1) % 12 + 1
            try:
                sub_end = start_dt.replace(year=year, month=month).isoformat()
            except ValueError:
                import calendar
                last_day = calendar.monthrange(year, month)[1]
                sub_end = start_dt.replace(year=year, month=month, day=last_day).isoformat()

            has_student = 1 if student_raw in ("да", "yes", "1", "true") else 0
            discount = _cfg.STUDENT_DISCOUNT_PERCENT if has_student else 0

            data = {
                "full_name":          full_name,
                "birth_date":         birth_date or "",
                "phone":              phone,
                "subscription_start": sub_start,
                "subscription_type":  sub_type,
                "subscription_end":   sub_end,
                "has_student_card":   has_student,
                "discount_percent":   discount,
            }

            ok, result = create_client(data)
            if ok:
                added += 1
            else:
                messages.append(f"Строка {row_idx} ({full_name}): ошибка БД — {result}")
                errors += 1

        return added, errors, messages
    except Exception as e:
        return 0, 1, [f"Ошибка чтения файла: {e}"]


# ── журнал действий ───────────────────────────────────────────────────────────

def log_action(user_id: int, action: str,
               table_name: str = None, record_id: int = None, details: str = None):
    conn = get_connection()
    conn.execute(
        "INSERT INTO audit_log (user_id, action, table_name, record_id, details) VALUES (?,?,?,?,?)",
        (user_id, action, table_name, record_id, details),
    )
    conn.commit()
    conn.close()


def get_audit_log(limit: int = 500):
    conn = get_connection()
    rows = conn.execute("""
        SELECT a.created_at, u.username, a.action, a.table_name, a.record_id, a.details
        FROM audit_log a
        LEFT JOIN users u ON a.user_id = u.id
        ORDER BY a.id DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return rows
