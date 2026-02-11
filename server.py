#!/usr/bin/env python3
"""MoltWatch Dashboard v2 — stdlib-only server for OpenClaw agents."""

import base64, json, os, sqlite3, subprocess, glob, re, time, threading
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timezone, timedelta

PST = timezone(timedelta(hours=-8))

DB_PATH = os.path.expanduser("~/mission-control/data/activity.db")
USAGE_DB_PATH = os.path.expanduser("~/operations/data/usage.db")
WWW_DIR = os.path.expanduser("~/mission-control/www")
WORKSPACE = os.path.expanduser("~/.openclaw/workspace")
AUTH_USER, AUTH_PASS = "jeka", "sparkLife2026"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS activities (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type TEXT, description TEXT, status TEXT, metadata TEXT,
        priority TEXT DEFAULT 'routine',
        created_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
    )""")
    # Add priority column if missing (migration)
    try:
        conn.execute("SELECT priority FROM activities LIMIT 1")
    except:
        conn.execute("ALTER TABLE activities ADD COLUMN priority TEXT DEFAULT 'routine'")
    conn.commit()
    return conn

def seed_v2():
    """Seed milestone/important data for v2."""
    conn = get_db()
    # Check if we already seeded v2
    count = conn.execute("SELECT COUNT(*) FROM activities WHERE priority='milestone'").fetchone()[0]
    if count > 0:
        conn.close()
        return
    seeds = [
        ("milestone", "Built Operations Dashboard", "success", '{}', "milestone", "2026-02-08T20:00:00Z"),
        ("milestone", "Built Mission Control Dashboard", "success", '{}', "milestone", "2026-02-08T20:34:00Z"),
        ("milestone", "ThoughtVault optimizations validated", "success", '{}', "milestone", "2026-02-08T18:00:00Z"),
        ("milestone", "Published ThoughtVault hero image", "success", '{}', "milestone", "2026-02-08T19:00:00Z"),
        ("milestone", "imggen image generation tool created", "success", '{}', "milestone", "2026-02-08T17:00:00Z"),
        ("deploy", "AGPL-3.0 license applied to all repos", "success", '{}', "important", "2026-02-08T16:00:00Z"),
    ]
    for s in seeds:
        conn.execute("INSERT INTO activities (type, description, status, metadata, priority, created_at) VALUES (?,?,?,?,?,?)", s)
    conn.commit()
    conn.close()

def check_auth(handler):
    # If request comes through nginx proxy (has X-Forwarded-For), trust nginx auth
    if handler.headers.get("X-Forwarded-For") or handler.headers.get("X-Real-IP"):
        return True
    # Also allow localhost without auth (for browser fetch after initial auth)
    client_ip = handler.client_address[0] if handler.client_address else ""
    if client_ip in ("127.0.0.1", "::1", "localhost"):
        return True
    auth = handler.headers.get("Authorization", "")
    if not auth.startswith("Basic "):
        return False
    try:
        decoded = base64.b64decode(auth[6:]).decode()
        return decoded == f"{AUTH_USER}:{AUTH_PASS}"
    except:
        return False

def search_files(query, max_results=20):
    results = []
    q_lower = query.lower()
    patterns = [
        os.path.join(WORKSPACE, "*.md"),
        os.path.join(WORKSPACE, "memory", "*.md"),
        os.path.join(WORKSPACE, "**", "*.md"),
    ]
    seen = set()
    for pat in patterns:
        for fp in glob.glob(pat, recursive=True):
            if fp in seen:
                continue
            seen.add(fp)
            try:
                text = open(fp).read()
                lines = text.split("\n")
                for i, line in enumerate(lines):
                    if q_lower in line.lower():
                        start = max(0, i-1)
                        snippet = "\n".join(lines[start:start+3])
                        results.append({"source": "file", "path": fp.replace(os.path.expanduser("~"), "~"), "snippet": snippet, "line": i+1})
                        if len(results) >= max_results:
                            return results
                        break
            except:
                pass
    return results

def search_activities(query, limit=10):
    conn = get_db()
    rows = conn.execute("SELECT * FROM activities WHERE description LIKE ? ORDER BY created_at DESC LIMIT ?", (f"%{query}%", limit)).fetchall()
    conn.close()
    return [{"source": "activity", "type": r["type"], "description": r["description"], "status": r["status"], "created_at": r["created_at"], "priority": r["priority"]} for r in rows]

def search_thoughtvault(query):
    try:
        r = subprocess.run(["python3", os.path.expanduser("~/thoughtvault/search.py"), query, "--json"], capture_output=True, text=True, timeout=10)
        if r.returncode == 0 and r.stdout.strip():
            data = json.loads(r.stdout)
            return [{"source": "thoughtvault", **item} for item in (data if isinstance(data, list) else data.get("results", []))][:5]
    except:
        pass
    return []

def get_crons():
    try:
        r = subprocess.run(["curl", "-s", "http://localhost:18789/api/cron/list"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            data = json.loads(r.stdout)
            return data if isinstance(data, list) else data.get("crons", data.get("items", []))
    except:
        pass
    return [
        {"name": "Security Alerts", "schedule": "*/5 * * * *", "icon": "🔒", "type": "security", "description": "Check for security alerts"},
        {"name": "Usage Collection", "schedule": "*/5 * * * *", "icon": "📊", "type": "collection", "description": "Collect usage metrics"},
        {"name": "Hunch Market Scan", "schedule": "*/10 * * * *", "icon": "🎲", "type": "scans", "description": "Scan Polymarket for opportunities"},
        {"name": "Auto-Backup", "schedule": "0 */1 * * *", "icon": "💾", "type": "backups", "description": "Automated workspace backup"},
        {"name": "ThoughtVault Re-index", "schedule": "0 6 * * *", "icon": "🧠", "type": "scans", "description": "Re-index semantic memory"},
    ]

def get_always_running():
    """Return recurring crons as compact pills."""
    crons = get_crons()
    pills = []
    for c in crons:
        schedule = c.get("schedule", "")
        parts = schedule.split()
        if len(parts) >= 5:
            mn, hr = parts[0], parts[1]
            if mn.startswith("*/") and hr == "*":
                freq = f"{mn[2:]}min"
            elif mn == "0" and hr.startswith("*/"):
                freq = f"{hr[2:]}h"
            elif mn == "0" and hr == "*/1":
                freq = "hourly"
            elif mn != "*" and hr != "*" and not hr.startswith("*/"):
                freq = f"daily {hr.zfill(2)}:{mn.zfill(2)}"
            else:
                freq = schedule
        else:
            freq = schedule
        pills.append({
            "name": c.get("name", "Unknown"),
            "icon": c.get("icon", "⚙️"),
            "frequency": freq,
            "type": c.get("type", "other"),
        })
    return pills

def parse_week_dates(week_str):
    """Given a date string, return (start, end) as 2 days back + 4 days forward from that date."""
    try:
        d = datetime.strptime(week_str, "%Y-%m-%d")
    except:
        d = datetime.now(PST).replace(tzinfo=None)
    start = d - timedelta(days=2)
    end = d + timedelta(days=4)
    return start, end

def get_calendar_events(week_str):
    """Merge events from multiple sources for the given week."""
    monday, sunday = parse_week_dates(week_str)
    events = []

    # 1. Milestone activities from DB
    conn = get_db()
    start_str = monday.strftime("%Y-%m-%d")
    end_str = (sunday + timedelta(days=1)).strftime("%Y-%m-%d")
    rows = conn.execute(
        "SELECT * FROM activities WHERE priority IN ('milestone','important') AND created_at >= ? AND created_at < ? ORDER BY created_at",
        (start_str, end_str)
    ).fetchall()
    conn.close()
    for r in rows:
        dt = r["created_at"]
        if dt:
            try:
                # Parse UTC timestamp and convert to PST
                utc_dt = datetime.strptime(dt.replace("Z", "+00:00").replace("+00:00", ""), "%Y-%m-%dT%H:%M:%S")
                utc_dt = utc_dt.replace(tzinfo=timezone.utc)
                pst_dt = utc_dt.astimezone(PST)
                date_part = pst_dt.strftime("%Y-%m-%d")
                time_part = pst_dt.strftime("%H:%M")
            except:
                date_part = dt[:10]
                time_part = dt[11:16] if len(dt) > 11 else None
        else:
            date_part = ""
            time_part = None
        color = "green" if r["priority"] == "milestone" else "purple"
        events.append({"date": date_part, "time": time_part, "title": r["description"], "type": r["priority"], "color": color})

    # 2. Deadlines from memory files
    deadlines = _scan_deadlines(monday, sunday)
    events.extend(deadlines)

    # 2b. Tasks from tasks.md
    task_events = _get_tasks_for_range(monday, sunday)
    events.extend(task_events)

    # 3. Daily goals
    goals = _parse_daily_goals(monday, sunday)
    events.extend(goals)

    # 4. Recurring cron occurrences (one entry per unique cron per day)
    crons = get_crons()
    for c in crons:
        sched = c.get("schedule", "")
        parts = sched.split()
        if len(parts) < 5:
            continue
        mn, hr = parts[0], parts[1]
        # Only show daily+ crons on calendar (skip frequent ones)
        if mn.startswith("*/") or (hr == "*"):
            continue  # too frequent for calendar
        # Figure out time
        if hr.startswith("*/"):
            continue
        t = f"{hr.zfill(2)}:{mn.zfill(2)}"
        # Add for each day in the week
        for i in range(7):
            day = monday + timedelta(days=i)
            events.append({
                "date": day.strftime("%Y-%m-%d"),
                "time": t,
                "title": c.get("name", "Cron"),
                "type": "cron",
                "color": "blue"
            })

    return events

def _parse_tasks_file():
    """Parse daily-goals.md for tasks with due dates."""
    tasks = []
    tasks_file = os.path.join(WORKSPACE, "memory", "daily-goals.md")
    if not os.path.exists(tasks_file):
        return tasks
    try:
        text = open(tasks_file).read()
        for line in text.split('\n'):
            line = line.strip()
            if not line.startswith('- ['):
                continue
            due_match = re.search(r'\|\s*due:\s*(\d{4}-\d{2}-\d{2})', line)
            if not due_match:
                continue
            due = due_match.group(1)
            done = bool(re.search(r'- \[x\]', line, re.IGNORECASE))
            skipped = bool(re.search(r'- \[-\]', line))
            title = re.sub(r'- \[.\]\s*', '', line)
            title = re.sub(r'\s*\|\s*due:\s*\d{4}-\d{2}-\d{2}', '', title).strip()
            tasks.append({"title": title, "due": due, "done": done, "skipped": skipped})
    except:
        pass
    return tasks

def _get_tasks_for_range(start_date, end_date):
    """Get tasks whose due dates fall within the given range."""
    tasks = _parse_tasks_file()
    events = []
    for t in tasks:
        try:
            dt = datetime.strptime(t["due"], "%Y-%m-%d")
            s = datetime.strptime(start_date, "%Y-%m-%d") if isinstance(start_date, str) else start_date
            e = datetime.strptime(end_date, "%Y-%m-%d") if isinstance(end_date, str) else end_date
            if s <= dt <= e:
                events.append({
                    "date": t["due"], "time": None,
                    "title": t["title"], "type": "task", "color": "gold",
                    "done": t["done"], "skipped": t["skipped"]
                })
        except:
            pass
    return events

def _update_task_in_file(title_query, new_state):
    """Update a task's state in daily-goals.md. new_state: 'x', '-', or ' '."""
    goals_file = os.path.join(WORKSPACE, "memory", "daily-goals.md")
    if os.path.exists(goals_file):
        lines = open(goals_file).readlines()
        q = title_query.lower().strip()
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith('- '):
                # Handle both checkbox and plain bullets
                if '- [' in stripped:
                    title_part = re.sub(r'- \[.\]\s*', '', stripped).strip().lower()
                    if q in title_part or title_part in q:
                        lines[i] = re.sub(r'- \[.\]', f'- [{new_state}]', line)
                        open(goals_file, 'w').write(''.join(lines))
                        return True
                else:
                    title_part = stripped[2:].strip().lower()
                    if q in title_part or title_part in q:
                        # Convert plain bullet to checkbox
                        lines[i] = line.replace('- ' + stripped[2:], f'- [{new_state}] ' + stripped[2:])
                        open(goals_file, 'w').write(''.join(lines))
                        return True
    return False

