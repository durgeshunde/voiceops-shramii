from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import app
from language import retrieve


def test_api():
    with TestClient(app) as client:
        assert client.get("/").is_success
        url = "/api/shifts/" + client.post("/api/shifts").json()["shift"]
        assert (
            client.post(
                url + "/call",
                json=dict(
                    customer=1, key="1", text="Do not call me again", event=str(uuid4())
                ),
            ).json()["status"]
            == "blocked"
        )
        assert client.get(url + "/evidence").json()["history"][0]["customer"] == 1
        assert client.post(
            url + "/resolve",
            json=dict(customer=1, note="Cancelled via app", action="cancelled"),
        ).is_success
        saved = client.get(url).json()
        assert len(saved["waiting"]) == 3 and saved["visits"][1]["do_not_call"]
        assert (
            client.post(
                "/api/shifts", headers={"Origin": "https://invalid.example"}
            ).status_code
            == 403
        )


@pytest.mark.parametrize(
    "text,source",
    [
        ("What is your inspection fee?", "P01"),
        ("जाँच शुल्क कितना है?", "P01"),
        ("Does the repair cost include the visit fee?", None),
        ("Can I use UPI?", "F01"),
        ("Warranty policy?", None),
    ],
)
def test_retrieval(text, source):
    assert retrieve(text).get("source") == source
