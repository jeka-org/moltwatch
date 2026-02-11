# Mission Control Dashboard - Current State

**Last verified:** 2026-02-10 05:18 UTC

## What It Is
Full operations dashboard with:
- Calendar view of tasks and deadlines
- Task tracking integrated with daily-goals.md
- Real-time API for task management
- Dark theme, responsive design

## URLs
- **Public:** https://ops.spark.jeka.org
- **Password:** jeka / sparkLife2026
- **Auth file:** /etc/nginx/.htpasswd

## Architecture

### Backend
- **Server:** `/root/mission-control/server.py`
- **Port:** 8081
- **Start:** `cd /root/mission-control && ./start.sh`
- **Stop:** `cd /root/mission-control && ./stop.sh`
- **Logs:** Check console output or implement logging

### Frontend
- **Files:** `/root/mission-control/www/index.html`
- **API calls:** `/api/tasks`, `/api/calendar`, etc.

### Nginx Config
Located in: `/etc/nginx/sites-enabled/spark`

```nginx
server {
    server_name ops.spark.jeka.org;
    auth_basic "Spark Lab";
    auth_basic_user_file /etc/nginx/.htpasswd;
    
    location /api/ {
        proxy_pass http://127.0.0.1:8081/api/;
    }
    
    location / {
        root /root/mission-control/www;
        index index.html;
        try_files $uri $uri/ =404;
    }
    
    listen 443 ssl;
    ssl_certificate /etc/letsencrypt/live/ops.spark.jeka.org/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/ops.spark.jeka.org/privkey.pem;
}
```

## Verification

Test the dashboard is working:
```bash
# Check server running
ps aux | grep "server.py" | grep -v grep

# Check port
netstat -tulpn | grep 8081

# Test auth + content
curl -k -u jeka:sparkLife2026 https://ops.spark.jeka.org/ | grep "Mission Control"

# Test API
curl -k -u jeka:sparkLife2026 https://ops.spark.jeka.org/api/tasks
```

## Common Issues

**Dashboard not loading:**
1. Check server.py is running: `ps aux | grep server.py`
2. Restart: `cd /root/mission-control && ./stop.sh && ./start.sh`
3. Check nginx: `systemctl status nginx`

**Wrong password:**
- Correct file: `/etc/nginx/.htpasswd`
- Update: `htpasswd -cb /etc/nginx/.htpasswd jeka NEW_PASSWORD`

**Calendar not showing:**
- Verify you're on mission-control (title says "Mission Control — Spark")
- If it says "Spark Operations Dashboard" instead, nginx is misconfigured