def _add_task_to_file(title, due):
    """Add a new task to daily-goals.md under ## Open."""
    tasks_file = os.path.join(WORKSPACE, "memory", "daily-goals.md")
    if not os.path.exists(tasks_file):
        with open(tasks_file, 'w') as f:
            f.write(f"# Tasks\n\n## Open\n\n- [ ] {title} | due:{due}\n")
        return True
    lines = open(tasks_file).readlines()
    for i, line in enumerate(lines):
        if line.strip() == '## Open':
            insert_at = i + 1
            while insert_at < len(lines) and lines[insert_at].strip() == '':
                insert_at += 1
            lines.insert(insert_at, f"- [ ] {title} | due:{due}\n")
            open(tasks_file, 'w').write(''.join(lines))
            return True
    return False

def _scan_deadlines(monday, sunday):
    """Scan memory files for deadline-like patterns."""
    deadlines = []
    memory_dir = os.path.join(WORKSPACE, "memory")
    patterns_to_check = [
        os.path.join(WORKSPACE, "*.md"),
        os.path.join(memory_dir, "*.md"),
    ]
    # Known deadlines (hardcoded for reliability)
    known = [
        {"date": "2026-02-12", "time": None, "title": "Agent Forge Hackathon Deadline", "type": "deadline", "color": "blue"},
    ]
    for d in known:
        try:
            dt = datetime.strptime(d["date"], "%Y-%m-%d")
            if monday <= dt <= sunday:
                deadlines.append(d)
        except:
            deadlines.append(d)

    # File scanning disabled — too noisy. Use known[] list above for deadlines.
    # To add a deadline, add it to the known[] list in this function.
    return deadlines

