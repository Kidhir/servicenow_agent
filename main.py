import os
import requests
import smtplib
from email.mime.text import MIMEText
from dotenv import load_dotenv
import streamlit as st
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage

# Load environment variables
load_dotenv()

# Streamlit Secrets or .env
SERVICENOW_INSTANCE = os.getenv("SERVICENOW_INSTANCE")
SERVICENOW_USER = os.getenv("SERVICENOW_USER")
SERVICENOW_PASS = os.getenv("SERVICENOW_PASS")
ASSIGNED_TO = os.getenv("ASSIGNED_TO")
ASSIGNMENT_GROUP = os.getenv("ASSIGNMENT_GROUP")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
SMTP_SERVER = os.getenv("SMTP_SERVER")
SMTP_PORT = os.getenv("SMTP_PORT")
EMAIL_USER = os.getenv("EMAIL_USER")
EMAIL_PASS = os.getenv("EMAIL_PASS")

# Initialize LangChain LLM
llm = ChatOpenAI(api_key=OPENAI_API_KEY, model="gpt-4o-mini")

def send_email(to_email, subject, body):
    """Send email notifications to users"""
    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = EMAIL_USER
        msg["To"] = to_email

        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_USER, EMAIL_PASS)
            server.sendmail(EMAIL_USER, to_email, msg.as_string())
    except Exception as e:
        st.error(f"Email sending failed: {e}")

def create_incident_via_snow(short_desc, description, user_email):
    """Create ServiceNow Incident and notify the user"""
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident"
    headers = {"Content-Type": "application/json"}
    data = {
        "short_description": short_desc,
        "description": description,
        "assigned_to": ASSIGNED_TO,
        "assignment_group": ASSIGNMENT_GROUP,
        "caller_id": user_email
    }

    try:
        response = requests.post(
            url,
            json=data,
            headers=headers,
            auth=(SERVICENOW_USER, SERVICENOW_PASS)
        )

        if response.status_code == 201:
            incident = response.json()["result"]
            incident_number = incident["number"]
            incident_sys_id = incident["sys_id"]

            send_email(
                user_email,
                "ServiceNow Incident Created",
                f"Your incident ({incident_number}) has been created successfully!"
            )

            return incident_number, incident_sys_id
        else:
            st.error(f"Failed to create incident: {response.text}")
            return None, None
    except Exception as e:
        st.error(f"ServiceNow API Error: {e}")
        return None, None

def get_incident_status(incident_sys_id):
    """Fetch real-time incident status from ServiceNow"""
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident/{incident_sys_id}"
    try:
        response = requests.get(url, auth=(SERVICENOW_USER, SERVICENOW_PASS))
        if response.status_code == 200:
            return response.json()["result"]["state"]
    except Exception as e:
        st.error(f"Failed to fetch status: {e}")
    return None

def process_ticket_with_llm(issue_text):
    """LangChain LLM generates ServiceNow-ready issue summary"""
    messages = [
        HumanMessage(content=f"Summarize this issue for a ServiceNow ticket: {issue_text}")
    ]
    response = llm(messages)
    return response.content

# Streamlit UI
st.title("📩 AI-powered ServiceNow Agent")
st.write("Raise an incident and get real-time email updates!")

user_email = st.text_input("Your Email")
subject = st.text_input("Issue Subject")
description = st.text_area("Describe your issue")

if st.button("Submit Incident"):
    if not user_email or not subject or not description:
        st.error("Please fill all fields.")
    else:
        with st.spinner("Creating ServiceNow Incident..."):
            incident_number, incident_sys_id = create_incident_via_snow(subject, description, user_email)
            if incident_number:
                st.success(f"Incident Created: {incident_number}")
                send_email(user_email, "Incident Created", f"Your incident {incident_number} has been created!")

                # Start polling for status updates
                st.info("Monitoring incident status...")
                status = get_incident_status(incident_sys_id)
                if status:
                    send_email(
                        user_email,
                        "Incident Status Update",
                        f"Current status of your incident ({incident_number}): {status}"
                    )
