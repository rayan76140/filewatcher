# FileWatcher — Python File System Monitor

A real-time file system monitoring tool in pure Python (stdlib only).  
Watches directories for file creation, modification, and deletion — with alert rules, colored terminal output, and HTML/JSON report export.

---

## Features

- **Real-time monitoring** — polling-based, no inotify dependency (cross-platform)
- **Recursive watching** — monitors all subdirectories
- **Extension filtering** — watch only `.py`, `.conf`, `.log`, etc.
- **MD5 checksum verification** — detect file modifications by content, not just mtime
- **Alert engine** — built-in rules (large files, executables, config changes, log deletion)
- **Custom alert rules** — define your own with extension, size, path filters
- **Colored terminal output** — ANSI colors per event type
- **HTML report** — styled report with summary, alerts, and all events
- **JSON report** — machine-readable export
- **Auto-stop** — watch for N seconds then export report automatically
- **Log file** — timestamped log saved to `logs/`

---

## Architecture

```
filewatcher/
├── filewatcher.py       # CLI entry point
├── core/
│   ├── watcher.py       # FileWatcher engine (polling, events, snapshots)
│   ├── alerts.py        # AlertEngine with configurable rules
│   └── exporter.py      # HTML + JSON report export
├── reports/             # Generated reports (auto-created)
└── logs/                # Log files (auto-created)
```

---

## Usage

```bash
# Watch current directory
python filewatcher.py .

# Watch a specific directory
python filewatcher.py /etc /var/log

# Filter by extension
python filewatcher.py /etc --ext .conf .ini .yaml

# Enable checksum-based change detection
python filewatcher.py /var/www --checksums

# Export HTML report on exit
python filewatcher.py . --report html

# Auto-stop after 60 seconds and export both reports
python filewatcher.py . --duration 60 --report both

# Non-recursive + custom interval
python filewatcher.py /tmp --no-recursive --interval 0.5

# Debug logging
python filewatcher.py . --log-level DEBUG
```

---

## Built-in Alert Rules

| Rule | Trigger | Severity |
|------|---------|----------|
| `large-file-created` | File > 100 MB created or modified | WARNING |
| `executable-created` | `.exe`, `.sh`, `.bat`, `.ps1` created | WARNING |
| `config-modified` | `.conf`, `.yaml`, `.json`, `.env` modified or deleted | WARNING |
| `log-deleted` | `.log` file deleted | CRITICAL |

---

## Event types

| Type | Color | Description |
|------|-------|-------------|
| CREATED | 🟢 Green | New file or directory |
| MODIFIED | 🟡 Yellow | File content or metadata changed |
| DELETED | 🔴 Red | File or directory removed |

---

## Requirements

- Python 3.10+
- No external dependencies (pure stdlib)

---

## Skills demonstrated (BUT R&T)

- File system concepts (inodes, mtime, permissions)
- Python OOP (classes, dataclasses, enums)
- Multi-threading (`threading.Thread`, `threading.Event`, locks)
- MD5 hashing for integrity checking
- Observer/callback design pattern
- Signal handling (`SIGINT`, `SIGTERM`)
- HTML report generation
- JSON export
- CLI with `argparse`

---

## Author

Rayan — BUT Réseaux & Télécommunications, IUT de Rouen
