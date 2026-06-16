#!/usr/bin/env python3
"""
FileWatcher - Report Exporter
Exports events and alerts to HTML and JSON formats.
"""

import json
import os
from datetime import datetime
from dataclasses import asdict
from core.watcher import FileEvent, EventType
from core.alerts import Alert


def _ts() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def export_json(events: list[FileEvent], alerts: list[Alert],
                output_dir: str = "reports") -> str:
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, f"report_{_ts()}.json")

    data = {
        "generated_at": datetime.now().isoformat(),
        "summary": {
            "total_events": len(events),
            "created":  sum(1 for e in events if e.event_type == EventType.CREATED),
            "modified": sum(1 for e in events if e.event_type == EventType.MODIFIED),
            "deleted":  sum(1 for e in events if e.event_type == EventType.DELETED),
            "total_alerts": len(alerts),
        },
        "events": [
            {
                "type":      e.event_type.value,
                "path":      e.path,
                "size":      e.size_bytes,
                "checksum":  e.checksum,
                "extension": e.extension,
                "timestamp": e.timestamp,
                "is_dir":    e.is_dir,
            } for e in events
        ],
        "alerts": [
            {
                "rule":      a.rule_name,
                "severity":  a.severity,
                "message":   a.message,
                "timestamp": a.timestamp,
            } for a in alerts
        ],
    }

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)

    print(f"[+] JSON report: {path}")
    return path


def export_html(events: list[FileEvent], alerts: list[Alert],
                watched_paths: list[str], output_dir: str = "reports") -> str:
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, f"report_{_ts()}.html")

    created  = [e for e in events if e.event_type == EventType.CREATED]
    modified = [e for e in events if e.event_type == EventType.MODIFIED]
    deleted  = [e for e in events if e.event_type == EventType.DELETED]

    def badge(sev):
        colors = {"CRITICAL": ("#fee2e2","#dc2626"),
                  "WARNING":  ("#fef9c3","#d97706"),
                  "INFO":     ("#dbeafe","#2563eb")}
        bg, fg = colors.get(sev, ("#f3f4f6","#6b7280"))
        return f'<span style="background:{bg};color:{fg};padding:2px 10px;border-radius:20px;font-size:11px;font-weight:bold">{sev}</span>'

    def event_badge(t):
        colors = {"CREATED":("#dcfce7","#16a34a"),
                  "MODIFIED":("#fef9c3","#d97706"),
                  "DELETED":("#fee2e2","#dc2626")}
        bg, fg = colors.get(t, ("#f3f4f6","#6b7280"))
        return f'<span style="background:{bg};color:{fg};padding:2px 10px;border-radius:20px;font-size:11px;font-weight:bold">{t}</span>'

    alert_rows = "".join(
        f"<tr><td>{badge(a.severity)}</td><td>{a.rule_name}</td>"
        f"<td>{a.message}</td><td style='font-size:12px'>{a.timestamp}</td></tr>"
        for a in alerts
    ) or "<tr><td colspan='4' style='color:#6b7280;font-style:italic'>No alerts</td></tr>"

    event_rows = "".join(
        f"<tr><td>{event_badge(e.event_type.value)}</td>"
        f"<td style='font-size:12px;word-break:break-all'>{e.path}</td>"
        f"<td>{round(e.size_bytes/1024,1)} KB</td>"
        f"<td>{e.extension or '—'}</td>"
        f"<td style='font-size:12px'>{e.timestamp}</td></tr>"
        for e in events
    ) or "<tr><td colspan='5' style='color:#6b7280;font-style:italic'>No events recorded</td></tr>"

    watched_list = "".join(f"<li><code>{p}</code></li>" for p in watched_paths)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>FileWatcher Report — {datetime.now().strftime('%Y-%m-%d %H:%M')}</title>
<style>
  *,*::before,*::after{{box-sizing:border-box;margin:0;padding:0}}
  body{{font-family:Arial,sans-serif;background:#f4f7fa;color:#1a1a2e;font-size:14px}}
  header{{background:#1F3864;color:#fff;padding:20px 32px}}
  header h1{{font-size:20px}} header p{{font-size:13px;opacity:.75;margin-top:4px}}
  .container{{max-width:1100px;margin:0 auto;padding:28px 20px}}
  h2{{font-size:16px;color:#1F3864;margin:28px 0 12px;border-bottom:2px solid #D5E8F0;padding-bottom:6px}}
  .cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:14px;margin-bottom:24px}}
  .card{{background:#fff;border-radius:8px;padding:18px;text-align:center;box-shadow:0 1px 4px rgba(0,0,0,.08);border-top:4px solid #2E75B6}}
  .card.green{{border-color:#16a34a}}.card.red{{border-color:#dc2626}}.card.yellow{{border-color:#d97706}}
  .card-val{{font-size:30px;font-weight:bold}}.card-lbl{{font-size:11px;color:#6b7280;text-transform:uppercase;margin-top:4px}}
  table{{width:100%;border-collapse:collapse;background:#fff;border-radius:8px;box-shadow:0 1px 4px rgba(0,0,0,.08);overflow:hidden;margin-bottom:24px}}
  th{{background:#1F3864;color:#fff;padding:9px 14px;text-align:left;font-size:12px;text-transform:uppercase}}
  td{{padding:8px 14px;border-bottom:1px solid #e5e7eb}}
  tr:last-child td{{border-bottom:none}} tbody tr:hover{{background:#f0f7ff}}
  ul{{padding-left:20px;margin-bottom:16px}} li{{margin-bottom:4px}}
  code{{background:#f3f4f6;padding:2px 6px;border-radius:4px;font-size:12px}}
  footer{{text-align:center;color:#9ca3af;font-size:12px;padding:24px}}
</style>
</head>
<body>
<header>
  <h1>FileWatcher — Report</h1>
  <p>Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} &nbsp;|&nbsp; Events: {len(events)} &nbsp;|&nbsp; Alerts: {len(alerts)}</p>
</header>
<div class="container">

  <h2>Summary</h2>
  <div class="cards">
    <div class="card green"><div class="card-val">{len(created)}</div><div class="card-lbl">Created</div></div>
    <div class="card yellow"><div class="card-val">{len(modified)}</div><div class="card-lbl">Modified</div></div>
    <div class="card red"><div class="card-val">{len(deleted)}</div><div class="card-lbl">Deleted</div></div>
    <div class="card {'red' if alerts else 'green'}"><div class="card-val">{len(alerts)}</div><div class="card-lbl">Alerts</div></div>
  </div>

  <h2>Watched Paths</h2>
  <ul>{watched_list}</ul>

  <h2>Alerts</h2>
  <table>
    <thead><tr><th>Severity</th><th>Rule</th><th>Message</th><th>Time</th></tr></thead>
    <tbody>{alert_rows}</tbody>
  </table>

  <h2>All Events ({len(events)})</h2>
  <table>
    <thead><tr><th>Type</th><th>Path</th><th>Size</th><th>Extension</th><th>Time</th></tr></thead>
    <tbody>{event_rows}</tbody>
  </table>

</div>
<footer>FileWatcher &copy; {datetime.now().year} — Rayan, BUT R&T IUT de Rouen</footer>
</body>
</html>"""

    with open(path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"[+] HTML report: {path}")
    return path
