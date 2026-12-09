"""Streamlit chat UI for the P38 Public Transport Journey Helper.

Run:  streamlit run app.py

The session id is kept in the URL (?session=...) so reloading the page or
restarting the app resumes the same conversation from SQLite (L5 memory).
"""
from __future__ import annotations

import json

import streamlit as st
from src.config import load_env

from src.conversation_manager import ConversationManager
from src.response_generator import describe_state

load_env()
st.set_page_config(page_title="Group 87 · P38 Journey Helper", page_icon="🚌", layout="wide")


@st.cache_resource
def get_manager() -> ConversationManager:
    return ConversationManager()


cm = get_manager()

# ---------------------------------------------------------------- session
sid = st.query_params.get("session")
if not sid:
    sid = cm.start_session()
    st.query_params["session"] = sid
else:
    cm.start_session(sid)

st.title("🚌 Public Transport Journey Helper")
st.caption("BITS Pilani WILP · Conversational AI · Group 87 · Project P38")
st.warning("All routes, timings and fares are **simulated demonstration data**, "
           "not live BMTC / Namma Metro information.", icon="⚠️")

# ---------------------------------------------------------------- sidebar: memory + tools
with st.sidebar:
    st.subheader("Session")
    st.code(sid)

    # Every stored session (MemoryManager.list_sessions), so an earlier conversation can be
    # reopened from the UI instead of editing the ?session= URL by hand. Switching only
    # changes the query parameter - the conversation itself is read back from SQLite.
    stored = cm.memory.list_sessions()
    if not any(s["session_id"] == sid for s in stored):      # brand-new, not yet written
        stored.insert(0, {"session_id": sid, "turns": 0, "last_active": ""})

    def _session_label(session_id: str) -> str:
        row = next(s for s in stored if s["session_id"] == session_id)
        when = row["last_active"][5:16].replace("T", " ") if row["last_active"] else "new"
        return f"{session_id} · {row['turns']} turn(s) · {when}"

    ids = [s["session_id"] for s in stored]
    picked = st.selectbox("Resume a session", ids, index=ids.index(sid),
                          format_func=_session_label)
    if picked != sid:
        st.query_params["session"] = picked
        st.rerun()

    c1, c2 = st.columns(2)
    if c1.button("New journey"):
        cm.handle(sid, "start a new journey")
        st.rerun()
    if c2.button("New session"):
        st.query_params["session"] = cm.start_session()
        st.rerun()

    state = cm.memory.get_state(sid)
    st.subheader("Trip context (L5 memory)")
    st.write(describe_state(state, cm.data.stop_names))
    with st.expander("Raw journey_state (SQLite)"):
        st.json({k: v for k, v in state.items() if k != "last_results"})

    st.subheader("Language understanding")
    if cm.nlu_mode == "llm":
        model = getattr(cm.llm_client, "model", None) or "not configured"
        st.markdown(f"Mode: **LLM** (`{model}`) with rule-based fallback")
        stats = cm.memory.llm_stats(sid)
        llm_calls = cm.memory.get_llm_calls(sid)
        if llm_calls:
            last = llm_calls[-1]
            if last["used_fallback"]:
                st.markdown(f"Last turn: **rules (fallback)** · `{last['error']}`")
            else:
                st.markdown(f"Last turn: **LLM** · {last['latency_ms']} ms")
            med = stats["llm_latency_median_ms"]
            st.caption(f"{stats['llm_calls']} LLM call(s) · {stats['llm_fallbacks']} fallback(s)"
                       + (f" · median {med} ms" if med is not None else ""))
    else:
        st.markdown("Mode: **rules** (set `NLU_MODE=llm` in `.env` to use the NVIDIA model)")

    st.subheader("Tool calls (L4)")
    calls = cm.memory.get_tool_calls(sid)[-8:]
    if not calls:
        st.caption("No tools called yet.")
    for c in reversed(calls):
        icon = "✅" if c["status"] == "ok" else "❌"
        st.markdown(f"{icon} turn {c['turn']} · `{c['tool_name']}` · {c['latency_ms']} ms")
        with st.expander("args / result", expanded=False):
            st.code(f"args: {c['args_json']}\nresult: {c['result_json']}", language="json")

    with st.expander("Journey history"):
        for j in cm.memory.get_journeys(sid):
            st.caption(f"{j['ts']} · {j['status']}")
            st.write(describe_state(j["journey"], cm.data.stop_names))

# ---------------------------------------------------------------- chat
history = cm.memory.get_history(sid, limit=100)
if not history:
    with st.chat_message("assistant"):
        st.markdown("Hi! Tell me where you want to go, e.g. *Majestic to Electronic City at 8:30 am*.")
for m in history:
    with st.chat_message(m["role"]):
        st.markdown(m["text"])

prompt = st.chat_input("Type your journey request…")
if prompt is not None:
    reply = cm.handle(sid, prompt)
    st.rerun()
