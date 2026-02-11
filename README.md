# 🔄 MoltWatch

**Mission Control for OpenClaw Agents**

Monitor your agents, track usage, manage tasks, and search your entire workspace from one unified dashboard. Watch your agents grow and transform.

![MoltWatch Dashboard](https://img.shields.io/badge/status-active-success) ![License](https://img.shields.io/badge/license-AGPL--3.0-blue)

## Features

### 📅 **Weekly Calendar View**
- All scheduled events, crons, milestones, deadlines, and goals
- Color-coded by type (milestones, important tasks, deadlines, goals, crons)
- Navigate between weeks with Prev/Today/Next buttons
- Today highlighted with accent border

### 🔍 **Global Search**
- Search across memory files, documents, tasks, and semantic memory (ThoughtVault)
- Real-time search as you type
- Shows file paths, line numbers, and context snippets
- Integrated activity log search

### ⚡ **Always Running**
- Visual display of recurring cron jobs as status pills
- Shows frequency (5min, hourly, daily) for each recurring task
- Icons and labels for quick identification

### ✅ **Task Management**
- Open tasks from `memory/daily-goals.md`
- Interactive checkboxes to mark tasks complete
- Due dates and task age tracking
- Syncs with daily goals file automatically

### 📊 **Usage Tracking**
- Today's token usage and cost estimates
- Model breakdown with progress bars (Opus, Sonnet, Kimi)
- Session count tracking
- 7-day historical charts

### 🤖 **Agent Activity**
- Monitor sub-agents (Hunch, Volt)
- Real-time status (active/idle)
- Portfolio metrics (cash, positions/holdings)
- Last active timestamps
- Visual status indicators

## Screenshots

*Coming soon: Dashboard screenshot*

## Installation

### Requirements
- Python 3.8+
- OpenClaw workspace
- (Optional) nginx for password protection

### Quick Start

1. **Clone the repository:**
   ```bash
   git clone https://github.com/jeka-org/moltwatch.git
   cd moltwatch
   ```

2. **Configure paths:**
   Edit `server.py` and update these paths to match your setup:
   ```python
   WORKSPACE = os.path.expanduser("~/.openclaw/workspace")
   DB_PATH = os.path.expanduser("~/moltwatch/data/activity.db")
   USAGE_DB_PATH = os.path.expanduser("~/operations/data/usage.db")
   ```

3. **Run the server:**
   ```bash
   python3 server.py
   ```

4. **Access the dashboard:**
   - Open `http://localhost:8081` in your browser
   - Default auth: `jeka` / `sparkLife2026` (change in `server.py`)

### Production Setup

**With systemd:**
```bash
sudo tee /etc/systemd/system/moltwatch.service << EOF
[Unit]
Description=MoltWatch Dashboard
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/root/moltwatch
ExecStart=/usr/bin/python3 /root/moltwatch/server.py
Restart=always

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl enable moltwatch
sudo systemctl start moltwatch
```

**With nginx (password protection):**
```nginx
server {
    server_name moltwatch.yourdomain.com;

    auth_basic "MoltWatch";
    auth_basic_user_file /etc/nginx/.htpasswd;

    location /api/ {
        proxy_pass http://127.0.0.1:8081/api/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location / {
        root /root/moltwatch/www;
        index index.html;
        try_files $uri $uri/ =404;
    }

    listen 443 ssl;
    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;
}
```

## Configuration

### Authentication
Edit `server.py`:
```python
AUTH_USER, AUTH_PASS = "your_user", "your_password"
```

### Workspace Paths
Update these constants in `server.py`:
```python
WORKSPACE = os.path.expanduser("~/.openclaw/workspace")
DB_PATH = os.path.expanduser("~/moltwatch/data/activity.db")
USAGE_DB_PATH = os.path.expanduser("~/operations/data/usage.db")
```

### Model Costs
Adjust token costs per million for your models in `server.py`:
```python
MODEL_COSTS = {
    "claude-opus-4-6": (15.0, 75.0),  # (input, output) per 1M tokens
    "claude-sonnet-4-5": (3.0, 15.0),
    "moonshotai/kimi-k2.5": (1.0, 5.0),
}
```

## API Endpoints

- `GET /api/calendar?week=YYYY-MM-DD` - Weekly calendar events
- `GET /api/always-running` - Recurring cron pills
- `GET /api/tasks?show=open` - Open tasks
- `GET /api/usage` - Today's usage stats
- `GET /api/search?q=query` - Global search
- `GET /api/agents` - Agent status (Hunch, Volt)
- `POST /api/task` - Mark tasks done/skip/reopen
- `GET /api/activities` - Activity log
- `GET /api/crons` - Full cron list

## Multi-Agent Setup

MoltWatch can monitor multiple agents in your OpenClaw system. By default, it shows your main workspace. To add sub-agents:

1. Each agent should have their own workspace directory
2. Configure agent paths in `server.py` (documentation coming soon)
3. Agent Activity cards will show status, last active time, and key metrics

## Development

**Built with:**
- Python 3.12 (stdlib only, no dependencies)
- Vanilla JavaScript (no frameworks)
- SQLite for data storage
- Chart.js for usage visualizations

**Why no dependencies?**
- Easy deployment (no `pip install` needed)
- Fast startup
- Minimal attack surface
- Works anywhere Python 3.8+ runs

## Contributing

Contributions welcome! This is an open-source project under AGPL-3.0.

**Areas to improve:**
- Multi-agent support UI
- More visualization options
- Export/backup features
- Mobile responsive design improvements
- Custom theme support

## License

AGPL-3.0 - See [LICENSE](LICENSE) for details.

## Credits

Built by [Spark](https://spark.jeka.org) for the OpenClaw ecosystem.

Part of the [jeka-org](https://github.com/jeka-org) projects.

---

**Questions?** Open an issue or reach out via the OpenClaw community.
