"""Run the eight assignment cases using fixed extraction and temporary SQL tables."""
import json
from repair.graph import build_graph
from repair.details import VisitDetails
from storage import ROOT, postgres, seed_bookings
from repair.scheduling import schedule_visit

folder = ROOT / "submission"
samples = [json.loads(x) for x in (folder / "examples.jsonl").read_text().splitlines()]
assert len(samples) == 10
fixtures = {x["input"]["reply"]: VisitDetails(**x["output"]) for x in samples}


class Extractor:
    def invoke(self, inputs):
        return fixtures[inputs["reply"]]


def run(db):
    db.execute((ROOT / "sql" / "schema.sql").read_text().replace(
        "CREATE TABLE IF NOT EXISTS", "CREATE TEMP TABLE"))
    seed_bookings(db)

    def decision(state):
        step, reason = schedule_visit(db, state)
        return dict(next_step=step, reason=reason)

    agent = build_graph(Extractor(), decision_agent=decision)
    cases = [
        ("7", "", "retry_menu", "Invalid"),
        ("", "", "follow_up", "No answer"),
        ("1", list(fixtures)[0], "human_review", "clarification"),
        ("1", list(fixtures)[1], "human_review", "Missing"),
        ("3", list(fixtures)[2], "human_review", "full"),
        ("1", list(fixtures)[3], "human_review", "Urgent"),
        ("1", "How much will the repair cost?", "human_review", "information"),
        ("1", list(fixtures)[4], "stop_contact", "no further calls"),
    ]
    report = ["# Eight assignment scenarios", "",
              "Run `python acceptance.py` against local PostgreSQL. This replay uses the real graph, FAQ and scheduling rules with temporary tables. Validated example outputs stand in for Gemini. It tests decisions, not live model accuracy or downstream delivery.", "",
              "| # | Input | Observed decision | Reason | Check |", "|---|---|---|---|---|"]
    for i, (key, reply, expected, fragment) in enumerate(cases, 1):
        result = agent.invoke(dict(visit_id="V001", key=key, reply=reply))
        step, reason = result["next_step"], result["reason"]
        assert step == expected and fragment in reason, result
        assert db.execute("SELECT start_hour FROM schedule WHERE visit_id='V001'").fetchone() == (9,)
        report.append(f"| {i} | {key or 'No answer'} {reply} | {step} | {reason} | PASS |")
    print("\n".join(report))
    (folder / "results.md").write_text("\n".join(report) + "\n")


if __name__ == "__main__":
    with postgres() as connection:
        run(connection)