def _parse_daily_goals(monday, sunday):
    """Parse daily-goals.md for goals with dates."""
    goals = []
    goals_file = os.path.join(WORKSPACE, "memory", "daily-goals.md")
    if not os.path.exists(goals_file):
        return goals
    try:
        text = open(goals_file).read()
        # Look for patterns like "- [ ] Something (2026-02-10)" or "## 2026-02-10" sections
        # First pass: collect recurring daily items
        recurring = []
        in_recurring = False
        for line in text.split('\n'):
            if re.match(r'#+\s*Recurring Daily', line, re.IGNORECASE):
                in_recurring = True
                continue
            if in_recurring and line.startswith('#'):
                in_recurring = False
                continue
            if in_recurring and line.strip().startswith('- '):
                title = re.sub(r'- \[.\]\s*', '', line.strip()).strip(' -*~')
                if title:
                    recurring.append(title[:100])
        # Add recurring items to each future day in window (not past days)
        today = datetime.now(PST).replace(tzinfo=None).strftime("%Y-%m-%d")
        for i in range((sunday - monday).days + 1):
            day = monday + timedelta(days=i)
            day_str = day.strftime("%Y-%m-%d")
            if day_str >= today:
                for t in recurring:
                    goals.append({"date": day_str, "time": None, "title": t, "type": "goal", "color": "gold", "done": False, "skipped": False})

        # Second pass: date-specific items
        current_date = None
        for line in text.split('\n'):
            # Check for date headers
            if re.match(r'#+\s*Recurring Daily', line, re.IGNORECASE):
                current_date = None
                continue
            date_match = re.search(r'(\d{4}-\d{2}-\d{2})', line)
            if line.startswith('#') and date_match:
                current_date = date_match.group(1)
                continue
            if date_match and ('- [' in line or '- ' in line):
                d = date_match.group(1)
                done = bool(re.search(r'- \[x\]', line, re.IGNORECASE))
                skipped = bool(re.search(r'- \[-\]', line))
                title = re.sub(r'\d{4}-\d{2}-\d{2}', '', line)
                title = re.sub(r'- \[.\]\s*', '', title).strip(' -*~')
                try:
                    dt = datetime.strptime(d, "%Y-%m-%d")
                    if monday <= dt <= sunday:
                        goals.append({"date": d, "time": None, "title": title[:100], "type": "goal", "color": "gold", "done": done, "skipped": skipped})
                except:
                    pass
            elif current_date and line.strip().startswith('- '):
                done = bool(re.search(r'- \[x\]', line, re.IGNORECASE))
                skipped = bool(re.search(r'- \[-\]', line))
                title = re.sub(r'- \[.\]\s*', '', line.strip()).strip(' -*~')
                if title:
                    try:
                        dt = datetime.strptime(current_date, "%Y-%m-%d")
                        if monday <= dt <= sunday:
                            goals.append({"date": current_date, "time": None, "title": title[:100], "type": "goal", "color": "gold", "done": done, "skipped": skipped})
                    except:
                        pass
    except:
        pass
    return goals

