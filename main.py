# main.py
import os
import time
import requests
import smtplib
import streamlit as st
from email.mime.text import MIMEText

# --- LangChain import attempts (non-fatal) ---
USE_LLM = True
llm_client = None
try:
    # preferred for some setups
    from langchain_openai import ChatOpenAI
    llm_client = ("langchain_openai", ChatOpenAI)
except Exception:
    try:
        # older/other setups
        from langchain.chat_models import ChatOpenAI
        llm_client = ("langchain", ChatOpenAI)
    except Exception:
        llm_client = None
        USE_LLM = False

# -----------------------
# Load secrets via Streamlit
# -----------------------
# Expected keys in .streamlit/secrets.toml (example earlier)
# SERVICENOW_INSTANCE, SERVICENOW_USERNAME, SERVICENOW_PASSWORD
# SMTP_SERVER, SMTP_PORT, SMTP_EMAIL, SMTP_PASSWORD
# GEMINI_API_KEY or OPENAI_API_KEY (optional)
# DRY_RUN, SKIP_LLM (optional boolean-like)

def sget(key, default=None):
    # tolerant access for nested or top-level keys
    try:
        return st.secrets[key]
    except Exception:
        # Maybe nested structure used (servicenow.instance etc.)
        # Try top-level fallback
        return os.getenv(key, default)

# ServiceNow credentials (allow both names used previously)
SERVICENOW_INSTANCE = sget("SERVICENOW_INSTANCE") or sget("SERVICENOW_INSTANCE")
SERVICENOW_USER = sget("SERVICENOW_USERNAME") or sget("SERVICENOW_USER")
SERVICENOW_PASS = sget("SERVICENOW_PASSWORD") or sget("SERVICENOW_PASS")

# Email / SMTP
SMTP_SERVER = sget("SMTP_SERVER") or sget("SMTP_HOST") or "smtp.gmail.com"
SMTP_PORT = int(sget("SMTP_PORT") or sget("SMTP_PORT", 587) or 587)
SMTP_EMAIL = sget("SMTP_EMAIL") or sget("FROM_EMAIL")
SMTP_PASSWORD = sget("SMTP_PASSWORD") or sget("SMTP_PASS") or sget("EMAIL_PASS")

# App flags
DRY_RUN = str(sget("DRY_RUN", "false")).lower() in ("1", "true", "yes", "y")
SKIP_LLM = str(sget("SKIP_LLM", "false")).lower() in ("1", "true", "yes", "y")

# Optional LLM keys
OPENAI_API_KEY = sget("OPENAI_API_KEY") or sget("OPENAI") or None
GEMINI_API_KEY = sget("GEMINI_API_KEY") or None

# Status mapping (ServiceNow codes -> labels)
STATUS_MAPPING = {
    "1": "New",
    "2": "In Progress",
    "3": "On Hold",
    "6": "Resolved",
    "7": "Closed",
    "8": "Canceled",
}

# -----------------------
# Helper functions
# -----------------------
def summarize_issue(subject: str, body: str) -> str:
    """Return a short summary string using LangChain if available, else fallback."""
    if DRY_RUN or SKIP_LLM or not llm_client:
        # simple fallback summary
        txt = (subject.strip() or "") + " - " + (body.strip() or "")
        return txt[:120] if txt else "User reported issue"
    try:
        libname, ClientClass = llm_client
        # instantiate LLM with whichever key we have
        kwargs = {}
        if libname == "langchain_openai":
            if OPENAI_API_KEY:
                kwargs["api_key"] = OPENAI_API_KEY
        else:
            if OPENAI_API_KEY:
                kwargs["api_key"] = OPENAI_API_KEY
        client = ClientClass(model="gpt-3.5-turbo", temperature=0, **kwargs)
        prompt = (
            "You are an IT assistant. Create a one-line short description (<=120 chars) for a ServiceNow incident.\n\n"
            f"Subject: {subject}\n\nDetails: {body}\n\nShort summary:"
        )
        # prefer .invoke if exists, else try call
        if hasattr(client, "invoke"):
            resp = client.invoke(prompt)
            content = getattr(resp, "content", None) or str(resp)
        else:
            # some LangChain LLMs accept a string call
            resp = client(prompt)
            # resp may be object or string
            content = getattr(resp, "content", None) or getattr(resp, "text", None) or str(resp)
        summary = (content or "").strip().splitlines()[0]
        return summary[:120] if summary else (subject[:120] or "User reported issue")
    except Exception as e:
        # fallback
        st.warning(f"LLM summarization unavailable, using fallback summary. ({e})")
        txt = (subject.strip() or "") + " - " + (body.strip() or "")
        return txt[:120] if txt else "User reported issue"

