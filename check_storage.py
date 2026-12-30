"""Run against freshly seeded mock data. Leaves one labeled review example."""
import psycopg
from repair.graph import MENU, build_graph
from repair.details import VisitDetails
from storage import initialize, postgres, mongo, save_call


class ExampleModel:
    def invoke(self, inputs):
        return VisitDetails(problem="Burning smell", landmark=None, preferred_slot=None,
                            intent="confirm", urgent=True, opt_out=False)


if __name__ == "__main__":
    initialize()
    with postgres() as db:
        for table, count in [("customers", 14), ("visits", 10), ("technicians", 3),
                             ("waiting_list", 4), ("schedule", 10)]:
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == count
        try:
            with db.transaction(force_rollback=True):
                db.execute("""UPDATE schedule SET technician_id=1, start_hour=9
                              WHERE visit_id='V002'""")
        except psycopg.errors.UniqueViolation:
            print("Duplicate assignment blocked. Original schedule preserved.")
        else:
            raise AssertionError("Expected a slot conflict")

    state = build_graph(ExampleModel()).invoke({
        "visit_id": "V003", "key": "1", "reply": "[Demo] Burning smell from AC."
    })
    call_id = save_call(state, MENU)
    with postgres() as db, mongo() as client:
        row = db.execute("SELECT visit_id, next_step FROM call_responses WHERE call_id=%s",
                         (call_id,)).fetchone()
        doc = client.repair.calls.find_one({"_id": call_id, "decision.handoff": True})
        assert row == (doc["visit_id"], doc["decision"]["step"]) == ("V003", "human_review")
        assert doc["details"]["urgent"] is True
        print("Verified both records for", call_id)
