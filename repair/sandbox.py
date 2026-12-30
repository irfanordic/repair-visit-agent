"""Replay one browser's mock visits in isolated, short-lived SQL tables."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from pymongo.errors import PyMongoError
from zoneinfo import ZoneInfo

from repair.details import VisitDetails
from repair.graph import MENU, build_graph
from repair.scheduling import schedule_visit, window
from storage import ROOT, postgres, seed_bookings, mongo, call_document


class LocalTables:
    """SQLite adapter for offline previews with one connection and no concurrent writers."""
    def __init__(self, connection, tomorrow):
        self.connection = connection
        self.tomorrow = tomorrow

    def execute(self, query, params=()):
        if query.startswith("LOCK TABLE"):
            return
        query = query.replace(" FOR UPDATE OF w, c", "").replace("%s", "?")
        query = query.replace("CURRENT_DATE+1", f"'{self.tomorrow}'")
        return self.connection.execute(query, tuple(str(p) if hasattr(p, "isoformat") else p for p in params))


@contextmanager
def tables():
    schema = (ROOT / "sql/schema.sql").read_text().replace(
        "CREATE TABLE IF NOT EXISTS", "CREATE TEMP TABLE")
    if os.getenv("DATABASE_URL"):
        with postgres() as db:
            db.execute(schema)
            seed_bookings(db)
            yield db
    else:
        tomorrow = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)
        sqlite3.register_converter("DATE", lambda raw: datetime.fromisoformat(raw.decode()).date())
        conn = sqlite3.connect(":memory:", detect_types=sqlite3.PARSE_DECLTYPES)
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.executescript(schema.replace("DEFAULT now()", "DEFAULT CURRENT_TIMESTAMP"))
            db = LocalTables(conn, tomorrow)
            seed_bookings(db)
            yield db
        finally:
            conn.close()


class ExampleReply:
    """Use only labeled mock replies in the public demo."""
    def __init__(self, hour, scenario):
        self.hour, self.scenario = hour, scenario

    def invoke(self, inputs):
        intent = inputs["outcome"]
        if self.scenario == "Away from home":
            intent = "unavailable"
        urgent = self.scenario == "Burning smell"
        complete = self.scenario in ("Confirm", "Reschedule")
        return VisitDetails(intent=intent, urgent=urgent, opt_out=self.scenario == "Stop calls",
                            problem="AC leak" if complete else ("Burning smell" if urgent else None),
                            landmark="Library" if complete else None,
                            preferred_slot=window(self.hour) if complete else None)


def simulate(history, visit=None, scenario=None, hour=None):
    """Return the appointment board, waiting list and optional new decision."""
    result = None
    with tables() as db:
        for previous in history:
            schedule_visit(db, previous["request"])

        request = {}

        def decide(state):
            request.update(state)
            step, reason = schedule_visit(db, state)
            return {"next_step": step, "reason": reason}

        if visit:
            key, reply = SCENARIOS[scenario]
            if scenario in ("Confirm", "Reschedule"):
                reply = f"AC leak, near the library. Tomorrow {window(hour)}."
            graph = build_graph(ExampleReply(hour, scenario), decision_agent=decide)
            result = graph.invoke(dict(visit_id=visit, key=key, reply=reply))
            result["request"] = request
        rows = db.execute("""SELECT s.visit_id, c.name, t.name, s.start_hour
            FROM schedule s JOIN visits v ON v.id=s.visit_id
            JOIN customers c ON c.id=v.customer_id JOIN technicians t ON t.id=s.technician_id
            ORDER BY s.start_hour, t.id""").fetchall()
        waiting = [row[0] for row in db.execute("""SELECT c.name FROM waiting_list w
                   JOIN customers c ON c.id=w.customer_id ORDER BY w.position""")]
        if result:
            result["call_id"] = uuid4().hex
            if os.getenv("DATABASE_URL"):
                db.execute("""CREATE TABLE IF NOT EXISTS demo_attempts (
                    id text PRIMARY KEY, recorded_at timestamptz DEFAULT now(),
                    visit_id text, outcome text, decision text, reason text)""")
                db.execute("DELETE FROM demo_attempts WHERE recorded_at < now() - interval '1 day'")
                db.execute("""INSERT INTO demo_attempts (id,visit_id,outcome,decision,reason)
                              VALUES (%s,%s,%s,%s,%s)""",
                           (result["call_id"], visit, result["outcome"], result["next_step"], result["reason"]))
    if result and os.getenv("MONGODB_URI"):
        document = call_document(result, MENU, result["call_id"], datetime.now(timezone.utc),
                                 result["next_step"], result["reason"])
        try:
            with mongo() as client:
                calls = client.repair.demo_calls
                calls.create_index("recorded_at", expireAfterSeconds=86400)
                calls.insert_one(document)
            result["archive"] = "MongoDB"
        except PyMongoError:
            result["archive"] = "Unavailable"
    return rows, waiting, result


SCENARIOS = {
    "Reschedule": ("3", ""), "Confirm": ("1", ""), "Cancel": ("2", ""),
    "Burning smell": ("1", "There is a burning smell from my AC."),
    "Repair cost": ("1", "How much will the repair cost?"),
    "Inspection fee": ("1", "How much is the inspection fee?"),
    "Away from home": ("1", "Actually, I will not be home."),
    "Vague time": ("3", "Come sometime after lunch, maybe."),
    "Stop calls": ("1", "Do not call me again."),
    "Wrong key": ("7", ""), "No answer": ("", ""),
}
