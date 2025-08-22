# ServiceNow Agent with Enhanced Ticket Monitoring

This enhanced ServiceNow agent automatically creates tickets from emails and provides comprehensive status monitoring with automated notifications and feedback surveys.

---

## 🚀 New Features

### 1. Automatic Status Change Notifications
- Monitors ticket status changes in real-time
- Sends email notifications when ticket status updates
- Tracks progress from New → In Progress → Resolved → Closed

### 2. Resolution & Closure Notifications
- Sends resolution notification when a ticket is resolved
- Sends closure notification when a ticket is closed
- Includes resolution notes and closure details

### 3. Automated Feedback Surveys
- Automatically sends feedback survey emails after incident resolution
- Configurable survey URL with ticket-specific parameters
- Helps improve service quality and customer satisfaction

### 4. Continuous Monitoring System
- Background monitoring of all active tickets
- Configurable check intervals (default: 5 minutes)
- Persistent status history tracking

---

## 📋 Prerequisites

- Python 3.7+
- ServiceNow instance with API access
- Email account (Gmail recommended) with app password
- Optional: Google Gemini API key for AI-powered processing

---

## 🛠️ Installation

1. **Clone the repository:**
```bash
git clone <repository-url>
cd servicenow_agent_copy
Create virtual environment:

bash
Copy
Edit
python -m venv venv
source venv/bin/activate   # macOS/Linux
venv\Scripts\activate      # Windows
Install dependencies:

bash
Copy
Edit
pip install -r requirements.txt
Configure environment variables:

bash
Copy
Edit
cp config.env.example .env
# Edit .env with your credentials
⚙️ Configuration
ServiceNow Settings
SERVICENOW_INSTANCE: ServiceNow instance URL

SERVICENOW_USER: ServiceNow username

SERVICENOW_PASS: ServiceNow password

Email Settings
FROM_EMAIL: Sender email

EMAIL_PASS: Email app password

SMTP_HOST: SMTP server (default: smtp.gmail.com)

SMTP_PORT: SMTP port (default: 587)

Monitoring Settings
STATUS_CHECK_INTERVAL: Frequency to check status (seconds, default: 300)

STATUS_HISTORY_FILE: File to store ticket status history

SURVEY_URL: URL for feedback surveys

Operational Modes
DRY_RUN: true for testing without real API calls

SKIP_LLM: true to skip AI processing

🚀 Usage
Basic Ticket Creation
python
Copy
Edit
from main import create_servicenow_ticket, send_email_reply

ticket_id = create_servicenow_ticket("User can't access system")
print(f"Created ticket: {ticket_id}")

send_email_reply("user@example.com", ticket_id)
Add Ticket to Monitoring
python
Copy
Edit
from main import add_ticket_to_monitoring
add_ticket_to_monitoring("INC0010001")
Start Continuous Monitoring
python
Copy
Edit
from main import start_status_monitoring
start_status_monitoring()  # runs indefinitely
Manual Status Check
python
Copy
Edit
from main import check_and_notify_status_changes
check_and_notify_status_changes()
List Monitored Tickets
python
Copy
Edit
from main import list_monitored_tickets
list_monitored_tickets()
📧 Email Notifications
1. Ticket Confirmation
Sent immediately after ticket creation

Includes ticket ID and creation timestamp

2. Status Change Notifications
Sent when ticket status changes

Shows previous and new status

Includes update timestamp

3. Resolution Notification
Sent when ticket is resolved

Includes resolution notes

Announces upcoming feedback survey

4. Feedback Survey
Sent automatically after resolution

Includes survey link with ticket-specific parameters

5. Closure Notification
Sent when ticket is closed

Confirms successful closure

🔄 Monitoring Workflow
Ticket creation → added to monitoring

Status tracking → checks every 5 minutes (configurable)

Change detection → compares current vs previous status

Notification → emails sent based on status change

History update → updates local status history

Survey trigger → feedback survey sent after resolution

📊 Status Mapping
Code	Status
1	New
2	In Progress
3	On Hold
6	Resolved
7	Closed
8	Canceled

🧪 Testing
Dry Run Mode
DRY_RUN=true in .env

No real tickets or emails sent

Local Testing
SKIP_LLM=true to skip AI processing

📁 Files
main.py: Main application with all functions

requirements.txt: Python dependencies

config.env.example: Example configuration file

ticket_status_history.json: Status history storage

🔧 Troubleshooting
Email not sending: Verify SMTP credentials and app password

ServiceNow API errors: Check instance URL and credentials

Monitoring not working: Ensure tickets are added to monitoring

Status not updating: Verify ServiceNow API permissions

Debug mode:

bash
Copy
Edit
export PYTHONPATH=.
python -u main.py
🚀 Production Deployment
Systemd Service (Linux)
ini
Copy
Edit
[Unit]
Description=ServiceNow Ticket Monitor
After=network.target

[Service]
Type=simple
User=your-user
WorkingDirectory=/path/to/servicenow_agent_copy
Environment=PATH=/path/to/venv/bin
ExecStart=/path/to/venv/bin/python main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
Cron Job
bash
Copy
Edit
# Check every 5 minutes
*/5 * * * * cd /path/to/servicenow_agent_copy && python -c "from main import check_and_notify_status_changes; check_and_notify_status_changes()"
🤝 Contributing
Fork the repository

Create a feature branch

Make your changes

Add tests if applicable

Submit a pull request

📄 License
MIT License - see LICENSE file for details

🆘 Support
Check troubleshooting section

Review ServiceNow API documentation

Verify email configuration

Check system logs