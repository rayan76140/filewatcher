#!/usr/bin/env python3
"""
FileWatcher — Real-time File System Monitor
Usage:
  python filewatcher.py <path> [options]

Options:
  --recursive          Watch subdirectories (default: on)
  --no-recursive       Disable recursive watching
  --interval <s>       Poll interval in seconds (default: 1.0)
  --ext .py .conf ...  Filter by extensions
  --checksums          Enable MD5 checksum comparison
  --report html        Export HTML report on exit
  --report json        Export JSON report on exit
  --report both        Export both
  --duration <s>       Auto-stop after N seconds
  --log-level DEBUG|INFO|WARNING
"""

import argparse
import logging
import signal
import sys
import time
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

from core.watcher  import FileWatcher, FileEvent, EventType
from core.alerts   import AlertEngine, Alert
from core.exporter import export_html, export_json

# ── ANSI ──────────────────────────────────────────────────────────────────────
RESET  = "\033[0m"
BOLD   = "\033[1m"
GREEN  = "\033[32m"
YELLOW = "\033[33m"
RED    = "\033[31m"
CYAN   = "\033[36m"
BLUE   = "\033[34m"
MAGENTA= "\033[35m"

EVENT_COLORS = {
    EventType.CREATED:  GREEN,
    EventType.MODIFIED: YELLOW,
    EventType.DELETED:  RED,
}

SEVERITY_COLORS = {
    "INFO":     CYAN,
    "WARNING":  YELLOW,
    "CRITICAL": RED,
}

running = True

def setup_logging(level: str):
    os.makedirs("logs", exist_ok=True)
    log_path = f"logs/filewatcher_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
        handlers=[
            logging.FileHandler(log_path),
            logging.StreamHandler(sys.stdout),
        ]
    )
    return log_path


def on_event(event: FileEvent):
    color = EVENT_COLORS.get(event.event_type, RESET)
    size  = f"{round(event.size_bytes/1024, 1)} KB" if event.size_bytes else ""
    print(f"  {color}[{event.event_type.value:<8}]{RESET} "
          f"{event.path}  {CYAN}{size}{RESET}")


def on_alert(alert: Alert):
    color = SEVERITY_COLORS.get(alert.severity, RESET)
    print(f"\n  {BOLD}{color}⚠ ALERT [{alert.severity}]{RESET} "
          f"{alert.rule_name}: {alert.message}\n")


def print_banner(paths: list, interval: float, recursive: bool):
    print(f"\n{BOLD}{BLUE}"
          f"╔══════════════════════════════════════════════╗\n"
          f"║       FileWatcher — File System Monitor      ║\n"
          f"╚══════════════════════════════════════════════╝{RESET}")
    for p in paths:
        print(f"  Watching : {CYAN}{p}{RESET}")
    print(f"  Recursive: {'yes' if recursive else 'no'}  "
          f"Interval: {interval}s")
    print(f"  Press Ctrl+C to stop\n")
    print(f"  {'EVENT':<10} {'PATH':<50} {'SIZE'}")
    print("  " + "─" * 70)


def print_summary(events: list, alerts: list):
    created  = sum(1 for e in events if e.event_type == EventType.CREATED)
    modified = sum(1 for e in events if e.event_type == EventType.MODIFIED)
    deleted  = sum(1 for e in events if e.event_type == EventType.DELETED)
    print(f"\n{'─'*50}")
    print(f"  {BOLD}Summary{RESET}")
    print(f"  {GREEN}Created  : {created}{RESET}")
    print(f"  {YELLOW}Modified : {modified}{RESET}")
    print(f"  {RED}Deleted  : {deleted}{RESET}")
    print(f"  {CYAN}Alerts   : {len(alerts)}{RESET}")
    print(f"{'─'*50}\n")


def main():
    global running

    parser = argparse.ArgumentParser(
        description="FileWatcher — Real-time file system monitor",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument("paths", nargs="+", help="Directories or files to watch")
    parser.add_argument("--no-recursive", action="store_true")
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--ext", nargs="*", help="File extensions to watch (e.g. .py .conf)")
    parser.add_argument("--checksums", action="store_true")
    parser.add_argument("--report", choices=["html", "json", "both"])
    parser.add_argument("--duration", type=int, default=0, help="Auto-stop after N seconds")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG","INFO","WARNING","ERROR"])
    args = parser.parse_args()

    log_path = setup_logging(args.log_level)

    # Validate paths
    for p in args.paths:
        if not os.path.exists(p):
            print(f"{RED}[!] Path does not exist: {p}{RESET}")
            sys.exit(1)

    print_banner(args.paths, args.interval, not args.no_recursive)

    watcher = FileWatcher(
        paths      = args.paths,
        recursive  = not args.no_recursive,
        interval   = args.interval,
        extensions = args.ext,
        checksums  = args.checksums,
    )

    engine = AlertEngine()
    engine.on_alert(on_alert)
    watcher.on_event(on_event)
    watcher.on_event(lambda e: engine.evaluate(e))

    def stop(sig=None, frame=None):
        global running
        running = False

    signal.signal(signal.SIGINT,  stop)
    signal.signal(signal.SIGTERM, stop)

    watcher.start()
    start_time = time.time()

    try:
        while running:
            if args.duration and (time.time() - start_time) >= args.duration:
                print(f"\n{CYAN}[*] Duration reached ({args.duration}s), stopping.{RESET}")
                break
            time.sleep(0.2)
    finally:
        watcher.stop()

    events = watcher.get_events()
    alerts = engine.get_alerts()
    print_summary(events, alerts)

    if args.report:
        if args.report in ("html", "both"):
            export_html(events, alerts, args.paths)
        if args.report in ("json", "both"):
            export_json(events, alerts)

    print(f"  Log saved: {CYAN}{log_path}{RESET}\n")


if __name__ == "__main__":
    main()
