"""Chapter 4. The caller owns the transaction, including the call log."""
import re
from datetime import time

HOURS = (9, 11, 14, 16)


def window(hour):
    return f"{hour:02}:00-{hour + 2:02}:00"


def slot_hour(text):
    """Accept only complete supported windows. Never round a customer request."""
    clean = re.sub(r"\s+", "", text.lower()).replace("–", "-").replace("to", "-")
    for hour in HOURS:
        for fmt in ("%H:%M", "%H", "%I%p", "%I:%M%p"):
            parts = [time(h).strftime(fmt).lower() for h in (hour, hour + 2)]
            if clean in ("-".join(parts), "-".join(p.lstrip("0") for p in parts)):
                return hour
    return None


def fill_vacancy(db, technician, day, hour):
    # In this mock service, waiting customers accept any released block.
    row = db.execute("""
        SELECT w.customer_id FROM waiting_list w
        JOIN customers c ON c.id=w.customer_id
        WHERE NOT c.do_not_call AND NOT EXISTS (
            SELECT 1 FROM visits v JOIN schedule s ON s.visit_id=v.id
            WHERE v.customer_id=w.customer_id AND s.service_date=%s)
        ORDER BY w.position LIMIT 1 FOR UPDATE OF w, c
    """, (day,)).fetchone()
    if not row:
        return "No eligible waiting customer."
    customer = row[0]
    replacement = f"W{customer}-{day:%Y%m%d}-{technician}-{hour}"
    db.execute("INSERT INTO visits VALUES (%s,%s)", (replacement, customer))
    db.execute("INSERT INTO schedule VALUES (%s,%s,%s,%s)",
               (replacement, technician, day, hour))
    db.execute("DELETE FROM waiting_list WHERE customer_id=%s", (customer,))
    return f"Assigned {replacement} to customer {customer}, first eligible in line."


def schedule_visit(db, state):
    step = state["next_step"]
    if step not in ("process_cancellation", "check_availability"):
        return step, state.get("reason", state["message"])

    # Serialize the small mock schedule's writers. Readers can still view it.
    db.execute("LOCK TABLE schedule IN SHARE ROW EXCLUSIVE MODE")
    visit = state["visit_id"]
    current = db.execute("""
        SELECT technician_id, service_date, start_hour FROM schedule
        WHERE visit_id=%s AND service_date=CURRENT_DATE+1
    """, (visit,)).fetchone()
    if not current:
        return "human_review", "No active booking for tomorrow. No changes made."
    technician, day, hour = current

    if step == "process_cancellation":
        db.execute("DELETE FROM schedule WHERE visit_id=%s", (visit,))
        return "cancelled", "Customer cancelled. " + fill_vacancy(db, *current)

    details = state["details"]
    target = slot_hour(details["preferred_slot"])
    if target is None:
        return "human_review", "Time does not match a supported block. Original booking kept."
    if target == hour:
        if details["intent"] == "reschedule":
            return "human_review", "Requested time matches original. Clarify new time."
        return "confirmed", f"Customer confirmed existing {window(hour)} booking."

    rows = db.execute("""
        SELECT t.id, s.start_hour FROM technicians t
        LEFT JOIN schedule s ON s.technician_id=t.id AND s.service_date=%s
        ORDER BY t.id
    """, (day,)).fetchall()
    busy = {}
    for tech, start in rows:
        busy.setdefault(tech, set()).add(start)
    available = [tech for tech in busy if target not in busy[tech]]
    if not available:
        alternatives = [window(h) for h in HOURS if h != hour and
                        any(h not in taken for taken in busy.values())]
        options = ", ".join(alternatives) or "none"
        return "human_review", f"{window(target)} full. Original kept. Alternatives: {options}."
    if details["intent"] != "reschedule":
        return "human_review", "Preferred time differs from booking. Ask before moving."

    chosen = technician if technician in available else available[0]
    db.execute("UPDATE schedule SET technician_id=%s, start_hour=%s WHERE visit_id=%s",
               (chosen, target, visit))
    return "rescheduled", (f"Requested {window(target)} available with technician {chosen}. "
                           + fill_vacancy(db, *current))
