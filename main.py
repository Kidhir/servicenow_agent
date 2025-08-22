import os
import time
import json
import requests
import smtplib
from email.mime.text import MIMEText
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ServiceNow Config
SERVICENOW_INSTANCE = os.getenv("SERVICENOW_INSTANCE")
SERVICENOW_USER = os.getenv("SERVICENOW_USER")
SERVICENOW_PASS = os.getenv("SERVICENOW_PASS")

# Email Config
FROM_EMAIL = os.getenv("FROM_EMAIL")
EMAIL_PASS = os.getenv("EMAIL_PASS")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))

# Status monitoring
STATUS_HISTORY_FILE = os.getenv("STATUS_HISTORY_FILE", "ticket_status_history.json")
STATUS_CHECK_INTERVAL = int(os.getenv("STATUS_CHECK_INTERVAL", 60))
SURVEY_URL = os.getenv("SURVEY_URL", "https://example.com/feedback")

# ServiceNow Status Mapping
STATUS_MAPPING = {
    "1": "New",
    "2": "In Progress",
    "3": "On Hold",
    "6": "Resolved",
    "7": "Closed",
    "8": "Canceled"
}

# Create ServiceNow Incident
def create_incident(short_desc, description):
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident"
    headers = {"Content-Type": "application/json"}
    payload = {"short_description": short_desc, "description": description}

    response = requests.post(url, auth=(SERVICENOW_USER, SERVICENOW_PASS),
                             headers=headers, json=payload)
    if response.status_code == 201:
        incident = response.json()["result"]
        print(f"✅ Incident created: {incident['number']}")
        return incident
    else:
        print(f"❌ Failed to create incident: {response.text}")
        return None

# Get ServiceNow Incident Status
def get_incident_status(sys_id):
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident/{sys_id}"
    response = requests.get(url, auth=(SERVICENOW_USER, SERVICENOW_PASS))
    if response.status_code == 200:
        result = response.json()["result"]
        state_code = result.get("state", "")
        return STATUS_MAPPING.get(state_code, f"Unknown (Code: {state_code})")
    return None

# Send Email Notification
def send_email(to_email, subject, body):
    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = FROM_EMAIL
        msg["To"] = to_email

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(FROM_EMAIL, EMAIL_PASS)
            server.sendmail(FROM_EMAIL, [to_email], msg.as_string())

        print(f"📧 Email sent to {to_email}: {subject}")
    except Exception as e:
        print(f"❌ Email sending failed: {e}")

# Monitor Status & Notify
def monitor_incident(incident, to_email):
    last_status = None
    while True:
        current_status = get_incident_status(incident["sys_id"])
        if current_status and current_status != last_status:
            last_status = current_status
            # Status update email
            send_email(
                to_email,
                f"Incident Update: {incident['number']}",
                f"Hello,\n\n"
                f"Thank you for reaching out to the IT team.\n\n"
                f"The status of your incident (Incident Number: {incident['number']}) has changed to: {current_status}\n\n"
                f"You can view your incident here: {SERVICENOW_INSTANCE}/nav_to.do?uri=incident.do?sys_id={incident['sys_id']}\n\n"
                f"Thank you for your patience.\n\n"
                f"Best regards,\n"
                f"IT Support Team"
            )

            # Send feedback survey if resolved or closed
            if current_status.lower() in ["resolved", "closed"]:
                send_email(
                    to_email,
                    f"Feedback Request: Incident {incident['number']}",
                    f"Hello,\n\n"
                    f"Thank you for allowing our IT team to assist you.\n\n"
                    f"Your incident (Incident Number: {incident['number']}) has been successfully closed.\n\n"
                    f"We value your feedback! Please take a moment to complete a short survey:\n\n"
                    f"{SURVEY_URL}?incident={incident['number']}\n\n"
                    f"Your feedback is greatly appreciated.\n\n"
                    f"Best regards,\n"
                    f"IT Support Team"
                )
                break
        time.sleep(STATUS_CHECK_INTERVAL)

# Main Program
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--from-email", required=True, help="Sender email")
    parser.add_argument("--subject", required=True, help="Email subject")
    parser.add_argument("--body", required=True, help="Email body")
    args = parser.parse_args()

    incident = create_incident(args.subject, args.body)
    if incident:
        # Incident creation email
        send_email(
            args.from_email,
            f"Incident Created: {incident['number']}",
            f"Hello,\n\n"
            f"Thank you for reaching out to the IT team. Your incident has been created successfully.\n\n"
            f"Incident Number: {incident['number']}\n"
            f"Short Description: {incident['short_description']}\n"
            f"Description: {incident['description']}\n"
            f"You can view your incident here: {SERVICENOW_INSTANCE}/nav_to.do?uri=incident.do?sys_id={incident['sys_id']}\n\n"
            f"Thank you for your cooperation and patience.\n\n"
            f"Best regards,\n"
            f"IT Support Team"
        )

        # Start monitoring status
        monitor_incident(incident, args.from_email)
