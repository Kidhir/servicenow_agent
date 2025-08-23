import os
import time
import json
import requests
import smtplib
from email.mime.text import MIMEText
from dotenv import load_dotenv
import streamlit as st
from langchain.chat_models import ChatOpenAI
from langchain.prompts import PromptTemplate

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

# Other Configs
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

# Initialize LLM
llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0)

# Create ServiceNow Incident
def create_incident(short_desc, description):
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident"
    headers = {"Content-Type": "application/json"}
    payload = {"short_description": short_desc, "description": description}

    response = requests.post(url, auth=(SERVICENOW_USER, SERVICENOW_PASS),
                             headers=headers, json=payload)
    if response.status_code == 201:
        return response.json()["result"]
    else:
        st.error(f"Failed to create incident: {response.text}")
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
    except Exception as e:
        st.error(f"Email sending failed: {e}")

# Monitor Incident Status and Send Updates
def monitor_incident(incident, to_email):
    last_status = None
    while True:
        current_status = get_incident_status(incident["sys_id"])
        if current_status and current_status != last_status:
            last_status = current_status

            # Send status update email
            send_email(
                to_email,
                f"Incident Update: {incident['number']}",
                f"Hello,\n\n"
                f"The status of your incident (Incident Number: {incident['number']}) is now: {current_status}\n\n"
                f"View incident: {SERVICENOW_INSTANCE}/nav_to.do?uri=incident.do?sys_id={incident['sys_id']}\n\n"
                f"IT Support Team"
            )

            # Send feedback email if resolved or closed
            if current_status.lower() in ["resolved", "closed"]:
                send_email(
                    to_email,
                    f"Feedback Request: Incident {incident['number']}",
                    f"Hello,\n\n"
                    f"Your incident ({incident['number']}) has been successfully closed.\n\n"
                    f"We value your feedback. Please complete this short survey:\n"
                    f"{SURVEY_URL}?incident={incident['number']}\n\n"
                    f"Thank you!"
                )
                break
        time.sleep(STATUS_CHECK_INTERVAL)

# LangChain Prompt for Summarization
def summarize_issue(subject, body):
    template = """You are an IT support assistant. Summarize the following issue for creating a ServiceNow incident.
    Subject: {subject}
    Body: {body}
    Return a short summary in one line."""
    prompt = PromptTemplate(template=template, input_variables=["subject", "body"])
    return llm.predict(prompt.format(subject=subject, body=body))

# Streamlit UI
st.set_page_config(page_title="AI-Powered ServiceNow Agent", layout="centered")
st.title("🤖 AI-Powered ServiceNow Incident Manager")
st.write("Raise ServiceNow incidents automatically using **LangChain + Streamlit + ServiceNow API**.")

# Input fields
with st.form("incident_form"):
    from_email = st.text_input("Your Email")
    subject = st.text_input("Issue Subject")
    body = st.text_area("Describe the Issue")
    submit = st.form_submit_button("Create Incident")

if submit:
    if not from_email or not subject or not body:
        st.error("Please fill in all fields.")
    else:
        # Use LangChain to summarize the issue
        short_desc = summarize_issue(subject, body)

        # Create ServiceNow Incident
        incident = create_incident(short_desc, body)
        if incident:
            st.success(f"✅ Incident Created Successfully! Incident Number: {incident['number']}")

            # Send email confirmation
            send_email(
                from_email,
                f"Incident Created: {incident['number']}",
                f"Hello,\n\n"
                f"Your incident has been created.\n\n"
                f"Incident Number: {incident['number']}\n"
                f"Summary: {incident['short_description']}\n"
                f"Description: {incident['description']}\n"
                f"View incident: {SERVICENOW_INSTANCE}/nav_to.do?uri=incident.do?sys_id={incident['sys_id']}\n\n"
                f"Thank you,\nIT Support Team"
            )

            st.info("📧 A confirmation email has been sent.")
            st.warning("🔄 Monitoring incident status... You'll receive email updates.")

            # Start background monitoring
            monitor_incident(incident, from_email)
