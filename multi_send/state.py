from __future__ import annotations

import json
import os
import tempfile
import threading
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import state_path

_LOCK = threading.RLock()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_state(path: Path | None = None) -> dict[str, Any]:
    target = path or state_path()
    with _LOCK:
        if not target.exists():
            return {"version": 1, "tasks": {}}
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            backup = target.with_suffix(target.suffix + f".broken-{int(datetime.now().timestamp())}")
            target.rename(backup)
            return {"version": 1, "tasks": {}}
        if not isinstance(data, dict):
            return {"version": 1, "tasks": {}}
        data.setdefault("version", 1)
        tasks = data.get("tasks")
        if not isinstance(tasks, dict):
            data["tasks"] = {}
        return data


def write_state(data: dict[str, Any], path: Path | None = None) -> None:
    target = path or state_path()
    with _LOCK:
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)
        fd, tmp = tempfile.mkstemp(
            dir=str(target.parent),
            prefix=target.name + ".",
            suffix=".tmp",
            text=True,
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
                fh.write("\n")
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, target)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise


def update_state(mutator, path: Path | None = None) -> Any:
    with _LOCK:
        data = read_state(path)
        result = mutator(data)
        write_state(data, path)
        return result


def public_task(task: dict[str, Any]) -> dict[str, Any]:
    redacted = deepcopy(task)
    target = redacted.get("target")
    if isinstance(target, dict) and target.get("token"):
        target["token"] = "***"
    return redacted
