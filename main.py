# main.py
# Streamlit + LangChain Agent + ServiceNow + Auto-Assign

import os
import json
import requests
import streamlit as st
from dotenv import load_dotenv

# ---- LangChain LLMs ----
from langchain.agents import initialize_agent, Tool
from langchain.schema import AIMessage, HumanMessage

# Prefer Gemini if provided, else OpenAI
USE_GEMINI = False
try:
    from langchain_google_genai import ChatGoogleGenerativeAI
    USE_GEMINI = True if os.getenv("GEMINI_API_KEY") else False
except Exception:
    USE_GEMINI = False

try:
    from langchain.chat_models import ChatOpenAI  # langchain < 0.2
except Exception:
    ChatOpenAI = None

# --------------------------------
# Load environment configuration
# --------------------------------
load_dotenv()

SERVICENOW_INSTANCE = os.getenv("SERVICENOW_INSTANCE", "").rstrip("/")
SERVICENOW_USER = os.getenv("SERVICENOW_USER", "")
SERVICENOW_PASS = os.getenv("SERVICENOW_PASS", "")

# Auto-assignment (use ONE of the two; both optional)
ASSIGNED_TO_ENV = os.getenv("ASSIGNED_TO", "").strip()            # user sys_id
ASSIGNMENT_GROUP_ENV = os.getenv("ASSIGNMENT_GROUP", "").strip()  # group sys_id

# Optional email (not required for this screen)
FROM_EMAIL = os.getenv("FROM_EMAIL", "")
EMAIL_PASS = os.getenv("EMAIL_PASS", "")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))

# Status mapping
STATUS_MAPPING = {
    "1": "New",
    "2": "In Progress",
    "3": "On Hold",
    "6": "Resolved",
    "7": "Closed",
    "8": "Canceled"
}

# -----------------------------
# ServiceNow helper functions
# -----------------------------
def sn_create_incident(short_description: str,
                       description: str,
                       priority: str | None = None,
                       assigned_to: str | None = None,
                       assignment_group: str | None = None) -> dict:
    """Create a ServiceNow incident and (optionally) auto-assign to user or group."""
    if not (SERVICENOW_INSTANCE and SERVICENOW_USER and SERVICENOW_PASS):
        raise RuntimeError("Missing ServiceNow configuration in environment.")

    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident"
    headers = {"Content-Type": "application/json"}

    payload = {
        "short_description": short_description,
        "description": description,
    }
    if priority:
        # SNOW priority is often 1..5; map common text values
        pr_map = {"critical": "1", "high": "2", "medium": "3", "low": "4"}
        payload["priority"] = pr_map.get(priority.lower(), priority)

    # Apply assignment from parameters; if absent, fall back to env
    if assigned_to:
        payload["assigned_to"] = assigned_to
    elif assignment_group:
        payload["assignment_group"] = assignment_group
    else:
        if ASSIGNED_TO_ENV:
            payload["assigned_to"] = ASSIGNED_TO_ENV
        elif ASSIGNMENT_GROUP_ENV:
            payload["assignment_group"] = ASSIGNMENT_GROUP_ENV
        # else: leave unassigned (SNOW rules may assign)

    resp = requests.post(url, auth=(SERVICENOW_USER, SERVICENOW_PASS),
                         headers=headers, json=payload, timeout=30)
    if resp.status_code != 201:
        raise RuntimeError(f"ServiceNow create failed: {resp.status_code} {resp.text}")

    return resp.json()["result"]  # contains number, sys_id, etc.


def sn_get_status_by_sys_id(sys_id: str) -> dict:
    """Get status by sys_id."""
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident/{sys_id}"
    resp = requests.get(url, auth=(SERVICENOW_USER, SERVICENOW_PASS), timeout=30)
    if resp.status_code != 200:
        raise RuntimeError(f"ServiceNow get failed: {resp.status_code} {resp.text}")
    result = resp.json()["result"]
    state_code = str(result.get("state", ""))
    return {
        "number": result.get("number"),
        "sys_id": result.get("sys_id"),
        "state": STATUS_MAPPING.get(state_code, f"Unknown ({state_code})"),
        "short_description": result.get("short_description", ""),
        "assigned_to": result.get("assigned_to", ""),
        "assignment_group": result.get("assignment_group", "")
    }


