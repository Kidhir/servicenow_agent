import os
import time
import json
import requests
import smtplib
import streamlit as st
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

# Survey Link & Status Interval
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

# ------------------------------
# ServiceNow API - Create Incident
# ------------------------------
def create_incident(short_desc, description):
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident"
    headers = {"Content-Type": "application/json"}
    payload = {"short_description": short_desc, "description": description}

    response = requests.post(url, auth=(SERVICENOW_USER, SERVICENOW_PASS),
                             headers=headers, json=payload)
    if response.status_code == 201:
        return response.json()["result"]
    else:
        st.error(f"❌ Failed to create incident: {response.text}")
        return None

# ------------------------------
# ServiceNow API - Get Status
# ------------------------------
def get_incident_status(sys_id):
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident/{sys_id}"
    response = requests.get(url, auth=(SERVICENOW_USER, SERVICENOW_PASS))
    if response.status_code == 200:
        result = response.json()["result"]
        return STATUS_MAPPING.get(result.get("state", ""), "Unknown")
    return None

# ------------------------------
# Send Email Notification
# ------------------------------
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

        return True
    except Exception as e:
        st.error(f"❌ Email sending failed: {e}")
        return False

# ------------------------------
# Streamlit UI
# ------------------------------
st.set_page_config(page_title="ServiceNow Incident Creator", page_icon="🛠️", layout="centered")

st.title("🚨 ServiceNow Incident Creator")
st.markdown("Create and track ServiceNow incidents easily with email notifications.")

with st.form("incident_form"):
    from_email = st.text_input("Your Email", "")
    subject = st.text_input("Incident Title", "")
    body = st.text_area("Incident Description", "")
    submit = st.form_submit_button("Create Incident")

if submit:
    if not from_email or not subject or not body:
        st.warning("⚠️ Please fill all fields before submitting.")
    else:
        with st.spinner("Creating incident..."):
            incident = create_incident(subject, body)

            if incident:
                st.success(f"✅ Incident Created Successfully!")
                st.info(f"Incident Number: **{incident['number']}**")

                # Send confirmation email
                send_email(
                    from_email,
                    f"Incident Created: {incident['number']}",
                    f"Hello,\n\n"
                    f"Your incident has been created successfully.\n\n"
                    f"Incident Number: {incident['number']}\n"
                    f"Short Description: {incident['short_description']}\n"
                    f"Description: {incident['description']}\n\n"
                    f"You can view your incident here: {SERVICENOW_INSTANCE}/nav_to.do?uri=incident.do?sys_id={incident['sys_id']}\n\n"
                    f"Regards,\nIT Support Team"
                )

                st.success("📧 Email Notification Sent!")

                # Track status automatically
                with st.spinner("Tracking incident status..."):
                    last_status = None
                    while True:
                        current_status = get_incident_status(incident["sys_id"])
                        if current_status and current_status != last_status:
                            last_status = current_status
                            st.info(f"🔄 Status Updated: {current_status}")

                            # Send updates via email
                            send_email(
                                from_email,
                                f"Incident Update: {incident['number']}",
                                f"Hello,\n\n"
                                f"Your incident status has changed to: {current_status}\n\n"
                                f"View here: {SERVICENOW_INSTANCE}/nav_to.do?uri=incident.do?sys_id={incident['sys_id']}\n\n"
                                f"Regards,\nIT Support Team"
                            )

                            # Feedback survey if closed/resolved
                            if current_status.lower() in ["resolved", "closed"]:
                                send_email(
                                    from_email,
                                    f"Feedback Request: Incident {incident['number']}",
                                    f"Hello,\n\n"
                                    f"Your incident has been resolved.\n\n"
                                    f"Please take a short feedback survey:\n"
                                    f"{SURVEY_URL}?incident={incident['number']}\n\n"
                                    f"Thank you,\nIT Support Team"
                                )
                                st.success("🎉 Incident Resolved! Feedback request sent.")
                                break
                        time.sleep(STATUS_CHECK_INTERVAL)