def create_incident(short_desc: str, description: str):
    """Create ServiceNow incident and return dict. In DRY_RUN mode, simulate."""
    if DRY_RUN:
        sim = {
            "number": "INC" + str(int(time.time()))[-7:],
            "sys_id": "simulated_sys_id",
            "short_description": short_desc,
            "description": description
        }
        st.info("[DRY_RUN] Simulated incident created.")
        return sim

    if not (SERVICENOW_INSTANCE and SERVICENOW_USER and SERVICENOW_PASS):
        raise RuntimeError("Missing ServiceNow configuration in secrets.")

    url = f"{SERVICENOW_INSTANCE.rstrip('/')}/api/now/table/incident"
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    payload = {"short_description": short_desc, "description": description}
    r = requests.post(url, auth=(SERVICENOW_USER, SERVICENOW_PASS), headers=headers, json=payload, timeout=30)
    if r.status_code in (200, 201):
        return r.json().get("result")
    else:
        raise RuntimeError(f"ServiceNow create failed: {r.status_code} {r.text}")

def get_incident_status_by_sysid(sys_id: str):
    """Return human-friendly status label or None"""
    if DRY_RUN:
        # simulate status progression based on epoch seconds
        s = int(time.time()) % 10
        if s < 4:
            return "New"
        if s < 7:
            return "In Progress"
        return "Resolved"
    if not (SERVICENOW_INSTANCE and SERVICENOW_USER and SERVICENOW_PASS):
        raise RuntimeError("Missing ServiceNow configuration in secrets.")
    url = f"{SERVICENOW_INSTANCE.rstrip('/')}/api/now/table/incident/{sys_id}"
    r = requests.get(url, auth=(SERVICENOW_USER, SERVICENOW_PASS), timeout=20)
    if r.status_code == 200:
        res = r.json().get("result", {})
        code = str(res.get("state", ""))
        return STATUS_MAPPING.get(code, f"Unknown ({code})")
    return None

def send_email(to_email: str, subject: str, body: str):
    """Send email via SMTP. Returns True/False."""
    if DRY_RUN:
        st.info(f"[DRY_RUN] Would send email to {to_email}: {subject}")
        return True
    if not (SMTP_SERVER and SMTP_PORT and SMTP_EMAIL and SMTP_PASSWORD):
        st.warning("SMTP config missing; cannot send email.")
        return False
    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = SMTP_EMAIL
        msg["To"] = to_email
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=30) as server:
            server.starttls()
            server.login(SMTP_EMAIL, SMTP_PASSWORD)
            server.sendmail(SMTP_EMAIL, [to_email], msg.as_string())
        return True
    except Exception as e:
        st.error(f"Failed to send email: {e}")
        return False

# -----------------------
# Streamlit UI
# -----------------------
st.set_page_config(page_title="ServiceNow AI Agent", layout="centered")
st.title("ServiceNow + LangChain Automated Incident Creator")

st.markdown(
    "Fill the form below to create a ServiceNow incident. "
    "The app will summarize the issue using LangChain (if available) and then create the ticket."
)

with st.form("incident_form"):
    caller_email = st.text_input("Your Email", value="")
    subject = st.text_input("Subject", value="")
    body = st.text_area("Issue details / email body", height=200)
    enable_auto_refresh = st.checkbox("Auto-check status every 60s (safe refresh)", value=False)
    submit = st.form_submit_button("Create Incident")

