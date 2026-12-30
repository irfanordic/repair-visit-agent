"""Two mock LangGraph runs. Upload only with --trace."""
import argparse
import os
from uuid import uuid4

from dotenv import load_dotenv
from langsmith import Client, tracing_context

from repair.graph import build_graph


def unavailable_database(state):
    # Controlled failure before any write. Never touch the saved schedule.
    raise TimeoutError("Simulated database timeout while recording cancellation")


def run_examples():
    success = build_graph(faq_only=True)
    failure = build_graph(decision_agent=unavailable_database)
    ids = [uuid4(), uuid4()]
    result = success.invoke(
        {"visit_id": "V001", "key": "1", "reply": "How much is the inspection fee?"},
        config={"run_name": "FAQ - inspection fee", "run_id": ids[0]},
    )
    print("Success:", result["reason"])
    try:
        failure.invoke(
            {"visit_id": "V002", "key": "2"},
            config={"run_name": "Cancellation - simulated database timeout", "run_id": ids[1]},
        )
    except TimeoutError as error:
        print("Expected failure:", error)
    else:
        raise AssertionError("Expected the cancellation to fail")
    return ids


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace", action="store_true", help="Upload both examples to LangSmith")
    args = parser.parse_args()
    load_dotenv()
    if args.trace and not os.getenv("LANGSMITH_API_KEY"):
        parser.error("Set LANGSMITH_API_KEY in .env first.")
    project = os.getenv("LANGSMITH_PROJECT") or "repair-visit-agent"
    client = Client() if args.trace else None
    with tracing_context(enabled=args.trace, project_name=project, client=client):
        ids = run_examples()
    if client:
        client.flush()
        print("LangSmith project:", project)
        for run_id in ids:
            print("Run ID:", run_id)
        from time import sleep
        from langsmith.utils import LangSmithNotFoundError

        for run_id, failed in zip(ids, [False, True]):
            for attempt in range(8):
                try:
                    run = client.read_run(run_id)
                    if run.end_time:
                        break
                except LangSmithNotFoundError:
                    pass
                sleep(1)
            else:
                raise RuntimeError(f"Could not verify upload for {run_id}")
            if bool(run.error) != failed:
                raise RuntimeError(f"Unexpected trace status for {run_id}")
            print("Verified:", run.name, run.status)
