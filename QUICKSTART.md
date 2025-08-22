# 🚀 Quick Start Guide - ServiceNow Ticket Monitoring

Get your ServiceNow ticket monitoring system up and running in 5 minutes!

## ⚡ Quick Setup

### 1. **Install Dependencies**
```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install requirements
pip install -r requirements.txt
```

### 2. **Configure Environment**
```bash
# Copy example config
cp config.env.example .env

# Edit .env with your credentials
nano .env  # or use your favorite editor
```

**Required settings in `.env`:**
```bash
# ServiceNow (required)
SERVICENOW_INSTANCE=https://your-instance.service-now.com
SERVICENOW_USER=your_username
SERVICENOW_PASS=your_password

# Email (required)
FROM_EMAIL=your-email@gmail.com
EMAIL_PASS=your_app_password

# Survey (optional)
SURVEY_URL=https://your-survey.com/survey
```

### 3. **Test the System**
```bash
# Test in dry-run mode (no real API calls)
DRY_RUN=true python test_monitoring.py

# Test monitoring features
python test_monitoring.py
```

### 4. **Start Monitoring**
```bash
# Start continuous monitoring
python monitor_daemon.py start

# Or use the main script
python main.py
```

## 🔧 Common Commands

### Monitor Daemon
```bash
# Start monitoring
python monitor_daemon.py start

# Check status
python monitor_daemon.py status

# Add ticket to monitoring
python monitor_daemon.py add INC0010001

# Remove ticket from monitoring
python monitor_daemon.py remove INC0010001

# Single status check
python monitor_daemon.py check
```

### Python Functions
```python
from main import *

# Add ticket to monitoring
add_ticket_to_monitoring("INC0010001")

# Check status once
check_and_notify_status_changes()

# List monitored tickets
list_monitored_tickets()

# Start continuous monitoring
start_status_monitoring()
```

## 📧 What You'll Get

### Automatic Emails Sent:
1. **Ticket Confirmation** - When ticket is created
2. **Status Updates** - When ticket status changes
3. **Resolution Notice** - When ticket is resolved
4. **Feedback Survey** - After resolution (configurable)
5. **Closure Notice** - When ticket is closed

### Example Email Flow:
```
User creates ticket → Confirmation email
Status changes to "In Progress" → Status update email
Status changes to "Resolved" → Resolution email + Feedback survey
Status changes to "Closed" → Closure email
```

## 🧪 Testing Without Real Credentials

Set `DRY_RUN=true` in your `.env` file to:
- ✅ Test all functionality
- ✅ See email templates
- ✅ Verify monitoring logic
- ❌ No real API calls
- ❌ No real emails sent

## 🚨 Troubleshooting

### "Missing ServiceNow configuration"
- Check your `.env` file
- Verify `SERVICENOW_INSTANCE`, `SERVICENOW_USER`, `SERVICENOW_PASS`

### "Missing email configuration"
- Check `FROM_EMAIL` and `EMAIL_PASS` in `.env`
- Use app password, not regular password for Gmail

### "Permission denied" errors
- Verify ServiceNow API permissions
- Check if your user has incident read access

### Monitoring not working
- Ensure tickets are added to monitoring: `add_ticket_to_monitoring("TICKET_ID")`
- Check logs: `tail -f servicenow_monitor.log`

## 📊 Monitoring Dashboard

View current monitoring status:
```bash
python monitor_daemon.py status
```

Output example:
```
📊 Current Monitoring Status
==============================
Currently monitoring 3 tickets:
  - INC0010001: In Progress (last checked: 2024-01-15T10:30:00)
  - INC0010002: New (last checked: 2024-01-15T10:30:00)
  - INC0010003: Resolved (last checked: 2024-01-15T10:30:00)
```

## 🔄 Production Deployment

### Systemd Service (Linux)
```bash
sudo cp monitor_daemon.py /usr/local/bin/
sudo chmod +x /usr/local/bin/monitor_daemon.py

# Create service file
sudo nano /etc/systemd/system/servicenow-monitor.service
```

Service file content:
```ini
[Unit]
Description=ServiceNow Ticket Monitor
After=network.target

[Service]
Type=simple
User=your-user
WorkingDirectory=/path/to/servicenow_agent_copy
ExecStart=/usr/local/bin/monitor_daemon.py start
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable servicenow-monitor
sudo systemctl start servicenow-monitor
sudo systemctl status servicenow-monitor
```

### Cron Job (Alternative)
```bash
# Add to crontab (check every 5 minutes)
crontab -e

# Add this line:
*/5 * * * * cd /path/to/servicenow_agent_copy && python monitor_daemon.py check
```

## 🎯 Next Steps

1. **Test thoroughly** in dry-run mode
2. **Configure real credentials** when ready
3. **Set up production monitoring** using systemd or cron
4. **Customize email templates** if needed
5. **Monitor logs** for any issues
6. **Scale up** by adding more tickets to monitoring

## 📞 Need Help?

1. Check the troubleshooting section above
2. Review the full README.md
3. Check logs in `servicenow_monitor.log`
4. Verify your ServiceNow API permissions
5. Test with dry-run mode first

---

**Happy Monitoring! 🎉**
