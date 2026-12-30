"""Terminal entry point for the repair simulator."""
from repair.graph import MENU, build_graph, schedule_and_record
from repair.details import gemini_model, make_chain
from repair.faq import make_qa
import json

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--gemini", action="store_true", help="Send mock replies to Gemini")
    parser.add_argument("--faq", action="store_true", help="Try a standalone FAQ question offline")
    parser.add_argument("--save", action="store_true", help="Record this call in both databases")
    parser.add_argument("--schedule", action="store_true",
                        help="Apply decisions to tomorrow's schedule and save the call")
    parser.add_argument("--visit", default="V001")
    args = parser.parse_args()
    if args.save or args.schedule:
        from storage import can_call, save_call
        if not can_call(args.visit):
            parser.error("Unknown visit or customer opted out. Call skipped.")
    decision = schedule_and_record if args.schedule else None
    if args.gemini:
        try:
            model = gemini_model()
        except RuntimeError as error:
            parser.error(str(error))
        agent = build_graph(make_chain(model), lambda q: input(q + "\nReply: "), decision, make_qa(model))
    elif args.faq:
        agent = build_graph(read_reply=lambda _: input("Question: "), decision_agent=decision, faq_only=True)
    else:
        agent = build_graph(decision_agent=decision)
    print(MENU)
    key = input("Key (Enter simulates no answer): ")
    result = agent.invoke({"visit_id": args.visit, "key": key})
    if args.schedule:
        print("Saved call", result["call_id"])
    elif args.save:
        print("Saved call", save_call(result, MENU))
    if "reply" not in result:
        print(result["message"])
    if "source" in result:
        print("Source: faq.json /", result["source"])
    if "details" in result:
        print(json.dumps(result["details"], indent=2, ensure_ascii=False))
    if "reason" in result and result["reason"] != result["message"]:
        print(result["reason"])
    print(f"{result['visit_id']} | {result['outcome']} -> {result['next_step']}")
