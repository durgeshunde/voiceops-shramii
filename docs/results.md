# Eight customer scenarios

Each case starts on a fresh shift with ten bookings, three technicians and four waiting customers. The test customer holds a 09:00 slot. The 11:00 window starts full.

| Case | Key and reply | Expected | Actual | Reason |
|---|---|---|---|---|
| Wrong key | 7 | retry | retry | Invalid keypad input. Retry once and retain the slot. |
| No answer | No input | retry | retry | No answer. Retry once and retain the slot. |
| Changed mind | 1 · Actually, I will not be home | review | review | Conflicting intent. Verify attendance before releasing the slot. |
| Vague timing | 3 · Come sometime after lunch, maybe | review | review | Unclear time. Request one exact window for tomorrow. |
| Full slot | 3 · Fridge leaking, near Green Park, 11 am. | review | review | Requested slot is full. Keep original hold and offer alternatives. |
| Safety alert | 1 · There is a burning smell from the appliance | urgent | urgent | Safety risk. Escalate immediately and suspend routine dispatch. |
| Unknown price | 1 · How much will the repair cost? | review | review | No verified answer in the FAQ. Refer the question to a human. |
| Opt out | 1 · Do not call me again | blocked | blocked | Suppress calls. A human must check the booking without phoning. |

See [the saved run](run.json) for all eight transcripts, the structured fields and the database output. The second unsuccessful contact attempt goes to human review. The [test suite](../tests/test_shift.py) covers retries and transaction safeguards.

## Additional checks on the recorded run

All eight assignment cases and all six failure drills passed against local PostgreSQL and MongoDB. Inspect [recorded results](demo.json). The 120 templated text cases yielded 120 expected decisions, 36 exact field sets from 36 complete examples, 24 urgent escalations from 24 safety examples and no unsupported FAQ answers on 24 questions. Two responses used rules fallback. Mean time was 344 ms and the nearest-rank 95th percentile was 538.2 ms. Speech recognition, remote APIs, model warm-up and generalization to real callers are outside this benchmark.

## LangSmith traces

Both traces use the same synthetic rescheduling request. The only difference in the request is an injected fault.

- [Success](https://aws.smith.langchain.com/public/2d3be310-214a-493c-b8ba-bd8fb17d3f8d/r) moves the visit, fills the opening and records the decision.
- [Failure](https://aws.smith.langchain.com/public/721fc635-1062-464e-9fdb-7a45b8b1eb91/r) stops at Reserve with a deliberate timeout. The test verifies that no response event was committed.
