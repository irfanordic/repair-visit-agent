"""Lessons 1 and 2: simulate one call attempt for a mock repair visit."""
import json
from details import decide, gemini_chain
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
    # The scheduler will own actual booking changes in a later lesson.
    return {"next_step": "process_cancellation"}


def handle_unresolved(state: CallState) -> dict:
    return {"next_step": "retry_menu" if state["outcome"] == "invalid_key" else "follow_up"}


def build_graph(chain=None, read_reply=None):
    def extract(state: CallState) -> dict:
        reply = read_reply(state["message"]) if read_reply else state["reply"]
        if not reply.strip():
            return {"reply": reply, "next_step": "human_review", "reason": "Empty reply."}
        try:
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
    if chain is None:
        graph.add_edge("details", END)
    else:
        graph.add_node("extract", extract)
        graph.add_edge("details", "extract")
        graph.add_edge("extract", END)
    for node in ("cancellation", "unresolved"):
        graph.add_edge(node, END)
    return graph.compile()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--gemini", action="store_true", help="Send mock replies to Gemini")
    parser.add_argument("--save", action="store_true", help="Record this call in both databases")
    parser.add_argument("--visit", default="V001")
    args = parser.parse_args()
    if args.save:
        from storage import can_call, save_call
        if not can_call(args.visit):
            parser.error("Unknown visit or customer opted out. Call skipped.")
    if args.gemini:
        try:
            chain = gemini_chain()
        except RuntimeError as error:
            parser.error(str(error))
        agent = build_graph(chain, lambda question: input(question + "\nReply: "))
    else:
        agent = build_graph()
    print(MENU)
    key = input("Key (Enter simulates no answer): ")
    result = agent.invoke({"visit_id": args.visit, "key": key})
    if args.save:
        print("Saved call", save_call(result, MENU))
    if "reply" not in result:
        print(result["message"])
    if "details" in result:
        print(json.dumps(result["details"], indent=2, ensure_ascii=False))
    if "reason" in result:
        print(result["reason"])
    print(f"{result['visit_id']} | {result['outcome']} -> {result['next_step']}")
