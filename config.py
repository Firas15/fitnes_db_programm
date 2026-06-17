"""
config.py — Настройки приложения «Фитнес-клуб».

Прайс-лист теперь хранится в БД (таблица price_list).
Здесь остаётся только системная конфигурация и дефолтные позиции
для первого запуска.
"""

import configparser
import sys
from pathlib import Path

# ── путь к config.ini ─────────────────────────────────────────────────────────

def _app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    else:
        return Path(__file__).parent


CONFIG_PATH = _app_dir() / "config.ini"


def get_app_dir() -> Path:
    return _app_dir()


# ── значения по умолчанию ─────────────────────────────────────────────────────

DEFAULTS = {
    "database": {
        "path": str(_app_dir() / "data" / "fitness.db"),
    },
    "app": {
        "configured": "false",
    },
}

# ── порог «скоро закончится» (в днях) ────────────────────────────────────────
EXPIRY_WARNING_DAYS = 7

# ── дефолтный прайс-лист для первого запуска ─────────────────────────────────
# Формат: (название, цена, duration_months)
# duration_months = 0 → разовая услуга (дата окончания не устанавливается)
DEFAULT_PRICE_LIST = [
    # ── абонементы ────────────────────────────────────────────────────────────
    ("Безлимитный на 1 месяц",                    2700,   1),
    ("Безлимитный на 3 месяца",                   7000,   3),
    ("Студенческий на 1 месяц",                   2400,   1),
    ("Студенческий на 3 месяца",                  6000,   3),
    ("Безлимитный на 6 месяцев",                  12000,  6),
    # ── абонементы с тренером (срок 1 мес) ───────────────────────────────────
    ("Абонемент на 1 мес + 8 занятий с тренером", 11000,  1),
    ("Абонемент на 1 мес + 10 занятий с тренером",13000,  1),
    # ── разовые услуги (duration_months=0) ───────────────────────────────────
    ("Разовое посещение",                         1000,   0),
    ("Тренировка в мини-группе (2–5 чел.)",       1500,   0),
    ("Персональная тренировка",                   2000,   0),
    ("Персональная тренировка с программой",      3000,   0),
]

# Совместимость: эти переменные больше не используются для логики,
# но могут импортироваться старым кодом
STUDENT_DISCOUNT_PERCENT = 10   # скидка по умолчанию (оставлена для платёжной формы)


# ── чтение config.ini ────────────────────────────────────────────────────────

def load() -> configparser.ConfigParser:
    cfg = configparser.ConfigParser()
    for section, values in DEFAULTS.items():
        cfg[section] = values
    cfg.read(str(CONFIG_PATH), encoding="utf-8")
    return cfg


def get_db_path() -> Path:
    cfg = load()
    raw = cfg.get("database", "path", fallback="").strip()
    if not raw:
        raw = DEFAULTS["database"]["path"]
    p = Path(raw)
    if not p.is_absolute():
        p = _app_dir() / p
    return p


def is_configured() -> bool:
    cfg = load()
    return cfg.get("app", "configured", fallback="false").lower() == "true"


def save(cfg: configparser.ConfigParser):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(str(CONFIG_PATH), "w", encoding="utf-8") as f:
        cfg.write(f)


def mark_configured():
    cfg = load()
    cfg["app"]["configured"] = "true"
    save(cfg)
