"""Repair simulator: simulate one call attempt for a mock repair visit."""
import json
from repair.details import decide
from repair.faq import answer, is_question
from typing import NotRequired, TypedDict

from langgraph.graph import END, START, StateGraph

MENU = "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule."
CHOICES = {
    "1": ("confirm", "Thanks for confirming."),
    "2": ("cancel", "We've received your cancellation request."),
    "3": ("reschedule", "Let's find another time."),
    "": ("no_answer", "No answer. The visit remains unconfirmed."),
}


class CallState(TypedDict):
    visit_id: str
    key: str
    call_id: NotRequired[str]
    source: NotRequired[str]
    outcome: NotRequired[str]
    message: NotRequired[str]
    reply: NotRequired[str]
    details: NotRequired[dict]
    reason: NotRequired[str]
    next_step: NotRequired[str]


def calling_agent(state: CallState) -> dict:
    key = state["key"].strip()
    outcome, message = CHOICES.get(key, ("invalid_key", "Invalid key. Please try again."))
    return {"outcome": outcome, "message": message}


def route(state: CallState) -> str:
    if state["outcome"] in ("confirm", "reschedule"):
        return "details"
    if state["outcome"] == "cancel":
        return "cancellation"
    return "unresolved"


def ask_for_details(state: CallState) -> dict:
    question = "What's the appliance problem, a nearby landmark and your preferred time?"
    return {"message": state["message"] + " " + question, "next_step": "collect_details"}


def request_cancellation(state: CallState) -> dict:
    return {"next_step": "process_cancellation"}


def handle_unresolved(state: CallState) -> dict:
    return {"next_step": "retry_menu" if state["outcome"] == "invalid_key" else "follow_up"}


def build_graph(chain=None, read_reply=None, decision_agent=None, qa=None, faq_only=False):
    def extract(state: CallState) -> dict:
        reply = read_reply(state["message"]) if read_reply else state["reply"]
        if not reply.strip():
            return {"reply": reply, "next_step": "human_review", "reason": "Empty reply."}
        try:
            if faq_only or is_question(reply):
                return {"reply": reply, **answer(reply, qa)}
            details = chain.invoke({"outcome": state["outcome"], "reply": reply})
            step, reason = decide(details)
        except Exception as error:
            # Never assume a booking is safe when extraction fails.
            return {"reply": reply, "next_step": "human_review",
                    "reason": f"Extraction failed ({type(error).__name__})."}
        return {"reply": reply, "details": details.model_dump(),
                "next_step": step, "reason": reason}


    graph = StateGraph(CallState)
    graph.add_node("call", calling_agent)
    graph.add_node("details", ask_for_details)
    graph.add_node("cancellation", request_cancellation)
    graph.add_node("unresolved", handle_unresolved)
    graph.add_edge(START, "call")
    graph.add_conditional_edges("call", route, ["details", "cancellation", "unresolved"])
    finish = END
    if decision_agent is not None:
        graph.add_node("decision", decision_agent)
        graph.add_edge("decision", END)
        finish = "decision"
    if chain is None and not faq_only:
        graph.add_edge("details", finish)
    else:
        graph.add_node("extract", extract)
        graph.add_edge("details", "extract")
        graph.add_edge("extract", finish)
    for node in ("cancellation", "unresolved"):
        graph.add_edge(node, finish)
    return graph.compile()


def schedule_and_record(state: CallState) -> dict:
    from storage import record_call
    return record_call(state, MENU, schedule=True)
