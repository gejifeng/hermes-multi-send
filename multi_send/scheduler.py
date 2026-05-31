from __future__ import annotations

import logging
import threading
import time
from typing import Any

from . import config
from .delivery import send_message
from .queue import mark_stale_running_tasks_queued
from .state import public_task, read_state, update_state, utc_now

logger = logging.getLogger(__name__)


class MultiSendScheduler:
    def __init__(self) -> None:
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    def start(self) -> None:
        if not config.scheduler_enabled():
            logger.info("multi-send scheduler disabled")
            return
        if self._thread and self._thread.is_alive():
            return
        mark_stale_running_tasks_queued()
        self._thread = threading.Thread(
            target=self._run,
            name="hermes-multi-send",
            daemon=True,
        )
        self._thread.start()
        logger.info("multi-send scheduler started")

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def tick(self) -> bool:
        task = self._claim_ready_task()
        if not task:
            return False
        self._process_task(task)
        return True

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:
                logger.exception("multi-send scheduler tick failed")
            self._stop.wait(config.poll_interval_seconds())

    def _claim_ready_task(self) -> dict[str, Any] | None:
        now_epoch = time.time()
        now = utc_now()

        def _mutate(data):
            for task in data.setdefault("tasks", {}).values():
                if task.get("status") not in {"queued", "retrying"}:
                    continue
                if float(task.get("next_not_before") or 0.0) > now_epoch:
                    continue
                task["status"] = "running"
                task["updated_at"] = now
                data["updated_at"] = now
                return public_task(task)
            return None

        return update_state(_mutate)

    def _process_task(self, task: dict[str, Any]) -> None:
        idx = int(task.get("next_index") or 0)
        messages = task.get("messages") or []
        if idx >= len(messages):
            self._finish_task(task["id"], "sent")
            return

        message = messages[idx]
        delay = float(message.get("delay_seconds") or 0.0)
        if delay > 0:
            self._set_task_waiting(task["id"], time.time() + delay)
            message["delay_seconds"] = 0.0
            self._replace_message(task["id"], idx, message)
            return

        result = send_message(task.get("target") or {}, message.get("text") or "", task.get("metadata") or {})
        now = utc_now()
        if result.ok:
            message["status"] = "sent"
            message["sent_at"] = now
            message["message_id"] = result.message_id
            message["error"] = ""
            self._mark_message_sent(task["id"], idx, message)
            return

        attempts = int(message.get("attempts") or 0) + 1
        message["attempts"] = attempts
        message["error"] = result.error
        max_retries = int(task.get("max_retries") or 0)
        if result.retryable and attempts <= max_retries:
            message["status"] = "retrying"
            retry_after = max(0.0, float(task.get("retry_delay_seconds") or 0.0))
            self._set_message_retry(task["id"], idx, message, time.time() + retry_after)
            return

        message["status"] = "failed"
        self._mark_message_failed(task["id"], idx, message, result.error)

    def _set_task_waiting(self, task_id: str, not_before: float) -> None:
        now = utc_now()

        def _mutate(data):
            task = data["tasks"].get(task_id)
            if not task or task.get("status") == "canceled":
                return
            task["status"] = "queued"
            task["next_not_before"] = not_before
            task["updated_at"] = now
            data["updated_at"] = now

        update_state(_mutate)

    def _replace_message(self, task_id: str, idx: int, message: dict[str, Any]) -> None:
        now = utc_now()

        def _mutate(data):
            task = data["tasks"].get(task_id)
            if not task:
                return
            task["messages"][idx] = message
            task["updated_at"] = now
            data["updated_at"] = now

        update_state(_mutate)

    def _mark_message_sent(self, task_id: str, idx: int, message: dict[str, Any]) -> None:
        now = utc_now()

        def _mutate(data):
            task = data["tasks"].get(task_id)
            if not task or task.get("status") == "canceled":
                return
            task["messages"][idx] = message
            task["next_index"] = idx + 1
            task["updated_at"] = now
            if idx + 1 >= len(task.get("messages") or []):
                task["status"] = "sent"
            else:
                task["status"] = "queued"
                task["next_not_before"] = time.time()
            data["updated_at"] = now

        update_state(_mutate)

    def _set_message_retry(
        self,
        task_id: str,
        idx: int,
        message: dict[str, Any],
        not_before: float,
    ) -> None:
        now = utc_now()

        def _mutate(data):
            task = data["tasks"].get(task_id)
            if not task or task.get("status") == "canceled":
                return
            task["messages"][idx] = message
            task["status"] = "retrying"
            task["next_not_before"] = not_before
            task["updated_at"] = now
            data["updated_at"] = now

        update_state(_mutate)

    def _mark_message_failed(self, task_id: str, idx: int, message: dict[str, Any], error: str) -> None:
        now = utc_now()

        def _mutate(data):
            task = data["tasks"].get(task_id)
            if not task:
                return
            task["messages"][idx] = message
            task["status"] = "failed"
            task["error"] = error
            task["updated_at"] = now
            data["updated_at"] = now

        update_state(_mutate)

    def _finish_task(self, task_id: str, status: str) -> None:
        now = utc_now()

        def _mutate(data):
            task = data["tasks"].get(task_id)
            if not task:
                return
            task["status"] = status
            task["updated_at"] = now
            data["updated_at"] = now

        update_state(_mutate)


_SCHEDULER = MultiSendScheduler()


def get_scheduler() -> MultiSendScheduler:
    return _SCHEDULER
