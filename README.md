# Repair visit agent

**Muhammed Irfan KV · Shramii AI/ML internship**

A text simulator for tomorrow's repair calls. LangGraph routes each attempt. LangChain and Gemini extract Hindi or English replies and select grounded FAQ answers. PostgreSQL protects technician slots. MongoDB keeps transcripts and a human review queue.

## [Launch the interactive demo](https://repair-visit-agent.onrender.com)

Try V001 at 11 AM (full), V002 at 4 PM (move), then cancel V003. Open Human review and Call history. Reset demo to begin again. Render's free service may need time to wake up.

Run locally with `uv sync --locked` followed by `uv run streamlit run app.py`. The browser uses mock responses without API keys. The same graph powers the free-text Gemini CLI. See [architecture](docs/architecture.md) and the [three-minute walkthrough](docs/OBS-script.md).

- `repair/` contains the shared graph, language and FAQ logic, scheduler and session replay.
- `sql/` contains the PostgreSQL schema and query. `tests/` includes the dashboard tests.
- `app.py` starts Streamlit. `calling.py` starts the CLI. `storage.py` manages database connections and records.
- Provision [the web log](sql/demo.sql) with a scoped repair_web role first. Set DATABASE_URL and MONGODB_URI in the server environment for PostgreSQL and MongoDB. Do not commit passwords. The web app uses temporary schedule tables and records mock attempts separately. Without these settings it uses in-memory SQLite and session history.


## Review the submission

