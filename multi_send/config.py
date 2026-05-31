from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional


def hermes_home() -> Path:
    try:
        from hermes_constants import get_hermes_home

        return get_hermes_home()
    except Exception:
        return Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")).expanduser()


def state_path() -> Path:
    raw = os.getenv("HERMES_MULTI_SEND_STATE")
    if raw:
        return Path(raw).expanduser()
    return hermes_home() / "multi_send" / "tasks.json"


def scheduler_enabled() -> bool:
    raw = os.getenv("HERMES_MULTI_SEND_SCHEDULER", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def poll_interval_seconds() -> float:
    return _env_float("HERMES_MULTI_SEND_POLL_SECONDS", 1.0, minimum=0.2)


def default_interval_seconds() -> float:
    return _env_float("HERMES_MULTI_SEND_DEFAULT_INTERVAL_SECONDS", 4.0, minimum=0.0)


def default_max_retries() -> int:
    return _env_int("HERMES_MULTI_SEND_MAX_RETRIES", 2, minimum=0)


def default_retry_delay_seconds() -> float:
    return _env_float("HERMES_MULTI_SEND_RETRY_DELAY_SECONDS", 8.0, minimum=0.0)


def default_notify() -> bool:
    raw = os.getenv("HERMES_MULTI_SEND_NOTIFY", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def telegram_token() -> str:
    for key in ("HERMES_MULTI_SEND_TELEGRAM_TOKEN", "TELEGRAM_BOT_TOKEN"):
        value = _env_value(key)
        if value:
            return value
    try:
        from gateway.config import Platform, load_gateway_config

        cfg = load_gateway_config()
        plat = cfg.platforms.get(Platform.TELEGRAM)
        return str(plat.token or "") if plat else ""
    except Exception:
        return ""


def default_telegram_chat_id() -> str:
    for key in ("HERMES_MULTI_SEND_TELEGRAM_CHAT_ID", "TELEGRAM_HOME_CHANNEL"):
        value = _env_value(key)
        if value:
            return value
    try:
        from gateway.config import Platform, load_gateway_config

        home = load_gateway_config().get_home_channel(Platform.TELEGRAM)
        return str(home.chat_id or "") if home else ""
    except Exception:
        return ""


def default_telegram_thread_id() -> str:
    for key in (
        "HERMES_MULTI_SEND_TELEGRAM_THREAD_ID",
        "TELEGRAM_HOME_CHANNEL_THREAD_ID",
    ):
        value = _env_value(key)
        if value:
            return value
    try:
        from gateway.config import Platform, load_gateway_config

        home = load_gateway_config().get_home_channel(Platform.TELEGRAM)
        return str(home.thread_id or "") if home and home.thread_id else ""
    except Exception:
        return ""


def _env_value(key: str) -> str:
    if key in os.environ:
        return os.environ.get(key, "").strip()
    try:
        from hermes_cli.config import get_env_value

        return str(get_env_value(key) or "").strip()
    except Exception:
        return ""


def _env_float(key: str, default: float, *, minimum: Optional[float] = None) -> float:
    try:
        value = float(_env_value(key) or default)
    except (TypeError, ValueError):
        value = default
    if minimum is not None:
        value = max(minimum, value)
    return value


def _env_int(key: str, default: int, *, minimum: Optional[int] = None) -> int:
    try:
        value = int(_env_value(key) or default)
    except (TypeError, ValueError):
        value = default
    if minimum is not None:
        value = max(minimum, value)
    return value


def get_nested(data: dict[str, Any], *keys: str, default: Any = None) -> Any:
    cur: Any = data
    for key in keys:
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur
