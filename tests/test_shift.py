import json
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

import storage
from fixtures import CASES, PEOPLE
from language import parse_time
from workflow import resolve, run


@pytest.fixture(scope="session", autouse=True)
def ready():
    storage.init()


@pytest.mark.parametrize("title,key,text,expected", CASES)
def test_case(title, key, text, expected):
    s = storage.new_day()
    result = run(s, 0, key, text)
    assert result["status"] == expected
    saved = storage.mongo.find_one({"_id": result["event"]})
    assert saved["key"] == key and saved["text"] == text
    assert saved["handoff"] == (expected != "retry")
    assert len(storage.snapshot(s)["visits"]) == 10
    if expected == "blocked":
        with pytest.raises(ValueError):
            run(s, 0, "1", "")
        resolve(s, 0, "cancelled", "Customer cancelled in app")
        assert storage.snapshot(s)["visits"][0]["do_not_call"]


def test_day():
    s = storage.new_day()
    outputs = [run(s, i, key, text) for i, (_, _, key, text) in enumerate(PEOPLE)]
    assert [x["status"] for x in outputs] == [
        "confirmed",
        "confirmed",
        "cancelled",
        "urgent",
        "confirmed",
        "confirmed",
        "moved",
        "confirmed",
        "retry",
        "confirmed",
    ]
    assert outputs[4]["faq"]["source"] == "F01"
    assert outputs[1]["details"]["landmark"] == "मंदिर"
    assert len(storage.snapshot(s)["waiting"]) == 2
    assert run(s, 8, "")["handoff"]


def test_parallel_reservations():
    s = storage.new_day()
    with ThreadPoolExecutor(3) as pool:
        states = list(
            pool.map(lambda i: run(s, i, "3", "AC leaking, near Park, 4 pm."), range(3))
        )
    assert sorted(x["status"] for x in states) == ["moved", "moved", "review"]
    with storage.db() as c:
        assert (
            len(c.execute((storage.ROOT / "schedule.sql").read_text(), (s,)).fetchall())
            == 12
        )
        with pytest.raises(psycopg.errors.UniqueViolation):
            c.execute(
                "UPDATE schedule SET tech=0,slot=3 WHERE shift=%s AND customer=3", (s,)
            )


def test_delivery_replay():
    s = storage.new_day()
    first = run(s, 0, "2")
    assert run(s, 0, "2", event=first["event"])["backfill"] == first["backfill"]
    assert len(storage.snapshot(s)["events"]) == 1
    with pytest.raises(ValueError):
        run(s, 0, "1", event=first["event"])


def test_fault():
    s = storage.new_day()
    with pytest.raises(TimeoutError):
        run(s, 0, "2", fault=True)
    assert not storage.snapshot(s)["events"]


def test_ambiguous():
    assert parse_time("9 am or 11 am") is None
    assert parse_time("9 pm") is None
    assert parse_time("16:00") == "16:00"


def test_recovery(monkeypatch):
    s = storage.new_day()

    def offline(*args, **kwargs):
        raise storage.PyMongoError("offline")

    with monkeypatch.context() as patch:
        patch.setattr(storage.mongo, "replace_one", offline)
        result = run(s, 0, "2")
    assert not result["synced"]
    assert storage.flush()
    assert storage.mongo.count_documents({"_id": result["event"]}) == 1


@pytest.mark.parametrize(
    "reply,expected",
    [
        ("4 pm", "16:00"),
        ("3 pm or 4 pm", None),
        ("2:30 pm", None),
        ("११ बजे", "11:00"),
        ("4 or 2 pm", None),
    ],
)
def test_clock(reply, expected):
    assert parse_time(reply) == expected


def test_training_examples():
    from language import Details

    rows = (storage.ROOT / "data/training.jsonl").read_text().splitlines()
    assert len(rows) == 10
    for line in rows:
        pair = json.loads(line)
        assert Details.model_validate(pair["output"]).slot == parse_time(pair["input"])


def test_move_rolls_back_if_refill_fails(monkeypatch):
    """Fail after the UPDATE, before the replacement can be inserted."""
    shift = storage.new_day()
    before = storage.snapshot(shift)

    def fail_after_move(connection, shift_id, original):
        row = connection.execute(
            "SELECT slot FROM schedule WHERE shift=%s AND customer=0", (shift_id,)
        ).fetchone()
        assert row["slot"] == 3
        raise RuntimeError("Injected refill failure")

    monkeypatch.setattr(storage, "refill", fail_after_move)
    with pytest.raises(RuntimeError, match="Injected refill failure"):
        run(shift, 0, "3", "Fridge leaking, near Park, 4 pm.")
    assert storage.snapshot(shift) == before
