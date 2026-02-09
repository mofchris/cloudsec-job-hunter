# 08-DEPLOYMENT.md — Running, Scheduling & Hosting

> **When to read**: After Phase 5, or when deploying.

---

## Local (Default)

```bash
source venv/bin/activate
python app.py           # http://localhost:5000
python app.py --port 8080  # custom port
```

---

## Background Service

### Linux (systemd)

```ini
# /etc/systemd/system/cloudsec-jobs.service
[Unit]
Description=CloudSec Job Hunter
After=network.target
[Service]
Type=simple
User=yourusername
WorkingDirectory=/home/you/cloudsec-job-hunter
Environment=PATH=/home/you/cloudsec-job-hunter/venv/bin
ExecStart=/home/you/cloudsec-job-hunter/venv/bin/python app.py
Restart=always
[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now cloudsec-jobs
```

### Mac (launchd)

Create `~/Library/LaunchAgents/com.cloudsec.jobhunter.plist` with ProgramArguments pointing to your venv python and app.py. `launchctl load` to start.

### Simple (tmux)

```bash
tmux new -s jobs
python app.py
# Ctrl+B, D to detach. tmux attach -t jobs to reconnect.
```

---

## Scheduled Scraping (Phase 5)

Configure `config/search_presets.json`:

```json
{
    "scheduled_searches": [
        {"name": "Cloud Sec - US Finance", "query": "cloud security engineer",
         "location": "United States", "target_industries": ["finance"], "schedule": "every 6 hours"},
        {"name": "Cloud Sec - UK All", "query": "cloud security",
         "location": "United Kingdom", "target_industries": ["finance", "energy"], "schedule": "every 12 hours"}
    ]
}
```

APScheduler runs in the background alongside Flask. See `02-BUILD.md` Phase 5 for implementation.

---

## Free Cloud Hosting (Optional)

| Platform         | Free Tier              | Best For                  |
|------------------|------------------------|---------------------------|
| PythonAnywhere   | 1 web app, always on   | Easiest Flask hosting     |
| Render           | 750 hrs/month          | Auto-deploy from GitHub   |
| Railway          | $5/month credit        | Simple container deploy   |

PythonAnywhere is recommended: sign up → upload code → point web app to Flask → done.

---

## Backup

```bash
cp data/jobs.db data/jobs_backup_$(date +%Y%m%d).db
```

---

## Troubleshooting

| Problem                 | Fix                                                    |
|-------------------------|--------------------------------------------------------|
| No results              | Check `.env` API keys. Test scraper in isolation.      |
| App won't start         | Check venv active (`which python`). Check port (`lsof -i :5000`). |
| Google scraper empty    | Google blocked your IP. Disable it in `.env`, use other 4 sources. |
| Slow search (>30s)      | A scraper is timing out. Check scraper status panel.   |
