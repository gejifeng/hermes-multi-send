from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from . import config

logger = logging.getLogger(__name__)


@dataclass
class DeliveryResult:
    ok: bool
    message_id: str | None = None
    error: str = ""
    retryable: bool = True
    raw: dict[str, Any] | None = None


def send_message(target: dict[str, Any], text: str, metadata: dict[str, Any] | None = None) -> DeliveryResult:
    platform = str(target.get("platform") or "telegram").lower()
    if platform != "telegram":
        return DeliveryResult(
            ok=False,
            error=f"unsupported platform: {platform}",
            retryable=False,
        )
    return send_telegram_message(target, text, metadata=metadata)


def send_telegram_message(
    target: dict[str, Any],
    text: str,
    metadata: dict[str, Any] | None = None,
) -> DeliveryResult:
    token = str(target.get("token") or "").strip() or config.telegram_token()
    chat_id = str(target.get("chat_id") or "").strip() or config.default_telegram_chat_id()
    thread_id = str(target.get("thread_id") or "").strip() or config.default_telegram_thread_id()
    direct_topic_id = str(target.get("direct_messages_topic_id") or "").strip()
    if not token:
        return DeliveryResult(ok=False, error="missing Telegram bot token", retryable=False)
    if not chat_id:
        return DeliveryResult(ok=False, error="missing Telegram chat_id", retryable=False)

    payload: dict[str, Any] = {
        "chat_id": chat_id,
        "text": text,
        "disable_notification": not bool(target.get("notify", config.default_notify())),
    }
    if thread_id and thread_id != "1":
        try:
            payload["message_thread_id"] = int(thread_id)
        except ValueError:
            payload["message_thread_id"] = thread_id
    if direct_topic_id:
        try:
            payload["direct_messages_topic_id"] = int(direct_topic_id)
        except ValueError:
            payload["direct_messages_topic_id"] = direct_topic_id
    if metadata:
        reply_to = metadata.get("telegram_reply_to_message_id") or metadata.get("reply_to_message_id")
        if reply_to:
            try:
                payload["reply_to_message_id"] = int(reply_to)
            except ValueError:
                payload["reply_to_message_id"] = reply_to

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode("utf-8", errors="replace")
        retryable = exc.code == 429 or 500 <= exc.code < 600
        logger.warning("Telegram send failed HTTP %s: %s", exc.code, body_text)
        return DeliveryResult(
            ok=False,
            error=f"telegram HTTP {exc.code}: {body_text}",
            retryable=retryable,
        )
    except Exception as exc:
        logger.warning("Telegram send failed: %s", exc)
        return DeliveryResult(ok=False, error=str(exc), retryable=True)

    if not data.get("ok"):
        description = str(data.get("description") or data)
        return DeliveryResult(
            ok=False,
            error=description,
            retryable=_telegram_error_retryable(description),
            raw=data,
        )

    result = data.get("result") if isinstance(data.get("result"), dict) else {}
    message_id = result.get("message_id")
    return DeliveryResult(
        ok=True,
        message_id=str(message_id) if message_id is not None else None,
        raw=data,
    )


def _telegram_error_retryable(text: str) -> bool:
    lowered = text.lower()
    if "retry after" in lowered or "too many requests" in lowered:
        return True
    if "not found" in lowered or "chat not found" in lowered or "forbidden" in lowered:
        return False
    if "bad request" in lowered:
        return False
    return True