## Cost estimates per million tokens (input/output)
MODEL_COSTS = {
    "claude-opus-4-6": (15.0, 75.0),
    "claude-opus-4-5": (15.0, 75.0),
    "claude-sonnet-4-5": (3.0, 15.0),
    "moonshotai/kimi-k2.5": (1.0, 5.0),
}

def _normalize_model(model):
    m = (model or "unknown").lower()
    if "kimi" in m: return "kimi"
    if "opus" in m: return "opus"
    if "sonnet" in m: return "sonnet"
    return "other"

def get_usage_data():
    try:
        conn = sqlite3.connect(USAGE_DB_PATH)
        conn.row_factory = sqlite3.Row
    except:
        return {"today": {"tokens": 0, "cost_estimate": 0, "sessions": 0}, "by_model": [], "daily": []}

    today = datetime.now(PST).strftime("%Y-%m-%d")

    # Today's data by model — use MAX per session to avoid counting cumulative snapshots multiple times
    rows = conn.execute(
        "SELECT model, SUM(tokens) as tokens, SUM(inp) as inp, SUM(outp) as outp, COUNT(*) as cnt FROM ("
        "  SELECT session_key, model, MAX(total_tokens) as tokens, MAX(input_tokens) as inp, MAX(output_tokens) as outp"
        "  FROM session_snapshots WHERE timestamp LIKE ? AND model != 'unknown' GROUP BY session_key, model"
        ") GROUP BY model",
        (today + "%",)
    ).fetchall()

    total_tokens = 0
    total_cost = 0.0
    total_sessions = 0
    model_agg = {}  # normalized -> {tokens, cost}

    for r in rows:
        tokens = r["tokens"] or 0
        inp = r["inp"] or 0
        outp = r["outp"] or 0
        cnt = r["cnt"] or 0
        model_raw = r[0] or "unknown"
        norm = _normalize_model(model_raw)
        costs = MODEL_COSTS.get(model_raw, (3.0, 15.0))
        cost = (inp * costs[0] + outp * costs[1]) / 1_000_000

        total_tokens += tokens
        total_cost += cost
        total_sessions += cnt
        if norm not in model_agg:
            model_agg[norm] = {"tokens": 0}
        model_agg[norm]["tokens"] += tokens

    by_model = []
    for m, d in sorted(model_agg.items(), key=lambda x: -x[1]["tokens"]):
        pct = round(d["tokens"] / total_tokens * 100) if total_tokens else 0
        by_model.append({"model": m, "tokens": d["tokens"], "pct": pct})

    # 7-day daily totals — use MAX per session to avoid counting cumulative snapshots
    week_ago = (datetime.now(PST) - timedelta(days=6)).strftime("%Y-%m-%d")
    daily_rows = conn.execute(
        "SELECT date, SUM(tokens) as tokens FROM ("
        "  SELECT substr(timestamp,1,10) as date, session_key, MAX(total_tokens) as tokens"
        "  FROM session_snapshots WHERE timestamp >= ? GROUP BY substr(timestamp,1,10), session_key"
        ") GROUP BY date ORDER BY date",
        (week_ago,)
    ).fetchall()
    daily = [{"date": r["date"], "tokens": r["tokens"] or 0} for r in daily_rows]

    conn.close()
    return {
        "today": {"tokens": total_tokens, "cost_estimate": round(total_cost, 2), "sessions": total_sessions},
        "by_model": by_model,
        "daily": daily
    }

