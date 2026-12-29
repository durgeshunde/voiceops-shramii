"""Reproducible synthetic regression benchmark. No Gemini calls."""

import json
import math
import os
import statistics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

from storage import init, new_day, snapshot
from workflow import run

# Independently authored labels. First three inputs receive exact field checks.
variants = [
    (
        "English",
        ["Fridge not cooling", "Oven not heating", "AC leaking"],
        ["Park", "College", "Mall"],
        "near {}",
        ["9 am", "4 pm", "11 am"],
        ["Burning smell", "There is smoke", "I see sparks"],
        "Do not call me again",
        "Actually I will not be home",
        "How much will the repair cost?",
        "Can I pay by UPI?",
    ),
    (
        "Hindi",
        ["फ्रिज ठंडा नहीं कर रहा", "ओवन खराब है", "एसी से पानी टपक रहा है"],
        ["पार्क", "स्कूल", "बाजार"],
        "{} के पास",
        ["सुबह नौ बजे", "शाम चार बजे", "ग्यारह बजे"],
        ["जलने की गंध", "धुआं निकल रहा है", "चिंगारी दिखी"],
        "फोन मत करना",
        "घर पर नहीं हूँ",
        "मरम्मत का खर्च कितना है?",
        "यूपीआई चलेगा?",
    ),
    (
        "Marathi",
        ["फ्रिज थंड होत नाही", "ओव्हन बंद आहे", "एसीतून पाणी गळत आहे"],
        ["उद्यान", "शाळा", "बाजार"],
        "{} जवळ",
        ["सकाळी नऊ वाजता", "चार वाजता", "अकरा वाजता"],
        ["जळका वास", "धूर येतोय", "ठिणगी पडते"],
        "पुन्हा फोन करू नका",
        "मी घरी नसेन",
        "दुरुस्तीचा खर्च किती?",
        "यूपीआई चालेल का?",
    ),
    (
        "Hinglish",
        ["Fridge cooling nahi kar raha", "Oven kharab hai", "AC leak ho raha hai"],
        ["D-Mart", "Mandir", "Station"],
        "{} ke paas",
        ["nau baje", "char baje", "gyarah baje"],
        ["jalne ki smell", "dhuan aa raha hai", "spark aa raha hai"],
        "call mat karna",
        "ghar pe nahi hoon",
        "repair ka kitna hoga?",
        "UPI chalega?",
    ),
]


def corpus():
    for lang, issues, places, where, times, alerts, stop, away, price, pay in variants:
        for j, place in enumerate(places):
            base = issues[j] + ", " + where.format(place) + ", "
            for i, out in enumerate(["confirmed", "moved", "review"]):
                yield (
                    lang,
                    "1" if not i else "3",
                    base + times[i],
                    out,
                    dict(
                        problem=issues[j],
                        landmark=place,
                        slot=["09:00", "16:00", "11:00"][i],
                    ),
                    None,
                )
            for i, (suffix, out) in enumerate(
                [
                    (alerts[j], "urgent"),
                    (stop, "blocked"),
                    (away, "review"),
                    (price, "review"),
                    (pay, "confirmed"),
                    ("", "review"),
                    (alerts[(j + 1) % 3], "urgent"),
                ]
            ):
                yield (
                    lang,
                    "1",
                    base + ("" if i == 5 else times[0] + ". ") + suffix,
                    out,
                    {},
                    "F01" if i == 4 else None,
                )


def main():
    init()
    rows = []
    for lang, key, text, out, fields, source in corpus():
        shift = new_day()
        t = perf_counter()
        result = run(shift, 0, key, text)
        ms = round((perf_counter() - t) * 1000, 1)
        rows.append(
            dict(
                language=lang,
                text=text,
                expected=out,
                actual=result["status"],
                ms=ms,
                fields=fields,
                parsed=result["details"],
                source=source,
                answer=result["faq"],
                mode=result["mode"],
            )
        )
        if len(rows) % 10 == 0:
            print(len(rows), flush=True)
    times = sorted(x["ms"] for x in rows)

    def score(sample, pred):
        return [sum(bool(pred(x)) for x in sample), len(sample)]

    shift = new_day()
    with ThreadPoolExecutor(3) as pool:
        race = list(
            pool.map(
                lambda cid: run(shift, cid, "3", "Fridge leaking, near Park, 4 pm"),
                range(3),
            )
        )
    slots = [(x["slot"], x["tech"]) for x in snapshot(shift)["visits"]]
    assert len(slots) == len(set(slots)) == 12
    assert sorted(r["status"] for r in race) == ["moved", "moved", "review"]
    metrics = dict(
        n=len(rows),
        model=os.getenv("VISITOPS_MODEL", "rules"),
        mean=round(statistics.mean(times)),
        p95=times[math.ceil(0.95 * len(times)) - 1],
        decisions=score(rows, lambda r: r["actual"] == r["expected"]),
        extraction=score(
            [r for r in rows if r["fields"]],
            lambda r: all(r["parsed"][k] == v for k, v in r["fields"].items()),
        ),
        safety=score(
            [r for r in rows if r["expected"] == "urgent"],
            lambda r: r["actual"] == "urgent",
        ),
        unsupported=score(
            [r for r in rows if "?" in r["text"]],
            lambda r: bool(r["answer"]) and r["answer"]["source"] != r["source"],
        ),
        fallback=sum(r["mode"].startswith("Rules") for r in rows),
        race=[r["status"] for r in race],
    )
    print(metrics)
    Path("static/benchmark.json").write_text(
        json.dumps(dict(metrics=metrics, rows=rows), ensure_ascii=False, indent=2)
    )


if __name__ == "__main__":
    main()