- [Three-minute captioned demo](https://github.com/irfanordic/repair-visit-agent/raw/refs/heads/main/submission/demo.mp4) · [Local MP4](submission/demo.mp4)
- [Agent flow](submission/flow.pdf) · [One-page integration design](submission/integration.pdf)
- [Eight observed test results](submission/results.md) · [Ten labeled examples](submission/examples.jsonl)
- LangSmith [successful inspection FAQ](https://aws.smith.langchain.com/public/159e2cc1-f05d-46d0-b617-607d156bdb29/r) · [controlled database timeout](https://aws.smith.langchain.com/public/0d528621-8b8f-45e7-b8ca-dfdd65f202ef/r)

## Quick start

With Python 3.11+ and uv, run these commands from the repository root. The first four commands require no API keys or database.

```sh
uv sync --locked
source .venv/bin/activate
python -m unittest -q
python trace_demo.py
bash start-db.sh
# Once PostgreSQL and MongoDB are ready
python storage.py init
python acceptance.py
python demo_schedule.py
```

Use Podman, set RUNTIME=docker, or follow the native Linux instructions in Lesson 3. For live mock calls, copy .env.example to .env, add your Google key, select a supported model, and run `python calling.py --gemini --schedule --visit V002`. Use your own LangSmith region via LANGSMITH_ENDPOINT for tracing.

The video replays CLI results with simulated extraction. Tests use fixed model responses and real scheduling logic. A human handoff is a stored review flag. The CLI handles one reply at a time. The proposed production webhooks and retry worker are design only.


## Lesson 1 — Follow one call through LangGraph

Use Python 3.11+ and uv. From this directory run

```sh
uv sync --locked
.venv/bin/python calling.py
.venv/bin/python -m unittest -v
```

No credentials or phone numbers are needed. Each run simulates one attempt for V001.

Open [calling.py](calling.py) and [the shared graph](repair/graph.py). Start at the bottom with agent.invoke. The input is a dictionary with a visit ID and a raw key. That dictionary is the **state**, the information shared between steps.

1. The **call node** looks up the key and returns two additions to state, outcome and message. The graph keeps the original key and visit ID.
2. The **conditional edge** calls route. Its return value names the next node. Try predicting the route for 3 before running it.
3. The selected node sets next_step. Only confirmation and rescheduling ask for details. END returns the combined state to the caller.

| Key | Outcome | Next step |
|---|---|---|
| 1 | confirm | collect_details |
| 2 | cancel | process_cancellation |
| 3 | reschedule | collect_details |
| 7 or 12 | invalid_key | retry_menu |
| Enter | no_answer | follow_up |

**Exercise.** Compare 1 and 3. Both ask the same question. Why keep their outcomes distinct? A later scheduler needs to know whether to keep the original slot or look for a different one.

The test in [test_calling.py](tests/test_calling.py) runs the compiled graph for each row. It checks that the input survives, that routing is correct and that only the appropriate callers get the details question.

This milestone ends at the next-step label. It does not execute retries, store calls durably, parse the customer's reply or change bookings. Next, capture a free-text reply and check for a change of intent before making a scheduling decision.

## Lesson 2 — Understand a free-text reply with Gemini

Run `uv sync --locked` after updating dependencies. Keep using `python calling.py` inside the activated environment for Lesson 1. To run Lesson 2, copy .env.example to .env if missing, set GOOGLE_API_KEY locally using [Google AI Studio](https://aistudio.google.com/apikey), then run

```sh
.venv/bin/python calling.py --gemini
```

Use mock data only. A nonempty reply after 1 or 3 sends the prompt, keypad intent and reply to Gemini. API usage may incur charges. Change GEMINI_MODEL in .env if needed. Never commit or share .env.

Read [details.py](repair/details.py) in this order.

1. **VisitDetails** defines a contract. A required key can still contain null. This lets the model explicitly say a time is unknown.
2. **PROMPT** separates instructions from customer text. The original keypad choice gives context to a short reply.
3. **make_chain** uses the LangChain pipe operator to pass the formatted prompt into Gemini. Structured output parses the result into VisitDetails. Validation checks types and allowed values. A plausible but mistaken interpretation can still pass.
4. **decide** applies booking rules in Python. A complete request proceeds to availability checking only. This lesson never reserves a slot.
5. **extract** in repair/graph.py invokes the chain and stores the reply and parsed details alongside the original outcome. A failed extraction routes to human_review. These labels do not yet dispatch work to a human or persist an opt-out.

Try 1 with “Actually, I will not be home.” Compare outcome (confirm) with details.intent (expected unavailable). Then try 3 with “फ्रिज खराब है, मंदिर के पास, सुबह 10 से 12 बजे।” Replace the time with “after lunch, maybe” and check whether preferred_slot becomes null.

Run `.venv/bin/python -m unittest -v` offline. The tests substitute a sample model response inside the Gemini adapter. They verify prompt construction, parsing and routing, not live language understanding.

## Lesson 3 — Follow one visit across two databases

Use mock data only. From the project root run `uv sync --locked` and activate the environment with `source .venv/bin/activate`. Choose one startup method and keep using it. Both bind to localhost and generate a password in the ignored .db.env file. Keep that file for as long as the database volumes exist.

- **Podman or Docker** — Run `bash start-db.sh` or `RUNTIME=docker bash start-db.sh`. Wait for both databases to finish starting. Use `podman stop repair-pg repair-mongo` or the Docker equivalent when done.
- **Native Linux** — Requires PostgreSQL server tools on PATH, OpenSSL and MongoDB 8. Run `MONGOD="$(command -v mongod)" bash start-local.sh` for an installed mongod, or `bash start-local.sh` if the binary is in .local-db/mongod. Data stays in .local-db. Stop with `pg_ctl -D .local-db/pg stop` and `.local-db/mongod --dbpath "$PWD/.local-db/mongo" --shutdown` for the bundled local setup.

### Try it without Gemini

```sh
python storage.py init
python storage.py schedule
python calling.py --save --visit V001
python storage.py latest
python check_storage.py
python storage.py reviews
```

1. **Initialize** creates the [tables](sql/schema.sql) and MongoDB index. On an empty database it adds 14 fictitious customers, 10 visits for tomorrow in India, 3 technicians and 4 people waiting. Repeating init preserves existing data. The seeded dates stay fixed across midnight.
2. **Schedule** runs [this SQL query](sql/schedule.sql). A JOIN follows IDs to look up names. The unique combination of technician, day and fixed two-hour block prevents two visits taking the same slot. These are initial bookings. Moving and replacing visits is a later lesson.
3. **Call** accepts a key. Try 7, then run again and press Enter. Both attempts belong to V001 but each receives its own call_id. Without --gemini, 1 and 3 stop at the request for details. Add --gemini for live extraction using mock inputs only.
4. **Latest** shows the most recent MongoDB document. Compare its _id with the call ID printed by the CLI.
5. **Check** uses the original seeded layout, deliberately attempts a duplicate inside a rollback transaction and saves a simulated urgent V003 example to both databases. Each run adds one demo record. **Reviews** finds flagged documents using `db.calls.find({"decision.handoff": true})`.

### Why two stores?

PostgreSQL owns operational records. Foreign keys require a real visit for each attempt. A transaction commits the response and any do-not-call flag together. The saved-call CLI checks the flag before prompting. Read [storage.py](storage.py) from can_call to save_call.

MongoDB keeps each conversation together as a document, including a nested transcript, optional extracted details and the decision. An unanswered call can have null details while an urgent call carries the full extraction. The document _id matches PostgreSQL call_responses.call_id. visit_id links all attempts for one appointment.

The two writes are separate. If MongoDB fails after PostgreSQL commits, the CLI reports the call ID. Automated reconciliation is still pending. Human review currently means a queryable flag, without external notifications.

## Chapter 4 — From a request to a booking decision

Run `python demo_schedule.py` first. It uses temporary PostgreSQL tables and a fixed extractor, with no API calls or permanent booking changes. Follow the first four lines in order.

| Input | Decision | Effect |
|---|---|---|
| V001 confirms 09–11 | confirmed | Keep Asha at 09 |
| V001 requests 11–13 | human_review | All three technicians busy. Offer 16–18 and preserve 09 |
| V002 requests 16–18 | rescheduled | Move with Ravi. Customer 11 takes Ravi at 09 |
| V003 cancels | cancelled | Customer 12 takes Neha at 09 |

After printing the schedule, the demo also tests a repeated cancellation, rollback, opt-out and an exhausted eligible queue. The repeated V004 lines show a forced rollback followed by a new attempt.

### Live CLI with mock customers

- `python calling.py --save --visit V003` logs the request only.
- `python calling.py --schedule --visit V003` saves the call and **applies cancellation** if you press 2. Without Gemini, 1 and 3 stop at detail collection.
- `python calling.py --schedule --gemini --visit V002` also interprets free text. Press 3 and try “AC leaking, near the library, tomorrow 4 PM to 6 PM.” This mode changes saved appointments and uses the Gemini API.
- Inspect the result with `python storage.py schedule`, `python storage.py latest` and `python storage.py reviews`.

### Read the code in execution order

1. [calling.py](calling.py) registers the decision node only for --schedule. Each route ends there. Model calls and keyboard input happen before database locks.
2. [storage.py](storage.py) opens a PostgreSQL transaction in record_call. It calls schedule_visit, then logs the resulting step and reason. Both commit together. The MongoDB transcript is a separate write.
3. [scheduling.py](repair/scheduling.py) leaves unresolved cases alone. For booking actions it serializes schedule writers, reads tomorrow's booking and checks the requested block. The four fixed start hours are 09, 11, 14 and 16 in India. An unsupported time needs review. Only explicit rescheduling can move a booking. A move prefers the original technician, then the lowest available technician ID.
4. fill_vacancy considers only a newly released slot. We assume waiting customers accept any such block. It skips opted-out or already booked customers, assigns the first eligible person and removes their queue entry. If any SQL operation fails, the entire transaction rolls back.

A table lock is simple for three technicians but limits parallel updates. The unique slot constraint remains the final safeguard. The review queue records suggested alternatives, which are not reserved. A person must follow up. Confirmation is recorded as a call outcome and leaves the assigned block intact.

## Chapter 5 — FAQ and mock prices

Run `python calling.py --faq`, press 1 and ask “How much is the inspection fee?” Repeat with “How much will the repair cost?” Add --save to record the result and inspect unknowns with `python storage.py reviews`.

[faq.json](repair/faq.json) is a fictional service policy. [faq.py](repair/faq.py) retrieves entries by shared words. Exact questions use approved wording immediately. In --gemini mode, LangChain asks Gemini to select a relevant retrieved source for paraphrases. Python checks that ID and prints only the stored answer. Unsupported prices go to review. The CLI handles one reply per run. collect_details means details are still needed.

## Chapter 6 — LangSmith

Run `python trace_demo.py` for an offline rehearsal. Set LANGSMITH_API_KEY in .env and run `python trace_demo.py --trace` to upload and verify two mock traces in the repair-visit-agent project. No Gemini or database credentials are needed. The FAQ succeeds. The cancellation deliberately raises a simulated database timeout in the decision node before any write. No booking changes occur.

For a normal mock call with tracing, export LANGSMITH_TRACING=true and LANGSMITH_PROJECT=repair-visit-agent and run `python calling.py --gemini` with both keys in .env. Unset LANGSMITH_TRACING afterwards. Only use invented customer details. The demo prints private run IDs, not public reviewer links.
