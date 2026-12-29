"""Recreate the reviewer evidence from isolated, synthetic simulations."""

import json
from pathlib import Path
from uuid import UUID

import storage
from app import evidence
from fixtures import CASES, PEOPLE
from workflow import run


def export():
    storage.init()
    s = storage.new_day()
    for i, (_, _, key, text) in enumerate(PEOPLE):
        out = run(s, i, key, text)
        print(i, out["status"], out.get("mode"), out.get("details"), flush=True)
    cases = []
    for name, key, text, expected in CASES:
        result = run(storage.new_day(), 0, key, text)
        assert result["status"] == expected
        cases.append(dict(title=name, expected=expected, result=result))
    report = dict(board=storage.snapshot(s), db=evidence(UUID(s)), cases=cases)
    Path("docs/run.json").write_text(
        json.dumps(report, default=str, ensure_ascii=False, indent=2)
    )
    write_reports(report)


def write_reports(report):
    rows = [
        "# Eight customer scenarios",
        "",
        "Each case starts on a fresh shift with ten bookings, three technicians and four waiting customers. The test customer holds a 09:00 slot. The 11:00 window starts full.",
        "",
        "| Case | Key and reply | Expected | Actual | Reason |",
        "|---|---|---|---|---|",
    ]
    for case in report["cases"]:
        r = case["result"]
        reply = " · ".join(filter(None, [r["key"], r["text"]])) or "No input"
        rows.append(
            f"| {case['title']} | {reply} | {case['expected']} | {r['status']} | {r['reason']} |"
        )
    rows.extend(
        [
            "",
            "See [the saved run](run.json) for all eight transcripts, the structured fields and the database output. The second unsuccessful contact attempt goes to human review. The [test suite](../tests/test_shift.py) covers retries and transaction safeguards.",
            "",
        ]
    )
    results = Path("docs/results.md")
    if results.exists():
        marker = "## Additional checks on the recorded run"
        _, found, extra = results.read_text().partition(marker)
        if found:
            rows.append(found + extra.rstrip())
    results.write_text("\n".join(rows) + "\n")
    db = report["db"]
    lines = [
        "# Database walkthrough",
        "",
        "These are the saved results from one ten-call simulation. The video uses a separate rescheduling example. Run `python evidence.py` to generate a fresh schedule for tomorrow in India.",
        "",
        "## PostgreSQL · Who visits each home?",
        "",
        "The [full schema](../schema.sql) defines customers, technicians, visits, the waiting list, schedule, shifts and response events. The schedule has two independent constraints.",
        "",
        "- `PRIMARY KEY (shift, tech, slot)` gives a technician at most one visit per window.",
        "- `UNIQUE (shift, customer)` gives a customer at most one booked window.",
        "",
        "The [schedule query](../schedule.sql) takes the simulation's shift UUID as a bound psycopg parameter. The date condition uses the Asia/Kolkata time zone.",
        "",
        "~~~sql",
        db["query"].rstrip(),
        "~~~",
        "",
        f"### Schedule for {report['board']['day']}",
        "",
        "| Technician | Start (IST) | Customer | Appliance | Status |",
        "|---|---|---|---|---|",
    ]
    for x in db["rows"]:
        lines.append(
            "| {technician} | {starts} | {customer} | {appliance} | {status} |".format(
                **x
            )
        )
    lines.extend(
        [
            "",
            "A retry or urgent case holds its slot but is excluded from ready dispatch. Backfill means a waiting customer has taken a released slot.",
            "",
            "## MongoDB · Which calls need a person?",
            "",
            "The calls collection stores the transcript, structured details, decision and one-line reason together. For this shift the following filter returns the safety handoff. Remove the shift condition to see all historical handoffs.",
            "",
            "~~~javascript",
            'db.getSiblingDB("voiceops").calls.find(',
            "  " + json.dumps(db["selection"]),
            ")",
            "~~~",
            "",
            "### Saved handoff document",
            "",
            "The caller pressed 1, but the report of a burning smell took priority. The operator can inspect the original wording alongside the decision. Expand the complete record to inspect each processing step.",
            "",
        ]
    )
    if db["history"]:
        record = db["history"][0]
        excerpt = {
            k: record[k]
            for k in ("_id", "key", "text", "details", "status", "handoff", "reason")
        }
        lines.extend(
            [
                "~~~json",
                json.dumps(excerpt, ensure_ascii=False, indent=2),
                "~~~",
                "",
                "<details><summary>Complete MongoDB document</summary>",
                "",
                "~~~json",
                json.dumps(record, ensure_ascii=False, indent=2, default=str),
                "~~~",
                "",
                "</details>",
                "",
            ]
        )
    else:
        lines.append(
            "No handoff documents were available. Check MongoDB and retry delivery."
        )
    lines.extend(
        [
            "",
            "The PostgreSQL response row also holds an outbox copy. If MongoDB is unavailable, the worker can deliver it later using the same event ID. See [the recovery and contention tests](../tests/test_shift.py).",
        ]
    )
    Path("docs/databases.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    export()
