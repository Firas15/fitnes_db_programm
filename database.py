"""
Слой базы данных — Электронная база данных учёта клиентов фитнес-клуба. v4
Прайс-лист хранится в таблице price_list (редактируется через UI).
"""
import sqlite3
from pathlib import Path
from datetime import date, timedelta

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

        CREATE TABLE IF NOT EXISTS price_list (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            name             TEXT    NOT NULL UNIQUE,
            price            REAL    NOT NULL,
            duration_months  INTEGER NOT NULL DEFAULT 1,
            is_active        INTEGER NOT NULL DEFAULT 1,
            sort_order       INTEGER NOT NULL DEFAULT 0,
            created_at       TEXT    DEFAULT (datetime('now','localtime')),
            updated_at       TEXT    DEFAULT (datetime('now','localtime'))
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
            id                INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id         INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
            payment_date      TEXT    NOT NULL,
            amount            REAL    NOT NULL,
            subscription_type TEXT    NOT NULL,
            discount_percent  REAL    NOT NULL DEFAULT 0,
            total_amount      REAL    NOT NULL,
            comment           TEXT,
            created_at        TEXT    DEFAULT (datetime('now','localtime'))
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

    # ── оператор по умолчанию ─────────────────────────────────────────────────
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        salt, pw_hash = hash_password("operator123")
        cur.execute(
            "INSERT INTO users (username, password_hash, salt, full_name) VALUES (?,?,?,?)",
            ("operator", pw_hash, salt, "Оператор"),
        )

    # ── прайс-лист по умолчанию ───────────────────────────────────────────────
    cur.execute("SELECT COUNT(*) FROM price_list")
    if cur.fetchone()[0] == 0:
        for i, (name, price, months) in enumerate(_cfg.DEFAULT_PRICE_LIST):
            cur.execute(
                "INSERT INTO price_list (name, price, duration_months, sort_order) VALUES (?,?,?,?)",
                (name, price, months, i)
            )

    conn.commit()
    conn.close()


# ── прайс-лист ────────────────────────────────────────────────────────────────

def get_price_list(active_only: bool = True):
    """Вернуть все позиции прайс-листа, отсортированные по sort_order."""
    conn = get_connection()
    where = "WHERE is_active=1" if active_only else ""
    rows = conn.execute(
        f"SELECT id, name, price, duration_months, is_active, sort_order "
        f"FROM price_list {where} ORDER BY sort_order, id"
    ).fetchall()
    conn.close()
    return rows


def get_price_item(item_id: int):
    conn = get_connection()
    row = conn.execute(
        "SELECT id, name, price, duration_months, is_active, sort_order FROM price_list WHERE id=?",
        (item_id,)
    ).fetchone()
    conn.close()
    return row


def get_price_by_name(name: str):
    """Вернуть позицию прайса по названию (None если не найдено)."""
    conn = get_connection()
    row = conn.execute(
        "SELECT id, name, price, duration_months FROM price_list WHERE name=? AND is_active=1",
        (name,)
    ).fetchone()
    conn.close()
    return row


def create_price_item(name: str, price: float, duration_months: int) -> tuple:
    conn = get_connection()
    try:
        cur = conn.execute(
            "SELECT COALESCE(MAX(sort_order),0)+1 FROM price_list"
        )
        next_order = cur.fetchone()[0]
        conn.execute(
            "INSERT INTO price_list (name, price, duration_months, sort_order) VALUES (?,?,?,?)",
            (name.strip(), price, duration_months, next_order)
        )
        conn.commit()
        return True, "Позиция добавлена"
    except Exception as e:
        return False, f"Ошибка: {e}"
    finally:
        conn.close()


def update_price_item(item_id: int, name: str, price: float,
                      duration_months: int, is_active: int) -> tuple:
    conn = get_connection()
    try:
        conn.execute(
            """UPDATE price_list
               SET name=?, price=?, duration_months=?, is_active=?,
                   updated_at=datetime('now','localtime')
               WHERE id=?""",
            (name.strip(), price, duration_months, is_active, item_id)
        )
        conn.commit()
        return True, "Обновлено"
    except Exception as e:
        return False, f"Ошибка: {e}"
    finally:
        conn.close()


def delete_price_item(item_id: int) -> tuple:
    conn = get_connection()
    try:
        conn.execute("DELETE FROM price_list WHERE id=?", (item_id,))
        conn.commit()
        return True, "Удалено"
    except Exception as e:
        return False, f"Ошибка: {e}"
    finally:
        conn.close()


def reorder_price_items(ordered_ids: list) -> None:
    """Обновить sort_order по списку id."""
    conn = get_connection()
    for i, item_id in enumerate(ordered_ids):
        conn.execute("UPDATE price_list SET sort_order=? WHERE id=?", (i, item_id))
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
    if manual_left:
        return "left"
    if not subscription_end:
        return "active"
    try:
        end   = date.fromisoformat(subscription_end)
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
    conn = get_connection()
    rows = conn.execute("SELECT id, subscription_end, status FROM clients").fetchall()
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
    SELECT id, full_name, birth_date, phone,
           subscription_start, subscription_type, subscription_end,
           has_student_card, discount_percent, status, created_at, updated_at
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
    conditions, params = [], []

    if status_filter and status_filter != "all":
        conditions.append("status = ?")
        params.append(status_filter)

    where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
    rows = conn.execute(
        _CLIENT_SELECT + where + " ORDER BY full_name", params
    ).fetchall()
    conn.close()

    # Фильтрация по тексту на стороне Python — SQLite LOWER() не поддерживает
    # кириллицу, поэтому приводим к нижнему регистру через Python
    if query:
        q = query.lower()
        rows = [r for r in rows
                if q in (r["full_name"] or "").lower()
                or q in (r["phone"] or "").lower()]

    return rows


def create_client(data: dict) -> tuple:
    conn = get_connection()
    try:
        data["status"] = compute_status(data.get("subscription_end", ""))
        cols         = ", ".join(data.keys())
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


# ── уведомления при запуске ───────────────────────────────────────────────────

def get_expiry_notifications():
    recalculate_statuses()
    conn = get_connection()
    expired  = conn.execute(
        _CLIENT_SELECT + " WHERE status='expired'  ORDER BY subscription_end"
    ).fetchall()
    expiring = conn.execute(
        _CLIENT_SELECT + " WHERE status='expiring' ORDER BY subscription_end"
    ).fetchall()
    conn.close()
    return list(expired), list(expiring)


# ── резервное копирование ─────────────────────────────────────────────────────

def backup_sqlite(dest_path: str) -> tuple:
    import shutil
    try:
        shutil.copy2(str(_cfg.get_db_path()), dest_path)
        return True, "Резервная копия SQLite создана"
    except Exception as e:
        return False, str(e)


def backup_excel(dest_path: str) -> tuple:
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill

        wb = openpyxl.Workbook()

        STATUS_LABELS = {
            "active":   "Активный",
            "expiring": "Скоро закончится",
            "expired":  "Абонемент истёк",
            "left":     "Больше не клиент",
        }

        # ── лист Клиенты ──────────────────────────────────────────────────────
        ws_c = wb.active
        ws_c.title = "Клиенты"
        hdrs = ["ID","ФИО","Дата рождения","Телефон","Дата оформления",
                "Тип абонемента","Дата окончания","Скидка (%)","Статус",
                "Дата создания","Дата изменения"]
        ws_c.append(hdrs)
        for cell in ws_c[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1a3a5c")

        conn = get_connection()
        for c in conn.execute(_CLIENT_SELECT + " ORDER BY full_name").fetchall():
            ws_c.append([
                c["id"], c["full_name"], c["birth_date"], c["phone"],
                c["subscription_start"], c["subscription_type"], c["subscription_end"],
                c["discount_percent"],
                STATUS_LABELS.get(c["status"], c["status"]),
                c["created_at"], c["updated_at"]
            ])

        # ── лист История платежей ─────────────────────────────────────────────
        ws_p = wb.create_sheet("История платежей")
        ws_p.append(["ID","ID клиента","ФИО клиента","Дата оплаты",
                     "Сумма","Тип","Скидка (%)","Итого","Комментарий"])
        for cell in ws_p[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1a3a5c")
        for p in conn.execute(
            """SELECT p.id, p.client_id, c.full_name, p.payment_date,
                      p.amount, p.subscription_type, p.discount_percent,
                      p.total_amount, p.comment
               FROM payments p LEFT JOIN clients c ON p.client_id=c.id
               ORDER BY p.id DESC"""
        ).fetchall():
            ws_p.append([p["id"], p["client_id"], p["full_name"],
                         p["payment_date"], p["amount"], p["subscription_type"],
                         p["discount_percent"], p["total_amount"], p["comment"]])

        # ── лист Прайс-лист ───────────────────────────────────────────────────
        ws_pr = wb.create_sheet("Прайс-лист")
        ws_pr.append(["ID","Название","Цена (руб.)","Срок (мес., 0=разовое)","Активна"])
        for cell in ws_pr[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1a3a5c")
        for pr in conn.execute(
            "SELECT id, name, price, duration_months, is_active FROM price_list ORDER BY sort_order"
        ).fetchall():
            ws_pr.append([pr["id"], pr["name"], pr["price"],
                          pr["duration_months"], "Да" if pr["is_active"] else "Нет"])

        conn.close()

        for ws in [ws_c, ws_p, ws_pr]:
            for col in ws.columns:
                w = max((len(str(cell.value or "")) for cell in col), default=10)
                ws.column_dimensions[col[0].column_letter].width = min(w + 4, 40)

        wb.save(dest_path)
        return True, "Excel-файл сохранён"
    except Exception as e:
        return False, str(e)


# ── импорт из Excel ───────────────────────────────────────────────────────────

def generate_import_template(dest_path: str) -> tuple:
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill

        wb  = openpyxl.Workbook()
        ws  = wb.active
        ws.title = "Клиенты"

        headers = ["ФИО", "Дата рождения (ДД.ММ.ГГГГ)", "Телефон",
                   "Дата оформления (ДД.ММ.ГГГГ)", "Тип абонемента", "Скидка (%)"]
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1a3a5c")

        ws.append(["Иванов Иван Иванович", "01.01.1990", "+7 (900) 000-00-00",
                   "01.01.2025", "Безлимитный на 3 месяца", "0"])

        # Справка с актуальным прайсом
        ws2 = wb.create_sheet("Справка")
        ws2.append(["Допустимые значения «Тип абонемента» (только активные позиции прайса):"])
        for row in get_price_list(active_only=True):
            ws2.append(["", row["name"], f"{row['price']:,.0f} руб.",
                        f"{row['duration_months']} мес." if row["duration_months"] else "разовое"])
        ws2.append([])
        ws2.append(["Строка 2 на листе «Клиенты» — пример, удалите перед импортом."])
        ws2.append(["Скидка 0 = без скидки. Поле необязательное."])

        for col in ws.columns:
            w = max((len(str(c.value or "")) for c in col), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(w + 4, 40)

        wb.save(dest_path)
        return True, "Шаблон создан"
    except Exception as e:
        return False, str(e)


def import_from_excel(file_path: str) -> tuple:
    try:
        import openpyxl
        from datetime import datetime

        wb = openpyxl.load_workbook(file_path, data_only=True)
        ws = wb.active

        # актуальные названия из БД
        valid_types = {row["name"] for row in get_price_list(active_only=True)}

        added, errors, messages = 0, 0, []

        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if not any(row):
                continue

            full_name   = str(row[0]).strip() if row[0] else ""
            birth_raw   = str(row[1]).strip() if row[1] else ""
            phone       = str(row[2]).strip() if row[2] else ""
            start_raw   = str(row[3]).strip() if row[3] else ""
            sub_type    = str(row[4]).strip() if row[4] else ""
            disc_raw    = str(row[5]).strip() if len(row) > 5 and row[5] else "0"

            if not full_name:
                messages.append(f"Строка {row_idx}: пустое ФИО — пропущено")
                errors += 1
                continue

            if sub_type not in valid_types:
                messages.append(f"Строка {row_idx} ({full_name}): неверный тип «{sub_type}» — пропущено")
                errors += 1
                continue

            def parse_date(s):
                for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
                    try:
                        return datetime.strptime(s, fmt).date().isoformat()
                    except Exception:
                        pass
                return None

            birth_date = parse_date(birth_raw)
            sub_start  = parse_date(start_raw) or date.today().isoformat()

            # дата окончания из прайса
            price_row = get_price_by_name(sub_type)
            months = price_row["duration_months"] if price_row else 0

            if months > 0:
                import calendar
                start_dt = date.fromisoformat(sub_start)
                m = start_dt.month + months
                y = start_dt.year + (m - 1) // 12
                m = (m - 1) % 12 + 1
                try:
                    sub_end = start_dt.replace(year=y, month=m).isoformat()
                except ValueError:
                    last = calendar.monthrange(y, m)[1]
                    sub_end = start_dt.replace(year=y, month=m, day=last).isoformat()
            else:
                sub_end = ""   # разовая услуга

            try:
                discount = float(disc_raw.replace(",", "."))
            except Exception:
                discount = 0.0

            data = {
                "full_name":          full_name,
                "birth_date":         birth_date or "",
                "phone":              phone,
                "subscription_start": sub_start,
                "subscription_type":  sub_type,
                "subscription_end":   sub_end,
                "has_student_card":   0,
                "discount_percent":   discount,
            }
            ok, result = create_client(data)
            if ok:
                added += 1
            else:
                messages.append(f"Строка {row_idx} ({full_name}): {result}")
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
