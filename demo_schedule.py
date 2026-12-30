"""Replay the graph against temporary PostgreSQL tables, without Gemini charges."""
from repair.graph import build_graph
from repair.details import VisitDetails
from repair.scheduling import schedule_visit
from storage import ROOT, postgres, seed_bookings


class DemoExtractor:
    """Fixed responses for repeatable scheduling practice."""
    def invoke(self, inputs):
        return VisitDetails(problem="AC leak", landmark="Library",
                            preferred_slot=inputs["reply"], intent=inputs["outcome"],
                            urgent=False, opt_out=False)


def demo(db):
    # Only this connection sees these tables. The real schedule is untouched.
    schema = (ROOT / "sql" / "schema.sql").read_text()
    db.execute(schema.replace("CREATE TABLE IF NOT EXISTS", "CREATE TEMP TABLE"))
    seed_bookings(db)

    def decision(state):
        step, reason = schedule_visit(db, state)
        return {"next_step": step, "reason": reason}

    graph = build_graph(DemoExtractor(), decision_agent=decision)

    def run(visit, key, reply, expected):
        result = graph.invoke({"visit_id": visit, "key": key, "reply": reply})
        print(visit, result["next_step"], "-", result["reason"])
        assert result["next_step"] == expected

    def booking(visit):
        return db.execute("SELECT technician_id,start_hour FROM schedule WHERE visit_id=%s",
                          (visit,)).fetchone()

    run("V001", "1", "09:00-11:00", "confirmed")
    run("V001", "3", "11:00-13:00", "human_review")
    assert booking("V001") == (1, 9)
    run("V002", "3", "16:00-18:00", "rescheduled")
    assert booking("V002") == (2, 16)
    run("V003", "2", "", "cancelled")
    assert booking("V003") is None
    run("V003", "2", "", "human_review")
    replacements = db.execute("""
        SELECT customer_id, technician_id, start_hour FROM visits v
        JOIN schedule s ON v.id=s.visit_id WHERE v.id LIKE 'W%' ORDER BY customer_id
    """).fetchall()
    assert replacements == [(11, 2, 9), (12, 3, 9)]
    assert db.execute("SELECT count(*) FROM waiting_list").fetchone()[0] == 2
    print("Tomorrow's schedule in this demo:")
    for row in db.execute((ROOT / "sql" / "schedule.sql").read_text()):
        print(*row)

    # Verify that an aborted transaction also restores the waiting list.
    with db.transaction(force_rollback=True):
        run("V004", "2", "", "cancelled")
    assert booking("V004") == (1, 11)
    assert db.execute("SELECT count(*) FROM waiting_list").fetchone()[0] == 2
    db.execute("UPDATE customers SET do_not_call=true WHERE id=13")
    run("V004", "2", "", "cancelled")
    assert db.execute("SELECT customer_id FROM waiting_list").fetchall() == [(13,)]
    run("V005", "2", "", "cancelled")
    assert booking("V005") is None
    print("Checks passed. No changes to saved bookings.")


if __name__ == "__main__":
    with postgres() as connection:
        demo(connection)
