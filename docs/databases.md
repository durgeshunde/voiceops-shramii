# Database walkthrough

These are the saved results from one ten-call simulation. The video uses a separate rescheduling example. Run `python evidence.py` to generate a fresh schedule for tomorrow in India.

## PostgreSQL · Who visits each home?

The [full schema](../schema.sql) defines customers, technicians, visits, the waiting list, schedule, shifts and response events. The schedule has two independent constraints.

- `PRIMARY KEY (shift, tech, slot)` gives a technician at most one visit per window.
- `UNIQUE (shift, customer)` gives a customer at most one booked window.

The [schedule query](../schedule.sql) takes the simulation's shift UUID as a bound psycopg parameter. The date condition uses the Asia/Kolkata time zone.

~~~sql
SELECT t.name AS technician, d.service_day,
       (ARRAY['09:00','11:00','14:00','16:00'])[s.slot+1] AS starts,
       c.name AS customer, c.appliance, v.status
FROM schedule s
JOIN shifts d ON d.id=s.shift
JOIN visits v USING (shift, customer)
JOIN customers c ON c.id=s.customer
JOIN technicians t ON t.id=s.tech
WHERE s.shift=%s AND d.service_day=(now() AT TIME ZONE 'Asia/Kolkata')::date + 1
ORDER BY t.id, s.slot;
~~~

### Schedule for 2026-12-29

| Technician | Start (IST) | Customer | Appliance | Status |
|---|---|---|---|---|
| Kabir Rao | 09:00 | Anaya Shah | Fridge | confirmed |
| Kabir Rao | 11:00 | Arjun Sen | Oven | urgent |
| Kabir Rao | 14:00 | Jay Bose | Fridge | backfill |
| Kabir Rao | 16:00 | Om Patil | Oven | confirmed |
| Isha Singh | 09:00 | Dev Nair | Washer | confirmed |
| Isha Singh | 11:00 | Tara Roy | Fridge | confirmed |
| Isha Singh | 14:00 | Aman Ali | Fridge | confirmed |
| Rohan Das | 09:00 | Kavya Soni | AC | backfill |
| Rohan Das | 11:00 | Neil Jain | AC | confirmed |
| Rohan Das | 14:00 | Sara Paul | AC | retry |
| Rohan Das | 16:00 | Riya Dev | Washer | moved |

A retry or urgent case holds its slot but is excluded from ready dispatch. Backfill means a waiting customer has taken a released slot.

## MongoDB · Which calls need a person?

The calls collection stores the transcript, structured details, decision and one-line reason together. For this shift the following filter returns the safety handoff. Remove the shift condition to see all historical handoffs.

~~~javascript
db.getSiblingDB("voiceops").calls.find(
  {"shift": "94527667-9a7e-4fd4-8a49-10154e5d793d", "handoff": true}
)
~~~

### Saved handoff document

The caller pressed 1, but the report of a burning smell took priority. The operator can inspect the original wording alongside the decision. Expand the complete record to inspect each processing step.

~~~json
{
  "_id": "60b088f2-e123-425a-92b2-2b29e5fcf576",
  "key": "1",
  "text": "Burning smell from my oven, near Lake Road, 11 am.",
  "details": {
    "slot": "11:00",
    "problem": "Burning smell from my oven",
    "landmark": "Lake Road",
    "language": "English"
  },
  "status": "urgent",
  "handoff": true,
  "reason": "Safety risk. Escalate immediately and suspend routine dispatch."
}
~~~

<details><summary>Complete MongoDB document</summary>

~~~json
{
  "_id": "60b088f2-e123-425a-92b2-2b29e5fcf576",
  "faq": {},
  "key": "1",
  "mode": "LangChain + validation",
  "path": [
    "Calling",
    "Details",
    "FAQ",
    "Decision",
    "Reserve"
  ],
  "text": "Burning smell from my oven, near Lake Road, 11 am.",
  "event": "60b088f2-e123-425a-92b2-2b29e5fcf576",
  "route": "details",
  "shift": "94527667-9a7e-4fd4-8a49-10154e5d793d",
  "spans": [
    {
      "ms": 0.0,
      "node": "Calling",
      "phase": "done",
      "inputs": {
        "key": "1",
        "text": "Burning smell from my oven, near Lake Road, 11 am."
      },
      "outputs": {
        "route": "details",
        "prompt": "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.",
        "response": "Thank you for confirming. What is the appliance problem, nearest landmark and preferred time?"
      }
    },
    {
      "ms": 236.06,
      "node": "Details",
      "phase": "done",
      "inputs": {
        "key": "1",
        "text": "Burning smell from my oven, near Lake Road, 11 am.",
        "route": "details"
      },
      "outputs": {
        "mode": "LangChain + validation",
        "details": {
          "slot": "11:00",
          "problem": "Burning smell from my oven",
          "landmark": "Lake Road",
          "language": "English"
        }
      }
    },
    {
      "ms": 0.44,
      "node": "FAQ",
      "phase": "done",
      "inputs": {
        "key": "1",
        "text": "Burning smell from my oven, near Lake Road, 11 am.",
        "route": "details",
        "details": {
          "slot": "11:00",
          "problem": "Burning smell from my oven",
          "landmark": "Lake Road",
          "language": "English"
        }
      },
      "outputs": {
        "faq": {}
      }
    },
    {
      "ms": 0.01,
      "node": "Decision",
      "phase": "done",
      "inputs": {
        "faq": {},
        "key": "1",
        "text": "Burning smell from my oven, near Lake Road, 11 am.",
        "route": "details",
        "details": {
          "slot": "11:00",
          "problem": "Burning smell from my oven",
          "landmark": "Lake Road",
          "language": "English"
        }
      },
      "outputs": {
        "optout": false,
        "reason": "Safety risk. Escalate immediately and suspend routine dispatch.",
        "status": "urgent"
      }
    }
  ],
  "optout": false,
  "prompt": "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.",
  "reason": "Safety risk. Escalate immediately and suspend routine dispatch.",
  "status": "urgent",
  "details": {
    "slot": "11:00",
    "problem": "Burning smell from my oven",
    "landmark": "Lake Road",
    "language": "English"
  },
  "handoff": true,
  "backfill": null,
  "customer": 3,
  "response": "Thank you for confirming. What is the appliance problem, nearest landmark and preferred time?",
  "transcript": [
    "Press 1 to confirm tomorrow’s visit, 2 to cancel, 3 to reschedule.",
    "1",
    "Thank you for confirming. What is the appliance problem, nearest landmark and preferred time?",
    "Burning smell from my oven, near Lake Road, 11 am.",
    "I am flagging this for immediate human attention."
  ]
}
~~~

</details>


The PostgreSQL response row also holds an outbox copy. If MongoDB is unavailable, the worker can deliver it later using the same event ID. See [the recovery and contention tests](../tests/test_shift.py).
