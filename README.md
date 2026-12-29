# Shramii repair visit simulator

## Lesson 1 — Follow one call through LangGraph

Use Python 3.11+ and uv. From this directory run

```sh
uv sync --locked
.venv/bin/python calling.py
.venv/bin/python -m unittest -v
```

No credentials or phone numbers are needed. Each run simulates one attempt for V001.

Open [calling.py](calling.py). Start at the bottom with agent.invoke. The input is a dictionary with a visit ID and a raw key. That dictionary is the **state**, the information shared between steps.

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

The test in [test_calling.py](test_calling.py) runs the compiled graph for each row. It checks that the input survives, that routing is correct and that only the appropriate callers get the details question.

This milestone ends at the next-step label. It does not execute retries, store calls durably, parse the customer's reply or change bookings. Next, capture a free-text reply and check for a change of intent before making a scheduling decision.

## Lesson 2 — Understand a free-text reply with Gemini

Run `uv sync --locked` after updating dependencies. Keep using `python calling.py` inside the activated environment for Lesson 1. To run Lesson 2, copy .env.example to .env if missing, set GOOGLE_API_KEY locally using [Google AI Studio](https://aistudio.google.com/apikey), then run

```sh
.venv/bin/python calling.py --gemini
```

Use mock data only. A nonempty reply after 1 or 3 sends the prompt, keypad intent and reply to Gemini. API usage may incur charges. Change GEMINI_MODEL in .env if needed. Never commit or share .env.

Read [details.py](details.py) in this order.

1. **VisitDetails** defines a contract. A required key can still contain null. This lets the model explicitly say a time is unknown.
2. **PROMPT** separates instructions from customer text. The original keypad choice gives context to a short reply.
3. **make_chain** uses the LangChain pipe operator to pass the formatted prompt into Gemini. Structured output parses the result into VisitDetails. Validation checks types and allowed values. A plausible but mistaken interpretation can still pass.
4. **decide** applies booking rules in Python. A complete request proceeds to availability checking only. This lesson never reserves a slot.
5. **extract** in calling.py invokes the chain and stores the reply and parsed details alongside the original outcome. A failed extraction routes to human_review. These labels do not yet dispatch work to a human or persist an opt-out.

Try 1 with “Actually, I will not be home.” Compare outcome (confirm) with details.intent (expected unavailable). Then try 3 with “फ्रिज खराब है, मंदिर के पास, सुबह 10 से 12 बजे।” Replace the time with “after lunch, maybe” and check whether preferred_slot becomes null.

Run `.venv/bin/python -m unittest -v` offline. The tests substitute a sample model response inside the Gemini adapter. They verify prompt construction, parsing and routing, not live language understanding.
