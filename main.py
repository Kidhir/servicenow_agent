import os
import time
import smtplib
import requests
import streamlit as st
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from langchain.chat_models import ChatOpenAI
from langchain.schema import HumanMessage
from dotenv import load_dotenv

# Load secrets from Streamlit
load_dotenv()

SERVICENOW_INSTANCE = st.secrets["SERVICENOW_INSTANCE"]
SERVICENOW_USERNAME = st.secrets["SERVICENOW_USERNAME"]
SERVICENOW_PASSWORD = st.secrets["SERVICENOW_PASSWORD"]
SMTP_SERVER = st.secrets["SMTP_SERVER"]
SMTP_PORT = st.secrets["SMTP_PORT"]
SMTP_EMAIL = st.secrets["SMTP_EMAIL"]
SMTP_PASSWORD = st.secrets["SMTP_PASSWORD"]

# LangChain LLM (OpenAI or Gemini)
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.2)

# Function to send email notification
def send_email(to_email, subject, body):
    try:
        msg = MIMEMultipart()
        msg["From"] = SMTP_EMAIL
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        server = smtplib.SMTP(SMTP_SERVER, int(SMTP_PORT))
        server.starttls()
        server.login(SMTP_EMAIL, SMTP_PASSWORD)
        server.sendmail(SMTP_EMAIL, to_email, msg.as_string())
        server.quit()
    except Exception as e:
        st.error(f"❌ Failed to send email: {e}")

# Create incident in ServiceNow
def create_incident(description, email):
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident"
    headers = {"Content-Type": "application/json"}
    data = {
        "short_description": description,
        "caller_id": email,
        "assignment_group": "Change Manager",  # Use sys_id for best results
        "assigned_to": "Change Management"     # Use sys_id if available
    }

    response = requests.post(url, auth=(SERVICENOW_USERNAME, SERVICENOW_PASSWORD),
                             headers=headers, json=data)

    if response.status_code == 201:
        result = response.json()["result"]
        incident_id = result["number"]

        send_email(
            email,
            f"Incident {incident_id} Created",
            f"Hello,\n\nYour incident has been successfully created in ServiceNow.\nIncident Number: {incident_id}\nStatus: {result['state']}\n\nWe’ll keep you updated!"
        )
        return incident_id
    else:
        st.error(f"Error creating incident: {response.text}")
        return None

# Poll ServiceNow for incident status changes
def monitor_incident(incident_id, email):
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident?sysparm_query=number={incident_id}"
    headers = {"Content-Type": "application/json"}
    current_status = None

    while True:
        response = requests.get(url, auth=(SERVICENOW_USERNAME, SERVICENOW_PASSWORD),
                                headers=headers)
        if response.status_code == 200:
            result = response.json()["result"]
            if len(result) > 0:
                status = result[0]["state"]
                if status != current_status:
                    current_status = status
                    send_email(
                        email,
                        f"Incident {incident_id} Update",
                        f"Hello,\n\nYour incident {incident_id} is now **{status}**.\n\nRegards,\nSupport Team"
                    )
                if status.lower() == "resolved":
                    break
        time.sleep(30)  # Poll every 30 sec

# Streamlit UI
st.title("🚀 AI-Powered ServiceNow Ticketing")
st.write("Create incidents, auto-assign them, and get email updates instantly!")

with st.form("ticket_form"):
    user_email = st.text_input("Your Email")
    issue = st.text_area("Describe your issue")
    submit = st.form_submit_button("Create Ticket")

if submit:
    with st.spinner("Creating your incident..."):
        # LangChain to extract clean description
        refined_desc = llm([HumanMessage(content=f"Summarize the issue: {issue}")]).content
        incident_id = create_incident(refined_desc, user_email)
        if incident_id:
            st.success(f"✅ Incident {incident_id} created successfully!")
            st.info("We'll email you status updates automatically.")
            monitor_incident(incident_id, user_email)
