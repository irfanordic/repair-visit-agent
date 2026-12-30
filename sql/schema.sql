CREATE TABLE IF NOT EXISTS customers (
    id integer PRIMARY KEY,
    name text NOT NULL,
    do_not_call boolean NOT NULL DEFAULT false
);
CREATE TABLE IF NOT EXISTS technicians (
    id integer PRIMARY KEY,
    name text NOT NULL
);
CREATE TABLE IF NOT EXISTS visits (
    id text PRIMARY KEY,
    customer_id integer NOT NULL REFERENCES customers(id)
);
CREATE TABLE IF NOT EXISTS waiting_list (
    position integer PRIMARY KEY,
    customer_id integer UNIQUE NOT NULL REFERENCES customers(id)
);
-- Fixed two-hour blocks. One active assignment per visit.
CREATE TABLE IF NOT EXISTS schedule (
    visit_id text PRIMARY KEY REFERENCES visits(id),
    technician_id integer NOT NULL REFERENCES technicians(id),
    service_date date NOT NULL,
    start_hour integer NOT NULL CHECK (start_hour IN (9,11,14,16)),
    UNIQUE (technician_id, service_date, start_hour)
);
CREATE TABLE IF NOT EXISTS call_responses (
    call_id text PRIMARY KEY,
    visit_id text NOT NULL REFERENCES visits(id),
    recorded_at timestamptz NOT NULL DEFAULT now(),
    raw_key text NOT NULL,
    outcome text NOT NULL,
    next_step text NOT NULL,
    reason text NOT NULL
);
