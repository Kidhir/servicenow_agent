import os
import requests
import smtplib
import streamlit as st
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage

# Load secrets
SERVICENOW_INSTANCE = st.secrets["SERVICENOW_INSTANCE"]
SERVICENOW_USERNAME = st.secrets["SERVICENOW_USERNAME"]
SERVICENOW_PASSWORD = st.secrets["SERVICENOW_PASSWORD"]
ASSIGNED_TO = st.secrets["ASSIGNED_TO"]
ASSIGNMENT_GROUP = st.secrets["ASSIGNMENT_GROUP"]
SMTP_SERVER = st.secrets["SMTP_SERVER"]
SMTP_PORT = st.secrets["SMTP_PORT"]
SMTP_EMAIL = st.secrets["SMTP_EMAIL"]
SMTP_PASSWORD = st.secrets["SMTP_PASSWORD"]
OPENAI_API_KEY = st.secrets["OPENAI_API_KEY"]

# Initialize LLM
llm = ChatOpenAI(model="gpt-4o", api_key=OPENAI_API_KEY)

# Create ServiceNow ticket
def create_snow_ticket(short_desc, desc, email):
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident"
    headers = {"Content-Type": "application/json"}
    payload = {
        "short_description": short_desc,
        "description": desc,
        "assigned_to": ASSIGNED_TO,
        "assignment_group": ASSIGNMENT_GROUP,
        "caller_id": email
    }
    response = requests.post(url, auth=(SERVICENOW_USERNAME, SERVICENOW_PASSWORD), headers=headers, json=payload)
    if response.status_code == 201:
        ticket = response.json()["result"]
        return ticket["number"], ticket["sys_id"]
    else:
        st.error(f"Failed to create ticket: {response.text}")
        return None, None

# Fetch ticket status
def fetch_ticket_status(sys_id):
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident/{sys_id}"
    headers = {"Content-Type": "application/json"}
    response = requests.get(url, auth=(SERVICENOW_USERNAME, SERVICENOW_PASSWORD), headers=headers)
    if response.status_code == 200:
        return response.json()["result"]["state"]
    return None

# Send email
def send_email_notification(to_email, subject, body):
    try:
        msg = MIMEMultipart()
        msg["From"] = SMTP_EMAIL
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(SMTP_EMAIL, SMTP_PASSWORD)
        server.send_message(msg)
        server.quit()
    except Exception as e:
        st.error(f"Email error: {e}")

# Streamlit UI
st.title("🚀 ServiceNow AI Agent with LangChain")
st.write("Submit an issue and get automatic email notifications on ticket updates.")

user_email = st.text_input("Enter your email")
subject = st.text_input("Issue Title")
description = st.text_area("Describe your issue")

if st.button("Create Incident"):
    if not user_email or not subject or not description:
        st.warning("Please fill all fields.")
    else:
        ai_title = llm.invoke([HumanMessage(content=f"Summarize issue title: {subject} - {description}")])
        st.write(f"AI-Optimized Title: {ai_title.content}")

        ticket_number, sys_id = create_snow_ticket(ai_title.content, description, user_email)
        if ticket_number:
            st.success(f"Incident {ticket_number} created successfully!")
            st.session_state["sys_id"] = sys_id
            st.session_state["ticket_number"] = ticket_number
            send_email_notification(user_email, "Incident Created", f"Your ServiceNow Incident {ticket_number} has been created.")

if "sys_id" in st.session_state:
    if st.button("Check Ticket Status"):
        current_status = fetch_ticket_status(st.session_state["sys_id"])
        if current_status:
            st.info(f"📌 Current Status: {current_status}")
            send_email_notification(user_email, f"Incident {st.session_state['ticket_number']} Status", f"Your incident status is currently: {current_status}")
        else:
            st.warning("Unable to fetch the latest status.")
