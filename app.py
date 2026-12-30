"""Streamlit interface. Public visitors can send mock examples only."""

from datetime import datetime, timedelta
from html import escape
from zoneinfo import ZoneInfo

import streamlit as st

from repair.sandbox import SCENARIOS, simulate
from repair.scheduling import HOURS, window

st.set_page_config(page_title="Dispatch · Repair visits", page_icon="🔧", layout="wide")
st.markdown("""<style>
.block-container{max-width:1200px;padding:3.5rem 2rem}
h1{letter-spacing:-.04em} h3{letter-spacing:-.025em}
.label{font-size:12px;font-weight:700;color:#006d62;letter-spacing:1.6px}
.board{width:100%;font-size:14px;border-collapse:separate;border-spacing:4px}
.board td,.board th{padding:12px 8px;border:none;text-align:left}
.board td{background:#e2efea;border-radius:6px;line-height:1.65}
.board .empty{background:#f5f7f6;color:#596963;border:1px dashed #bacbc2}
.board .moved{background:#ffe8bb;color:#67430a}
.board .new{background:#dce9ff;color:#244e84}
.board small{display:block;font-size:12px;overflow-wrap:anywhere}
@media(max-width:650px){.block-container{padding:3rem .8rem}.board td,.board th{padding:7px 3px;font-size:12px}}
</style>""", unsafe_allow_html=True)

state = st.session_state
day = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)
if state.get("day") != day:
    state.clear()
    state.day = day
    state.history = []

def reset():
    state.clear()


def board(rows):
    technicians = ["Asha", "Ravi", "Neha"]
    booked = {(t, h): (v, name) for v, name, t, h in rows}
    table = "<table class='board'><tr><th>IST</th>" + "".join(
        f"<th>{t}</th>" for t in technicians) + "</tr>"
    for h in HOURS:
        table += f"<tr><th>{window(h)}</th>"
        for tech in technicians:
            if (tech, h) not in booked:
                table += "<td class='empty'>Available</td>"
                continue
            visit, name = booked[tech, h]
            new = visit.startswith("W")
            moved = not new and (visit, name, tech, h) not in state.initial
            style = "new" if new else "moved" if moved else ""
            label = "From waitlist" if new else visit + (" · Moved" if moved else "")
            table += f"<td class='{style}'><b>{escape(name)}</b><small>{escape(label)}</small></td>"
        table += "</tr>"
    st.markdown(table + "</table>", unsafe_allow_html=True)


if "rows" not in state:
    try:
        state.rows, state.waiting, _ = simulate([])
        state.initial = state.rows
    except Exception:
        st.error("The booking database is unavailable. Reload to retry.")
        st.stop()

head, action = st.columns([5, 1])
head.markdown("<div class='label'>DISPATCH &nbsp; / &nbsp; REPAIR VISITS</div>", unsafe_allow_html=True)
head.title("Tomorrow’s appointments")
head.caption(f"{day:%A, %d %B %Y} · India time · Mock calls only · Each session starts fresh")
action.button("Reset demo", on_click=reset, width="stretch")
reviews = [r for r in state.history if r["next_step"] == "human_review"]
work, review, log = st.tabs(["Dispatch", f"Human review ({len(reviews)})", "Call history"])
with work:
    left, right = st.columns([2, 3], gap="large")
    with left:
        st.subheader("Simulate a call")
        blocked = {r["visit_id"] for r in state.history if r["next_step"] == "stop_contact"}
        choices = {v: (name, t, h) for v, name, t, h in state.rows if v not in blocked}
        if choices:
            visit = st.selectbox("Visit", list(choices), format_func=lambda v: f"{v} · {choices[v][0]}")
            _, tech, current = choices[visit]
            st.caption(f"Booked with {tech} · {window(current)}")
            scenario = st.selectbox("Customer response", list(SCENARIOS))
            hour = current
            if scenario == "Reschedule":
                hour = st.selectbox("Requested time", [h for h in reversed(HOURS) if h != current],
                                    format_func=window)
            key, reply = SCENARIOS[scenario]
            if scenario in ("Confirm", "Reschedule"):
                reply = f"AC leak, near the library. Tomorrow {window(hour)}."
            st.caption(f"Key {key or '—'}  ·  {reply or scenario}")
            if st.button("Run call", type="primary", width="stretch", disabled=len(state.history)>=20):
                try:
                    rows, waiting, result = simulate(state.history, visit, scenario, hour)
                except Exception:
                    st.error("Call could not complete. Your board is unchanged.")
                else:
                    state.rows, state.waiting = rows, waiting
                    state.history.append(result)
                    st.rerun()
            if len(state.history)>=20:
                st.info("Reset the demo to start another 20 calls.")
        else:
            st.info("No callable visits left. Reset to start again.")
        if state.history:
            last = state.history[-1]
            st.markdown(f"**{last['visit_id']} · {last['next_step'].replace('_',' ').title()}**")
            st.write(last["reason"])
            if last.get("archive") == "Unavailable":
                st.warning("Transcript archive unavailable. This session still has the call.")
            if last.get("details"):
                with st.expander("Extracted fields"):
                    st.json(last["details"])
    with right:
        st.subheader("Technician schedule")
        st.caption(f"{len(state.rows)} booked  ·  {12-len(state.rows)} open  ·  {len(state.waiting)} waiting")
        board(state.rows)
        st.markdown("**Waiting list**")
        st.write("  →  ".join(state.waiting) or "Nobody waiting")
        st.caption("Gold marks a move. Blue marks a waiting-list replacement.")

for tab, events, empty in [(review,reviews,"Try Burning smell or Repair cost to flag a call."),
                           (log,state.history,"Run a call to inspect its saved decision.")]:
    with tab:
        if not events:
            st.info(empty)
        for event in reversed(events):
            with st.expander(f"{event['visit_id']} · {event['next_step']} · {event['reason']}"):
                st.json({k:v for k,v in event.items() if k != "request"})

st.divider()
st.caption("Guided replay · Fixed sample replies run through LangGraph and the booking rules. Live Gemini is available in the CLI.")
st.markdown("[Source, tests and LangSmith traces](https://github.com/irfanordic/repair-visit-agent)")
