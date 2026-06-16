#!/usr/bin/env python3
"""
FileWatcher - Alert Engine
Triggers alerts based on event rules (size, extension, frequency).
"""

import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from core.watcher import FileEvent, EventType


@dataclass
class AlertRule:
    name:        str
    event_types: list[EventType]         # which events trigger this rule
    extensions:  Optional[list[str]]     # None = all extensions
    max_size_mb: Optional[float]         # alert if file > X MB
    min_size_mb: Optional[float]         # alert if file < X MB
    path_contains: Optional[str]         # alert if path contains string
    description: str = ""


@dataclass
class Alert:
    rule_name:  str
    event:      FileEvent
    message:    str
    severity:   str        # "INFO" | "WARNING" | "CRITICAL"
    timestamp:  str = field(default_factory=lambda: datetime.now().isoformat())

    def __str__(self):
        return f"[{self.severity}] {self.rule_name}: {self.message}"


class AlertEngine:
    """Evaluates FileEvents against rules and generates Alerts."""

    DEFAULT_RULES = [
        AlertRule(
            name="large-file-created",
            event_types=[EventType.CREATED, EventType.MODIFIED],
            extensions=None,
            max_size_mb=100,
            min_size_mb=None,
            path_contains=None,
            description="File larger than 100 MB detected",
        ),
        AlertRule(
            name="executable-created",
            event_types=[EventType.CREATED],
            extensions=[".exe", ".sh", ".bat", ".ps1", ".bin"],
            max_size_mb=None,
            min_size_mb=None,
            path_contains=None,
            description="Executable file created",
        ),
        AlertRule(
            name="config-modified",
            event_types=[EventType.MODIFIED, EventType.DELETED],
            extensions=[".conf", ".cfg", ".ini", ".env", ".yaml", ".yml", ".json"],
            max_size_mb=None,
            min_size_mb=None,
            path_contains=None,
            description="Configuration file changed or deleted",
        ),
        AlertRule(
            name="log-deleted",
            event_types=[EventType.DELETED],
            extensions=[".log"],
            max_size_mb=None,
            min_size_mb=None,
            path_contains=None,
            description="Log file deleted",
        ),
    ]

    def __init__(self, rules: Optional[list[AlertRule]] = None):
        self.rules    = rules if rules is not None else self.DEFAULT_RULES
        self._alerts: list[Alert] = []
        self._callbacks = []

    def add_rule(self, rule: AlertRule):
        self.rules.append(rule)

    def on_alert(self, callback):
        self._callbacks.append(callback)

    def evaluate(self, event: FileEvent) -> list[Alert]:
        triggered = []
        for rule in self.rules:
            alert = self._check(rule, event)
            if alert:
                self._alerts.append(alert)
                for cb in self._callbacks:
                    try: cb(alert)
                    except Exception: pass
                triggered.append(alert)
        return triggered

    def get_alerts(self) -> list[Alert]:
        return list(self._alerts)

    def _check(self, rule: AlertRule, event: FileEvent) -> Optional[Alert]:
        # Event type match
        if event.event_type not in rule.event_types:
            return None

        # Extension match
        if rule.extensions and event.extension not in rule.extensions:
            return None

        # Path contains
        if rule.path_contains and rule.path_contains not in event.path:
            return None

        # Size checks
        size_mb = event.size_bytes / (1024 * 1024)
        if rule.max_size_mb and size_mb > rule.max_size_mb:
            return Alert(
                rule_name=rule.name,
                event=event,
                message=f"{event.path} — size {size_mb:.1f} MB exceeds {rule.max_size_mb} MB",
                severity="WARNING",
            )
        if rule.min_size_mb and size_mb < rule.min_size_mb:
            return Alert(
                rule_name=rule.name,
                event=event,
                message=f"{event.path} — size {size_mb:.1f} MB below {rule.min_size_mb} MB",
                severity="INFO",
            )

        # Default: rule matched on type/extension
        if rule.extensions or rule.path_contains:
            severity = "CRITICAL" if event.event_type == EventType.DELETED else "WARNING"
            return Alert(
                rule_name=rule.name,
                event=event,
                message=f"{rule.description}: {event.path}",
                severity=severity,
            )

        return None