def sn_get_status_by_number(number: str) -> dict:
    """Get status by incident number (e.g., INC0012345)."""
    url = (
        f"{SERVICENOW_INSTANCE}/api/now/table/incident"
        f"?sysparm_query=number={number}&sysparm_limit=1"
    )
    resp = requests.get(url, auth=(SERVICENOW_USER, SERVICENOW_PASS), timeout=30)
    if resp.status_code != 200:
        raise RuntimeError(f"ServiceNow get failed: {resp.status_code} {resp.text}")
    results = resp.json().get("result", [])
    if not results:
        raise RuntimeError(f"Incident {number} not found.")
    result = results[0]
    state_code = str(result.get("state", ""))
    return {
        "number": result.get("number"),
        "sys_id": result.get("sys_id"),
        "state": STATUS_MAPPING.get(state_code, f"Unknown ({state_code})"),
        "short_description": result.get("short_description", ""),
        "assigned_to": result.get("assigned_to", ""),
        "assignment_group": result.get("assignment_group", "")
    }

# ------------------------------------------------
# LangChain tools (the agent MUST use these tools)
# ------------------------------------------------
def tool_create_incident(input_str: str) -> str:
    """
    Create an incident from a JSON instruction. Expected JSON keys:
    short_description (str), description (str),
    priority (optional str: low|medium|high|critical|1..5),
    assigned_to (optional sys_id), assignment_group (optional sys_id).
    """
    try:
        data = json.loads(input_str) if input_str.strip().startswith("{") else {}
    except Exception:
        data = {}

    short_description = data.get("short_description") or data.get("title") or data.get("summary")
    description = data.get("description") or short_description
    priority = data.get("priority")

    assigned_to = data.get("assigned_to")
    assignment_group = data.get("assignment_group")

    if not short_description:
        # As a fallback, use the whole text as short_description
        short_description = input_str.strip()[:100]
        description = input_str.strip()

    incident = sn_create_incident(
        short_description=short_description,
        description=description,
        priority=priority,
        assigned_to=assigned_to,
        assignment_group=assignment_group
    )
    # Return compact JSON string (agents prefer strings)
    return json.dumps({
        "number": incident.get("number"),
        "sys_id": incident.get("sys_id"),
        "short_description": incident.get("short_description"),
        "assigned_to": incident.get("assigned_to"),
        "assignment_group": incident.get("assignment_group")
    })


def tool_get_status(input_str: str) -> str:
    """
    Get incident status. Accepts either JSON {"sys_id":"..."} or {"number":"..."} or a raw string (treated as number).
    """
    data = {}
    try:
        data = json.loads(input_str) if input_str.strip().startswith("{") else {}
    except Exception:
        data = {}

    if "sys_id" in data:
        status = sn_get_status_by_sys_id(data["sys_id"])
    else:
        number = data.get("number") or input_str.strip()
        status = sn_get_status_by_number(number)

    return json.dumps(status)

# -----------------------
# Initialize the LLM/Agent
# -----------------------
def build_llm():
    if USE_GEMINI:
        return ChatGoogleGenerativeAI(model="gemini-2.0-flash", temperature=0.2)
    if ChatOpenAI and os.getenv("OPENAI_API_KEY"):
        # Choose a lightweight model if desired, e.g., "gpt-4o-mini" if available
        return ChatOpenAI(model="gpt-4o-mini", temperature=0.2)
    raise RuntimeError("No LLM configured. Set GEMINI_API_KEY or OPENAI_API_KEY.")

def build_agent():
    llm = build_llm()
    tools = [
        Tool(
            name="CreateServiceNowIncident",
            func=tool_create_incident,
            description=(
                "Create a ServiceNow incident. "
                "Input must be JSON with keys: short_description, description, "
                "optional priority (low|medium|high|critical or 1..5), "
                "optional assigned_to (user sys_id), optional assignment_group (group sys_id). "
                "Always call this tool to create incidents."
            ),
        ),
        Tool(
            name="GetIncidentStatus",
            func=tool_get_status,
            description=(
                "Get a ServiceNow incident status by {number} or {sys_id}. "
                "Accepts JSON like {'number':'INC0012345'} or {'sys_id':'...'}."
            ),
        ),
    ]
    return initialize_agent(
        tools=tools,
        llm=llm,
        agent="zero-shot-react-description",
        verbose=False
    )

# -------------
# Streamlit UI
# -------------
st.set_page_config(page_title="ServiceNow AI Agent", page_icon="🧰", layout="centered")
st.title("🧰 ServiceNow AI Agent (LangChain + Auto-Assign)")

with st.expander("Environment / Assignment configuration", expanded=False):
    st.write("These are read from your environment (.env in Streamlit secrets).")
    st.code(
        f"SERVICENOW_INSTANCE = {SERVICENOW_INSTANCE or '(missing)'}\n"
        f"ASSIGNED_TO (user sys_id) = {ASSIGNED_TO_ENV or '(not set)'}\n"
        f"ASSIGNMENT_GROUP (group sys_id) = {ASSIGNMENT_GROUP_ENV or '(not set)'}\n",
        language="bash"
    )