def get_agent_status():
    """Get status of Hunch and Volt agents."""
    agents = []
    
    # Hunch (Polymarket trading)
    hunch_data = {"name": "Hunch", "icon": "🎲", "type": "prediction_markets", "status": "unknown"}
    try:
        portfolio_path = "/root/polymarket-intel/data/paper_portfolio.json"
        if os.path.exists(portfolio_path):
            with open(portfolio_path) as f:
                portfolio = json.load(f)
            hunch_data["cash"] = round(portfolio.get("cash", 0), 2)
            hunch_data["positions"] = len(portfolio.get("positions", []))
            hunch_data["status"] = "active" if hunch_data["positions"] > 0 else "idle"
        
        # Last activity from session snapshots
        try:
            conn = sqlite3.connect(USAGE_DB_PATH)
            row = conn.execute(
                "SELECT MAX(timestamp) as last FROM session_snapshots WHERE session_key LIKE '%hunch%'"
            ).fetchone()
            conn.close()
            if row and row[0]:
                hunch_data["last_active"] = row[0]
        except:
            pass
    except:
        pass
    
    agents.append(hunch_data)
    
    # Volt (Crypto trading)
    volt_data = {"name": "Volt", "icon": "⚡", "type": "crypto_trading", "status": "unknown"}
    try:
        portfolio_path = "/root/volt-intel/data/paper_portfolio.json"
        if os.path.exists(portfolio_path):
            with open(portfolio_path) as f:
                portfolio = json.load(f)
            volt_data["cash"] = round(portfolio.get("cash", 0), 2)
            volt_data["holdings"] = len(portfolio.get("holdings", []))
            volt_data["status"] = "active" if volt_data["holdings"] > 0 else "idle"
        
        # Last analysis time
        analysis_files = glob.glob("/root/.openclaw/agents/volt/data/analysis_*.json")
        if analysis_files:
            latest = max(analysis_files, key=os.path.getmtime)
            volt_data["last_analysis"] = os.path.getmtime(latest)
            with open(latest) as f:
                analysis = json.load(f)
                volt_data["timestamp"] = analysis.get("timestamp", "")
    except:
        pass
    
    agents.append(volt_data)
    
    return agents

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=WWW_DIR, **kw)

    def log_message(self, fmt, *args):
        pass

    def do_auth(self):
        if not check_auth(self):
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="MoltWatch"')
            self.end_headers()
            return False
        return True

    def send_json(self, data, code=200):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.do_auth():
            return
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        if path == "/api/activities":
            conn = get_db()
            q = "SELECT * FROM activities WHERE 1=1"
            args = []
            if "type" in params:
                q += " AND type=?"
                args.append(params["type"][0])
            if "priority" in params:
                pvals = params["priority"][0].split(",")
                q += " AND priority IN ({})".format(",".join("?" * len(pvals)))
                args.extend(pvals)
            if "since" in params:
                q += " AND created_at>=?"
                args.append(params["since"][0])
            q += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
            args.append(int(params.get("limit", [50])[0]))
            args.append(int(params.get("offset", [0])[0]))
            rows = conn.execute(q, args).fetchall()
            conn.close()
            self.send_json([dict(r) for r in rows])

        elif path == "/api/always-running":
            self.send_json(get_always_running())

        elif path == "/api/calendar":
            week = params.get("week", [datetime.now(PST).replace(tzinfo=None).strftime("%Y-%m-%d")])[0]
            events = get_calendar_events(week)
            self.send_json(events)

        elif path == "/api/crons":
            self.send_json(get_crons())

        elif path == "/api/usage":
            self.send_json(get_usage_data())

        elif path == "/api/tasks":
            tasks = _parse_tasks_file()
            show = params.get("show", ["all"])[0]
            if show == "open":
                tasks = [t for t in tasks if not t["done"] and not t["skipped"]]
            self.send_json(tasks)

        elif path == "/api/calendar/month":
            month_str = params.get("month", [datetime.now(PST).strftime("%Y-%m")])[0]
            try:
                year, month = int(month_str[:4]), int(month_str[5:7])
            except:
                now = datetime.now(PST)
                year, month = now.year, now.month
            first = datetime(year, month, 1)
            if month == 12:
                last = datetime(year + 1, 1, 1) - timedelta(days=1)
            else:
                last = datetime(year, month + 1, 1) - timedelta(days=1)
            # Collect events by stepping through month in 7-day windows
            all_events = []
            seen = set()
            d = first - timedelta(days=2)  # start before to cover the window offset
            while d <= last + timedelta(days=4):
                week_events = get_calendar_events(d.strftime("%Y-%m-%d"))
                for e in week_events:
                    try:
                        ed = datetime.strptime(e["date"], "%Y-%m-%d")
                        if first <= ed <= last:
                            key = (e["date"], e.get("title",""), e.get("type",""))
                            if key not in seen:
                                seen.add(key)
                                all_events.append(e)
                    except:
                        pass
                d += timedelta(days=7)
            self.send_json(all_events)

        elif path == "/api/search":
            query = params.get("q", [""])[0]
            if not query:
                self.send_json({"results": []})
                return
            files = search_files(query)
            activities = search_activities(query)
            tv = search_thoughtvault(query)
            self.send_json({"results": files + activities + tv})
        elif path == "/api/agents":
            self.send_json(get_agent_status())
        else:
            super().do_GET()

    def do_POST(self):
        if not self.do_auth():
            return
        if self.path == "/api/activity":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length)) if length else {}
            conn = get_db()
            conn.execute("INSERT INTO activities (type, description, status, metadata, priority) VALUES (?,?,?,?,?)",
                         (body.get("type",""), body.get("description",""), body.get("status","success"),
                          json.dumps(body.get("metadata",{})), body.get("priority", "routine")))
            conn.commit()
            conn.close()
            self.send_json({"ok": True}, 201)
        elif self.path == "/api/task":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length)) if length else {}
            action = body.get("action", "add")
            if action == "add":
                title = body.get("title", "")
                due = body.get("due", "")
                if not title or not due:
                    self.send_json({"error": "title and due required"}, 400)
                    return
                ok = _add_task_to_file(title, due)
                self.send_json({"ok": ok}, 201 if ok else 500)
            elif action in ("done", "skip", "reopen"):
                title = body.get("title", "")
                state = {"done": "x", "skip": "-", "reopen": " "}.get(action, " ")
                ok = _update_task_in_file(title, state)
                self.send_json({"ok": ok})
            else:
                self.send_json({"error": "unknown action"}, 400)
        else:
            self.send_json({"error": "not found"}, 404)

if __name__ == "__main__":
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    get_db()  # ensure schema
    seed_v2()
    server = HTTPServer(("0.0.0.0", 8081), Handler)
    print("MoltWatch v2 running on :8081")
    server.serve_forever()
