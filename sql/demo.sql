-- Run once as the database owner before enabling the hosted web demo.
CREATE TABLE IF NOT EXISTS public.demo_attempts (
    id text PRIMARY KEY,
    recorded_at timestamptz DEFAULT now(),
    visit_id text,
    outcome text,
    decision text,
    reason text
);
GRANT SELECT, INSERT, DELETE ON public.demo_attempts TO repair_web;