tab_create, tab_status = st.tabs(["Create Incident", "Check Status"])

# --- Create Incident ---
with tab_create:
    st.subheader("Create a new incident")
    col1, col2 = st.columns(2)
    with col1:
        title = st.text_input("Short Description / Title", placeholder="e.g., VPN not connecting")
        priority = st.selectbox("Priority", ["", "Low", "Medium", "High", "Critical"], index=0)
    with col2:
        assignment_mode = st.selectbox(
            "Assignment mode",
            ["Use defaults (env)", "Assign to user (sys_id)", "Assign to group (sys_id)"],
            index=0
        )
        user_sys_id = st.text_input("User sys_id (if assigning to user)", value="", disabled=assignment_mode != "Assign to user (sys_id)")
        group_sys_id = st.text_input("Group sys_id (if assigning to group)", value="", disabled=assignment_mode != "Assign to group (sys_id)")

    description = st.text_area("Detailed Description", placeholder="Describe the issue in detail...")

    if st.button("Create Incident with Agent", type="primary", use_container_width=True):
        if not title and not description:
            st.error("Please provide at least a title or a description.")
        elif not (SERVICENOW_INSTANCE and SERVICENOW_USER and SERVICENOW_PASS):
            st.error("ServiceNow credentials are missing. Set SERVICENOW_* environment variables.")
        else:
            try:
                agent = build_agent()
                # Build JSON the agent will pass to the tool; we still require the agent to call the tool.
                payload = {
                    "short_description": title or (description[:80] if description else "No title"),
                    "description": description or title or "No description",
                }
                if priority:
                    payload["priority"] = priority

                if assignment_mode == "Assign to user (sys_id)" and user_sys_id.strip():
                    payload["assigned_to"] = user_sys_id.strip()
                elif assignment_mode == "Assign to group (sys_id)" and group_sys_id.strip():
                    payload["assignment_group"] = group_sys_id.strip()
                # else: fall back to env inside the tool

                user_instruction = (
                    "You are an assistant that MUST use tools. "
                    "Create a ServiceNow incident using the CreateServiceNowIncident tool. "
                    "Pass the exact JSON I give you to the tool without adding extra keys. "
                    "After calling the tool, return only the tool result."
                )

                # We wrap the JSON as a string so the agent feeds it to the tool.
                tool_input_json = json.dumps(payload)
                prompt = (
                    f"{user_instruction}\n\n"
                    f"Use this JSON for the tool call:\n{tool_input_json}"
                )

                result = agent.run(prompt)
                # result is a JSON string from the tool
                try:
                    created = json.loads(result)
                except Exception:
                    created = {"raw": result}

                st.success("Incident created successfully.")
                st.json(created)
                if isinstance(created, dict) and "number" in created:
                    st.info(f"Incident Number: **{created['number']}**")

            except Exception as e:
                st.error(f"Creation failed: {e}")

# --- Check Status ---
with tab_status:
    st.subheader("Check incident status")
    mode = st.radio("Lookup by", ["Incident number (INC…)", "sys_id"], horizontal=True)
    if mode == "Incident number (INC…)":
        number = st.text_input("Incident number", placeholder="INC0012345")
        lookup_json = json.dumps({"number": number}) if number else ""
    else:
        sys_id = st.text_input("sys_id", placeholder="e.g., 15a1b3c4d5e6f7g8h9i0j1k2l3m4n5o")
        lookup_json = json.dumps({"sys_id": sys_id}) if sys_id else ""

    if st.button("Get Status with Agent", use_container_width=True):
        if not lookup_json:
            st.warning("Enter a value to check.")
        elif not (SERVICENOW_INSTANCE and SERVICENOW_USER and SERVICENOW_PASS):
            st.error("ServiceNow credentials are missing. Set SERVICENOW_* environment variables.")
        else:
            try:
                agent = build_agent()
                instruction = (
                    "You are an assistant that MUST use tools. "
                    "Fetch the incident status using the GetIncidentStatus tool and return only the tool result."
                )
                prompt = f"{instruction}\n\nUse this JSON for the tool call:\n{lookup_json}"
                result = agent.run(prompt)
                try:
                    status = json.loads(result)
                except Exception:
                    status = {"raw": result}
                st.json(status)
            except Exception as e:
                st.error(f"Lookup failed: {e}")
