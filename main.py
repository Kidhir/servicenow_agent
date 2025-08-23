import os
import re
import json
import requests
import streamlit as st

# LangChain
from langchain.agents import initialize_agent, Tool

# Prefer Gemini if key exists; else OpenAI
LLM_PROVIDER = None
try:
    from langchain_google_genai import ChatGoogleGenerativeAI
    if os.getenv("GEMINI_API_KEY") or "GEMINI_API_KEY" in st.secrets:
        LLM_PROVIDER = "gemini"
except Exception:
    pass

try:
    # langchain>=0.2 uses this import path for OpenAI chat model
    from langchain_openai import ChatOpenAI
    if (os.getenv("OPENAI_API_KEY") or "OPENAI_API_KEY" in st.secrets) and not LLM_PROVIDER:
        LLM_PROVIDER = "openai"
except Exception:
    ChatOpenAI = None

# -----------------------------
# Streamlit page + secrets
# -----------------------------
st.set_page_config(page_title="ServiceNow AI Agent", page_icon="🧰", layout="centered")
st.title("🧰 ServiceNow AI Agent (LangChain + Auto-Assign)")

# Required secrets
def sget(key, default=""):
    # st.secrets first, then env fallback
    if key in st.secrets:
        return st.secrets[key]
    return os.getenv(key, default)

SERVICENOW_INSTANCE = sget("SERVICENOW_INSTANCE").rstrip("/")
SERVICENOW_USER = sget("SERVICENOW_USER")
SERVICENOW_PASS = sget("SERVICENOW_PASS")

ASSIGNED_TO_DEFAULT = sget("ASSIGNED_TO", "").strip()            # user sys_id OR name
ASSIGNMENT_GROUP_DEFAULT = sget("ASSIGNMENT_GROUP", "").strip()  # group sys_id OR name

OPENAI_API_KEY = sget("OPENAI_API_KEY", "")
GEMINI_API_KEY = sget("GEMINI_API_KEY", "")

if not LLM_PROVIDER:
    st.stop()  # Fail fast with helpful message
st.caption(f"Model provider: **{LLM_PROVIDER.upper()}**")

# -----------------------------
# Build LLM + Agent
# -----------------------------
def build_llm():
    if LLM_PROVIDER == "gemini":
        return ChatGoogleGenerativeAI(model="gemini-2.0-flash", temperature=0.2, google_api_key=GEMINI_API_KEY)
    return ChatOpenAI(model="gpt-4o-mini", temperature=0.2, api_key=OPENAI_API_KEY)

# -----------------------------
# ServiceNow helpers
# -----------------------------
HEX32 = re.compile(r"^[0-9a-f]{32}$", re.IGNORECASE)

def snow_get(url, params=None):
    r = requests.get(url, auth=(SERVICENOW_USER, SERVICENOW_PASS), params=params, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"GET {url} failed {r.status_code}: {r.text}")
    return r.json()

def snow_post(url, payload):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    r = requests.post(url, auth=(SERVICENOW_USER, SERVICENOW_PASS), headers=headers, json=payload, timeout=30)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"POST {url} failed {r.status_code}: {r.text}")
    return r.json()

def resolve_user_sys_id(identifier: str | None) -> str | None:
    """Accepts sys_id or a human name/username; returns sys_id or None."""
    if not identifier:
        return None
    if HEX32.match(identifier):
        return identifier
    # Try username match first, then name contains
    base = f"{SERVICENOW_INSTANCE}/api/now/table/sys_user"
    # username exact
    try:
        data = snow_get(base, params={"sysparm_query": f"user_name={identifier}", "sysparm_limit": 1})
        res = data.get("result", [])
        if res:
            return res[0]["sys_id"]
    except Exception:
        pass
    # full name contains
    data = snow_get(base, params={"sysparm_query": f"nameLIKE{identifier}", "sysparm_limit": 1})
    res = data.get("result", [])
    return res[0]["sys_id"] if res else None

def resolve_group_sys_id(identifier: str | None) -> str | None:
    """Accepts sys_id or group name; returns sys_id or None."""
    if not identifier:
        return None
    if HEX32.match(identifier):
        return identifier
    base = f"{SERVICENOW_INSTANCE}/api/now/table/sys_user_group"
    data = snow_get(base, params={"sysparm_query": f"nameLIKE{identifier}", "sysparm_limit": 1})
    res = data.get("result", [])
    return res[0]["sys_id"] if res else None