# session state to store ticket info and last known status
if "ticket" not in st.session_state:
    st.session_state.ticket = None
if "last_status" not in st.session_state:
    st.session_state.last_status = None

# submit handler
if submit:
    if not caller_email or not subject or not body:
        st.error("Please fill in your email, subject and body.")
    else:
        with st.spinner("Generating summary (LangChain)..."):
            summary = summarize_issue(subject, body) if not SKIP_LLM else (subject[:120] or body[:120])
        st.write("**AI Short Summary:**", summary)
        with st.spinner("Creating incident in ServiceNow..."):
            try:
                incident = create_incident(summary, body)
            except Exception as e:
                st.error(f"Failed to create incident: {e}")
                incident = None
        if incident:
            st.success(f"Incident created: {incident.get('number')}")
            st.session_state.ticket = {"number": incident.get("number"), "sys_id": incident.get("sys_id")}
            st.session_state.last_status = None
            # send confirmation email
            send_email(
                caller_email,
                f"Incident Created: {incident.get('number')}",
                f"Hello,\n\nYour incident has been created.\n\nIncident Number: {incident.get('number')}\n"
                f"Short Description: {incident.get('short_description')}\n\nYou can view it here: {SERVICENOW_INSTANCE.rstrip('/')}/nav_to.do?uri=incident.do?sys_id={incident.get('sys_id')}\n\nThanks."
            )
            st.info("A confirmation email was sent. Use 'Check Status' to get updates (or enable auto-check).")

# display ticket panel
if st.session_state.ticket:
    st.markdown("---")
    st.subheader("Tracked Incident")
    st.write("Incident number:", st.session_state.ticket["number"])
    st.write("sys_id:", st.session_state.ticket["sys_id"])

    # auto-refresh control
    if enable_auto_refresh:
        st.autorefresh(interval=60_000, key="auto_poll")

    if st.button("Check Status"):
        try:
            status = get_incident_status_by_sysid(st.session_state.ticket["sys_id"])
        except Exception as e:
            st.error(f"Status fetch failed: {e}")
            status = None
        if status:
            st.info(f"Current status: {status}")
            # send email if status changed
            if st.session_state.last_status is None:
                # first time we check after create: send update and set last_status
                send_email(
                    caller_email,
                    f"Incident {st.session_state.ticket['number']} status: {status}",
                    f"Your incident {st.session_state.ticket['number']} is currently: {status}.\n\nLink: {SERVICENOW_INSTANCE.rstrip('/')}/nav_to.do?uri=incident.do?sys_id={st.session_state.ticket['sys_id']}"
                )
                st.session_state.last_status = status
            elif status != st.session_state.last_status:
                # changed -> notify and update
                send_email(
                    caller_email,
                    f"Incident {st.session_state.ticket['number']} status update: {status}",
                    f"Your incident {st.session_state.ticket['number']} status changed to: {status}.\n\nLink: {SERVICENOW_INSTANCE.rstrip('/')}/nav_to.do?uri=incident.do?sys_id={st.session_state.ticket['sys_id']}"
                )
                st.success(f"Status changed: {st.session_state.last_status} -> {status}")
                st.session_state.last_status = status
            else:
                st.write("No status change since last check.")

            # if resolved/closed, send feedback survey email
            if status and status.lower() in ("resolved", "closed"):
                send_email(
                    caller_email,
                    f"Feedback Request: Incident {st.session_state.ticket['number']}",
                    f"Your incident {st.session_state.ticket['number']} is {status}. Please give feedback: [survey link here]"
                )
                st.success("Feedback email sent. Monitoring stopped.")
                # stop auto refresh if any
                try:
                    st.session_state.auto_on = False
                except Exception:
                    pass
        else:
            st.warning("Could not retrieve status. Try again later.")
else:
    st.info("No incident being tracked. Create one above.")

# small footer
st.markdown("---")
st.caption("Notes: LangChain summarization used if available. Use DRY_RUN=true in secrets to simulate.")
