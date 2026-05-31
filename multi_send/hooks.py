from __future__ import annotations

import logging

from .scheduler import get_scheduler

logger = logging.getLogger(__name__)


def on_session_start(**kwargs) -> None:
    try:
        get_scheduler().start()
    except Exception as exc:
        logger.warning("multi-send scheduler failed on session start: %s", exc)


def register_hooks(ctx) -> None:
    ctx.register_hook("on_session_start", on_session_start)