def sn_create_incident(short_description: str,
                       description: str,
                       priority: str | None = None,
                       assigned_to: str | None = None,
                       assignment_group: str | None = None) -> dict:
    """Create incident; accepts assignment as sys_id or name."""
    if not (SERVICENOW_INSTANCE and SERVICENOW_USER and SERVICENOW_PASS):
        raise RuntimeError("Missing ServiceNow credentials in secrets.")

    payload = {
        "short_description": short_description,
        "description": description,
    }
    if priority:
        # Accept text or numeric 1..5
        pmap = {"critical": "1", "high": "2", "medium": "3", "low": "4"}
        payload["priority"] = pmap.get(priority.lower(), priority)

    # Resolve explicit assignment first, else defaults
    user_val = assigned_to or ASSIGNED_TO_DEFAULT or ""
    grp_val  = assignment_group or ASSIGNMENT_GROUP_DEFAULT or ""

    # Resolve to sys_ids if provided as names
    user_sys_id = resolve_user_sys_id(user_val) if user_val else None
    group_sys_id = resolve_group_sys_id(grp_val) if grp_val else None

    if user_sys_id:
        payload["assigned_to"] = user_sys_id
    if group_sys_id:
        payload["assignment_group"] = group_sys_id

    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident"
    result = snow_post(url, payload)["result"]
    return {
        "number": result.get("number"),
        "sys_id": result.get("sys_id"),
        "short_description": result.get("short_description"),
        "assigned_to": result.get("assigned_to"),
        "assignment_group": result.get("assignment_group"),
    }

def sn_get_status_by_sys_id(sys_id: str) -> dict:
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident/{sys_id}"
    res = snow_get(url)["result"]
    return _status_payload(res)

def sn_get_status_by_number(number: str) -> dict:
    url = f"{SERVICENOW_INSTANCE}/api/now/table/incident"
    data = snow_get(url, params={"sysparm_query": f"number={number}", "sysparm_limit": 1})
    results = data.get("result", [])
    if not results:
        raise RuntimeError(f"Incident {number} not found.")
    return _status_payload(results[0])

STATUS_MAP = {"1": "New", "2": "In Progress", "3": "On Hold", "6": "Resolved", "7": "Closed", "8": "Canceled"}
def _status_payload(result: dict) -> dict:
    code = str(result.get("state", ""))
    return {
        "number": result.get("number"),
        "sys_id": result.get("sys_id"),
        "state": STATUS_MAP.get(code, f"Unknown ({code})"),
        "short_description": result.get("short_description", ""),
        "assigned_to": result.get("assigned_to", ""),
        "assignment_group": result.get("assignment_group", ""),
        "updated_on": result.get("sys_updated_on", ""),
    }

# -----------------------------
# Agent tools (MUST use tools)
# -----------------------------
def tool_create_incident(input_json: str) -> str:
    """
    Create a ServiceNow incident.
    Input: JSON with keys:
      short_description (str), description (str),
      priority (optional: low|medium|high|critical|1..5),
      assigned_to (optional: sys_id or name),
      assignment_group (optional: sys_id or name)
    Returns JSON string with number, sys_id, etc.
    """
    try:
        data = json.loads(input_json)
    except Exception:
        # fallback: treat whole string as a short_description/description
        data = {"short_description": input_json[:80], "description": input_json}

    created = sn_create_incident(
        short_description=data.get("short_description") or data.get("title") or "No title",
        description=data.get("description") or data.get("short_description") or "No description",
        priority=data.get("priority"),
        assigned_to=data.get("assigned_to"),
        assignment_group=data.get("assignment_group"),
    )
    return json.dumps(created)

def tool_get_status(input_json: str) -> str:
    """
    Get incident status by {"number": "INC..."} or {"sys_id": "..."} or raw string number.
    """
    try:
        data = json.loads(input_json)
    except Exception:
        data = {"number": input_json.strip()}

    if "sys_id" in data and data["sys_id"]:
        status = sn_get_status_by_sys_id(data["sys_id"])
    else:
        status = sn_get_status_by_number(data.get("number", ""))

    return json.dumps(status)

def build_agent():
    llm = build_llm()
    tools = [
        Tool(
            name="CreateServiceNowIncident",
            func=tool_create_incident,
            description=("Create a ServiceNow incident. "
                         "ALWAYS call this tool to create incidents. "
                         "Input must be JSON with keys short_description, description, "
                         "optional priority, assigned_to, assignment_group."),
        ),
        Tool(
            name="GetIncidentStatus",
            func=tool_get_status,
            description=("Get a ServiceNow incident status. "
                         "Input JSON: {'number':'INC...'} or {'sys_id':'...'}"),
        ),
    ]
    return initialize_agent(
        tools=tools,
        llm=llm,
        agent="zero-shot-react-description",
        verbose=False
    )

