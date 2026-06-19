"""Multi-channel Notification Service — in-app, email, webhook"""
from __future__ import annotations

import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any
from collections import defaultdict

import httpx

logger = logging.getLogger(__name__)


class NotificationChannel(str, Enum):
    IN_APP = "in_app"
    EMAIL = "email"
    WEBHOOK = "webhook"


class NotificationLevel(str, Enum):
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class Notification:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    channel: str = NotificationChannel.IN_APP
    level: str = NotificationLevel.INFO
    event_type: str = ""
    title: str = ""
    message: str = ""
    data: dict | None = None
    read: bool = False
    created_at: float = field(default_factory=time.time)


@dataclass
class NotificationRule:
    event_type: str
    channels: list[str] = field(default_factory=lambda: [NotificationChannel.IN_APP])
    level: str = NotificationLevel.INFO
    enabled: bool = True
    cooldown_seconds: int = 60  # Minimum interval between same-type notifications
    quiet_hours_start: str | None = None  # "22:00"
    quiet_hours_end: str | None = None    # "08:00"


# Default notification rules
DEFAULT_RULES: list[NotificationRule] = [
    NotificationRule("strategy.signal", [NotificationChannel.IN_APP], NotificationLevel.INFO),
    NotificationRule("order.filled", [NotificationChannel.IN_APP], NotificationLevel.SUCCESS),
    NotificationRule("order.rejected", [NotificationChannel.IN_APP], NotificationLevel.WARNING),
    NotificationRule("risk.triggered", [NotificationChannel.IN_APP, NotificationChannel.WEBHOOK], NotificationLevel.WARNING, cooldown_seconds=30),
    NotificationRule("circuit_breaker.triggered", [NotificationChannel.IN_APP, NotificationChannel.WEBHOOK], NotificationLevel.ERROR, cooldown_seconds=0),
    NotificationRule("circuit_breaker.resolved", [NotificationChannel.IN_APP], NotificationLevel.INFO),
    NotificationRule("system.error", [NotificationChannel.IN_APP, NotificationChannel.WEBHOOK], NotificationLevel.ERROR, cooldown_seconds=60),
    NotificationRule("daily_report", [NotificationChannel.IN_APP], NotificationLevel.INFO, cooldown_seconds=3600),
    NotificationRule("live_guard.enabled", [NotificationChannel.IN_APP, NotificationChannel.WEBHOOK], NotificationLevel.WARNING),
    NotificationRule("live_guard.disabled", [NotificationChannel.IN_APP], NotificationLevel.INFO),
]


