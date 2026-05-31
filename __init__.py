"""
Hermes Multi Send plugin.

Provides a persistent background queue for proactive multi-message delivery.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

_PLUGIN_ROOT = Path(__file__).resolve().parent
if str(_PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(_PLUGIN_ROOT))

from multi_send.commands import register_commands
from multi_send.hooks import register_hooks
from multi_send.scheduler import get_scheduler
from multi_send.tools import register_tools

logger = logging.getLogger(__name__)


def register(ctx) -> None:
    register_tools(ctx)
    register_commands(ctx)
    register_hooks(ctx)
    try:
        get_scheduler().start()
    except Exception as exc:
        logger.warning("multi-send scheduler failed to start: %s", exc)
