"""The model proposes details. Only the transaction may allocate a slot."""

import re
from functools import wraps
from time import perf_counter
from typing import TypedDict
from uuid import uuid4

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langsmith import traceable

from calling import ask, classify, dial
from language import extract, lookup
from multilingual import policy
from storage import commit, flush


class State(TypedDict, total=False):
    shift: str
    customer: int
    key: str
    text: str
    event: str
    prompt: str
    response: str
    route: str
    details: dict
    mode: str
    faq: dict
    status: str
    reason: str
    optout: bool
    handoff: bool
    backfill: str | None
    path: list[str]
    transcript: list[str]
    operator: str
    fault: bool
    candidates: list
    timeout: bool
    spans: list


def call(s):
    reply = classify(s)
    if reply["route"] == "details":
        reply.update(ask(reply))
    menu = dial(s)["prompt"]
    transcript = [menu, s["key"] or "No answer", reply["response"]]
    if s["text"]:
        transcript.append(s["text"])
    return dict(**reply, prompt=menu, transcript=transcript, path=["Calling"])


def details(s):
    values, mode = extract(s["text"], s.get("timeout", False))
    return dict(details=values, mode=mode, path=s["path"] + ["Details"])


def knowledge(s):
    faq = lookup.invoke(s["text"])
    return dict(
        faq=faq,
        path=s["path"] + ["FAQ"],
        transcript=s["transcript"] + ([faq["answer"]] if faq else []),
    )


def decide(s):
    text = s["text"].lower().replace("’", "'")

    def matches(pattern):
        return bool(re.search(pattern, text))

    stop, danger, conflict = policy(text)
    if danger:
        status, reason = (
            "urgent",
            "Safety risk. Escalate immediately and suspend routine dispatch.",
        )
    elif stop:
        status, reason = (
            "blocked",
            "Suppress calls. A human must check the booking without phoning.",
        )
    elif s["route"] in ("invalid", "retry"):
        status, reason = (
            "retry",
            ("Invalid keypad input." if s["key"] else "No answer.")
            + " Retry once and retain the slot.",
        )
    elif conflict:
        status, reason = (
            "review",
            "Conflicting intent. Verify attendance before releasing the slot.",
        )
    elif s["route"] == "cancel":
        status, reason = "cancelled", "Customer pressed 2. Release this booking."
    elif matches(
        r"कदाचित|नंतर|shayad|baad mein|maybe|after lunch|sometime|around|शायद|लगभग|बाद में|next week|day after|परसों"
    ):
        status, reason = (
            "review",
            "Unclear time. Request one exact window for tomorrow.",
        )
    elif not s.get("faq") and matches(
        r"\?|how much|kitna|किती|खर्च|what |कितन|क्या |price|cost|charge|कीमत|खर्च"
    ):
        status, reason = (
            "review",
            "No verified answer in the FAQ. Refer the question to a human.",
        )
    elif (
        not all(s.get("details", {}).values())
        or len(set(str(v).lower() for v in s["details"].values())) < 3
    ):
        status, reason = (
            "review",
            "Missing problem, landmark or supported time. Clarify before dispatch.",
        )
    elif (
        s["key"] == "3"
        and s["details"]["slot"]
        == ["09:00", "11:00", "14:00", "16:00"][s["customer"] // 3]
    ):
        status, reason = (
            "review",
            "Reschedule requested but time is unchanged. Verify the date.",
        )
    else:
        status, reason = "confirmed", "All details verified for the reserved time."
    return dict(
        status=status, reason=reason, optout=stop, path=s["path"] + ["Decision"]
    )


def reserve(s):
    if s.get("fault"):
        raise TimeoutError(
            "Injected scheduling outage before SQL commit. Original slot retained."
        )
    return commit(s)


def human(s):
    return dict(path=s["path"] + ["Human desk"])


def finish(s):
    return dict(path=s["path"] + ["Audit"], mode=s.get("mode", "Keypad"))


def instrument(name, fn):
    @wraps(fn)
    def measured(state):
        write = get_stream_writer()
        inputs = {
            k: state[k]
            for k in ("key", "text", "details", "route", "status", "faq")
            if k in state
        }
        write(dict(node=name, phase="start", inputs=inputs))
        start = perf_counter()
        result = fn(state)
        span = dict(
            node=name,
            phase="done",
            ms=round((perf_counter() - start) * 1000, 2),
            inputs=inputs,
            outputs={
                k: v
                for k, v in result.items()
                if k not in ("spans", "transcript", "shift", "event", "path")
            },
        )
        write(span)
        return dict(result, spans=state.get("spans", []) + [span])

    return measured


def compile_graph():
    graph = StateGraph(State)
    for name, fn in [
        ("Calling", call),
        ("Details", details),
        ("FAQ", knowledge),
        ("Decision", decide),
        ("Reserve", reserve),
        ("Human", human),
        ("Audit", finish),
    ]:
        graph.add_node(name, instrument(name, fn))
    graph.add_edge(START, "Calling")
    graph.add_conditional_edges(
        "Calling",
        lambda s: "Details" if s["route"] == "details" else "Decision",
        ["Details", "Decision"],
    )
    graph.add_edge("Details", "FAQ")
    graph.add_edge("FAQ", "Decision")
    graph.add_edge("Decision", "Reserve")
    graph.add_conditional_edges(
        "Reserve", lambda s: "Human" if s["handoff"] else "Audit", ["Human", "Audit"]
    )
    graph.add_edge("Human", "Audit")
    graph.add_edge("Audit", END)
    return graph.compile()


graph = compile_graph()


@traceable(name="VoiceOps • Repair visit")
def run(
    shift, customer, key, text="", event=None, fault=False, timeout=False, offline=False
):
    result = graph.invoke(
        dict(
            shift=shift,
            customer=customer,
            key=key,
            text=text,
            event=event or str(uuid4()),
            fault=fault,
            timeout=timeout,
        )
    )
    result["synced"] = False if offline else flush()
    return result


def resolve(shift, customer, action, note):
    return commit(
        dict(
            shift=shift,
            customer=customer,
            event=str(uuid4()),
            operator=action,
            status=action,
            reason=note,
            path=["Human desk"],
            transcript=[note],
        )
    )