class NotificationService:
    """Centralized multi-channel notification service."""

    def __init__(self) -> None:
        self._notifications: list[Notification] = []
        self._rules: dict[str, NotificationRule] = {r.event_type: r for r in DEFAULT_RULES}
        self._last_sent: dict[str, float] = {}  # event_type -> last_sent_timestamp
        self._webhook_url: str | None = os.getenv("NOTIFICATION_WEBHOOK_URL")
        self._smtp_config: dict | None = None
        self._max_notifications = 500

        # Try loading SMTP config from env
        smtp_host = os.getenv("SMTP_HOST")
        if smtp_host:
            self._smtp_config = {
                "host": smtp_host,
                "port": int(os.getenv("SMTP_PORT", "587")),
                "user": os.getenv("SMTP_USER", ""),
                "password": os.getenv("SMTP_PASSWORD", ""),
                "from_addr": os.getenv("SMTP_FROM", "noreply@xuanjing.trade"),
                "to_addrs": os.getenv("SMTP_TO", "").split(","),
            }

    def notify(
        self,
        event_type: str,
        title: str,
        message: str,
        level: str = NotificationLevel.INFO,
        data: dict | None = None,
    ) -> list[Notification]:
        """Send a notification through configured channels."""
        rule = self._rules.get(event_type)
        if not rule or not rule.enabled:
            return []

        # Check cooldown
        now = time.time()
        last = self._last_sent.get(event_type, 0)
        if now - last < rule.cooldown_seconds:
            return []

        self._last_sent[event_type] = now

        sent = []
        for channel in rule.channels:
            notif = Notification(
                channel=channel,
                level=level or rule.level,
                event_type=event_type,
                title=title,
                message=message,
                data=data,
            )

            if channel == NotificationChannel.IN_APP:
                self._add_in_app(notif)
                sent.append(notif)
            elif channel == NotificationChannel.WEBHOOK:
                self._send_webhook(notif)
                sent.append(notif)
            elif channel == NotificationChannel.EMAIL:
                self._send_email(notif)
                sent.append(notif)

        return sent

    def _add_in_app(self, notif: Notification) -> None:
        """Add an in-app notification."""
        self._notifications.append(notif)
        # Trim old notifications
        if len(self._notifications) > self._max_notifications:
            self._notifications = self._notifications[-self._max_notifications:]

    def _send_webhook(self, notif: Notification) -> None:
        """Send notification via webhook (DingTalk/Feishu/WeCom compatible)."""
        if not self._webhook_url:
            return

        try:
            payload = {
                "msgtype": "markdown",
                "markdown": {
                    "title": f"[玄鲸] {notif.title}",
                    "text": f"### {notif.title}\n\n{notif.message}\n\n级别: {notif.level} | 时间: {time.strftime('%Y-%m-%d %H:%M:%S')}",
                },
            }
            with httpx.Client(timeout=5) as client:
                client.post(self._webhook_url, json=payload)
        except Exception as e:
            logger.error(f"Webhook notification failed: {e}")

    def _send_email(self, notif: Notification) -> None:
        """Send notification via email (placeholder - would use aiosmtplib)."""
        if not self._smtp_config:
            return
        # Email sending is a placeholder - in production use aiosmtplib or celery task
        logger.info(f"Email notification: [{notif.level}] {notif.title} - {notif.message}")

    def get_notifications(
        self,
        unread_only: bool = False,
        level: str | None = None,
        event_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict:
        """Get in-app notifications."""
        items = self._notifications

        if unread_only:
            items = [n for n in items if not n.read]
        if level:
            items = [n for n in items if n.level == level]
        if event_type:
            items = [n for n in items if n.event_type == event_type]

        total = len(items)
        items = items[offset:offset + limit]

        return {
            "data": [asdict(n) for n in items],
            "total": total,
            "unread_count": sum(1 for n in self._notifications if not n.read),
        }

    def mark_read(self, notification_id: str | None = None) -> int:
        """Mark notifications as read. If id is None, mark all."""
        count = 0
        for n in self._notifications:
            if notification_id is None or n.id == notification_id:
                if not n.read:
                    n.read = True
                    count += 1
        return count

    def get_rules(self) -> list[dict]:
        """Get all notification rules."""
        return [
            {
                "event_type": r.event_type,
                "channels": r.channels,
                "level": r.level,
                "enabled": r.enabled,
                "cooldown_seconds": r.cooldown_seconds,
            }
            for r in self._rules.values()
        ]

    def update_rule(self, event_type: str, updates: dict) -> bool:
        """Update a notification rule."""
        rule = self._rules.get(event_type)
        if not rule:
            return False
        for key, value in updates.items():
            if hasattr(rule, key):
                setattr(rule, key, value)
        return True

    def clear_all(self) -> int:
        """Clear all notifications."""
        count = len(self._notifications)
        self._notifications.clear()
        return count

    def get_stats(self) -> dict:
        """Get notification statistics."""
        level_counts = defaultdict(int)
        for n in self._notifications:
            level_counts[n.level] += 1
        return {
            "total": len(self._notifications),
            "unread": sum(1 for n in self._notifications if not n.read),
            "by_level": dict(level_counts),
            "rules_count": len(self._rules),
        }


# Singleton
_notification_service: NotificationService | None = None


def get_notification_service() -> NotificationService:
    global _notification_service
    if _notification_service is None:
        _notification_service = NotificationService()
    return _notification_service
