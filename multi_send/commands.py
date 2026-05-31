from __future__ import annotations

import json
from typing import Any

from .queue import cancel_task, get_status


def cmd_multi_send_status(raw_args: str = "", **kw) -> str:
    task_id = (raw_args or "").strip() or None
    data = get_status(task_id=task_id, limit=10)
    return json.dumps(data, ensure_ascii=False, indent=2)


def cmd_multi_send_cancel(raw_args: str = "", **kw) -> str:
    task_id = (raw_args or "").strip()
    if not task_id:
        return "Usage: /multi-send-cancel <task_id>"
    data: dict[str, Any] = cancel_task(task_id)
    return json.dumps(data, ensure_ascii=False, indent=2)


def register_commands(ctx) -> None:
    ctx.register_command(
        "multi-send-status",
        cmd_multi_send_status,
        description="Show recent multi-send tasks or one task by id.",
        args_hint="[task_id]",
    )
    ctx.register_command(
        "multi-send-cancel",
        cmd_multi_send_cancel,
        description="Cancel a queued or running multi-send task.",
        args_hint="<task_id>",
    )
