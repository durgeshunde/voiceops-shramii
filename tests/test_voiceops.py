import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import app
from language import extract
from multilingual import policy
from routing import km


@pytest.mark.parametrize(
    "text,lang,mark",
    [
        (
            "Bhai, mera fridge cooling nahi kar raha hai, kal 4 baje aana, D-Mart ke paas.",
            "Hinglish",
            "D-Mart",
        ),
        ("फ्रिज थंड होत नाही, शाळा जवळ, चार वाजता", "Marathi", "शाळा"),
        ("फ्रिज ठंडा नहीं कर रहा, मंदिर के पास, शाम चार बजे", "Hindi", "मंदिर"),
        ("Fridge not cooling, near Park, 4 pm", "English", "Park"),
    ],
)
def test_language(text, lang, mark):
    fields, _ = extract(text)
    assert (
        fields["language"] == lang
        and fields["slot"] == "16:00"
        and fields["landmark"] == mark
    )


def test_safety():
    assert policy("फोन करू नका, धूर येतोय")[:2] == (True, True)
    assert policy("call mat karna")[0]
    assert policy("मी घरी नसेन")[2]


def test_distance():
    assert km(0, 0) == 0 and km(1, 2) == km(2, 1) > 0


def test_live_stream():
    with TestClient(app) as c:
        shift = c.post("/api/shifts").json()["shift"]
        data = {
            "customer": 0,
            "event": str(uuid4()),
            "key": "3",
            "text": "Fridge leaking, near Park, 4 pm",
        }
        stream = c.post("/api/shifts/" + shift + "/stream", json=data)
        records = list(map(json.loads, stream.iter_lines()))
        assert records[0]["phase"] == "start"
        result = records[-1]["value"]
        assert result["status"] == "moved"
        assert result["candidates"][0]["km"] <= result["candidates"][1]["km"]
        assert all(s["ms"] >= 0 for s in result["spans"])
        assert result["spans"][-1]["node"] == "Audit"
        assert c.post("/api/listen", content=b"no audio").status_code == 409


@pytest.mark.parametrize("index", range(6))
def test_failures(index):
    with TestClient(app) as c:
        assert c.post(f"/api/drill/{index}").json()["passed"]


def test_gemini_contract(monkeypatch):
    import speech

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": "एसी बंद आहे"}]}}]}

    def fake(url, headers, json, timeout):
        assert url.startswith("https://generativelanguage.googleapis.com/")
        assert headers["x-goog-api-key"] == "dummy"
        assert (
            json["contents"][0]["parts"][1]["inline_data"]["mime_type"] == "audio/wav"
        )
        return Reply()

    monkeypatch.setenv("GEMINI_API_KEY", "dummy")
    monkeypatch.setattr(speech.httpx, "post", fake)
    assert speech.remote(b"example", "audio/wav")["text"] == "एसी बंद आहे"


def test_local_transcription_receives_normalized_samples(monkeypatch):
    import io
    import wave
    from types import SimpleNamespace

    import speech

    def transcribe(samples, **kwargs):
        assert samples.dtype.name == "float32"
        assert samples.ndim == 1 and len(samples) == 1600
        assert kwargs["language"] == "hi"
        return [SimpleNamespace(text="नमस्ते")], SimpleNamespace(language="hi")

    monkeypatch.delenv("WHISPER_BASE_PYTHON", raising=False)
    monkeypatch.setattr(
        speech, "whisper", lambda: SimpleNamespace(transcribe=transcribe)
    )
    buf = io.BytesIO()
    with wave.open(buf, "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        stream.writeframes(bytes(3200))
    assert speech.local(speech.wav(buf.getvalue()), "hi")["text"] == "नमस्ते"
