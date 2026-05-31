from __future__ import annotations

import json
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(PLUGIN_ROOT))

from multi_send import config
from multi_send.queue import cancel_task, enqueue_task, get_status
from multi_send.scheduler import MultiSendScheduler
from multi_send.state import read_state


def test_enqueue_normalizes_messages(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "state_path", lambda: tmp_path / "tasks.json")
    task = enqueue_task(
        {
            "messages": ["a", {"text": "b", "delay_seconds": 2}],
            "interval_seconds": 7,
            "dry_run": True,
        }
    )
    assert task["status"] == "sent"
    assert task["messages"][0]["delay_seconds"] == 0.0
    assert task["messages"][1]["delay_seconds"] == 2.0
    assert read_state()["tasks"][task["id"]]["messages"][1]["text"] == "b"


def test_cancel_task(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "state_path", lambda: tmp_path / "tasks.json")
    task = enqueue_task({"messages": ["a", "b"], "interval_seconds": 1})
    result = cancel_task(task["id"])
    assert result["ok"] is True
    assert result["changed"] is True
    assert get_status(task["id"])["task"]["status"] == "canceled"


def test_scheduler_sends_with_fake_delivery(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "state_path", lambda: tmp_path / "tasks.json")
    sent = []

    class FakeResult:
        ok = True
        message_id = "m1"
        error = ""
        retryable = True

    def fake_send(target, text, metadata=None):
        sent.append(text)
        return FakeResult()

    monkeypatch.setattr("multi_send.scheduler.send_message", fake_send)
    task = enqueue_task({"messages": ["a"], "target": {"platform": "telegram", "chat_id": "1"}})
    scheduler = MultiSendScheduler()
    assert scheduler.tick() is True
    status = get_status(task["id"])["task"]
    assert status["status"] == "sent"
    assert sent == ["a"]


def test_tool_handlers_return_json(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "state_path", lambda: tmp_path / "tasks.json")
    from multi_send.tools import _handle_enqueue, _handle_status

    payload = json.loads(_handle_enqueue({"messages": ["hello"], "dry_run": True}))
    assert payload["ok"] is True
    status = json.loads(_handle_status({}))
    assert status["ok"] is True
