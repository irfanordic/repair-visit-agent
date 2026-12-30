# Three-minute OBS walkthrough · Muhammed Irfan KV

## Before recording
- Open the dashboard and click **Reset demo**. Keep it at desktop width. Use 90% browser zoom if the schedule is cut off.
- Open separate tabs for [the graph](https://github.com/irfanordic/repair-visit-agent/blob/main/repair/graph.py#L77-L96), [the booking rule](https://github.com/irfanordic/repair-visit-agent/blob/main/sql/schema.sql#L18-L24), [the SQL query](https://github.com/irfanordic/repair-visit-agent/blob/main/sql/schedule.sql), [the successful trace](https://aws.smith.langchain.com/public/159e2cc1-f05d-46d0-b617-607d156bdb29/r) and [the timeout](https://aws.smith.langchain.com/public/0d528621-8b8f-45e7-b8ca-dfdd65f202ef/r).
- Start local databases if needed with `bash start-local.sh`. In two clean terminal tabs run `python storage.py latest` and `python storage.py reviews` in your activated environment. Verify the outputs contain only mock data. These are previously saved CLI examples.
- In OBS Studio, add a window capture for the browser and a second scene for the terminal, or use display capture on a clean desktop. Close private tabs, hide notifications and never display .env. Check the microphone meter and make a ten-second test recording. Aim to finish speaking by 2:55. Use File → Remux Recordings if you need an MP4.

## 0:00–0:16 · Start on Dispatch
**Show** the ten bookings, three technicians and four people waiting.

**Say** “Hi, I’m Muhammed Irfan KV, a computer science student at BITS Pilani. I built a repair visit agent for Shramii. It helps technicians avoid wasted trips by checking tomorrow’s appointments and filling newly available slots.”

## 0:16–0:36 · Show the graph
**Show** repair/graph.py. Point to add_conditional_edges and the decision node. Return to Dispatch.

**Say** “LangGraph connects three steps. The first reads a keypad response. For confirmation or rescheduling, the second collects repair details. The third checks the schedule. The CLI uses Gemini through LangChain for Hindi and English. This public demo uses fixed replies so anyone can repeat the same tests.”

## 0:36–0:56 · Try a full slot
**Show** V001 → Reschedule → 11:00–13:00 → Run call. Point at the message and Asha’s 9 AM cell.

**Say** “Customer one wants eleven o’clock. All three technicians are already booked. The agent suggests four PM and keeps the original nine AM appointment. This goes to human review because the customer hasn’t agreed to the alternative.”

## 0:56–1:20 · Move and replace
**Show** Select V002 explicitly. Choose Reschedule → 16:00–18:00 → Run call. Point to Ravi’s gold and blue cells, then expand Extracted fields.

**Say** “Customer two explicitly requests four PM. Ravi is available, so the agent moves this visit. Customer eleven is first in line and takes Ravi’s old morning slot. Gold shows the move and blue shows the replacement. Here are the structured details that drive the decision.”

## 1:20–1:36 · Cancel
**Show** Select V003 → Cancel → Run call. Point to Neha’s morning appointment.

**Say** “Customer three cancels. The agent assigns customer twelve to Neha. Two people now remain on the waiting list. We assume these mock customers accept any released slot.”

## 1:36–1:57 · Show PostgreSQL
**Show** schema.sql at UNIQUE, then schedule.sql at JOIN and ORDER BY.

**Say** “In PostgreSQL, a technician, date and starting hour must be unique. That blocks double bookings. The CLI saves scheduling changes and the call outcome in one transaction. This query joins visits with customer and technician names and groups tomorrow’s appointments by technician in the display.”

## 1:57–2:20 · Demonstrate FAQ retrieval
**Show** Return to Dispatch. Select V004 → Inspection fee → Run call. Switch to Repair cost → Run call. Open Human review.

**Say** “The mock price list gives an inspection fee of two hundred and ninety-nine rupees. But it doesn’t tell us the final repair cost. The agent says it doesn’t know and flags the question for a person. You can also see the earlier full-slot request here.”

## 2:20–2:39 · Show MongoDB
**Show** Switch to terminal. Show the saved document, then the reviews output. Point to the decision field.

**Say** “Here’s a saved example from the CLI. MongoDB keeps the conversation, extracted details and decision together. Its document ID matches the PostgreSQL call ID. Filtering for handoff equals true finds questions and urgent cases that need attention.”

## 2:39–2:58 · Close with LangSmith
**Show** The success trace, then the error trace. Stop recording before 3:00.

**Say** “LangSmith lets me inspect each step. This FAQ run succeeded. In the second run, I deliberately simulated a database timeout before any write. The trace shows exactly where it failed. The repository includes all eight test results and ten bilingual examples. Thank you.”
