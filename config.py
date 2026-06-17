"""
config.py — Настройки приложения «Фитнес-клуб».

config.ini создаётся рядом с main.py.
Содержит путь к БД.

Структура config.ini:
    [database]
    path = data/fitness.db

    [app]
    configured = false
"""

import configparser
import os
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


# ── стоимость абонементов (легко изменить) ────────────────────────────────────

SUBSCRIPTION_PRICES = {
    "1 месяц":   2000,
    "3 месяца":  5000,
    "6 месяцев": 9000,
    "12 месяцев": 15000,
}

SUBSCRIPTION_MONTHS = {
    "1 месяц":    1,
    "3 месяца":   3,
    "6 месяцев":  6,
    "12 месяцев": 12,
}

# Скидка по студенческому билету (в процентах)
STUDENT_DISCOUNT_PERCENT = 10

# Порог «скоро закончится» (в днях)
EXPIRY_WARNING_DAYS = 7


# ── чтение ────────────────────────────────────────────────────────────────────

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


# ── запись ────────────────────────────────────────────────────────────────────

def save(cfg: configparser.ConfigParser):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(str(CONFIG_PATH), "w", encoding="utf-8") as f:
        cfg.write(f)


def save_db_path(new_path: str):
    cfg = load()
    cfg["database"]["path"] = new_path.strip()
    cfg["app"]["configured"] = "true"
    save(cfg)


def mark_configured():
    cfg = load()
    cfg["app"]["configured"] = "true"
    save(cfg)
