# ADR 1 — One graph, two entry points

Accepted 30 December 2026

## Context
The CLI already runs LangGraph and a transactional scheduler. Reviewers need a browser demo that cannot spend Gemini credits or modify each other's appointments.

## Decision
Streamlit and the CLI import repair/graph.py. The CLI can inject Gemini and persistent recording. The public app injects labeled sample extraction and a session-specific decision callback. It rebuilds temporary SQL tables on each action from the session history, capped at 20 calls. Reset discards the browser's history.

PostgreSQL is selected with DATABASE_URL. SQLite supports isolated offline previews. Only local preview uses the single-writer SQL adapter. MongoDB holds call documents when configured. Database credentials belong only in the server environment.

## Consequences
A browser reload starts fresh. The public app exercises the real graph and scheduling rules, while free-text model quality must be checked separately in the CLI. FastAPI becomes useful when a phone provider needs an HTTP webhook or another app needs a versioned API. Serving that separately now would add an unnecessary public endpoint.