# -----------------------------
# UI: Create & Status tabs
# -----------------------------
with st.expander("Environment (read-only)", expanded=False):
    st.code(
        f"SERVICENOW_INSTANCE = {SERVICENOW_INSTANCE or '(missing)'}\n"
        f"ASSIGNED_TO (default) = {ASSIGNED_TO_DEFAULT or '(not set)'}\n"
        f"ASSIGNMENT_GROUP (default) = {ASSIGNMENT_GROUP_DEFAULT or '(not set)'}\n",
        language="bash"
    )

tab_create, tab_status = st.tabs(["Create Incident", "Check Status"])

with tab_create:
    st.subheader("Create a new incident")
    c1, c2 = st.columns(2)
    with c1:
        title = st.text_input("Short Description / Title", placeholder="e.g., VPN not connecting")
        priority = st.selectbox("Priority (optional)", ["", "Low", "Medium", "High", "Critical"], index=0)
    with c2:
        assign_mode = st.selectbox(
            "Assignment override (optional)",
            ["Use defaults (secrets)", "Assign to user", "Assign to group"],
            index=0
        )
        user_val = st.text_input("User (sys_id or name)", disabled=assign_mode != "Assign to user")
        group_val = st.text_input("Group (sys_id or name)", disabled=assign_mode != "Assign to group")

    description = st.text_area("Detailed Description", placeholder="Describe the issue in detail...")

    if st.button("Create Incident with Agent", type="primary", use_container_width=True):
        if not title and not description:
            st.error("Please enter at least a title or description.")
        elif not (SERVICENOW_INSTANCE and SERVICENOW_USER and SERVICENOW_PASS):
            st.error("Missing ServiceNow credentials in secrets.")
        else:
            try:
                agent = build_agent()
                payload = {
                    "short_description": title or (description[:80] if description else "No title"),
                    "description": description or title or "No description",
                }
                if priority:
                    payload["priority"] = priority
                if assign_mode == "Assign to user" and user_val.strip():
                    payload["assigned_to"] = user_val.strip()
                if assign_mode == "Assign to group" and group_val.strip():
                    payload["assignment_group"] = group_val.strip()

                instruction = (
                    "You MUST use tools. Call CreateServiceNowIncident with exactly the JSON below. "
                    "Return only the tool's JSON output."
                )
                prompt = f"{instruction}\n\n{json.dumps(payload)}"
                result = agent.run(prompt)
                try:
                    created = json.loads(result)
                except Exception:
                    created = {"raw": result}

                st.success("Incident created.")
                st.json(created)
                if isinstance(created, dict) and created.get("sys_id"):
                    link = f"{SERVICENOW_INSTANCE}/nav_to.do?uri=incident.do?sys_id={created['sys_id']}"
                    st.markdown(f"[Open in ServiceNow]({link})")

            except Exception as e:
                st.error(f"Creation failed: {e}")

with tab_status:
    st.subheader("Check incident status")
    mode = st.radio("Lookup by", ["Incident number (INC…)", "sys_id"], horizontal=True)
    if mode == "Incident number (INC…)":
        number = st.text_input("Incident number", placeholder="INC0012345")
        lookup = {"number": number.strip()} if number.strip() else None
    else:
        sys_id = st.text_input("sys_id", placeholder="32-char sys_id")
        lookup = {"sys_id": sys_id.strip()} if sys_id.strip() else None

    if st.button("Get Status with Agent", use_container_width=True):
        if not lookup:
            st.warning("Enter a value to look up.")
        else:
            try:
                agent = build_agent()
                instruction = (
                    "You MUST use tools. Call GetIncidentStatus with exactly the JSON below. "
                    "Return only the tool's JSON output."
                )
                prompt = f"{instruction}\n\n{json.dumps(lookup)}"
                result = agent.run(prompt)
                try:
                    status = json.loads(result)
                except Exception:
                    status = {"raw": result}
                st.json(status)
                if isinstance(status, dict) and status.get("sys_id"):
                    link = f"{SERVICENOW_INSTANCE}/nav_to.do?uri=incident.do?sys_id={status['sys_id']}"
                    st.markdown(f"[Open in ServiceNow]({link})")
            except Exception as e:
                st.error(f"Lookup failed: {e}")
