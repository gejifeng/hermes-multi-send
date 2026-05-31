from __future__ import annotations

import json
import logging
from typing import Any

from .queue import cancel_task, enqueue_task, get_status

logger = logging.getLogger(__name__)

try:
    from tools.registry import tool_error, tool_result  # type: ignore
except ImportError:

    def tool_result(data=None, **kwargs) -> str:
        payload = {"ok": True}
        if data is not None:
            payload["data"] = data
        payload.update(kwargs)
        return json.dumps(payload, ensure_ascii=False)

    def tool_error(message, **extra) -> str:
        payload = {"ok": False, "error": str(message)}
        payload.update(extra)
        return json.dumps(payload, ensure_ascii=False)


MULTI_SEND_ENQUEUE_SCHEMA = {
    "name": "multi_send_enqueue",
    "description": (
        "Queue multiple proactive messages for background delivery with human-like delays. "
        "Use only when the user explicitly wants staged/proactive follow-up messages, "
        "or when an active skill instructs you to split a reply into a timed message sequence."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "messages": {
                "type": "array",
                "description": (
                    "Messages to send. Each item can be a string or an object "
                    "with text/content and optional delay_seconds before that item."
                ),
                "items": {
                    "oneOf": [
                        {"type": "string"},
                        {
                            "type": "object",
                            "properties": {
                                "text": {"type": "string"},
                                "content": {"type": "string"},
                                "delay_seconds": {"type": "number"},
                            },
                        },
                    ]
                },
            },
            "target": {
                "type": "object",
                "description": (
                    "Delivery target. Defaults to Telegram home channel. "
                    "Fields: platform='telegram', chat_id, thread_id, notify."
                ),
                "properties": {
                    "platform": {"type": "string", "enum": ["telegram"]},
                    "chat_id": {"type": "string"},
                    "thread_id": {"type": "string"},
                    "direct_messages_topic_id": {"type": "string"},
                    "notify": {"type": "boolean"},
                },
            },
            "interval_seconds": {
                "type": "number",
                "description": "Default delay before each message after the first. Default from HERMES_MULTI_SEND_DEFAULT_INTERVAL_SECONDS or 4.",
            },
            "start_delay_seconds": {
                "type": "number",
                "description": "Delay before the first message.",
            },
            "max_retries": {"type": "integer"},
            "retry_delay_seconds": {"type": "number"},
            "metadata": {"type": "object"},
            "dry_run": {
                "type": "boolean",
                "description": "Validate and persist as dry_run without sending.",
            },
        },
        "required": ["messages"],
    },
}

MULTI_SEND_STATUS_SCHEMA = {
    "name": "multi_send_status",
    "description": "Inspect one multi-send task or list recent tasks.",
    "parameters": {
        "type": "object",
        "properties": {
            "task_id": {"type": "string"},
            "limit": {"type": "integer"},
        },
    },
}

MULTI_SEND_CANCEL_SCHEMA = {
    "name": "multi_send_cancel",
    "description": "Cancel a queued or running multi-send task.",
    "parameters": {
        "type": "object",
        "properties": {"task_id": {"type": "string"}},
        "required": ["task_id"],
    },
}


def _handle_enqueue(args: dict[str, Any], **kw) -> str:
    try:
        task = enqueue_task(args or {})
    except Exception as exc:
        return tool_error(str(exc))
    return tool_result({"ok": True, "task": task})


def _handle_status(args: dict[str, Any], **kw) -> str:
    args = args or {}
    task_id = str(args.get("task_id") or "").strip() or None
    try:
        limit = int(args.get("limit") or 10)
    except (TypeError, ValueError):
        limit = 10
    return tool_result(get_status(task_id=task_id, limit=limit))


def _handle_cancel(args: dict[str, Any], **kw) -> str:
    task_id = str((args or {}).get("task_id") or "").strip()
    if not task_id:
        return tool_error("task_id is required")
    return tool_result(cancel_task(task_id))


_TOOLS = (
    ("multi_send_enqueue", MULTI_SEND_ENQUEUE_SCHEMA, _handle_enqueue),
    ("multi_send_status", MULTI_SEND_STATUS_SCHEMA, _handle_status),
    ("multi_send_cancel", MULTI_SEND_CANCEL_SCHEMA, _handle_cancel),
)


def register_tools(ctx) -> None:
    for name, schema, handler in _TOOLS:
        try:
            ctx.register_tool(
                name=name,
                toolset="multi_send",
                schema=schema,
                handler=handler,
                emoji="📨",
            )
        except Exception as exc:
            logger.warning("failed to register tool %s: %s", name, exc)
