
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
