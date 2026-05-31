from __future__ import annotations

import time
import uuid
from copy import deepcopy
from typing import Any

from . import config
from .state import public_task, read_state, update_state, utc_now

TERMINAL_STATUSES = {"sent", "failed", "canceled"}


def enqueue_task(args: dict[str, Any]) -> dict[str, Any]:
    messages = _normalize_messages(
        args.get("messages"),
        default_interval=_float_arg(args, "interval_seconds", config.default_interval_seconds()),
    )
    target = _normalize_target(args)
    task_id = str(args.get("task_id") or f"ms_{uuid.uuid4().hex[:12]}")
    now = utc_now()
    start_delay = max(0.0, _float_arg(args, "start_delay_seconds", 0.0))
    dry_run = bool(args.get("dry_run", False))
    task = {
        "id": task_id,
        "status": "sent" if dry_run else "queued",
        "created_at": now,
        "updated_at": now,
        "next_not_before": time.time() + start_delay,
        "target": target,
        "metadata": args.get("metadata") if isinstance(args.get("metadata"), dict) else {},
        "messages": messages,
        "next_index": 0 if not dry_run else len(messages),
        "max_retries": _int_arg(args, "max_retries", config.default_max_retries()),
        "retry_delay_seconds": _float_arg(
            args,
            "retry_delay_seconds",
            config.default_retry_delay_seconds(),
        ),
        "source": _normalize_source(args),
    }
    if dry_run:
        for message in task["messages"]:
            message["status"] = "dry_run"

    def _mutate(data):
        tasks = data.setdefault("tasks", {})
        if task_id in tasks:
            raise ValueError(f"task_id already exists: {task_id}")
        tasks[task_id] = task
        data["updated_at"] = now
        return public_task(task)

    return update_state(_mutate)


def get_status(task_id: str | None = None, limit: int = 10) -> dict[str, Any]:
    data = read_state()
    tasks = data.get("tasks", {})
    if task_id:
        task = tasks.get(task_id)
        if not task:
            return {"ok": False, "error": f"task not found: {task_id}"}
        return {"ok": True, "task": public_task(task)}
    ordered = sorted(
        (public_task(task) for task in tasks.values()),
        key=lambda item: str(item.get("created_at") or ""),
        reverse=True,
    )
    return {"ok": True, "tasks": ordered[: max(1, limit)]}


def cancel_task(task_id: str) -> dict[str, Any]:
    now = utc_now()

    def _mutate(data):
        task = data.setdefault("tasks", {}).get(task_id)
        if not task:
            return {"ok": False, "error": f"task not found: {task_id}"}
        if task.get("status") in TERMINAL_STATUSES:
            return {"ok": True, "task": public_task(task), "changed": False}
        task["status"] = "canceled"
        task["updated_at"] = now
        for idx in range(int(task.get("next_index") or 0), len(task.get("messages") or [])):
            message = task["messages"][idx]
            if message.get("status") in {"pending", "retrying"}:
                message["status"] = "canceled"
        data["updated_at"] = now
        return {"ok": True, "task": public_task(task), "changed": True}

    return update_state(_mutate)


def mark_stale_running_tasks_queued() -> None:
    now = utc_now()

    def _mutate(data):
        changed = False
        for task in data.setdefault("tasks", {}).values():
            if task.get("status") == "running":
                task["status"] = "queued"
                task["updated_at"] = now
                changed = True
        if changed:
            data["updated_at"] = now

    update_state(_mutate)


def _normalize_messages(raw: Any, *, default_interval: float) -> list[dict[str, Any]]:
    if not isinstance(raw, list) or not raw:
        raise ValueError("messages must be a non-empty array")
    messages: list[dict[str, Any]] = []
    for index, item in enumerate(raw):
        if isinstance(item, str):
            text = item.strip()
            delay = 0.0 if index == 0 else default_interval
        elif isinstance(item, dict):
            text = str(item.get("text") or item.get("content") or "").strip()
            delay = _coerce_float(
                item.get("delay_seconds"),
                0.0 if index == 0 else default_interval,
            )
        else:
            raise ValueError(f"messages[{index}] must be a string or object")
        if not text:
            raise ValueError(f"messages[{index}] text must not be empty")
        messages.append(
            {
                "index": index,
                "text": text,
                "delay_seconds": max(0.0, delay),
                "status": "pending",
                "attempts": 0,
                "sent_at": None,
                "message_id": None,
                "error": "",
            }
        )
    return messages


def _normalize_target(args: dict[str, Any]) -> dict[str, Any]:
    raw = args.get("target")
    if raw is None:
        raw = {}
    if isinstance(raw, str):
        raw = {"platform": raw}
    if not isinstance(raw, dict):
        raise ValueError("target must be an object or platform string")
    target = deepcopy(raw)
    target["platform"] = str(target.get("platform") or args.get("platform") or "telegram").lower()
    for key in ("chat_id", "thread_id", "direct_messages_topic_id"):
        if key in args and key not in target:
            target[key] = args[key]
    if "notify" not in target:
        target["notify"] = config.default_notify()
    return target


def _normalize_source(args: dict[str, Any]) -> dict[str, Any]:
    source = args.get("source")
    if isinstance(source, dict):
        return source
    return {}


def _float_arg(args: dict[str, Any], key: str, default: float) -> float:
    return _coerce_float(args.get(key), default)


def _int_arg(args: dict[str, Any], key: str, default: int) -> int:
    try:
        return int(args.get(key, default))
    except (TypeError, ValueError):
        return default


def _coerce_float(value: Any, default: float) -> float:
    try:
        return float(default if value is None else value)
    except (TypeError, ValueError):
        return default
