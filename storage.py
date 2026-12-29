"""Each shift is an isolated tomorrow simulation, with one transactional writer."""

import os
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from fixtures import PEOPLE, QUEUE, TECHS, TIMES
from routing import POINTS, ZONES, options

ROOT = Path(__file__).parent
mongo = MongoClient(
    os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017"),
    serverSelectionTimeoutMS=1400,
    socketTimeoutMS=2000,
).voiceops.calls


def db():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def init():
    with db() as c:
        c.execute((ROOT / "schema.sql").read_text())
        for i, (name, item, *_) in enumerate(PEOPLE + QUEUE):
            c.execute(
                "INSERT INTO customers VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                (i, name, item),
            )
        for i, name in enumerate(TECHS):
            c.execute(
                "INSERT INTO technicians VALUES (%s,%s) ON CONFLICT DO NOTHING",
                (i, name),
            )


def new_day():
    shift = str(uuid4())
    day = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)
    with db() as c:
        c.execute("INSERT INTO shifts VALUES (%s,%s)", (shift, day))
        for i in range(10):
            c.execute(
                "INSERT INTO visits VALUES (%s,%s,%s,'pending','Awaiting call')",
                (shift, i, i),
            )
            c.execute(
                "INSERT INTO schedule VALUES (%s,%s,%s,%s)", (shift, i, i % 3, i // 3)
            )
        for i in range(10, 14):
            c.execute("INSERT INTO waiting VALUES (%s,%s)", (shift, i))
    return shift


def refill(c, shift, old):
    row = c.execute(
        "SELECT customer FROM waiting WHERE shift=%s ORDER BY customer LIMIT 1 FOR UPDATE",
        (shift,),
    ).fetchone()
    if row is None:
        return None
    cid = row["customer"]
    c.execute("DELETE FROM waiting WHERE shift=%s AND customer=%s", (shift, cid))
    c.execute(
        "INSERT INTO visits VALUES (%s,%s,%s,'backfill','First pre-approved customer in queue')",
        (shift, cid, old),
    )
    c.execute(
        "INSERT INTO schedule VALUES (%s,%s,%s,%s)", (shift, cid, old % 3, old // 3)
    )
    return QUEUE[cid - 10][0]


def commit(state):
    shift, cid, event = state["shift"], state["customer"], state["event"]
    status, reason = state["status"], state["reason"]
    with db() as c:
        c.execute("SELECT id FROM shifts WHERE id=%s FOR UPDATE", (shift,))
        existing = c.execute(
            "SELECT payload FROM responses WHERE event=%s", (event,)
        ).fetchone()
        if existing:
            prior = existing["payload"]
            if any(
                prior.get(k) != state.get(k)
                for k in ("shift", "customer", "key", "text", "operator")
            ):
                raise ValueError("Event ID reused for a different request")
            return prior
        visit = c.execute(
            "SELECT * FROM visits WHERE shift=%s AND customer=%s", (shift, cid)
        ).fetchone()
        allowed = (
            ("review", "urgent", "blocked", "retry")
            if state.get("operator")
            else ("pending", "retry")
        )
        if (
            not visit
            or visit["status"] not in allowed
            or (visit["do_not_call"] and not state.get("operator"))
        ):
            raise ValueError("This visit is closed or requires a human decision")
        old = visit["original"]
        freed = False
        if status == "confirmed" and not state.get("operator"):
            target = TIMES.index(state["details"]["slot"])
            if target != old // 3:
                busy = {
                    r["tech"]
                    for r in c.execute(
                        "SELECT tech FROM schedule WHERE shift=%s AND slot=%s",
                        (shift, target),
                    )
                }
                state["candidates"] = options(
                    c, shift, cid, target, set(range(3)) - busy
                )
                free = [v["tech"] for v in state["candidates"]]
                if not free:
                    status, reason = (
                        "review",
                        "Requested slot is full. Keep original hold and offer alternatives.",
                    )
                else:
                    c.execute(
                        "UPDATE schedule SET tech=%s,slot=%s WHERE shift=%s AND customer=%s",
                        (free[0], target, shift, cid),
                    )
                    freed = True
                    status, reason = (
                        "moved",
                        f"Moved to {TIMES[target]} with {TECHS[free[0]]}, nearest available at {state['candidates'][0]['km']} km straight-line.",
                    )
        if status == "cancelled":
            c.execute(
                "DELETE FROM schedule WHERE shift=%s AND customer=%s", (shift, cid)
            )
            freed = True
        if status == "retry" and visit["status"] == "retry":
            status, reason = (
                "review",
                "Two unsuccessful attempts. Stop automated retries.",
            )
        replacement = refill(c, shift, old) if freed else None
        c.execute(
            "UPDATE visits SET status=%s,reason=%s,do_not_call=do_not_call OR %s WHERE shift=%s AND customer=%s",
            (status, reason, state.get("optout", False), shift, cid),
        )
        payload = dict(
            state,
            status=status,
            reason=reason,
            backfill=replacement,
            handoff=status in ("urgent", "review", "blocked"),
        )
        messages = {
            "confirmed": "Your original time is confirmed.",
            "moved": reason,
            "cancelled": "Your slot has been released.",
            "urgent": "I am flagging this for immediate human attention.",
            "blocked": "We have stopped automated calls to you.",
            "review": "I do not have a verified answer. A colleague will help."
            if "FAQ" in reason
            else "A colleague will clarify this before dispatch.",
            "retry": "No booking change.",
        }
        if not state.get("operator"):
            payload["transcript"] = state["transcript"] + [messages[status]]
        payload["path"] = state["path"] + ["Reserve"]
        c.execute(
            "INSERT INTO responses(event,shift,customer,keypad,outcome,payload) VALUES (%s,%s,%s,%s,%s,%s)",
            (event, shift, cid, state.get("key"), status, Jsonb(payload)),
        )
    return payload


def flush():
    # Deterministic document ID makes a crash after Mongo upsert safe to replay.
    try:
        with db() as c:
            for row in c.execute(
                "SELECT payload FROM responses WHERE NOT synced ORDER BY created_at LIMIT 100"
            ):
                doc = row["payload"]
                mongo.replace_one({"_id": doc["event"]}, doc, upsert=True)
                c.execute(
                    "UPDATE responses SET synced=true WHERE event=%s", (doc["event"],)
                )
        return True
    except PyMongoError:
        return False


def snapshot(shift):
    with db() as c:
        date = c.execute(
            "SELECT service_day FROM shifts WHERE id=%s", (shift,)
        ).fetchone()
        if not date:
            raise ValueError("Unknown shift")
        visits = c.execute(
            """SELECT v.customer AS id, c.name, c.appliance, v.status,v.reason,
            v.original,v.do_not_call,s.slot,s.tech FROM visits v JOIN customers c ON c.id=v.customer
            LEFT JOIN schedule s USING(shift,customer) WHERE v.shift=%s ORDER BY v.customer""",
            (shift,),
        ).fetchall()
        waiting = c.execute(
            "SELECT name,appliance FROM waiting JOIN customers ON id=customer WHERE shift=%s ORDER BY customer",
            (shift,),
        ).fetchall()
        events = c.execute(
            "SELECT payload,synced FROM responses WHERE shift=%s ORDER BY created_at DESC",
            (shift,),
        ).fetchall()
        return dict(
            shift=shift,
            day=str(date["service_day"]),
            visits=visits,
            waiting=waiting,
            events=[dict(r["payload"], synced=r["synced"]) for r in events],
            techs=TECHS,
            zones=ZONES,
            points=POINTS,
            times=TIMES,
        )
