"""Persistence for the repair simulator. Run with init, schedule or reviews."""
import os
import argparse
import json
from pathlib import Path
from uuid import uuid4

import psycopg
from dotenv import dotenv_values
from pymongo import MongoClient
from pymongo.errors import PyMongoError

ROOT = Path(__file__).resolve().parent


def password():
    value = dotenv_values(ROOT / ".db.env").get("REPAIR_PASSWORD")
    if not value:
        raise RuntimeError("Start the project databases first.")
    return value


def postgres():
    if os.getenv("DATABASE_URL"):
        return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=8, options="-c timezone=Asia/Kolkata")
    return psycopg.connect(host="127.0.0.1", port=55432, user="postgres",
                           password=password(), dbname="repair", connect_timeout=5,
                           options="-c timezone=Asia/Kolkata")


def mongo():
    if os.getenv("MONGODB_URI"):
        return MongoClient(os.environ["MONGODB_URI"], serverSelectionTimeoutMS=5000)
    return MongoClient("127.0.0.1", 57017, username="repair", password=password(),
                       authSource="admin", serverSelectionTimeoutMS=5000)


def initialize():
    with mongo() as client:
        client.repair.calls.create_index("decision.handoff")
    with postgres() as db:
        db.execute((ROOT / "sql" / "schema.sql").read_text())
        if db.execute("SELECT EXISTS(SELECT FROM customers)").fetchone()[0]:
            return
        seed_bookings(db)


def seed_bookings(db):
    for number in range(1, 15):
        db.execute("INSERT INTO customers(id,name) VALUES (%s,%s)",
                   (number, f"Customer {number}"))
    for number, name in enumerate(["Asha", "Ravi", "Neha"], 1):
        db.execute("INSERT INTO technicians VALUES (%s,%s)", (number, name))
    for index in range(10):
        visit = f"V{index + 1:03}"
        db.execute("INSERT INTO visits VALUES (%s,%s)", (visit, index + 1))
        db.execute("INSERT INTO schedule VALUES (%s,%s,CURRENT_DATE+1,%s)",
                   (visit, index % 3 + 1, [9, 11, 14, 16][index // 3]))
    for position in range(1, 5):
        db.execute("INSERT INTO waiting_list VALUES (%s,%s)", (position, position + 10))


def can_call(visit):
    with postgres() as db:
        row = db.execute("""SELECT NOT c.do_not_call FROM customers c
                            JOIN visits v ON v.customer_id=c.id WHERE v.id=%s""",
                         (visit,)).fetchone()
        return bool(row and row[0])


def call_document(state, menu, call_id, timestamp, step, reason):
    return {
        "_id": call_id, "visit_id": state["visit_id"], "recorded_at": timestamp,
        "transcript": {"menu": menu, "key": state["key"], "message": state["message"],
                       "reply": state.get("reply")},
        "details": state.get("details"),
        "faq_source": state.get("source"),
        "decision": {"step": step, "reason": reason, "handoff": step == "human_review"},
    }


def save_call(state, menu):
    return record_call(state, menu)["call_id"]


def record_call(state, menu, *, schedule=False):
    from repair.scheduling import schedule_visit

    call_id = uuid4().hex
    step = state["next_step"]
    reason = state.get("reason", state["message"])
    with postgres() as db:
        if schedule:
            step, reason = schedule_visit(db, state)
        recorded = db.execute("""
            INSERT INTO call_responses
                (call_id, visit_id, raw_key, outcome, next_step, reason)
            VALUES (%s,%s,%s,%s,%s,%s) RETURNING recorded_at
        """, (call_id, state["visit_id"], state["key"], state["outcome"], step, reason))
        timestamp = recorded.fetchone()[0]
        if step == "stop_contact":
            db.execute("""UPDATE customers SET do_not_call=true
                          WHERE id=(SELECT customer_id FROM visits WHERE id=%s)""",
                       (state["visit_id"],))

    document = call_document(state, menu, call_id, timestamp, step, reason)
    try:
        with mongo() as client:
            client.repair.calls.insert_one(document)
    except PyMongoError as exc:
        raise RuntimeError(f"PostgreSQL saved {call_id}. MongoDB write unconfirmed.") from exc
    return {"call_id": call_id, "next_step": step, "reason": reason}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["init", "schedule", "reviews", "latest"])
    action = parser.parse_args().action
    if action == "init":
        initialize()
        print("Databases ready. Existing bookings preserved.")
    elif action == "schedule":
        with postgres() as db:
            for row in db.execute((ROOT / "sql" / "schedule.sql").read_text()):
                print(*row)
    else:
        with mongo() as client:
            if action == "latest":
                print(json.dumps(client.repair.calls.find_one(sort=[("recorded_at", -1)]),
                                 indent=2, default=str, ensure_ascii=False))
            else:
                for doc in client.repair.calls.find({"decision.handoff": True}):
                    print(doc["_id"], doc["visit_id"], doc["decision"]["reason"])
