# Eight assignment scenarios

Run `python acceptance.py` against local PostgreSQL. This replay uses the real graph, FAQ and scheduling rules with temporary tables. Validated example outputs stand in for Gemini. It tests decisions, not live model accuracy or downstream delivery.

| # | Input | Observed decision | Reason | Check |
|---|---|---|---|---|
| 1 | 7  | retry_menu | Invalid key. Please try again. | PASS |
| 2 | No answer  | follow_up | No answer. The visit remains unconfirmed. | PASS |
| 3 | 1 Actually, I will not be home. | human_review | Visit intent needs clarification. | PASS |
| 4 | 1 Come sometime after lunch, maybe. | human_review | Missing or unclear visit details. | PASS |
| 5 | 3 AC leaks, near the library, 11 AM to 1 PM. | human_review | 11:00-13:00 full. Original kept. Alternatives: 16:00-18:00. | PASS |
| 6 | 1 There is a burning smell coming from my AC. | human_review | Urgent appliance issue. | PASS |
| 7 | 1 How much will the repair cost? | human_review | I don't have that information. A person needs to review your question. | PASS |
| 8 | 1 Do not call me again. | stop_contact | Customer requested no further calls. | PASS |
